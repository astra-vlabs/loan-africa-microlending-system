"""
Payment Processing Module for Zimbabwe Microlending System
Handles bank transfers, mobile money (EcoCash, Telecash, NetOne), and cash payments
"""

from datetime import datetime, timedelta
from enum import Enum
import uuid

class PaymentMethod(Enum):
    """Payment method types."""
    BANK_TRANSFER = "bank_transfer"
    ECOCASH = "ecocash"
    TELECASH = "telecash"
    NETONE_MONEY = "netone_money"
    ONEWALLET = "onewallet"
    MASTERCARD = "mastercard"
    CASH = "cash"
    CHEQUE = "cheque"

class PaymentStatus(Enum):
    """Payment status states."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REVERSED = "reversed"
    RECONCILED = "reconciled"

class PaymentProcessor:
    """Manages payment processing for loans."""
    
    def __init__(self):
        """Initialize payment processor."""
        self.payments = {}
        self.payment_batches = {}
        self.transaction_log = {}
        
    def process_payment(self, payment_data: dict) -> dict:
        """
        Process a loan payment.
        
        Args:
            payment_data: Payment details (loan_id, amount, method, reference, etc.)
        
        Returns:
            dict: Payment receipt and confirmation
        """
        payment_id = str(uuid.uuid4())
        
        # Validate payment data
        validation = self._validate_payment(payment_data)
        if not validation['valid']:
            return {
                'success': False,
                'payment_id': payment_id,
                'error': validation['error'],
                'timestamp': datetime.now().isoformat()
            }
        
        # Create payment record
        payment_record = {
            'payment_id': payment_id,
            'loan_id': payment_data['loan_id'],
            'amount': payment_data['amount'],
            'currency': 'ZWL',
            'method': payment_data['method'],
            'status': PaymentStatus.PENDING.value,
            'customer_id': payment_data.get('customer_id'),
            'reference': payment_data.get('reference', ''),
            'phone_number': payment_data.get('phone_number'),
            'bank_account': payment_data.get('bank_account'),
            'cheque_number': payment_data.get('cheque_number'),
            'created_at': datetime.now().isoformat(),
            'expected_settlement': self._calculate_settlement_date(payment_data['method']),
            'metadata': payment_data.get('metadata', {})
        }
        
        # Process based on method
        if payment_data['method'] == PaymentMethod.ECOCASH.value:
            result = self._process_ecocash(payment_record)
        elif payment_data['method'] == PaymentMethod.TELECASH.value:
            result = self._process_telecash(payment_record)
        elif payment_data['method'] == PaymentMethod.NETONE_MONEY.value:
            result = self._process_netone(payment_record)
        elif payment_data['method'] == PaymentMethod.BANK_TRANSFER.value:
            result = self._process_bank_transfer(payment_record)
        elif payment_data['method'] == PaymentMethod.CASH.value:
            result = self._process_cash(payment_record)
        elif payment_data['method'] == PaymentMethod.CHEQUE.value:
            result = self._process_cheque(payment_record)
        else:
            return {'success': False, 'error': 'Invalid payment method'}
        
        # Store payment record
        self.payments[payment_id] = payment_record
        self.transaction_log[payment_id] = {
            'timestamp': datetime.now().isoformat(),
            'event': 'payment_initiated',
            'status': payment_record['status']
        }
        
        return result
    
    def _validate_payment(self, payment_data: dict) -> dict:
        """Validate payment data."""
        if not payment_data.get('loan_id'):
            return {'valid': False, 'error': 'Missing loan_id'}
        
        if not payment_data.get('amount') or payment_data['amount'] <= 0:
            return {'valid': False, 'error': 'Invalid amount'}
        
        if not payment_data.get('method'):
            return {'valid': False, 'error': 'Missing payment method'}
        
        # Method-specific validation
        method = payment_data['method']
        
        if method in [PaymentMethod.ECOCASH.value, PaymentMethod.TELECASH.value, PaymentMethod.NETONE_MONEY.value]:
            if not payment_data.get('phone_number'):
                return {'valid': False, 'error': f'{method}: Missing phone number'}
            if not self._validate_zimbabwe_phone(payment_data['phone_number']):
                return {'valid': False, 'error': 'Invalid Zimbabwe phone number'}
        
        elif method == PaymentMethod.BANK_TRANSFER.value:
            if not payment_data.get('bank_account'):
                return {'valid': False, 'error': 'Missing bank account'}
        
        elif method == PaymentMethod.CHEQUE.value:
            if not payment_data.get('cheque_number'):
                return {'valid': False, 'error': 'Missing cheque number'}
        
        return {'valid': True}
    
    def _validate_zimbabwe_phone(self, phone: str) -> bool:
        """Validate Zimbabwe phone number format."""
        # Remove common prefixes/spaces
        clean = phone.replace(' ', '').replace('-', '').replace('+', '')
        
        # Zimbabwe numbers: start with 263, 771-789, or 0771-0789
        if clean.startswith('263'):
            clean = clean[3:]
        elif clean.startswith('0'):
            clean = clean[1:]
        
        # Should have 9 digits after prefix
        return len(clean) == 9 and clean[0] in ['7', '8']
    
    def _process_ecocash(self, payment_record: dict) -> dict:
        """Process EcoCash payment."""
        # Simulate EcoCash API call
        payment_record['status'] = PaymentStatus.PROCESSING.value
        payment_record['processor'] = 'Econet EcoCash'
        payment_record['expected_settlement'] = (datetime.now() + timedelta(hours=1)).isoformat()
        
        # Simulate success (in production, call actual API)
        payment_record['status'] = PaymentStatus.COMPLETED.value
        payment_record['completed_at'] = datetime.now().isoformat()
        
        return {
            'success': True,
            'payment_id': payment_record['payment_id'],
            'status': payment_record['status'],
            'amount': payment_record['amount'],
            'method': 'EcoCash',
            'transaction_reference': f"ECO-{payment_record['payment_id'][:8].upper()}",
            'expected_settlement': payment_record['expected_settlement'],
            'message': 'Payment initiated successfully via EcoCash'
        }
    
    def _process_telecash(self, payment_record: dict) -> dict:
        """Process Telecash payment."""
        payment_record['status'] = PaymentStatus.PROCESSING.value
        payment_record['processor'] = 'Telecel Telecash'
        payment_record['expected_settlement'] = (datetime.now() + timedelta(hours=2)).isoformat()
        
        # Simulate success
        payment_record['status'] = PaymentStatus.COMPLETED.value
        payment_record['completed_at'] = datetime.now().isoformat()
        
        return {
            'success': True,
            'payment_id': payment_record['payment_id'],
            'status': payment_record['status'],
            'amount': payment_record['amount'],
            'method': 'Telecash',
            'transaction_reference': f"TCH-{payment_record['payment_id'][:8].upper()}",
            'expected_settlement': payment_record['expected_settlement'],
            'message': 'Payment initiated successfully via Telecash'
        }
    
    def _process_netone(self, payment_record: dict) -> dict:
        """Process NetOne Money payment."""
        payment_record['status'] = PaymentStatus.PROCESSING.value
        payment_record['processor'] = 'NetOne Money'
        payment_record['expected_settlement'] = (datetime.now() + timedelta(hours=3)).isoformat()
        
        # Simulate success
        payment_record['status'] = PaymentStatus.COMPLETED.value
        payment_record['completed_at'] = datetime.now().isoformat()
        
        return {
            'success': True,
            'payment_id': payment_record['payment_id'],
            'status': payment_record['status'],
            'amount': payment_record['amount'],
            'method': 'NetOne Money',
            'transaction_reference': f"NET-{payment_record['payment_id'][:8].upper()}",
            'expected_settlement': payment_record['expected_settlement'],
            'message': 'Payment initiated successfully via NetOne Money'
        }
    
    def _process_bank_transfer(self, payment_record: dict) -> dict:
        """Process bank transfer."""
        payment_record['status'] = PaymentStatus.PROCESSING.value
        payment_record['processor'] = 'Bank Transfer'
        payment_record['expected_settlement'] = (datetime.now() + timedelta(days=1)).isoformat()
        
        return {
            'success': True,
            'payment_id': payment_record['payment_id'],
            'status': payment_record['status'],
            'amount': payment_record['amount'],
            'method': 'Bank Transfer',
            'transaction_reference': f"BANK-{payment_record['payment_id'][:8].upper()}",
            'expected_settlement': payment_record['expected_settlement'],
            'message': 'Bank transfer initiated. Settlement expected within 1 business day'
        }
    
    def _process_cash(self, payment_record: dict) -> dict:
        """Process cash payment."""
        payment_record['status'] = PaymentStatus.COMPLETED.value
        payment_record['processor'] = 'Cash'
        payment_record['completed_at'] = datetime.now().isoformat()
        
        return {
            'success': True,
            'payment_id': payment_record['payment_id'],
            'status': payment_record['status'],
            'amount': payment_record['amount'],
            'method': 'Cash',
            'transaction_reference': f"CASH-{payment_record['payment_id'][:8].upper()}",
            'completed_at': payment_record['completed_at'],
            'message': 'Cash payment recorded successfully'
        }
    
    def _process_cheque(self, payment_record: dict) -> dict:
        """Process cheque payment."""
        payment_record['status'] = PaymentStatus.PENDING.value
        payment_record['processor'] = 'Cheque'
        payment_record['expected_settlement'] = (datetime.now() + timedelta(days=5)).isoformat()
        
        return {
            'success': True,
            'payment_id': payment_record['payment_id'],
            'status': payment_record['status'],
            'amount': payment_record['amount'],
            'method': 'Cheque',
            'cheque_number': payment_record.get('cheque_number'),
            'expected_settlement': payment_record['expected_settlement'],
            'message': f"Cheque {payment_record.get('cheque_number')} recorded. Settlement in 5 business days"
        }
    
    def _calculate_settlement_date(self, method: str) -> str:
        """Calculate expected settlement date based on payment method."""
        today = datetime.now()
        
        if method == PaymentMethod.ECOCASH.value:
            settlement = today + timedelta(hours=1)
        elif method == PaymentMethod.TELECASH.value:
            settlement = today + timedelta(hours=2)
        elif method == PaymentMethod.NETONE_MONEY.value:
            settlement = today + timedelta(hours=3)
        elif method == PaymentMethod.BANK_TRANSFER.value:
            settlement = today + timedelta(days=1)
        elif method == PaymentMethod.CASH.value:
            settlement = today
        elif method == PaymentMethod.CHEQUE.value:
            settlement = today + timedelta(days=5)
        else:
            settlement = today + timedelta(days=1)
        
        return settlement.isoformat()
    
    def get_payment(self, payment_id: str) -> dict:
        """Retrieve payment details."""
        if payment_id in self.payments:
            return self.payments[payment_id]
        return {'error': 'Payment not found'}
    
    def get_loan_payments(self, loan_id: str) -> list:
        """Get all payments for a loan."""
        return [p for p in self.payments.values() if p['loan_id'] == loan_id]
    
    def reverse_payment(self, payment_id: str, reason: str = '') -> dict:
        """Reverse a payment."""
        if payment_id not in self.payments:
            return {'success': False, 'error': 'Payment not found'}
        
        payment = self.payments[payment_id]
        
        if payment['status'] not in [PaymentStatus.COMPLETED.value, PaymentStatus.PROCESSING.value]:
            return {'success': False, 'error': f"Cannot reverse {payment['status']} payment"}
        
        payment['status'] = PaymentStatus.REVERSED.value
        payment['reversed_at'] = datetime.now().isoformat()
        payment['reversal_reason'] = reason
        
        self.transaction_log[payment_id] = {
            'timestamp': datetime.now().isoformat(),
            'event': 'payment_reversed',
            'reason': reason
        }
        
        return {
            'success': True,
            'payment_id': payment_id,
            'status': payment['status'],
            'message': f'Payment {payment_id} reversed successfully'
        }
    
    def batch_process_payments(self, payments_list: list) -> dict:
        """Process multiple payments in batch."""
        batch_id = str(uuid.uuid4())
        results = []
        successful = 0
        failed = 0
        
        for payment_data in payments_list:
            result = self.process_payment(payment_data)
            results.append(result)
            if result.get('success'):
                successful += 1
            else:
                failed += 1
        
        batch_summary = {
            'batch_id': batch_id,
            'total': len(payments_list),
            'successful': successful,
            'failed': failed,
            'created_at': datetime.now().isoformat(),
            'payments': results
        }
        
        self.payment_batches[batch_id] = batch_summary
        
        return batch_summary
    
    def get_payment_stats(self) -> dict:
        """Get payment statistics."""
        total_payments = len(self.payments)
        
        # Count by status
        by_status = {}
        for payment in self.payments.values():
            status = payment['status']
            by_status[status] = by_status.get(status, 0) + 1
        
        # Count by method
        by_method = {}
        for payment in self.payments.values():
            method = payment['method']
            by_method[method] = by_method.get(method, 0) + 1
        
        # Sum amounts
        total_amount = sum(p['amount'] for p in self.payments.values())
        completed_amount = sum(p['amount'] for p in self.payments.values() 
                              if p['status'] == PaymentStatus.COMPLETED.value)
        
        return {
            'total_payments': total_payments,
            'total_amount': total_amount,
            'completed_amount': completed_amount,
            'by_status': by_status,
            'by_method': by_method,
            'success_rate': (by_status.get(PaymentStatus.COMPLETED.value, 0) / total_payments * 100) if total_payments > 0 else 0
        }
