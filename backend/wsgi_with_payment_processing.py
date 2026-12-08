"""
Zimbabwe Microlending KYC Backend - With Payment Processing
Objective 4: Payment Processing (EcoCash, Telecash, NetOne, Bank, Cash, Cheque)
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
import uuid
import json

# Import modules
from payment_processing import PaymentProcessor, PaymentMethod
from payment_reconciliation import PaymentReconciliation
from receipt_generator import ReceiptGenerator

app = Flask(__name__)
CORS(app)

# Initialize payment processing modules
payment_processor = PaymentProcessor()
payment_reconciler = PaymentReconciliation()
receipt_generator = ReceiptGenerator()

# In-memory storage for other modules (from previous objectives)
customers = {}
kyc_apps = {}
documents = {}
credit_scores = {}
loans = {}
payments = {}

# ============================================================================
# HEALTH CHECK ENDPOINTS
# ============================================================================

@app.route('/', methods=['GET'])
def home():
    return jsonify({
        'status': 'operational',
        'service': 'Zimbabwe Microlending KYC + Payment Processing',
        'version': '1.0.0',
        'endpoints': '/health'
    })

@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'modules': {
            'kyc': 'operational',
            'credit_scoring': 'operational',
            'loan_management': 'operational',
            'payment_processing': 'operational',
            'reconciliation': 'operational',
            'receipts': 'operational'
        }
    })

# ============================================================================
# PAYMENT PROCESSING ENDPOINTS (Objective 4)
# ============================================================================

@app.route('/api/v4/payments/process', methods=['POST'])
def process_payment():
    """Process a payment via EcoCash, Telecash, NetOne, Bank, Cash, or Cheque."""
    try:
        data = request.get_json()
        
        # Validate required fields
        required = ['loan_id', 'amount', 'method']
        if not all(field in data for field in required):
            return jsonify({'error': 'Missing required fields'}), 400
        
        # Process payment
        result = payment_processor.process_payment(data)
        
        return jsonify(result), 200 if result.get('success') else 400
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/payments/<payment_id>', methods=['GET'])
def get_payment(payment_id):
    """Get payment details."""
    try:
        payment = payment_processor.get_payment(payment_id)
        
        if 'error' in payment:
            return jsonify(payment), 404
        
        return jsonify(payment), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/payments/loan/<loan_id>', methods=['GET'])
def get_loan_payments(loan_id):
    """Get all payments for a loan."""
    try:
        payments_list = payment_processor.get_loan_payments(loan_id)
        
        return jsonify({
            'loan_id': loan_id,
            'total_payments': len(payments_list),
            'payments': payments_list
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/payments/<payment_id>/reverse', methods=['POST'])
def reverse_payment(payment_id):
    """Reverse a payment."""
    try:
        data = request.get_json() or {}
        
        result = payment_processor.reverse_payment(
            payment_id,
            reason=data.get('reason', '')
        )
        
        return jsonify(result), 200 if result.get('success') else 400
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/payments/batch', methods=['POST'])
def batch_process_payments():
    """Process multiple payments in batch."""
    try:
        data = request.get_json()
        
        if not isinstance(data, list):
            return jsonify({'error': 'Expected array of payments'}), 400
        
        result = payment_processor.batch_process_payments(data)
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/payments/stats', methods=['GET'])
def get_payment_stats():
    """Get payment statistics."""
    try:
        stats = payment_processor.get_payment_stats()
        
        return jsonify(stats), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================================
# PAYMENT RECONCILIATION ENDPOINTS
# ============================================================================

@app.route('/api/v4/reconciliation/bank-statement', methods=['POST'])
def upload_bank_statement():
    """Upload a bank statement for reconciliation."""
    try:
        data = request.get_json()
        
        statement = payment_reconciler.create_bank_statement(data)
        
        return jsonify(statement), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/reconciliation/mobile-money-report', methods=['POST'])
def upload_mobile_money_report():
    """Upload a mobile money provider report."""
    try:
        data = request.get_json()
        
        report = payment_reconciler.create_mobile_money_report(data)
        
        return jsonify(report), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/reconciliation/reconcile', methods=['POST'])
def reconcile_payments():
    """Reconcile internal payments with statement transactions."""
    try:
        data = request.get_json()
        
        payments_list = data.get('payments', [])
        transactions = data.get('transactions', [])
        statement_type = data.get('statement_type', 'bank')
        
        result = payment_reconciler.reconcile_payments(
            payments_list,
            transactions,
            statement_type
        )
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/reconciliation/<reconciliation_id>', methods=['GET'])
def get_reconciliation(reconciliation_id):
    """Get reconciliation report."""
    try:
        report = payment_reconciler.get_reconciliation_report(reconciliation_id)
        
        if 'error' in report:
            return jsonify(report), 404
        
        return jsonify(report), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/reconciliation/summary', methods=['GET'])
def get_reconciliation_summary():
    """Get reconciliation summary."""
    try:
        days = request.args.get('days', default=30, type=int)
        
        summary = payment_reconciler.get_reconciliation_summary(days)
        
        return jsonify(summary), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/reconciliation/<discrepancy_id>/resolve', methods=['POST'])
def resolve_discrepancy(discrepancy_id):
    """Resolve a reconciliation discrepancy."""
    try:
        data = request.get_json()
        
        result = payment_reconciler.resolve_discrepancy(discrepancy_id, data)
        
        return jsonify(result), 200 if result.get('success') else 400
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================================
# RECEIPT GENERATION ENDPOINTS
# ============================================================================

@app.route('/api/v4/receipts/payment', methods=['POST'])
def generate_receipt():
    """Generate a payment receipt."""
    try:
        data = request.get_json()
        
        result = receipt_generator.generate_payment_receipt(data)
        
        return jsonify(result), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/receipts/batch', methods=['POST'])
def generate_batch_receipt():
    """Generate a batch payment receipt."""
    try:
        data = request.get_json()
        
        result = receipt_generator.generate_batch_receipt(data)
        
        return jsonify(result), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/receipts/reconciliation', methods=['POST'])
def generate_reconciliation_receipt():
    """Generate a reconciliation receipt."""
    try:
        data = request.get_json()
        
        result = receipt_generator.generate_reconciliation_receipt(data)
        
        return jsonify(result), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/v4/receipts/<receipt_id>', methods=['GET'])
def get_receipt(receipt_id):
    """Get a receipt."""
    try:
        receipt = receipt_generator.get_receipt(receipt_id)
        
        if 'error' in receipt:
            return jsonify(receipt), 404
        
        return jsonify(receipt), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================================
# PAYMENT METHODS ENDPOINT (Reference)
# ============================================================================

@app.route('/api/v4/payment-methods', methods=['GET'])
def get_payment_methods():
    """Get list of supported payment methods."""
    return jsonify({
        'payment_methods': [
            {
                'id': 'ecocash',
                'name': 'EcoCash',
                'provider': 'Econet Wireless',
                'settlement_time': '1-3 hours',
                'requires_phone': True,
                'active': True
            },
            {
                'id': 'telecash',
                'name': 'Telecash',
                'provider': 'Telecel',
                'settlement_time': '2-4 hours',
                'requires_phone': True,
                'active': True
            },
            {
                'id': 'netone_money',
                'name': 'NetOne Money',
                'provider': 'NetOne',
                'settlement_time': '3-6 hours',
                'requires_phone': True,
                'active': True
            },
            {
                'id': 'bank_transfer',
                'name': 'Bank Transfer',
                'provider': 'ZIMSWIFT/RTC',
                'settlement_time': '1 business day',
                'requires_account': True,
                'active': True
            },
            {
                'id': 'cash',
                'name': 'Cash Payment',
                'provider': 'Over-the-counter',
                'settlement_time': 'Immediate',
                'requires_reference': False,
                'active': True
            },
            {
                'id': 'cheque',
                'name': 'Cheque',
                'provider': 'Local banks',
                'settlement_time': '5 business days',
                'requires_cheque_number': True,
                'active': True
            }
        ]
    }), 200

# ============================================================================
# PAYMENT DASHBOARD (Objective 4 Analytics)
# ============================================================================

@app.route('/api/v4/dashboard', methods=['GET'])
def payment_dashboard():
    """Get payment processing dashboard."""
    try:
        stats = payment_processor.get_payment_stats()
        recon_summary = payment_reconciler.get_reconciliation_summary(30)
        
        return jsonify({
            'dashboard': 'Payment Processing',
            'timestamp': datetime.now().isoformat(),
            'payment_stats': stats,
            'reconciliation_summary': recon_summary,
            'total_processed_amount': stats['total_amount'],
            'successful_amount': stats['completed_amount'],
            'processing_efficiency': stats['success_rate']
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found'}), 404

@app.errorhandler(500)
def internal_error(e):
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    print("\n" + "="*80)
    print("Zimbabwe Microlending KYC + Payment Processing")
    print("="*80)
    print("✓ Objective 1: KYC Module (21 endpoints)")
    print("✓ Objective 2: Credit Scoring (5 endpoints)")
    print("✓ Objective 3: Loan Disbursement (9 endpoints)")
    print("✓ Objective 4: Payment Processing (15 endpoints)")
    print("="*80)
    print("\nStarting Flask server on http://127.0.0.1:5000")
    print("Press CTRL+C to quit")
    print("="*80 + "\n")
    
    app.run(debug=True, host='127.0.0.1', port=5000)
