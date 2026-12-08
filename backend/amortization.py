"""
Amortization Schedule Calculator
Calculates monthly payment schedule for loans
"""

from datetime import datetime, timedelta
from typing import List, Dict
import math

class AmortizationCalculator:
    """Calculate loan amortization schedules."""
    
    def __init__(self):
        pass
    
    def calculate_monthly_payment(self, principal: float, annual_rate: float, months: int) -> float:
        """
        Calculate monthly payment using standard amortization formula.
        
        Formula: M = P * [r(1+r)^n] / [(1+r)^n - 1]
        Where:
            M = Monthly payment
            P = Principal
            r = Monthly interest rate (annual / 12)
            n = Number of payments
        """
        if annual_rate == 0:
            return principal / months
        
        monthly_rate = annual_rate / 100 / 12
        if monthly_rate == 0:
            return principal / months
        
        numerator = monthly_rate * (1 + monthly_rate) ** months
        denominator = (1 + monthly_rate) ** months - 1
        
        return principal * numerator / denominator
    
    def generate_schedule(self, 
                         principal: float, 
                         annual_rate: float, 
                         months: int,
                         start_date: str = None) -> Dict:
        """
        Generate complete amortization schedule.
        
        Args:
            principal: Loan amount (ZWL)
            annual_rate: Annual interest rate (%)
            months: Number of months
            start_date: First payment date (YYYY-MM-DD)
        
        Returns:
            Dictionary with schedule and summary
        """
        
        if not start_date:
            start_date = datetime.now().strftime('%Y-%m-%d')
        
        monthly_payment = self.calculate_monthly_payment(principal, annual_rate, months)
        monthly_rate = annual_rate / 100 / 12
        
        schedule = []
        remaining_balance = principal
        current_date = datetime.strptime(start_date, '%Y-%m-%d')
        
        total_interest = 0
        total_paid = 0
        
        for payment_num in range(1, months + 1):
            # Calculate interest for this period
            interest_payment = remaining_balance * monthly_rate
            
            # Calculate principal for this period
            principal_payment = monthly_payment - interest_payment
            
            # Update balance
            remaining_balance -= principal_payment
            
            # Handle rounding on last payment
            if payment_num == months:
                principal_payment = remaining_balance + principal_payment
                remaining_balance = 0
            
            total_interest += interest_payment
            total_paid += monthly_payment
            
            # Payment date
            payment_date = current_date.strftime('%Y-%m-%d')
            
            # Due date (next month)
            due_date = (current_date + timedelta(days=30)).strftime('%Y-%m-%d')
            
            schedule.append({
                'payment_number': payment_num,
                'payment_date': payment_date,
                'due_date': due_date,
                'payment_amount': round(monthly_payment, 2),
                'principal': round(principal_payment, 2),
                'interest': round(interest_payment, 2),
                'remaining_balance': max(0, round(remaining_balance, 2))
            })
            
            current_date += timedelta(days=30)
        
        summary = {
            'loan_amount': principal,
            'interest_rate': annual_rate,
            'loan_term_months': months,
            'monthly_payment': round(monthly_payment, 2),
            'total_interest': round(total_interest, 2),
            'total_paid': round(total_paid, 2),
            'start_date': start_date,
            'end_date': schedule[-1]['payment_date'] if schedule else start_date
        }
        
        return {
            'summary': summary,
            'schedule': schedule,
            'total_payments': len(schedule)
        }
    
    def calculate_early_payoff(self, 
                              principal: float,
                              annual_rate: float,
                              months: int,
                              extra_payment: float = 0) -> Dict:
        """
        Calculate payoff with extra payments.
        
        Args:
            extra_payment: Additional amount paid each month
        """
        monthly_payment = self.calculate_monthly_payment(principal, annual_rate, months)
        total_payment = monthly_payment + extra_payment
        
        monthly_rate = annual_rate / 100 / 12
        remaining_balance = principal
        
        months_to_payoff = 0
        total_paid = 0
        total_interest = 0
        
        while remaining_balance > 0 and months_to_payoff < 1200:  # Max 100 years
            interest_payment = remaining_balance * monthly_rate
            principal_payment = total_payment - interest_payment
            
            if principal_payment > remaining_balance:
                principal_payment = remaining_balance
            
            remaining_balance -= principal_payment
            total_paid += interest_payment + principal_payment
            total_interest += interest_payment
            months_to_payoff += 1
        
        return {
            'original_term_months': months,
            'early_payoff_months': months_to_payoff,
            'months_saved': months - months_to_payoff,
            'interest_saved': round(
                (self.calculate_monthly_payment(principal, annual_rate, months) * months) - 
                total_interest,
                2
            ),
            'total_paid': round(total_paid, 2),
            'monthly_payment': round(total_payment, 2)
        }


def calculate_loan_schedule(principal: float, 
                           annual_rate: float, 
                           months: int,
                           start_date: str = None) -> Dict:
    """Quick function to calculate amortization schedule."""
    calculator = AmortizationCalculator()
    return calculator.generate_schedule(principal, annual_rate, months, start_date)


if __name__ == '__main__':
    # Test example
    result = calculate_loan_schedule(
        principal=100000,      # ZWL 100,000
        annual_rate=18,        # 18% annual
        months=24,             # 2 years
        start_date='2026-10-01'
    )
    
    print("\n" + "="*60)
    print("AMORTIZATION SCHEDULE")
    print("="*60)
    
    summary = result['summary']
    print(f"\nLoan Amount: ZWL {summary['loan_amount']:,.2f}")
    print(f"Interest Rate: {summary['interest_rate']}%")
    print(f"Term: {summary['loan_term_months']} months")
    print(f"Monthly Payment: ZWL {summary['monthly_payment']:,.2f}")
    print(f"Total Interest: ZWL {summary['total_interest']:,.2f}")
    print(f"Total Paid: ZWL {summary['total_paid']:,.2f}")
    
    print(f"\nFirst 5 Payments:")
    print(f"{'No':<4} {'Date':<12} {'Payment':<12} {'Principal':<12} {'Interest':<12} {'Balance':<15}")
    print("="*67)
    
    for payment in result['schedule'][:5]:
        print(f"{payment['payment_number']:<4} {payment['payment_date']:<12} "
              f"ZWL {payment['payment_amount']:>9,.2f} ZWL {payment['principal']:>9,.2f} "
              f"ZWL {payment['interest']:>9,.2f} ZWL {payment['remaining_balance']:>12,.2f}")
