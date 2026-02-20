from django.urls import path
from .views import (
    CreateProviderStripeAccountView, 
    CreateCheckoutSessionView, 
    StripeWebhookView, 
    IndexView,
    SuccessView,
    CancelView,
    OnboardReturnView,
    OnboardRefreshView
)

urlpatterns = [
    path('', IndexView.as_view(), name='index'),
    path('success/', SuccessView.as_view(), name='success'),
    path('cancel/', CancelView.as_view(), name='cancel'),
    
    path('providers/create-stripe-account/', CreateProviderStripeAccountView.as_view(), name='create-stripe-account'),
    path('providers/onboarding/return/', OnboardReturnView.as_view(), name='onboard-return'),
    path('providers/onboarding/refresh/', OnboardRefreshView.as_view(), name='onboard-refresh'),
    
    path('payments/create-checkout-session/', CreateCheckoutSessionView.as_view(), name='create-checkout-session'),
    path('stripe/webhook/', StripeWebhookView.as_view(), name='stripe-webhook'),
]
