import decimal
import math

# Set up decimal context for precision
decimal.getcontext().prec = 28

def calculate_monthly_installment(principal, annual_interest_rate, tenure_months):
    """Calculates EMI using the compound interest scheme."""
    P = decimal.Decimal(principal)
    R_annual = decimal.Decimal(annual_interest_rate)

    if R_annual <= 0:
        # Simple division for 0% interest
        return (P / tenure_months).quantize(decimal.Decimal('0.01'))

    # Monthly interest rate: r = R_annual / 1200
    r = (R_annual / 1200)
    n = tenure_months

    # EMI Formula: P * r * (1 + r)^n / ((1 + r)^n - 1)
    
    # Calculate (1 + r)^n
    try:
        power_factor = (1 + r) ** n
    except OverflowError:
        # Handle extreme values
        return decimal.Decimal(0) 

    # Check for division by zero 
    denominator = power_factor - 1
    if denominator == 0:
        return decimal.Decimal(0)

    emi = P * r * power_factor / denominator
    
    return emi.quantize(decimal.Decimal('0.01'))

def calculate_approved_limit(monthly_salary):
    """Approved limit = 36 * monthly_salary (rounded to nearest lakh)"""
    # Use the relation: approved_limit = 36 * monthly_salary
    raw_limit = monthly_salary * 36
    # Round to nearest lakh (100000)
    approved_limit = int(round(raw_limit / 100000) * 100000)
    return approved_limit