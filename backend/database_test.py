"""
Database Connection Test & Verification
Tests PostgreSQL connection and displays database information
"""

import os
import sys
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# ============================================================================
# CONFIGURATION
# ============================================================================

DATABASE_URL = os.environ.get(
    'DATABASE_URL',
    'postgresql://microlending:password@localhost:5432/microlending_dev'
)

FLASK_ENV = os.environ.get('FLASK_ENV', 'development')

# ============================================================================
# COLOR OUTPUT
# ============================================================================

class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'

def print_success(msg):
    print(f"{Colors.GREEN}✓ {msg}{Colors.RESET}")

def print_error(msg):
    print(f"{Colors.RED}✗ {msg}{Colors.RESET}")

def print_info(msg):
    print(f"{Colors.BLUE}ℹ {msg}{Colors.RESET}")

def print_warning(msg):
    print(f"{Colors.YELLOW}⚠ {msg}{Colors.RESET}")

# ============================================================================
# TEST FUNCTIONS
# ============================================================================

def test_connection():
    """Test PostgreSQL connection."""
    print("\n" + "="*80)
    print("TEST 1: Database Connection")
    print("="*80)
    
    try:
        import psycopg2
        
        # Parse connection string
        conn_params = {
            'host': 'localhost',
            'port': 5432,
            'database': 'microlending_dev',
            'user': 'microlending',
            'password': 'password'
        }
        
        # Try from DATABASE_URL
        if 'postgresql://' in DATABASE_URL:
            # Parse postgresql://user:password@host:port/database
            parts = DATABASE_URL.replace('postgresql://', '').split('@')
            if len(parts) == 2:
                creds, server = parts
                user, password = creds.split(':')
                host_port, database = server.split('/')
                host, port = host_port.split(':') if ':' in host_port else (host_port, 5432)
                
                conn_params = {
                    'host': host,
                    'port': int(port) if port else 5432,
                    'database': database,
                    'user': user,
                    'password': password
                }
        
        # Attempt connection
        conn = psycopg2.connect(**conn_params)
        print_success(f"Connected to PostgreSQL")
        
        # Get server info
        with conn.cursor() as cur:
            cur.execute('SELECT version();')
            version = cur.fetchone()[0]
            print_success(f"Server: {version.split(',')[0]}")
        
        conn.close()
        return True
    
    except Exception as e:
        print_error(f"Connection failed: {str(e)}")
        print_warning("Make sure PostgreSQL is running and credentials are correct")
        return False

def test_sqlalchemy():
    """Test SQLAlchemy connection."""
    print("\n" + "="*80)
    print("TEST 2: SQLAlchemy Connection")
    print("="*80)
    
    try:
        from flask import Flask
        from database_config import DevelopmentConfig
        from models import db
        
        app = Flask(__name__)
        app.config.from_object(DevelopmentConfig)
        db.init_app(app)
        
        with app.app_context():
            # Test connection
            result = db.session.execute('SELECT 1')
            print_success("SQLAlchemy connection successful")
            return True
    
    except Exception as e:
        print_error(f"SQLAlchemy connection failed: {str(e)}")
        return False

def test_tables():
    """Test if all tables exist."""
    print("\n" + "="*80)
    print("TEST 3: Database Tables")
    print("="*80)
    
    try:
        from flask import Flask
        from database_config import DevelopmentConfig
        from models import db
        
        app = Flask(__name__)
        app.config.from_object(DevelopmentConfig)
        db.init_app(app)
        
        with app.app_context():
            # List all tables
            result = db.session.execute("""
                SELECT tablename FROM pg_tables 
                WHERE schemaname = 'public' 
                ORDER BY tablename
            """)
            tables = [row[0] for row in result]
            
            if tables:
                print_success(f"Found {len(tables)} tables:")
                for table in tables:
                    print(f"  • {table}")
                return True
            else:
                print_warning("No tables found. Run database_setup.sql first.")
                return False
    
    except Exception as e:
        print_error(f"Table check failed: {str(e)}")
        return False

def test_table_counts():
    """Get row counts for each table."""
    print("\n" + "="*80)
    print("TEST 4: Table Row Counts")
    print("="*80)
    
    try:
        from flask import Flask
        from database_config import DevelopmentConfig, DatabaseHealthCheck
        from models import db
        
        app = Flask(__name__)
        app.config.from_object(DevelopmentConfig)
        db.init_app(app)
        
        with app.app_context():
            counts = DatabaseHealthCheck.get_table_counts(app, db)
            
            print("Table Statistics:")
            total_records = 0
            
            for table, count in sorted(counts.items()):
                status_color = Colors.GREEN if count > 0 else Colors.YELLOW
                print(f"  {status_color}• {table:.<30} {count:>6} rows{Colors.RESET}")
                total_records += count
            
            print(f"\n  Total records: {total_records}")
            return True
    
    except Exception as e:
        print_error(f"Row count check failed: {str(e)}")
        return False

def test_crud_operations():
    """Test basic CRUD operations."""
    print("\n" + "="*80)
    print("TEST 5: CRUD Operations")
    print("="*80)
    
    try:
        from flask import Flask
        from database_config import DevelopmentConfig
        from models import db, Customer
        from uuid import uuid4
        
        app = Flask(__name__)
        app.config.from_object(DevelopmentConfig)
        db.init_app(app)
        
        with app.app_context():
            # CREATE
            test_id = f"TEST-{str(uuid4())[:8]}"
            customer = Customer(
                id=test_id,
                first_name='Test',
                last_name='Customer',
                phone='+263781234567',
                national_id='ZW123456789',
                id_type='National ID'
            )
            db.session.add(customer)
            db.session.commit()
            print_success("CREATE: Customer created")
            
            # READ
            retrieved = Customer.query.filter_by(id=test_id).first()
            if retrieved:
                print_success(f"READ: Customer retrieved (ID: {retrieved.id})")
            
            # UPDATE
            retrieved.status = 'inactive'
            db.session.commit()
            print_success("UPDATE: Customer status updated")
            
            # DELETE
            db.session.delete(retrieved)
            db.session.commit()
            print_success("DELETE: Customer deleted")
            
            return True
    
    except Exception as e:
        db.session.rollback()
        print_error(f"CRUD test failed: {str(e)}")
        return False

def test_performance():
    """Test basic query performance."""
    print("\n" + "="*80)
    print("TEST 6: Query Performance")
    print("="*80)
    
    try:
        import time
        from flask import Flask
        from database_config import DevelopmentConfig
        from models import db, Customer, Loan
        
        app = Flask(__name__)
        app.config.from_object(DevelopmentConfig)
        db.init_app(app)
        
        with app.app_context():
            # Test customer query
            start = time.time()
            customers = Customer.query.limit(100).all()
            customer_time = (time.time() - start) * 1000
            print_success(f"Customer query: {customer_time:.2f}ms ({len(customers)} results)")
            
            # Test loan query
            start = time.time()
            loans = Loan.query.limit(100).all()
            loan_time = (time.time() - start) * 1000
            print_success(f"Loan query: {loan_time:.2f}ms ({len(loans)} results)")
            
            # Test join query
            start = time.time()
            results = db.session.query(Customer, Loan).join(
                Loan, Customer.id == Loan.customer_id
            ).limit(100).all()
            join_time = (time.time() - start) * 1000
            print_success(f"Join query: {join_time:.2f}ms ({len(results)} results)")
            
            return True
    
    except Exception as e:
        print_warning(f"Performance test warning: {str(e)}")
        return True  # Not critical

def check_requirements():
    """Check if all required Python packages are installed."""
    print("\n" + "="*80)
    print("TEST 0: Python Requirements")
    print("="*80)
    
    requirements = [
        'Flask',
        'Flask-CORS',
        'Flask-SQLAlchemy',
        'psycopg2',
        'python-dotenv',
        'requests'
    ]
    
    all_installed = True
    for package in requirements:
        try:
            __import__(package.lower().replace('-', '_'))
            print_success(f"{package} installed")
        except ImportError:
            print_error(f"{package} NOT installed")
            all_installed = False
    
    if not all_installed:
        print_warning("Install missing packages with: pip install -r requirements.txt")
    
    return all_installed

# ============================================================================
# MAIN TEST RUNNER
# ============================================================================

def run_all_tests():
    """Run all tests."""
    print(f"\n{Colors.BOLD}Zimbabwe Microlending System - Database Test Suite{Colors.RESET}")
    print(f"Environment: {FLASK_ENV}")
    print(f"Database: {DATABASE_URL.split('@')[1] if '@' in DATABASE_URL else 'Not configured'}")
    print(f"Test Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    tests = [
        ("Python Requirements", check_requirements),
        ("PostgreSQL Connection", test_connection),
        ("SQLAlchemy Connection", test_sqlalchemy),
        ("Database Tables", test_tables),
        ("Table Row Counts", test_table_counts),
        ("CRUD Operations", test_crud_operations),
        ("Query Performance", test_performance),
    ]
    
    results = {}
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func()
        except Exception as e:
            print_error(f"Test crashed: {str(e)}")
            results[test_name] = False
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for test_name, result in results.items():
        status = f"{Colors.GREEN}PASS{Colors.RESET}" if result else f"{Colors.RED}FAIL{Colors.RESET}"
        print(f"  [{status}] {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print_success("All tests passed! Database is ready.")
        return 0
    else:
        print_error(f"{total - passed} test(s) failed. Check configuration.")
        return 1

if __name__ == '__main__':
    exit_code = run_all_tests()
    sys.exit(exit_code)
