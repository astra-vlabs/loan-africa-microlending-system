"""
Loan Disbursement Module
Handles loan applications, approvals, and disbursement
"""

from datetime import datetime, timedelta
from typing import Dict
import uuid

class LoanDisbursement:
    """Manages loan applications and disbursement."""
    
    # Loan statuses
    STATUS_DRAFT = 'draft'
    STATUS_SUBMITTED = 'submitted'
    STATUS_APPROVED = 'approved'
    STATUS_REJECTED = 'rejected'
    STATUS_DISBURSED = 'disbursed'
    STATUS_ACTIVE = 'active'
    STATUS_COMPLETED = 'completed'
    STATUS_DEFAULTED = 'defaulted'
    
    def __init__(self):
        pass
    
    def create_loan_application(self, customer_data: Dict, loan_request: Dict) -> Dict:
        """
        Create a new loan application.
        
        Args:
            customer_data: Customer information from registration
            loan_request: Loan request details (amount, purpose, etc.)
        
        Returns:
            Loan application object
        """
        
        loan_id = str(uuid.uuid4())
        
        application = {
            'loan_id': loan_id,
            'customer_id': loan_request.get('customer_id'),
            'requested_amount': float(loan_request.get('amount', 0)),
            'loan_purpose': loan_request.get('purpose', 'General'),
            'requested_term_months': int(loan_request.get('term_months', 12)),
            'status': self.STATUS_DRAFT,
            'created_at': datetime.utcnow().isoformat(),
            'submitted_at': None,
            'approved_at': None,
            'disbursed_at': None,
            'approved_amount': None,
            'approved_interest_rate': None,
            'approved_term_months': None,
            'rejection_reason': None,
            'notes': []
        }
        
        return application
    
    def submit_application(self, application: Dict) -> Dict:
        """Submit loan application for review."""
        application['status'] = self.STATUS_SUBMITTED
        application['submitted_at'] = datetime.utcnow().isoformat()
        application['notes'].append({
            'timestamp': datetime.utcnow().isoformat(),
            'note': 'Application submitted for review'
        })
        return application
    
    def approve_loan(self, 
                    application: Dict,
                    approved_amount: float,
                    interest_rate: float,
                    term_months: int,
                    approved_by: str = 'system') -> Dict:
        """
        Approve a loan application.
        
        Args:
            application: Loan application
            approved_amount: Amount approved (may differ from requested)
            interest_rate: Interest rate assigned
            term_months: Loan term
            approved_by: Who approved
        
        Returns:
            Updated application
        """
        
        application['status'] = self.STATUS_APPROVED
        application['approved_at'] = datetime.utcnow().isoformat()
        application['approved_amount'] = approved_amount
        application['approved_interest_rate'] = interest_rate
        application['approved_term_months'] = term_months
        application['approved_by'] = approved_by
        application['notes'].append({
            'timestamp': datetime.utcnow().isoformat(),
            'note': f'Loan approved for ZWL {approved_amount:,.2f} at {interest_rate}% for {term_months} months',
            'approved_by': approved_by
        })
        
        return application
    
    def reject_loan(self, 
                   application: Dict,
                   rejection_reason: str,
                   rejected_by: str = 'system') -> Dict:
        """Reject a loan application."""
        
        application['status'] = self.STATUS_REJECTED
        application['rejection_reason'] = rejection_reason
        application['rejected_by'] = rejected_by
        application['rejected_at'] = datetime.utcnow().isoformat()
        application['notes'].append({
            'timestamp': datetime.utcnow().isoformat(),
            'note': f'Loan rejected: {rejection_reason}',
            'rejected_by': rejected_by
        })
        
        return application
    
    def disburse_loan(self, 
                     application: Dict,
                     disbursement_method: str = 'bank_transfer',
                     account_number: str = None,
                     disbursed_by: str = 'system') -> Dict:
        """
        Disburse approved loan to borrower.
        
        Args:
            application: Approved loan application
            disbursement_method: How funds are transferred
            account_number: Recipient account
            disbursed_by: Who processed disbursement
        
        Returns:
            Updated application
        """
        
        if application['status'] != self.STATUS_APPROVED:
            raise ValueError(f"Can only disburse approved loans. Current status: {application['status']}")
        
        application['status'] = self.STATUS_DISBURSED
        application['disbursed_at'] = datetime.utcnow().isoformat()
        application['disbursement_method'] = disbursement_method
        application['disbursement_account'] = account_number
        application['disbursed_by'] = disbursed_by
        application['notes'].append({
            'timestamp': datetime.utcnow().isoformat(),
            'note': f'Loan disbursed via {disbursement_method} to account {account_number}',
            'disbursed_by': disbursed_by
        })
        
        return application
    
    def activate_loan(self, application: Dict) -> Dict:
        """Activate disbursed loan (start payment period)."""
        
        if application['status'] != self.STATUS_DISBURSED:
            raise ValueError(f"Can only activate disbursed loans. Current status: {application['status']}")
        
        application['status'] = self.STATUS_ACTIVE
        application['activated_at'] = datetime.utcnow().isoformat()
        application['notes'].append({
            'timestamp': datetime.utcnow().isoformat(),
            'note': 'Loan activated - payments now due'
        })
        
        return application
    
    def get_loan_summary(self, application: Dict, amortization: Dict = None) -> Dict:
        """Get complete loan summary with all details."""
        
        summary = {
            'loan_id': application['loan_id'],
            'customer_id': application['customer_id'],
            'status': application['status'],
            'requested': {
                'amount': application['requested_amount'],
                'term_months': application['requested_term_months'],
                'purpose': application['loan_purpose']
            },
            'approved': {
                'amount': application.get('approved_amount'),
                'interest_rate': application.get('approved_interest_rate'),
                'term_months': application.get('approved_term_months'),
                'approved_at': application.get('approved_at'),
                'approved_by': application.get('approved_by')
            },
            'disbursement': {
                'status': application['status'],
                'amount': application.get('approved_amount'),
                'method': application.get('disbursement_method'),
                'date': application.get('disbursed_at')
            },
            'timeline': {
                'created': application['created_at'],
                'submitted': application.get('submitted_at'),
                'approved': application.get('approved_at'),
                'disbursed': application.get('disbursed_at')
            },
            'rejection': {
                'reason': application.get('rejection_reason'),
                'rejected_by': application.get('rejected_by'),
                'rejected_at': application.get('rejected_at')
            }
        }
        
        # Add amortization if provided
        if amortization:
            summary['payment_schedule'] = {
                'monthly_payment': amortization['summary']['monthly_payment'],
                'first_payment_date': application.get('first_payment_date'),
                'total_interest': amortization['summary']['total_interest'],
                'total_paid': amortization['summary']['total_paid'],
                'payments_count': len(amortization.get('schedule', []))
            }
        
        return summary
    
    def calculate_eligibility(self, credit_score: float, monthly_income: float, 
                            existing_debt: float = 0, loan_amount: float = 0) -> Dict:
        """
        Calculate loan eligibility based on credit and financial situation.
        
        Returns eligibility status and maximum loan amount
        """
        
        # Based on credit score, determine max loan multiple
        if credit_score >= 800:
            max_multiple = 7.5
        elif credit_score >= 650:
            max_multiple = 5.0
        elif credit_score >= 500:
            max_multiple = 2.5
        else:
            return {
                'eligible': False,
                'reason': 'Credit score too low',
                'score': credit_score,
                'max_loan': 0
            }
        
        # Calculate max loan based on income
        max_loan_by_income = monthly_income * max_multiple
        
        # Debt-to-income check (max 50% of income to debt service)
        max_monthly_debt = monthly_income * 0.5
        available_debt_capacity = max_monthly_debt - existing_debt
        
        if available_debt_capacity <= 0:
            return {
                'eligible': False,
                'reason': 'Existing debt exceeds capacity',
                'max_loan': 0,
                'debt_to_income': (existing_debt / monthly_income * 100)
            }
        
        # Estimate monthly payment at 24 months
        estimated_rate = 18  # Default rate
        estimated_monthly_payment = (loan_amount * (1 + estimated_rate/100*2)) / 24 if loan_amount else 0
        
        if loan_amount and estimated_monthly_payment > available_debt_capacity:
            return {
                'eligible': False,
                'reason': 'Loan amount exceeds debt capacity',
                'requested': loan_amount,
                'max_affordable': available_debt_capacity * 10,  # Rough estimate
                'estimated_payment': estimated_monthly_payment
            }
        
        return {
            'eligible': True,
            'credit_score': credit_score,
            'max_loan': max_loan_by_income,
            'max_multiple_of_income': max_multiple,
            'monthly_income': monthly_income,
            'available_debt_capacity': available_debt_capacity,
            'existing_debt': existing_debt,
            'debt_to_income_ratio': (existing_debt / monthly_income * 100) if monthly_income > 0 else 0,
            'reason': 'Customer eligible for loan'
        }


def create_loan_application(customer_id: str, amount: float, 
                           purpose: str, term_months: int) -> Dict:
    """Quick function to create loan application."""
    disbursement = LoanDisbursement()
    return disbursement.create_loan_application(
        {'customer_id': customer_id},
        {
            'customer_id': customer_id,
            'amount': amount,
            'purpose': purpose,
            'term_months': term_months
        }
    )


if __name__ == '__main__':
    # Test example
    disbursement = LoanDisbursement()
    
    # Create application
    app = disbursement.create_loan_application(
        {'customer_id': 'cust123'},
        {
            'customer_id': 'cust123',
            'amount': 50000,
            'purpose': 'Business expansion',
            'term_months': 24
        }
    )
    
    print("\n" + "="*60)
    print("LOAN DISBURSEMENT WORKFLOW TEST")
    print("="*60)
    
    print(f"\n1. Created Application: {app['loan_id']}")
    print(f"   Status: {app['status']}")
    print(f"   Requested: ZWL {app['requested_amount']:,.2f}")
    
    # Submit
    app = disbursement.submit_application(app)
    print(f"\n2. Submitted Application")
    print(f"   Status: {app['status']}")
    
    # Approve
    app = disbursement.approve_loan(app, 40000, 18, 24, 'credit_officer')
    print(f"\n3. Approved Loan")
    print(f"   Status: {app['status']}")
    print(f"   Approved Amount: ZWL {app['approved_amount']:,.2f}")
    print(f"   Interest Rate: {app['approved_interest_rate']}%")
    
    # Disburse
    app = disbursement.disburse_loan(app, 'bank_transfer', '123456789', 'finance_manager')
    print(f"\n4. Disbursed Loan")
    print(f"   Status: {app['status']}")
    print(f"   Method: {app.get('disbursement_method')}")
    
    # Activate
    app = disbursement.activate_loan(app)
    print(f"\n5. Activated Loan")
    print(f"   Status: {app['status']}")
    
    # Check eligibility
    eligibility = disbursement.calculate_eligibility(750, 8000, 0, 40000)
    print(f"\n6. Eligibility Check")
    print(f"   Eligible: {eligibility['eligible']}")
    print(f"   Max Loan: ZWL {eligibility.get('max_loan', 0):,.2f}")
