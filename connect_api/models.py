from django.db import models

class User(models.Model):
    ROLE_CHOICES = (
        ('client', 'Client'),
        ('provider', 'Provider'),
    )
    email = models.EmailField(unique=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES)
    stripe_customer_id = models.CharField(max_length=255, null=True, blank=True)
    stripe_account_id = models.CharField(max_length=255, null=True, blank=True)
    
    # --- New Fields for Token Marketplace ---
    token_balance = models.BigIntegerField(default=0)
    subscription_active = models.BooleanField(default=False)
    current_plan = models.CharField(max_length=50, null=True, blank=True)

    def __str__(self):
        return f"{self.email} ({self.role})"

class Payment(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('paid', 'Paid'),
    )
    client = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments_made')
    provider = models.ForeignKey(User, on_delete=models.CASCADE, related_name='payments_received')
    amount = models.IntegerField(help_text="Amount in cents")
    platform_fee = models.IntegerField(help_text="Platform fee in cents")
    stripe_session_id = models.CharField(max_length=255, null=True, blank=True)
    stripe_payment_intent_id = models.CharField(max_length=255, null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment {self.id} - {self.amount} cents ({self.status})"
