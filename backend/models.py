"""
PostgreSQL Database Models using SQLAlchemy
Loan Africa - Complete ORM Models
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from enum import Enum

db = SQLAlchemy()

# ============================================================================
# ENUMS
# ============================================================================

class CustomerStatus(str, Enum):
    ACTIVE = "active"
    INACTIVE = "inactive"
    SUSPENDED = "suspended"
    BLOCKED = "blocked"

class LoanStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    REJECTED = "rejected"
    DISBURSED = "disbursed"
    ACTIVE = "active"
    COMPLETED = "completed"
    DEFAULTED = "defaulted"
    WRITTEN_OFF = "written_off"

class PaymentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REVERSED = "reversed"
    RECONCILED = "reconciled"

class DocumentStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    REJECTED = "rejected"
    EXPIRED = "expired"

# ============================================================================
# OBJECTIVE 1: KYC MODELS
# ============================================================================

class Customer(db.Model):
    """Customer model for KYC."""
    __tablename__ = 'customers'
    
    id = db.Column(db.String(36), primary_key=True)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=True)
    phone = db.Column(db.String(20), unique=True, nullable=False)
    national_id = db.Column(db.String(50), unique=True, nullable=False)
    id_type = db.Column(db.String(50), nullable=False)
    date_of_birth = db.Column(db.Date, nullable=True)
    address = db.Column(db.String(255), nullable=True)
    city = db.Column(db.String(100), nullable=True)
    country = db.Column(db.String(100), default='Zimbabwe')
    status = db.Column(db.String(20), default=CustomerStatus.ACTIVE.value)
    
    # ELAND loan application form - personal details
    title = db.Column(db.String(10), nullable=True)            # Mr / Mrs / Miss / Ms
    alternate_phone = db.Column(db.String(20), nullable=True)
    
    # ELAND loan application form - employment details
    employment_sector = db.Column(db.String(150), nullable=True)   # Ministry / sector
    workplace_address = db.Column(db.String(255), nullable=True)
    occupation = db.Column(db.String(100), nullable=True)
    employment_number = db.Column(db.String(50), nullable=True)
    employment_status = db.Column(db.String(20), nullable=True)    # Permanent / Contract / Intern
    net_salary = db.Column(db.Numeric(12, 2), nullable=True)
    salary_currency = db.Column(db.String(3), default='USD')
    other_income = db.Column(db.Numeric(12, 2), nullable=True)
    
    # ELAND loan application form - banking details
    bank_name = db.Column(db.String(100), nullable=True)
    bank_branch = db.Column(db.String(100), nullable=True)
    account_number = db.Column(db.String(50), nullable=True)
    
    # ELAND loan application form - declaration
    declaration_accepted = db.Column(db.Boolean, default=False)
    declaration_date = db.Column(db.DateTime, nullable=True)
    created_by = db.Column(db.String(150), nullable=True)
    branch_id = db.Column(db.String(36), db.ForeignKey('branches.id'), nullable=True)
    branch = db.relationship('Branch', foreign_keys=[branch_id])

    # AI-Credit: demographics (fairness auditing only, never a model input) and household budget
    gender = db.Column(db.String(10), nullable=True)               # Female / Male
    area_type = db.Column(db.String(10), nullable=True)            # Urban / Rural
    monthly_expenses = db.Column(db.Numeric(12, 2), nullable=True)  # in salary currency

    # AI-Credit: mobile-money telemetry from the MNO API (read-only, HMAC-signed)
    ecocash_txn_freq = db.Column(db.Integer, nullable=True)
    ecocash_avg_balance = db.Column(db.Numeric(12, 2), nullable=True)
    airtime_topup_freq = db.Column(db.Integer, nullable=True)
    location_stability = db.Column(db.Numeric(5, 1), nullable=True)
    telemetry_history = db.Column(db.Text, nullable=True)           # JSON: last 6 months
    telemetry_network = db.Column(db.String(80), nullable=True)
    telemetry_signature = db.Column(db.String(64), nullable=True)
    telemetry_fetched_at = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    kyc_applications = db.relationship('KYCApplication', backref='customer', lazy=True)
    documents = db.relationship('Document', backref='customer', lazy=True)
    loans = db.relationship('Loan', backref='customer', lazy=True)
    payments = db.relationship('Payment', backref='customer', lazy=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        """Return all customer details in the format the frontend expects."""
        def money(value):
            return float(value) if value is not None else None
        
        return {
            'customer_id': self.id,
            'title': self.title,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'name': f"{self.first_name} {self.last_name}",
            'national_id': self.national_id,
            'id_type': self.id_type,
            'date_of_birth': self.date_of_birth.isoformat() if self.date_of_birth else None,
            'address': self.address,
            'city': self.city,
            'country': self.country,
            'phone': self.phone,
            'alternate_phone': self.alternate_phone,
            'email': self.email,
            'employment_sector': self.employment_sector,
            'workplace_address': self.workplace_address,
            'occupation': self.occupation,
            'employment_number': self.employment_number,
            'employment_status': self.employment_status,
            'net_salary': money(self.net_salary),
            'salary_currency': self.salary_currency or 'USD',
            'other_income': money(self.other_income),
            'bank_name': self.bank_name,
            'bank_branch': self.bank_branch,
            'account_number': self.account_number,
            'declaration_accepted': bool(self.declaration_accepted),
            'declaration_date': self.declaration_date.isoformat() if self.declaration_date else None,
            'gender': self.gender,
            'area_type': self.area_type,
            'monthly_expenses': money(self.monthly_expenses),
            'telemetry': {
                'ecocash_txn_freq': self.ecocash_txn_freq,
                'ecocash_avg_balance': money(self.ecocash_avg_balance),
                'airtime_topup_freq': self.airtime_topup_freq,
                'location_stability': float(self.location_stability) if self.location_stability is not None else None,
                'network': self.telemetry_network,
                'fetched_at': self.telemetry_fetched_at.isoformat() + 'Z' if self.telemetry_fetched_at else None,
                'signed': bool(self.telemetry_signature),
            } if self.telemetry_fetched_at else None,
            'status': self.status,
            'created_by': self.created_by,
            'branch_id': self.branch_id,
            'branch_name': self.branch.name if self.branch else None,
            'uploaded_document_types': sorted({d.document_type for d in self.documents if d.status != 'rejected'}),
            'date_created': self.created_at.date().isoformat() if self.created_at else None,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<Customer {self.id}>'

class KYCApplication(db.Model):
    """KYC Application model."""
    __tablename__ = 'kyc_applications'
    
    id = db.Column(db.String(36), primary_key=True)
    customer_id = db.Column(db.String(36), db.ForeignKey('customers.id'), nullable=False)
    application_type = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), default='submitted')
    submission_date = db.Column(db.DateTime, default=datetime.utcnow)
    review_date = db.Column(db.DateTime, nullable=True)
    reviewer_notes = db.Column(db.Text, nullable=True)
    pep_check_result = db.Column(db.String(20), nullable=True)
    sanctions_check_result = db.Column(db.String(20), nullable=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<KYCApplication {self.id}>'

class Document(db.Model):
    """Document model for KYC."""
    __tablename__ = 'documents'
    
    id = db.Column(db.String(36), primary_key=True)
    customer_id = db.Column(db.String(36), db.ForeignKey('customers.id'), nullable=False)
    document_type = db.Column(db.String(100), nullable=False)
    document_number = db.Column(db.String(100), nullable=True)
    status = db.Column(db.String(20), default=DocumentStatus.PENDING.value)
    file_path = db.Column(db.String(255), nullable=True)
    expiry_date = db.Column(db.Date, nullable=True)
    verification_notes = db.Column(db.Text, nullable=True)
    
    # Uploaded file details
    original_filename = db.Column(db.String(255), nullable=True)
    content_type = db.Column(db.String(100), nullable=True)
    file_size = db.Column(db.Integer, nullable=True)
    verified_by = db.Column(db.String(100), nullable=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    uploaded_by = db.Column(db.String(150), nullable=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'document_id': self.id,
            'customer_id': self.customer_id,
            'document_type': self.document_type,
            'document_number': self.document_number,
            'status': self.status,
            'expiry_date': self.expiry_date.isoformat() if self.expiry_date else None,
            'notes': self.verification_notes,
            'original_filename': self.original_filename,
            'content_type': self.content_type,
            'file_size': self.file_size,
            'is_image': (self.content_type or '').startswith('image/'),
            'verified_by': self.verified_by,
            'uploaded_by': self.uploaded_by,
            'verified_at': self.verified_at.isoformat() if self.verified_at else None,
            'uploaded_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<Document {self.id}>'

# ============================================================================
# OBJECTIVE 2: CREDIT SCORING MODELS
# ============================================================================

class CreditScore(db.Model):
    """Credit scoring model."""
    __tablename__ = 'credit_scores'
    
    id = db.Column(db.String(36), primary_key=True)
    customer_id = db.Column(db.String(36), db.ForeignKey('customers.id'), nullable=False)
    score = db.Column(db.Integer, nullable=False)
    rating = db.Column(db.String(20), nullable=False)
    max_loan_amount = db.Column(db.Numeric(12, 2), nullable=False)
    interest_rate = db.Column(db.Numeric(5, 2), nullable=False)
    
    # Scoring factors
    income_score = db.Column(db.Integer, nullable=True)
    employment_score = db.Column(db.Integer, nullable=True)
    age_score = db.Column(db.Integer, nullable=True)
    id_score = db.Column(db.Integer, nullable=True)
    collateral_score = db.Column(db.Integer, nullable=True)
    
    # Risk assessment
    pep_status = db.Column(db.Boolean, default=False)
    sanctions_status = db.Column(db.Boolean, default=False)
    
    # Timestamps
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow)
    valid_until = db.Column(db.DateTime, nullable=True)
    
    def __repr__(self):
        return f'<CreditScore {self.id}>'

# ============================================================================
# OBJECTIVE 3: LOAN MODELS
# ============================================================================

class Loan(db.Model):
    """Loan model."""
    __tablename__ = 'loans'
    
    id = db.Column(db.String(36), primary_key=True)
    customer_id = db.Column(db.String(36), db.ForeignKey('customers.id'), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    currency = db.Column(db.String(3), default='USD')
    term_months = db.Column(db.Integer, nullable=False)
    interest_rate = db.Column(db.Numeric(5, 2), nullable=False)
    status = db.Column(db.String(20), default=LoanStatus.DRAFT.value)
    
    # Dates
    application_date = db.Column(db.DateTime, default=datetime.utcnow)
    approval_date = db.Column(db.DateTime, nullable=True)
    disbursement_date = db.Column(db.DateTime, nullable=True)
    maturity_date = db.Column(db.DateTime, nullable=True)
    completion_date = db.Column(db.DateTime, nullable=True)
    
    # Financial
    total_interest = db.Column(db.Numeric(12, 2), default=0)
    fees = db.Column(db.Numeric(12, 2), default=0)
    total_repayment = db.Column(db.Numeric(12, 2), default=0)
    amount_paid = db.Column(db.Numeric(12, 2), default=0)
    outstanding_balance = db.Column(db.Numeric(12, 2), default=0)
    
    # Collateral & purpose
    collateral_value = db.Column(db.Numeric(12, 2), nullable=True)
    collateral_type = db.Column(db.String(100), nullable=True)
    loan_purpose = db.Column(db.String(255), nullable=True)
    
    # ELAND form - "For and on behalf of ELAND" section
    reviewed_by = db.Column(db.String(100), nullable=True)      # Reviewed and verified by
    approved_by = db.Column(db.String(100), nullable=True)      # Approving officer
    applied_by = db.Column(db.String(150), nullable=True)       # staff who captured the application
    reviewed_by_id = db.Column(db.String(36), nullable=True)
    approved_by_id = db.Column(db.String(36), nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    rejected_by = db.Column(db.String(150), nullable=True)
    disbursed_by = db.Column(db.String(150), nullable=True)
    branch_id = db.Column(db.String(36), db.ForeignKey('branches.id'), nullable=True)
    branch = db.relationship('Branch', foreign_keys=[branch_id])
    
    # Loan product and the terms copied from it when the loan was created
    # (so changing a product later never changes loans already given)
    product_id = db.Column(db.String(36), db.ForeignKey('loan_products.id'), nullable=True)
    product = db.relationship('LoanProduct', foreign_keys=[product_id])
    admin_fee_rate = db.Column(db.Numeric(6, 4), nullable=True)      # e.g. 0.0200 = 2%
    penalty_rate = db.Column(db.Numeric(6, 2), nullable=True)        # % per month on overdue instalments
    penalty_grace_days = db.Column(db.Integer, nullable=True)
    default_days = db.Column(db.Integer, nullable=True)
    
    # Credit assessment at application (and when re-scored before approval)
    credit_score = db.Column(db.Integer, nullable=True)                 # 0 - 1000
    risk_rating = db.Column(db.String(20), nullable=True)               # Low, Medium, High, Very High
    score_recommendation = db.Column(db.String(60), nullable=True)
    score_details = db.Column(db.Text, nullable=True)                   # JSON: factors, points and reasons
    default_probability = db.Column(db.Numeric(6, 4), nullable=True)    # from the machine learning model, if trained
    scored_at = db.Column(db.DateTime, nullable=True)
    decision_notes = db.Column(db.Text, nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)

    # AI-Credit assessment (XGBoost PD, SHAP reasons, Isolation Forest, STP route)
    ai_score = db.Column(db.Integer, nullable=True)                     # 0 - 1000
    ai_pd = db.Column(db.Numeric(6, 4), nullable=True)
    ai_band = db.Column(db.String(20), nullable=True)
    ai_route = db.Column(db.String(30), nullable=True)                  # AUTO_APPROVE, REFER, REFER_FRAUD, BLOCK_AML, DECLINE_RECOMMENDED
    fraud_suspected = db.Column(db.Boolean, nullable=True)
    anomaly_score = db.Column(db.Numeric(6, 4), nullable=True)
    aml_status = db.Column(db.String(12), nullable=True)                # clear / potential / hit
    ai_details = db.Column(db.Text, nullable=True)                      # JSON: drivers, tips, checks, features
    ai_scored_at = db.Column(db.DateTime, nullable=True)
    
    # Disbursement details
    disbursement_method = db.Column(db.String(50), nullable=True)   # bank, ecocash, cash, cheque
    disbursement_reference = db.Column(db.String(100), nullable=True)
    
    # Payment tracking
    last_payment_date = db.Column(db.DateTime, nullable=True)
    next_payment_due = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    payment_schedule = db.relationship('PaymentSchedule', backref='loan', lazy=True, cascade='all, delete-orphan')
    payments = db.relationship('Payment', backref='loan', lazy=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Loan {self.id}>'

class PaymentSchedule(db.Model):
    """Payment schedule/amortization model."""
    __tablename__ = 'payment_schedules'
    
    id = db.Column(db.String(36), primary_key=True)
    loan_id = db.Column(db.String(36), db.ForeignKey('loans.id'), nullable=False)
    payment_number = db.Column(db.Integer, nullable=False)
    due_date = db.Column(db.DateTime, nullable=False)
    principal_payment = db.Column(db.Numeric(12, 2), nullable=False)
    interest_payment = db.Column(db.Numeric(12, 2), nullable=False)
    total_payment = db.Column(db.Numeric(12, 2), nullable=False)
    outstanding_balance = db.Column(db.Numeric(12, 2), nullable=False)
    status = db.Column(db.String(20), default='pending')
    
    # Actual payment info
    actual_payment_date = db.Column(db.DateTime, nullable=True)
    actual_payment_amount = db.Column(db.Numeric(12, 2), nullable=True)   # paid towards this instalment
    
    # Penalty interest charged on this instalment while it is overdue
    penalty_amount = db.Column(db.Numeric(12, 2), default=0)
    penalty_paid = db.Column(db.Numeric(12, 2), default=0)
    penalty_periods = db.Column(db.Integer, default=0)                   # 30-day periods already charged
    
    # Accounting for interest on this instalment
    interest_accrued = db.Column(db.Numeric(12, 2), nullable=True)      # posted to interest receivable when due
    interest_prepaid = db.Column(db.Numeric(12, 2), default=0)          # paid before it fell due (straight to income)
    interest_settled = db.Column(db.Numeric(12, 2), default=0)          # paid against the receivable
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<PaymentSchedule {self.id}>'

# ============================================================================
# OBJECTIVE 4: PAYMENT MODELS
# ============================================================================

class Payment(db.Model):
    """Payment model."""
    __tablename__ = 'payments'
    
    id = db.Column(db.String(36), primary_key=True)
    loan_id = db.Column(db.String(36), db.ForeignKey('loans.id'), nullable=False)
    customer_id = db.Column(db.String(36), db.ForeignKey('customers.id'), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    currency = db.Column(db.String(3), default='USD')
    method = db.Column(db.String(50), nullable=False)  # ecocash, telecash, netone, bank, cash, cheque
    status = db.Column(db.String(20), default=PaymentStatus.PENDING.value)
    
    # Payment details
    reference = db.Column(db.String(100), nullable=True)
    phone_number = db.Column(db.String(20), nullable=True)
    bank_account = db.Column(db.String(50), nullable=True)
    bank_name = db.Column(db.String(100), nullable=True)
    paid_by = db.Column(db.String(150), nullable=True)            # person who made the payment
    branch_id = db.Column(db.String(36), db.ForeignKey('branches.id'), nullable=True)
    branch = db.relationship('Branch', foreign_keys=[branch_id])
    employer_name = db.Column(db.String(150), nullable=True)      # payroll deductions
    employment_number = db.Column(db.String(50), nullable=True)   # payroll deductions
    import_batch = db.Column(db.String(40), nullable=True)        # set when imported from a file
    # What the customer actually handed over (may differ from the loan currency)
    received_amount = db.Column(db.Numeric(14, 2), nullable=True)
    received_currency = db.Column(db.String(3), nullable=True)
    exchange_rate = db.Column(db.Numeric(18, 6), nullable=True)   # ZiG per 1 USD used for the conversion
    cheque_number = db.Column(db.String(50), nullable=True)
    
    # Dates
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    completed_at = db.Column(db.DateTime, nullable=True)
    expected_settlement = db.Column(db.DateTime, nullable=True)
    
    # Reconciliation
    reconciled = db.Column(db.Boolean, default=False)
    reconciliation_date = db.Column(db.DateTime, nullable=True)
    
    # Receipting and allocation
    payment_date = db.Column(db.Date, nullable=True)
    receipt_number = db.Column(db.String(30), nullable=True)
    received_by = db.Column(db.String(100), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    allocation = db.Column(db.Text, nullable=True)        # JSON: how the payment was split
    
    # Reversal
    reversal_reason = db.Column(db.Text, nullable=True)
    reversed_by = db.Column(db.String(100), nullable=True)
    reversed_at = db.Column(db.DateTime, nullable=True)
    
    # Relationships
    reconciliation_records = db.relationship('ReconciliationRecord', backref='payment', lazy=True)
    
    def __repr__(self):
        return f'<Payment {self.id}>'

class ReconciliationRecord(db.Model):
    """Payment reconciliation model."""
    __tablename__ = 'reconciliation_records'
    
    id = db.Column(db.String(36), primary_key=True)
    payment_id = db.Column(db.String(36), db.ForeignKey('payments.id'), nullable=False)
    reconciliation_date = db.Column(db.DateTime, default=datetime.utcnow)
    statement_type = db.Column(db.String(50), nullable=False)  # bank, ecocash, telecash, netone
    statement_reference = db.Column(db.String(100), nullable=True)
    matched = db.Column(db.Boolean, default=False)
    match_date = db.Column(db.DateTime, nullable=True)
    
    def __repr__(self):
        return f'<ReconciliationRecord {self.id}>'

# ============================================================================
# OBJECTIVE 5: ANALYTICS & REPORTING MODELS
# ============================================================================

class AnalyticsSnapshot(db.Model):
    """Snapshot of analytics for historical tracking."""
    __tablename__ = 'analytics_snapshots'
    
    id = db.Column(db.String(36), primary_key=True)
    snapshot_date = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Portfolio metrics
    total_loans = db.Column(db.Integer, default=0)
    total_portfolio_value = db.Column(db.Numeric(14, 2), default=0)
    active_loans = db.Column(db.Integer, default=0)
    completed_loans = db.Column(db.Integer, default=0)
    defaulted_loans = db.Column(db.Integer, default=0)
    outstanding_balance = db.Column(db.Numeric(14, 2), default=0)
    
    # PAR metrics
    par_30_amount = db.Column(db.Numeric(14, 2), default=0)
    par_60_amount = db.Column(db.Numeric(14, 2), default=0)
    par_90_amount = db.Column(db.Numeric(14, 2), default=0)
    par_30_ratio = db.Column(db.Numeric(5, 2), default=0)
    par_90_ratio = db.Column(db.Numeric(5, 2), default=0)
    
    # Financial metrics
    total_revenue = db.Column(db.Numeric(14, 2), default=0)
    total_losses = db.Column(db.Numeric(14, 2), default=0)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<AnalyticsSnapshot {self.id}>'

class Report(db.Model):
    """Generated reports storage."""
    __tablename__ = 'reports'
    
    id = db.Column(db.String(36), primary_key=True)
    report_type = db.Column(db.String(50), nullable=False)  # par, executive, operational, financial, risk
    period_start = db.Column(db.DateTime, nullable=False)
    period_end = db.Column(db.DateTime, nullable=False)
    content = db.Column(db.Text, nullable=True)
    
    # Metrics stored as JSON
    metrics = db.Column(db.JSON, nullable=True)
    
    # Timestamps
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<Report {self.id}>'

# ============================================================================
# ENHANCED FEATURES MODELS
# ============================================================================

class FinancialProfile(db.Model):
    """Customer financial profile for loan capacity analysis."""
    __tablename__ = 'financial_profiles'
    
    id = db.Column(db.String(36), primary_key=True)
    customer_id = db.Column(db.String(36), db.ForeignKey('customers.id'), nullable=False, unique=True)
    
    # Income
    monthly_income = db.Column(db.Numeric(12, 2), nullable=False)
    secondary_income = db.Column(db.Numeric(12, 2), default=0)
    income_stability = db.Column(db.String(20), default='stable')
    
    # Assets
    liquid_assets = db.Column(db.Numeric(12, 2), default=0)
    collateral_value = db.Column(db.Numeric(12, 2), default=0)
    savings = db.Column(db.Numeric(12, 2), default=0)
    total_assets = db.Column(db.Numeric(12, 2), default=0)
    
    # Liabilities
    existing_loans = db.Column(db.Numeric(12, 2), default=0)
    credit_obligations = db.Column(db.Numeric(12, 2), default=0)
    rental_housing = db.Column(db.Numeric(12, 2), default=0)
    utilities = db.Column(db.Numeric(12, 2), default=0)
    dependents_support = db.Column(db.Numeric(12, 2), default=0)
    total_liabilities = db.Column(db.Numeric(12, 2), default=0)
    
    # Net worth
    net_worth = db.Column(db.Numeric(12, 2), default=0)
    
    # DTI metrics
    total_dti_ratio = db.Column(db.Numeric(5, 2), default=0)
    housing_ratio = db.Column(db.Numeric(5, 2), default=0)
    dti_health = db.Column(db.String(20), default='fair')
    dti_score = db.Column(db.Integer, default=50)
    
    # Timestamps
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<FinancialProfile {self.id}>'

class LoanPerformance(db.Model):
    """Loan performance tracking and monitoring."""
    __tablename__ = 'loan_performance'
    
    id = db.Column(db.String(36), primary_key=True)
    loan_id = db.Column(db.String(36), db.ForeignKey('loans.id'), nullable=False, unique=True)
    
    # Performance metrics
    on_time_payments = db.Column(db.Integer, default=0)
    late_payments = db.Column(db.Integer, default=0)
    missed_payments = db.Column(db.Integer, default=0)
    payment_rate = db.Column(db.Numeric(5, 2), default=0)
    
    # Health score
    health_score = db.Column(db.Integer, default=100)
    health_status = db.Column(db.String(20), default='excellent')
    
    # Risk assessment
    default_probability = db.Column(db.Numeric(5, 2), default=0)
    risk_level = db.Column(db.String(20), default='low')
    
    # Days past due
    days_overdue = db.Column(db.Integer, default=0)
    par_status = db.Column(db.String(20), nullable=True)  # PAR 30/60/90
    
    # Timestamps
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<LoanPerformance {self.id}>'

# ============================================================================
# AUDIT & LOGGING MODELS
# ============================================================================

class AuditLog(db.Model):
    """Audit log for all system actions."""
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.String(36), primary_key=True)
    action = db.Column(db.String(100), nullable=False)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.String(36), nullable=False)
    user_id = db.Column(db.String(36), nullable=True)
    user_name = db.Column(db.String(150), nullable=True)
    details = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    
    # Timestamp
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Tamper evidence: each entry carries the SHA-256 of the previous one
    chain_seq = db.Column(db.Integer, nullable=True, index=True)
    prev_hash = db.Column(db.String(64), nullable=True)
    entry_hash = db.Column(db.String(64), nullable=True)
    
    def __repr__(self):
        return f'<AuditLog {self.id}>'


# ============================================================================
# BRANCHES & STAFF ACCOUNTS
# ============================================================================

class Branch(db.Model):
    """An ELAND office where staff work and customers are served."""
    __tablename__ = 'branches'
    
    id = db.Column(db.String(36), primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    code = db.Column(db.String(10), unique=True, nullable=False)     # e.g. HRE, BYO
    address = db.Column(db.String(255), nullable=True)
    city = db.Column(db.String(100), nullable=True)
    phone = db.Column(db.String(30), nullable=True)
    email = db.Column(db.String(120), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    is_all_branches = db.Column(db.Boolean, default=False)   # staff here can see every branch
    created_by = db.Column(db.String(150), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'branch_id': self.id,
            'is_all_branches': bool(self.is_all_branches),
            'name': self.name,
            'code': self.code,
            'address': self.address,
            'city': self.city,
            'phone': self.phone,
            'email': self.email,
            'is_active': bool(self.is_active),
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<Branch {self.code}>'


class StaffUser(db.Model):
    """Staff member who can log in to the system."""
    __tablename__ = 'staff_users'
    
    id = db.Column(db.String(36), primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(120), nullable=True)
    phone = db.Column(db.String(20), nullable=True)
    role = db.Column(db.String(50), nullable=False)
    branch = db.Column(db.String(100), nullable=True)             # old free-text branch (kept for history)
    branch_id = db.Column(db.String(36), db.ForeignKey('branches.id'), nullable=True)
    branch_ref = db.relationship('Branch', foreign_keys=[branch_id])
    password_hash = db.Column(db.String(255), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    must_change_password = db.Column(db.Boolean, default=True)
    token_version = db.Column(db.Integer, default=0)        # bumped to sign the user out everywhere
    failed_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime, nullable=True)
    last_login = db.Column(db.DateTime, nullable=True)
    created_by = db.Column(db.String(150), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'user_id': self.id,
            'username': self.username,
            'full_name': self.full_name,
            'email': self.email,
            'phone': self.phone,
            'role': self.role,
            'branch_id': self.branch_id,
            'branch': self.branch_ref.name if self.branch_ref else None,
            'branch_code': self.branch_ref.code if self.branch_ref else None,
            'is_active': bool(self.is_active),
            'must_change_password': bool(self.must_change_password),
            'locked': bool(self.locked_until and self.locked_until > datetime.utcnow()),
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'created_by': self.created_by,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<StaffUser {self.username}>'


class CustomerTransfer(db.Model):
    """Request to move a customer to another branch."""
    __tablename__ = 'customer_transfers'
    
    id = db.Column(db.String(36), primary_key=True)
    customer_id = db.Column(db.String(36), db.ForeignKey('customers.id'), nullable=False)
    from_branch_id = db.Column(db.String(36), db.ForeignKey('branches.id'), nullable=True)
    to_branch_id = db.Column(db.String(36), db.ForeignKey('branches.id'), nullable=False)
    reason = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), default='pending')     # pending, approved, rejected, cancelled
    requested_by = db.Column(db.String(150), nullable=True)
    requested_by_id = db.Column(db.String(36), nullable=True)
    decided_by = db.Column(db.String(150), nullable=True)
    decided_at = db.Column(db.DateTime, nullable=True)
    decision_notes = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    customer = db.relationship('Customer', foreign_keys=[customer_id])
    from_branch = db.relationship('Branch', foreign_keys=[from_branch_id])
    to_branch = db.relationship('Branch', foreign_keys=[to_branch_id])
    
    def to_dict(self):
        c = self.customer
        return {
            'transfer_id': self.id,
            'customer_id': self.customer_id,
            'customer_name': f"{c.first_name} {c.last_name}" if c else None,
            'national_id': c.national_id if c else None,
            'from_branch_id': self.from_branch_id,
            'from_branch': self.from_branch.name if self.from_branch else 'No branch',
            'to_branch_id': self.to_branch_id,
            'to_branch': self.to_branch.name if self.to_branch else None,
            'reason': self.reason,
            'status': self.status,
            'requested_by': self.requested_by,
            'requested_by_id': self.requested_by_id,
            'decided_by': self.decided_by,
            'decided_at': self.decided_at.isoformat() if self.decided_at else None,
            'decision_notes': self.decision_notes,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class ExchangeRate(db.Model):
    """Daily exchange rate: how many ZiG for 1 USD."""
    __tablename__ = 'exchange_rates'
    
    id = db.Column(db.String(36), primary_key=True)
    rate_date = db.Column(db.Date, unique=True, nullable=False)
    zig_per_usd = db.Column(db.Numeric(18, 6), nullable=False)
    source = db.Column(db.String(100), nullable=True)      # e.g. RBZ interbank rate
    notes = db.Column(db.Text, nullable=True)
    entered_by = db.Column(db.String(150), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'rate_id': self.id,
            'rate_date': self.rate_date.isoformat(),
            'zig_per_usd': float(self.zig_per_usd),
            'usd_per_zig': round(1 / float(self.zig_per_usd), 8) if self.zig_per_usd else None,
            'source': self.source,
            'notes': self.notes,
            'entered_by': self.entered_by,
            'updated_at': (self.updated_at or self.created_at).isoformat() if (self.updated_at or self.created_at) else None
        }


# ============================================================================
# ACCOUNTING: CHART OF ACCOUNTS
# ============================================================================

class GLAccount(db.Model):
    """General ledger account."""
    __tablename__ = 'gl_accounts'
    
    code = db.Column(db.String(10), primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    account_type = db.Column(db.String(20), nullable=False)      # ASSET, LIABILITY, EQUITY, INCOME, EXPENSE
    parent_code = db.Column(db.String(10), nullable=True)
    is_header = db.Column(db.Boolean, default=False)
    currency = db.Column(db.String(5), default='Multi')          # USD, ZiG or Multi (holds both)
    manual_allowed = db.Column(db.Boolean, default=True)
    disabled = db.Column(db.Boolean, default=False)
    system_use = db.Column(db.String(255), nullable=True)
    notes = db.Column(db.Text, nullable=True)
    product_id = db.Column(db.String(36), nullable=True)          # set for loan product accounts
    created_by = db.Column(db.String(150), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'code': self.code, 'name': self.name, 'account_type': self.account_type,
            'parent_code': self.parent_code, 'is_header': bool(self.is_header), 'currency': self.currency,
            'manual_allowed': bool(self.manual_allowed), 'disabled': bool(self.disabled),
            'system_use': self.system_use, 'notes': self.notes, 'product_id': self.product_id
        }


class AccountRole(db.Model):
    """Which GL account the system uses for each automatic posting (e.g. cash_usd -> 1113)."""
    __tablename__ = 'gl_account_roles'
    
    role = db.Column(db.String(50), primary_key=True)
    account_code = db.Column(db.String(10), nullable=False)
    updated_by = db.Column(db.String(150), nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ============================================================================
# LOAN PRODUCTS
# ============================================================================

class LoanProduct(db.Model):
    """A loan product with its own limits, pricing and loan accounts."""
    __tablename__ = 'loan_products'
    
    id = db.Column(db.String(36), primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    currencies = db.Column(db.String(20), default='USD')          # "USD", "ZiG" or "USD,ZiG"
    min_amount_usd = db.Column(db.Numeric(14, 2), nullable=True)
    max_amount_usd = db.Column(db.Numeric(14, 2), nullable=True)
    min_amount_zig = db.Column(db.Numeric(16, 2), nullable=True)
    max_amount_zig = db.Column(db.Numeric(16, 2), nullable=True)
    min_term = db.Column(db.Integer, default=1)
    max_term = db.Column(db.Integer, default=12)
    default_term = db.Column(db.Integer, nullable=True)
    interest_rate = db.Column(db.Numeric(6, 2), nullable=False)     # default % per annum
    min_interest_rate = db.Column(db.Numeric(6, 2), nullable=True)
    max_interest_rate = db.Column(db.Numeric(6, 2), nullable=True)
    admin_fee_rate = db.Column(db.Numeric(6, 2), default=2)         # % of amount disbursed
    penalty_rate = db.Column(db.Numeric(6, 2), default=5)           # % per month on overdue instalments
    penalty_grace_days = db.Column(db.Integer, default=0)
    default_days = db.Column(db.Integer, default=15)
    max_salary_share = db.Column(db.Numeric(5, 2), default=40)      # affordability guideline, % of net salary
    eligible_employment = db.Column(db.String(100), default='Permanent,Contract,Intern')
    gl_header_code = db.Column(db.String(10), nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_by = db.Column(db.String(150), nullable=True)
    updated_by = db.Column(db.String(150), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def currency_list(self):
        return [c for c in (self.currencies or '').split(',') if c]
    
    def to_dict(self):
        def num(value):
            return float(value) if value is not None else None
        return {
            'product_id': self.id, 'code': self.code, 'name': self.name, 'description': self.description,
            'currencies': self.currency_list(),
            'min_amount_usd': num(self.min_amount_usd), 'max_amount_usd': num(self.max_amount_usd),
            'min_amount_zig': num(self.min_amount_zig), 'max_amount_zig': num(self.max_amount_zig),
            'min_term': self.min_term, 'max_term': self.max_term, 'default_term': self.default_term,
            'interest_rate': num(self.interest_rate), 'min_interest_rate': num(self.min_interest_rate),
            'max_interest_rate': num(self.max_interest_rate), 'admin_fee_rate': num(self.admin_fee_rate),
            'penalty_rate': num(self.penalty_rate), 'penalty_grace_days': self.penalty_grace_days,
            'default_days': self.default_days, 'max_salary_share': num(self.max_salary_share),
            'eligible_employment': [e for e in (self.eligible_employment or '').split(',') if e],
            'gl_header_code': self.gl_header_code, 'is_active': bool(self.is_active),
            'created_by': self.created_by, 'updated_by': self.updated_by,
            'updated_at': (self.updated_at or self.created_at).isoformat() if (self.updated_at or self.created_at) else None
        }


# ============================================================================
# ACCOUNTING: JOURNALS
# ============================================================================

class SystemSetting(db.Model):
    __tablename__ = 'system_settings'
    key = db.Column(db.String(50), primary_key=True)
    value = db.Column(db.String(255), nullable=True)
    updated_by = db.Column(db.String(150), nullable=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Journal(db.Model):
    """A balanced journal entry (debits = credits in each currency)."""
    __tablename__ = 'journals'
    
    id = db.Column(db.String(36), primary_key=True)
    number = db.Column(db.String(20), unique=True, nullable=False)       # JNL-000001
    entry_date = db.Column(db.Date, nullable=False)
    description = db.Column(db.String(255), nullable=False)
    reference = db.Column(db.String(100), nullable=True)
    source = db.Column(db.String(30), nullable=False)                    # disbursement, interest, penalty, payment, reversal, manual
    loan_id = db.Column(db.String(36), nullable=True)
    payment_id = db.Column(db.String(36), nullable=True)
    branch_id = db.Column(db.String(36), nullable=True)
    status = db.Column(db.String(20), default='posted')                  # posted, reversed
    reverses_id = db.Column(db.String(36), nullable=True)                # this journal reverses that one
    reversed_by_id = db.Column(db.String(36), nullable=True)
    reversal_reason = db.Column(db.Text, nullable=True)
    created_by = db.Column(db.String(150), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    lines = db.relationship('JournalLine', backref='journal', lazy=True, cascade='all, delete-orphan',
                            order_by='JournalLine.line_no')


class JournalLine(db.Model):
    __tablename__ = 'journal_lines'
    
    id = db.Column(db.String(36), primary_key=True)
    journal_id = db.Column(db.String(36), db.ForeignKey('journals.id'), nullable=False)
    line_no = db.Column(db.Integer, nullable=False)
    account_code = db.Column(db.String(10), nullable=False)
    currency = db.Column(db.String(3), nullable=False)
    debit = db.Column(db.Numeric(16, 2), default=0)
    credit = db.Column(db.Numeric(16, 2), default=0)
    exchange_rate = db.Column(db.Numeric(18, 6), nullable=True)         # ZiG per USD on the entry date
    debit_usd = db.Column(db.Numeric(16, 2), nullable=True)             # USD equivalent for combined reports
    credit_usd = db.Column(db.Numeric(16, 2), nullable=True)
    description = db.Column(db.String(255), nullable=True)
    branch_id = db.Column(db.String(36), nullable=True)
