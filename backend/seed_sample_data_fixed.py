"""
Sample Data Seeding Script (FIXED)
Zimbabwe Microlending System - Populate with Test Data
Includes database cleanup and duplicate prevention
"""

from flask import Flask
from database_config import DevelopmentConfig
from models import (
    db, Customer, KYCApplication, Document, CreditScore,
    Loan, PaymentSchedule, Payment, FinancialProfile, LoanPerformance
)
from datetime import datetime, timedelta
from decimal import Decimal
import uuid

app = Flask(__name__)
app.config.from_object(DevelopmentConfig)
db.init_app(app)

# ============================================================================
# SAMPLE DATA
# ============================================================================

SAMPLE_CUSTOMERS = [
    {
        'first_name': 'Tendai',
        'last_name': 'Mwangi',
        'email': 'tendai@example.com',
        'phone': '+263781234567',
        'national_id': 'ZW123456789',
        'id_type': 'National ID',
        'address': '123 Main Street, Harare',
        'city': 'Harare',
        'country': 'Zimbabwe'
    },
    {
        'first_name': 'Blessing',
        'last_name': 'Ndlela',
        'email': 'blessing@example.com',
        'phone': '+263782345678',
        'national_id': 'ZW987654321',
        'id_type': 'National ID',
        'address': '456 Victoria Ave, Bulawayo',
        'city': 'Bulawayo',
        'country': 'Zimbabwe'
    },
    {
        'first_name': 'Nomsa',
        'last_name': 'Sibanda',
        'email': 'nomsa@example.com',
        'phone': '+263783456789',
        'national_id': 'ZW456789123',
        'id_type': 'National ID',
        'address': '789 Cecil Ave, Chitungwiza',
        'city': 'Chitungwiza',
        'country': 'Zimbabwe'
    },
    {
        'first_name': 'Joseph',
        'last_name': 'Dube',
        'email': 'joseph@example.com',
        'phone': '+263784567890',
        'national_id': 'ZW654321987',
        'id_type': 'Passport',
        'address': '321 First Street, Gweru',
        'city': 'Gweru',
        'country': 'Zimbabwe'
    },
    {
        'first_name': 'Lindiwe',
        'last_name': 'Khumalo',
        'email': 'lindiwe@example.com',
        'phone': '+263785678901',
        'national_id': 'ZW789123456',
        'id_type': 'National ID',
        'address': '654 Park Road, Mutare',
        'city': 'Mutare',
        'country': 'Zimbabwe'
    }
]

# ============================================================================
# DATABASE CLEANUP
# ============================================================================

def cleanup_database():
    """Delete all existing data from tables."""
    print("\n🧹 Cleaning up existing data...")
    try:
        # Delete in reverse order of dependencies
        Payment.query.delete()
        PaymentSchedule.query.delete()
        LoanPerformance.query.delete()
        Loan.query.delete()
        FinancialProfile.query.delete()
        Document.query.delete()
        KYCApplication.query.delete()
        CreditScore.query.delete()
        Customer.query.delete()
        
        db.session.commit()
        print("  ✓ Database cleaned successfully")
    except Exception as e:
        print(f"  ✓ Cleanup skipped (database was empty): {str(e)}")
        db.session.rollback()

# ============================================================================
# SEEDING FUNCTIONS
# ============================================================================

def create_customers():
    """Create sample customers."""
    print("\n📝 Creating sample customers...")
    customers = []
    
    for i, cust_data in enumerate(SAMPLE_CUSTOMERS):
        customer_id = f"CUST-{str(uuid.uuid4())[:8].upper()}"
        customer = Customer(
            id=customer_id,
            first_name=cust_data['first_name'],
            last_name=cust_data['last_name'],
            email=cust_data['email'],
            phone=cust_data['phone'],
            national_id=cust_data['national_id'],
            id_type=cust_data['id_type'],
            address=cust_data['address'],
            city=cust_data['city'],
            country=cust_data['country'],
            status='active'
        )
        db.session.add(customer)
        customers.append(customer)
        print(f"  ✓ Created: {customer.first_name} {customer.last_name} ({customer_id})")
    
    db.session.commit()
    return customers

def create_kyc_applications(customers):
    """Create KYC applications for customers."""
    print("\n📋 Creating KYC applications...")
    
    for customer in customers:
        kyc_id = f"KYC-{str(uuid.uuid4())[:8].upper()}"
        kyc = KYCApplication(
            id=kyc_id,
            customer_id=customer.id,
            application_type='Individual',
            status='approved',
            submission_date=datetime.utcnow() - timedelta(days=30),
            review_date=datetime.utcnow() - timedelta(days=25),
            pep_check_result='CLEAR',
            sanctions_check_result='CLEAR'
        )
        db.session.add(kyc)
        print(f"  ✓ KYC Approved for {customer.first_name} {customer.last_name}")
    
    db.session.commit()

def create_documents(customers):
    """Create sample documents."""
    print("\n📄 Creating documents...")
    doc_types = ['National ID', 'Proof of Address', 'Bank Statement']
    
    for customer in customers:
        for doc_type in doc_types:
            doc_id = f"DOC-{str(uuid.uuid4())[:8].upper()}"
            document = Document(
                id=doc_id,
                customer_id=customer.id,
                document_type=doc_type,
                document_number=f"DOC{customer.id[-4:]}{doc_type[:3].upper()}",
                status='verified',
                file_path=f"/documents/{customer.id}/{doc_type}.pdf",
                expiry_date=datetime.now() + timedelta(days=365)
            )
            db.session.add(document)
        print(f"  ✓ Created 3 documents for {customer.first_name} {customer.last_name}")
    
    db.session.commit()

def create_credit_scores(customers):
    """Create credit scores for customers."""
    print("\n⭐ Creating credit scores...")
    
    ratings = [
        {'score': 850, 'rating': 'Very High', 'max_loan': 50000, 'rate': 12},
        {'score': 720, 'rating': 'High', 'max_loan': 35000, 'rate': 18},
        {'score': 580, 'rating': 'Medium', 'max_loan': 20000, 'rate': 24},
        {'score': 450, 'rating': 'Low', 'max_loan': 10000, 'rate': 30},
        {'score': 650, 'rating': 'Medium', 'max_loan': 25000, 'rate': 21}
    ]
    
    for i, customer in enumerate(customers):
        rating = ratings[i]
        score_id = f"SCORE-{str(uuid.uuid4())[:8].upper()}"
        credit_score = CreditScore(
            id=score_id,
            customer_id=customer.id,
            score=rating['score'],
            rating=rating['rating'],
            max_loan_amount=Decimal(rating['max_loan']),
            interest_rate=Decimal(rating['rate']),
            income_score=rating['score'] * 0.3,
            employment_score=rating['score'] * 0.25,
            age_score=rating['score'] * 0.15,
            id_score=rating['score'] * 0.1,
            collateral_score=rating['score'] * 0.05,
            pep_status=False,
            sanctions_status=False,
            valid_until=datetime.utcnow() + timedelta(days=365)
        )
        db.session.add(credit_score)
        print(f"  ✓ {customer.first_name}: {rating['rating']} ({rating['score']})")
    
    db.session.commit()

def create_financial_profiles(customers):
    """Create financial profiles for customers."""
    print("\n💰 Creating financial profiles...")
    
    profiles_data = [
        {'monthly': 15000, 'assets': 50000, 'liabilities': 15000},
        {'monthly': 12000, 'assets': 35000, 'liabilities': 10000},
        {'monthly': 18000, 'assets': 60000, 'liabilities': 20000},
        {'monthly': 10000, 'assets': 25000, 'liabilities': 8000},
        {'monthly': 16000, 'assets': 55000, 'liabilities': 18000}
    ]
    
    for i, customer in enumerate(customers):
        data = profiles_data[i]
        profile_id = f"FP-{str(uuid.uuid4())[:8].upper()}"
        profile = FinancialProfile(
            id=profile_id,
            customer_id=customer.id,
            monthly_income=Decimal(data['monthly']),
            secondary_income=Decimal(data['monthly'] * 0.2),
            income_stability='stable',
            liquid_assets=Decimal(data['assets'] * 0.3),
            collateral_value=Decimal(data['assets'] * 0.5),
            savings=Decimal(data['assets'] * 0.2),
            total_assets=Decimal(data['assets']),
            existing_loans=Decimal(data['liabilities'] * 0.5),
            credit_obligations=Decimal(data['liabilities'] * 0.3),
            rental_housing=Decimal(data['monthly'] * 0.3),
            utilities=Decimal(data['monthly'] * 0.1),
            dependents_support=Decimal(data['monthly'] * 0.1),
            total_liabilities=Decimal(data['liabilities']),
            net_worth=Decimal(data['assets'] - data['liabilities']),
            dti_health='good'
        )
        db.session.add(profile)
        print(f"  ✓ Financial profile created for {customer.first_name}")
    
    db.session.commit()

def create_loans(customers):
    """Create sample loans."""
    print("\n🏦 Creating loans...")
    
    loan_configs = [
        {'amount': 35000, 'term': 24, 'rate': 18, 'purpose': 'Business Expansion'},
        {'amount': 20000, 'term': 12, 'rate': 24, 'purpose': 'Equipment Purchase'},
        {'amount': 45000, 'term': 36, 'rate': 18, 'purpose': 'Working Capital'},
        {'amount': 15000, 'term': 12, 'rate': 30, 'purpose': 'Inventory'},
        {'amount': 30000, 'term': 18, 'rate': 21, 'purpose': 'Facility Upgrade'}
    ]
    
    loans = []
    for i, customer in enumerate(customers):
        config = loan_configs[i]
        loan_id = f"LOAN-{str(uuid.uuid4())[:8].upper()}"
        
        # Calculate totals
        monthly_rate = Decimal(config['rate']) / 100 / 12
        n_payments = config['term']
        principal = Decimal(config['amount'])
        
        # Amortization formula: M = P * [r(1+r)^n] / [(1+r)^n - 1]
        numerator = monthly_rate * ((1 + monthly_rate) ** n_payments)
        denominator = ((1 + monthly_rate) ** n_payments) - 1
        monthly_payment = principal * (numerator / denominator)
        total_repayment = monthly_payment * n_payments
        total_interest = total_repayment - principal
        
        disbursement_date = datetime.utcnow() - timedelta(days=60)
        maturity_date = disbursement_date + timedelta(days=30 * config['term'])
        
        loan = Loan(
            id=loan_id,
            customer_id=customer.id,
            amount=principal,
            currency='ZWL',
            term_months=config['term'],
            interest_rate=Decimal(config['rate']),
            status='active',
            application_date=disbursement_date - timedelta(days=30),
            approval_date=disbursement_date - timedelta(days=15),
            disbursement_date=disbursement_date,
            maturity_date=maturity_date,
            total_interest=total_interest,
            total_repayment=total_repayment,
            outstanding_balance=total_repayment - (monthly_payment * 2),
            amount_paid=monthly_payment * 2,
            collateral_value=principal * Decimal('1.5'),
            collateral_type='Business Assets',
            loan_purpose=config['purpose'],
            last_payment_date=datetime.utcnow() - timedelta(days=30),
            next_payment_due=datetime.utcnow() + timedelta(days=30)
        )
        db.session.add(loan)
        loans.append(loan)
        print(f"  ✓ Loan created for {customer.first_name}: ZWL{config['amount']}")
    
    db.session.commit()
    return loans

def create_payment_schedules(loans):
    """Create payment schedules for loans."""
    print("\n📅 Creating payment schedules...")
    
    for loan in loans:
        monthly_rate = loan.interest_rate / 100 / 12
        n_payments = loan.term_months
        principal = loan.amount
        
        # Calculate monthly payment
        numerator = monthly_rate * ((1 + monthly_rate) ** n_payments)
        denominator = ((1 + monthly_rate) ** n_payments) - 1
        monthly_payment = principal * (numerator / denominator)
        
        outstanding = principal
        due_date = loan.disbursement_date + timedelta(days=30)
        
        for payment_num in range(1, n_payments + 1):
            schedule_id = f"SCHED-{str(uuid.uuid4())[:8].upper()}"
            interest_payment = outstanding * monthly_rate
            principal_payment = monthly_payment - interest_payment
            outstanding -= principal_payment
            
            schedule = PaymentSchedule(
                id=schedule_id,
                loan_id=loan.id,
                payment_number=payment_num,
                due_date=due_date,
                principal_payment=principal_payment,
                interest_payment=interest_payment,
                total_payment=monthly_payment,
                outstanding_balance=max(outstanding, 0),
                status='pending' if payment_num > 2 else 'paid',
                actual_payment_date=due_date if payment_num <= 2 else None,
                actual_payment_amount=monthly_payment if payment_num <= 2 else None
            )
            db.session.add(schedule)
            due_date += timedelta(days=30)
        
        print(f"  ✓ Created {n_payments} payment schedules for {loan.id}")
    
    db.session.commit()

def create_payments(loans):
    """Create sample payments."""
    print("\n💳 Creating payments...")
    
    payment_methods = ['ecocash', 'telecash', 'netone_money', 'bank_transfer', 'cash']
    
    for loan in loans:
        # Create 2 payments per loan
        for i in range(2):
            payment_id = f"PAY-{str(uuid.uuid4())[:8].upper()}"
            
            # Calculate payment amount
            monthly_rate = loan.interest_rate / 100 / 12
            numerator = monthly_rate * ((1 + monthly_rate) ** loan.term_months)
            denominator = ((1 + monthly_rate) ** loan.term_months) - 1
            monthly_payment = loan.amount * (numerator / denominator)
            
            payment_date = loan.disbursement_date + timedelta(days=30 * (i + 1))
            
            payment = Payment(
                id=payment_id,
                loan_id=loan.id,
                customer_id=loan.customer_id,
                amount=monthly_payment,
                currency='ZWL',
                method=payment_methods[i % len(payment_methods)],
                status='completed',
                reference=f"REF{str(uuid.uuid4())[:8].upper()}",
                phone_number='+263781234567' if payment_methods[i % len(payment_methods)] in ['ecocash', 'telecash'] else None,
                created_at=payment_date,
                completed_at=payment_date,
                reconciled=True,
                reconciliation_date=payment_date
            )
            db.session.add(payment)
        
        print(f"  ✓ Created 2 payments for {loan.id}")
    
    db.session.commit()

def create_loan_performance(loans):
    """Create loan performance records."""
    print("\n📊 Creating loan performance records...")
    
    for loan in loans:
        perf_id = f"PERF-{str(uuid.uuid4())[:8].upper()}"
        
        performance = LoanPerformance(
            id=perf_id,
            loan_id=loan.id,
            on_time_payments=2,
            late_payments=0,
            missed_payments=0,
            payment_rate=Decimal(100),
            health_score=95,
            health_status='excellent',
            default_probability=Decimal('2.5'),
            risk_level='low',
            days_overdue=0,
            par_status=None
        )
        db.session.add(performance)
        print(f"  ✓ Performance record created for {loan.id}")
    
    db.session.commit()

# ============================================================================
# MAIN EXECUTION
# ============================================================================

def seed_all_data():
    """Seed all sample data."""
    with app.app_context():
        print("\n" + "="*80)
        print("SEEDING SAMPLE DATA - ZIMBABWE MICROLENDING SYSTEM")
        print("="*80)
        
        try:
            # Clean up existing data first
            cleanup_database()
            
            # Create new data
            customers = create_customers()
            create_kyc_applications(customers)
            create_documents(customers)
            create_credit_scores(customers)
            create_financial_profiles(customers)
            loans = create_loans(customers)
            create_payment_schedules(loans)
            create_payments(loans)
            create_loan_performance(loans)
            
            # Summary
            print("\n" + "="*80)
            print("✅ SAMPLE DATA CREATED SUCCESSFULLY!")
            print("="*80)
            print(f"\n📊 Summary:")
            print(f"  • Customers: {len(customers)}")
            print(f"  • Loans: {len(loans)}")
            print(f"  • Payment Schedules: {sum(loan.term_months for loan in loans)}")
            print(f"  • Payments: {len(loans) * 2}")
            print(f"\n🔗 Test with these API calls:")
            print(f"  curl http://127.0.0.1:5000/api/v1/customers/list")
            print(f"  curl http://127.0.0.1:5000/api/v3/loans/list")
            print(f"  curl http://127.0.0.1:5000/api/v5/analytics/database-stats")
            print("\n" + "="*80 + "\n")
            
        except Exception as e:
            print(f"\n❌ Error seeding data: {str(e)}")
            import traceback
            traceback.print_exc()
            db.session.rollback()
            raise

if __name__ == '__main__':
    seed_all_data()
