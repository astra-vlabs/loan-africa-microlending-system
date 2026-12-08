"""
Test Suite for Enhanced Features:
- Payment History Tracking
- Financial Profile & Debt-to-Income Analysis
- Loan Performance Monitoring
"""

import sys
sys.path.insert(0, '.')

from payment_tracking import PaymentTracker
from financial_profile import FinancialProfile
from loan_performance import LoanPerformanceMonitor
from datetime import datetime, timedelta
import json

def print_section(title):
    print(f"\n{'='*70}")
    print(f"{title}")
    print(f"{'='*70}\n")

# ==================== SETUP ====================
print_section("SETUP: Creating Test Data")

# Create test customer data
customer_data = {
    'customer_id': 'cust_001',
    'first_name': 'Grace',
    'last_name': 'Ndlovu',
    'monthly_income': 15000,
    'employment_status': 'formal_employment',
    'occupation': 'Accountant',
    'years_employed': 3,
    'employer_name': 'XYZ Corporation',
    'dependents': 2,
    'monthly_expenses': 8000,
    'monthly_rent': 3000,
    'monthly_utilities': 500,
    'existing_loan_amount': 20000,
    'existing_monthly_debt': 1500,
    'collateral_value': 100000,
    'savings_balance': 25000,
    'other_assets_value': 15000
}

print("✓ Customer Created:")
print(f"  Name: {customer_data['first_name']} {customer_data['last_name']}")
print(f"  Monthly Income: ZWL {customer_data['monthly_income']:,.2f}")
print(f"  Employment: {customer_data['employment_status']}")

# Create test loan data
loan_data = {
    'loan_id': 'loan_001',
    'customer_id': 'cust_001',
    'approved_amount': 50000,
    'approved_interest_rate': 18,
    'approved_term_months': 12
}

print(f"\n✓ Loan Created:")
print(f"  Loan ID: {loan_data['loan_id']}")
print(f"  Amount: ZWL {loan_data['approved_amount']:,.2f}")
print(f"  Interest: {loan_data['approved_interest_rate']}%")
print(f"  Term: {loan_data['approved_term_months']} months")

# Create payment schedule
payment_schedule = []
monthly_payment = 4347.50  # Estimated based on amortization
remaining_balance = 50000

for i in range(1, 13):
    payment_schedule.append({
        'payment_number': i,
        'due_date': (datetime.now() + timedelta(days=30*i)).isoformat(),
        'payment_amount': monthly_payment,
        'principal': monthly_payment * 0.8,
        'interest': monthly_payment * 0.2,
        'remaining_balance': remaining_balance
    })
    remaining_balance -= monthly_payment * 0.8

print(f"\n✓ Payment Schedule: {len(payment_schedule)} months")

# ==================== FEATURE 1: FINANCIAL PROFILE ====================
print_section("FEATURE 1: FINANCIAL PROFILE & DEBT-TO-INCOME ANALYSIS")

fp = FinancialProfile()

# Create profile
profile = fp.create_financial_profile('cust_001', customer_data)

print("✓ Financial Profile Created:")
print(f"\n  INCOME:")
print(f"    Monthly: ZWL {profile['income']['monthly']:,.2f}")
print(f"    Annual: ZWL {profile['income']['annual']:,.2f}")
print(f"    Stability: {profile['income']['income_stability']}")

print(f"\n  LIABILITIES:")
print(f"    Existing Loans: ZWL {profile['liabilities']['existing_loans']:,.2f}")
print(f"    Monthly Debt: ZWL {profile['liabilities']['existing_monthly_debt']:,.2f}")
print(f"    Total Debt: ZWL {sum([profile['liabilities']['existing_loans'], profile['liabilities']['credit_cards'], profile['liabilities']['other_obligations']]):,.2f}")

print(f"\n  ASSETS:")
print(f"    Collateral: ZWL {profile['assets']['collateral_value']:,.2f}")
print(f"    Savings: ZWL {profile['assets']['savings']:,.2f}")
print(f"    Total Assets: ZWL {sum([profile['assets']['collateral_value'], profile['assets']['savings'], profile['assets']['other_assets']]):,.2f}")

# Calculate DTI
dti = fp.calculate_debt_to_income(profile)

print(f"\n  DEBT-TO-INCOME ANALYSIS:")
print(f"    Total Monthly Obligations: ZWL {dti['total_monthly_obligations']:,.2f}")
print(f"    Net Monthly Available: ZWL {dti['net_monthly_available']:,.2f}")
print(f"    Total DTI Ratio: {dti['ratios']['total_dti']:.2f}%")
print(f"    Housing Ratio: {dti['ratios']['housing_ratio']:.2f}%")
print(f"    DTI Health: {dti['dti_health']}")
print(f"    DTI Score: {dti['dti_score']}/100")

# Calculate net worth
networth = fp.calculate_net_worth(profile)

print(f"\n  NET WORTH:")
print(f"    Total Assets: ZWL {networth['total_assets']:,.2f}")
print(f"    Total Liabilities: ZWL {networth['total_liabilities']:,.2f}")
print(f"    Net Worth: ZWL {networth['net_worth']:,.2f}")
print(f"    Leverage Ratio: {networth['leverage_ratio']:.2f}%")

# Calculate repayment capacity
capacity = fp.calculate_repayment_capacity(
    profile,
    loan_data['approved_amount'],
    loan_data['approved_interest_rate'],
    loan_data['approved_term_months']
)

print(f"\n  LOAN REPAYMENT CAPACITY:")
print(f"    Proposed Monthly Payment: ZWL {capacity['estimated_monthly_payment']:,.2f}")
print(f"    Current DTI: {capacity['current_dti']:.2f}%")
print(f"    Projected DTI: {capacity['projected_dti']:.2f}%")
print(f"    Can Afford: {'YES ✓' if capacity['affordability']['can_afford'] else 'NO ✗'}")
print(f"    Capacity Score: {capacity['affordability']['capacity_score']:.0f}/100")
print(f"    Recommendation: {capacity['affordability']['recommendation']}")

if capacity['risk_factors']:
    print(f"\n  RISK FACTORS IDENTIFIED:")
    for risk in capacity['risk_factors']:
        print(f"    ⚠ {risk}")

# ==================== FEATURE 2: PAYMENT TRACKING ====================
print_section("FEATURE 2: PAYMENT HISTORY TRACKING")

tracker = PaymentTracker()

# Record some payments (simulating payment history)
payments_made = []

# Payments 1-10: All paid on time
for i in range(1, 11):
    payment = tracker.record_payment(
        loan_data['loan_id'],
        customer_data['customer_id'],
        i,
        4347.50,
        'bank_transfer',
        'system'
    )
    payments_made.append(payment)

# Payment 11: Paid 5 days late with fee
payment_11 = tracker.record_payment(
    loan_data['loan_id'],
    customer_data['customer_id'],
    11,
    4347.50,
    'bank_transfer',
    'system'
)
payment_11 = tracker.record_late_payment(payment_11, 5, 217.38)  # 5% late fee
payments_made.append(payment_11)

# Payment 12: Not paid yet
# Leave unpaid to show arrears

print("✓ Payment History Recorded:")
print(f"  Total Payments Made: {len(payments_made)}")
print(f"  On-Time Payments: 10")
print(f"  Late Payments: 1")
print(f"  Unpaid Payments: 1")

# Get payment history
history = tracker.get_payment_history(loan_data['loan_id'], payments_made)

print(f"\n  PAYMENT SUMMARY:")
print(f"    Total Paid: ZWL {history['total_paid']:,.2f}")
print(f"    Total Late Fees: ZWL {history['total_late_fees']:,.2f}")
print(f"    Payment Rate: {(history['payments_made'] / history['total_payments_scheduled'] * 100):.1f}%")
print(f"    On-Time Rate: {((history['payments_made'] - history['payments_late']) / history['total_payments_scheduled'] * 100):.1f}%")
print(f"    Status: {'On Track ✓' if history['payment_status']['on_track'] else 'Has Arrears ⚠'}")

# Calculate arrears
arrears = tracker.calculate_arrears(loan_data['loan_id'], payment_schedule, payments_made)

print(f"\n  ARREARS ANALYSIS:")
print(f"    Has Arrears: {'Yes ⚠' if arrears['has_arrears'] else 'No ✓'}")
print(f"    Total Arrears: ZWL {arrears['total_arrears']:,.2f}")
print(f"    Arrears Count: {arrears['arrears_count']}")
print(f"    PAR Status: {arrears['par_status']}")

# Generate payment report
report = tracker.generate_payment_report(
    loan_data['loan_id'],
    payment_schedule,
    payments_made
)

print(f"\n  PAYMENT REPORT SUMMARY:")
print(f"    Total Scheduled: {report['summary']['total_scheduled']}")
print(f"    Total Paid: ZWL {report['summary']['total_paid']:,.2f}")
print(f"    Total Outstanding: ZWL {report['summary']['total_outstanding']:,.2f}")
print(f"    Payment Rate: {report['summary']['payment_rate']:.1f}%")
print(f"    On-Time Rate: {report['summary']['on_time_rate']:.1f}%")
print(f"    Default Risk: {'Yes ⚠' if report['summary']['default_risk'] else 'No ✓'}")

# ==================== FEATURE 3: LOAN PERFORMANCE ====================
print_section("FEATURE 3: LOAN PERFORMANCE MONITORING")

monitor = LoanPerformanceMonitor()

# Assess loan health
health = monitor.assess_loan_health(
    loan_data['loan_id'],
    loan_data,
    history,
    dti
)

print("✓ Loan Health Assessment:")
print(f"\n  OVERALL HEALTH:")
print(f"    Health Score: {health['health_score']}/100")
print(f"    Status: {health['status']}")
print(f"    Risk Level: {health['risk_level']}")
print(f"    Monitoring Frequency: {health['monitoring_frequency']}")

print(f"\n  PERFORMANCE METRICS:")
print(f"    Payment Rate: {health['metrics']['payment_rate']:.1f}%")
print(f"    On-Time Rate: {health['metrics']['on_time_rate']:.1f}%")
print(f"    Arrears: {health['metrics']['arrears']}")
print(f"    PAR Status: {health['metrics']['par_status']}")
print(f"    DTI: {health['metrics']['dti']:.1f}%")

print(f"\n  RECOMMENDED ACTIONS:")
for i, action in enumerate(health['recommended_actions'], 1):
    print(f"    {i}. {action}")

# Calculate default probability
default_prob = monitor.calculate_default_probability(
    history,
    {**dti, **networth},
    750  # Assuming credit score of 750
)

print(f"\n  DEFAULT PROBABILITY:")
print(f"    Probability: {default_prob['default_probability']:.2f}%")
print(f"    Risk Category: {default_prob['risk_category']}")
print(f"    Mitigation Needed: {'Yes' if default_prob['mitigation_recommended'] else 'No'}")

print(f"\n  COMPONENT RISKS:")
print(f"    Payment History: {default_prob['component_risks']['payment_history']:.0f}%")
print(f"    Debt-to-Income: {default_prob['component_risks']['debt_to_income']:.0f}%")
print(f"    Credit Score: {default_prob['component_risks']['credit_score']:.0f}%")
print(f"    Net Worth: {default_prob['component_risks']['net_worth']:.0f}%")

# ==================== PORTFOLIO METRICS ====================
print_section("PORTFOLIO METRICS (SAMPLE)")

# Create sample portfolio
sample_loans = [loan_data]
sample_payment_histories = [history]

portfolio = monitor.calculate_portfolio_metrics(sample_loans, sample_payment_histories)

print("✓ Portfolio Metrics:")
print(f"  Total Loans: {portfolio['total_loans']}")
print(f"  Portfolio Value: ZWL {portfolio['portfolio_value']:,.2f}")
print(f"  Total Outstanding: ZWL {portfolio['total_outstanding']:,.2f}")

print(f"\n  PORTFOLIO AT RISK:")
print(f"    PAR 30: {portfolio['portfolio_at_risk']['par_30_rate']:.2f}% (ZWL {portfolio['portfolio_at_risk']['par_30_amount']:,.2f})")
print(f"    PAR 60: {portfolio['portfolio_at_risk']['par_60_rate']:.2f}% (ZWL {portfolio['portfolio_at_risk']['par_60_amount']:,.2f})")
print(f"    PAR 90: {portfolio['portfolio_at_risk']['par_90_rate']:.2f}% (ZWL {portfolio['portfolio_at_risk']['par_90_amount']:,.2f})")

print(f"\n  PORTFOLIO RISK: {portfolio['portfolio_risk_level']}")
print(f"  Recommendation: {portfolio['recommendation']}")

# ==================== SUMMARY ====================
print_section("SUMMARY: NEW FEATURES ADDED")

summary = """
✓ PAYMENT HISTORY TRACKING
  • Record all loan payments with date, method, amount
  • Track late payments and fees
  • Calculate arrears and outstanding balances
  • PAR (Portfolio at Risk) classification
  • Payment rate and on-time rate calculations

✓ FINANCIAL PROFILE & DTI ANALYSIS
  • Complete customer financial profile
  • Income stability assessment
  • Debt-to-income ratio calculation (recommended <50%)
  • Net worth analysis
  • Repayment capacity forecasting
  • Risk factor identification

✓ LOAN PERFORMANCE MONITORING
  • Individual loan health assessment (0-100 score)
  • Default probability calculation using:
    - Payment history (40%)
    - Debt-to-income ratio (30%)
    - Credit score (20%)
    - Net worth (10%)
  • Risk-based action recommendations
  • Monitoring frequency guidance

✓ PORTFOLIO ANALYTICS
  • Portfolio-level metrics
  • PAR 30/60/90 analysis
  • Risk aggregation across portfolio
  • Portfolio health status

INTEGRATION POINTS:
  • Financial profile updates after each loan disbursement
  • Payment tracking integrated with loan management
  • Performance monitoring feeds into credit decisions
  • Default probability used for provisioning

BUSINESS IMPACT:
  ✓ Early default detection (before arrears become critical)
  ✓ Data-driven risk management
  ✓ Improved customer financial health monitoring
  ✓ Regulatory compliance with PAR reporting
  ✓ Portfolio health management
"""

print(summary)
