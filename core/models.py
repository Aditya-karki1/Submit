from django.db import models

class Customer(models.Model):
    customer_id = models.AutoField(primary_key=True)  #
    first_name = models.CharField(max_length=100) #
    last_name = models.CharField(max_length=100) #
    phone_number = models.BigIntegerField(unique=True) #
    monthly_salary = models.DecimalField(max_digits=10, decimal_places=2) #
    age = models.IntegerField(null=True) # Used in /register
    approved_limit = models.BigIntegerField() #
    current_debt = models.DecimalField(max_digits=12, decimal_places=2, default=0) #

    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.customer_id})"

class Loan(models.Model):
    loan_id = models.AutoField(primary_key=True) #
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='loans') #
    loan_amount = models.DecimalField(max_digits=12, decimal_places=2) #
    tenure = models.IntegerField() #
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2) #
    monthly_installment = models.DecimalField(max_digits=12, decimal_places=2) #
    emis_paid_on_time = models.IntegerField(default=0) #
    start_date = models.DateField() #
    end_date = models.DateField() #
    
    # Status tracking
    is_active = models.BooleanField(default=True) 

    def __str__(self):
        return f"Loan {self.loan_id} for Customer {self.customer.customer_id}"