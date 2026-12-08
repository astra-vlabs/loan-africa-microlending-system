"""
Payment Tracking and History Module
Tracks all loan payments and generates payment history
"""

from datetime import datetime, timedelta
from typing import Dict, List
import uuid

class PaymentTracker:
    """Track loan payments and maintain payment history."""
    
    # Payment statuses
    STATUS_DUE = 'due'
    STATUS_PAID = 'paid'
    STATUS_LATE = 'late'
    STATUS_OVERDUE = 'overdue'
    STATUS_DEFAULTED = 'defaulted'
    
    # Payment methods
    METHOD_BANK_TRANSFER = 'bank_transfer'
    METHOD_MOBILE_MONEY = 'mobile_money'
    METHOD_CASH = 'cash'
    METHOD_CHECK = 'check'
    
    def __init__(self):
        pass
    
    def record_payment(self, 
                      loan_id: str,
                      customer_id: str,
                      payment_number: int,
                      payment_amount: float,
                      payment_method: str = METHOD_BANK_TRANSFER,
                      paid_by: str = 'system') -> Dict:
        """
        Record a payment on a loan.
        
        Args:
            loan_id: Loan identifier
            customer_id: Customer identifier
            payment_number: Which payment (1-24, etc.)
            payment_amount: Amount paid
            payment_method: How payment was made
            paid_by: Who processed payment
        
        Returns:
            Payment record
        """
        
        payment_id = str(uuid.uuid4())
        
        payment_record = {
            'payment_id': payment_id,
            'loan_id': loan_id,
            'customer_id': customer_id,
            'payment_number': payment_number,
            'payment_date': datetime.utcnow().isoformat(),
            'payment_amount': float(payment_amount),
            'payment_method': payment_method,
            'paid_by': paid_by,
            'status': self.STATUS_PAID,
            'receipt_number': f"RCP-{payment_id[:8].upper()}",
            'notes': []
        }
        
        return payment_record
    
    def record_late_payment(self, 
                           payment_record: Dict,
                           days_late: int,
                           late_fee: float = 0) -> Dict:
        """Mark payment as late with penalty."""
        
        payment_record['status'] = self.STATUS_LATE
        payment_record['days_late'] = days_late
        payment_record['late_fee'] = late_fee
        payment_record['total_with_fee'] = payment_record['payment_amount'] + late_fee
        payment_record['notes'].append({
            'timestamp': datetime.utcnow().isoformat(),
            'note': f'Payment {days_late} days late. Late fee: ZWL {late_fee:,.2f}'
        })
        
        return payment_record
    
    def mark_as_defaulted(self, payment_record: Dict) -> Dict:
        """Mark payment as defaulted."""
        
        payment_record['status'] = self.STATUS_DEFAULTED
        payment_record['defaulted_at'] = datetime.utcnow().isoformat()
        payment_record['notes'].append({
            'timestamp': datetime.utcnow().isoformat(),
            'note': 'Payment marked as defaulted'
        })
        
        return payment_record
    
    def get_payment_history(self, loan_id: str, payments: List[Dict]) -> Dict:
        """Get complete payment history for a loan."""
        
        loan_payments = [p for p in payments if p['loan_id'] == loan_id]
        
        total_paid = sum(p['payment_amount'] for p in loan_payments)
        total_late_fees = sum(p.get('late_fee', 0) for p in loan_payments)
        
        paid_count = sum(1 for p in loan_payments if p['status'] == self.STATUS_PAID)
        late_count = sum(1 for p in loan_payments if p['status'] == self.STATUS_LATE)
        defaulted_count = sum(1 for p in loan_payments if p['status'] == self.STATUS_DEFAULTED)
        
        return {
            'loan_id': loan_id,
            'total_payments_scheduled': len(loan_payments),
            'payments_made': paid_count,
            'payments_late': late_count,
            'payments_defaulted': defaulted_count,
            'total_paid': round(total_paid, 2),
            'total_late_fees': round(total_late_fees, 2),
            'payment_history': loan_payments,
            'payment_status': {
                'on_track': paid_count == len(loan_payments),
                'has_arrears': late_count > 0 or defaulted_count > 0,
                'default_risk': defaulted_count >= 3
            }
        }
    
    def calculate_arrears(self, loan_id: str, payment_schedule: List[Dict], 
                         payments_made: List[Dict]) -> Dict:
        """Calculate outstanding arrears on a loan."""
        
        # Get payments for this loan
        loan_payments = {p['payment_number']: p for p in payments_made 
                        if p['loan_id'] == loan_id}
        
        arrears = []
        total_arrears = 0
        
        for scheduled in payment_schedule:
            payment_num = scheduled['payment_number']
            
            if payment_num not in loan_payments:
                # Payment not made
                arrears.append({
                    'payment_number': payment_num,
                    'due_date': scheduled['due_date'],
                    'amount_due': scheduled['payment_amount'],
                    'status': 'unpaid',
                    'days_overdue': self._days_overdue(scheduled['due_date'])
                })
                total_arrears += scheduled['payment_amount']
            else:
                # Payment made but maybe late
                payment = loan_payments[payment_num]
                if payment['status'] == self.STATUS_LATE:
                    days_late = payment.get('days_late', 0)
                    if days_late > 0:
                        arrears.append({
                            'payment_number': payment_num,
                            'due_date': scheduled['due_date'],
                            'amount_due': scheduled['payment_amount'],
                            'amount_paid': payment['payment_amount'],
                            'status': 'paid_late',
                            'days_late': days_late,
                            'late_fee': payment.get('late_fee', 0)
                        })
        
        return {
            'loan_id': loan_id,
            'has_arrears': len(arrears) > 0,
            'total_arrears': round(total_arrears, 2),
            'arrears_count': len(arrears),
            'arrears_details': arrears,
            'par_status': self._calculate_par_status(arrears)
        }
    
    def _days_overdue(self, due_date_str: str) -> int:
        """Calculate days overdue."""
        try:
            due_date = datetime.fromisoformat(due_date_str)
            days_overdue = (datetime.utcnow() - due_date).days
            return max(0, days_overdue)
        except:
            return 0
    
    def _calculate_par_status(self, arrears: List[Dict]) -> str:
        """
        Calculate Portfolio at Risk (PAR) status.
        
        PAR 30: 30+ days overdue
        PAR 60: 60+ days overdue
        PAR 90: 90+ days overdue
        """
        
        if not arrears:
            return 'PAR 0'
        
        max_days = max((a.get('days_overdue', 0) or a.get('days_late', 0)) 
                      for a in arrears)
        
        if max_days >= 90:
            return 'PAR 90+'
        elif max_days >= 60:
            return 'PAR 60+'
        elif max_days >= 30:
            return 'PAR 30+'
        else:
            return 'PAR 0'
    
    def generate_payment_report(self, loan_id: str, 
                               payment_schedule: List[Dict],
                               payments_made: List[Dict]) -> Dict:
        """Generate comprehensive payment report."""
        
        history = self.get_payment_history(loan_id, payments_made)
        arrears = self.calculate_arrears(loan_id, payment_schedule, payments_made)
        
        return {
            'loan_id': loan_id,
            'report_date': datetime.utcnow().isoformat(),
            'payment_history': history,
            'arrears': arrears,
            'summary': {
                'total_scheduled': history['total_payments_scheduled'],
                'total_paid': history['total_paid'],
                'total_outstanding': arrears['total_arrears'],
                'payment_rate': round((history['payments_made'] / history['total_payments_scheduled'] * 100), 2) 
                               if history['total_payments_scheduled'] > 0 else 0,
                'on_time_rate': round(((history['payments_made'] - history['payments_late']) / 
                                       history['total_payments_scheduled'] * 100), 2)
                                if history['total_payments_scheduled'] > 0 else 0,
                'default_risk': history['payment_status']['default_risk'],
                'par_status': arrears['par_status']
            }
        }


def record_payment(loan_id: str, customer_id: str, payment_number: int,
                  payment_amount: float) -> Dict:
    """Quick function to record payment."""
    tracker = PaymentTracker()
    return tracker.record_payment(loan_id, customer_id, payment_number, payment_amount)


if __name__ == '__main__':
    print("Payment Tracking Module - Ready to track payments")
