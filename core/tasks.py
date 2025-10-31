import pandas as pd
import numpy as np
from celery import shared_task
from django.db import transaction
from .models import Customer, Loan
from .utils import calculate_approved_limit
from datetime import datetime
import os
import decimal

@shared_task
@transaction.atomic
def ingest_initial_data():
    customer_file = 'customer_data.xlsx'
    loan_file = 'loan_data.xlsx'

    if not os.path.exists(customer_file) or not os.path.exists(loan_file):
        print("Error: customer_data.xlsx or loan_data.xlsx not found in the root directory.")
        return

    try:
        # 1. Ingest Customer Data (No changes needed, as this succeeded previously)
        customer_df = pd.read_excel(customer_file)
        print("--- DEBUG: Customer Data Loaded ---")
        customer_objects = []
        
        for index, row in customer_df.replace({np.nan: None}).iterrows():
            monthly_salary = row.get('Monthly Salary') 
            
            if pd.isna(monthly_salary): 
                continue

            current_debt_val = row.get('Current Debt')
            if pd.isna(current_debt_val): current_debt_val = 0
            
            customer_objects.append(
                Customer(
                    customer_id=row.get('Customer ID'),
                    first_name=row.get('First Name'),
                    last_name=row.get('Last Name'),
                    phone_number=row.get('Phone Number'),
                    monthly_salary=monthly_salary,
                    age=row.get('Age'),
                    approved_limit=calculate_approved_limit(monthly_salary),
                    current_debt=current_debt_val
                )
            )
        Customer.objects.bulk_create(customer_objects, ignore_conflicts=True)
        print(f"--- DEBUG: Customer Creation Attempted: {len(customer_objects)} records ---")

        # 2. Ingest Loan Data (CRITICAL FIX APPLIED HERE)
        loan_df = pd.read_excel(loan_file)
        print("--- DEBUG: Loan Data Loaded ---")
        
        loan_objects = []
        # Keys in customer_ids are integers from the DB
        customer_ids = {c.customer_id: c for c in Customer.objects.all()} 

        for index, row in loan_df.replace({np.nan: None}).iterrows():
            # Get the Customer ID from the loan row
            cust_id_raw = row.get('Customer ID') 
            
            # --- CRITICAL FIX: Cast the ID to an integer ---
            cust_id = None
            if pd.notna(cust_id_raw):
                try:
                    # Convert float (e.g., 14.0) or string to integer (e.g., 14)
                    cust_id = int(cust_id_raw) 
                except (ValueError, TypeError):
                    continue # Skip if ID is corrupted

            if cust_id is None or cust_id not in customer_ids:
                # This ensures only valid, existing integer IDs are processed
                continue 
            # ------------------------------------------------

            customer_instance = customer_ids[cust_id]
            
            end_date = row.get('End Date')
            start_date = row.get('Date of Approval')
            
            is_active = False
            if pd.notna(end_date) and isinstance(end_date, datetime):
                 is_active = end_date.date() > datetime.today().date()
            
            emis_paid = row.get('EMIs paid on Time')
            
            loan_objects.append(
                Loan(
                    customer=customer_instance,
                    loan_id=row.get('Loan ID'),
                    loan_amount=row.get('Loan Amount'),
                    tenure=row.get('Tenure'),
                    interest_rate=row.get('Interest Rate'),
                    monthly_installment=row.get('Monthly payment'), 
                    emis_paid_on_time=emis_paid if pd.notna(emis_paid) else 0,
                    start_date=start_date,
                    end_date=end_date,
                    is_active=is_active
                )
            )
        Loan.objects.bulk_create(loan_objects, ignore_conflicts=True)
        
        print(f"Initial data ingestion complete. Customers: {Customer.objects.count()}, Loans: {Loan.objects.count()}")

    except Exception as e:
        print(f"CRITICAL ERROR during data ingestion: {e}")