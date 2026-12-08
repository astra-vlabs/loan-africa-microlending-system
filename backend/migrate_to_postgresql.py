"""
Data Migration Script
Migrate data from in-memory JSON/dict storage to PostgreSQL
"""

import json
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ============================================================================
# MAIN MIGRATION LOGIC
# ============================================================================

class DataMigrator:
    """Handles migration of data from in-memory storage to PostgreSQL."""
    
    def __init__(self, backup_file=None):
        """
        Initialize migrator.
        
        Args:
            backup_file: Path to JSON backup file containing in-memory data
        """
        self.backup_file = backup_file or 'data_backup.json'
        self.data = {}
        self.stats = {
            'customers': 0,
            'kyc_applications': 0,
            'documents': 0,
            'credit_scores': 0,
            'loans': 0,
            'payments': 0,
            'errors': []
        }
    
    def load_backup(self):
        """Load data from backup JSON file."""
        try:
            if not os.path.exists(self.backup_file):
                print(f"Warning: Backup file not found: {self.backup_file}")
                return False
            
            with open(self.backup_file, 'r') as f:
                self.data = json.load(f)
            
            print(f"✓ Loaded backup file: {self.backup_file}")
            return True
        
        except Exception as e:
            print(f"✗ Failed to load backup: {str(e)}")
            return False
    
    def migrate_customers(self, db):
        """Migrate customers to database."""
        from models import Customer
        
        print("\nMigrating customers...")
        count = 0
        
        customers = self.data.get('customers', {})
        if isinstance(customers, dict):
            customers = customers.values()
        
        for cust in customers:
            try:
                # Check if already exists
                if Customer.query.filter_by(id=cust.get('id')).first():
                    continue
                
                customer = Customer(
                    id=cust.get('id'),
                    first_name=cust.get('first_name', ''),
                    last_name=cust.get('last_name', ''),
                    email=cust.get('email'),
                    phone=cust.get('phone', ''),
                    national_id=cust.get('national_id', ''),
                    id_type=cust.get('id_type', 'National ID'),
                    address=cust.get('address'),
                    city=cust.get('city'),
                    country=cust.get('country', 'Zimbabwe'),
                    status=cust.get('status', 'active')
                )
                db.session.add(customer)
                count += 1
            
            except Exception as e:
                self.stats['errors'].append(f"Customer {cust.get('id')}: {str(e)}")
        
        db.session.commit()
        self.stats['customers'] = count
        print(f"  ✓ Migrated {count} customers")
    
    def migrate_kyc(self, db):
        """Migrate KYC applications to database."""
        from models import KYCApplication
        
        print("Migrating KYC applications...")
        count = 0
        
        kyc_apps = self.data.get('kyc_applications', {})
        if isinstance(kyc_apps, dict):
            kyc_apps = kyc_apps.values()
        
        for kyc in kyc_apps:
            try:
                if KYCApplication.query.filter_by(id=kyc.get('id')).first():
                    continue
                
                app = KYCApplication(
                    id=kyc.get('id'),
                    customer_id=kyc.get('customer_id'),
                    application_type=kyc.get('application_type'),
                    status=kyc.get('status', 'submitted'),
                    pep_check_result=kyc.get('pep_check_result'),
                    sanctions_check_result=kyc.get('sanctions_check_result')
                )
                db.session.add(app)
                count += 1
            
            except Exception as e:
                self.stats['errors'].append(f"KYC {kyc.get('id')}: {str(e)}")
        
        db.session.commit()
        self.stats['kyc_applications'] = count
        print(f"  ✓ Migrated {count} KYC applications")
    
    def migrate_documents(self, db):
        """Migrate documents to database."""
        from models import Document
        
        print("Migrating documents...")
        count = 0
        
        documents = self.data.get('documents', {})
        if isinstance(documents, dict):
            documents = documents.values()
        
        for doc in documents:
            try:
                if Document.query.filter_by(id=doc.get('id')).first():
                    continue
                
                document = Document(
                    id=doc.get('id'),
                    customer_id=doc.get('customer_id'),
                    document_type=doc.get('document_type'),
                    document_number=doc.get('document_number'),
                    status=doc.get('status', 'pending'),
                    file_path=doc.get('file_path')
                )
                db.session.add(document)
                count += 1
            
            except Exception as e:
                self.stats['errors'].append(f"Document {doc.get('id')}: {str(e)}")
        
        db.session.commit()
        self.stats['documents'] = count
        print(f"  ✓ Migrated {count} documents")
    
    def migrate_credit_scores(self, db):
        """Migrate credit scores to database."""
        from models import CreditScore
        
        print("Migrating credit scores...")
        count = 0
        
        scores = self.data.get('credit_scores', {})
        if isinstance(scores, dict):
            scores = scores.values()
        
        for score in scores:
            try:
                if CreditScore.query.filter_by(id=score.get('id')).first():
                    continue
                
                cs = CreditScore(
                    id=score.get('id'),
                    customer_id=score.get('customer_id'),
                    score=score.get('score', 0),
                    rating=score.get('rating', 'Low'),
                    max_loan_amount=score.get('max_loan_amount', 0),
                    interest_rate=score.get('interest_rate', 30)
                )
                db.session.add(cs)
                count += 1
            
            except Exception as e:
                self.stats['errors'].append(f"CreditScore {score.get('id')}: {str(e)}")
        
        db.session.commit()
        self.stats['credit_scores'] = count
        print(f"  ✓ Migrated {count} credit scores")
    
    def migrate_loans(self, db):
        """Migrate loans to database."""
        from models import Loan
        from decimal import Decimal
        
        print("Migrating loans...")
        count = 0
        
        loans = self.data.get('loans', {})
        if isinstance(loans, dict):
            loans = loans.values()
        
        for loan in loans:
            try:
                if Loan.query.filter_by(id=loan.get('id')).first():
                    continue
                
                l = Loan(
                    id=loan.get('id'),
                    customer_id=loan.get('customer_id'),
                    amount=Decimal(str(loan.get('amount', 0))),
                    currency=loan.get('currency', 'ZWL'),
                    term_months=loan.get('term_months', 12),
                    interest_rate=Decimal(str(loan.get('interest_rate', 18))),
                    status=loan.get('status', 'draft'),
                    total_interest=Decimal(str(loan.get('total_interest', 0))),
                    total_repayment=Decimal(str(loan.get('total_repayment', 0))),
                    outstanding_balance=Decimal(str(loan.get('outstanding_balance', 0)))
                )
                db.session.add(l)
                count += 1
            
            except Exception as e:
                self.stats['errors'].append(f"Loan {loan.get('id')}: {str(e)}")
        
        db.session.commit()
        self.stats['loans'] = count
        print(f"  ✓ Migrated {count} loans")
    
    def migrate_payments(self, db):
        """Migrate payments to database."""
        from models import Payment
        from decimal import Decimal
        
        print("Migrating payments...")
        count = 0
        
        payments = self.data.get('payments', {})
        if isinstance(payments, dict):
            payments = payments.values()
        
        for payment in payments:
            try:
                if Payment.query.filter_by(id=payment.get('id')).first():
                    continue
                
                p = Payment(
                    id=payment.get('id'),
                    loan_id=payment.get('loan_id'),
                    customer_id=payment.get('customer_id'),
                    amount=Decimal(str(payment.get('amount', 0))),
                    currency=payment.get('currency', 'ZWL'),
                    method=payment.get('method', 'bank_transfer'),
                    status=payment.get('status', 'pending'),
                    reference=payment.get('reference')
                )
                db.session.add(p)
                count += 1
            
            except Exception as e:
                self.stats['errors'].append(f"Payment {payment.get('id')}: {str(e)}")
        
        db.session.commit()
        self.stats['payments'] = count
        print(f"  ✓ Migrated {count} payments")
    
    def run_migration(self, app, db):
        """Run full migration."""
        print("\n" + "="*80)
        print("DATA MIGRATION - IN-MEMORY TO POSTGRESQL")
        print("="*80)
        
        try:
            with app.app_context():
                print("\nStarting migration...")
                
                # Run migrations
                self.migrate_customers(db)
                self.migrate_kyc(db)
                self.migrate_documents(db)
                self.migrate_credit_scores(db)
                self.migrate_loans(db)
                self.migrate_payments(db)
                
                # Print summary
                self._print_summary()
                
                return True
        
        except Exception as e:
            print(f"✗ Migration failed: {str(e)}")
            return False
    
    def _print_summary(self):
        """Print migration summary."""
        print("\n" + "="*80)
        print("MIGRATION SUMMARY")
        print("="*80)
        
        total = sum(self.stats[k] for k in [
            'customers', 'kyc_applications', 'documents',
            'credit_scores', 'loans', 'payments'
        ])
        
        print(f"\nRecords Migrated:")
        print(f"  • Customers: {self.stats['customers']}")
        print(f"  • KYC Applications: {self.stats['kyc_applications']}")
        print(f"  • Documents: {self.stats['documents']}")
        print(f"  • Credit Scores: {self.stats['credit_scores']}")
        print(f"  • Loans: {self.stats['loans']}")
        print(f"  • Payments: {self.stats['payments']}")
        print(f"\n  Total: {total} records")
        
        if self.stats['errors']:
            print(f"\nErrors ({len(self.stats['errors'])}):")
            for error in self.stats['errors'][:10]:  # Show first 10
                print(f"  • {error}")
            if len(self.stats['errors']) > 10:
                print(f"  ... and {len(self.stats['errors']) - 10} more")
        else:
            print("\n✓ No errors!")

# ============================================================================
# CLI COMMANDS
# ============================================================================

def main():
    """Main entry point."""
    import argparse
    from flask import Flask
    from database_config import DevelopmentConfig, ProductionConfig
    from models import db
    
    parser = argparse.ArgumentParser(description='Migrate data to PostgreSQL')
    parser.add_argument('--backup', default='data_backup.json', help='Backup JSON file')
    parser.add_argument('--env', default='development', choices=['development', 'production'])
    args = parser.parse_args()
    
    # Setup Flask app
    app = Flask(__name__)
    config = ProductionConfig if args.env == 'production' else DevelopmentConfig
    app.config.from_object(config)
    db.init_app(app)
    
    # Confirm action
    print("\n" + "="*80)
    print("DATA MIGRATION TOOL")
    print("="*80)
    print(f"Backup file: {args.backup}")
    print(f"Environment: {args.env}")
    
    confirm = input("\nThis will import data from JSON to PostgreSQL. Continue? (yes/no): ")
    if confirm.lower() != 'yes':
        print("Migration cancelled.")
        return
    
    # Run migration
    migrator = DataMigrator(backup_file=args.backup)
    
    if migrator.load_backup():
        with app.app_context():
            # Create tables first
            print("\nCreating database tables...")
            db.create_all()
            print("✓ Tables created")
            
            # Run migration
            migrator.run_migration(app, db)
    else:
        print("✗ Cannot proceed without backup file")

if __name__ == '__main__':
    main()
