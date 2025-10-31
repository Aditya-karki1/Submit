from rest_framework import serializers
from .models import Customer, Loan

# 1. /register Serializers
class CustomerRegisterSerializer(serializers.ModelSerializer):
    monthly_income = serializers.IntegerField(source='monthly_salary', required=True)
    
    class Meta:
        model = Customer
        # Field validation for request body
        fields = ['first_name', 'last_name', 'age', 'monthly_income', 'phone_number']
        
    def to_representation(self, instance):
        # Format response body for /register
        return {
            "customer_id": instance.customer_id,
            "name": f"{instance.first_name} {instance.last_name}",
            "age": instance.age,
            "monthly_income": instance.monthly_salary,
            "approved_limit": instance.approved_limit,
            "phone_number": instance.phone_number
        }

# 2. /check-eligibility and /create-loan Request Body
class LoanTransactionSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField(required=True)
    loan_amount = serializers.FloatField(required=True)
    interest_rate = serializers.FloatField(required=True)
    tenure = serializers.IntegerField(required=True)

# 3. /view-loan/{loan_id} Customer Details JSON
class NestedCustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ['customer_id', 'first_name', 'last_name', 'phone_number', 'age']

# 4. /view-loan/{loan_id} Response Body
class LoanDetailSerializer(serializers.ModelSerializer):
    customer = NestedCustomerSerializer(read_only=True)
    
    class Meta:
        model = Loan
        fields = ['loan_id', 'customer', 'loan_amount', 'interest_rate', 'monthly_installment', 'tenure']

# 5. /view-loans/{customer_id} Response Body (List Item)
class CustomerLoanSerializer(serializers.ModelSerializer):
    repayments_left = serializers.SerializerMethodField()

    class Meta:
        model = Loan
        fields = ['loan_id', 'loan_amount', 'interest_rate', 'monthly_installment', 'repayments_left']

    def get_repayments_left(self, obj):
        # Calculate remaining EMIs
        return max(0, obj.tenure - obj.emis_paid_on_time)