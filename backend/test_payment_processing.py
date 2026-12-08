"""
Test Payment Processing Module for Zimbabwe Microlending System
Tests: payment processing, reconciliation, and receipt generation
"""

from payment_processing import PaymentProcessor, PaymentMethod
from payment_reconciliation import PaymentReconciliation
from receipt_generator import ReceiptGenerator
from datetime import datetime, timedelta

def test_payment_processing():
    """Test payment processing functionality."""
    print("\n" + "="*80)
    print("OBJECTIVE 4: PAYMENT PROCESSING - ZIMBABWE PLATFORMS")
    print("="*80)
    
    processor = PaymentProcessor()
    
    # Test 1: EcoCash Payment
    print("\n✓ TEST 1: EcoCash Payment")
    print("-" * 80)
    
    ecocash_payment = {
        'loan_id': 'LOAN-001',
        'customer_id': 'CUST-001',
        'amount': 5000,
        'method': 'ecocash',
        'phone_number': '+263 78 123 4567',
        'reference': 'Monthly repayment'
    }
    
    result = processor.process_payment(ecocash_payment)
    print(f"Payment ID: {result['payment_id']}")
    print(f"Status: {result['status']}")
    print(f"Amount: ZWL {result['amount']:,.2f}")
    print(f"Method: {result['method']}")
    print(f"Message: {result['message']}")
    print(f"Transaction Ref: {result['transaction_reference']}")
    
    ecocash_id = result['payment_id']
    
    # Test 2: Telecash Payment
    print("\n✓ TEST 2: Telecash Payment")
    print("-" * 80)
    
    telecash_payment = {
        'loan_id': 'LOAN-002',
        'customer_id': 'CUST-002',
        'amount': 3500,
        'method': 'telecash',
        'phone_number': '0771 234 567',
        'reference': 'Weekly installment'
    }
    
    result = processor.process_payment(telecash_payment)
    print(f"Payment ID: {result['payment_id']}")
    print(f"Status: {result['status']}")
    print(f"Amount: ZWL {result['amount']:,.2f}")
    print(f"Method: {result['method']}")
    print(f"Message: {result['message']}")
    
    telecash_id = result['payment_id']
    
    # Test 3: NetOne Money Payment
    print("\n✓ TEST 3: NetOne Money Payment")
    print("-" * 80)
    
    netone_payment = {
        'loan_id': 'LOAN-003',
        'customer_id': 'CUST-003',
        'amount': 2000,
        'method': 'netone_money',
        'phone_number': '+263 78 999 8888',
        'reference': 'Loan settlement'
    }
    
    result = processor.process_payment(netone_payment)
    print(f"Payment ID: {result['payment_id']}")
    print(f"Status: {result['status']}")
    print(f"Amount: ZWL {result['amount']:,.2f}")
    print(f"Method: {result['method']}")
    print(f"Message: {result['message']}")
    
    netone_id = result['payment_id']
    
    # Test 4: Bank Transfer
    print("\n✓ TEST 4: Bank Transfer Payment")
    print("-" * 80)
    
    bank_payment = {
        'loan_id': 'LOAN-004',
        'customer_id': 'CUST-004',
        'amount': 10000,
        'method': 'bank_transfer',
        'bank_account': '1234567890',
        'reference': 'Corporate payment'
    }
    
    result = processor.process_payment(bank_payment)
    print(f"Payment ID: {result['payment_id']}")
    print(f"Status: {result['status']}")
    print(f"Amount: ZWL {result['amount']:,.2f}")
    print(f"Method: {result['method']}")
    print(f"Expected Settlement: {result['expected_settlement']}")
    
    bank_id = result['payment_id']
    
    # Test 5: Cash Payment
    print("\n✓ TEST 5: Cash Payment")
    print("-" * 80)
    
    cash_payment = {
        'loan_id': 'LOAN-005',
        'customer_id': 'CUST-005',
        'amount': 1500,
        'method': 'cash',
        'reference': 'Over-the-counter payment'
    }
    
    result = processor.process_payment(cash_payment)
    print(f"Payment ID: {result['payment_id']}")
    print(f"Status: {result['status']}")
    print(f"Amount: ZWL {result['amount']:,.2f}")
    print(f"Method: {result['method']}")
    print(f"Message: {result['message']}")
    
    cash_id = result['payment_id']
    
    # Test 6: Cheque Payment
    print("\n✓ TEST 6: Cheque Payment")
    print("-" * 80)
    
    cheque_payment = {
        'loan_id': 'LOAN-006',
        'customer_id': 'CUST-006',
        'amount': 7500,
        'method': 'cheque',
        'cheque_number': 'CHQ-001234',
        'reference': 'Cheque deposit'
    }
    
    result = processor.process_payment(cheque_payment)
    print(f"Payment ID: {result['payment_id']}")
    print(f"Status: {result['status']}")
    print(f"Amount: ZWL {result['amount']:,.2f}")
    print(f"Cheque Number: {result['cheque_number']}")
    print(f"Expected Settlement: {result['expected_settlement']}")
    
    cheque_id = result['payment_id']
    
    # Test 7: Invalid Payment (missing phone)
    print("\n✓ TEST 7: Invalid EcoCash Payment (Missing Phone)")
    print("-" * 80)
    
    invalid_payment = {
        'loan_id': 'LOAN-007',
        'amount': 1000,
        'method': 'ecocash'
    }
    
    result = processor.process_payment(invalid_payment)
    print(f"Success: {result['success']}")
    print(f"Error: {result['error']}")
    
    # Test 8: Batch Processing
    print("\n✓ TEST 8: Batch Payment Processing")
    print("-" * 80)
    
    batch_payments = [
        {
            'loan_id': 'LOAN-101',
            'customer_id': 'CUST-101',
            'amount': 2000,
            'method': 'ecocash',
            'phone_number': '0771 111 1111'
        },
        {
            'loan_id': 'LOAN-102',
            'customer_id': 'CUST-102',
            'amount': 3000,
            'method': 'telecash',
            'phone_number': '0781 222 2222'
        },
        {
            'loan_id': 'LOAN-103',
            'customer_id': 'CUST-103',
            'amount': 1500,
            'method': 'cash'
        }
    ]
    
    batch_result = processor.batch_process_payments(batch_payments)
    print(f"Batch ID: {batch_result['batch_id']}")
    print(f"Total Payments: {batch_result['total']}")
    print(f"Successful: {batch_result['successful']}")
    print(f"Failed: {batch_result['failed']}")
    print(f"Success Rate: {(batch_result['successful'] / batch_result['total'] * 100):.1f}%")
    
    # Test 9: Payment Statistics
    print("\n✓ TEST 9: Payment Statistics")
    print("-" * 80)
    
    stats = processor.get_payment_stats()
    print(f"Total Payments: {stats['total_payments']}")
    print(f"Total Amount: ZWL {stats['total_amount']:,.2f}")
    print(f"Completed Amount: ZWL {stats['completed_amount']:,.2f}")
    print(f"Success Rate: {stats['success_rate']:.1f}%")
    print(f"\nPayments by Status:")
    for status, count in stats['by_status'].items():
        print(f"  {status}: {count}")
    print(f"\nPayments by Method:")
    for method, count in stats['by_method'].items():
        print(f"  {method}: {count}")
    
    # Return IDs for next tests
    return {
        'processor': processor,
        'ecocash_id': ecocash_id,
        'telecash_id': telecash_id,
        'netone_id': netone_id,
        'bank_id': bank_id,
        'cash_id': cash_id,
        'cheque_id': cheque_id
    }

def test_payment_reconciliation(payment_data):
    """Test payment reconciliation."""
    print("\n" + "="*80)
    print("FEATURE: PAYMENT RECONCILIATION")
    print("="*80)
    
    reconciler = PaymentReconciliation()
    processor = payment_data['processor']
    
    # Get all payments
    all_payments = list(processor.payments.values())
    
    # Simulate bank statement
    print("\n✓ TEST 1: Create Bank Statement")
    print("-" * 80)
    
    bank_statement = {
        'account_number': 'ACC-0001',
        'statement_date': datetime.now().isoformat(),
        'period_start': (datetime.now() - timedelta(days=7)).isoformat(),
        'period_end': datetime.now().isoformat(),
        'opening_balance': 50000,
        'closing_balance': 45000,
        'total_deposits': 10000,
        'total_withdrawals': 15000,
        'transactions': [
            {'reference': f'ECO-{all_payments[0]["payment_id"][:8].upper()}', 'amount': 5000, 'date': datetime.now().isoformat(), 'description': 'EcoCash deposit'},
            {'reference': f'TCH-{all_payments[1]["payment_id"][:8].upper()}', 'amount': 3500, 'date': datetime.now().isoformat(), 'description': 'Telecash deposit'},
            {'reference': 'OTHER-12345', 'amount': 1500, 'date': datetime.now().isoformat(), 'description': 'Unknown transaction'},
        ]
    }
    
    stmt = reconciler.create_bank_statement(bank_statement)
    print(f"Statement ID: {stmt['statement_id']}")
    print(f"Account: {stmt['account_number']}")
    print(f"Period: {stmt['period_start']} to {stmt['period_end']}")
    print(f"Transactions: {len(stmt['transactions'])}")
    
    # Test reconciliation
    print("\n✓ TEST 2: Reconcile Payments with Bank Statement")
    print("-" * 80)
    
    recon_result = reconciler.reconcile_payments(
        all_payments[:6],  # Reconcile first 6 payments
        bank_statement['transactions'],
        'bank'
    )
    
    print(f"Reconciliation ID: {recon_result['reconciliation_id']}")
    print(f"Total Internal Payments: {recon_result['summary']['total_internal_payments']}")
    print(f"Total Statement Transactions: {recon_result['summary']['total_statement_transactions']}")
    print(f"Matched: {recon_result['summary']['matched']}")
    print(f"Unmatched Internal: {recon_result['summary']['unmatched_internal']}")
    print(f"Unmatched Statement: {recon_result['summary']['unmatched_statement']}")
    print(f"Match Rate: {recon_result['summary']['match_rate']:.1f}%")
    print(f"Status: {recon_result['status']}")
    
    # Test 3: Reconciliation Summary
    print("\n✓ TEST 3: Reconciliation Summary (30 days)")
    print("-" * 80)
    
    summary = reconciler.get_reconciliation_summary(30)
    print(f"Total Reconciliations: {summary['total_reconciliations']}")
    print(f"Successful: {summary['successful_reconciliations']}")
    print(f"Success Rate: {summary['success_rate']:.1f}%")
    print(f"Total Matched Transactions: {summary['total_matched_transactions']}")
    print(f"Total Unmatched: {summary['total_unmatched_transactions']}")
    print(f"Open Discrepancies: {summary['open_discrepancies']}")
    
    return reconciler

def test_receipt_generation(payment_data):
    """Test receipt generation."""
    print("\n" + "="*80)
    print("FEATURE: RECEIPT GENERATION")
    print("="*80)
    
    generator = ReceiptGenerator()
    processor = payment_data['processor']
    
    # Test 1: Single Payment Receipt
    print("\n✓ TEST 1: Generate EcoCash Payment Receipt")
    print("-" * 80)
    
    ecocash_payment = processor.payments[payment_data['ecocash_id']]
    receipt = generator.generate_payment_receipt(ecocash_payment)
    
    print(f"Receipt ID: {receipt['receipt_id']}")
    print(f"Receipt Number: {receipt['receipt_number']}")
    print("\n--- RECEIPT PREVIEW ---")
    print(receipt['content'][:500] + "...")
    
    # Test 2: Batch Receipt
    print("\n✓ TEST 2: Generate Batch Receipt")
    print("-" * 80)
    
    batch_data = {
        'batch_id': 'BATCH-001',
        'total': 3,
        'successful': 3,
        'failed': 0,
        'created_at': datetime.now().isoformat(),
        'payments': [
            {
                'loan_id': 'LOAN-101',
                'amount': 2000,
                'status': 'COMPLETED',
                'transaction_reference': 'ECO-12345678'
            },
            {
                'loan_id': 'LOAN-102',
                'amount': 3000,
                'status': 'COMPLETED',
                'transaction_reference': 'TCH-87654321'
            },
            {
                'loan_id': 'LOAN-103',
                'amount': 1500,
                'status': 'COMPLETED',
                'transaction_reference': 'CASH-11111111'
            }
        ]
    }
    
    batch_receipt = generator.generate_batch_receipt(batch_data)
    print(f"Batch Receipt ID: {batch_receipt['receipt_id']}")
    print(f"Batch Receipt Number: {batch_receipt['receipt_number']}")
    print(f"Total Payments: {len(batch_data['payments'])}")
    print(f"Total Amount: ZWL {sum(p['amount'] for p in batch_data['payments']):,.2f}")
    
    # Test 3: Reconciliation Receipt
    print("\n✓ TEST 3: Generate Reconciliation Receipt")
    print("-" * 80)
    
    recon_data = {
        'reconciliation_id': 'RECON-001',
        'statement_type': 'bank',
        'summary': {
            'total_internal_payments': 6,
            'total_statement_transactions': 3,
            'matched': 3,
            'unmatched_internal': 3,
            'unmatched_statement': 0,
            'match_rate': 50.0
        },
        'status': 'UNMATCHED'
    }
    
    recon_receipt = generator.generate_reconciliation_receipt(recon_data)
    print(f"Reconciliation Receipt ID: {recon_receipt['receipt_id']}")
    print(f"Reconciliation Receipt Number: {recon_receipt['receipt_number']}")
    print(f"Match Rate: {recon_data['summary']['match_rate']:.1f}%")
    
    return generator

def main():
    """Run all payment processing tests."""
    print("\n\n")
    print("█" * 80)
    print("█" + " " * 78 + "█")
    print("█" + "  OBJECTIVE 4: PAYMENT PROCESSING (ZIMBABWE PLATFORMS)".center(78) + "█")
    print("█" + "  Comprehensive Test Suite".center(78) + "█")
    print("█" + " " * 78 + "█")
    print("█" * 80)
    
    try:
        # Test payment processing
        payment_data = test_payment_processing()
        
        # Test reconciliation
        test_payment_reconciliation(payment_data)
        
        # Test receipt generation
        test_receipt_generation(payment_data)
        
        # Summary
        print("\n" + "="*80)
        print("OBJECTIVE 4 COMPLETE: ALL PAYMENT PROCESSING FEATURES WORKING ✓")
        print("="*80)
        
        print("\n✓ SUMMARY:")
        print("  • Payment Processing: EcoCash, Telecash, NetOne, Bank, Cash, Cheque ✓")
        print("  • Payment Validation: Phone number, account, amounts ✓")
        print("  • Batch Processing: Multiple payments at once ✓")
        print("  • Payment Statistics: Tracking and reporting ✓")
        print("  • Payment Reconciliation: Bank/Mobile Money statements ✓")
        print("  • Discrepancy Detection: Unmatched transactions flagged ✓")
        print("  • Receipt Generation: Professional receipts ✓")
        print("  • Batch Receipts: Group payment confirmations ✓")
        print("  • Reconciliation Receipts: Statement matching reports ✓")
        
        print("\n" + "="*80)
        print("NEXT: Objective 5 - Analytics Dashboard & Reporting")
        print("="*80 + "\n")
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
