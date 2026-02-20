from rest_framework import serializers
from .models import User, Payment

class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = '__all__'

class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'

class CreateCheckoutSessionSerializer(serializers.Serializer):
    provider_id = serializers.IntegerField()
    amount = serializers.IntegerField(min_value=1)
    client_id = serializers.IntegerField()
