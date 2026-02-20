from django.urls import path
from .views import (
    CreateProviderStripeAccountView, 
    CreateCheckoutSessionView, 
    StripeWebhookView, 
    IndexView,
    SuccessView,
    CancelView,
    OnboardReturnView,
    OnboardRefreshView,
    TokenMarketplaceView,
    CreateSubscriptionView,
    UserStatusView
)

urlpatterns = [
    path('', IndexView.as_view(), name='index'),
    path('tokens/', TokenMarketplaceView.as_view(), name='tokens'),
    path('success/', SuccessView.as_view(), name='success'),
    path('cancel/', CancelView.as_view(), name='cancel'),
    
    path('providers/create-stripe-account/', CreateProviderStripeAccountView.as_view(), name='create-stripe-account'),
    path('providers/onboarding/return/', OnboardReturnView.as_view(), name='onboard-return'),
    path('providers/onboarding/refresh/', OnboardRefreshView.as_view(), name='onboard-refresh'),
    
    path('payments/create-checkout-session/', CreateCheckoutSessionView.as_view(), name='create-checkout-session'),
    path('payments/create-subscription/', CreateSubscriptionView.as_view(), name='create-subscription'),
    
    path('stripe/webhook/', StripeWebhookView.as_view(), name='stripe-webhook'),
    path('api/user/status/<int:user_id>/', UserStatusView.as_view(), name='user-status'),
]
