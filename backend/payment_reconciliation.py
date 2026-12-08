"""
Payment Reconciliation Module for Zimbabwe Microlending System
Reconciles payments with bank statements and mobile money provider reports
"""

from datetime import datetime, timedelta
from enum import Enum
import uuid

class ReconciliationStatus(Enum):
    """Reconciliation status."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    MATCHED = "matched"
    UNMATCHED = "unmatched"
    REVERSED = "reversed"
    INVESTIGATING = "investigating"

class PaymentReconciliation:
    """Manages payment reconciliation."""
    
    def __init__(self):
        """Initialize reconciliation manager."""
        self.reconciliation_records = {}
        self.discrepancies = {}
        self.bank_statements = {}
        self.mobile_money_reports = {}
    
    def create_bank_statement(self, statement_data: dict) -> dict:
        """
        Create a bank statement for reconciliation.
        
        Args:
            statement_data: Bank statement data (date, transactions, account, etc.)
        
        Returns:
            dict: Bank statement record
        """
        statement_id = str(uuid.uuid4())
        
        statement = {
            'statement_id': statement_id,
            'account_number': statement_data.get('account_number'),
            'statement_date': statement_data.get('statement_date'),
            'period_start': statement_data.get('period_start'),
            'period_end': statement_data.get('period_end'),
            'opening_balance': statement_data.get('opening_balance', 0),
            'closing_balance': statement_data.get('closing_balance', 0),
            'total_deposits': statement_data.get('total_deposits', 0),
            'total_withdrawals': statement_data.get('total_withdrawals', 0),
            'transactions': statement_data.get('transactions', []),
            'created_at': datetime.now().isoformat(),
            'status': 'uploaded'
        }
        
        self.bank_statements[statement_id] = statement
        return statement
    
    def create_mobile_money_report(self, report_data: dict) -> dict:
        """
        Create a mobile money provider report for reconciliation.
        
        Args:
            report_data: Mobile money report (provider, transactions, period, etc.)
        
        Returns:
            dict: Mobile money report record
        """
        report_id = str(uuid.uuid4())
        
        report = {
            'report_id': report_id,
            'provider': report_data.get('provider'),  # EcoCash, Telecash, NetOne
            'period_start': report_data.get('period_start'),
            'period_end': report_data.get('period_end'),
            'total_transactions': len(report_data.get('transactions', [])),
            'total_amount': sum(t.get('amount', 0) for t in report_data.get('transactions', [])),
            'transactions': report_data.get('transactions', []),
            'created_at': datetime.now().isoformat(),
            'status': 'uploaded'
        }
        
        self.mobile_money_reports[report_id] = report
        return report
    
    def reconcile_payments(self, payment_records: list, 
                          statement_transactions: list,
                          statement_type: str = 'bank') -> dict:
        """
        Reconcile payment records with statement transactions.
        
        Args:
            payment_records: Internal payment records
            statement_transactions: Transactions from bank/mobile money
            statement_type: 'bank' or 'mobile_money'
        
        Returns:
            dict: Reconciliation report
        """
        reconciliation_id = str(uuid.uuid4())
        matched = []
        unmatched_internal = []
        unmatched_statement = []
        
        # Create copies for matching
        statement_copy = [t.copy() for t in statement_transactions]
        
        # Try to match payments with statement transactions
        for payment in payment_records:
            found_match = False
            
            for idx, stmt_txn in enumerate(statement_copy):
                if self._transactions_match(payment, stmt_txn):
                    matched.append({
                        'payment_id': payment.get('payment_id'),
                        'statement_reference': stmt_txn.get('reference'),
                        'amount': payment.get('amount'),
                        'date': stmt_txn.get('date'),
                        'status': 'matched'
                    })
                    statement_copy.pop(idx)
                    found_match = True
                    break
            
            if not found_match:
                unmatched_internal.append({
                    'payment_id': payment.get('payment_id'),
                    'amount': payment.get('amount'),
                    'reason': 'Not found in statement'
                })
        
        # Remaining statement transactions are unmatched
        for stmt_txn in statement_copy:
            unmatched_statement.append({
                'reference': stmt_txn.get('reference'),
                'amount': stmt_txn.get('amount'),
                'date': stmt_txn.get('date'),
                'reason': 'Not matched to payment'
            })
        
        report = {
            'reconciliation_id': reconciliation_id,
            'statement_type': statement_type,
            'reconciliation_date': datetime.now().isoformat(),
            'summary': {
                'total_internal_payments': len(payment_records),
                'total_statement_transactions': len(statement_transactions),
                'matched': len(matched),
                'unmatched_internal': len(unmatched_internal),
                'unmatched_statement': len(unmatched_statement),
                'match_rate': (len(matched) / len(payment_records) * 100) if payment_records else 0
            },
            'matched_transactions': matched,
            'unmatched_internal': unmatched_internal,
            'unmatched_statement': unmatched_statement,
            'status': ReconciliationStatus.MATCHED.value if not unmatched_internal and not unmatched_statement else ReconciliationStatus.UNMATCHED.value
        }
        
        self.reconciliation_records[reconciliation_id] = report
        
        # Flag any discrepancies
        if unmatched_internal or unmatched_statement:
            self._flag_discrepancies(reconciliation_id, unmatched_internal, unmatched_statement)
        
        return report
    
    def _transactions_match(self, payment: dict, statement_txn: dict) -> bool:
        """Check if payment and statement transaction match."""
        amount_match = abs(payment.get('amount', 0) - statement_txn.get('amount', 0)) < 0.01
        
        # Safely get values
        payment_id = payment.get('payment_id', '') or ''
        reference = payment.get('reference', '') or ''
        phone_number = payment.get('phone_number', '') or ''
        stmt_reference = statement_txn.get('reference', '') or ''
        stmt_description = statement_txn.get('description', '') or ''
        
        # Try to match by reference
        ref_match = (
            payment_id[:8] in str(stmt_reference) or
            reference == stmt_reference or
            (phone_number and phone_number in str(stmt_description))
        )
        
        return amount_match and ref_match
    
    def _flag_discrepancies(self, reconciliation_id: str, 
                           unmatched_internal: list, 
                           unmatched_statement: list):
        """Flag reconciliation discrepancies."""
        discrepancy_id = str(uuid.uuid4())
        
        self.discrepancies[discrepancy_id] = {
            'discrepancy_id': discrepancy_id,
            'reconciliation_id': reconciliation_id,
            'created_at': datetime.now().isoformat(),
            'status': 'investigating',
            'unmatched_internal_count': len(unmatched_internal),
            'unmatched_statement_count': len(unmatched_statement),
            'internal_amount': sum(t.get('amount', 0) for t in unmatched_internal),
            'statement_amount': sum(t.get('amount', 0) for t in unmatched_statement),
            'details': {
                'unmatched_internal': unmatched_internal,
                'unmatched_statement': unmatched_statement
            }
        }
    
    def reconcile_ecocash(self, ecocash_report: dict, payments: list) -> dict:
        """Reconcile EcoCash payments."""
        ecocash_transactions = ecocash_report.get('transactions', [])
        return self.reconcile_payments(payments, ecocash_transactions, 'ecocash')
    
    def reconcile_telecash(self, telecash_report: dict, payments: list) -> dict:
        """Reconcile Telecash payments."""
        telecash_transactions = telecash_report.get('transactions', [])
        return self.reconcile_payments(payments, telecash_transactions, 'telecash')
    
    def reconcile_netone(self, netone_report: dict, payments: list) -> dict:
        """Reconcile NetOne Money payments."""
        netone_transactions = netone_report.get('transactions', [])
        return self.reconcile_payments(payments, netone_transactions, 'netone_money')
    
    def resolve_discrepancy(self, discrepancy_id: str, resolution: dict) -> dict:
        """
        Resolve a discrepancy.
        
        Args:
            discrepancy_id: ID of discrepancy to resolve
            resolution: Resolution details (action, notes, etc.)
        
        Returns:
            dict: Resolved discrepancy record
        """
        if discrepancy_id not in self.discrepancies:
            return {'success': False, 'error': 'Discrepancy not found'}
        
        discrepancy = self.discrepancies[discrepancy_id]
        discrepancy['status'] = resolution.get('status', 'resolved')
        discrepancy['resolution_action'] = resolution.get('action')
        discrepancy['resolution_notes'] = resolution.get('notes', '')
        discrepancy['resolved_at'] = datetime.now().isoformat()
        discrepancy['resolved_by'] = resolution.get('resolved_by', 'system')
        
        return {
            'success': True,
            'discrepancy_id': discrepancy_id,
            'status': discrepancy['status'],
            'message': f'Discrepancy resolved: {resolution.get("action")}'
        }
    
    def get_reconciliation_summary(self, days: int = 30) -> dict:
        """Get reconciliation summary for past N days."""
        cutoff_date = (datetime.now() - timedelta(days=days)).isoformat()
        
        relevant_records = {
            k: v for k, v in self.reconciliation_records.items()
            if v['reconciliation_date'] >= cutoff_date
        }
        
        total_reconciliations = len(relevant_records)
        successful = sum(1 for r in relevant_records.values() 
                        if r['status'] == ReconciliationStatus.MATCHED.value)
        
        total_matched = sum(r['summary']['matched'] for r in relevant_records.values())
        total_unmatched = sum(r['summary']['unmatched_internal'] + r['summary']['unmatched_statement'] 
                             for r in relevant_records.values())
        
        return {
            'period_days': days,
            'total_reconciliations': total_reconciliations,
            'successful_reconciliations': successful,
            'success_rate': (successful / total_reconciliations * 100) if total_reconciliations > 0 else 0,
            'total_matched_transactions': total_matched,
            'total_unmatched_transactions': total_unmatched,
            'open_discrepancies': sum(1 for d in self.discrepancies.values() 
                                     if d['status'] != 'resolved'),
            'recent_discrepancies': {
                k: v for k, v in self.discrepancies.items()
                if v['created_at'] >= cutoff_date and v['status'] != 'resolved'
            }
        }
    
    def get_reconciliation_report(self, reconciliation_id: str) -> dict:
        """Get detailed reconciliation report."""
        if reconciliation_id not in self.reconciliation_records:
            return {'error': 'Reconciliation not found'}
        
        return self.reconciliation_records[reconciliation_id]
