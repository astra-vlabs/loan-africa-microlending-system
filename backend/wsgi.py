from flask import Flask, jsonify, request, send_file
from datetime import datetime, timedelta
import uuid
import sys
import os
import io

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import modules
try:
    from credit_scoring import CreditScorer
    from loan_disbursement import LoanDisbursement
    from amortization import AmortizationCalculator
    from pdf_generator import PDFLoanAgreement
except ImportError as e:
    print(f"Warning: Could not import some modules: {e}")
    CreditScorer = None
    LoanDisbursement = None
    AmortizationCalculator = None
    PDFLoanAgreement = None

app = Flask(__name__)

# In-memory storage
customers = {}
kyc_apps = {}
documents = {}
credit_scores = {}
loan_applications = {}
loan_payments = {}

# Initialize modules
scorer = CreditScorer() if CreditScorer else None
loan_mgr = LoanDisbursement() if LoanDisbursement else None
amortization_calc = AmortizationCalculator() if AmortizationCalculator else None
pdf_gen = PDFLoanAgreement() if PDFLoanAgreement else None

def api_response(data=None, message='Success', status_code=200):
    return jsonify({'status': 'success', 'message': message, 'data': data}), status_code

def api_error(message, status_code=400):
    return jsonify({'status': 'error', 'message': message}), status_code

# ==================== HEALTH & INFO ====================

@app.route('/health', methods=['GET'])
def health():
    return api_response({'service': 'KYC + Credit Scoring + Loan Disbursement', 'status': 'running'})

@app.route('/', methods=['GET'])
def root():
    return api_response({'service': 'Zimbabwe Microlending Platform', 'version': '1.0', 'objectives': 3, 'endpoints': 35})

# ==================== CUSTOMER ENDPOINTS (7) ====================

@app.route('/api/v1/customers', methods=['POST'])
def register():
    data = request.get_json()
    if not data or 'email' not in data:
        return api_error('Missing email', 400)
    cid = str(uuid.uuid4())
    customers[cid] = {**data, 'customer_id': cid, 'status': 'registered'}
    return api_response(customers[cid], 'Registered', 201)

@app.route('/api/v1/customers/<cid>', methods=['GET'])
def get_customer(cid):
    if cid not in customers:
        return api_error('Not found', 404)
    return api_response(customers[cid])

@app.route('/api/v1/customers', methods=['GET'])
def list_customers():
    return api_response({'customers': list(customers.values())})

@app.route('/api/v1/customers/<cid>', methods=['PUT'])
def update(cid):
    if cid not in customers:
        return api_error('Not found', 404)
    customers[cid].update(request.get_json())
    return api_response(customers[cid])

@app.route('/api/v1/customers/<cid>/status', methods=['GET'])
def status(cid):
    if cid not in customers:
        return api_error('Not found', 404)
    return api_response({'status': customers[cid].get('status')})

@app.route('/api/v1/customers/<cid>/verify-pep', methods=['POST'])
def verify_pep(cid):
    if cid not in customers:
        return api_error('Not found', 404)
    customers[cid]['is_pep'] = False
    return api_response({'is_pep': False})

@app.route('/api/v1/customers/<cid>/verify-sanctions', methods=['POST'])
def verify_sanctions(cid):
    if cid not in customers:
        return api_error('Not found', 404)
    customers[cid]['is_sanctioned'] = False
    return api_response({'is_sanctioned': False})

# ==================== CREDIT SCORING ENDPOINTS (5) ====================

@app.route('/api/v2/credit-score/<cid>', methods=['POST'])
def calculate_credit_score(cid):
    if not scorer:
        return api_error('Credit scoring module not available', 500)
    if cid not in customers:
        return api_error('Customer not found', 404)
    
    try:
        score_result = scorer.calculate_score(customers[cid])
        score_result['customer_id'] = cid
        score_result['calculated_at'] = datetime.utcnow().isoformat()
        credit_scores[cid] = score_result
        customers[cid]['credit_rating'] = score_result['rating']
        customers[cid]['credit_score'] = score_result['score']
        return api_response(score_result, 'Score calculated', 201)
    except Exception as e:
        return api_error(f'Error: {str(e)}', 500)

@app.route('/api/v2/credit-score/<cid>', methods=['GET'])
def get_credit_score(cid):
    if cid not in credit_scores:
        return api_error('No credit score found', 404)
    return api_response(credit_scores[cid])

@app.route('/api/v2/credit-score/report/<cid>', methods=['GET'])
def get_credit_report(cid):
    if cid not in customers:
        return api_error('Customer not found', 404)
    if cid not in credit_scores:
        return api_error('No credit score found', 404)
    
    score = credit_scores[cid]
    customer = customers[cid]
    
    report = {
        'customer_id': cid,
        'name': f"{customer.get('first_name')} {customer.get('last_name')}",
        'score': score['score'],
        'rating': score['rating'],
        'max_loan': score['max_loan_amount'],
        'interest_rate': score['interest_rate']
    }
    return api_response(report)

@app.route('/api/v2/credit-score/batch', methods=['POST'])
def batch_credit_scores():
    if not scorer:
        return api_error('Credit scoring module not available', 500)
    
    data = request.get_json()
    customer_ids = data.get('customer_ids', [])
    
    results = []
    for cid in customer_ids:
        if cid in customers:
            score_result = scorer.calculate_score(customers[cid])
            credit_scores[cid] = score_result
            results.append({'customer_id': cid, 'score': score_result['score'], 'rating': score_result['rating']})
    
    return api_response({'results': results, 'total': len(results)})

@app.route('/api/v2/credit-score/dashboard', methods=['GET'])
def credit_score_dashboard():
    if not credit_scores:
        return api_response({'total_scored': 0, 'average_score': 0})
    
    scores = list(credit_scores.values())
    return api_response({
        'total_scored': len(scores),
        'average_score': round(sum(s['score'] for s in scores) / len(scores), 2),
        'eligible': sum(1 for s in scores if s['eligible_for_loan'])
    })

# ==================== KYC ENDPOINTS (5) ====================

@app.route('/api/v1/kyc/<cid>/submit', methods=['POST'])
def submit_kyc(cid):
    if cid not in customers:
        return api_error('Not found', 404)
    kid = str(uuid.uuid4())
    kyc_apps[kid] = {'kyc_id': kid, 'customer_id': cid, 'status': 'submitted'}
    return api_response(kyc_apps[kid], 'Submitted', 201)

@app.route('/api/v1/kyc/<cid>/status', methods=['GET'])
def kyc_status(cid):
    kyc = next((k for k in kyc_apps.values() if k['customer_id'] == cid), None)
    return api_response(kyc or {'status': 'not_started'})

@app.route('/api/v1/kyc/<cid>/review', methods=['PUT'])
def review(cid):
    kyc = next((k for k in kyc_apps.values() if k['customer_id'] == cid), None)
    if not kyc:
        return api_error('Not found', 404)
    kyc['status'] = request.get_json().get('status', 'under_review')
    return api_response(kyc)

@app.route('/api/v1/kyc/dashboard/stats', methods=['GET'])
def stats():
    return api_response({'total': len(kyc_apps), 'customers': len(customers)})

@app.route('/api/v1/kyc/list', methods=['GET'])
def list_kyc():
    return api_response({'applications': list(kyc_apps.values())})

# ==================== DOCUMENT ENDPOINTS (6) ====================

@app.route('/api/v1/documents/<cid>/upload', methods=['POST'])
def upload(cid):
    if cid not in customers:
        return api_error('Not found', 404)
    did = str(uuid.uuid4())
    documents[did] = {'document_id': did, 'customer_id': cid, 'status': 'uploaded'}
    return api_response(documents[did], 'Uploaded', 201)

@app.route('/api/v1/documents/<cid>', methods=['GET'])
def list_docs(cid):
    docs = [d for d in documents.values() if d['customer_id'] == cid]
    return api_response({'documents': docs})

@app.route('/api/v1/documents/<did>', methods=['GET'])
def get_doc(did):
    if did not in documents:
        return api_error('Not found', 404)
    return api_response(documents[did])

@app.route('/api/v1/documents/<did>/verify', methods=['POST'])
def verify(did):
    if did not in documents:
        return api_error('Not found', 404)
    documents[did]['status'] = 'verified'
    return api_response(documents[did])

@app.route('/api/v1/documents/<did>/reject', methods=['POST'])
def reject(did):
    if did not in documents:
        return api_error('Not found', 404)
    documents[did]['status'] = 'rejected'
    return api_response(documents[did])

@app.route('/api/v1/documents/<did>', methods=['DELETE'])
def delete_doc(did):
    if did not in documents:
        return api_error('Not found', 404)
    del documents[did]
    return api_response({'status': 'deleted'})

# ==================== LOAN ENDPOINTS (8) - OBJECTIVE 3 ====================

@app.route('/api/v3/loans/apply', methods=['POST'])
def apply_loan():
    """Create new loan application."""
    if not loan_mgr:
        return api_error('Loan module not available', 500)
    
    data = request.get_json()
    cid = data.get('customer_id')
    
    if cid not in customers:
        return api_error('Customer not found', 404)
    
    try:
        app = loan_mgr.create_loan_application(
            customers[cid],
            {
                'customer_id': cid,
                'amount': data.get('amount', 0),
                'purpose': data.get('purpose', 'General'),
                'term_months': data.get('term_months', 12)
            }
        )
        app = loan_mgr.submit_application(app)
        loan_applications[app['loan_id']] = app
        return api_response(app, 'Loan application submitted', 201)
    except Exception as e:
        return api_error(str(e), 500)

@app.route('/api/v3/loans/<lid>', methods=['GET'])
def get_loan(lid):
    """Get loan application details."""
    if lid not in loan_applications:
        return api_error('Loan not found', 404)
    return api_response(loan_applications[lid])

@app.route('/api/v3/loans/list', methods=['GET'])
def list_loans():
    """List all loan applications."""
    return api_response({'loans': list(loan_applications.values())})

@app.route('/api/v3/loans/<lid>/approve', methods=['POST'])
def approve_loan(lid):
    """Approve loan application."""
    if not loan_mgr:
        return api_error('Loan module not available', 500)
    if lid not in loan_applications:
        return api_error('Loan not found', 404)
    
    try:
        data = request.get_json()
        app = loan_mgr.approve_loan(
            loan_applications[lid],
            data.get('approved_amount', loan_applications[lid]['requested_amount']),
            data.get('interest_rate', 18),
            data.get('term_months', loan_applications[lid]['requested_term_months']),
            data.get('approved_by', 'credit_officer')
        )
        loan_applications[lid] = app
        return api_response(app, 'Loan approved')
    except Exception as e:
        return api_error(str(e), 500)

@app.route('/api/v3/loans/<lid>/reject', methods=['POST'])
def reject_loan(lid):
    """Reject loan application."""
    if not loan_mgr:
        return api_error('Loan module not available', 500)
    if lid not in loan_applications:
        return api_error('Loan not found', 404)
    
    data = request.get_json()
    app = loan_mgr.reject_loan(
        loan_applications[lid],
        data.get('reason', 'Application rejected'),
        data.get('rejected_by', 'credit_officer')
    )
    loan_applications[lid] = app
    return api_response(app, 'Loan rejected')

@app.route('/api/v3/loans/<lid>/disburse', methods=['POST'])
def disburse_loan(lid):
    """Disburse approved loan."""
    if not loan_mgr:
        return api_error('Loan module not available', 500)
    if lid not in loan_applications:
        return api_error('Loan not found', 404)
    
    try:
        data = request.get_json()
        app = loan_mgr.disburse_loan(
            loan_applications[lid],
            data.get('method', 'bank_transfer'),
            data.get('account', 'N/A'),
            data.get('disbursed_by', 'finance_manager')
        )
        loan_applications[lid] = app
        return api_response(app, 'Loan disbursed')
    except Exception as e:
        return api_error(str(e), 400)

@app.route('/api/v3/loans/<lid>/schedule', methods=['GET'])
def get_loan_schedule(lid):
    """Get amortization schedule for loan."""
    if not amortization_calc:
        return api_error('Amortization module not available', 500)
    if lid not in loan_applications:
        return api_error('Loan not found', 404)
    
    app = loan_applications[lid]
    if app['status'] not in [app['STATUS_APPROVED'], app['STATUS_DISBURSED'], app['STATUS_ACTIVE']]:
        return api_error('Schedule only available for approved loans', 400)
    
    try:
        schedule = amortization_calc.generate_schedule(
            app['approved_amount'],
            app['approved_interest_rate'],
            app['approved_term_months']
        )
        return api_response(schedule)
    except Exception as e:
        return api_error(str(e), 500)

@app.route('/api/v3/loans/<lid>/agreement', methods=['GET'])
def get_loan_agreement(lid):
    """Generate and download loan agreement PDF."""
    if not pdf_gen or not amortization_calc:
        return api_error('PDF/amortization module not available', 500)
    if lid not in loan_applications:
        return api_error('Loan not found', 404)
    
    try:
        app = loan_applications[lid]
        cid = app['customer_id']
        customer = customers[cid]
        
        # Generate schedule
        schedule = amortization_calc.generate_schedule(
            app['approved_amount'],
            app['approved_interest_rate'],
            app['approved_term_months']
        )
        
        # Prepare loan data
        loan_data = {
            'loan_id': lid,
            'principal': app['approved_amount'],
            'annual_rate': app['approved_interest_rate'],
            'loan_term_months': app['approved_term_months'],
            'monthly_payment': schedule['summary']['monthly_payment'],
            'total_interest': schedule['summary']['total_interest'],
            'total_paid': schedule['summary']['total_paid'],
            'disbursement_date': app.get('disbursed_at', datetime.now().strftime('%Y-%m-%d')),
            'first_payment_date': (datetime.now() + timedelta(days=30)).strftime('%Y-%m-%d')
        }
        
        # Generate PDF
        pdf_path = pdf_gen.generate_agreement(loan_data, customer, schedule)
        
        # Send file
        return send_file(pdf_path, as_attachment=True, download_name=f'loan_agreement_{lid}.pdf')
    
    except Exception as e:
        return api_error(f'Error generating agreement: {str(e)}', 500)

@app.route('/api/v3/loans/<lid>/eligibility', methods=['POST'])
def check_eligibility(lid):
    """Check if customer is eligible for loan amount."""
    if not loan_mgr:
        return api_error('Loan module not available', 500)
    
    data = request.get_json()
    cid = data.get('customer_id')
    
    if cid not in customers or cid not in credit_scores:
        return api_error('Customer or credit score not found', 404)
    
    score = credit_scores[cid]['score']
    income = float(customers[cid].get('monthly_income', 0))
    loan_amount = float(data.get('loan_amount', 0))
    
    eligibility = loan_mgr.calculate_eligibility(score, income, 0, loan_amount)
    return api_response(eligibility)

# ==================== ERROR HANDLING ====================

@app.errorhandler(404)
def not_found(e):
    return api_error('Not found', 404)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
