# core/urls.py

from django.urls import path
from . import views

urlpatterns = [
    path('register', views.CustomerRegisterView.as_view(), name='register'),
    path('check-eligibility', views.CheckEligibilityView.as_view(), name='check-eligibility'),
    path('create-loan', views.CreateLoanView.as_view(), name='create-loan'),
    path('view-loan/<int:loan_id>', views.ViewLoanDetail.as_view(), name='view-loan-detail'),
    path('view-loans/<int:customer_id>', views.ViewCustomerLoans.as_view(), name='view-customer-loans'),
]