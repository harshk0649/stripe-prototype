import stripe
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404, render
from django.views.generic import TemplateView
from django.db import transaction
from .models import User, Payment
from .serializers import CreateCheckoutSessionSerializer
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.http import HttpResponse
import traceback

stripe.api_key = settings.STRIPE_SECRET_KEY

@method_decorator(csrf_exempt, name='dispatch')
class CreateProviderStripeAccountView(APIView):
    def post(self, request):
        email = request.data.get('email')
        if not email:
            return Response({'error': 'Email is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        user, created = User.objects.get_or_create(email=email, defaults={'role': 'provider'})
        if user.role != 'provider':
             return Response({'error': 'User exists and is not a provider'}, status=status.HTTP_400_BAD_REQUEST)

        if not user.stripe_account_id:
            try:
                account = stripe.Account.create(
                    type='express',
                    email=email,
                    capabilities={
                        'card_payments': {'requested': True},
                        'transfers': {'requested': True},
                    },
                )
                user.stripe_account_id = account.id
                user.save()
            except stripe.error.StripeError as e:
                return Response({'error': f"Stripe says: {str(e)}"}, status=status.HTTP_400_BAD_REQUEST)
            except Exception as e:
                traceback.print_exc()
                return Response({'error': "An internal error occurred while creating the account."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        try:
            account_link = stripe.AccountLink.create(
                account=user.stripe_account_id,
                refresh_url='http://localhost:8000/providers/onboarding/refresh/', 
                return_url='http://localhost:8000/providers/onboarding/return/',
                type='account_onboarding',
            )
            return Response({'onboarding_url': account_link.url})
        except Exception as e:
            traceback.print_exc()
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@method_decorator(csrf_exempt, name='dispatch')
class CreateCheckoutSessionView(APIView):
    def post(self, request):
        try:
            serializer = CreateCheckoutSessionSerializer(data=request.data)
            if not serializer.is_valid():
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
            
            provider_id = serializer.validated_data['provider_id']
            # Convert input dollars to cents for Stripe
            amount_in_dollars = serializer.validated_data['amount']
            amount_in_cents = int(amount_in_dollars * 100)
            
            client_id = serializer.validated_data['client_id']

            provider = get_object_or_404(User, id=provider_id, role='provider')
            if not provider.stripe_account_id:
                 return Response({'error': 'Provider has no Stripe account'}, status=status.HTTP_400_BAD_REQUEST)
            
            client = get_object_or_404(User, id=client_id)

            # Calculate fees
            commission_percent = settings.PLATFORM_COMMISSION_PERCENT
            application_fee_amount = int(amount_in_cents * (commission_percent / 100))

            checkout_session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {
                            'name': 'Service Payment',
                        },
                        'unit_amount': amount_in_cents,
                    },
                    'quantity': 1,
                }],
                mode='payment',
                payment_intent_data={
                    'application_fee_amount': application_fee_amount,
                    'transfer_data': {
                        'destination': provider.stripe_account_id,
                    },
                },
                success_url='http://localhost:8000/success/',
                cancel_url='http://localhost:8000/cancel/',
            )

            Payment.objects.create(
                client=client,
                provider=provider,
                amount=amount_in_cents,
                platform_fee=application_fee_amount,
                stripe_session_id=checkout_session.id,
                status='pending'
            )

            return Response({'checkout_url': checkout_session.url})
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@method_decorator(csrf_exempt, name='dispatch')
class CreateSubscriptionView(APIView):
    def post(self, request):
        plan_type = request.data.get('plan')
        client_id = request.data.get('client_id')
        provider_id = request.data.get('provider_id')

        # Define Plan Prices and Tokens
        plans = {
            'starter': {'price': 10, 'interval': 'week', 'tokens': 1000000},
            'pro': {'price': 30, 'interval': 'month', 'tokens': 5000000},
            'elite': {'price': 80, 'interval': 'month', 'tokens': 20000000},
        }
        
        selected_plan = plans.get(plan_type)
        if not selected_plan:
            return Response({'error': 'Invalid plan type'}, status=status.HTTP_400_BAD_REQUEST)

        provider = get_object_or_404(User, id=provider_id, role='provider')
        if not provider.stripe_account_id:
             return Response({'error': 'Provider has no Stripe account. Please onboard them first.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            # Create a Session using Stripe Subscriptions
            session = stripe.checkout.Session.create(
                payment_method_types=['card'],
                line_items=[{
                    'price_data': {
                        'currency': 'usd',
                        'recurring': {'interval': selected_plan['interval']},
                        'unit_amount': selected_plan['price'] * 100,
                        'product_data': {
                            'name': f"Sensei {plan_type.capitalize()} Plan",
                            'description': f"Access to {selected_plan['tokens']:,} LLM Tokens/period",
                        },
                    },
                    'quantity': 1,
                }],
                mode='subscription',
                subscription_data={
                    'application_fee_percent': settings.PLATFORM_COMMISSION_PERCENT,
                    'transfer_data': {
                        'destination': provider.stripe_account_id,
                    },
                },
                success_url='http://localhost:8000/success/',
                cancel_url='http://localhost:8000/cancel/',
                metadata={
                    'client_id': client_id,
                    'plan': plan_type,
                    'tokens': selected_plan['tokens']
                }
            )
            return Response({'checkout_url': session.url})
        except stripe.error.StripeError as e:
            # Return specific Stripe error message
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            traceback.print_exc()
            return Response({'error': "An internal error occurred while creating the session."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@method_decorator(csrf_exempt, name='dispatch')
class StripeWebhookView(APIView):
    def post(self, request):
        payload = request.body
        sig_header = request.META.get('HTTP_STRIPE_SIGNATURE')
        event = None

        try:
            event = stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
        except ValueError as e:
            return HttpResponse(status=status.HTTP_400_BAD_REQUEST)
        except stripe.error.SignatureVerificationError as e:
            return HttpResponse(status=status.HTTP_400_BAD_REQUEST)

        if event['type'] == 'checkout.session.completed':
            session = event['data']['object']
            self.handle_checkout_session(session)
        
        return HttpResponse(status=status.HTTP_200_OK)

    def handle_checkout_session(self, session):
        stripe_session_id = session.get('id')
        payment_intent_id = session.get('payment_intent')
        
        # 1. Handle One-time payment (previous prototype)
        try:
            payment = Payment.objects.get(stripe_session_id=stripe_session_id)
            payment.status = 'paid'
            payment.stripe_payment_intent_id = payment_intent_id
            payment.save()
        except Payment.DoesNotExist:
            pass

        # 2. Handle Subscription (New Token Marketplace)
        metadata = session.get('metadata', {})
        client_id = metadata.get('client_id')
        plan = metadata.get('plan')
        tokens = metadata.get('tokens')

        if client_id and plan:
            try:
                user = User.objects.get(id=client_id)
                user.token_balance += int(tokens)
                user.subscription_active = True
                user.current_plan = plan
                user.save()
            except User.DoesNotExist:
                pass

class TokenMarketplaceView(TemplateView):
    template_name = 'connect_api/tokens.html'

class UserStatusView(APIView):
    def get(self, request, user_id):
        user = get_object_or_404(User, id=user_id)
        return Response({
            'email': user.email,
            'token_balance': user.token_balance,
            'subscription_active': user.subscription_active,
            'current_plan': user.current_plan
        })

class IndexView(TemplateView):
    template_name = 'connect_api/index.html'

class SuccessView(TemplateView):
    template_name = 'connect_api/success.html'

class CancelView(TemplateView):
    template_name = 'connect_api/cancel.html'

class OnboardReturnView(TemplateView):
    template_name = 'connect_api/onboard_return.html'

class OnboardRefreshView(APIView):
    def get(self, request):
        return HttpResponse("Onboarding session expired. Please restart the onboarding process from the dashboard.")
