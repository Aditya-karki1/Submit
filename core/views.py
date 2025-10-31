from rest_framework import generics, status, views
from rest_framework.response import Response
from django.db.models import Sum
from datetime import datetime, date
from .models import Customer, Loan, models
from .serializers import (
    CustomerRegisterSerializer, LoanTransactionSerializer, 
    LoanDetailSerializer, CustomerLoanSerializer
)
from .utils import calculate_approved_limit, calculate_monthly_installment

# --- Internal Helper for Credit Score and Eligibility ---
def get_credit_score_and_current_debt(customer):
    """
    Calculates the credit score based on historical data and current debt status.
    NOTE: The core scoring logic is simplified and should be expanded 
          to fully incorporate all factors (i, ii, iii, iv).
    """
    
    # 1. Credit Score Override Check
    current_debt = customer.current_debt 
    
    # If sum of current loans of customer > approved limit of customer, credit score = 0
    if current_debt > customer.approved_limit: 
        return 0, current_debt # Credit score = 0
    
    # 2. Simple Credit Score Logic (REPLACE THIS WITH FULL LOGIC)
    total_loans = Loan.objects.filter(customer=customer).count()
    if total_loans == 0:
        return 100, current_debt # Max score if no history

    # Factor: Past Loans paid on time
    loans_paid_on_time = Loan.objects.filter(customer=customer, emis_paid_on_time__gte=models.F('tenure')).count()
    
    # Placeholder Logic:
    score = 50 + 50 * (loans_paid_on_time / total_loans) 
    
    return int(score), current_debt

# ==============================================================================

# 1. /register
class CustomerRegisterView(generics.CreateAPIView):
    queryset = Customer.objects.all()
    serializer_class = CustomerRegisterSerializer
    
    def perform_create(self, serializer):
        monthly_income = serializer.validated_data['monthly_salary']
        # approved_limit = 36 * monthly_salary (rounded to nearest lakh)
        approved_limit = calculate_approved_limit(monthly_income) 
        
        serializer.save(
            monthly_salary=monthly_income, 
            approved_limit=approved_limit
        )

# 2. /check-eligibility
class CheckEligibilityView(views.APIView):
    
    def post(self, request, *args, **kwargs):
        serializer = LoanTransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        customer_id = data['customer_id']
        loan_amount = data['loan_amount']
        interest_rate = data['interest_rate']
        tenure = data['tenure']
        
        try:
            customer = Customer.objects.get(customer_id=customer_id)
        except Customer.DoesNotExist:
            return Response({"error": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)

        # --- A. Credit Score & Debt Check ---
        credit_score, current_debt = get_credit_score_and_current_debt(customer)
        
        # --- B. EMI-to-Salary Check ---
        active_loans_qs = Loan.objects.filter(customer=customer, is_active=True)
        total_current_emi = active_loans_qs.aggregate(Sum('monthly_installment'))['monthly_installment__sum'] or 0
        
        # Rule: If sum of all current EMIs > 50% of monthly salary, don't approve
        if total_current_emi > (customer.monthly_salary / 2):
            return Response(self._build_eligibility_response(customer_id, False, interest_rate, interest_rate, tenure, 0), status=status.HTTP_200_OK)

        # --- C. Approval & Rate Slab Determination ---
        approval = False
        corrected_interest_rate = interest_rate
        required_min_rate = None

        if credit_score > 50: # If credit_rating > 50, approve loan
            approval = True
        elif 50 >= credit_score > 30: # If 50 > credit_rating> 30, approve loans with interest rate > 12%
            approval = True
            required_min_rate = 12.0
        elif 30 >= credit_score > 10: # If 30> credit_rating> 10, approve loans with interest rate >16%
            approval = True
            required_min_rate = 16.0
        else: # If 10> credit_rating, don't approve any loans
            approval = False

        # --- D. Interest Rate Correction ---
        # If the interest rate does not match as per credit limit, correct the interest rate
        if approval and required_min_rate and interest_rate < required_min_rate: 
            corrected_interest_rate = required_min_rate # corrected_interest_rate = lowest of slab
            
        # --- E. Final Calculation ---
        if not approval:
             monthly_installment = 0
             # Keep original rate in response if rejected
             corrected_interest_rate = interest_rate 
        else:
             # Calculate EMI using the potentially corrected rate
             monthly_installment = calculate_monthly_installment(loan_amount, corrected_interest_rate, tenure)

        # --- F. Return Response ---
        return Response(self._build_eligibility_response(customer_id, approval, interest_rate, corrected_interest_rate, tenure, monthly_installment), status=status.HTTP_200_OK)

    def _build_eligibility_response(self, customer_id, approval, interest_rate, corrected_interest_rate, tenure, monthly_installment):
        return {
            "customer_id": customer_id, # Id of customer (int)
            "approval": approval, # can loan be approved (bool)
            "interest_rate": interest_rate, # Interest rate on loan (float)
            "corrected_interest_rate": corrected_interest_rate, # Corrected Interest Rate (float)
            "tenure": tenure, # Tenure of loan (int)
            "monthly_installment": monthly_installment, # Monthly installment to be paid as repayment (float)
        }
    
# 3. /create-loan
class CreateLoanView(views.APIView):
    
    def post(self, request, *args, **kwargs):
        # 1. Validate incoming request data and store original inputs
        # This ensures we have the original loan_amount and tenure
        serializer = LoanTransactionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_data = serializer.validated_data 

        # 2. Run the eligibility check (uses request.data internally)
        eligibility_response = CheckEligibilityView().post(request, *args, **kwargs)
        
        # Check if the eligibility check failed (e.g., customer not found)
        if eligibility_response.status_code != status.HTTP_200_OK:
            return eligibility_response

        eligibility_data = eligibility_response.data
        
        loan_approved = eligibility_data['approval'] # Is the loan approved (bool)
        response_message = "Loan approved successfully."
        loan_id = None
        
        if loan_approved:
            customer = Customer.objects.get(customer_id=request_data['customer_id'])
            
            # The interest rate used is the corrected one
            loan = Loan.objects.create(
                customer=customer,
                loan_amount=request_data['loan_amount'],          # FIXED: Using request_data
                tenure=request_data['tenure'],                    # FIXED: Using request_data
                interest_rate=eligibility_data['corrected_interest_rate'], # Use approved rate
                monthly_installment=eligibility_data['monthly_installment'], # Use approved EMI
                emis_paid_on_time=0,
                start_date=date.today(),
                # End date calculation using tenure from request_data
                end_date=date.today().replace(month=(date.today().month + request_data['tenure'] - 1) % 12 + 1, year=date.today().year + (date.today().month + request_data['tenure'] - 1) // 12)
            )
            loan_id = loan.loan_id # Id of approved loan (int)
            
            # TODO: Update customer.current_debt in a real system
        else:
            loan_id = None # null otherwise
            
            # Determine specific rejection message
            if eligibility_data['monthly_installment'] == 0:
                 response_message = "Loan rejected due to high current EMI load (> 50% of monthly salary)." 
            else:
                 response_message = "Loan rejected based on low credit score." 

        return Response({
            "loan_id": loan_id, # Id of approved loan, null otherwise (int)
            "customer_id": request_data['customer_id'], # Id of customer (int)
            "loan_approved": loan_approved, # Is the loan approved (bool)
            "message": response_message, # Appropriate message if loan is not approved (string)
            "monthly_installment": eligibility_data['monthly_installment'] # Monthly installment to be paid as repayment (float)
        }, status=status.HTTP_200_OK)


# 4. /view-loan/{loan_id}
class ViewLoanDetail(generics.RetrieveAPIView):
    queryset = Loan.objects.all()
    serializer_class = LoanDetailSerializer
    lookup_field = 'loan_id'
    
# 5. /view-loans/{customer_id}
class ViewCustomerLoans(generics.ListAPIView):
    serializer_class = CustomerLoanSerializer
    
    def get_queryset(self):
        customer_id = self.kwargs['customer_id'] # View all current loan details by customer id
        # Filtering by is_active=True
        return Loan.objects.filter(customer__customer_id=customer_id, is_active=True)