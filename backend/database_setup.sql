-- ============================================================================
-- ZIMBABWE MICROLENDING SYSTEM - POSTGRESQL DATABASE SETUP
-- ============================================================================
-- This script creates all necessary tables and indexes
-- Run this after creating the database and user
-- ============================================================================

-- ============================================================================
-- CREATE SCHEMA
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS microlending;

-- Set search path
SET search_path TO microlending;

-- ============================================================================
-- OBJECTIVE 1: KYC TABLES
-- ============================================================================

-- Customers table
CREATE TABLE IF NOT EXISTS customers (
    id VARCHAR(36) PRIMARY KEY,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    email VARCHAR(120) UNIQUE,
    phone VARCHAR(20) NOT NULL UNIQUE,
    national_id VARCHAR(50) NOT NULL UNIQUE,
    id_type VARCHAR(50) NOT NULL,
    date_of_birth DATE,
    address VARCHAR(255),
    city VARCHAR(100),
    country VARCHAR(100) DEFAULT 'Zimbabwe',
    status VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT customer_status_check CHECK (status IN ('active', 'inactive', 'suspended', 'blocked'))
);

CREATE INDEX idx_customers_phone ON customers(phone);
CREATE INDEX idx_customers_national_id ON customers(national_id);
CREATE INDEX idx_customers_status ON customers(status);

-- KYC Applications table
CREATE TABLE IF NOT EXISTS kyc_applications (
    id VARCHAR(36) PRIMARY KEY,
    customer_id VARCHAR(36) NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    application_type VARCHAR(50) NOT NULL,
    status VARCHAR(20) DEFAULT 'submitted',
    submission_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    review_date TIMESTAMP,
    reviewer_notes TEXT,
    pep_check_result VARCHAR(20),
    sanctions_check_result VARCHAR(20),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_kyc_customer_id ON kyc_applications(customer_id);
CREATE INDEX idx_kyc_status ON kyc_applications(status);

-- Documents table
CREATE TABLE IF NOT EXISTS documents (
    id VARCHAR(36) PRIMARY KEY,
    customer_id VARCHAR(36) NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    document_type VARCHAR(100) NOT NULL,
    document_number VARCHAR(100),
    status VARCHAR(20) DEFAULT 'pending',
    file_path VARCHAR(255),
    expiry_date DATE,
    verification_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT document_status_check CHECK (status IN ('pending', 'verified', 'rejected', 'expired'))
);

CREATE INDEX idx_documents_customer_id ON documents(customer_id);
CREATE INDEX idx_documents_status ON documents(status);

-- ============================================================================
-- OBJECTIVE 2: CREDIT SCORING TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS credit_scores (
    id VARCHAR(36) PRIMARY KEY,
    customer_id VARCHAR(36) NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    score INTEGER NOT NULL,
    rating VARCHAR(20) NOT NULL,
    max_loan_amount NUMERIC(12,2) NOT NULL,
    interest_rate NUMERIC(5,2) NOT NULL,
    income_score INTEGER,
    employment_score INTEGER,
    age_score INTEGER,
    id_score INTEGER,
    collateral_score INTEGER,
    pep_status BOOLEAN DEFAULT FALSE,
    sanctions_status BOOLEAN DEFAULT FALSE,
    calculated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    valid_until TIMESTAMP,
    CONSTRAINT rating_check CHECK (rating IN ('Very High', 'High', 'Medium', 'Low'))
);

CREATE INDEX idx_credit_scores_customer_id ON credit_scores(customer_id);
CREATE INDEX idx_credit_scores_calculated_at ON credit_scores(calculated_at);

-- ============================================================================
-- OBJECTIVE 3: LOAN TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS loans (
    id VARCHAR(36) PRIMARY KEY,
    customer_id VARCHAR(36) NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    amount NUMERIC(12,2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'ZWL',
    term_months INTEGER NOT NULL,
    interest_rate NUMERIC(5,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'draft',
    application_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    approval_date TIMESTAMP,
    disbursement_date TIMESTAMP,
    maturity_date TIMESTAMP,
    completion_date TIMESTAMP,
    total_interest NUMERIC(12,2) DEFAULT 0,
    fees NUMERIC(12,2) DEFAULT 0,
    total_repayment NUMERIC(12,2) DEFAULT 0,
    amount_paid NUMERIC(12,2) DEFAULT 0,
    outstanding_balance NUMERIC(12,2) DEFAULT 0,
    collateral_value NUMERIC(12,2),
    collateral_type VARCHAR(100),
    loan_purpose VARCHAR(255),
    last_payment_date TIMESTAMP,
    next_payment_due TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT loan_status_check CHECK (status IN ('draft', 'submitted', 'approved', 'rejected', 'disbursed', 'active', 'completed', 'defaulted', 'written_off'))
);

CREATE INDEX idx_loans_customer_id ON loans(customer_id);
CREATE INDEX idx_loans_status ON loans(status);
CREATE INDEX idx_loans_disbursement_date ON loans(disbursement_date);

-- Payment Schedule table
CREATE TABLE IF NOT EXISTS payment_schedules (
    id VARCHAR(36) PRIMARY KEY,
    loan_id VARCHAR(36) NOT NULL REFERENCES loans(id) ON DELETE CASCADE,
    payment_number INTEGER NOT NULL,
    due_date TIMESTAMP NOT NULL,
    principal_payment NUMERIC(12,2) NOT NULL,
    interest_payment NUMERIC(12,2) NOT NULL,
    total_payment NUMERIC(12,2) NOT NULL,
    outstanding_balance NUMERIC(12,2) NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    actual_payment_date TIMESTAMP,
    actual_payment_amount NUMERIC(12,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_payment_schedules_loan_id ON payment_schedules(loan_id);
CREATE INDEX idx_payment_schedules_due_date ON payment_schedules(due_date);

-- ============================================================================
-- OBJECTIVE 4: PAYMENT TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS payments (
    id VARCHAR(36) PRIMARY KEY,
    loan_id VARCHAR(36) NOT NULL REFERENCES loans(id) ON DELETE CASCADE,
    customer_id VARCHAR(36) NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    amount NUMERIC(12,2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'ZWL',
    method VARCHAR(50) NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',
    reference VARCHAR(100),
    phone_number VARCHAR(20),
    bank_account VARCHAR(50),
    cheque_number VARCHAR(50),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMP,
    expected_settlement TIMESTAMP,
    reconciled BOOLEAN DEFAULT FALSE,
    reconciliation_date TIMESTAMP,
    CONSTRAINT payment_status_check CHECK (status IN ('pending', 'processing', 'completed', 'failed', 'reversed', 'reconciled')),
    CONSTRAINT payment_method_check CHECK (method IN ('ecocash', 'telecash', 'netone_money', 'bank_transfer', 'cash', 'cheque'))
);

CREATE INDEX idx_payments_loan_id ON payments(loan_id);
CREATE INDEX idx_payments_customer_id ON payments(customer_id);
CREATE INDEX idx_payments_status ON payments(status);
CREATE INDEX idx_payments_created_at ON payments(created_at);

-- Reconciliation Records table
CREATE TABLE IF NOT EXISTS reconciliation_records (
    id VARCHAR(36) PRIMARY KEY,
    payment_id VARCHAR(36) NOT NULL REFERENCES payments(id) ON DELETE CASCADE,
    reconciliation_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    statement_type VARCHAR(50) NOT NULL,
    statement_reference VARCHAR(100),
    matched BOOLEAN DEFAULT FALSE,
    match_date TIMESTAMP
);

CREATE INDEX idx_reconciliation_payment_id ON reconciliation_records(payment_id);

-- ============================================================================
-- OBJECTIVE 5: ANALYTICS TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS analytics_snapshots (
    id VARCHAR(36) PRIMARY KEY,
    snapshot_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    total_loans INTEGER DEFAULT 0,
    total_portfolio_value NUMERIC(14,2) DEFAULT 0,
    active_loans INTEGER DEFAULT 0,
    completed_loans INTEGER DEFAULT 0,
    defaulted_loans INTEGER DEFAULT 0,
    outstanding_balance NUMERIC(14,2) DEFAULT 0,
    par_30_amount NUMERIC(14,2) DEFAULT 0,
    par_60_amount NUMERIC(14,2) DEFAULT 0,
    par_90_amount NUMERIC(14,2) DEFAULT 0,
    par_30_ratio NUMERIC(5,2) DEFAULT 0,
    par_90_ratio NUMERIC(5,2) DEFAULT 0,
    total_revenue NUMERIC(14,2) DEFAULT 0,
    total_losses NUMERIC(14,2) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_analytics_snapshot_date ON analytics_snapshots(snapshot_date);

-- Reports table
CREATE TABLE IF NOT EXISTS reports (
    id VARCHAR(36) PRIMARY KEY,
    report_type VARCHAR(50) NOT NULL,
    period_start TIMESTAMP NOT NULL,
    period_end TIMESTAMP NOT NULL,
    content TEXT,
    metrics JSONB,
    generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_reports_report_type ON reports(report_type);
CREATE INDEX idx_reports_generated_at ON reports(generated_at);

-- ============================================================================
-- ENHANCED FEATURES TABLES
-- ============================================================================

CREATE TABLE IF NOT EXISTS financial_profiles (
    id VARCHAR(36) PRIMARY KEY,
    customer_id VARCHAR(36) NOT NULL REFERENCES customers(id) ON DELETE CASCADE UNIQUE,
    monthly_income NUMERIC(12,2) NOT NULL,
    secondary_income NUMERIC(12,2) DEFAULT 0,
    income_stability VARCHAR(20) DEFAULT 'stable',
    liquid_assets NUMERIC(12,2) DEFAULT 0,
    collateral_value NUMERIC(12,2) DEFAULT 0,
    savings NUMERIC(12,2) DEFAULT 0,
    total_assets NUMERIC(12,2) DEFAULT 0,
    existing_loans NUMERIC(12,2) DEFAULT 0,
    credit_obligations NUMERIC(12,2) DEFAULT 0,
    rental_housing NUMERIC(12,2) DEFAULT 0,
    utilities NUMERIC(12,2) DEFAULT 0,
    dependents_support NUMERIC(12,2) DEFAULT 0,
    total_liabilities NUMERIC(12,2) DEFAULT 0,
    net_worth NUMERIC(12,2) DEFAULT 0,
    total_dti_ratio NUMERIC(5,2) DEFAULT 0,
    housing_ratio NUMERIC(5,2) DEFAULT 0,
    dti_health VARCHAR(20) DEFAULT 'fair',
    dti_score INTEGER DEFAULT 50,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_financial_profiles_customer_id ON financial_profiles(customer_id);

-- Loan Performance table
CREATE TABLE IF NOT EXISTS loan_performance (
    id VARCHAR(36) PRIMARY KEY,
    loan_id VARCHAR(36) NOT NULL REFERENCES loans(id) ON DELETE CASCADE UNIQUE,
    on_time_payments INTEGER DEFAULT 0,
    late_payments INTEGER DEFAULT 0,
    missed_payments INTEGER DEFAULT 0,
    payment_rate NUMERIC(5,2) DEFAULT 0,
    health_score INTEGER DEFAULT 100,
    health_status VARCHAR(20) DEFAULT 'excellent',
    default_probability NUMERIC(5,2) DEFAULT 0,
    risk_level VARCHAR(20) DEFAULT 'low',
    days_overdue INTEGER DEFAULT 0,
    par_status VARCHAR(20),
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT health_status_check CHECK (health_status IN ('excellent', 'good', 'fair', 'poor', 'critical')),
    CONSTRAINT risk_level_check CHECK (risk_level IN ('minimal', 'low', 'moderate', 'high', 'critical'))
);

CREATE INDEX idx_loan_performance_loan_id ON loan_performance(loan_id);

-- ============================================================================
-- AUDIT LOGGING TABLE
-- ============================================================================

CREATE TABLE IF NOT EXISTS audit_logs (
    id VARCHAR(36) PRIMARY KEY,
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    entity_id VARCHAR(36) NOT NULL,
    user_id VARCHAR(36),
    details TEXT,
    ip_address VARCHAR(45),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_audit_logs_entity_type ON audit_logs(entity_type);
CREATE INDEX idx_audit_logs_entity_id ON audit_logs(entity_id);
CREATE INDEX idx_audit_logs_created_at ON audit_logs(created_at);

-- ============================================================================
-- FUNCTIONS FOR AUTOMATIC TIMESTAMP UPDATES
-- ============================================================================

CREATE OR REPLACE FUNCTION update_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Create triggers for updated_at columns
CREATE TRIGGER update_customers_timestamp BEFORE UPDATE ON customers
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER update_kyc_applications_timestamp BEFORE UPDATE ON kyc_applications
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER update_documents_timestamp BEFORE UPDATE ON documents
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER update_loans_timestamp BEFORE UPDATE ON loans
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER update_financial_profiles_timestamp BEFORE UPDATE ON financial_profiles
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

CREATE TRIGGER update_loan_performance_timestamp BEFORE UPDATE ON loan_performance
    FOR EACH ROW EXECUTE FUNCTION update_timestamp();

-- ============================================================================
-- VIEWS FOR COMMON QUERIES
-- ============================================================================

-- Active Loans View
CREATE OR REPLACE VIEW active_loans_view AS
SELECT 
    l.id,
    l.customer_id,
    c.first_name,
    c.last_name,
    l.amount,
    l.outstanding_balance,
    l.disbursement_date,
    l.maturity_date,
    l.interest_rate,
    l.last_payment_date,
    l.next_payment_due
FROM loans l
JOIN customers c ON l.customer_id = c.id
WHERE l.status = 'active'
ORDER BY l.next_payment_due;

-- Portfolio Summary View
CREATE OR REPLACE VIEW portfolio_summary_view AS
SELECT 
    COUNT(*) AS total_loans,
    COUNT(CASE WHEN status = 'active' THEN 1 END) AS active_loans,
    COUNT(CASE WHEN status = 'completed' THEN 1 END) AS completed_loans,
    COUNT(CASE WHEN status = 'defaulted' THEN 1 END) AS defaulted_loans,
    SUM(amount) AS total_portfolio_value,
    SUM(CASE WHEN status = 'active' THEN outstanding_balance ELSE 0 END) AS outstanding_balance,
    SUM(CASE WHEN status = 'completed' THEN amount ELSE 0 END) AS completed_amount
FROM loans;

-- PAR Analysis View
CREATE OR REPLACE VIEW par_analysis_view AS
SELECT 
    l.id,
    l.customer_id,
    c.first_name,
    c.last_name,
    l.amount,
    CASE 
        WHEN EXTRACT(DAY FROM (CURRENT_DATE - l.last_payment_date)) <= 29 THEN 'PAR 1-29'
        WHEN EXTRACT(DAY FROM (CURRENT_DATE - l.last_payment_date)) <= 59 THEN 'PAR 30-59'
        WHEN EXTRACT(DAY FROM (CURRENT_DATE - l.last_payment_date)) <= 89 THEN 'PAR 60-89'
        WHEN EXTRACT(DAY FROM (CURRENT_DATE - l.last_payment_date)) > 89 THEN 'PAR 90+'
        ELSE 'Current'
    END AS par_status,
    EXTRACT(DAY FROM (CURRENT_DATE - l.last_payment_date))::INTEGER AS days_overdue
FROM loans l
JOIN customers c ON l.customer_id = c.id
WHERE l.status IN ('active', 'past_due')
ORDER BY days_overdue DESC;

-- ============================================================================
-- INITIAL DATA (optional - remove if not needed)
-- ============================================================================

-- You can add initial seed data here if needed

-- ============================================================================
-- COMPLETION MESSAGE
-- ============================================================================

-- Run this to verify all tables were created
-- SELECT tablename FROM pg_tables WHERE schemaname = 'microlending' ORDER BY tablename;
