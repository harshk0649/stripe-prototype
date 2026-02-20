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
            except Exception as e:
                traceback.print_exc()
                return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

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
            return HttpResponse(status=400)
        except stripe.error.SignatureVerificationError as e:
            return HttpResponse(status=400)

        if event['type'] == 'checkout.session.completed':
            session = event['data']['object']
            self.handle_checkout_session(session)
        elif event['type'] == 'payment_intent.succeeded':
            # Intent handling if needed, but session completed is usually enough for checkout
            pass

        return HttpResponse(status=200)

    def handle_checkout_session(self, session):
        stripe_session_id = session.get('id')
        payment_intent_id = session.get('payment_intent')
        
        try:
            payment = Payment.objects.get(stripe_session_id=stripe_session_id)
            payment.status = 'paid'
            payment.stripe_payment_intent_id = payment_intent_id
            payment.save()
        except Payment.DoesNotExist:
            pass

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
