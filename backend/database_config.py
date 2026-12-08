"""
Database Configuration and Initialization
PostgreSQL setup for Zimbabwe Microlending System
"""

import os
from datetime import timedelta

class Config:
    """Base configuration."""
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False

class DevelopmentConfig(Config):
    """Development configuration - SQLite for local development."""
    SQLALCHEMY_DATABASE_URI = 'sqlite:///microlending_dev.db'
    DEBUG = True
    TESTING = False

class TestingConfig(Config):
    """Testing configuration - In-memory SQLite."""
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    DEBUG = True
    TESTING = True

class ProductionConfig(Config):
    """Production configuration - PostgreSQL."""
    # PostgreSQL connection string format:
    # postgresql://username:password@localhost:5432/database_name
    
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'postgresql://microlending:password@localhost:5432/microlending_prod'
    )
    DEBUG = False
    TESTING = False
    
    # Pool configuration for production
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_size': 10,
        'pool_recycle': 3600,
        'pool_pre_ping': True,
    }

class StagingConfig(ProductionConfig):
    """Staging configuration - PostgreSQL (test environment)."""
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'postgresql://microlending:password@localhost:5432/microlending_staging'
    )

# ============================================================================
# DATABASE INITIALIZATION
# ============================================================================

def init_db(app, db):
    """Initialize database with all tables."""
    with app.app_context():
        print("Creating database tables...")
        db.create_all()
        print("✓ Database tables created successfully")

def drop_db(app, db):
    """Drop all database tables (WARNING: Destructive)."""
    with app.app_context():
        print("WARNING: About to drop all database tables!")
        confirm = input("Type 'YES' to confirm: ")
        if confirm == 'YES':
            print("Dropping all database tables...")
            db.drop_all()
            print("✓ All tables dropped")
        else:
            print("Cancelled")

def seed_db(app, db):
    """Seed database with sample data."""
    from models import Customer, CreditScore
    
    with app.app_context():
        print("Seeding database with sample data...")
        
        # Check if data already exists
        if Customer.query.first():
            print("Database already contains data, skipping seed")
            return
        
        # Add sample customers
        sample_customers = [
            {
                'id': 'CUST-001',
                'first_name': 'John',
                'last_name': 'Doe',
                'email': 'john@example.com',
                'phone': '+263781234567',
                'national_id': 'ZW123456789',
                'id_type': 'National ID',
                'address': 'Harare, Zimbabwe',
                'city': 'Harare'
            },
            {
                'id': 'CUST-002',
                'first_name': 'Jane',
                'last_name': 'Smith',
                'email': 'jane@example.com',
                'phone': '+263782345678',
                'national_id': 'ZW987654321',
                'id_type': 'National ID',
                'address': 'Bulawayo, Zimbabwe',
                'city': 'Bulawayo'
            }
        ]
        
        for cust_data in sample_customers:
            customer = Customer(**cust_data)
            db.session.add(customer)
        
        db.session.commit()
        print(f"✓ Added {len(sample_customers)} sample customers")

# ============================================================================
# DATABASE UTILITIES
# ============================================================================

class DatabaseHealthCheck:
    """Check database connectivity and health."""
    
    @staticmethod
    def check_connection(app, db):
        """Check if database connection is working."""
        try:
            with app.app_context():
                db.session.execute('SELECT 1')
                return {'status': 'healthy', 'message': 'Database connection successful'}
        except Exception as e:
            return {'status': 'unhealthy', 'message': str(e)}
    
    @staticmethod
    def get_table_counts(app, db):
        """Get row counts for all tables."""
        from models import (
            Customer, KYCApplication, Document, CreditScore,
            Loan, PaymentSchedule, Payment, ReconciliationRecord,
            FinancialProfile, LoanPerformance, AuditLog
        )
        
        with app.app_context():
            tables = {
                'customers': Customer.query.count(),
                'kyc_applications': KYCApplication.query.count(),
                'documents': Document.query.count(),
                'credit_scores': CreditScore.query.count(),
                'loans': Loan.query.count(),
                'payment_schedules': PaymentSchedule.query.count(),
                'payments': Payment.query.count(),
                'reconciliation_records': ReconciliationRecord.query.count(),
                'financial_profiles': FinancialProfile.query.count(),
                'loan_performance': LoanPerformance.query.count(),
                'audit_logs': AuditLog.query.count(),
            }
            return tables

# ============================================================================
# MIGRATION UTILITIES
# ============================================================================

class DataMigration:
    """Utilities for migrating data from in-memory to PostgreSQL."""
    
    @staticmethod
    def migrate_customers(old_data, db):
        """Migrate customers from dict to database."""
        from models import Customer
        
        count = 0
        for cust_id, cust_data in old_data.items():
            # Check if already exists
            if Customer.query.filter_by(id=cust_id).first():
                continue
            
            customer = Customer(
                id=cust_id,
                first_name=cust_data.get('first_name', ''),
                last_name=cust_data.get('last_name', ''),
                email=cust_data.get('email'),
                phone=cust_data.get('phone', ''),
                national_id=cust_data.get('national_id', ''),
                id_type=cust_data.get('id_type', 'National ID'),
                address=cust_data.get('address'),
                city=cust_data.get('city'),
                status=cust_data.get('status', 'active')
            )
            db.session.add(customer)
            count += 1
        
        db.session.commit()
        return count
    
    @staticmethod
    def migrate_loans(old_data, db):
        """Migrate loans from dict to database."""
        from models import Loan
        
        count = 0
        for loan_id, loan_data in old_data.items():
            # Check if already exists
            if Loan.query.filter_by(id=loan_id).first():
                continue
            
            loan = Loan(
                id=loan_id,
                customer_id=loan_data.get('customer_id'),
                amount=loan_data.get('amount', 0),
                term_months=loan_data.get('term_months', 12),
                interest_rate=loan_data.get('interest_rate', 18),
                status=loan_data.get('status', 'draft')
            )
            db.session.add(loan)
            count += 1
        
        db.session.commit()
        return count
    
    @staticmethod
    def migrate_payments(old_data, db):
        """Migrate payments from dict to database."""
        from models import Payment
        
        count = 0
        for payment_id, payment_data in old_data.items():
            # Check if already exists
            if Payment.query.filter_by(id=payment_id).first():
                continue
            
            payment = Payment(
                id=payment_id,
                loan_id=payment_data.get('loan_id'),
                customer_id=payment_data.get('customer_id'),
                amount=payment_data.get('amount', 0),
                method=payment_data.get('method', 'bank_transfer'),
                status=payment_data.get('status', 'pending')
            )
            db.session.add(payment)
            count += 1
        
        db.session.commit()
        return count

# ============================================================================
# CONNECTION STRING BUILDERS
# ============================================================================

class ConnectionStringBuilder:
    """Build PostgreSQL connection strings."""
    
    @staticmethod
    def build_local(database='microlending_dev', user='postgres', password='postgres', host='localhost', port=5432):
        """Build local PostgreSQL connection string."""
        return f'postgresql://{user}:{password}@{host}:{port}/{database}'
    
    @staticmethod
    def build_aws_rds(database, user, password, host, port=5432):
        """Build AWS RDS PostgreSQL connection string."""
        return f'postgresql://{user}:{password}@{host}:{port}/{database}'
    
    @staticmethod
    def build_heroku(app_name):
        """Build Heroku PostgreSQL connection string."""
        return f'postgresql://user:password@{app_name}-db.heroku.com/postgres'
    
    @staticmethod
    def build_azure(server, database, user, password):
        """Build Azure PostgreSQL connection string."""
        return f'postgresql://{user}@{server}:{password}@{server}.postgres.database.azure.com:5432/{database}'

# ============================================================================
# BACKUP & RESTORE UTILITIES
# ============================================================================

class BackupRestore:
    """Database backup and restore utilities."""
    
    @staticmethod
    def create_backup(database, user, host='localhost', backup_file='backup.sql'):
        """Create PostgreSQL database backup."""
        import subprocess
        
        try:
            print(f"Creating backup of {database}...")
            subprocess.run(
                ['pg_dump', '-h', host, '-U', user, database],
                stdout=open(backup_file, 'w'),
                check=True
            )
            print(f"✓ Backup created: {backup_file}")
            return backup_file
        except Exception as e:
            print(f"✗ Backup failed: {str(e)}")
            return None
    
    @staticmethod
    def restore_backup(database, user, host='localhost', backup_file='backup.sql'):
        """Restore PostgreSQL database from backup."""
        import subprocess
        
        try:
            print(f"Restoring {database} from {backup_file}...")
            subprocess.run(
                ['psql', '-h', host, '-U', user, database],
                stdin=open(backup_file, 'r'),
                check=True
            )
            print(f"✓ Database restored successfully")
            return True
        except Exception as e:
            print(f"✗ Restore failed: {str(e)}")
            return False
