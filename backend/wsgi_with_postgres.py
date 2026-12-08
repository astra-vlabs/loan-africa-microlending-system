"""
Loan Africa - Microlending Management System (Flask + SQLAlchemy)
Updated main application with database integration
"""

from flask import Flask, request, jsonify, send_file, g, has_request_context
from flask_cors import CORS
from datetime import datetime
from decimal import Decimal, InvalidOperation
import os
import uuid
import calendar
import json
from datetime import date, timedelta
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError
from dotenv import load_dotenv

# Load environment variables
# Explicit path: python-dotenv's default search walks the caller's source file, which does not exist
# when the app runs as compiled bytecode (dist\ package). Same file as before in development.
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), '.env'))

# Import database configuration and models
from database_config import DevelopmentConfig, ProductionConfig, TestingConfig
from models import db, Customer, Loan, Payment, CreditScore, PaymentSchedule, Document, StaffUser, AuditLog, Branch, CustomerTransfer, ExchangeRate, GLAccount, AccountRole, LoanProduct, SystemSetting, Journal, JournalLine
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from werkzeug.utils import secure_filename
import hashlib
import ai_credit as ai

# Initialize Flask app
app = Flask(__name__)

# Configure based on environment
ENVIRONMENT = os.environ.get('FLASK_ENV', 'development')

if ENVIRONMENT == 'production':
    app.config.from_object(ProductionConfig)
    print("✓ Running in PRODUCTION mode")
elif ENVIRONMENT == 'testing':
    app.config.from_object(TestingConfig)
    print("✓ Running in TESTING mode")
else:
    app.config.from_object(DevelopmentConfig)
    print("✓ Running in DEVELOPMENT mode")

# Customer document uploads
UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads', 'customers')
MAX_UPLOAD_MB = 10
app.config['MAX_CONTENT_LENGTH'] = MAX_UPLOAD_MB * 1024 * 1024

# Initialize extensions
CORS(app)
db.init_app(app)

# ============================================================================
# APPLICATION CONTEXT & SETUP
# ============================================================================

def add_missing_columns():
    """
    Add any new model columns that are missing from existing tables.
    db.create_all() only creates NEW tables; it never adds columns to a table
    that already exists. This keeps your existing data and just adds the
    new ELAND form fields to the customers table.
    """
    inspector = inspect(db.engine)
    existing_tables = inspector.get_table_names()

    for table in db.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        existing_columns = {col['name'] for col in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in existing_columns:
                continue
            column_type = column.type.compile(dialect=db.engine.dialect)
            try:
                with db.engine.begin() as conn:
                    conn.execute(text(
                        f'ALTER TABLE {table.name} ADD COLUMN {column.name} {column_type}'
                    ))
                print(f"✓ Added column {table.name}.{column.name}")
            except Exception as e:
                # Column was already added (e.g. by an earlier run) - safe to ignore
                if 'duplicate column' in str(e).lower() or 'already exists' in str(e).lower():
                    continue
                raise


# Create tables and add any new columns ONCE, when the server starts,
# instead of on the first request (several requests arriving together
# were all trying to add the same columns at the same time).
with app.app_context():
    db.create_all()
    add_missing_columns()


# ============================================================================
# STAFF LOGIN, ROLES & PERMISSIONS
# ============================================================================

ROLES = ['Administrator', 'Operations Manager', 'Branch Manager', 'Loan Officer', 'Finance Officer']
MANAGERS = {'Administrator', 'Operations Manager', 'Branch Manager'}

PERMISSIONS = {
    'customers.edit': MANAGERS | {'Loan Officer'},
    'customers.delete': {'Administrator', 'Operations Manager'},
    'documents.upload': MANAGERS | {'Loan Officer'},
    'documents.verify': MANAGERS,
    'loans.apply': MANAGERS | {'Loan Officer'},
    'loans.review': MANAGERS,
    'loans.approve': MANAGERS,
    'loans.reject': MANAGERS,
    'loans.disburse': MANAGERS,
    'payments.record': MANAGERS | {'Finance Officer'},
    'payments.reverse': MANAGERS,
    'customers.transfer': MANAGERS | {'Loan Officer'},
    'customers.transfer_decide': MANAGERS,
    'fx.manage': {'Administrator', 'Operations Manager'},
    'products.manage': {'Administrator', 'Operations Manager'},
    'scoring.manage': {'Administrator', 'Operations Manager'},
    'accounts.manage': {'Administrator', 'Operations Manager'},
    'journals.post': {'Administrator', 'Operations Manager', 'Finance Officer'},
    'users.manage': {'Administrator'},
    'audit.view': {'Administrator'},
}

# Optional approval limits in USD (ZiG loans are converted). None = no limit. Example: {'Branch Manager': 5000}
APPROVAL_LIMITS = {}

# Which permission each backend action needs. Anything not listed only needs a login.
ENDPOINT_PERMISSIONS = {
    'create_customer': 'customers.edit',
    'update_customer': 'customers.edit',
    'delete_customer': 'customers.delete',
    'upload_customer_document': 'documents.upload',
    'delete_document': 'documents.upload',
    'verify_document': 'documents.verify',
    'create_loan': 'loans.apply',
    'review_loan': 'loans.review',
    'approve_loan': 'loans.approve',
    'reject_loan': 'loans.reject',
    'disburse_loan': 'loans.disburse',
    'record_payment': 'payments.record',
    'import_payments': 'payments.record',
    'reverse_payment': 'payments.reverse',
    'admin_list_users': 'users.manage',
    'admin_create_user': 'users.manage',
    'admin_update_user': 'users.manage',
    'admin_reset_password': 'users.manage',
    'admin_import_users': 'users.manage',
    'admin_audit_log': 'audit.view',
    'request_customer_transfer': 'customers.transfer',
    'approve_customer_transfer': 'customers.transfer_decide',
    'reject_customer_transfer': 'customers.transfer_decide',
    'set_exchange_rate': 'fx.manage',
    'create_product': 'products.manage',
    'train_credit_model': 'scoring.manage',
    'rescore_loan': 'loans.review',
    'credit_score_preview': 'loans.apply',
    'update_product': 'products.manage',
    'create_gl_account': 'accounts.manage',
    'update_gl_account': 'accounts.manage',
    'update_account_role': 'accounts.manage',
    'post_manual_journal': 'journals.post',
    'reverse_manual_journal': 'journals.post',
    'update_accounting_settings': 'users.manage',
    'admin_create_branch': 'users.manage',
    'admin_update_branch': 'users.manage',
    'ai_train_model': 'scoring.manage',
    'ai_update_policy': 'scoring.manage',
    'ai_score_preview': 'loans.apply',
    'ai_rescore_loan': 'loans.review',
    'ai_fetch_telemetry': 'customers.edit',
    'audit_verify': 'audit.view',
}

# Roles that work in one branch (Administrators and Operations Managers cover all branches)
BRANCH_ROLES = {'Branch Manager', 'Loan Officer', 'Finance Officer'}

PUBLIC_ENDPOINTS = {'home', 'health', 'auth_setup_status', 'auth_setup', 'auth_login', 'static', 'public_track'}
PASSWORD_CHANGE_ALLOWED = {'auth_me', 'auth_change_password', 'auth_logout'}

SESSION_HOURS = 10
MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15


def load_secret_key():
    """Use SECRET_KEY from .env, or create one and keep it in instance/secret_key.txt."""
    key = os.environ.get('SECRET_KEY') or app.config.get('SECRET_KEY')
    if key and key not in ('dev', 'change-me', 'dev-secret-key-change-in-production'):   # placeholders are not secrets
        return key
    folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance')
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, 'secret_key.txt')
    if not os.path.exists(path):
        with open(path, 'w') as f:
            f.write(uuid.uuid4().hex + uuid.uuid4().hex)
    with open(path) as f:
        return f.read().strip()


token_signer = URLSafeTimedSerializer(load_secret_key(), salt='zm-lending-login')


def make_token(user):
    return token_signer.dumps({'uid': user.id, 'v': user.token_version or 0})


def can(user, permission):
    return user is not None and user.role in PERMISSIONS.get(permission, set())


def current_name():
    return g.user.full_name if getattr(g, 'user', None) else None


def audit_digest(entry):
    """SHA-256 over the entry's content and the previous entry's hash."""
    body = '|'.join(str(x if x is not None else '') for x in (
        entry.chain_seq, entry.prev_hash, entry.action, entry.entity_type, entry.entity_id,
        entry.user_id, entry.user_name, entry.details,
        entry.created_at.isoformat(timespec='microseconds') if entry.created_at else ''))
    return hashlib.sha256(body.encode('utf-8')).hexdigest()


def audit(action, entity_type, entity_id, details=''):
    """Record an action in the audit log (saved with the next commit). Entries form a hash chain."""
    user = getattr(g, 'user', None)
    last = AuditLog.query.filter(AuditLog.chain_seq.isnot(None)).order_by(AuditLog.chain_seq.desc()).first()
    entry = AuditLog(
        id=f"AUD-{uuid.uuid4().hex[:12].upper()}",
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id or '-')[:36],
        user_id=user.id if user else None,
        user_name=user.full_name if user else None,
        details=details,
        ip_address=(request.headers.get('X-Forwarded-For') or request.remote_addr or '')[:45] if has_request_context() else None,
        created_at=datetime.utcnow(),
        chain_seq=(last.chain_seq + 1) if last else 1,
        prev_hash=last.entry_hash if last else '0' * 64,
    )
    entry.entry_hash = audit_digest(entry)
    db.session.add(entry)
    db.session.flush()


def password_problem(password):
    password = password or ''
    if len(password) < 8:
        return 'Password must be at least 8 characters long'
    if not any(ch.isdigit() for ch in password) or not any(ch.isalpha() for ch in password):
        return 'Password must contain both letters and numbers'
    return None


def user_permissions(user):
    return sorted(p for p, roles in PERMISSIONS.items() if user.role in roles)


def user_scope(user):
    """None = sees every branch; otherwise the one branch_id the user is limited to."""
    if user is None or user.role == 'Administrator' or not user.branch_id:
        return None
    if user.branch_ref and user.branch_ref.is_all_branches:
        return None
    return user.branch_id


def scope():
    return user_scope(getattr(g, 'user', None))


def in_scope(customer):
    limit = scope()
    return limit is None or (customer is not None and customer.branch_id == limit)


def find_customer(customer_id):
    customer = db.session.get(Customer, customer_id) if customer_id else None
    return customer if customer and in_scope(customer) else None


def find_loan(loan_id):
    loan = db.session.get(Loan, loan_id)
    return loan if loan and in_scope(loan.customer) else None


def find_payment(payment_id):
    payment = db.session.get(Payment, payment_id)
    return payment if payment and in_scope(payment.customer) else None


def find_document(document_id):
    document = db.session.get(Document, document_id)
    return document if document and in_scope(document.customer) else None


def pending_transfer_for(customer):
    t = CustomerTransfer.query.filter_by(customer_id=customer.id, status='pending').first()
    return t.to_dict() if t else None


def customer_view(customer):
    """Full details for your own branch; only identity details for other branches (read-only)."""
    if in_scope(customer):
        return {**customer.to_dict(), 'can_act': True, 'read_only': False,
                'pending_transfer': pending_transfer_for(customer)}
    active = [l for l in customer.loans if l.status in ('active', 'defaulted', 'submitted', 'reviewed', 'approved')]
    return {
        'customer_id': customer.id,
        'title': customer.title,
        'first_name': customer.first_name,
        'last_name': customer.last_name,
        'name': f"{customer.first_name} {customer.last_name}",
        'national_id': customer.national_id,
        'phone': customer.phone,
        'city': customer.city,
        'status': customer.status,
        'branch_id': customer.branch_id,
        'branch_name': customer.branch.name if customer.branch else None,
        'date_created': customer.created_at.date().isoformat() if customer.created_at else None,
        'has_active_loan': bool(active),
        'active_loans': len(active),
        'can_act': False,
        'read_only': True,
        'pending_transfer': pending_transfer_for(customer)
    }


def customer_for_action(customer_id):
    """Customer the current user may work on. Returns (customer, error_response)."""
    customer = db.session.get(Customer, customer_id) if customer_id else None
    if not customer:
        return None, (jsonify({'error': 'Customer not found'}), 404)
    if not in_scope(customer):
        home = customer.branch.name if customer.branch else 'no branch'
        return None, (jsonify({
            'error': f'{customer.first_name} {customer.last_name} belongs to {home}. '
                     f'Request a transfer to your branch before working on this customer.',
            'code': 'OTHER_BRANCH', 'customer': customer_view(customer)
        }), 403)
    return customer, None


def scoped_customers(query, branch_id=None):
    limit = scope() or branch_id
    return query.filter(Customer.branch_id == limit) if limit else query


def scoped_loans(query, branch_id=None):
    limit = scope() or branch_id
    if not limit:
        return query
    return query.join(Customer, Loan.customer_id == Customer.id).filter(Customer.branch_id == limit)


def scoped_payments(query, branch_id=None):
    limit = scope() or branch_id
    if not limit:
        return query
    return query.join(Customer, Payment.customer_id == Customer.id).filter(Customer.branch_id == limit)


def user_payload(user):
    return {**user.to_dict(), 'permissions': user_permissions(user),
            'approval_limit': APPROVAL_LIMITS.get(user.role),
            'sees_all_branches': user_scope(user) is None}


@app.before_request
def require_login():
    """Every request needs a valid login, except the login screen itself."""
    if request.method == 'OPTIONS' or request.endpoint in PUBLIC_ENDPOINTS or request.endpoint is None:
        return None

    header = request.headers.get('Authorization', '')
    token = header[7:] if header.startswith('Bearer ') else None
    if not token and request.endpoint == 'get_document_file':
        token = request.args.get('token')      # images/links cannot send headers
    if not token:
        return jsonify({'error': 'Please log in', 'code': 'LOGIN_REQUIRED'}), 401

    try:
        payload = token_signer.loads(token, max_age=SESSION_HOURS * 3600)
    except SignatureExpired:
        return jsonify({'error': 'Your session has expired. Please log in again.', 'code': 'LOGIN_REQUIRED'}), 401
    except BadSignature:
        return jsonify({'error': 'Please log in', 'code': 'LOGIN_REQUIRED'}), 401

    user = db.session.get(StaffUser, payload.get('uid'))
    if not user or not user.is_active or (user.token_version or 0) != payload.get('v'):
        return jsonify({'error': 'Your session is no longer valid. Please log in again.', 'code': 'LOGIN_REQUIRED'}), 401
    g.user = user

    if user.must_change_password and request.endpoint not in PASSWORD_CHANGE_ALLOWED:
        return jsonify({'error': 'Please change your password first', 'code': 'PASSWORD_CHANGE_REQUIRED'}), 403

    needed = ENDPOINT_PERMISSIONS.get(request.endpoint)
    if needed and not can(user, needed):
        return jsonify({'error': f'Your role ({user.role}) is not allowed to do this'}), 403
    return None


@app.route('/api/auth/setup-status', methods=['GET'])
def auth_setup_status():
    return jsonify({'needs_setup': StaffUser.query.count() == 0}), 200


@app.route('/api/auth/setup', methods=['POST'])
def auth_setup():
    """Create the first Administrator. Only works while there are no staff accounts."""
    if StaffUser.query.count() > 0:
        return jsonify({'error': 'Setup has already been completed'}), 400
    data = request.get_json() or {}
    full_name = clean_text(data.get('full_name'))
    username = (clean_text(data.get('username')) or '').lower()
    if not full_name or not username:
        return jsonify({'error': 'Full name and username are required'}), 400
    problem = password_problem(data.get('password'))
    if problem:
        return jsonify({'error': problem}), 400

    user = StaffUser(
        id=f"USR-{uuid.uuid4().hex[:8].upper()}", username=username, full_name=full_name,
        email=clean_text(data.get('email')), role='Administrator',
        password_hash=generate_password_hash(data['password']),
        must_change_password=False, is_active=True, token_version=0,
        created_by='System setup', last_login=datetime.utcnow()
    )
    db.session.add(user)
    g.user = user
    audit('system.setup', 'staff_user', user.id, 'First administrator created')
    db.session.commit()
    return jsonify({'token': make_token(user), 'user': user_payload(user)}), 201


@app.route('/api/auth/login', methods=['POST'])
def auth_login():
    data = request.get_json() or {}
    username = (clean_text(data.get('username')) or '').lower()
    password = data.get('password') or ''
    user = StaffUser.query.filter(db.func.lower(StaffUser.username) == username).first()

    if user and user.locked_until and user.locked_until > datetime.utcnow():
        minutes = int((user.locked_until - datetime.utcnow()).total_seconds() // 60) + 1
        return jsonify({'error': f'Too many wrong attempts. Try again in {minutes} minute(s) '
                                 f'or ask an administrator to reset your password.'}), 423

    if not user or not check_password_hash(user.password_hash, password):
        if user:
            user.failed_attempts = (user.failed_attempts or 0) + 1
            if user.failed_attempts >= MAX_FAILED_LOGINS:
                user.locked_until = datetime.utcnow() + timedelta(minutes=LOCKOUT_MINUTES)
                user.failed_attempts = 0
            g.user = None
            audit('auth.login_failed', 'staff_user', user.id, f'Wrong password for {user.username}')
            db.session.commit()
        return jsonify({'error': 'Wrong username or password'}), 401

    if not user.is_active:
        return jsonify({'error': 'This account has been deactivated. Please contact an administrator.'}), 403

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login = datetime.utcnow()
    g.user = user
    audit('auth.login', 'staff_user', user.id, 'Logged in')
    db.session.commit()
    return jsonify({'token': make_token(user), 'user': user_payload(user)}), 200


@app.route('/api/auth/me', methods=['GET'])
def auth_me():
    return jsonify({'user': user_payload(g.user)}), 200


@app.route('/api/auth/logout', methods=['POST'])
def auth_logout():
    audit('auth.logout', 'staff_user', g.user.id, 'Logged out')
    db.session.commit()
    return jsonify({'success': True}), 200


@app.route('/api/auth/change-password', methods=['POST'])
def auth_change_password():
    data = request.get_json() or {}
    user = g.user
    if not check_password_hash(user.password_hash, data.get('current_password') or ''):
        return jsonify({'error': 'Your current password is not correct'}), 400
    new_password = data.get('new_password') or ''
    problem = password_problem(new_password)
    if problem:
        return jsonify({'error': problem}), 400
    if check_password_hash(user.password_hash, new_password):
        return jsonify({'error': 'The new password must be different from the current one'}), 400

    user.password_hash = generate_password_hash(new_password)
    user.must_change_password = False
    user.token_version = (user.token_version or 0) + 1
    audit('auth.password_changed', 'staff_user', user.id, 'Changed own password')
    db.session.commit()
    return jsonify({'token': make_token(user), 'user': user_payload(user)}), 200


# ---------------- Staff administration (Administrator only) ----------------

def active_admin_count(exclude_id=None):
    query = StaffUser.query.filter_by(role='Administrator', is_active=True)
    if exclude_id:
        query = query.filter(StaffUser.id != exclude_id)
    return query.count()


@app.route('/api/admin/users', methods=['GET'])
def admin_list_users():
    users = StaffUser.query.order_by(StaffUser.full_name).all()
    return jsonify({'users': [u.to_dict() for u in users], 'roles': ROLES,
                    'branch_roles': sorted(BRANCH_ROLES),
                    'permissions': {p: sorted(r) for p, r in PERMISSIONS.items()}}), 200


@app.route('/api/admin/users', methods=['POST'])
def admin_create_user():
    data = request.get_json() or {}
    full_name = clean_text(data.get('full_name'))
    username = (clean_text(data.get('username')) or '').lower()
    role = data.get('role')
    if not full_name or not username:
        return jsonify({'error': 'Full name and username are required'}), 400
    if not username.replace('.', '').replace('_', '').isalnum():
        return jsonify({'error': 'Username can only contain letters, numbers, dots and underscores'}), 400
    if role not in ROLES:
        return jsonify({'error': 'Please choose a valid role'}), 400
    if StaffUser.query.filter(db.func.lower(StaffUser.username) == username).first():
        return jsonify({'error': f'The username "{username}" is already taken'}), 409
    problem = password_problem(data.get('password'))
    if problem:
        return jsonify({'error': f'Temporary password: {problem.lower()}'}), 400
    branch_id, branch_error = branch_for_role(role, data.get('branch_id'))
    if branch_error:
        return jsonify({'error': branch_error}), 400

    user = StaffUser(
        id=f"USR-{uuid.uuid4().hex[:8].upper()}", username=username, full_name=full_name,
        email=clean_text(data.get('email')), phone=clean_text(data.get('phone')),
        role=role, branch_id=branch_id,
        password_hash=generate_password_hash(data['password']),
        must_change_password=True, is_active=True, token_version=0,
        created_by=current_name()
    )
    db.session.add(user)
    audit('staff.create', 'staff_user', user.id, f'Created {username} ({role})')
    db.session.commit()
    return jsonify({'user': user.to_dict()}), 201


@app.route('/api/admin/users/<user_id>', methods=['PUT'])
def admin_update_user(user_id):
    user = db.session.get(StaffUser, user_id)
    if not user:
        return jsonify({'error': 'Staff member not found'}), 404
    data = request.get_json() or {}

    new_role = data.get('role', user.role)
    new_active = bool(data.get('is_active', user.is_active))
    if new_role not in ROLES:
        return jsonify({'error': 'Please choose a valid role'}), 400
    removing_admin = user.role == 'Administrator' and user.is_active and \
        (new_role != 'Administrator' or not new_active)
    if removing_admin and active_admin_count(exclude_id=user.id) == 0:
        return jsonify({'error': 'There must always be at least one active Administrator'}), 400

    new_branch_id, branch_error = branch_for_role(new_role, data.get('branch_id', user.branch_id))
    if branch_error:
        return jsonify({'error': branch_error}), 400

    changes = []
    if new_branch_id != user.branch_id:
        old_name = user.branch_ref.name if user.branch_ref else 'no branch'
        new_branch = db.session.get(Branch, new_branch_id) if new_branch_id else None
        changes.append(f"branch {old_name} -> {new_branch.name if new_branch else 'all branches'}")
        user.branch_id = new_branch_id
    for field in ('full_name', 'email', 'phone'):
        if field in data:
            value = clean_text(data[field])
            if field == 'full_name' and not value:
                return jsonify({'error': 'Full name cannot be empty'}), 400
            if value != getattr(user, field):
                changes.append(field)
                setattr(user, field, value)
    if new_role != user.role:
        changes.append(f'role {user.role} -> {new_role}')
        user.role = new_role
        user.token_version = (user.token_version or 0) + 1
    if new_active != bool(user.is_active):
        changes.append('activated' if new_active else 'deactivated')
        user.is_active = new_active
        user.token_version = (user.token_version or 0) + 1
    if data.get('unlock'):
        user.locked_until = None
        user.failed_attempts = 0
        changes.append('unlocked')

    audit('staff.update', 'staff_user', user.id, f"{user.username}: {', '.join(changes) or 'no changes'}")
    db.session.commit()
    return jsonify({'user': user.to_dict()}), 200


@app.route('/api/admin/users/<user_id>/reset-password', methods=['POST'])
def admin_reset_password(user_id):
    user = db.session.get(StaffUser, user_id)
    if not user:
        return jsonify({'error': 'Staff member not found'}), 404
    data = request.get_json() or {}
    problem = password_problem(data.get('password'))
    if problem:
        return jsonify({'error': f'Temporary password: {problem.lower()}'}), 400
    user.password_hash = generate_password_hash(data['password'])
    user.must_change_password = True
    user.token_version = (user.token_version or 0) + 1
    user.locked_until = None
    user.failed_attempts = 0
    audit('staff.password_reset', 'staff_user', user.id, f'Password reset for {user.username}')
    db.session.commit()
    return jsonify({'user': user.to_dict()}), 200


# ---------------- Branches ----------------

def make_branch_code(name):
    base = ''.join(ch for ch in (name or '').upper() if ch.isalpha())[:3] or 'BR'
    code, n = base, 1
    while Branch.query.filter_by(code=code).first():
        n += 1
        code = f"{base}{n}"
    return code


def link_old_branch_names():
    """Turn branch names typed on staff accounts before branches existed into Branch records."""
    changed = False
    for user in StaffUser.query.filter(StaffUser.branch_id.is_(None), StaffUser.branch.isnot(None)).all():
        name = (user.branch or '').strip()
        if not name:
            continue
        branch = Branch.query.filter(db.func.lower(Branch.name) == name.lower()).first()
        if not branch:
            branch = Branch(id=f"BR-{uuid.uuid4().hex[:6].upper()}", name=name, code=make_branch_code(name),
                            is_active=True, created_by='Automatic (from staff records)')
            db.session.add(branch)
            db.session.flush()
        user.branch_id = branch.id
        changed = True
    if changed:
        db.session.commit()


def ensure_all_branch():
    """Make sure the special ALL branch exists (staff assigned to it see every branch)."""
    all_branch = Branch.query.filter_by(is_all_branches=True).first()
    if all_branch:
        return
    existing = Branch.query.filter((Branch.code == 'ALL') | (db.func.lower(Branch.name) == 'all')).first()
    if existing:
        existing.is_all_branches = True
    else:
        db.session.add(Branch(id=f"BR-{uuid.uuid4().hex[:6].upper()}", name='ALL', code='ALL',
                              is_active=True, is_all_branches=True, created_by='System'))
    db.session.commit()


with app.app_context():
    link_old_branch_names()
    ensure_all_branch()


def home_branch_for_customer(requested_branch_id):
    """A customer's home branch must be a real, open branch (not ALL). Returns (branch_id, error)."""
    if scope():
        return scope(), None
    branch_id = clean_text(requested_branch_id)
    if not branch_id:
        return None, 'Please choose the branch this customer belongs to'
    branch = db.session.get(Branch, branch_id)
    if not branch or not branch.is_active or branch.is_all_branches:
        return None, 'Please choose a valid branch for this customer'
    return branch.id, None


def branch_for_role(role, branch_id):
    """Check the branch chosen for a staff member. Returns (branch_id, error)."""
    branch_id = clean_text(branch_id)
    if branch_id:
        branch = db.session.get(Branch, branch_id)
        if not branch or not branch.is_active:
            return None, 'Please choose an active branch'
        return branch.id, None
    if role in BRANCH_ROLES:
        return None, f'A {role} must be assigned to a branch'
    return None, None


@app.route('/api/branches', methods=['GET'])
def list_branches():
    """All branches with headline figures (any logged-in user; also used for dropdowns)."""
    query = Branch.query
    if scope():
        query = query.filter(Branch.id == scope())
    branches = query.order_by(Branch.is_all_branches.desc(), Branch.name).all()
    result = []
    for b in branches:
        active_loans = Loan.query.join(Customer, Loan.customer_id == Customer.id) \
            .filter(Customer.branch_id == b.id, Loan.status.in_(('active', 'defaulted'))).all()
        result.append({
            **b.to_dict(),
            'staff_count': StaffUser.query.filter_by(branch_id=b.id, is_active=True).count(),
            'customer_count': Customer.query.filter_by(branch_id=b.id).count(),
            'active_loans': len(active_loans),
            'outstanding_by_currency': {cur: float(sum((Decimal(str(l.outstanding_balance or 0)) for l in active_loans
                                                        if (l.currency or 'USD') == cur), Decimal('0')))
                                        for cur in CURRENCIES}
        })
    return jsonify({'branches': result}), 200


def apply_branch_data(branch, data):
    for field in ('name', 'address', 'city', 'phone', 'email'):
        if field in data:
            setattr(branch, field, clean_text(data[field]))
    if 'code' in data:
        branch.code = (clean_text(data['code']) or '').upper()


@app.route('/api/admin/branches', methods=['POST'])
def admin_create_branch():
    data = request.get_json() or {}
    name = clean_text(data.get('name'))
    if not name:
        return jsonify({'error': 'Branch name is required'}), 400
    if Branch.query.filter(db.func.lower(Branch.name) == name.lower()).first():
        return jsonify({'error': f'A branch called "{name}" already exists'}), 409
    code = (clean_text(data.get('code')) or '').upper() or make_branch_code(name)
    if len(code) > 10 or not code.isalnum():
        return jsonify({'error': 'Branch code must be up to 10 letters or numbers, e.g. HRE'}), 400
    if Branch.query.filter_by(code=code).first():
        return jsonify({'error': f'The branch code {code} is already used'}), 409

    branch = Branch(id=f"BR-{uuid.uuid4().hex[:6].upper()}", is_active=True, created_by=current_name())
    apply_branch_data(branch, {**data, 'name': name, 'code': code})
    db.session.add(branch)
    audit('branch.create', 'branch', branch.id, f"{branch.name} ({branch.code})")
    db.session.commit()
    return jsonify({'branch': branch.to_dict()}), 201


@app.route('/api/admin/branches/<branch_id>', methods=['PUT'])
def admin_update_branch(branch_id):
    branch = db.session.get(Branch, branch_id)
    if not branch:
        return jsonify({'error': 'Branch not found'}), 404
    data = request.get_json() or {}

    if 'name' in data:
        name = clean_text(data['name'])
        if not name:
            return jsonify({'error': 'Branch name is required'}), 400
        clash = Branch.query.filter(db.func.lower(Branch.name) == name.lower(), Branch.id != branch.id).first()
        if clash:
            return jsonify({'error': f'A branch called "{name}" already exists'}), 409
    if 'code' in data:
        code = (clean_text(data['code']) or '').upper()
        if not code or len(code) > 10 or not code.isalnum():
            return jsonify({'error': 'Branch code must be up to 10 letters or numbers, e.g. HRE'}), 400
        if Branch.query.filter(Branch.code == code, Branch.id != branch.id).first():
            return jsonify({'error': f'The branch code {code} is already used'}), 409

    if 'is_active' in data and not data['is_active'] and branch.is_all_branches:
        return jsonify({'error': 'The ALL branch cannot be closed'}), 400
    if 'is_active' in data and not data['is_active'] and branch.is_active:
        staff = StaffUser.query.filter_by(branch_id=branch.id, is_active=True).count()
        if staff:
            return jsonify({'error': f'{staff} active staff member(s) are still assigned to this branch. '
                                     f'Move them to another branch first.'}), 400

    changes = []
    if 'is_active' in data and bool(data['is_active']) != bool(branch.is_active):
        branch.is_active = bool(data['is_active'])
        changes.append('reopened' if branch.is_active else 'closed')
    apply_branch_data(branch, data)
    audit('branch.update', 'branch', branch.id, f"{branch.name}: {', '.join(changes) or 'details updated'}")
    db.session.commit()
    return jsonify({'branch': branch.to_dict()}), 200


# ---------------- Bulk staff import ----------------

import csv
import io
import secrets
import string

ROLE_ALIASES = {
    'administrator': 'Administrator', 'admin': 'Administrator',
    'operations manager': 'Operations Manager', 'ops manager': 'Operations Manager',
    'operations': 'Operations Manager', 'om': 'Operations Manager',
    'branch manager': 'Branch Manager', 'manager': 'Branch Manager', 'bm': 'Branch Manager',
    'loan officer': 'Loan Officer', 'loans officer': 'Loan Officer', 'credit officer': 'Loan Officer',
    'lo': 'Loan Officer',
    'finance officer': 'Finance Officer', 'cashier': 'Finance Officer', 'accounts': 'Finance Officer',
    'fo': 'Finance Officer',
}

HEADER_ALIASES = {
    'full_name': {'full name', 'name', 'staff name', 'full names', 'name and surname', 'name & surname'},
    'username': {'username', 'user name', 'login', 'user id'},
    'role': {'role', 'position', 'job title', 'designation'},
    'branch': {'branch', 'branch name', 'branch code', 'office'},
    'email': {'email', 'email address', 'e-mail'},
    'phone': {'phone', 'phone number', 'mobile', 'cell', 'cellphone', 'contact', 'telephone'},
}

MAX_IMPORT_ROWS = 500


def temp_password():
    letters = 'abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ'
    digits = '23456789'
    chars = [secrets.choice(letters), secrets.choice(digits)] + \
            [secrets.choice(letters + digits) for _ in range(8)]
    secrets.SystemRandom().shuffle(chars)
    return ''.join(chars)


def normalise_header(text):
    text = str(text or '').strip().lower().replace('*', '').replace('_', ' ')
    text = ' '.join(text.split())
    for key, names in HEADER_ALIASES.items():
        if text in names:
            return key
    return None


def read_staff_file(uploaded):
    """Rows from an uploaded .csv or .xlsx file as lists of cell texts."""
    name = (uploaded.filename or '').lower()
    raw = uploaded.read()
    if name.endswith('.xlsx') or raw[:2] == b'PK':
        try:
            from openpyxl import load_workbook
        except ImportError:
            raise ValueError('To import Excel files the server needs openpyxl. In the backend folder run: '
                             'python -m pip install openpyxl  (or save the file as CSV and upload that).')
        sheet = load_workbook(io.BytesIO(raw), read_only=True, data_only=True).worksheets[0]
        return [['' if cell is None else str(cell).strip() for cell in row] for row in sheet.iter_rows(values_only=True)]
    if name.endswith('.xls'):
        raise ValueError('Old .xls files are not supported. In Excel choose File > Save As > Excel Workbook (.xlsx) or CSV.')
    for encoding in ('utf-8-sig', 'cp1252'):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError('Could not read the file. Save it as CSV (UTF-8) or Excel (.xlsx).')
    sample = text[:2000]
    delimiter = ';' if sample.count(';') > sample.count(',') else ','
    return [[cell.strip() for cell in row] for row in csv.reader(io.StringIO(text), delimiter=delimiter)]


def make_username(full_name, taken):
    parts = [''.join(ch for ch in p.lower() if ch.isalnum()) for p in full_name.split()]
    parts = [p for p in parts if p]
    if not parts:
        base = 'staff'
    elif len(parts) == 1:
        base = parts[0]
    else:
        base = f"{parts[0][0]}.{parts[-1]}"
    candidate, n = base, 1
    while candidate in taken:
        n += 1
        candidate = f"{base}{n}"
    return candidate


def check_import_rows(rows):
    """Validate every row. Nothing is saved here."""
    header_index = None
    for i, row in enumerate(rows[:10]):
        keys = [normalise_header(cell) for cell in row]
        if 'full_name' in keys and 'role' in keys:
            header_index, columns = i, keys
            break
    if header_index is None:
        raise ValueError('Could not find the header row. The file needs at least the columns "Full Name" and "Role" '
                         '(download the template to see the layout).')

    data_rows = [(header_index + 2 + n, r) for n, r in enumerate(rows[header_index + 1:]) if any(c for c in r)]
    if len(data_rows) > MAX_IMPORT_ROWS:
        raise ValueError(f'Too many rows ({len(data_rows)}). Import at most {MAX_IMPORT_ROWS} staff at a time.')

    branches = Branch.query.all()
    by_name = {b.name.lower(): b for b in branches}
    by_code = {b.code.lower(): b for b in branches}
    existing_usernames = {u.username.lower() for u in StaffUser.query.all()}
    all_staff = StaffUser.query.all()
    existing_emails = {(u.email or '').lower(): u for u in all_staff if u.email}
    existing_people = {(' '.join(u.full_name.lower().split()), u.branch_id): u for u in all_staff}
    taken = set(existing_usernames)
    seen_in_file, people_in_file, results = {}, {}, []

    for line, row in data_rows:
        value = {key: (row[i] if i < len(row) else '').strip() for i, key in enumerate(columns) if key}
        errors, warnings = [], []
        full_name = ' '.join(value.get('full_name', '').split())
        if not full_name:
            errors.append('Full name is missing')

        role_text = value.get('role', '')
        role = ROLE_ALIASES.get(role_text.lower().strip())
        if not role:
            errors.append(f'Unknown role "{role_text}"' if role_text else 'Role is missing')

        branch_text = value.get('branch', '')
        branch = by_name.get(branch_text.lower()) or by_code.get(branch_text.lower()) if branch_text else None
        if branch_text and not branch:
            errors.append(f'Branch "{branch_text}" not found')
        elif branch and not branch.is_active:
            errors.append(f'Branch "{branch.name}" is closed')
        elif not branch_text and role in BRANCH_ROLES:
            errors.append(f'A {role} must have a branch')

        username = value.get('username', '').lower()
        if username:
            if not username.replace('.', '').replace('_', '').isalnum():
                errors.append('Username can only contain letters, numbers, dots and underscores')
            elif username in existing_usernames:
                errors.append(f'Username "{username}" already exists in the system')
            elif username in seen_in_file:
                errors.append(f'Username "{username}" is used twice in the file (row {seen_in_file[username]})')
        elif full_name:
            username = make_username(full_name, taken)
            warnings.append('Username created automatically')
        if username:
            taken.add(username)
            seen_in_file.setdefault(username, line)

        email = value.get('email', '')
        if email and ('@' not in email or '.' not in email.split('@')[-1]):
            errors.append(f'Email "{email}" does not look right')
        elif email and email.lower() in existing_emails:
            errors.append(f'Already has an account: {existing_emails[email.lower()].username} uses this email')

        # Same person already registered, or listed twice in the file
        person_key = (' '.join(full_name.lower().split()), branch.id if branch else None)
        if full_name and person_key in existing_people:
            errors.append(f'Already has an account at this branch (username {existing_people[person_key].username})')
        elif full_name and person_key in people_in_file:
            errors.append(f'Listed twice in the file (also row {people_in_file[person_key]})')
        if full_name:
            people_in_file.setdefault(person_key, line)

        results.append({
            'row': line, 'full_name': full_name, 'username': username, 'role': role or role_text,
            'branch_id': branch.id if branch else None,
            'branch': branch.name if branch else (branch_text or ('All branches' if role and role not in BRANCH_ROLES else '')),
            'email': email, 'phone': value.get('phone', ''),
            'errors': errors, 'warnings': warnings, 'ok': not errors
        })
    return results


@app.route('/api/admin/users/import', methods=['POST'])
def admin_import_users():
    """Check (dry run) or create staff accounts from a CSV / Excel file."""
    uploaded = request.files.get('file')
    if not uploaded or not uploaded.filename:
        return jsonify({'error': 'Please choose a file to upload'}), 400
    try:
        rows = check_import_rows(read_staff_file(uploaded))
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        return jsonify({'error': f'Could not read the file: {e}'}), 400
    if not rows:
        return jsonify({'error': 'The file has no staff rows under the header'}), 400

    valid = [r for r in rows if r['ok']]
    summary = {'total': len(rows), 'valid': len(valid), 'invalid': len(rows) - len(valid)}
    if request.form.get('confirm') != '1':
        return jsonify({'rows': rows, 'summary': summary, 'created': []}), 200

    if not valid:
        return jsonify({'error': 'There are no valid rows to import'}), 400

    created = []
    try:
        for r in valid:
            password = temp_password()
            user = StaffUser(
                id=f"USR-{uuid.uuid4().hex[:8].upper()}", username=r['username'], full_name=r['full_name'],
                email=r['email'] or None, phone=r['phone'] or None, role=r['role'], branch_id=r['branch_id'],
                password_hash=generate_password_hash(password), must_change_password=True,
                is_active=True, token_version=0, created_by=current_name()
            )
            db.session.add(user)
            audit('staff.create', 'staff_user', user.id, f"Imported {r['username']} ({r['role']}, {r['branch']})")
            created.append({'full_name': r['full_name'], 'username': r['username'], 'role': r['role'],
                            'branch': r['branch'], 'temporary_password': password})
        audit('staff.import', 'staff_user', '-', f"Bulk import from {uploaded.filename}: {len(created)} created, "
                                                  f"{summary['invalid']} skipped")
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': 'Some usernames were taken while importing. Check the file again and retry.'}), 409
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

    return jsonify({'rows': rows, 'summary': {**summary, 'created': len(created)}, 'created': created}), 201


@app.route('/api/admin/audit', methods=['GET'])
def admin_audit_log():
    query = AuditLog.query
    if request.args.get('user'):
        query = query.filter(AuditLog.user_name.ilike(f"%{request.args['user']}%"))
    if request.args.get('action'):
        query = query.filter(AuditLog.action.like(f"{request.args['action']}%"))
    if request.args.get('entity'):
        query = query.filter(AuditLog.entity_id.ilike(f"%{request.args['entity']}%"))
    limit = min(request.args.get('limit', 300, type=int), 2000)
    entries = query.order_by(AuditLog.created_at.desc()).limit(limit).all()
    return jsonify({'entries': [{
        'id': e.id, 'time': e.created_at.isoformat() if e.created_at else None,
        'user': e.user_name or 'System', 'action': e.action, 'entity_type': e.entity_type,
        'entity_id': e.entity_id, 'details': e.details, 'ip': e.ip_address,
        'seq': e.chain_seq, 'hash': e.entry_hash
    } for e in entries]}), 200


# ============================================================================
# HEALTH CHECK ENDPOINTS
# ============================================================================

@app.route('/', methods=['GET'])
def home():
    """API home endpoint."""
    return jsonify({
        'status': 'operational',
        'service': 'Loan Africa - Microlending Management System',
        'version': '2.1.0',
        'database': 'PostgreSQL',
        'endpoints': 'See /docs',
        'objectives': {
            '1': 'KYC Module (21 endpoints)',
            '2': 'Credit Scoring (5 endpoints)',
            '3': 'Loan Disbursement (9 endpoints)',
            '4': 'Payment Processing (15 endpoints)',
            '5': 'Analytics & Reporting (20+ endpoints)'
        }
    })

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    try:
        # Test database connection
        db.session.execute(text('SELECT 1'))
        db_status = 'healthy'
        db_message = 'Connected'
    except Exception as e:
        db_status = 'unhealthy'
        db_message = str(e)
    
    return jsonify({
        'status': 'operational',
        'timestamp': datetime.utcnow().isoformat(),
        'database': {
            'status': db_status,
            'message': db_message
        },
        'modules': {
            'kyc': 'operational',
            'credit_scoring': 'operational',
            'loan_management': 'operational',
            'payment_processing': 'operational',
            'analytics': 'operational',
            'reporting': 'operational'
        }
    }), 200 if db_status == 'healthy' else 503

@app.route('/database/info', methods=['GET'])
def database_info():
    """Get database information."""
    from database_config import DatabaseHealthCheck
    
    with app.app_context():
        table_counts = DatabaseHealthCheck.get_table_counts(app, db)
        
        return jsonify({
            'database': ENVIRONMENT,
            'connection_url': app.config.get('SQLALCHEMY_DATABASE_URI', '').split('@')[1] if '@' in app.config.get('SQLALCHEMY_DATABASE_URI', '') else 'Unknown',
            'tables': table_counts,
            'total_records': sum(table_counts.values()),
            'timestamp': datetime.utcnow().isoformat()
        })

# ============================================================================
# SAMPLE ENDPOINTS - CUSTOMER MANAGEMENT
# ============================================================================

# Fields the frontend form can send, grouped by type
TEXT_FIELDS = [
    'title', 'first_name', 'last_name', 'national_id', 'id_type',
    'address', 'city', 'country', 'phone', 'alternate_phone', 'email',
    'employment_sector', 'workplace_address', 'occupation',
    'employment_number', 'employment_status',
    'bank_name', 'bank_branch', 'account_number', 'status',
    'gender', 'area_type'
]
MONEY_FIELDS = ['net_salary', 'other_income', 'monthly_expenses']


def clean_text(value):
    """Turn empty strings into None so unique columns (like email) don't clash."""
    if value is None:
        return None
    value = str(value).strip()
    return value or None


def parse_money(value):
    if value in (None, ''):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f"Invalid amount: {value}")


def parse_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(str(value)[:10], '%Y-%m-%d').date()
    except ValueError:
        raise ValueError(f"Invalid date (use YYYY-MM-DD): {value}")


def apply_customer_data(customer, data):
    """Copy form data onto a Customer object."""
    for field in TEXT_FIELDS:
        if field in data:
            setattr(customer, field, clean_text(data[field]))

    for field in MONEY_FIELDS:
        if field in data:
            setattr(customer, field, parse_money(data[field]))

    if 'date_of_birth' in data:
        customer.date_of_birth = parse_date(data['date_of_birth'])

    if 'salary_currency' in data:
        customer.salary_currency = normalise_currency(data.get('salary_currency'), 'USD')

    if 'declaration_accepted' in data:
        accepted = bool(data['declaration_accepted'])
        if accepted and not customer.declaration_accepted:
            customer.declaration_date = datetime.utcnow()
        customer.declaration_accepted = accepted


def duplicate_error_message():
    return ('A customer with this phone number, email or national ID already exists.')


def find_duplicate(data, exclude_id=None):
    """Existing customer with the same national ID, phone or email (any branch)."""
    checks = []
    for field, label in (('national_id', 'national ID'), ('phone', 'phone number'), ('email', 'email')):
        value = clean_text(data.get(field))
        if value:
            checks.append((getattr(Customer, field), value, label))
    for column, value, label in checks:
        query = Customer.query.filter(db.func.lower(column) == value.lower())
        if exclude_id:
            query = query.filter(Customer.id != exclude_id)
        existing = query.first()
        if existing:
            return existing, label
    return None, None


def duplicate_response(existing, label):
    home = existing.branch.name if existing.branch else 'no branch'
    mine = in_scope(existing)
    message = (f"{existing.first_name} {existing.last_name} ({existing.id}) is already registered "
               f"with this {label} at {home}.")
    message += ' Open the existing record instead.' if mine else ' Request a transfer to your branch instead.'
    return jsonify({'error': message, 'code': 'DUPLICATE_CUSTOMER',
                    'existing_customer': customer_view(existing)}), 409


@app.route('/api/v1/customers', methods=['POST'])
def create_customer():
    """Create a new customer with all ELAND application form details."""
    try:
        data = request.get_json() or {}

        # Validate required fields
        required = ['first_name', 'last_name', 'phone', 'national_id']
        missing = [field for field in required if not clean_text(data.get(field))]
        if missing:
            return jsonify({'error': f"Missing required fields: {', '.join(missing)}"}), 400

        existing, label = find_duplicate(data)
        if existing:
            return duplicate_response(existing, label)

        customer = Customer(
            id=f"CUST-{uuid.uuid4().hex[:8].upper()}",
            id_type='National ID',
            status='active'
        )
        apply_customer_data(customer, data)
        if not customer.id_type:
            customer.id_type = 'National ID'
        if not customer.status:
            customer.status = 'active'

        customer.created_by = current_name()
        branch_id, branch_error = home_branch_for_customer(data.get('branch_id'))
        if branch_error:
            db.session.rollback()
            return jsonify({'error': branch_error}), 400
        customer.branch_id = branch_id
        db.session.add(customer)
        audit('customer.create', 'customer', customer.id, f"{customer.first_name} {customer.last_name}")
        db.session.commit()

        return jsonify({
            'success': True,
            'customer_id': customer.id,
            'customer': customer.to_dict(),
            'message': 'Customer created successfully'
        }), 201

    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': duplicate_error_message()}), 409
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v1/customers/list', methods=['GET'])
def list_customers():
    """List all customers with full details."""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 1000, type=int)

        query = Customer.query
        if request.args.get('mine') and scope():
            query = query.filter(Customer.branch_id == scope())
        if request.args.get('branch_id'):
            query = query.filter(Customer.branch_id == request.args['branch_id'])
        if request.args.get('unassigned'):
            query = query.filter(Customer.branch_id.is_(None))
        paginated = query.order_by(Customer.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )

        return jsonify({
            'customers': [customer_view(customer) for customer in paginated.items],
            'total': paginated.total,
            'pages': paginated.pages,
            'current_page': page
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/v1/customers/<customer_id>', methods=['GET'])
def get_customer(customer_id):
    """Get customer details."""
    try:
        customer = db.session.get(Customer, customer_id)
        if not customer:
            return jsonify({'error': 'Customer not found'}), 404

        return jsonify(customer_view(customer)), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/v1/customers/<customer_id>/update', methods=['PUT'])
def update_customer(customer_id):
    """Update an existing customer."""
    try:
        customer, blocked = customer_for_action(customer_id)
        if blocked:
            return blocked

        data = request.get_json() or {}
        existing, label = find_duplicate(data, exclude_id=customer.id)
        if existing:
            return duplicate_response(existing, label)
        apply_customer_data(customer, data)

        # Required fields must not be blanked out
        for field in ['first_name', 'last_name', 'phone', 'national_id']:
            if not getattr(customer, field):
                db.session.rollback()
                return jsonify({'error': f'{field} cannot be empty'}), 400

        moved = ''
        if scope() is None and clean_text(data.get('branch_id')) and data.get('branch_id') != customer.branch_id:
            branch_id, branch_error = home_branch_for_customer(data.get('branch_id'))
            if branch_error:
                db.session.rollback()
                return jsonify({'error': branch_error}), 400
            old = customer.branch.name if customer.branch else 'no branch'
            customer.branch_id = branch_id
            for t in CustomerTransfer.query.filter_by(customer_id=customer.id, status='pending').all():
                t.status = 'cancelled'
                t.decided_by = current_name()
                t.decided_at = datetime.utcnow()
                t.decision_notes = 'Customer moved directly by head office'
            db.session.flush()
            moved = f" - moved from {old} to {db.session.get(Branch, branch_id).name}"
        audit('customer.update', 'customer', customer.id, f"{customer.first_name} {customer.last_name}{moved}")
        db.session.commit()

        return jsonify({
            'success': True,
            'customer': customer.to_dict(),
            'message': 'Customer updated successfully'
        }), 200

    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except IntegrityError:
        db.session.rollback()
        return jsonify({'error': duplicate_error_message()}), 409
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v1/customers/<customer_id>/delete', methods=['DELETE'])
def delete_customer(customer_id):
    """Delete a customer (only if they have no loans or payments)."""
    try:
        customer, blocked = customer_for_action(customer_id)
        if blocked:
            return blocked

        if customer.loans or customer.payments:
            return jsonify({
                'error': 'This customer has loans or payments and cannot be deleted. '
                         'Set their status to inactive instead.'
            }), 409

        for document in customer.documents:
            remove_document_file(document)
            db.session.delete(document)
        for application in customer.kyc_applications:
            db.session.delete(application)

        audit('customer.delete', 'customer', customer.id, f"{customer.first_name} {customer.last_name}")
        db.session.delete(customer)
        db.session.commit()

        return jsonify({'success': True, 'message': 'Customer deleted successfully'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

# ============================================================================
# CUSTOMER DOCUMENTS (photos, ID, payslips, etc.)
# ============================================================================

DOCUMENT_TYPES = [
    'Client photo',
    'Client holding ID',
    'National ID - front',
    'National ID - back',
    'Payslip',
    'Bank statement',
    'Proof of residence',
    'Employment confirmation letter',
    'Signed application form',
    'Signed loan agreement',
    'Other'
]

# Documents a customer must have before a loan is processed
REQUIRED_DOCUMENT_TYPES = ['Client photo', 'Client holding ID', 'National ID - front', 'Payslip']

# Allowed file types, checked by the file's actual content (not just its name)
FILE_SIGNATURES = {
    'image/jpeg': [b'\xff\xd8\xff'],
    'image/png': [b'\x89PNG\r\n\x1a\n'],
    'application/pdf': [b'%PDF'],
    'image/webp': [b'RIFF'],
}
EXTENSIONS = {'image/jpeg': '.jpg', 'image/png': '.png', 'application/pdf': '.pdf', 'image/webp': '.webp'}


def detect_file_type(file_storage):
    head = file_storage.stream.read(16)
    file_storage.stream.seek(0)
    for content_type, signatures in FILE_SIGNATURES.items():
        for signature in signatures:
            if head.startswith(signature):
                if content_type == 'image/webp' and head[8:12] != b'WEBP':
                    continue
                return content_type
    return None


def remove_document_file(document):
    if document.file_path:
        path = os.path.join(UPLOAD_FOLDER, document.file_path)
        if os.path.isfile(path):
            os.remove(path)


@app.route('/api/v1/documents/types', methods=['GET'])
def document_types():
    return jsonify({
        'types': DOCUMENT_TYPES,
        'required': REQUIRED_DOCUMENT_TYPES,
        'max_upload_mb': MAX_UPLOAD_MB
    }), 200


@app.route('/api/v1/customers/<customer_id>/documents', methods=['GET'])
def list_customer_documents(customer_id):
    customer, blocked = customer_for_action(customer_id)
    if blocked:
        return blocked

    documents = sorted(customer.documents, key=lambda d: d.created_at or datetime.min, reverse=True)
    present = {d.document_type for d in documents if d.status != 'rejected'}
    return jsonify({
        'documents': [d.to_dict() for d in documents],
        'required': REQUIRED_DOCUMENT_TYPES,
        'missing_required': [t for t in REQUIRED_DOCUMENT_TYPES if t not in present]
    }), 200


@app.route('/api/v1/customers/<customer_id>/upload-document', methods=['POST'])
def upload_customer_document(customer_id):
    try:
        customer, blocked = customer_for_action(customer_id)
        if blocked:
            return blocked

        uploaded = request.files.get('file')
        if not uploaded or not uploaded.filename:
            return jsonify({'error': 'Please choose a file to upload'}), 400

        document_type = clean_text(request.form.get('document_type'))
        if document_type not in DOCUMENT_TYPES:
            return jsonify({'error': 'Please choose a valid document type'}), 400

        content_type = detect_file_type(uploaded)
        if not content_type:
            return jsonify({'error': 'Only photos (JPG, PNG, WEBP) and PDF files are allowed'}), 400

        document_id = f"DOC-{uuid.uuid4().hex[:10].upper()}"
        folder = os.path.join(UPLOAD_FOLDER, secure_filename(customer.id))
        os.makedirs(folder, exist_ok=True)
        stored_name = f"{document_id}{EXTENSIONS[content_type]}"
        full_path = os.path.join(folder, stored_name)
        uploaded.save(full_path)

        document = Document(
            id=document_id,
            customer_id=customer.id,
            document_type=document_type,
            document_number=clean_text(request.form.get('document_number')),
            expiry_date=parse_date(request.form.get('expiry_date')),
            verification_notes=clean_text(request.form.get('notes')),
            status='pending',
            file_path=os.path.join(secure_filename(customer.id), stored_name),
            original_filename=secure_filename(uploaded.filename) or stored_name,
            content_type=content_type,
            file_size=os.path.getsize(full_path),
            uploaded_by=current_name()
        )
        db.session.add(document)
        audit('document.upload', 'document', document.id, f"{document_type} for {customer.id}")
        db.session.commit()

        return jsonify({'success': True, 'document': document.to_dict()}), 201

    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v1/documents/<document_id>/file', methods=['GET'])
def get_document_file(document_id):
    document = find_document(document_id)
    if not document or not document.file_path:
        return jsonify({'error': 'Document not found'}), 404

    path = os.path.abspath(os.path.join(UPLOAD_FOLDER, document.file_path))
    if not path.startswith(os.path.abspath(UPLOAD_FOLDER)) or not os.path.isfile(path):
        return jsonify({'error': 'File not found'}), 404

    download = request.args.get('download') == '1'
    return send_file(
        path,
        mimetype=document.content_type,
        as_attachment=download,
        download_name=document.original_filename or os.path.basename(path)
    )


@app.route('/api/v1/documents/<document_id>/verify', methods=['PUT'])
def verify_document(document_id):
    try:
        document = find_document(document_id)
        if not document:
            return jsonify({'error': 'Document not found'}), 404

        data = request.get_json() or {}
        status = data.get('status')
        if status not in ('verified', 'rejected', 'pending'):
            return jsonify({'error': 'Status must be verified, rejected or pending'}), 400
        verified_by = current_name()
        if status == 'rejected' and not clean_text(data.get('notes')):
            return jsonify({'error': 'Please give a reason for rejecting the document'}), 400

        document.status = status
        document.verified_by = verified_by
        document.verified_at = datetime.utcnow() if status != 'pending' else None
        if 'notes' in data:
            document.verification_notes = clean_text(data.get('notes'))
        audit(f'document.{status}', 'document', document.id,
              f"{document.document_type} for {document.customer_id}" + (f": {data.get('notes')}" if status == 'rejected' else ''))
        db.session.commit()

        return jsonify({'success': True, 'document': document.to_dict()}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v1/documents/<document_id>', methods=['DELETE'])
def delete_document(document_id):
    try:
        document = find_document(document_id)
        if not document:
            return jsonify({'error': 'Document not found'}), 404
        if document.status == 'verified':
            return jsonify({'error': 'Verified documents cannot be deleted. Reject it first if it is wrong.'}), 409

        audit('document.delete', 'document', document.id, f"{document.document_type} for {document.customer_id}")
        remove_document_file(document)
        db.session.delete(document)
        db.session.commit()
        return jsonify({'success': True}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# ============================================================================
# CURRENCIES & EXCHANGE RATES (USD and ZiG)
# ============================================================================

CURRENCIES = ['USD', 'ZiG']
REPORTING_CURRENCY = 'USD'
CURRENCY_ALIASES = {'usd': 'USD', 'us$': 'USD', '$': 'USD', 'us dollar': 'USD', 'us dollars': 'USD',
                    'zig': 'ZiG', 'zwg': 'ZiG', 'zimbabwe gold': 'ZiG', 'zwl': 'ZiG'}
FX_CHANGE_WARNING = Decimal('0.20')        # ask for confirmation if a new rate moves more than 20%


def normalise_currency(text, default=None):
    if not text:
        return default
    return CURRENCY_ALIASES.get(str(text).strip().lower(), default)


def rate_on(day=None):
    """The exchange rate in force on a day (latest rate entered on or before it)."""
    day = day or date.today()
    return ExchangeRate.query.filter(ExchangeRate.rate_date <= day) \
        .order_by(ExchangeRate.rate_date.desc()).first()


def convert(amount, from_currency, to_currency, day=None):
    """Convert between USD and ZiG. Returns (converted_amount, zig_per_usd used or None)."""
    amount = d(amount)
    if from_currency == to_currency:
        return amount, None
    rate = rate_on(day)
    if not rate:
        raise ValueError(f"No USD/ZiG exchange rate has been entered for {(day or date.today()).strftime('%d/%m/%Y')}. "
                         f"Ask an administrator to enter today's rate first.")
    zig_per_usd = d(rate.zig_per_usd)
    converted = amount * zig_per_usd if from_currency == 'USD' else amount / zig_per_usd
    return q2(converted), zig_per_usd


def to_usd(amount, currency, day=None):
    """USD equivalent for combined totals (None if no rate is available yet)."""
    if (currency or 'USD') == 'USD':
        return d(amount)
    try:
        return convert(amount, currency, 'USD', day)[0]
    except ValueError:
        return None


def currency_param():
    """?currency=USD|ZiG for reports that cannot mix currencies (default USD)."""
    return normalise_currency(request.args.get('currency'), REPORTING_CURRENCY) or REPORTING_CURRENCY


def fmt_money(amount, currency):
    return f"{currency or 'USD'} {d(amount):,.2f}"


def migrate_old_currency():
    """Loans and payments created before USD/ZiG support were labelled ZWL: they become ZiG."""
    changed = 0
    for model in (Loan, Payment):
        for row in model.query.filter((model.currency.is_(None)) | (model.currency == 'ZWL')).all():
            row.currency = 'ZiG'
            changed += 1
    for customer in Customer.query.filter(Customer.salary_currency.is_(None)).all():
        customer.salary_currency = 'USD'
        changed += 1
    if changed:
        db.session.commit()
        print(f"✓ Updated {changed} old ZWL record(s) to ZiG / USD")


with app.app_context():
    migrate_old_currency()


@app.route('/api/v1/fx/current', methods=['GET'])
def fx_current():
    day = parse_date(request.args.get('date')) if request.args.get('date') else date.today()
    rate = rate_on(day)
    return jsonify({
        'currencies': CURRENCIES,
        'reporting_currency': REPORTING_CURRENCY,
        'date': day.isoformat(),
        'rate': rate.to_dict() if rate else None,
        'is_today': bool(rate and rate.rate_date == date.today())
    }), 200


@app.route('/api/v1/fx/rates', methods=['GET'])
def fx_rates():
    rates = ExchangeRate.query.order_by(ExchangeRate.rate_date.desc()).limit(365).all()
    return jsonify({'rates': [r.to_dict() for r in rates]}), 200


@app.route('/api/v1/fx/rates', methods=['POST'])
def set_exchange_rate():
    data = request.get_json() or {}
    try:
        day = parse_date(data.get('rate_date')) or date.today()
        value = d(data.get('zig_per_usd'))
    except (ValueError, InvalidOperation):
        return jsonify({'error': 'Enter a valid date and rate'}), 400
    if value <= 0:
        return jsonify({'error': 'The rate must be greater than zero'}), 400
    if day > date.today():
        return jsonify({'error': 'Rates cannot be entered for future dates'}), 400

    previous = ExchangeRate.query.filter(ExchangeRate.rate_date < day).order_by(ExchangeRate.rate_date.desc()).first()
    if previous and not data.get('confirm'):
        change = abs(value - d(previous.zig_per_usd)) / d(previous.zig_per_usd)
        if change > FX_CHANGE_WARNING:
            return jsonify({
                'error': f"This rate is {change * 100:.0f}% different from the last rate "
                         f"({float(previous.zig_per_usd):,.4f} on {previous.rate_date.strftime('%d/%m/%Y')}). "
                         f"Please check it, then confirm.",
                'code': 'CONFIRM_RATE'
            }), 409

    rate = ExchangeRate.query.filter_by(rate_date=day).first()
    old = float(rate.zig_per_usd) if rate else None
    if not rate:
        rate = ExchangeRate(id=f"FX-{uuid.uuid4().hex[:8].upper()}", rate_date=day)
        db.session.add(rate)
    rate.zig_per_usd = value
    rate.source = clean_text(data.get('source'))
    rate.notes = clean_text(data.get('notes'))
    rate.entered_by = current_name()
    audit('fx.rate', 'exchange_rate', rate.id,
          f"{day.isoformat()}: 1 USD = {value} ZiG" + (f" (was {old})" if old is not None else ''))
    db.session.commit()
    return jsonify({'rate': rate.to_dict()}), 201


# ============================================================================
# CUSTOMER TRANSFERS BETWEEN BRANCHES
# ============================================================================

def can_decide_transfer(transfer):
    """Managers of the customer's current branch, or managers who see all branches."""
    if not can(g.user, 'customers.transfer_decide'):
        return False
    return scope() is None or (transfer.from_branch_id and scope() == transfer.from_branch_id)


def transfer_view(transfer):
    return {**transfer.to_dict(),
            'can_decide': transfer.status == 'pending' and can_decide_transfer(transfer),
            'can_cancel': transfer.status == 'pending' and
                          (transfer.requested_by_id == g.user.id or scope() is None)}


@app.route('/api/v1/customers/<customer_id>/transfer-request', methods=['POST'])
def request_customer_transfer(customer_id):
    customer = db.session.get(Customer, customer_id)
    if not customer:
        return jsonify({'error': 'Customer not found'}), 404
    if scope() is None:
        return jsonify({'error': 'You can see all branches: edit the customer and change their branch directly'}), 400
    if customer.branch_id == scope():
        return jsonify({'error': 'This customer already belongs to your branch'}), 400
    if CustomerTransfer.query.filter_by(customer_id=customer.id, status='pending').first():
        return jsonify({'error': 'A transfer request for this customer is already waiting for a decision'}), 409
    reason = clean_text((request.get_json() or {}).get('reason'))
    if not reason:
        return jsonify({'error': 'Please give a reason for the transfer'}), 400

    transfer = CustomerTransfer(
        id=f"TRF-{uuid.uuid4().hex[:8].upper()}", customer_id=customer.id,
        from_branch_id=customer.branch_id, to_branch_id=scope(), reason=reason, status='pending',
        requested_by=g.user.full_name, requested_by_id=g.user.id
    )
    db.session.add(transfer)
    db.session.flush()
    audit('customer.transfer_request', 'customer', customer.id,
          f"{transfer.from_branch.name if transfer.from_branch else 'No branch'} -> {transfer.to_branch.name}: {reason}")
    db.session.commit()
    return jsonify({'transfer': transfer_view(transfer)}), 201


@app.route('/api/v1/transfers', methods=['GET'])
def list_customer_transfers():
    query = CustomerTransfer.query
    if request.args.get('status'):
        query = query.filter_by(status=request.args['status'])
    if scope():
        query = query.filter((CustomerTransfer.to_branch_id == scope()) |
                             (CustomerTransfer.from_branch_id == scope()))
    transfers = query.order_by(CustomerTransfer.created_at.desc()).limit(300).all()
    return jsonify({'transfers': [transfer_view(t) for t in transfers]}), 200


def decide_transfer(transfer_id, approve):
    transfer = db.session.get(CustomerTransfer, transfer_id)
    if not transfer or (scope() and scope() not in (transfer.from_branch_id, transfer.to_branch_id)):
        return jsonify({'error': 'Transfer request not found'}), 404
    if transfer.status != 'pending':
        return jsonify({'error': f'This request has already been {transfer.status}'}), 400
    if not can_decide_transfer(transfer):
        return jsonify({'error': "Only a manager of the customer's current branch, or head office, can decide this"}), 403
    notes = clean_text((request.get_json() or {}).get('notes'))
    if not approve and not notes:
        return jsonify({'error': 'Please give a reason for rejecting the transfer'}), 400

    transfer.status = 'approved' if approve else 'rejected'
    transfer.decided_by = g.user.full_name
    transfer.decided_at = datetime.utcnow()
    transfer.decision_notes = notes
    customer = transfer.customer
    if approve:
        customer.branch_id = transfer.to_branch_id
    audit(f"customer.transfer_{'approved' if approve else 'rejected'}", 'customer', customer.id,
          f"{transfer.from_branch.name if transfer.from_branch else 'No branch'} -> {transfer.to_branch.name}"
          + (f": {notes}" if notes else ''))
    db.session.commit()
    return jsonify({'transfer': transfer_view(transfer)}), 200


@app.route('/api/v1/transfers/<transfer_id>/approve', methods=['POST'])
def approve_customer_transfer(transfer_id):
    return decide_transfer(transfer_id, True)


@app.route('/api/v1/transfers/<transfer_id>/reject', methods=['POST'])
def reject_customer_transfer(transfer_id):
    return decide_transfer(transfer_id, False)


@app.route('/api/v1/transfers/<transfer_id>/cancel', methods=['POST'])
def cancel_customer_transfer(transfer_id):
    transfer = db.session.get(CustomerTransfer, transfer_id)
    if not transfer or (scope() and scope() not in (transfer.from_branch_id, transfer.to_branch_id)):
        return jsonify({'error': 'Transfer request not found'}), 404
    if transfer.status != 'pending':
        return jsonify({'error': f'This request has already been {transfer.status}'}), 400
    if transfer.requested_by_id != g.user.id and scope() is not None:
        return jsonify({'error': 'Only the person who asked for the transfer can cancel it'}), 403
    transfer.status = 'cancelled'
    transfer.decided_by = g.user.full_name
    transfer.decided_at = datetime.utcnow()
    audit('customer.transfer_cancelled', 'customer', transfer.customer_id, 'Transfer request cancelled')
    db.session.commit()
    return jsonify({'transfer': transfer_view(transfer)}), 200


# ============================================================================
# SAMPLE ENDPOINTS - LOAN MANAGEMENT
# ============================================================================

@app.route('/api/v3/loans/list', methods=['GET'])
def list_loans():
    """List all loans."""
    try:
        status = request.args.get('status')
        customer_id = request.args.get('customer_id')
        
        query = scoped_loans(Loan.query, request.args.get('branch_id'))
        
        if status:
            query = query.filter_by(status=status)
        if customer_id:
            query = query.filter_by(customer_id=customer_id)
        loans = query.order_by(Loan.created_at.desc()).all()
        for loan in loans:
            accrue_penalties(loan)
        db.session.commit()
        
        result = []
        for loan in loans:
            customer = loan.customer
            result.append({
                'loan_id': loan.id,
                'currency': loan.currency or 'USD',
                'product_id': loan.product_id,
                'product_name': loan.product.name if loan.product else None,
                'product_code': loan.product.code if loan.product else None,
                'admin_fee_percent': float(loan.admin_fee_rate * 100) if loan.admin_fee_rate is not None else float(ADMIN_FEE_RATE * 100),
                'penalty_rate': float(loan.penalty_rate) if loan.penalty_rate is not None else float(PENALTY_RATE_MONTHLY),
                'penalty_grace_days': loan.penalty_grace_days if loan.penalty_grace_days is not None else PENALTY_GRACE_DAYS,
                'default_days': loan.default_days or DEFAULT_DAYS,
                'gl_account': loan_principal_account(loan),
                **loan_score_view(loan),
                'ai': ai_summary(loan),
                'customer_id': loan.customer_id,
                'customer_name': f"{customer.first_name} {customer.last_name}" if customer else None,
                'amount': float(loan.amount or 0),
                'status': loan.status,
                'interest_rate': float(loan.interest_rate or 0),
                'term_months': loan.term_months,
                'disbursement_date': loan.disbursement_date.date().isoformat() if loan.disbursement_date else None,
                'maturity_date': loan.maturity_date.date().isoformat() if loan.maturity_date else None,
                'outstanding_balance': float(loan.outstanding_balance or 0),
                'amount_paid': float(loan.amount_paid or 0),
                'last_payment_date': loan.last_payment_date.date().isoformat() if loan.last_payment_date else None,
                'loan_purpose': loan.loan_purpose,
                'collateral_type': loan.collateral_type,
                'collateral_value': float(loan.collateral_value) if loan.collateral_value is not None else None,
                'total_repayment': float(loan.total_repayment or 0),
                'total_interest': float(loan.total_interest or 0),
                'admin_fee': float(loan.fees or 0),
                'amount_financed': float(amount_financed(loan)),
                'net_disbursement': float(loan.amount or 0),
                'monthly_payment': calculate_repayment(amount_financed(loan), loan.interest_rate or 0, loan.term_months)[0] if loan.term_months else None,
                'application_date': loan.application_date.date().isoformat() if loan.application_date else None,
                'approval_date': loan.approval_date.date().isoformat() if loan.approval_date else None,
                'reviewed_by': loan.reviewed_by,
                'reviewed_by_id': loan.reviewed_by_id,
                'reviewed_at': loan.reviewed_at.isoformat() if loan.reviewed_at else None,
                'approved_by': loan.approved_by,
                'applied_by': loan.applied_by,
                'branch_id': loan.branch_id,
                'branch_name': loan.branch.name if loan.branch else None,
                'customer_branch_id': customer.branch_id if customer else None,
                'customer_branch_name': customer.branch.name if customer and customer.branch else None,
                'rejected_by': loan.rejected_by,
                'disbursed_by': loan.disbursed_by,
                'decision_notes': loan.decision_notes,
                'rejection_reason': loan.rejection_reason,
                'disbursement_method': loan.disbursement_method,
                'disbursement_reference': loan.disbursement_reference,
                'next_payment_due': loan.next_payment_due.date().isoformat() if loan.next_payment_due else None,
                **(loan_position(loan) if loan.payment_schedule else {}),
                'created_at': loan.created_at.isoformat() if loan.created_at else None
            })
        
        return jsonify({
            'loans': result,
            'total': len(result)
        }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ELAND loan charges
ADMIN_FEE_RATE = Decimal('0.02')          # 2% of the disbursed amount, ADDED to the loan balance
PENALTY_RATE_MONTHLY = Decimal('5')       # 5% per month on the outstanding balance when in arrears
DEFAULT_DAYS = 15                         # days overdue before the full balance can be demanded
PENALTY_GRACE_DAYS = 0                    # days after the due date before penalty starts (0 = next day)


def admin_fee_for(amount, rate=None):
    """Admin fee; rate is a fraction (0.02 = 2%). Defaults to the standard rate."""
    rate = ADMIN_FEE_RATE if rate is None else Decimal(str(rate))
    return (Decimal(str(amount)) * rate).quantize(Decimal('0.01'))


def amount_financed(loan):
    """Principal plus the admin fee: this is what the instalments repay."""
    return Decimal(str(loan.amount)) + Decimal(str(loan.fees or 0))


def calculate_repayment(principal, annual_rate, months):
    """Monthly instalment on a reducing-balance (amortized) loan."""
    principal = float(principal)
    months = int(months)
    monthly_rate = float(annual_rate) / 100 / 12
    if monthly_rate == 0:
        monthly = principal / months
    else:
        monthly = principal * monthly_rate / (1 - (1 + monthly_rate) ** -months)
    total = monthly * months
    return round(monthly, 2), round(total, 2), round(total - principal, 2)


# ============================================================================
# CHART OF ACCOUNTS & LOAN PRODUCTS
# ============================================================================

COA_SEED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chart_of_accounts_seed.json')
ACCOUNT_TYPES = ['ASSET', 'LIABILITY', 'EQUITY', 'INCOME', 'EXPENSE']
EMPLOYMENT_STATUSES = ['Permanent', 'Contract', 'Intern', 'Self-employed', 'Informal']
PRODUCT_SLOTS = [f"12{n}0" for n in range(1, 10)]      # 1210, 1220 ... 1290: one heading per product


def seed_chart_of_accounts():
    """Load ELAND's chart of accounts the first time the system starts."""
    if GLAccount.query.count() or not os.path.exists(COA_SEED_FILE):
        return
    with open(COA_SEED_FILE, encoding='utf-8') as f:
        seed = json.load(f)
    for a in seed['accounts']:
        db.session.add(GLAccount(
            code=a['code'], name=a['name'], account_type=a['type'], parent_code=a['parent'] or None,
            is_header=a['header'], currency=a['currency'], manual_allowed=a['manual'], disabled=False,
            system_use=a['use'] or None, notes=a['note'] or None, created_by='Chart of accounts v3'))
    for role, code in seed['roles'].items():
        db.session.add(AccountRole(role=role, account_code=code, updated_by='Chart of accounts v3'))
    db.session.commit()
    print(f"✓ Loaded chart of accounts: {len(seed['accounts'])} accounts")


def role_account(role):
    r = db.session.get(AccountRole, role)
    return r.account_code if r else None


def product_loan_label(product):
    """'Civil Servants Payroll' -> 'Civil Servants Payroll Loans'; 'General Loans' stays as it is."""
    name = product.name.strip()
    return name if name.lower().endswith(('loan', 'loans')) else f"{name} Loans"


def product_accounts(product):
    """Create the product's loan accounts (a heading plus one account per currency)."""
    if not product.gl_header_code:
        used = {a.code for a in GLAccount.query.filter(GLAccount.code.in_(PRODUCT_SLOTS)).all()}
        free = [c for c in PRODUCT_SLOTS if c not in used]
        if not free:
            raise ValueError('All 9 loan product account slots (1210-1290) are in use')
        product.gl_header_code = free[0]
        db.session.add(GLAccount(code=product.gl_header_code, name=product_loan_label(product).upper(), account_type='ASSET',
                                 parent_code='1200', is_header=True, currency='Multi', manual_allowed=False,
                                 system_use=f'Loan product {product.code}', product_id=product.id, created_by=current_name()))
    header = db.session.get(GLAccount, product.gl_header_code)
    header.name = product_loan_label(product).upper()
    base = int(product.gl_header_code)
    for offset, cur in ((1, 'USD'), (2, 'ZiG')):
        code = str(base + offset)
        account = db.session.get(GLAccount, code)
        if cur in product.currency_list() and not account:
            db.session.add(GLAccount(code=code, name=f"{product_loan_label(product)} - {cur}", account_type='ASSET',
                                     parent_code=product.gl_header_code, is_header=False, currency=cur, manual_allowed=False,
                                     system_use=f'Principal owed on {cur} {product.name} loans', product_id=product.id,
                                     created_by=current_name()))
        elif account:
            account.name = f"{product_loan_label(product)} - {cur}"       # kept even if the currency is dropped: old loans use it


def loan_principal_account(loan):
    """GL account holding this loan's principal."""
    if loan.product and loan.product.gl_header_code:
        return str(int(loan.product.gl_header_code) + (1 if (loan.currency or 'USD') == 'USD' else 2))
    return None


def migrate_loans_to_products():
    """Loans created before products existed are placed in a 'General Loans' product."""
    old = Loan.query.filter(Loan.product_id.is_(None)).all()
    if not old:
        return
    product = LoanProduct.query.filter_by(code='GEN').first()
    if not product:
        currencies = sorted({l.currency or 'USD' for l in old}, key=lambda c: CURRENCIES.index(c) if c in CURRENCIES else 9)
        product = LoanProduct(id=f"PRD-{uuid.uuid4().hex[:6].upper()}", code='GEN', name='General Loans',
                              description='Loans created before loan products were set up. Rename or close once real products exist.',
                              currencies=','.join(currencies), min_term=1, max_term=120, interest_rate=Decimal('20'),
                              min_interest_rate=Decimal('0'), max_interest_rate=Decimal('100'), admin_fee_rate=Decimal('2'),
                              penalty_rate=PENALTY_RATE_MONTHLY, penalty_grace_days=PENALTY_GRACE_DAYS, default_days=DEFAULT_DAYS,
                              max_salary_share=Decimal('40'), is_active=True, created_by='System (existing loans)')
        db.session.add(product)
        db.session.flush()
        product_accounts(product)
    for loan in old:
        loan.product_id = product.id
        if loan.admin_fee_rate is None:
            loan.admin_fee_rate = ADMIN_FEE_RATE
        if loan.penalty_rate is None:
            loan.penalty_rate = PENALTY_RATE_MONTHLY
        if loan.penalty_grace_days is None:
            loan.penalty_grace_days = PENALTY_GRACE_DAYS
        if loan.default_days is None:
            loan.default_days = DEFAULT_DAYS
    db.session.commit()
    print(f"✓ Placed {len(old)} existing loan(s) in the 'General Loans' product")


with app.app_context():
    seed_chart_of_accounts()
    migrate_loans_to_products()


# ---------------- Loan products ----------------

def product_from_data(product, data):
    """Validate and copy product settings. Returns an error message or None."""
    def num(key, required=False, minimum=None, maximum=None):
        value = data.get(key)
        if value in (None, ''):
            if required:
                raise ValueError(f'{key.replace("_", " ").capitalize()} is required')
            return None
        try:
            value = Decimal(str(value))
        except InvalidOperation:
            raise ValueError(f'{key.replace("_", " ").capitalize()} must be a number')
        if minimum is not None and value < minimum:
            raise ValueError(f'{key.replace("_", " ").capitalize()} cannot be below {minimum}')
        if maximum is not None and value > maximum:
            raise ValueError(f'{key.replace("_", " ").capitalize()} cannot be above {maximum}')
        return value

    name = clean_text(data.get('name', product.name))
    code = (clean_text(data.get('code', product.code)) or '').upper()
    if not name or not code:
        raise ValueError('Product name and code are required')
    if not code.isalnum() or len(code) > 10:
        raise ValueError('Product code: up to 10 letters or numbers, e.g. CSPL')
    currencies = data.get('currencies', product.currency_list())
    currencies = [c for c in CURRENCIES if c in (currencies or [])]
    if not currencies:
        raise ValueError('Choose at least one currency')
    removed = [c for c in product.currency_list() if c not in currencies]
    if removed and product.id and Loan.query.filter(Loan.product_id == product.id, Loan.currency.in_(removed),
                                                     Loan.status.in_(('submitted', 'reviewed', 'approved') + ACTIVE_STATUSES)).first():
        raise ValueError(f"{', '.join(removed)} cannot be removed: there are open loans in that currency")

    rate = num('interest_rate', required=True, minimum=0, maximum=100)
    min_rate, max_rate = num('min_interest_rate', minimum=0, maximum=100), num('max_interest_rate', minimum=0, maximum=100)
    if min_rate is not None and max_rate is not None and min_rate > max_rate:
        raise ValueError('Minimum interest rate is above the maximum')
    if (min_rate is not None and rate < min_rate) or (max_rate is not None and rate > max_rate):
        raise ValueError('The default interest rate must be within the minimum and maximum')
    min_term, max_term = int(num('min_term', required=True, minimum=1, maximum=120)), int(num('max_term', required=True, minimum=1, maximum=120))
    if min_term > max_term:
        raise ValueError('Minimum term is longer than the maximum term')
    default_term = num('default_term', minimum=1, maximum=120)
    if default_term is not None and not min_term <= default_term <= max_term:
        raise ValueError('Default term must be within the minimum and maximum term')
    for cur in ('usd', 'zig'):
        lo, hi = num(f'min_amount_{cur}', minimum=0), num(f'max_amount_{cur}', minimum=0)
        if lo is not None and hi is not None and lo > hi:
            raise ValueError(f'Minimum {cur.upper()} amount is above the maximum')
        setattr(product, f'min_amount_{cur}', lo)
        setattr(product, f'max_amount_{cur}', hi)
    eligible = [e for e in EMPLOYMENT_STATUSES if e in (data.get('eligible_employment') or product.eligible_employment or '')]
    if not eligible:
        raise ValueError('Choose at least one eligible employment status')

    product.name, product.code, product.currencies = name, code, ','.join(currencies)
    product.description = clean_text(data.get('description', product.description))
    product.interest_rate, product.min_interest_rate, product.max_interest_rate = rate, min_rate, max_rate
    product.min_term, product.max_term = min_term, max_term
    product.default_term = int(default_term) if default_term is not None else None
    product.admin_fee_rate = num('admin_fee_rate', required=True, minimum=0, maximum=50)
    product.penalty_rate = num('penalty_rate', required=True, minimum=0, maximum=100)
    product.penalty_grace_days = int(num('penalty_grace_days', minimum=0, maximum=90) or 0)
    product.default_days = int(num('default_days', required=True, minimum=1, maximum=365))
    product.max_salary_share = num('max_salary_share', minimum=0, maximum=100)
    product.eligible_employment = ','.join(eligible)


def product_view(product):
    counts = {'open_loans': Loan.query.filter(Loan.product_id == product.id,
                                              Loan.status.in_(('submitted', 'reviewed', 'approved') + ACTIVE_STATUSES)).count(),
              'total_loans': Loan.query.filter_by(product_id=product.id).count()}
    accounts = GLAccount.query.filter_by(product_id=product.id).order_by(GLAccount.code).all()
    return {**product.to_dict(), **counts, 'gl_accounts': [a.to_dict() for a in accounts]}


@app.route('/api/v3/products', methods=['GET'])
def list_products():
    query = LoanProduct.query
    if request.args.get('active'):
        query = query.filter_by(is_active=True)
    return jsonify({'products': [product_view(p) for p in query.order_by(LoanProduct.name).all()],
                    'currencies': CURRENCIES, 'employment_statuses': EMPLOYMENT_STATUSES}), 200


@app.route('/api/v3/products', methods=['POST'])
def create_product():
    data = request.get_json() or {}
    product = LoanProduct(id=f"PRD-{uuid.uuid4().hex[:6].upper()}", code='', name='', is_active=True, created_by=current_name())
    try:
        product_from_data(product, data)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    if LoanProduct.query.filter(db.func.lower(LoanProduct.name) == product.name.lower()).first():
        return jsonify({'error': f'A product called "{product.name}" already exists'}), 409
    if LoanProduct.query.filter_by(code=product.code).first():
        return jsonify({'error': f'The product code {product.code} is already used'}), 409
    db.session.add(product)
    try:
        db.session.flush()
        product_accounts(product)
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    audit('product.create', 'loan_product', product.id,
          f"{product.name} ({product.code}): {product.currencies}, {product.interest_rate}% p.a., fee {product.admin_fee_rate}%")
    db.session.commit()
    return jsonify({'product': product_view(product)}), 201


@app.route('/api/v3/products/<product_id>', methods=['PUT'])
def update_product(product_id):
    product = db.session.get(LoanProduct, product_id)
    if not product:
        return jsonify({'error': 'Product not found'}), 404
    data = request.get_json() or {}
    if set(data) == {'is_active'}:
        product.is_active = bool(data['is_active'])
        product.updated_by = current_name()
        audit('product.update', 'loan_product', product.id, f"{product.name}: {'reopened' if product.is_active else 'closed to new loans'}")
        db.session.commit()
        return jsonify({'product': product_view(product)}), 200
    before = product.to_dict()
    try:
        product_from_data(product, data)
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    clash = LoanProduct.query.filter(LoanProduct.id != product.id,
                                     (db.func.lower(LoanProduct.name) == product.name.lower()) | (LoanProduct.code == product.code)).first()
    if clash:
        db.session.rollback()
        return jsonify({'error': 'Another product already uses this name or code'}), 409
    product.updated_by = current_name()
    product_accounts(product)
    after = product.to_dict()
    changed = [k for k in after if k not in ('updated_at', 'updated_by') and before.get(k) != after.get(k)]
    audit('product.update', 'loan_product', product.id, f"{product.name}: changed {', '.join(changed) or 'nothing'}")
    db.session.commit()
    return jsonify({'product': product_view(product)}), 200


# ---------------- Chart of accounts ----------------

ROLE_LABELS = {
    'cash_usd': 'Cash payments / disbursements (USD)', 'cash_zig': 'Cash payments / disbursements (ZiG)',
    'bank_usd': 'Bank transfers, cheques cleared, payroll remittances (USD)', 'bank_zig': 'Bank transfers, cheques cleared, payroll remittances (ZiG)',
    'ecocash_usd': 'EcoCash (USD)', 'ecocash_zig': 'EcoCash (ZiG)', 'onemoney_usd': 'OneMoney (USD)', 'onemoney_zig': 'OneMoney (ZiG)',
    'innbucks_usd': 'InnBucks (USD)', 'innbucks_zig': 'InnBucks (ZiG)', 'payroll_usd': 'Payroll deductions awaiting remittance (USD)',
    'payroll_zig': 'Payroll deductions awaiting remittance (ZiG)', 'cheque_usd': 'Cheques in transit (USD)', 'cheque_zig': 'Cheques in transit (ZiG)',
    'interest_recv_usd': 'Interest receivable (USD)', 'interest_recv_zig': 'Interest receivable (ZiG)',
    'penalty_recv_usd': 'Penalty receivable (USD)', 'penalty_recv_zig': 'Penalty receivable (ZiG)',
    'allowance_usd': 'Loan impairment allowance (USD)', 'allowance_zig': 'Loan impairment allowance (ZiG)',
    'allowance_int_usd': 'Interest/penalty impairment allowance (USD)', 'allowance_int_zig': 'Interest/penalty impairment allowance (ZiG)',
    'fx_clearing': 'Currency exchange clearing', 'overpayment_usd': 'Customer overpayments (USD)', 'overpayment_zig': 'Customer overpayments (ZiG)',
    'interest_income_usd': 'Interest income (USD)', 'interest_income_zig': 'Interest income (ZiG)',
    'admin_fee_usd': 'Admin fee income (USD)', 'admin_fee_zig': 'Admin fee income (ZiG)',
    'penalty_income_usd': 'Penalty income (USD)', 'penalty_income_zig': 'Penalty income (ZiG)',
    'recovery_usd': 'Recoveries on written-off loans (USD)', 'recovery_zig': 'Recoveries on written-off loans (ZiG)',
    'fx_gain': 'Foreign exchange gains', 'fx_loss': 'Foreign exchange losses',
    'provision_usd': 'Loan loss provision expense (USD)', 'provision_zig': 'Loan loss provision expense (ZiG)',
    'writeoff_usd': 'Loans written off (USD)', 'writeoff_zig': 'Loans written off (ZiG)',
    'retained_earnings': 'Retained earnings (year-end close)', 'current_year': 'Current year profit / loss',
    'opening_contra': 'Opening balances contra',
}


def role_currency(role):
    return 'USD' if role.endswith('_usd') else 'ZiG' if role.endswith('_zig') else None


@app.route('/api/accounting/accounts', methods=['GET'])
def list_gl_accounts():
    accounts = GLAccount.query.order_by(GLAccount.code).all()
    roles = {r.role: r.account_code for r in AccountRole.query.all()}
    used_by = {}
    for role, code in roles.items():
        used_by.setdefault(code, []).append(ROLE_LABELS.get(role, role))
    return jsonify({
        'accounts': [{**a.to_dict(), 'roles': used_by.get(a.code, [])} for a in accounts],
        'roles': [{'role': r, 'label': ROLE_LABELS.get(r, r), 'account_code': c, 'currency': role_currency(r)}
                  for r, c in sorted(roles.items(), key=lambda x: list(ROLE_LABELS).index(x[0]) if x[0] in ROLE_LABELS else 99)],
        'types': ACCOUNT_TYPES
    }), 200


@app.route('/api/accounting/accounts', methods=['POST'])
def create_gl_account():
    data = request.get_json() or {}
    code = (clean_text(data.get('code')) or '')
    name = clean_text(data.get('name'))
    parent = db.session.get(GLAccount, clean_text(data.get('parent_code')) or '')
    if not code.isdigit() or not 4 <= len(code) <= 6:
        return jsonify({'error': 'GL code must be 4 to 6 digits'}), 400
    if db.session.get(GLAccount, code):
        return jsonify({'error': f'GL code {code} is already used'}), 409
    if not name:
        return jsonify({'error': 'Account name is required'}), 400
    if GLAccount.query.filter(db.func.lower(GLAccount.name) == name.lower()).first():
        return jsonify({'error': f'An account called "{name}" already exists'}), 409
    if not parent or not parent.is_header:
        return jsonify({'error': 'Choose the heading this account belongs under'}), 400
    if code[0] != parent.code[0]:
        return jsonify({'error': f'Accounts under {parent.code} must start with {parent.code[0]}'}), 400
    currency = data.get('currency') if data.get('currency') in ('USD', 'ZiG', 'Multi') else 'Multi'
    account = GLAccount(code=code, name=name, account_type=parent.account_type, parent_code=parent.code,
                        is_header=bool(data.get('is_header')), currency=currency, manual_allowed=True, disabled=False,
                        notes=clean_text(data.get('notes')), created_by=current_name())
    db.session.add(account)
    audit('gl.account_create', 'gl_account', code, f"{code} {name} under {parent.code} ({currency})")
    db.session.commit()
    return jsonify({'account': account.to_dict()}), 201


@app.route('/api/accounting/accounts/<code>', methods=['PUT'])
def update_gl_account(code):
    account = db.session.get(GLAccount, code)
    if not account:
        return jsonify({'error': 'Account not found'}), 404
    data = request.get_json() or {}
    in_role = AccountRole.query.filter_by(account_code=code).first()
    changes = []
    if 'name' in data:
        name = clean_text(data['name'])
        if not name:
            return jsonify({'error': 'Account name is required'}), 400
        if GLAccount.query.filter(db.func.lower(GLAccount.name) == name.lower(), GLAccount.code != code).first():
            return jsonify({'error': f'An account called "{name}" already exists'}), 409
        if account.product_id:
            return jsonify({'error': 'Loan product accounts are named after the product: rename the product instead'}), 400
        if name != account.name:
            changes.append(f'renamed from "{account.name}"')
            account.name = name
    if 'disabled' in data and bool(data['disabled']) != bool(account.disabled):
        if data['disabled'] and (in_role or account.product_id):
            return jsonify({'error': 'This account is used by the system for automatic postings and cannot be disabled. '
                                     'Point that posting at another account first (Default Accounts).'}), 400
        if data['disabled'] and account.is_header and GLAccount.query.filter_by(parent_code=code, disabled=False).first():
            return jsonify({'error': 'Disable the accounts under this heading first'}), 400
        account.disabled = bool(data['disabled'])
        changes.append('disabled' if account.disabled else 're-enabled')
    if 'manual_allowed' in data and bool(data['manual_allowed']) != bool(account.manual_allowed):
        if data['manual_allowed'] and (in_role and in_role.role not in ('retained_earnings', 'opening_contra') or account.product_id):
            return jsonify({'error': 'Manual journals are not allowed on accounts the system posts to automatically '
                                     '(this keeps the books matched to the loan book)'}), 400
        account.manual_allowed = bool(data['manual_allowed'])
        changes.append('manual entries ' + ('allowed' if account.manual_allowed else 'blocked'))
    if 'notes' in data:
        account.notes = clean_text(data['notes'])
    audit('gl.account_update', 'gl_account', code, f"{code}: {', '.join(changes) or 'notes updated'}")
    db.session.commit()
    return jsonify({'account': account.to_dict()}), 200


@app.route('/api/accounting/roles', methods=['PUT'])
def update_account_role():
    data = request.get_json() or {}
    role = db.session.get(AccountRole, data.get('role') or '')
    account = db.session.get(GLAccount, clean_text(data.get('account_code')) or '')
    if not role:
        return jsonify({'error': 'Unknown posting'}), 404
    if not account or account.is_header or account.disabled:
        return jsonify({'error': 'Choose an active, postable (detail) account'}), 400
    needed = role_currency(role.role)
    if needed and account.currency not in (needed, 'Multi'):
        return jsonify({'error': f'This posting is in {needed}; choose a {needed} account'}), 400
    old = role.account_code
    role.account_code = account.code
    role.updated_by = current_name()
    audit('gl.role_update', 'gl_account', account.code, f"{ROLE_LABELS.get(role.role, role.role)}: {old} -> {account.code}")
    db.session.commit()
    return jsonify({'role': role.role, 'account_code': role.account_code}), 200


# ============================================================================
# JOURNALS: automatic postings from loan events, manual journals, reversals
# ============================================================================

# Which Default Account each payment / disbursement method uses (see Accounting > Default Accounts)
PAYMENT_METHOD_ROLE = {
    'Cash': 'cash', 'Bank transfer': 'bank', 'EcoCash': 'ecocash', 'OneMoney': 'onemoney', 'InnBucks': 'innbucks',
    'Payroll deduction (stop order)': 'payroll', 'Cheque': 'cheque',
}
DISBURSE_METHOD_ROLE = {'Cash': 'cash', 'Bank transfer': 'bank', 'EcoCash': 'ecocash', 'OneMoney': 'onemoney',
                        'InnBucks': 'innbucks', 'Cheque': 'bank'}


def get_setting(key, default=None):
    row = db.session.get(SystemSetting, key)
    return row.value if row else default


def set_setting(key, value):
    row = db.session.get(SystemSetting, key) or SystemSetting(key=key)
    row.value = value
    row.updated_by = current_name()
    db.session.add(row)


def books_start():
    """First day the system posts journals. Earlier balances come from the opening balances upload."""
    value = get_setting('books_start_date')
    if not value:
        value = date.today().isoformat()
        set_setting('books_start_date', value)
    return date.fromisoformat(value)


def role_for(base, currency):
    code = role_account(f"{base}_{(currency or 'USD').lower()}")
    if not code:
        raise ValueError(f"No default account is set for {base} ({currency}). Check Accounting > Default Accounts.")
    return code


def next_journal_number():
    count = Journal.query.count()
    return f"JNL-{count + 1:06d}"


def post_journal(entry_date, description, source, lines, loan=None, payment=None, reference=None,
                 reverses=None, branch_id=None, manual=False):
    """
    Save a journal. lines = [{'account', 'currency', 'debit', 'credit', 'description'}].
    Every currency must balance on its own (debits = credits).
    """
    clean = []
    for line in lines:
        debit, credit = q2(line.get('debit') or 0), q2(line.get('credit') or 0)
        if debit < 0 or credit < 0:
            raise ValueError('Amounts cannot be negative')
        if debit and credit:
            raise ValueError('A line cannot have both a debit and a credit')
        if not debit and not credit:
            continue
        account = db.session.get(GLAccount, line['account'])
        if not account or account.is_header:
            raise ValueError(f"Account {line['account']} does not exist or is a heading")
        if account.disabled:
            raise ValueError(f"Account {account.code} {account.name} is disabled")
        if manual and not account.manual_allowed:
            raise ValueError(f"{account.code} {account.name} is posted by the system only (no manual journals)")
        currency = line['currency']
        if currency not in CURRENCIES:
            raise ValueError('Line currency must be USD or ZiG')
        if account.currency not in (currency, 'Multi'):
            raise ValueError(f"{account.code} {account.name} is a {account.currency} account; it cannot take {currency}")
        clean.append((account, currency, debit, credit, line.get('description')))
    if len(clean) < 2:
        raise ValueError('A journal needs at least two lines')
    for currency in CURRENCIES:
        dr = sum((c[2] for c in clean if c[1] == currency), Decimal('0'))
        cr = sum((c[3] for c in clean if c[1] == currency), Decimal('0'))
        if dr != cr:
            raise ValueError(f"The {currency} lines do not balance: debits {dr:,.2f}, credits {cr:,.2f}")

    rate = rate_on(entry_date)
    zig_per_usd = d(rate.zig_per_usd) if rate else None
    if branch_id is None and loan is not None and loan.customer:
        branch_id = loan.customer.branch_id
    journal = Journal(
        id=f"JE-{uuid.uuid4().hex[:12].upper()}", number=next_journal_number(), entry_date=entry_date,
        description=description[:255], reference=reference, source=source,
        loan_id=loan.id if loan else None, payment_id=payment.id if payment else None,
        branch_id=branch_id, status='posted', reverses_id=reverses.id if reverses else None,
        created_by=current_name() or 'System'
    )
    db.session.add(journal)
    for n, (account, currency, debit, credit, text) in enumerate(clean, start=1):
        if currency == 'USD':
            debit_usd, credit_usd = debit, credit
        elif zig_per_usd:
            debit_usd, credit_usd = q2(debit / zig_per_usd), q2(credit / zig_per_usd)
        else:
            debit_usd = credit_usd = None
        db.session.add(JournalLine(
            id=f"JL-{uuid.uuid4().hex[:12].upper()}", journal_id=journal.id, line_no=n, account_code=account.code,
            currency=currency, debit=debit, credit=credit, exchange_rate=zig_per_usd if currency == 'ZiG' else None,
            debit_usd=debit_usd, credit_usd=credit_usd, description=text, branch_id=branch_id))
    db.session.flush()
    return journal


def post_reversal(journal, reason, entry_date=None):
    """Post the exact opposite of a journal and mark it reversed."""
    if journal.status != 'posted':
        raise ValueError(f'{journal.number} has already been reversed')
    lines = [{'account': l.account_code, 'currency': l.currency, 'debit': l.credit, 'credit': l.debit,
              'description': l.description} for l in journal.lines]
    reversal = post_journal(entry_date or date.today(), f"Reversal of {journal.number}: {journal.description}"[:255],
                            'reversal', lines, reference=journal.number, reverses=journal, branch_id=journal.branch_id)
    reversal.loan_id, reversal.payment_id = journal.loan_id, journal.payment_id
    journal.status = 'reversed'
    journal.reversed_by_id = reversal.id
    journal.reversal_reason = reason
    return reversal


# ---------------- Automatic postings ----------------

def post_disbursement(loan):
    day = as_day(loan.disbursement_date)
    if day < books_start():
        return None
    cur = loan.currency or 'USD'
    amount, fee = q2(loan.amount), q2(loan.fees or 0)
    payout = role_for(DISBURSE_METHOD_ROLE.get(loan.disbursement_method, 'bank'), cur)
    return post_journal(day, f"Disbursement {loan.id} - {loan.customer.first_name} {loan.customer.last_name}", 'disbursement', [
        {'account': loan_principal_account(loan), 'currency': cur, 'debit': amount + fee, 'description': 'Loan principal incl. admin fee'},
        {'account': payout, 'currency': cur, 'credit': amount, 'description': f'Paid out by {loan.disbursement_method}'},
        {'account': role_for('admin_fee', cur), 'currency': cur, 'credit': fee, 'description': 'Admin fee'},
    ], loan=loan, reference=loan.disbursement_reference)


def post_due_interest(loan, as_of=None):
    """Move interest into Interest Receivable / Interest Income as each instalment falls due."""
    as_of = as_of or date.today()
    start = books_start()
    cur = loan.currency or 'USD'
    for r in rows_of(loan):
        due = due_day(r)
        if due > as_of or r.interest_accrued is not None:
            continue
        if due < start:
            r.interest_accrued = d(r.interest_payment)     # already inside the opening balances
            continue
        amount = max(q2(d(r.interest_payment) - d(r.interest_prepaid)), Decimal('0'))
        r.interest_accrued = amount
        if amount > 0:
            post_journal(due, f"Interest due {loan.id} instalment #{r.payment_number}", 'interest', [
                {'account': role_for('interest_recv', cur), 'currency': cur, 'debit': amount},
                {'account': role_for('interest_income', cur), 'currency': cur, 'credit': amount},
            ], loan=loan)


def post_penalty(loan, amount, as_of):
    if amount <= 0 or as_of < books_start():
        return None
    cur = loan.currency or 'USD'
    return post_journal(as_of, f"Penalty interest {loan.id}", 'penalty', [
        {'account': role_for('penalty_recv', cur), 'currency': cur, 'debit': amount},
        {'account': role_for('penalty_income', cur), 'currency': cur, 'credit': amount},
    ], loan=loan)


def post_payment_journal(payment, loan, lines):
    """Receiving account, then penalties, interest and principal - in the loan's currency."""
    paid_on = payment.payment_date
    if paid_on < books_start():
        return None
    loan_cur = payment.currency or loan.currency or 'USD'
    received_cur = payment.received_currency or loan_cur
    received = q2(payment.received_amount if payment.received_amount is not None else payment.amount)
    applied = q2(payment.amount)
    pen = q2(sum(d(l.get('penalty')) for l in lines))
    int_recv = q2(sum(d(l.get('interest_recv')) for l in lines))
    int_direct = q2(sum(d(l.get('interest_prepaid')) for l in lines))
    principal = q2(sum(d(l.get('principal')) for l in lines))
    receiving = role_for(PAYMENT_METHOD_ROLE.get(payment.method, 'bank'), received_cur)
    entries = [{'account': receiving, 'currency': received_cur, 'debit': received,
                'description': f"{payment.method}" + (f" ref {payment.reference}" if payment.reference else '')}]
    if received_cur != loan_cur:
        fx = role_account('fx_clearing')
        entries += [
            {'account': fx, 'currency': received_cur, 'credit': received, 'description': f'Converted at {payment.exchange_rate} ZiG/USD'},
            {'account': fx, 'currency': loan_cur, 'debit': applied, 'description': f'Converted at {payment.exchange_rate} ZiG/USD'},
        ]
    entries += [
        {'account': role_for('penalty_recv', loan_cur), 'currency': loan_cur, 'credit': pen, 'description': 'Penalty paid'},
        {'account': role_for('interest_recv', loan_cur), 'currency': loan_cur, 'credit': int_recv, 'description': 'Interest paid (was due)'},
        {'account': role_for('interest_income', loan_cur), 'currency': loan_cur, 'credit': int_direct, 'description': 'Interest paid before it fell due'},
        {'account': loan_principal_account(loan), 'currency': loan_cur, 'credit': principal, 'description': 'Principal repaid'},
    ]
    return post_journal(paid_on, f"Payment {payment.receipt_number} - {loan.id}", 'payment', entries,
                        loan=loan, payment=payment, reference=payment.reference or payment.receipt_number)


# ---------------- Journal screens ----------------

JOURNAL_SOURCES = {'disbursement': 'Disbursement', 'interest': 'Interest due', 'penalty': 'Penalty',
                   'payment': 'Payment', 'reversal': 'Reversal', 'manual': 'Manual journal'}


def journal_view(journal, with_lines=False):
    names = {}
    data = {
        'journal_id': journal.id, 'number': journal.number, 'entry_date': journal.entry_date.isoformat(),
        'description': journal.description, 'reference': journal.reference, 'source': journal.source,
        'source_label': JOURNAL_SOURCES.get(journal.source, journal.source), 'loan_id': journal.loan_id,
        'payment_id': journal.payment_id, 'status': journal.status, 'reversal_reason': journal.reversal_reason,
        'created_by': journal.created_by, 'created_at': journal.created_at.isoformat() if journal.created_at else None,
        'totals': {}
    }
    for l in journal.lines:
        t = data['totals'].setdefault(l.currency, 0.0)
        data['totals'][l.currency] = round(t + float(l.debit or 0), 2)
    if journal.reverses_id:
        other = db.session.get(Journal, journal.reverses_id)
        data['reverses'] = other.number if other else None
    if journal.reversed_by_id:
        other = db.session.get(Journal, journal.reversed_by_id)
        data['reversed_by'] = other.number if other else None
    if with_lines:
        for a in GLAccount.query.filter(GLAccount.code.in_([l.account_code for l in journal.lines])).all():
            names[a.code] = a.name
        data['lines'] = [{'line_no': l.line_no, 'account_code': l.account_code, 'account_name': names.get(l.account_code),
                          'currency': l.currency, 'debit': float(l.debit or 0), 'credit': float(l.credit or 0),
                          'exchange_rate': float(l.exchange_rate) if l.exchange_rate else None,
                          'debit_usd': float(l.debit_usd) if l.debit_usd is not None else None,
                          'credit_usd': float(l.credit_usd) if l.credit_usd is not None else None,
                          'description': l.description} for l in journal.lines]
    return data


def scoped_journals(query):
    return query.filter(Journal.branch_id == scope()) if scope() else query


@app.route('/api/accounting/journals', methods=['GET'])
def list_journals():
    query = scoped_journals(Journal.query)
    args = request.args
    if args.get('start'):
        query = query.filter(Journal.entry_date >= parse_date(args['start']))
    if args.get('end'):
        query = query.filter(Journal.entry_date <= parse_date(args['end']))
    if args.get('source'):
        query = query.filter(Journal.source == args['source'])
    if args.get('account'):
        query = query.filter(Journal.id.in_(db.session.query(JournalLine.journal_id).filter(JournalLine.account_code == args['account'])))
    if args.get('search'):
        term = f"%{args['search'].strip()}%"
        query = query.filter((Journal.number.ilike(term)) | (Journal.description.ilike(term)) |
                             (Journal.reference.ilike(term)) | (Journal.loan_id.ilike(term)))
    total = query.count()
    limit = min(args.get('limit', 200, type=int), 1000)
    journals = query.order_by(Journal.entry_date.desc(), Journal.number.desc()).limit(limit).all()
    return jsonify({'journals': [journal_view(j) for j in journals], 'total': total, 'shown': len(journals),
                    'sources': JOURNAL_SOURCES, 'books_start_date': books_start().isoformat()}), 200


@app.route('/api/accounting/journals/<journal_id>', methods=['GET'])
def get_journal(journal_id):
    journal = db.session.get(Journal, journal_id) or Journal.query.filter_by(number=journal_id).first()
    if not journal or (scope() and journal.branch_id != scope()):
        return jsonify({'error': 'Journal not found'}), 404
    return jsonify({'journal': journal_view(journal, with_lines=True)}), 200


@app.route('/api/accounting/journals', methods=['POST'])
def post_manual_journal():
    """A manual journal, posted by one person (recorded in the audit log)."""
    data = request.get_json() or {}
    try:
        entry_date = parse_date(data.get('entry_date')) or date.today()
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    if entry_date > date.today():
        return jsonify({'error': 'Journals cannot be dated in the future'}), 400
    if entry_date < books_start():
        return jsonify({'error': f"The books start on {books_start().strftime('%d/%m/%Y')}. Earlier amounts belong in the opening balances."}), 400
    description = clean_text(data.get('description'))
    if not description:
        return jsonify({'error': 'A description is required'}), 400
    lines = []
    for n, l in enumerate(data.get('lines') or [], start=1):
        if not (l.get('account_code') or l.get('debit') or l.get('credit')):
            continue
        try:
            lines.append({'account': clean_text(l.get('account_code')) or '', 'currency': normalise_currency(l.get('currency')),
                          'debit': d(l.get('debit') or 0), 'credit': d(l.get('credit') or 0),
                          'description': clean_text(l.get('description'))})
        except InvalidOperation:
            return jsonify({'error': f'Line {n}: amounts must be numbers'}), 400
    try:
        journal = post_journal(entry_date, description, 'manual', lines, reference=clean_text(data.get('reference')),
                               branch_id=g.user.branch_id if scope() else clean_text(data.get('branch_id')), manual=True)
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    audit('journal.post', 'journal', journal.number,
          f"{description} - " + ', '.join(f"{c} {v:,.2f}" for c, v in journal_view(journal)['totals'].items()))
    db.session.commit()
    return jsonify({'journal': journal_view(journal, with_lines=True)}), 201


@app.route('/api/accounting/journals/<journal_id>/reverse', methods=['POST'])
def reverse_manual_journal(journal_id):
    journal = db.session.get(Journal, journal_id)
    if not journal or (scope() and journal.branch_id != scope()):
        return jsonify({'error': 'Journal not found'}), 404
    if journal.source != 'manual':
        return jsonify({'error': 'Automatic journals are corrected at their source (e.g. reverse the payment), '
                                 'so they always match the loan book'}), 400
    reason = clean_text((request.get_json() or {}).get('reason'))
    if not reason:
        return jsonify({'error': 'A reason is required'}), 400
    try:
        reversal = post_reversal(journal, reason)
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    audit('journal.reverse', 'journal', journal.number, f"Reversed by {reversal.number}: {reason}")
    db.session.commit()
    return jsonify({'journal': journal_view(journal, with_lines=True), 'reversal': journal_view(reversal, with_lines=True)}), 200


@app.route('/api/accounting/accounts/<code>/ledger', methods=['GET'])
def account_ledger(code):
    """Every posting to one account, with a running balance per currency."""
    account = db.session.get(GLAccount, code)
    if not account:
        return jsonify({'error': 'Account not found'}), 404
    start = parse_date(request.args.get('start')) if request.args.get('start') else None
    end = parse_date(request.args.get('end')) if request.args.get('end') else None
    query = db.session.query(JournalLine, Journal).join(Journal, JournalLine.journal_id == Journal.id) \
        .filter(JournalLine.account_code == code)
    if scope():
        query = query.filter(Journal.branch_id == scope())
    debit_normal = account.account_type in ('ASSET', 'EXPENSE')
    opening = {}
    if start:
        for line, j in query.filter(Journal.entry_date < start).all():
            move = d(line.debit) - d(line.credit)
            opening[line.currency] = opening.get(line.currency, Decimal('0')) + (move if debit_normal else -move)
        query = query.filter(Journal.entry_date >= start)
    if end:
        query = query.filter(Journal.entry_date <= end)
    rows, running = [], dict(opening)
    for line, j in query.order_by(Journal.entry_date, Journal.number, JournalLine.line_no).all():
        move = d(line.debit) - d(line.credit)
        running[line.currency] = running.get(line.currency, Decimal('0')) + (move if debit_normal else -move)
        rows.append({'journal_id': j.id, 'number': j.number, 'entry_date': j.entry_date.isoformat(), 'source': j.source,
                     'description': line.description or j.description, 'journal_description': j.description,
                     'currency': line.currency, 'debit': float(line.debit or 0), 'credit': float(line.credit or 0),
                     'balance': float(running[line.currency]), 'status': j.status})
    return jsonify({'account': account.to_dict(), 'rows': rows,
                    'opening': {k: float(v) for k, v in opening.items()},
                    'closing': {k: float(v) for k, v in running.items()},
                    'balance_side': 'debit' if debit_normal else 'credit'}), 200


@app.route('/api/accounting/settings', methods=['GET'])
def accounting_settings():
    return jsonify({'books_start_date': books_start().isoformat(), 'journals_posted': Journal.query.count()}), 200


@app.route('/api/accounting/settings', methods=['PUT'])
def update_accounting_settings():
    data = request.get_json() or {}
    new_start = parse_date(data.get('books_start_date'))
    if not new_start:
        return jsonify({'error': 'Choose a date'}), 400
    if Journal.query.count():
        return jsonify({'error': 'The start date cannot be changed once journals have been posted'}), 400
    old = books_start()
    set_setting('books_start_date', new_start.isoformat())
    audit('gl.settings', 'setting', 'books_start_date', f"{old.isoformat()} -> {new_start.isoformat()}")
    db.session.commit()
    return jsonify({'books_start_date': new_start.isoformat()}), 200


@app.route('/api/v3/loans/terms', methods=['GET'])
def loan_terms():
    """Current ELAND loan charges (used by the frontend and printed agreement)."""
    return jsonify({
        'admin_fee_rate': float(ADMIN_FEE_RATE * 100),
        'penalty_rate_monthly': float(PENALTY_RATE_MONTHLY),
        'default_days': DEFAULT_DAYS
    }), 200


@app.route('/api/v3/loans/create', methods=['POST'])
def create_loan():
    """Create a new loan application (ELAND form - loan application section)."""
    try:
        data = request.get_json() or {}

        if not data.get('customer_id'):
            return jsonify({'error': 'Please select a valid customer'}), 400
        customer, blocked = customer_for_action(data.get('customer_id'))
        if blocked:
            return blocked
        if not customer.declaration_accepted:
            return jsonify({'error': 'This customer has not accepted the declaration. '
                                     'Edit the customer and tick the declaration first.'}), 400

        product = db.session.get(LoanProduct, data.get('product_id') or '')
        if not product or not product.is_active:
            return jsonify({'error': 'Please choose an active loan product'}), 400

        try:
            amount = float(data.get('amount') or 0)
            term_months = int(data.get('term_months') or 0)
            interest_rate = float(data.get('interest_rate') if data.get('interest_rate') not in (None, '') else product.interest_rate)
        except (TypeError, ValueError):
            return jsonify({'error': 'Amount, tenure and interest rate must be numbers'}), 400

        if amount <= 0:
            return jsonify({'error': 'Loan amount must be greater than zero'}), 400
        loan_currency = normalise_currency(data.get('currency'))
        if loan_currency not in CURRENCIES:
            return jsonify({'error': 'Please choose the loan currency (USD or ZiG)'}), 400

        # Product rules
        if loan_currency not in product.currency_list():
            return jsonify({'error': f'{product.name} loans are only given in {" or ".join(product.currency_list())}'}), 400
        low = product.min_amount_usd if loan_currency == 'USD' else product.min_amount_zig
        high = product.max_amount_usd if loan_currency == 'USD' else product.max_amount_zig
        if low is not None and Decimal(str(amount)) < low:
            return jsonify({'error': f'The minimum {product.name} loan is {fmt_money(low, loan_currency)}'}), 400
        if high is not None and Decimal(str(amount)) > high:
            return jsonify({'error': f'The maximum {product.name} loan is {fmt_money(high, loan_currency)}'}), 400
        if not product.min_term <= term_months <= product.max_term:
            return jsonify({'error': f'{product.name} loans are for {product.min_term} to {product.max_term} months'}), 400
        if (product.min_interest_rate is not None and Decimal(str(interest_rate)) < product.min_interest_rate) or \
                (product.max_interest_rate is not None and Decimal(str(interest_rate)) > product.max_interest_rate):
            return jsonify({'error': f'The interest rate for {product.name} must be between '
                                     f'{product.min_interest_rate or 0}% and {product.max_interest_rate or 100}%'}), 400
        eligible = product.eligible_employment.split(',') if product.eligible_employment else []
        if customer.employment_status and eligible and customer.employment_status not in eligible:
            return jsonify({'error': f'{product.name} is only for {", ".join(eligible)} employees '
                                     f'(this customer is {customer.employment_status})'}), 400
        if not clean_text(data.get('loan_purpose')):
            return jsonify({'error': 'Purpose of loan is required'}), 400
        if not clean_text(data.get('collateral_type')):
            return jsonify({'error': 'Type of security is required'}), 400

        fee_rate = d(product.admin_fee_rate) / 100
        admin_fee = admin_fee_for(amount, fee_rate)
        financed = Decimal(str(amount)) + admin_fee
        monthly, total_repayment, total_interest = calculate_repayment(financed, interest_rate, term_months)

        loan = Loan(
            id=f"LOAN-{uuid.uuid4().hex[:8].upper()}",
            customer_id=customer.id,
            product_id=product.id,
            admin_fee_rate=fee_rate,
            penalty_rate=product.penalty_rate,
            penalty_grace_days=product.penalty_grace_days or 0,
            default_days=product.default_days,
            amount=Decimal(str(amount)),
            currency=loan_currency,
            term_months=term_months,
            interest_rate=Decimal(str(interest_rate)),
            status='submitted',
            loan_purpose=clean_text(data.get('loan_purpose')),
            collateral_type=clean_text(data.get('collateral_type')),
            collateral_value=parse_money(data.get('collateral_value')),
            total_interest=Decimal(str(total_interest)),
            fees=admin_fee,
            total_repayment=Decimal(str(total_repayment)),
            amount_paid=Decimal('0'),
            outstanding_balance=Decimal(str(total_repayment)),
            applied_by=current_name(),
            branch_id=customer.branch_id or g.user.branch_id
        )

        db.session.add(loan)
        db.session.flush()
        save_score(loan, score_application(customer, product, amount, term_months, interest_rate, loan_currency, exclude_id=loan.id))
        audit('loan.apply', 'loan', loan.id, f"{customer.first_name} {customer.last_name} - {fmt_money(amount, loan_currency)}")
        ai_result = ai_assess_loan(loan, apply_stp=True)
        db.session.commit()

        return jsonify({
            'success': True,
            'loan_id': loan.id,
            'status': loan.status,
            'ai': ai_result and {k: ai_result[k] for k in ('score', 'band', 'pd', 'decision')},
            'monthly_payment': monthly,
            'total_repayment': total_repayment,
            'total_interest': total_interest,
            'admin_fee': float(loan.fees),
            'amount_financed': float(financed),
            'net_disbursement': float(amount),
            'message': 'Loan application submitted successfully'
        }), 201

    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


def add_months(date_value, months):
    """Same day N months later (clamped to the end of shorter months)."""
    month_index = date_value.month - 1 + months
    year = date_value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(date_value.day, calendar.monthrange(year, month)[1])
    return date_value.replace(year=year, month=month, day=day)


def build_schedule(loan, start_date):
    """Create reducing-balance instalments for a loan, starting one month after start_date."""
    principal = amount_financed(loan)
    months = int(loan.term_months)
    monthly_rate = Decimal(str(loan.interest_rate)) / Decimal('1200')
    instalment = Decimal(str(calculate_repayment(principal, loan.interest_rate, months)[0]))

    balance = principal
    rows = []
    for number in range(1, months + 1):
        interest = (balance * monthly_rate).quantize(Decimal('0.01'))
        if number == months:
            principal_part = balance                     # last instalment clears any rounding
        else:
            principal_part = (instalment - interest).quantize(Decimal('0.01'))
        balance = (balance - principal_part).quantize(Decimal('0.01'))
        rows.append(PaymentSchedule(
            id=f"SCH-{uuid.uuid4().hex[:10].upper()}",
            loan_id=loan.id,
            payment_number=number,
            due_date=add_months(start_date, number),
            principal_payment=principal_part,
            interest_payment=interest,
            total_payment=principal_part + interest,
            outstanding_balance=max(balance, Decimal('0')),
            status='pending'
        ))
    return rows


def get_loan_or_404(loan_id):
    loan = find_loan(loan_id)
    if not loan:
        return None, (jsonify({'error': 'Loan not found'}), 404)
    return loan, None


@app.route('/api/v3/loans/<loan_id>/review', methods=['POST'])
def review_loan(loan_id):
    """First signature: a manager reviews and verifies the application."""
    try:
        loan, error = get_loan_or_404(loan_id)
        if error:
            return error
        if loan.status != 'submitted':
            return jsonify({'error': f'Only new applications can be reviewed (this one is {loan.status})'}), 400
        if not loan.customer or not loan.customer.declaration_accepted:
            return jsonify({'error': 'The customer has not accepted the declaration'}), 400

        data = request.get_json() or {}
        loan.status = 'reviewed'
        loan.reviewed_by = g.user.full_name
        loan.reviewed_by_id = g.user.id
        loan.reviewed_at = datetime.utcnow()
        loan.decision_notes = clean_text(data.get('notes'))
        audit('loan.review', 'loan', loan.id, 'Reviewed and verified' + (f": {loan.decision_notes}" if loan.decision_notes else ''))
        db.session.commit()
        return jsonify({'success': True, 'message': f'Loan {loan.id} reviewed and sent for approval'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v3/loans/<loan_id>/approve', methods=['POST'])
def approve_loan(loan_id):
    """Second signature: a different manager approves the loan."""
    try:
        loan, error = get_loan_or_404(loan_id)
        if error:
            return error
        if loan.status != 'reviewed':
            return jsonify({'error': f'The loan must be reviewed before it can be approved (this one is {loan.status})'}), 400
        if loan.reviewed_by_id == g.user.id:
            return jsonify({'error': 'You reviewed this loan, so a different manager must approve it'}), 403

        limit = APPROVAL_LIMITS.get(g.user.role)
        amount_usd = to_usd(loan.amount, loan.currency) if limit is not None else None
        if limit is not None and amount_usd is None:
            return jsonify({'error': 'Enter an exchange rate first so the approval limit can be checked'}), 400
        if limit is not None and amount_usd > d(limit):
            return jsonify({'error': f'Your approval limit is USD {d(limit):,.2f}. '
                                     f'This loan needs approval from a more senior manager.'}), 403

        data = request.get_json() or {}
        notes = clean_text(data.get('notes'))
        loan.status = 'approved'
        loan.approved_by = g.user.full_name
        loan.approved_by_id = g.user.id
        loan.approval_date = datetime.utcnow()
        if notes:
            loan.decision_notes = f"{loan.decision_notes}\n{notes}" if loan.decision_notes else notes
        audit('loan.approve', 'loan', loan.id, f"Approved {fmt_money(loan.amount, loan.currency)}" + (f": {notes}" if notes else ''))
        db.session.commit()
        return jsonify({'success': True, 'message': f'Loan {loan.id} approved'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v3/loans/<loan_id>/reject', methods=['POST'])
def reject_loan(loan_id):
    """Reject an application at the review or approval stage."""
    try:
        loan, error = get_loan_or_404(loan_id)
        if error:
            return error
        if loan.status not in ('submitted', 'reviewed'):
            return jsonify({'error': f'Only applications awaiting review or approval can be rejected (this one is {loan.status})'}), 400

        data = request.get_json() or {}
        reason = clean_text(data.get('reason'))
        if not reason:
            return jsonify({'error': 'A reason is required to reject a loan'}), 400

        loan.status = 'rejected'
        loan.rejected_by = g.user.full_name
        loan.rejection_reason = reason
        loan.outstanding_balance = Decimal('0')
        loan.approval_date = datetime.utcnow()
        audit('loan.reject', 'loan', loan.id, reason)
        db.session.commit()
        return jsonify({'success': True, 'message': f'Loan {loan.id} rejected'}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v3/loans/<loan_id>/disburse', methods=['POST'])
def disburse_loan(loan_id):
    """Disburse an approved loan and generate its repayment schedule."""
    try:
        loan, error = get_loan_or_404(loan_id)
        if error:
            return error
        if loan.status != 'approved':
            return jsonify({'error': f'Only approved loans can be disbursed (this one is {loan.status})'}), 400

        data = request.get_json() or {}
        method = clean_text(data.get('method'))
        if not method:
            return jsonify({'error': 'Disbursement method is required'}), 400

        disbursed_on = parse_date(data.get('disbursement_date')) or date.today()
        if disbursed_on > date.today():
            return jsonify({'error': 'Disbursement date cannot be in the future'}), 400
        applied_on = as_day(loan.application_date)
        if applied_on and disbursed_on < applied_on:
            return jsonify({'error': f'Disbursement date cannot be before the application date ({applied_on.isoformat()})'}), 400
        disbursed_at = datetime.combine(disbursed_on, datetime.min.time())

        if not loan.fees:
            loan.fees = admin_fee_for(loan.amount, loan.admin_fee_rate)

        # Replace any old schedule, then build a fresh one
        for row in list(loan.payment_schedule):
            db.session.delete(row)
        schedule = build_schedule(loan, disbursed_at)
        for row in schedule:
            db.session.add(row)

        total_repayment = sum((row.total_payment for row in schedule), Decimal('0'))
        loan.status = 'active'
        loan.disbursement_date = disbursed_at
        loan.disbursement_method = method
        loan.disbursement_reference = clean_text(data.get('reference'))
        loan.disbursed_by = g.user.full_name
        post_disbursement(loan)
        audit('loan.disburse', 'loan', loan.id,
              f"{fmt_money(loan.amount, loan.currency)} via {method}" + (f" ({loan.disbursement_reference})" if loan.disbursement_reference else ''))
        loan.maturity_date = schedule[-1].due_date
        loan.next_payment_due = schedule[0].due_date
        loan.total_repayment = total_repayment
        loan.total_interest = total_repayment - amount_financed(loan)
        loan.outstanding_balance = total_repayment - Decimal(str(loan.amount_paid or 0))
        db.session.commit()

        return jsonify({
            'success': True,
            'message': f'Loan {loan.id} disbursed',
            'admin_fee': float(loan.fees),
            'amount_financed': float(amount_financed(loan)),
            'net_disbursement': float(loan.amount),
            'first_payment_due': schedule[0].due_date.date().isoformat(),
            'maturity_date': loan.maturity_date.date().isoformat()
        }), 200

    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v3/loans/<loan_id>/schedule', methods=['GET'])
def loan_schedule(loan_id):
    """Repayment schedule for a disbursed loan."""
    try:
        loan, error = get_loan_or_404(loan_id)
        if error:
            return error

        accrue_penalties(loan)
        db.session.commit()
        rows = rows_of(loan)
        today = date.today()
        return jsonify({
            'loan_id': loan.id,
            'position': loan_position(loan) if rows else {},
            'schedule': [{
                'payment_number': r.payment_number,
                'due_date': r.due_date.date().isoformat(),
                'principal': float(r.principal_payment),
                'interest': float(r.interest_payment),
                'total': float(r.total_payment),
                'balance': float(r.outstanding_balance),
                'paid': float(d(r.actual_payment_amount)),
                'remaining': float(instalment_due(r)),
                'penalty': float(d(r.penalty_amount)),
                'penalty_outstanding': float(penalty_due(r)),
                'days_overdue': days_late(r, today),
                'paid_date': r.actual_payment_date.date().isoformat() if r.actual_payment_date else None,
                'status': r.status
            } for r in rows]
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


# ============================================================================
# LOAN SERVICING: penalties, arrears, repayments
# ============================================================================

CENT = Decimal('0.01')
ACTIVE_STATUSES = ('active', 'defaulted')
PAYMENT_METHODS = ['Cash', 'EcoCash', 'OneMoney', 'InnBucks', 'Bank transfer',
                   'Payroll deduction (stop order)', 'Cheque']


def d(value):
    return Decimal(str(value or 0))


def q2(value):
    return d(value).quantize(CENT)


def rows_of(loan):
    return sorted(loan.payment_schedule, key=lambda r: r.payment_number)


def instalment_due(row):
    return max(d(row.total_payment) - d(row.actual_payment_amount), Decimal('0'))


def penalty_due(row):
    return max(d(row.penalty_amount) - d(row.penalty_paid), Decimal('0'))


def interest_remaining(row):
    return max(d(row.interest_payment) - d(row.actual_payment_amount), Decimal('0'))


def principal_remaining(row):
    return instalment_due(row) - interest_remaining(row)


def due_day(row):
    return row.due_date.date() if isinstance(row.due_date, datetime) else row.due_date


def days_late(row, as_of):
    if instalment_due(row) <= 0:
        return 0
    return max((as_of - due_day(row)).days, 0)


def accrue_penalties(loan, as_of=None):
    """Charge 5% per 30-day period on each overdue instalment's unpaid amount."""
    if loan.status not in ACTIVE_STATUSES:
        return
    as_of = as_of or date.today()
    post_due_interest(loan, as_of)
    new_penalties = Decimal('0')
    for row in rows_of(loan):
        unpaid = instalment_due(row)
        grace = loan.penalty_grace_days if loan.penalty_grace_days is not None else PENALTY_GRACE_DAYS
        late = days_late(row, as_of) - grace
        if unpaid <= 0 or late <= 0:
            continue
        periods_due = (late - 1) // 30 + 1
        charged = row.penalty_periods or 0
        if periods_due > charged:
            extra = periods_due - charged
            rate = d(loan.penalty_rate) if loan.penalty_rate is not None else PENALTY_RATE_MONTHLY
            charge = q2(unpaid * rate / 100 * extra)
            row.penalty_amount = q2(d(row.penalty_amount) + charge)
            row.penalty_periods = periods_due
            new_penalties += charge
    post_penalty(loan, new_penalties, as_of)
    refresh_loan(loan)


def refresh_loan(loan):
    """Recalculate balances, next due date and status from the schedule."""
    rows = rows_of(loan)
    if not rows:
        return
    loan.outstanding_balance = q2(sum(instalment_due(r) + penalty_due(r) for r in rows))
    loan.amount_paid = q2(sum(d(r.actual_payment_amount) + d(r.penalty_paid) for r in rows))
    loan.total_interest = q2(sum(d(r.interest_payment) for r in rows))
    loan.total_repayment = q2(sum(d(r.total_payment) for r in rows))
    unpaid = [r for r in rows if instalment_due(r) > 0]
    loan.next_payment_due = unpaid[0].due_date if unpaid else None
    for r in rows:
        if instalment_due(r) <= 0 and penalty_due(r) <= 0:
            r.status = 'paid'
        elif due_day(r) < date.today() and instalment_due(r) > 0:
            r.status = 'overdue'
        elif d(r.actual_payment_amount) > 0:
            r.status = 'partial'
        else:
            r.status = 'pending'
    if loan.outstanding_balance <= 0 and loan.status in ACTIVE_STATUSES:
        loan.status = 'completed'
        loan.completion_date = datetime.utcnow()
    elif loan.outstanding_balance > 0 and loan.status == 'completed':
        loan.status = 'active'
        loan.completion_date = None


def settlement_amount(loan, as_of=None):
    """Amount to close the loan today: arrears + penalties + principal + interest accrued so far."""
    as_of = as_of or date.today()
    rows = rows_of(loan)
    total = sum((penalty_due(r) for r in rows), Decimal('0'))
    previous_due = loan.disbursement_date.date() if loan.disbursement_date else None
    current_found = False
    for r in rows:
        if due_day(r) <= as_of:
            total += instalment_due(r)
        elif not current_found:
            current_found = True
            start = previous_due or due_day(r)
            period_days = max((due_day(r) - start).days, 1)
            fraction = min(max(Decimal((as_of - start).days) / Decimal(period_days), Decimal('0')), Decimal('1'))
            accrued = max(q2(d(r.interest_payment) * fraction) - min(d(r.actual_payment_amount), d(r.interest_payment)), Decimal('0'))
            total += principal_remaining(r) + accrued
        else:
            total += principal_remaining(r)
        previous_due = due_day(r)
    return q2(total)


def loan_position(loan, as_of=None):
    as_of = as_of or date.today()
    rows = rows_of(loan)
    overdue = [r for r in rows if due_day(r) < as_of and instalment_due(r) > 0]
    days_in_arrears = max((days_late(r, as_of) for r in overdue), default=0)
    upcoming = next((r for r in rows if instalment_due(r) > 0), None)
    return {
        'arrears_amount': float(sum((instalment_due(r) for r in overdue), Decimal('0'))),
        'penalties_charged': float(sum((d(r.penalty_amount) for r in rows), Decimal('0'))),
        'penalties_outstanding': float(sum((penalty_due(r) for r in rows), Decimal('0'))),
        'days_in_arrears': days_in_arrears,
        'in_arrears': days_in_arrears > 0,
        'in_default': days_in_arrears > (loan.default_days or DEFAULT_DAYS),
        'next_instalment_amount': float(instalment_due(upcoming)) if upcoming else 0,
        'next_instalment_date': due_day(upcoming).isoformat() if upcoming else None,
        'settlement_amount': float(settlement_amount(loan, as_of)) if loan.status in ACTIVE_STATUSES and rows else 0,
    }


def allocate_payment(loan, amount, settle=False, as_of=None):
    """
    Apply a payment to the schedule, oldest instalment first:
    penalty -> interest -> principal on each instalment.
    With settle=True, interest not yet earned on future instalments is waived.
    """
    as_of = as_of or date.today()
    remaining = q2(amount)
    lines = []

    if settle:
        previous_due = loan.disbursement_date.date() if loan.disbursement_date else None
        current_found = False
        for r in rows_of(loan):
            if due_day(r) > as_of:
                paid_interest = min(d(r.actual_payment_amount), d(r.interest_payment))
                if not current_found:
                    current_found = True
                    start = previous_due or due_day(r)
                    period_days = max((due_day(r) - start).days, 1)
                    fraction = min(max(Decimal((as_of - start).days) / Decimal(period_days), Decimal('0')), Decimal('1'))
                    keep_interest = max(q2(d(r.interest_payment) * fraction), paid_interest)
                else:
                    keep_interest = paid_interest
                if keep_interest < d(r.interest_payment):
                    lines.append({'schedule_id': r.id, 'payment_number': r.payment_number,
                                  'waived_from_interest': float(r.interest_payment),
                                  'penalty': 0, 'interest': 0, 'principal': 0})
                    r.interest_payment = keep_interest
                    r.total_payment = q2(d(r.principal_payment) + keep_interest)
            previous_due = due_day(r)

    for r in rows_of(loan):
        if remaining <= 0:
            break
        line = next((l for l in lines if l['schedule_id'] == r.id), None)
        pen = min(remaining, penalty_due(r))
        remaining -= pen
        intr = min(remaining, interest_remaining(r))
        remaining -= intr
        prin = min(remaining, principal_remaining(r))
        remaining -= prin
        if pen + intr + prin <= 0:
            continue
        # Interest already moved to the receivable is settled there; the rest is income paid in advance
        open_receivable = max(d(r.interest_accrued) - d(r.interest_settled), Decimal('0')) if r.interest_accrued is not None else Decimal('0')
        from_receivable = min(intr, open_receivable)
        paid_early = intr - from_receivable
        r.interest_settled = q2(d(r.interest_settled) + from_receivable)
        r.interest_prepaid = q2(d(r.interest_prepaid) + paid_early)
        r.penalty_paid = q2(d(r.penalty_paid) + pen)
        r.actual_payment_amount = q2(d(r.actual_payment_amount) + intr + prin)
        r.actual_payment_date = datetime.combine(as_of, datetime.min.time())
        if line is None:
            line = {'schedule_id': r.id, 'payment_number': r.payment_number,
                    'penalty': 0, 'interest': 0, 'principal': 0}
            lines.append(line)
        line['penalty'] = float(pen)
        line['interest'] = float(intr)
        line['interest_recv'] = float(from_receivable)
        line['interest_prepaid'] = float(paid_early)
        line['principal'] = float(prin)

    return lines, remaining


def payment_to_dict(payment):
    allocation = json.loads(payment.allocation) if payment.allocation else {}
    lines = allocation.get('lines', [])
    loan = payment.loan
    customer = payment.customer
    return {
        'payment_id': payment.id,
        'receipt_number': payment.receipt_number,
        'loan_id': payment.loan_id,
        'customer_id': payment.customer_id,
        'customer_name': f"{customer.first_name} {customer.last_name}" if customer else None,
        'customer_phone': customer.phone if customer else None,
        'amount': float(payment.amount),
        'currency': payment.currency or 'USD',
        'received_amount': float(payment.received_amount) if payment.received_amount is not None else float(payment.amount),
        'received_currency': payment.received_currency or payment.currency or 'USD',
        'exchange_rate': float(payment.exchange_rate) if payment.exchange_rate else None,
        'converted': bool(payment.received_currency and payment.received_currency != payment.currency),
        'method': payment.method,
        'reference': payment.reference,
        'phone_number': payment.phone_number,
        'bank_name': payment.bank_name,
        'bank_account': payment.bank_account,
        'cheque_number': payment.cheque_number,
        'employer_name': payment.employer_name,
        'employment_number': payment.employment_number,
        'paid_by': payment.paid_by,
        'import_batch': payment.import_batch,
        'branch_id': payment.branch_id,
        'branch_name': payment.branch.name if payment.branch else None,
        'branch_address': ', '.join(x for x in [payment.branch.address, payment.branch.city] if x) if payment.branch else None,
        'branch_phone': payment.branch.phone if payment.branch else None,
        'payment_date': payment.payment_date.isoformat() if payment.payment_date else
                        (payment.created_at.date().isoformat() if payment.created_at else None),
        'recorded_at': payment.created_at.isoformat() if payment.created_at else None,
        'received_by': payment.received_by,
        'notes': payment.notes,
        'status': payment.status,
        'is_settlement': allocation.get('settlement', False),
        'penalty_paid': round(sum(l.get('penalty', 0) for l in lines), 2),
        'interest_paid': round(sum(l.get('interest', 0) for l in lines), 2),
        'principal_paid': round(sum(l.get('principal', 0) for l in lines), 2),
        'interest_waived': allocation.get('interest_waived', 0),
        'instalments': [l['payment_number'] for l in lines if l.get('penalty') or l.get('interest') or l.get('principal')],
        'balance_before': allocation.get('balance_before'),
        'balance_after': allocation.get('balance_after'),
        'loan_amount': float(loan.amount) if loan else None,
        'loan_status': loan.status if loan else None,
        'reversal_reason': payment.reversal_reason,
        'reversed_by': payment.reversed_by,
        'reversed_at': payment.reversed_at.isoformat() if payment.reversed_at else None
    }


def next_receipt_number(on_day):
    prefix = f"RCPT-{on_day.strftime('%Y%m%d')}-"
    count = Payment.query.filter(Payment.receipt_number.like(f"{prefix}%")).count()
    return f"{prefix}{count + 1:04d}"


@app.route('/api/v4/payments/methods', methods=['GET'])
def payment_methods():
    return jsonify({'methods': PAYMENT_METHODS}), 200


@app.route('/api/v4/payments/<loan_id>/record', methods=['POST'])
def record_payment(loan_id):
    """Record a repayment against an active loan and allocate it."""
    try:
        loan = find_loan(loan_id)
        if not loan:
            return jsonify({'error': 'Loan not found'}), 404
        if loan.status not in ACTIVE_STATUSES:
            return jsonify({'error': f'Payments can only be recorded on active loans (this one is {loan.status})'}), 400

        data = request.get_json() or {}
        try:
            amount = q2(data.get('amount'))
        except (InvalidOperation, ValueError):
            return jsonify({'error': 'Invalid amount'}), 400
        if amount <= 0:
            return jsonify({'error': 'Amount must be greater than zero'}), 400
        loan_currency = loan.currency or 'USD'
        received_currency = normalise_currency(data.get('currency'), loan_currency)
        if received_currency not in CURRENCIES:
            return jsonify({'error': 'Payment currency must be USD or ZiG'}), 400

        method = clean_text(data.get('method'))
        if method not in PAYMENT_METHODS:
            return jsonify({'error': 'Please choose a valid payment method'}), 400
        reference = clean_text(data.get('reference'))
        cheque_number = clean_text(data.get('cheque_number'))
        if method == 'Cheque':
            if not cheque_number:
                return jsonify({'error': 'Cheque number is required for cheque payments'}), 400
            reference = reference or cheque_number
        if method != 'Cash' and not reference:
            return jsonify({'error': f'A reference / transaction ID is required for {method} payments'}), 400
        if reference and Payment.query.filter(Payment.reference == reference, Payment.method == method,
                                              Payment.status != 'reversed').first():
            return jsonify({'error': f'A {method} payment with reference {reference} has already been recorded'}), 409
        bank_name = clean_text(data.get('bank_name'))
        bank_account = clean_text(data.get('bank_account'))
        if method in ('Bank transfer', 'Cheque') and (not bank_name or not bank_account):
            return jsonify({'error': f'Bank name and account number are required for {method.lower()} payments'}), 400
        phone_number = clean_text(data.get('phone_number'))
        if method in ('EcoCash', 'OneMoney', 'InnBucks') and not phone_number:
            return jsonify({'error': f'The number the {method} payment came from is required'}), 400
        employer_name = clean_text(data.get('employer_name'))
        employment_number = clean_text(data.get('employment_number'))
        if method == 'Payroll deduction (stop order)' and (not employer_name or not employment_number):
            return jsonify({'error': 'Employer and employment number are required for payroll deductions'}), 400
        paid_by = clean_text(data.get('paid_by'))
        received_by = g.user.full_name

        paid_on = parse_date(data.get('payment_date')) or date.today()
        if paid_on > date.today():
            return jsonify({'error': 'Payment date cannot be in the future'}), 400
        if loan.disbursement_date and paid_on < loan.disbursement_date.date():
            return jsonify({'error': 'Payment date cannot be before the loan was disbursed'}), 400

        # Convert what was handed over into the loan's currency
        received_amount = amount
        applied, rate_used = convert(received_amount, received_currency, loan_currency, paid_on)

        accrue_penalties(loan)
        balance_before = d(loan.outstanding_balance)
        settle = bool(data.get('settle'))

        if settle:
            settle_amount = settlement_amount(loan, paid_on)
            tolerance = CENT if received_currency == loan_currency else \
                convert(CENT, received_currency, loan_currency, paid_on)[0] + CENT
            if abs(applied - settle_amount) > tolerance:
                needed = convert(settle_amount, loan_currency, received_currency, paid_on)[0]
                return jsonify({'error': f'The settlement amount is {fmt_money(settle_amount, loan_currency)}'
                                         + (f' ({fmt_money(needed, received_currency)})' if received_currency != loan_currency else '')}), 400
            applied = settle_amount
        elif applied > balance_before:
            return jsonify({'error': f'Amount is more than the outstanding balance of {fmt_money(balance_before, loan_currency)}. '
                                     f'Use "Settle in full" to close the loan.'}), 400
        amount = applied

        total_interest_before = d(loan.total_interest)
        lines, leftover = allocate_payment(loan, amount, settle=settle, as_of=paid_on)
        if leftover > 0:
            db.session.rollback()
            return jsonify({'error': 'Payment could not be fully allocated'}), 400

        refresh_loan(loan)
        loan.last_payment_date = datetime.combine(paid_on, datetime.min.time())

        payment = Payment(
            id=f"PAY-{uuid.uuid4().hex[:10].upper()}",
            loan_id=loan.id,
            customer_id=loan.customer_id,
            amount=amount,
            currency=loan_currency,
            received_amount=received_amount,
            received_currency=received_currency,
            exchange_rate=rate_used,
            method=method,
            status='completed',
            reference=reference,
            phone_number=phone_number if method in ('EcoCash', 'OneMoney', 'InnBucks') else None,
            bank_name=bank_name if method in ('Bank transfer', 'Cheque') else None,
            bank_account=bank_account if method in ('Bank transfer', 'Cheque') else None,
            cheque_number=cheque_number if method == 'Cheque' else None,
            employer_name=employer_name if method == 'Payroll deduction (stop order)' else None,
            employment_number=employment_number if method == 'Payroll deduction (stop order)' else None,
            paid_by=paid_by,
            branch_id=g.user.branch_id or loan.branch_id,
            payment_date=paid_on,
            receipt_number=next_receipt_number(paid_on),
            received_by=received_by,
            notes=clean_text(data.get('notes')),
            completed_at=datetime.utcnow(),
            allocation=json.dumps({
                'lines': lines,
                'settlement': settle,
                'interest_waived': float(q2(total_interest_before - d(loan.total_interest))),
                'balance_before': float(balance_before),
                'balance_after': float(loan.outstanding_balance)
            })
        )
        db.session.add(payment)
        db.session.flush()
        post_payment_journal(payment, loan, lines)
        audit('payment.record', 'payment', payment.id,
              f"{payment.receipt_number}: {fmt_money(received_amount, received_currency)} {method} on {loan.id}"
              + (f" = {fmt_money(amount, loan_currency)} at {rate_used} ZiG/USD" if rate_used else '')
              + (' (settlement)' if settle else ''))
        db.session.commit()

        return jsonify({'success': True, 'payment': payment_to_dict(payment),
                        'loan_status': loan.status}), 201

    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# ============================================================================
# BULK PAYMENT IMPORT (payroll schedules, bank statements)
# ============================================================================

PAYMENT_HEADER_ALIASES = {
    'loan_id': {'loan id', 'loan', 'loan number', 'loan no', 'loan ref'},
    'national_id': {'national id', 'id number', 'national id number', 'id no', 'nat id'},
    'employment_number': {'employment number', 'employment no', 'employee number', 'employee no',
                          'ec number', 'ec no', 'payroll number', 'staff number', 'man number'},
    'customer_id': {'customer id', 'customer number', 'client id'},
    'customer_name': {'customer name', 'name', 'full name', 'employee name', 'surname and name', 'names'},
    'amount': {'amount', 'amount paid', 'payment', 'deduction', 'deduction amount', 'value', 'amount zwl',
               'amount usd', 'amount zig'},
    'currency': {'currency', 'ccy', 'currency code'},
    'payment_date': {'payment date', 'date', 'date paid', 'value date', 'transaction date'},
    'method': {'method', 'payment method', 'channel', 'mode'},
    'reference': {'reference', 'ref', 'transaction id', 'transaction reference', 'receipt', 'narration ref'},
    'bank_name': {'bank', 'bank name'},
    'bank_account': {'account', 'account number', 'bank account', 'account no'},
    'phone_number': {'phone', 'phone number', 'mobile', 'paid from number', 'msisdn'},
    'employer_name': {'employer', 'ministry', 'employer name'},
    'paid_by': {'paid by', 'payer'},
    'notes': {'notes', 'note', 'comment', 'comments', 'narration'},
}

METHOD_ALIASES = {m.lower(): m for m in PAYMENT_METHODS}
METHOD_ALIASES.update({
    'payroll': 'Payroll deduction (stop order)', 'payroll deduction': 'Payroll deduction (stop order)',
    'stop order': 'Payroll deduction (stop order)', 'ssb': 'Payroll deduction (stop order)',
    'bank': 'Bank transfer', 'transfer': 'Bank transfer', 'eft': 'Bank transfer', 'rtgs': 'Bank transfer',
    'ecocash': 'EcoCash', 'one money': 'OneMoney', 'onemoney': 'OneMoney', 'innbucks': 'InnBucks',
    'cash': 'Cash', 'cheque': 'Cheque', 'check': 'Cheque',
})
MAX_PAYMENT_ROWS = 2000


def parse_any_date(text):
    """Dates as typed in Excel/CSV: 25/09/2026, 2026-09-25, 25-09-2026, 25 Sep 2026..."""
    text = str(text or '').strip()
    if not text:
        return None
    candidates = [text, text[:10], text.split(' ')[0]]
    for candidate in candidates:
        for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%d.%m.%Y', '%d/%m/%y', '%Y/%m/%d', '%d %b %Y', '%d %B %Y'):
            try:
                return datetime.strptime(candidate, fmt).date()
            except ValueError:
                continue
    raise ValueError(f'Date "{text}" not understood (use DD/MM/YYYY)')


def parse_amount(text):
    cleaned = str(text or '').upper()
    for mark in ('ZWL', 'ZWG', 'ZIG', 'USD', 'US$', '$', ',', ' '):
        cleaned = cleaned.replace(mark, '')
    if not cleaned:
        return None
    try:
        return q2(Decimal(cleaned))
    except (InvalidOperation, ValueError):
        raise ValueError(f'Amount "{text}" is not a number')


def payment_header(text):
    text = ' '.join(str(text or '').strip().lower().replace('*', '').replace('_', ' ').split())
    for key, names in PAYMENT_HEADER_ALIASES.items():
        if text in names:
            return key
    return None


def names_match(file_name, customer):
    """Loose check that the name in the file belongs to this customer (order, initials and capitals ignored)."""
    def words(text):
        return [w for w in ''.join(ch if ch.isalnum() else ' ' for ch in (text or '').lower()).split()]
    file_words = set(words(file_name))
    customer_words = words(customer.first_name) + words(customer.last_name)
    return any(w in file_words for w in customer_words)


def find_import_loan(value):
    """Match a row to one active loan in the user's branch scope. Returns (loan, error)."""
    if value.get('loan_id'):
        loan = find_loan(value['loan_id'].strip().upper())
        if not loan:
            return None, f"Loan {value['loan_id']} not found"
        if loan.status not in ACTIVE_STATUSES:
            return None, f"Loan {loan.id} is {loan.status}, not active"
        return loan, None

    customer, found_by = None, None
    for field, label in (('customer_id', 'customer ID'), ('national_id', 'national ID'),
                         ('employment_number', 'employment number')):
        text = (value.get(field) or '').strip()
        if not text:
            continue
        column = {'customer_id': Customer.id, 'national_id': Customer.national_id,
                  'employment_number': Customer.employment_number}[field]
        matches = Customer.query.filter(db.func.lower(column) == text.lower()).all()
        if len(matches) > 1:
            return None, f'More than one customer has {label} {text}'
        if matches:
            customer, found_by = matches[0], f'{label} {text}'
            break
    if not customer:
        return None, 'No loan ID, and no customer found by national ID / employment number'
    if not in_scope(customer):
        return None, f"{customer.first_name} {customer.last_name} belongs to {customer.branch.name if customer.branch else 'another branch'}"
    active = [l for l in customer.loans if l.status in ACTIVE_STATUSES]
    if not active:
        return None, f"{customer.first_name} {customer.last_name} has no active loan"
    if len(active) > 1:
        return None, f"{customer.first_name} {customer.last_name} has {len(active)} active loans - put the Loan ID in the file"
    return active[0], None


def fill_from_customer(method, details, customer):
    """Fill missing payer details from the customer's record (same as the payment form)."""
    if not customer:
        return details
    if method in ('Bank transfer', 'Cheque'):
        if not details.get('bank_name') and customer.bank_name:
            details['bank_name'] = customer.bank_name + (f" ({customer.bank_branch})" if customer.bank_branch else '')
        details['bank_account'] = details.get('bank_account') or customer.account_number
    if method in ('EcoCash', 'OneMoney', 'InnBucks'):
        details['phone_number'] = details.get('phone_number') or customer.phone
    if method == 'Payroll deduction (stop order)':
        details['employer_name'] = details.get('employer_name') or customer.employment_sector
        details['employment_number'] = details.get('employment_number') or customer.employment_number
    details['paid_by'] = details.get('paid_by') or f"{customer.title + ' ' if customer.title else ''}{customer.first_name} {customer.last_name}"
    return details


def check_payment_rows(rows, defaults):
    header_index = None
    for i, row in enumerate(rows[:10]):
        keys = [payment_header(cell) for cell in row]
        if 'amount' in keys and any(k in keys for k in ('loan_id', 'national_id', 'employment_number', 'customer_id')):
            header_index, columns = i, keys
            break
    if header_index is None:
        raise ValueError('Could not find the header row. The file needs an "Amount" column and one of: '
                         '"Loan ID", "National ID" or "Employment Number" (download the template).')

    data_rows = [(header_index + 2 + n, r) for n, r in enumerate(rows[header_index + 1:]) if any(str(c).strip() for c in r)]
    if len(data_rows) > MAX_PAYMENT_ROWS:
        raise ValueError(f'Too many rows ({len(data_rows)}). Import at most {MAX_PAYMENT_ROWS} payments at a time.')

    default_method = METHOD_ALIASES.get((defaults.get('method') or '').strip().lower())
    default_currency = normalise_currency(defaults.get('currency'))
    default_date = parse_date(defaults.get('payment_date')) if defaults.get('payment_date') else None
    batch_ref = clean_text(defaults.get('batch_reference'))
    today = date.today()
    used_refs = set()
    running = {}          # loan_id -> balance remaining after earlier rows in this file
    results = []

    for line, row in data_rows:
        value = {key: str(row[i] if i < len(row) else '').strip() for i, key in enumerate(columns) if key}
        errors, warnings = [], []
        loan, problem = find_import_loan(value)
        if problem:
            errors.append(problem)
        customer = loan.customer if loan else None

        if loan and value.get('customer_name') and customer and not names_match(value['customer_name'], customer):
            errors.append(f'Name in file "{value["customer_name"]}" does not match {customer.first_name} {customer.last_name}')

        try:
            amount = parse_amount(value.get('amount'))
            if amount is None or amount <= 0:
                errors.append('Amount is missing or zero')
        except ValueError as e:
            amount = None
            errors.append(str(e))

        method = METHOD_ALIASES.get((value.get('method') or '').strip().lower()) if value.get('method') else default_method
        if not method:
            errors.append(f'Unknown method "{value.get("method")}"' if value.get('method') else 'Payment method missing (set a batch default)')

        try:
            paid_on = parse_any_date(value.get('payment_date')) if value.get('payment_date') else default_date or today
        except ValueError as e:
            paid_on = None
            errors.append(str(e))
        if paid_on and paid_on > today:
            errors.append('Payment date is in the future')
        if paid_on and loan and loan.disbursement_date and paid_on < loan.disbursement_date.date():
            errors.append('Payment date is before the loan was disbursed')

        reference = value.get('reference')
        if not reference and batch_ref and loan:
            reference = f"{batch_ref}/{loan.id}"
            if (reference.lower(), method) in used_refs:
                reference = f"{reference}/{line}"     # same loan twice in the file
        if not loan:
            # nothing else can be checked without a loan
            results.append({
                'row': line, 'loan_id': value.get('loan_id', ''), 'customer_name': value.get('customer_name', ''),
                'branch': '', 'amount': None, 'method': method or value.get('method', ''),
                'payment_date': value.get('payment_date', ''), 'reference': value.get('reference', ''),
                'details': {}, 'notes': '', 'balance_before': None, 'balance_after': None,
                'errors': errors, 'warnings': [], 'ok': False
            })
            continue
        if method and method != 'Cash' and not reference:
            errors.append('Reference missing (put one in the file or set a batch reference)')
        if reference and method:
            key = (reference.lower(), method)
            if key in used_refs:
                errors.append(f'Reference {reference} appears twice in the file')
            elif Payment.query.filter(db.func.lower(Payment.reference) == reference.lower(),
                                      Payment.method == method, Payment.status != 'reversed').first():
                errors.append(f'A {method} payment with reference {reference} is already recorded')
            used_refs.add(key)

        details = fill_from_customer(method, {
            'bank_name': value.get('bank_name'), 'bank_account': value.get('bank_account'),
            'phone_number': value.get('phone_number'), 'employer_name': value.get('employer_name'),
            'employment_number': value.get('employment_number'), 'paid_by': value.get('paid_by'),
        }, customer)
        if method in ('Bank transfer', 'Cheque') and not (details.get('bank_name') and details.get('bank_account')):
            errors.append('Bank name / account missing and not on the customer record')
        if method in ('EcoCash', 'OneMoney', 'InnBucks') and not details.get('phone_number'):
            errors.append('Phone number missing and not on the customer record')
        if method == 'Payroll deduction (stop order)' and not (details.get('employer_name') and details.get('employment_number')):
            errors.append('Employer / employment number missing and not on the customer record')
        if method == 'Cheque':
            details['cheque_number'] = reference

        loan_currency = loan.currency or 'USD'
        currency_text = value.get('currency')
        received_currency = normalise_currency(currency_text) if currency_text else (default_currency or loan_currency)
        applied = rate_used = None
        if currency_text and not received_currency:
            errors.append(f'Unknown currency "{currency_text}" (use USD or ZiG)')
        elif amount and paid_on:
            try:
                applied, rate_used = convert(amount, received_currency, loan_currency, paid_on)
            except ValueError as e:
                errors.append(str(e))

        balance_before = balance_after = None
        if loan:
            accrue_penalties(loan)
            balance_before = running.get(loan.id, d(loan.outstanding_balance))
            if applied and applied > balance_before:
                errors.append(f'Amount is more than the balance of {fmt_money(balance_before, loan_currency)}')
            elif applied:
                balance_after = balance_before - applied
                if not errors:
                    running[loan.id] = balance_after
                position = loan_position(loan)
                due_now = Decimal(str(position['arrears_amount'])) + Decimal(str(position['penalties_outstanding']))
                if balance_after == 0:
                    warnings.append('Pays the loan off in full')
                elif due_now and applied < due_now and loan.id not in [r['loan_id'] for r in results]:
                    warnings.append(f'Less than the {fmt_money(due_now, loan_currency)} currently overdue')

        results.append({
            'row': line,
            'loan_id': loan.id if loan else value.get('loan_id', ''),
            'customer_name': f"{customer.first_name} {customer.last_name}" if customer else value.get('customer_name', ''),
            'branch': customer.branch.name if customer and customer.branch else '',
            'amount': float(amount) if amount else None,
            'currency': received_currency or currency_text or '',
            'loan_currency': loan_currency,
            'applied_amount': float(applied) if applied is not None else None,
            'exchange_rate': float(rate_used) if rate_used else None,
            'method': method or value.get('method', ''),
            'payment_date': paid_on.isoformat() if paid_on else value.get('payment_date', ''),
            'reference': reference,
            'details': {k: v for k, v in details.items() if v},
            'notes': value.get('notes', ''),
            'balance_before': float(balance_before) if balance_before is not None else None,
            'balance_after': float(balance_after) if balance_after is not None else None,
            'errors': errors, 'warnings': warnings, 'ok': not errors
        })
    db.session.rollback()        # checking must never save anything (e.g. penalty accruals)
    return results


def post_imported_payment(row, batch_id):
    loan = find_loan(row['loan_id'])
    paid_on = date.fromisoformat(row['payment_date'])
    received_amount = q2(row['amount'])
    received_currency = row['currency'] or loan.currency or 'USD'
    amount, rate_used = convert(received_amount, received_currency, loan.currency or 'USD', paid_on)
    accrue_penalties(loan)
    balance_before = d(loan.outstanding_balance)
    if amount > balance_before:
        raise ValueError(f"Row {row['row']}: amount is more than the balance")
    total_interest_before = d(loan.total_interest)
    lines, leftover = allocate_payment(loan, amount, settle=False, as_of=paid_on)
    if leftover > 0:
        raise ValueError(f"Row {row['row']}: payment could not be fully allocated")
    refresh_loan(loan)
    if not loan.last_payment_date or loan.last_payment_date.date() <= paid_on:
        loan.last_payment_date = datetime.combine(paid_on, datetime.min.time())
    extra = row['details']
    method = row['method']
    payment = Payment(
        id=f"PAY-{uuid.uuid4().hex[:10].upper()}", loan_id=loan.id, customer_id=loan.customer_id,
        amount=amount, currency=loan.currency or 'USD', method=method, status='completed',
        received_amount=received_amount, received_currency=received_currency, exchange_rate=rate_used,
        reference=row['reference'] or None,
        phone_number=extra.get('phone_number') if method in ('EcoCash', 'OneMoney', 'InnBucks') else None,
        bank_name=extra.get('bank_name') if method in ('Bank transfer', 'Cheque') else None,
        bank_account=extra.get('bank_account') if method in ('Bank transfer', 'Cheque') else None,
        cheque_number=extra.get('cheque_number') if method == 'Cheque' else None,
        employer_name=extra.get('employer_name') if method == 'Payroll deduction (stop order)' else None,
        employment_number=extra.get('employment_number') if method == 'Payroll deduction (stop order)' else None,
        paid_by=extra.get('paid_by'), payment_date=paid_on,
        receipt_number=next_receipt_number(paid_on), received_by=g.user.full_name,
        notes=clean_text(row.get('notes')), completed_at=datetime.utcnow(),
        branch_id=g.user.branch_id or loan.branch_id, import_batch=batch_id,
        allocation=json.dumps({
            'lines': lines, 'settlement': False,
            'interest_waived': float(q2(total_interest_before - d(loan.total_interest))),
            'balance_before': float(balance_before), 'balance_after': float(loan.outstanding_balance)
        })
    )
    db.session.add(payment)
    db.session.flush()
    post_payment_journal(payment, loan, lines)
    return payment


@app.route('/api/v4/payments/import', methods=['POST'])
def import_payments():
    """Check (dry run) or record many payments from a CSV / Excel file."""
    uploaded = request.files.get('file')
    if not uploaded or not uploaded.filename:
        return jsonify({'error': 'Please choose a file to upload'}), 400
    defaults = {k: request.form.get(k) for k in ('method', 'payment_date', 'batch_reference', 'currency')}
    try:
        rows = check_payment_rows(read_staff_file(uploaded), defaults)
    except ValueError as e:
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Could not read the file: {e}'}), 400
    if not rows:
        return jsonify({'error': 'The file has no payment rows under the header'}), 400

    valid = [r for r in rows if r['ok']]
    by_currency = {}
    for r in valid:
        by_currency[r['currency']] = round(by_currency.get(r['currency'], 0) + r['amount'], 2)
    summary = {'total': len(rows), 'valid': len(valid), 'invalid': len(rows) - len(valid),
               'valid_amount': round(sum(r['amount'] for r in valid), 2), 'by_currency': by_currency}
    if request.form.get('confirm') != '1':
        return jsonify({'rows': rows, 'summary': summary, 'payments': []}), 200
    if not valid:
        return jsonify({'error': 'There are no valid rows to import'}), 400

    batch_id = f"BATCH-{datetime.now().strftime('%Y%m%d%H%M')}-{uuid.uuid4().hex[:4].upper()}"
    try:
        posted = [post_imported_payment(r, batch_id) for r in valid]
        audit('payment.import', 'payment', batch_id,
              f"{uploaded.filename}: {len(posted)} payments, " + ', '.join(fmt_money(v, k) for k, v in by_currency.items())
              + (f", {summary['invalid']} rows skipped" if summary['invalid'] else ''))
        db.session.commit()
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': f'{e}. Nothing was saved - check the file again.'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Import failed, nothing was saved: {e}'}), 500

    return jsonify({'rows': rows, 'summary': {**summary, 'created': len(posted), 'batch_id': batch_id},
                    'payments': [payment_to_dict(p) for p in posted]}), 201


@app.route('/api/v4/payments/list', methods=['GET'])
def list_payments():
    try:
        query = scoped_payments(Payment.query, request.args.get('branch_id'))
        if request.args.get('loan_id'):
            query = query.filter_by(loan_id=request.args['loan_id'])
        if request.args.get('customer_id'):
            query = query.filter_by(customer_id=request.args['customer_id'])
        payments = query.order_by(Payment.created_at.desc()).all()

        today = date.today()
        completed = [p for p in payments if p.status == 'completed']

        def paid_on(p):
            return p.payment_date or (p.created_at.date() if p.created_at else None)

        return jsonify({
            'payments': [payment_to_dict(p) for p in payments],
            'summary': {
                'count': len(completed),
                'by_currency': {cur: {
                    'collected_today': float(sum((d(p.amount) for p in completed
                                                  if (p.currency or 'USD') == cur and paid_on(p) == today), Decimal('0'))),
                    'collected_this_month': float(sum((d(p.amount) for p in completed
                                                       if (p.currency or 'USD') == cur and paid_on(p)
                                                       and paid_on(p).year == today.year and paid_on(p).month == today.month), Decimal('0'))),
                    'collected_total': float(sum((d(p.amount) for p in completed if (p.currency or 'USD') == cur), Decimal('0'))),
                } for cur in CURRENCIES}
            }
        }), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route('/api/v4/payments/<payment_id>', methods=['GET'])
def get_payment(payment_id):
    payment = find_payment(payment_id)
    if not payment:
        return jsonify({'error': 'Payment not found'}), 404
    return jsonify(payment_to_dict(payment)), 200


@app.route('/api/v4/payments/<payment_id>/reverse', methods=['POST'])
def reverse_payment(payment_id):
    """Undo a payment entered in error (only the latest payment on a loan)."""
    try:
        payment = find_payment(payment_id)
        if not payment:
            return jsonify({'error': 'Payment not found'}), 404
        if payment.status != 'completed':
            return jsonify({'error': 'Only completed payments can be reversed'}), 400

        latest = Payment.query.filter_by(loan_id=payment.loan_id, status='completed') \
            .order_by(Payment.created_at.desc()).first()
        if latest.id != payment.id:
            return jsonify({'error': f'Reverse the most recent payment on this loan first ({latest.receipt_number})'}), 400

        data = request.get_json() or {}
        reason = clean_text(data.get('reason'))
        reversed_by = g.user.full_name
        if not reason:
            return jsonify({'error': 'A reason is required to reverse a payment'}), 400

        rows = {r.id: r for r in payment.loan.payment_schedule}
        allocation = json.loads(payment.allocation or '{}')
        for line in allocation.get('lines', []):
            r = rows.get(line['schedule_id'])
            if not r:
                continue
            r.penalty_paid = q2(d(r.penalty_paid) - d(line.get('penalty')))
            r.actual_payment_amount = q2(d(r.actual_payment_amount) - d(line.get('interest')) - d(line.get('principal')))
            r.interest_settled = q2(d(r.interest_settled) - d(line.get('interest_recv')))
            r.interest_prepaid = q2(d(r.interest_prepaid) - d(line.get('interest_prepaid')))
            if 'waived_from_interest' in line:
                r.interest_payment = d(line['waived_from_interest'])
                r.total_payment = q2(d(r.principal_payment) + d(r.interest_payment))

        loan = payment.loan
        if loan.status == 'completed':
            loan.status = 'active'
            loan.completion_date = None
        refresh_loan(loan)
        previous = Payment.query.filter(Payment.loan_id == loan.id, Payment.status == 'completed',
                                        Payment.id != payment.id).order_by(Payment.created_at.desc()).first()
        loan.last_payment_date = datetime.combine(previous.payment_date, datetime.min.time()) \
            if previous and previous.payment_date else None

        payment.status = 'reversed'
        payment.reversal_reason = reason
        payment.reversed_by = reversed_by
        payment.reversed_at = datetime.utcnow()
        original = Journal.query.filter_by(payment_id=payment.id, source='payment', status='posted').first()
        if original:
            post_reversal(original, f"Payment {payment.receipt_number} reversed: {reason}")
        audit('payment.reverse', 'payment', payment.id,
              f"{payment.receipt_number}: {fmt_money(payment.amount, payment.currency)} on {loan.id}. Reason: {reason}")
        db.session.commit()

        return jsonify({'success': True, 'payment': payment_to_dict(payment)}), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/api/v4/arrears', methods=['GET'])
def arrears_report():
    """Loans with overdue instalments, most overdue first."""
    try:
        loans = scoped_loans(Loan.query).filter(Loan.status.in_(ACTIVE_STATUSES)).all()
        for loan in loans:
            accrue_penalties(loan)
        db.session.commit()

        result = []
        for loan in loans:
            position = loan_position(loan)
            if not position['in_arrears']:
                continue
            customer = loan.customer
            result.append({
                'loan_id': loan.id,
                'currency': loan.currency or 'USD',
                'product_id': loan.product_id,
                'product_name': loan.product.name if loan.product else None,
                'product_code': loan.product.code if loan.product else None,
                'admin_fee_percent': float(loan.admin_fee_rate * 100) if loan.admin_fee_rate is not None else float(ADMIN_FEE_RATE * 100),
                'penalty_rate': float(loan.penalty_rate) if loan.penalty_rate is not None else float(PENALTY_RATE_MONTHLY),
                'penalty_grace_days': loan.penalty_grace_days if loan.penalty_grace_days is not None else PENALTY_GRACE_DAYS,
                'default_days': loan.default_days or DEFAULT_DAYS,
                'gl_account': loan_principal_account(loan),
                **loan_score_view(loan),
                'ai': ai_summary(loan),
                'customer_id': loan.customer_id,
                'customer_name': f"{customer.first_name} {customer.last_name}" if customer else None,
                'customer_phone': customer.phone if customer else None,
                'employer': customer.employment_sector if customer else None,
                'outstanding_balance': float(loan.outstanding_balance or 0),
                **position
            })
        result.sort(key=lambda x: x['days_in_arrears'], reverse=True)
        return jsonify({'arrears': result, 'default_days': DEFAULT_DAYS}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# ============================================================================
# CREDIT SCORING: rule-based scorecard + optional machine learning model
# ============================================================================

MODEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'credit_model.joblib')
ML_FEATURES = ['dti', 'employment_level', 'open_loans', 'prior_loans', 'max_days_late', 'documents_verified',
               'age', 'term_months', 'amount_usd', 'currency_mismatch', 'interest_rate']
ML_MIN_ROWS, ML_MIN_PER_CLASS = 50, 10
RATING_BANDS = [(750, 'Low', 'Recommend approval'),
                (600, 'Medium', 'Recommend approval with standard checks'),
                (450, 'High', 'Refer: approve only with extra security or a smaller amount'),
                (0, 'Very High', 'Recommend decline or a smaller loan')]
SCORECARD = [   # factor, maximum points, what earns the points
    ('Affordability (all instalments / net income)', 250, '20% or less: 250 · up to 30%: 200 · up to 40%: 140 · up to 50%: 70 · above 50%: 0'),
    ('Repayment history with ELAND', 200, 'Always on time: 200 · up to 7 days late: 170 · up to 15: 130 · up to 30: 80 · worse: 30 · new client: 120 · in arrears now: 0-40'),
    ('Employment status', 150, 'Permanent: 150 · Contract: 90 · Intern: 40'),
    ('Other open loans', 100, 'None: 100 · one: 60 · two: 30 · three or more: 0'),
    ('KYC documents (4 required)', 100, '25 per verified document, 12 per uploaded but unverified'),
    ('Age', 80, '25-55: 80 · 21-24 or 56-60: 50 · 18-20 or 61-65: 25 · other: 10'),
    ('Loan term', 70, 'Up to 6 months: 70 · up to 12: 60 · up to 24: 40 · longer: 20'),
    ('Currency match (salary vs loan)', 50, 'Same currency: 50 · different currency: 20'),
]


def employment_level(status):
    return {'Permanent': 2, 'Contract': 1, 'Intern': 0}.get(status or '', -1)


def instalment_of(loan):
    """Monthly instalment of an open loan."""
    if loan.term_months:
        return d(calculate_repayment(amount_financed(loan), loan.interest_rate or 0, loan.term_months)[0])
    return Decimal('0')


def repayment_history(customer, exclude_id=None, as_of=None):
    """Worst lateness (days) on the customer's previous and current loans."""
    as_of = as_of or date.today()
    prior = [l for l in customer.loans if l.id != exclude_id and l.disbursement_date]
    worst, in_arrears_now = 0, 0
    for l in prior:
        for r in rows_of(l):
            due = due_day(r)
            if instalment_due(r) <= 0 and r.actual_payment_date:
                late = (as_day(r.actual_payment_date) - due).days
            elif due < as_of and instalment_due(r) > 0:
                late = (as_of - due).days
                if l.status in ACTIVE_STATUSES:
                    in_arrears_now = max(in_arrears_now, late)
            else:
                continue
            worst = max(worst, late)
    return prior, worst, in_arrears_now


def score_application(customer, product, amount, term_months, interest_rate, currency, exclude_id=None):
    """Score an application. Returns a dict with score, rating, reasons, flags and model features."""
    today = date.today()
    factors, flags = [], []

    # 1. Affordability across all open loans, in USD equivalent
    open_loans = [l for l in customer.loans if l.id != exclude_id and l.status in ('reviewed', 'approved') + ACTIVE_STATUSES]
    fee_rate = d(product.admin_fee_rate) / 100 if product else ADMIN_FEE_RATE
    new_instalment = d(calculate_repayment(d(amount) * (1 + fee_rate), interest_rate, term_months)[0]) if amount and term_months else Decimal('0')
    new_usd = to_usd(new_instalment, currency)
    existing_usd = sum(((to_usd(instalment_of(l), l.currency) or Decimal('0')) for l in open_loans), Decimal('0'))
    income = d(customer.net_salary) + d(customer.other_income)
    income_usd = to_usd(income, customer.salary_currency or 'USD') if income else None
    dti = None
    if not income:
        points, reason = 0, 'No net salary recorded, so affordability cannot be shown'
        flags.append('No income recorded')
    elif income_usd is None or new_usd is None:
        points, reason = 0, 'No exchange rate entered, so income and instalments in different currencies cannot be compared'
    else:
        dti = float((existing_usd + new_usd) / income_usd)
        points = 250 if dti <= 0.20 else 200 if dti <= 0.30 else 140 if dti <= 0.40 else 70 if dti <= 0.50 else 0
        reason = f"Instalments would take {dti * 100:.1f}% of net income" + (
            f" (including {len(open_loans)} existing loan(s))" if open_loans else '')
        if dti > 0.60:
            flags.append(f"Instalments above 60% of income ({dti * 100:.0f}%)")
        share = float(new_usd / income_usd)
        if product and product.max_salary_share and share * 100 > float(product.max_salary_share):
            flags.append(f"New instalment is {share * 100:.0f}% of income, above this product's {product.max_salary_share}% limit")
    factors.append(('Affordability', points, 250, reason))

    # 2. Repayment history
    prior, worst, arrears_now = repayment_history(customer, exclude_id)
    if arrears_now:
        points = 0 if arrears_now > DEFAULT_DAYS else 40
        reason = f"Currently {arrears_now} days in arrears on another loan"
        flags.append(f'In arrears now ({arrears_now} days)')
    elif not prior:
        points, reason = 120, 'New client: no repayment history with ELAND yet'
    else:
        points = 200 if worst <= 0 else 170 if worst <= 7 else 130 if worst <= 15 else 80 if worst <= 30 else 30
        reason = (f"{len(prior)} previous loan(s), always paid on time" if worst <= 0
                  else f"{len(prior)} previous loan(s), worst payment {worst} days late")
    factors.append(('Repayment history', points, 200, reason))

    # 3. Employment
    level = employment_level(customer.employment_status)
    points = {2: 150, 1: 90, 0: 40}.get(level, 0)
    factors.append(('Employment status', points, 150,
                    f"{customer.employment_status} employee" if level >= 0 else 'Employment status not recorded'))

    # 4. Other open loans
    n_open = len([l for l in open_loans if l.status in ACTIVE_STATUSES + ('approved',)])
    points = 100 if n_open == 0 else 60 if n_open == 1 else 30 if n_open == 2 else 0
    factors.append(('Other open loans', points, 100, 'No other open loans' if n_open == 0 else f'{n_open} other open loan(s)'))

    # 5. KYC documents
    required = ['Client photo', 'Client holding ID', 'National ID - front', 'Payslip']
    docs = [x for x in customer.documents if x.status != 'rejected']
    verified = sum(1 for t in required if any(x.document_type == t and x.status == 'verified' for x in docs))
    uploaded = sum(1 for t in required if any(x.document_type == t for x in docs)) - verified
    points = min(100, verified * 25 + uploaded * 12)
    factors.append(('KYC documents', points, 100, f"{verified} of 4 required documents verified" + (f", {uploaded} awaiting verification" if uploaded else '')))

    # 6. Age
    age = None
    if customer.date_of_birth:
        dob = customer.date_of_birth
        age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
        points = 80 if 25 <= age <= 55 else 50 if (21 <= age <= 24 or 56 <= age <= 60) else 25 if (18 <= age <= 20 or 61 <= age <= 65) else 10
        reason = f'Aged {age}'
    else:
        points, reason = 30, 'Date of birth not recorded'
    factors.append(('Age', points, 80, reason))

    # 7. Term
    points = 70 if term_months <= 6 else 60 if term_months <= 12 else 40 if term_months <= 24 else 20
    factors.append(('Loan term', points, 70, f'{term_months} months'))

    # 8. Currency match
    mismatch = (customer.salary_currency or 'USD') != currency
    factors.append(('Currency match', 20 if mismatch else 50, 50,
                    f"Paid in {customer.salary_currency or 'USD'}, borrowing in {currency}: exposed to exchange rate movements"
                    if mismatch else f'Paid and borrowing in {currency}'))

    if not customer.declaration_accepted:
        flags.append('Declaration not accepted')

    score = int(sum(f[1] for f in factors))
    rating, recommendation = next((r, t) for low, r, t in RATING_BANDS if score >= low)
    amount_usd = to_usd(amount, currency)
    features = {
        'dti': round(dti, 4) if dti is not None else 1.0, 'employment_level': level, 'open_loans': n_open,
        'prior_loans': len(prior), 'max_days_late': worst, 'documents_verified': verified, 'age': age or 0,
        'term_months': term_months, 'amount_usd': float(amount_usd) if amount_usd is not None else float(amount),
        'currency_mismatch': 1 if mismatch else 0, 'interest_rate': float(interest_rate),
    }
    probability = model_probability(features)
    if probability is not None and probability >= 0.5:
        flags.append(f"Model predicts a {probability * 100:.0f}% chance of default")
    return {
        'score': score, 'max_score': 1000, 'rating': rating, 'recommendation': recommendation,
        'factors': [{'factor': f, 'points': p, 'max': m, 'reason': r} for f, p, m, r in factors],
        'flags': flags, 'default_probability': probability, 'features': features,
        'monthly_instalment': float(new_instalment), 'currency': currency,
    }


# ---------------- machine learning ----------------

_model_cache = {}


def load_model():
    if not os.path.exists(MODEL_FILE):
        return None
    stamp = os.path.getmtime(MODEL_FILE)
    if _model_cache.get('stamp') != stamp:
        try:
            import joblib
            _model_cache.update({'stamp': stamp, 'bundle': joblib.load(MODEL_FILE)})
        except Exception:
            return None
    return _model_cache.get('bundle')


def model_probability(features):
    bundle = load_model()
    if not bundle:
        return None
    try:
        row = [[features[f] for f in bundle['features']]]
        return round(float(bundle['model'].predict_proba(row)[0][1]), 4)
    except Exception:
        return None


def loan_outcome(loan, as_of=None):
    """1 = went bad (an instalment more than the default period late), 0 = good, None = too early to tell."""
    as_of = as_of or date.today()
    limit = loan.default_days or DEFAULT_DAYS
    rows = rows_of(loan)
    if not rows:
        return None
    bad = False
    for r in rows:
        due = due_day(r)
        if instalment_due(r) <= 0 and r.actual_payment_date:
            bad |= (as_day(r.actual_payment_date) - due).days > limit
        elif (as_of - due).days > limit:
            bad = True
    if bad or loan.status == 'defaulted':
        return 1
    if loan.status == 'completed':
        return 0
    matured = sum(1 for r in rows if due_day(r) <= as_of)
    return 0 if matured >= 3 else None


def system_training_rows():
    rows = []
    for loan in Loan.query.filter(Loan.disbursement_date.isnot(None)).all():
        outcome = loan_outcome(loan)
        if outcome is None:
            continue
        stored = json.loads(loan.score_details).get('features') if loan.score_details else None
        if not stored:
            stored = score_application(loan.customer, loan.product, loan.amount, loan.term_months,
                                       loan.interest_rate or 0, loan.currency or 'USD', exclude_id=loan.id)['features']
        rows.append({**stored, 'defaulted': outcome})
    return rows


def csv_training_rows(uploaded):
    """Historical loans from a CSV/Excel file with the model's feature columns and a 'defaulted' column."""
    table = read_staff_file(uploaded)
    header = [str(h).strip().lower() for h in table[0]]
    aliases = {'employment_status': 'employment_level', 'salary_currency_matches': 'currency_mismatch'}
    header = [aliases.get(h, h) for h in header]
    needed = ML_FEATURES + ['defaulted']
    missing = [c for c in needed if c not in header]
    if missing:
        raise ValueError(f"Missing column(s): {', '.join(missing)}. Download the template to see the layout.")
    yes = {'1', 'yes', 'y', 'true', 'default', 'defaulted', 'bad'}
    rows = []
    for n, raw in enumerate(table[1:], start=2):
        if not any(str(c).strip() for c in raw):
            continue
        rec = dict(zip(header, raw))
        try:
            item = {}
            for f in ML_FEATURES:
                v = str(rec.get(f, '')).strip()
                if f == 'employment_level' and not v.lstrip('-').isdigit():
                    item[f] = employment_level(v.title())
                elif f == 'currency_mismatch' and not v.isdigit():
                    item[f] = 0 if v.lower() in yes else 1          # column in the template asks "salary currency matches?"
                else:
                    item[f] = float(v or 0)
            item['defaulted'] = 1 if str(rec.get('defaulted', '')).strip().lower() in yes else 0
            rows.append(item)
        except ValueError:
            raise ValueError(f'Row {n}: every feature must be a number (or Permanent/Contract/Intern, Yes/No)')
    return rows


def train_models(rows, source):
    try:
        import numpy as np
        import joblib
        from sklearn.linear_model import LogisticRegression
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.pipeline import make_pipeline
        from sklearn.preprocessing import StandardScaler
        from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
        from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix
    except ImportError:
        raise ValueError('The machine learning libraries are not installed on the server. In the backend folder run: '
                         'python -m pip install scikit-learn')
    bad = sum(r['defaulted'] for r in rows)
    good = len(rows) - bad
    if len(rows) < ML_MIN_ROWS or bad < ML_MIN_PER_CLASS or good < ML_MIN_PER_CLASS:
        raise ValueError(f"Not enough loan outcomes to train a reliable model: {len(rows)} loans ({bad} defaulted, {good} repaid). "
                         f"At least {ML_MIN_ROWS} loans with {ML_MIN_PER_CLASS} or more of each outcome are needed. "
                         f"Until then the scorecard is used on its own.")
    X = np.array([[r[f] for f in ML_FEATURES] for r in rows], dtype=float)
    y = np.array([r['defaulted'] for r in rows])
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.30, random_state=42, stratify=y)
    candidates = {
        'Logistic regression': make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight='balanced')),
        'Random forest': RandomForestClassifier(n_estimators=300, min_samples_leaf=3, class_weight='balanced', random_state=42),
    }
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    results = {}
    for name, model in candidates.items():
        cv = cross_val_score(model, X_train, y_train, cv=folds, scoring='roc_auc')
        model.fit(X_train, y_train)
        prob = model.predict_proba(X_test)[:, 1]
        pred = (prob >= 0.5).astype(int)
        tn, fp, fn, tp = confusion_matrix(y_test, pred, labels=[0, 1]).ravel()
        if name == 'Random forest':
            importance = model.feature_importances_
        else:
            importance = np.abs(model[-1].coef_[0])
            importance = importance / importance.sum() if importance.sum() else importance
        results[name] = {
            'accuracy': round(accuracy_score(y_test, pred), 4), 'precision': round(precision_score(y_test, pred, zero_division=0), 4),
            'recall': round(recall_score(y_test, pred, zero_division=0), 4), 'f1': round(f1_score(y_test, pred, zero_division=0), 4),
            'auc': round(roc_auc_score(y_test, prob), 4), 'cv_auc_mean': round(float(cv.mean()), 4), 'cv_auc_std': round(float(cv.std()), 4),
            'confusion': {'true_negative': int(tn), 'false_positive': int(fp), 'false_negative': int(fn), 'true_positive': int(tp)},
            'importance': sorted([{'feature': f, 'weight': round(float(w), 4)} for f, w in zip(ML_FEATURES, importance)],
                                 key=lambda x: -x['weight']),
            '_model': model,
        }
    chosen = max(results, key=lambda n: results[n]['auc'])
    os.makedirs(os.path.dirname(MODEL_FILE), exist_ok=True)
    joblib.dump({'model': results[chosen]['_model'], 'features': ML_FEATURES, 'name': chosen}, MODEL_FILE)
    _model_cache.clear()
    meta = {'trained_at': datetime.now().isoformat(timespec='minutes'), 'trained_by': current_name(), 'source': source,
            'rows': len(rows), 'defaulted': bad, 'repaid': good, 'train_rows': len(y_train), 'test_rows': len(y_test),
            'chosen': chosen, 'models': {n: {k: v for k, v in r.items() if k != '_model'} for n, r in results.items()}}
    set_setting('credit_model', json.dumps(meta))
    audit('scoring.train', 'credit_model', chosen, f"Trained on {len(rows)} loans from {source}; test AUC {results[chosen]['auc']}")
    db.session.commit()
    return meta


def save_score(loan, result):
    loan.credit_score = result['score']
    loan.risk_rating = result['rating']
    loan.score_recommendation = result['recommendation']
    loan.default_probability = Decimal(str(result['default_probability'])) if result['default_probability'] is not None else None
    loan.score_details = json.dumps({k: result[k] for k in ('factors', 'flags', 'features', 'monthly_instalment', 'currency')})
    loan.scored_at = datetime.utcnow()


def loan_score_view(loan):
    details = json.loads(loan.score_details) if loan.score_details else {}
    return {'credit_score': loan.credit_score, 'risk_rating': loan.risk_rating, 'score_recommendation': loan.score_recommendation,
            'default_probability': float(loan.default_probability) if loan.default_probability is not None else None,
            'score_factors': details.get('factors', []), 'score_flags': details.get('flags', []),
            'scored_at': loan.scored_at.isoformat() if loan.scored_at else None}


@app.route('/api/v2/credit-score/preview', methods=['POST'])
def credit_score_preview():
    """Score an application before it is submitted (nothing is saved)."""
    data = request.get_json() or {}
    customer, blocked = customer_for_action(data.get('customer_id'))
    if blocked:
        return blocked
    product = db.session.get(LoanProduct, data.get('product_id') or '')
    try:
        amount = d(data.get('amount'))
        term = int(data.get('term_months') or 0)
        rate = d(data.get('interest_rate') if data.get('interest_rate') not in (None, '') else (product.interest_rate if product else 0))
    except (InvalidOperation, ValueError):
        return jsonify({'error': 'Amount, term and rate must be numbers'}), 400
    currency = normalise_currency(data.get('currency'), 'USD')
    if amount <= 0 or term <= 0:
        return jsonify({'error': 'Enter the amount and term to see the score'}), 400
    result = score_application(customer, product, amount, term, rate, currency)
    result.pop('features', None)
    return jsonify(result), 200


@app.route('/api/v2/credit-score/loans/<loan_id>/rescore', methods=['POST'])
def rescore_loan(loan_id):
    loan = find_loan(loan_id)
    if not loan:
        return jsonify({'error': 'Loan not found'}), 404
    if loan.status not in ('submitted', 'reviewed', 'approved'):
        return jsonify({'error': 'Only loans that have not been disbursed can be re-scored'}), 400
    old = loan.credit_score
    result = score_application(loan.customer, loan.product, loan.amount, loan.term_months, loan.interest_rate or 0,
                               loan.currency or 'USD', exclude_id=loan.id)
    save_score(loan, result)
    audit('scoring.rescore', 'loan', loan.id, f"Score {old} -> {result['score']} ({result['rating']})")
    db.session.commit()
    return jsonify(loan_score_view(loan)), 200


@app.route('/api/v2/credit-score/model', methods=['GET'])
def credit_model_status():
    try:
        import sklearn  # noqa: F401
        ml_available = True
    except ImportError:
        ml_available = False
    meta = get_setting('credit_model') if os.path.exists(MODEL_FILE) else None   # no file = no model in use
    labelled = system_training_rows()
    return jsonify({
        'scorecard': [{'factor': f, 'max': m, 'rule': r} for f, m, r in SCORECARD],
        'bands': [{'from': low, 'rating': r, 'recommendation': t} for low, r, t in RATING_BANDS],
        'ml_available': ml_available, 'model': json.loads(meta) if meta else None, 'features': ML_FEATURES,
        'system_outcomes': {'loans': len(labelled), 'defaulted': sum(r['defaulted'] for r in labelled)},
        'requirements': {'min_rows': ML_MIN_ROWS, 'min_per_class': ML_MIN_PER_CLASS},
    }), 200


@app.route('/api/v2/credit-score/model/train', methods=['POST'])
def train_credit_model():
    try:
        if request.files.get('file'):
            rows, source = csv_training_rows(request.files['file']), f"uploaded file {request.files['file'].filename}"
        else:
            rows, source = system_training_rows(), 'ELAND loan history in the system'
        meta = train_models(rows, source)
        return jsonify({'model': meta}), 201
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400


@app.route('/api/v2/credit-score/validation', methods=['GET'])
def credit_score_validation():
    """How well the ratings separate good and bad loans, using real outcomes."""
    bands = {r: {'rating': r, 'loans': 0, 'defaulted': 0} for _, r, _ in RATING_BANDS}
    for loan in scoped_loans(Loan.query).filter(Loan.risk_rating.isnot(None), Loan.disbursement_date.isnot(None)).all():
        outcome = loan_outcome(loan)
        if outcome is None or loan.risk_rating not in bands:
            continue
        bands[loan.risk_rating]['loans'] += 1
        bands[loan.risk_rating]['defaulted'] += outcome
    rows = []
    for b in bands.values():
        b['default_rate'] = round(b['defaulted'] / b['loans'] * 100, 1) if b['loans'] else None
        rows.append(b)
    low, very_high = bands['Low']['default_rate'], bands['Very High']['default_rate']
    ratio = round(very_high / low, 2) if low and very_high is not None else None
    return jsonify({'bands': rows, 'very_high_vs_low': ratio, 'loans_with_outcomes': sum(b['loans'] for b in rows)}), 200


# ============================================================================
# STATISTICS ENDPOINT
# ============================================================================

@app.route('/api/v5/analytics/database-stats', methods=['GET'])
def database_stats():
    """Get database statistics."""
    try:
        with app.app_context():
            customers_count = db.session.query(Customer).count()
            loans_count = db.session.query(Loan).count()
            payments_count = db.session.query(Payment).filter(Payment.status == 'completed').count()
            credit_scores_count = db.session.query(CreditScore).count()
            
            # Portfolio calculations
            total_portfolio = db.session.query(db.func.sum(Loan.amount)).scalar() or 0
            outstanding = db.session.query(db.func.sum(Loan.outstanding_balance)).filter(Loan.status == 'active').scalar() or 0
            
            active_loans = db.session.query(Loan).filter(Loan.status == 'active').count()
            total_collected = db.session.query(db.func.sum(Payment.amount)) \
                .filter(Payment.status == 'completed').scalar() or 0

            return jsonify({
                # Flat fields read by the Dashboard page
                'total_customers': customers_count,
                'total_loans': loans_count,
                'active_loans': active_loans,
                'total_payments': payments_count,
                'total_portfolio_value': float(total_portfolio),
                'total_collected': float(total_collected),
                'outstanding_balance': float(outstanding),
                # Grouped fields (kept for anything else that uses them)
                'summary': {
                    'total_customers': customers_count,
                    'total_loans': loans_count,
                    'total_payments': payments_count,
                    'total_credit_scores': credit_scores_count
                },
                'portfolio': {
                    'total_value': float(total_portfolio),
                    'outstanding_balance': float(outstanding)
                },
                'timestamp': datetime.utcnow().isoformat()
            }), 200
    
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# ============================================================================
# DASHBOARD
# ============================================================================

PAR_BUCKETS = [
    ('current', 'Current', 0, 0),
    ('1_30', '1-30 days', 1, 30),
    ('31_60', '31-60 days', 31, 60),
    ('61_90', '61-90 days', 61, 90),
    ('90_plus', 'Over 90 days', 91, 10 ** 6),
]


def month_start(day, months_back=0):
    month_index = day.year * 12 + day.month - 1 - months_back
    return date(month_index // 12, month_index % 12 + 1, 1)


@app.route('/api/v5/analytics/dashboard-stats', methods=['GET'])
def dashboard_stats():
    """Live figures for the dashboard."""
    try:
        today = date.today()
        this_month = month_start(today)

        branch_id = scope() or request.args.get('branch_id') or None
        currency = currency_param()
        loan_query = scoped_loans(Loan.query, branch_id).filter(Loan.currency == currency)
        customer_query = scoped_customers(Customer.query, branch_id)
        payment_query = scoped_payments(Payment.query, branch_id).filter(Payment.currency == currency)

        all_loans = loan_query.all()
        book = [l for l in all_loans if l.status in ACTIVE_STATUSES]
        for loan in book:
            accrue_penalties(loan, today)
        db.session.commit()

        customers = customer_query.all()
        payments = payment_query.filter_by(status='completed').all()

        def paid_on(p):
            return p.payment_date or (p.created_at.date() if p.created_at else None)

        # ---- Portfolio & PAR ageing ----
        positions = {l.id: loan_position(l, today) for l in book if l.payment_schedule}
        total_outstanding = sum((d(l.outstanding_balance) for l in book), Decimal('0'))
        buckets = []
        for key, label, low, high in PAR_BUCKETS:
            members = [l for l in book
                       if low <= positions.get(l.id, {}).get('days_in_arrears', 0) <= high]
            amount = sum((d(l.outstanding_balance) for l in members), Decimal('0'))
            buckets.append({
                'key': key, 'label': label, 'count': len(members), 'amount': float(amount),
                'share': float(amount / total_outstanding * 100) if total_outstanding else 0
            })

        def par(days):
            amount = sum((d(l.outstanding_balance) for l in book
                          if positions.get(l.id, {}).get('days_in_arrears', 0) > days), Decimal('0'))
            return {'amount': float(amount),
                    'ratio': float(amount / total_outstanding * 100) if total_outstanding else 0}

        arrears_total = sum((Decimal(str(p['arrears_amount'])) + Decimal(str(p['penalties_outstanding']))
                             for p in positions.values()), Decimal('0'))
        in_default = [l for l in book if positions.get(l.id, {}).get('in_default')]

        # ---- This month ----
        disbursed_month = [l for l in all_loans if l.disbursement_date and l.disbursement_date.date() >= this_month]
        collected_month = [p for p in payments if paid_on(p) and paid_on(p) >= this_month]
        collected_today = [p for p in payments if paid_on(p) == today]

        due_rows = [r for l in book for r in l.payment_schedule
                    if this_month <= due_day(r) <= today]
        due_amount = sum((d(r.total_payment) for r in due_rows), Decimal('0'))
        due_paid = sum((min(d(r.actual_payment_amount), d(r.total_payment)) for r in due_rows), Decimal('0'))

        # ---- 6-month trend ----
        trend = []
        for back in range(5, -1, -1):
            start = month_start(today, back)
            end = month_start(today, back - 1)
            trend.append({
                'month': start.strftime('%b %Y'),
                'disbursed': float(sum((d(l.amount) for l in all_loans
                                        if l.disbursement_date and start <= l.disbursement_date.date() < end),
                                       Decimal('0'))),
                'collected': float(sum((d(p.amount) for p in payments
                                        if paid_on(p) and start <= paid_on(p) < end), Decimal('0'))),
            })

        # ---- Loan status mix ----
        status_counts = {}
        for l in all_loans:
            status_counts[l.status] = status_counts.get(l.status, 0) + 1

        # ---- Collections by method this month ----
        by_method = {}
        for p in collected_month:
            by_method[p.method] = by_method.get(p.method, Decimal('0')) + d(p.amount)

        # ---- Upcoming instalments (next 7 days) ----
        upcoming = []
        for l in book:
            for r in l.payment_schedule:
                if today <= due_day(r) <= today + timedelta(days=7) and instalment_due(r) > 0:
                    c = l.customer
                    upcoming.append({
                        'loan_id': l.id,
                        'customer_name': f"{c.first_name} {c.last_name}" if c else '',
                        'customer_phone': c.phone if c else '',
                        'due_date': due_day(r).isoformat(),
                        'amount': float(instalment_due(r)),
                        'instalment': r.payment_number
                    })
        upcoming.sort(key=lambda x: x['due_date'])

        # ---- Most overdue ----
        top_arrears = sorted(
            [{'loan_id': l.id,
              'customer_name': f"{l.customer.first_name} {l.customer.last_name}" if l.customer else '',
              'customer_phone': l.customer.phone if l.customer else '',
              **positions[l.id]} for l in book if positions.get(l.id, {}).get('in_arrears')],
            key=lambda x: x['days_in_arrears'], reverse=True)[:5]

        # ---- Recent activity ----
        events = []
        for c in customers:
            if c.created_at:
                events.append((c.created_at, 'customer', f"New customer registered: {c.first_name} {c.last_name}", ''))
        for l in all_loans:
            name = f"{l.customer.first_name} {l.customer.last_name}" if l.customer else l.customer_id
            if l.application_date:
                events.append((l.application_date, 'loan', f"Loan application {l.id}", f"{name} - {fmt_money(l.amount, l.currency)}"))
            if l.reviewed_at:
                events.append((l.reviewed_at, 'approved', f"Loan {l.id} reviewed", f"by {l.reviewed_by or '-'}"))
            if l.approval_date and l.status != 'rejected':
                events.append((l.approval_date, 'approved', f"Loan {l.id} approved", f"by {l.approved_by or '-'}"))
            if l.approval_date and l.status == 'rejected':
                events.append((l.approval_date, 'rejected', f"Loan {l.id} rejected", f"{name} - by {l.rejected_by or '-'}"))
            if l.disbursement_date:
                events.append((l.disbursement_date, 'disbursed', f"Loan {l.id} disbursed",
                               f"{name} - {fmt_money(l.amount, l.currency)} via {l.disbursement_method or '-'}"))
        for p in payments:
            c = p.customer
            events.append((p.created_at, 'payment', f"Payment received {p.receipt_number or ''}",
                           f"{c.first_name} {c.last_name} - {fmt_money(p.received_amount or p.amount, p.received_currency or p.currency)} ({p.method})" if c else ''))
        events = [e for e in events if e[0]]
        events.sort(key=lambda e: e[0], reverse=True)

        # Both currencies together, in USD at today's rate
        rate = rate_on(today)
        combined = {'rate': rate.to_dict() if rate else None, 'by_currency': {}}
        every_loan = scoped_loans(Loan.query, branch_id).filter(Loan.status.in_(ACTIVE_STATUSES)).all()
        month_payments = [p for p in scoped_payments(Payment.query, branch_id).filter_by(status='completed').all()
                          if paid_on(p) and paid_on(p) >= this_month]
        month_disbursed = [l for l in scoped_loans(Loan.query, branch_id).all()
                           if l.disbursement_date and l.disbursement_date.date() >= this_month]
        for cur in CURRENCIES:
            combined['by_currency'][cur] = {
                'outstanding': float(sum((d(l.outstanding_balance) for l in every_loan if (l.currency or 'USD') == cur), Decimal('0'))),
                'collected_month': float(sum((d(p.amount) for p in month_payments if (p.currency or 'USD') == cur), Decimal('0'))),
                'disbursed_month': float(sum((d(l.amount) for l in month_disbursed if (l.currency or 'USD') == cur), Decimal('0'))),
                'active_loans': len([l for l in every_loan if (l.currency or 'USD') == cur]),
            }
        if rate or all(v['outstanding'] == 0 and v['collected_month'] == 0 for c_, v in combined['by_currency'].items() if c_ != 'USD'):
            for key in ('outstanding', 'collected_month', 'disbursed_month'):
                combined[f'{key}_usd'] = round(sum(float(to_usd(v[key], c_) or 0) for c_, v in combined['by_currency'].items()), 2)
        else:
            combined['missing_rate'] = True

        branch = db.session.get(Branch, branch_id) if branch_id else None
        return jsonify({
            'as_of': today.isoformat(),
            'currency': currency,
            'combined': combined,
            'branch': branch.to_dict() if branch else None,
            'customers': {
                'total': len(customers),
                'new_this_month': len([c for c in customers if c.created_at and c.created_at.date() >= this_month])
            },
            'loans': {
                'active': len(book),
                'awaiting_review': status_counts.get('submitted', 0),
                'awaiting_approval': status_counts.get('reviewed', 0),
                'awaiting_disbursement': status_counts.get('approved', 0),
                'completed': status_counts.get('completed', 0),
                'status_counts': status_counts
            },
            'portfolio': {
                'outstanding': float(total_outstanding),
                'arrears_total': float(arrears_total),
                'loans_in_arrears': len([p for p in positions.values() if p['in_arrears']]),
                'loans_in_default': len(in_default),
                'default_days': DEFAULT_DAYS,
                'par': {'par1': par(0), 'par30': par(30), 'par60': par(60), 'par90': par(90)},
                'ageing': buckets
            },
            'this_month': {
                'disbursed_amount': float(sum((d(l.amount) for l in disbursed_month), Decimal('0'))),
                'disbursed_count': len(disbursed_month),
                'collected_amount': float(sum((d(p.amount) for p in collected_month), Decimal('0'))),
                'collected_count': len(collected_month),
                'collected_today': float(sum((d(p.amount) for p in collected_today), Decimal('0'))),
                'due_so_far': float(due_amount),
                'paid_on_due': float(due_paid),
                'collection_rate': float(due_paid / due_amount * 100) if due_amount else None,
                'by_method': [{'method': m, 'amount': float(a)} for m, a in
                              sorted(by_method.items(), key=lambda x: x[1], reverse=True)]
            },
            'trend': trend,
            'upcoming': upcoming[:10],
            'top_arrears': top_arrears,
            'activity': [{'time': e[0].isoformat(), 'type': e[1], 'title': e[2], 'detail': e[3]}
                         for e in events[:10]]
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


# ============================================================================
# ANALYTICS (period reports)
# ============================================================================

def parse_period():
    """Start/end dates from ?start=YYYY-MM-DD&end=YYYY-MM-DD (default: this month)."""
    today = date.today()
    try:
        start = datetime.strptime(request.args.get('start', ''), '%Y-%m-%d').date()
    except ValueError:
        start = today.replace(day=1)
    try:
        end = datetime.strptime(request.args.get('end', ''), '%Y-%m-%d').date()
    except ValueError:
        end = today
    if end < start:
        start, end = end, start
    return start, end


def as_day(value):
    if value is None:
        return None
    return value.date() if isinstance(value, datetime) else value


def pct_of(part, whole):
    return round(float(part) / float(whole) * 100, 1) if whole else None


def bucket(value, edges, labels):
    for edge, label in zip(edges, labels):
        if value <= edge:
            return label
    return labels[-1]


TENURE_EDGES, TENURE_LABELS = [3, 6, 12, 24], ['1-3 months', '4-6 months', '7-12 months', '13-24 months', 'Over 24 months']
SIZE_EDGES, SIZE_LABELS = [500, 1000, 5000, 10000, 50000], [
    'Up to 500', '501 - 1,000', '1,001 - 5,000', '5,001 - 10,000', '10,001 - 50,000', 'Over 50,000']
AGE_EDGES, AGE_LABELS = [25, 35, 45, 55], ['18-25', '26-35', '36-45', '46-55', '56+']


def month_key(day):
    return day.strftime('%Y-%m')


def months_between(start, end):
    keys, cursor = [], start.replace(day=1)
    while cursor <= end:
        keys.append(month_key(cursor))
        cursor = add_months(cursor, 1)
    return keys


@app.route('/api/v5/analytics/report', methods=['GET'])
def analytics_report():
    try:
        start, end = parse_period()
        today = date.today()
        branch_id = scope() or request.args.get('branch_id') or None
        currency = currency_param()

        loans = scoped_loans(Loan.query, branch_id).filter(Loan.currency == currency).all()
        book = [l for l in loans if l.status in ACTIVE_STATUSES]
        for loan in book:
            accrue_penalties(loan, today)
        db.session.commit()
        customers = scoped_customers(Customer.query, branch_id).all()
        payments = [p for p in scoped_payments(Payment.query, branch_id)
                    .filter(Payment.currency == currency).filter_by(status='completed').all()]

        def paid_on(p):
            return p.payment_date or as_day(p.created_at)

        period_payments = [p for p in payments if paid_on(p) and start <= paid_on(p) <= end]
        pay_dicts = [payment_to_dict(p) for p in period_payments]
        positions = {l.id: loan_position(l, today) for l in book if l.payment_schedule}

        def in_period(value):
            day = as_day(value)
            return day is not None and start <= day <= end

        # ---------------- Overview ----------------
        disbursed = [l for l in loans if in_period(l.disbursement_date)]
        applications = [l for l in loans if in_period(l.application_date)]
        interest_income = sum(p['interest_paid'] for p in pay_dicts)
        penalty_income = sum(p['penalty_paid'] for p in pay_dicts)
        principal_collected = sum(p['principal_paid'] for p in pay_dicts)
        admin_fees = float(sum((d(l.fees) for l in disbursed), Decimal('0')))
        outstanding = float(sum((d(l.outstanding_balance) for l in book), Decimal('0')))
        par30_amount = float(sum((d(l.outstanding_balance) for l in book
                                  if positions.get(l.id, {}).get('days_in_arrears', 0) > 30), Decimal('0')))

        reached = lambda statuses: [l for l in applications if l.status in statuses]
        after_review = ('reviewed', 'approved', 'active', 'completed', 'defaulted')
        after_approval = ('approved', 'active', 'completed', 'defaulted')
        after_disbursement = ('active', 'completed', 'defaulted')
        turnaround = [max((as_day(l.disbursement_date) - as_day(l.application_date)).days, 0)
                      for l in disbursed if l.application_date]
        funnel = {
            'applications': len(applications),
            'applied_amount': float(sum((d(l.amount) for l in applications), Decimal('0'))),
            'reviewed': len(reached(after_review)),
            'approved': len(reached(after_approval)),
            'disbursed': len(reached(after_disbursement)),
            'rejected': len(reached(('rejected',))),
            'pending': len(reached(('submitted', 'reviewed', 'approved'))),
            'approval_rate': pct_of(len(reached(after_approval)),
                                    len(reached(after_approval)) + len(reached(('rejected',)))),
            'avg_days_to_disburse': round(sum(turnaround) / len(turnaround), 1) if turnaround else None
        }

        # ---------------- Monthly trend ----------------
        trend = {k: {'month': k, 'disbursed': 0.0, 'collected': 0.0, 'interest_income': 0.0,
                     'applications': 0, 'new_customers': 0} for k in months_between(start, end)}
        for l in disbursed:
            trend[month_key(as_day(l.disbursement_date))]['disbursed'] += float(l.amount)
        for p, pd in zip(period_payments, pay_dicts):
            row = trend[month_key(paid_on(p))]
            row['collected'] += pd['amount']
            row['interest_income'] += pd['interest_paid'] + pd['penalty_paid']
        for l in applications:
            trend[month_key(as_day(l.application_date))]['applications'] += 1
        for c in customers:
            if in_period(c.created_at):
                trend[month_key(as_day(c.created_at))]['new_customers'] += 1
        for row in trend.values():
            row['label'] = datetime.strptime(row['month'], '%Y-%m').strftime('%b %Y')

        # ---------------- Collection efficiency ----------------
        due_rows = [(l, r) for l in loans for r in l.payment_schedule if start <= due_day(r) <= min(end, today)]
        due_total = sum((d(r.total_payment) for _, r in due_rows), Decimal('0'))
        due_paid = sum((min(d(r.actual_payment_amount), d(r.total_payment)) for _, r in due_rows), Decimal('0'))
        on_time = [r for _, r in due_rows if instalment_due(r) <= 0 and r.actual_payment_date
                   and as_day(r.actual_payment_date) <= due_day(r)]

        # ---------------- Branch league table ----------------
        branch_rows = []
        branch_list = Branch.query.filter(Branch.is_all_branches.isnot(True))
        if branch_id:
            branch_list = branch_list.filter(Branch.id == branch_id)
        for b in branch_list.order_by(Branch.name).all():
            b_loans = [l for l in loans if l.customer and l.customer.branch_id == b.id]
            b_book = [l for l in b_loans if l.status in ACTIVE_STATUSES]
            b_out = sum((d(l.outstanding_balance) for l in b_book), Decimal('0'))
            b_par = sum((d(l.outstanding_balance) for l in b_book
                         if positions.get(l.id, {}).get('days_in_arrears', 0) > 30), Decimal('0'))
            b_pay = [pd for p, pd in zip(period_payments, pay_dicts) if p.customer and p.customer.branch_id == b.id]
            b_due = [(l, r) for l, r in due_rows if l.customer and l.customer.branch_id == b.id]
            b_due_total = sum((d(r.total_payment) for _, r in b_due), Decimal('0'))
            b_due_paid = sum((min(d(r.actual_payment_amount), d(r.total_payment)) for _, r in b_due), Decimal('0'))
            b_disb = [l for l in b_loans if in_period(l.disbursement_date)]
            if not (b_loans or any(c.branch_id == b.id for c in customers)):
                continue
            branch_rows.append({
                'branch': b.name, 'code': b.code,
                'customers': len([c for c in customers if c.branch_id == b.id]),
                'disbursed_count': len(b_disb),
                'disbursed': float(sum((d(l.amount) for l in b_disb), Decimal('0'))),
                'collected': round(sum(pd['amount'] for pd in b_pay), 2),
                'interest_income': round(sum(pd['interest_paid'] + pd['penalty_paid'] for pd in b_pay), 2),
                'collection_rate': pct_of(b_due_paid, b_due_total),
                'active_loans': len(b_book),
                'outstanding': float(b_out),
                'arrears': round(sum(positions.get(l.id, {}).get('arrears_amount', 0) for l in b_book), 2),
                'par30': pct_of(b_par, b_out) or 0.0,
                'in_default': len([l for l in b_book if positions.get(l.id, {}).get('in_default')])
            })
        branch_rows.sort(key=lambda r: r['disbursed'], reverse=True)

        # ---------------- Loan officers ----------------
        officers = {}
        for l in loans:
            name = l.applied_by or 'Not recorded'
            o = officers.setdefault(name, {'officer': name, 'applications': 0, 'approved': 0, 'rejected': 0,
                                           'disbursed_count': 0, 'disbursed': 0.0, 'active_loans': 0,
                                           'outstanding': 0.0, 'par30_amount': 0.0, 'in_arrears': 0})
            if in_period(l.application_date):
                o['applications'] += 1
                if l.status in after_approval:
                    o['approved'] += 1
                if l.status == 'rejected':
                    o['rejected'] += 1
            if in_period(l.disbursement_date):
                o['disbursed_count'] += 1
                o['disbursed'] += float(l.amount)
            if l.status in ACTIVE_STATUSES:
                pos = positions.get(l.id, {})
                o['active_loans'] += 1
                o['outstanding'] += float(l.outstanding_balance or 0)
                if pos.get('days_in_arrears', 0) > 30:
                    o['par30_amount'] += float(l.outstanding_balance or 0)
                if pos.get('in_arrears'):
                    o['in_arrears'] += 1
        officer_rows = []
        for o in officers.values():
            if not (o['applications'] or o['active_loans'] or o['disbursed_count']):
                continue
            o['approval_rate'] = pct_of(o['approved'], o['approved'] + o['rejected'])
            o['par30'] = pct_of(o['par30_amount'], o['outstanding']) or 0.0
            officer_rows.append(o)
        officer_rows.sort(key=lambda r: r['disbursed'], reverse=True)

        collectors = {}
        for pd in pay_dicts:
            c = collectors.setdefault(pd['received_by'] or 'Not recorded',
                                      {'staff': pd['received_by'] or 'Not recorded', 'payments': 0, 'amount': 0.0})
            c['payments'] += 1
            c['amount'] += pd['amount']
        collector_rows = sorted(collectors.values(), key=lambda r: r['amount'], reverse=True)

        # ---------------- Portfolio mix (active book) ----------------
        def mix(key_fn):
            groups = {}
            for l in book:
                key = key_fn(l) or 'Not recorded'
                g_ = groups.setdefault(key, {'group': key, 'loans': 0, 'outstanding': 0.0,
                                             'par30_amount': 0.0, 'arrears': 0.0})
                pos = positions.get(l.id, {})
                g_['loans'] += 1
                g_['outstanding'] += float(l.outstanding_balance or 0)
                g_['arrears'] += pos.get('arrears_amount', 0)
                if pos.get('days_in_arrears', 0) > 30:
                    g_['par30_amount'] += float(l.outstanding_balance or 0)
            rows = []
            for g_ in groups.values():
                g_['share'] = pct_of(g_['outstanding'], outstanding) or 0.0
                g_['par30'] = pct_of(g_['par30_amount'], g_['outstanding']) or 0.0
                rows.append(g_)
            return sorted(rows, key=lambda r: r['outstanding'], reverse=True)

        portfolio_mix = {
            'employer': mix(lambda l: l.customer.employment_sector if l.customer else None)[:15],
            'purpose': mix(lambda l: (l.loan_purpose or '').strip().title() or None)[:15],
            'security': mix(lambda l: l.collateral_type),
            'size': sorted(mix(lambda l: bucket(float(l.amount), SIZE_EDGES, SIZE_LABELS)),
                           key=lambda r: SIZE_LABELS.index(r['group']) if r['group'] in SIZE_LABELS else 99),
            'tenure': sorted(mix(lambda l: bucket(l.term_months or 0, TENURE_EDGES, TENURE_LABELS)),
                             key=lambda r: TENURE_LABELS.index(r['group']) if r['group'] in TENURE_LABELS else 99),
            'employment_status': mix(lambda l: l.customer.employment_status if l.customer else None),
        }

        # ---------------- Collections ----------------
        by_method = {}
        for pd in pay_dicts:
            m = by_method.setdefault(pd['method'], {'method': pd['method'], 'payments': 0, 'amount': 0.0})
            m['payments'] += 1
            m['amount'] += pd['amount']
        daily = {}
        for p, pd in zip(period_payments, pay_dicts):
            key = paid_on(p).isoformat()
            daily[key] = daily.get(key, 0.0) + pd['amount']

        # Expected collections: unpaid instalments for the next 6 months
        projection = {}
        overdue_now = Decimal('0')
        for l in book:
            for r in l.payment_schedule:
                owing = instalment_due(r) + penalty_due(r)
                if owing <= 0:
                    continue
                if due_day(r) < today:
                    overdue_now += owing
                    continue
                if due_day(r) >= add_months(today.replace(day=1), 6):
                    continue
                key = month_key(due_day(r))
                row = projection.setdefault(key, {'month': key, 'expected': 0.0, 'instalments': 0})
                row['expected'] += float(owing)
                row['instalments'] += 1
        for row in projection.values():
            row['label'] = datetime.strptime(row['month'], '%Y-%m').strftime('%b %Y')

        # ---------------- Customers ----------------
        def count_by(items, key_fn, order=None):
            counts = {}
            for item in items:
                key = key_fn(item) or 'Not recorded'
                counts[key] = counts.get(key, 0) + 1
            rows = [{'group': k, 'count': v, 'share': pct_of(v, len(items)) or 0.0} for k, v in counts.items()]
            if order:
                rows.sort(key=lambda r: order.index(r['group']) if r['group'] in order else 99)
            else:
                rows.sort(key=lambda r: r['count'], reverse=True)
            return rows

        def age(c):
            if not c.date_of_birth:
                return None
            years = today.year - c.date_of_birth.year - (
                (today.month, today.day) < (c.date_of_birth.month, c.date_of_birth.day))
            return bucket(years, AGE_EDGES, AGE_LABELS)

        borrowers = {l.customer_id for l in book}

        result = {
            'currency': currency,
            'period': {'start': start.isoformat(), 'end': end.isoformat()},
            'branch': db.session.get(Branch, branch_id).to_dict() if branch_id else None,
            'overview': {
                'disbursed_count': len(disbursed),
                'disbursed_amount': float(sum((d(l.amount) for l in disbursed), Decimal('0'))),
                'average_loan': round(float(sum((d(l.amount) for l in disbursed), Decimal('0'))) / len(disbursed), 2) if disbursed else None,
                'collected': round(sum(p['amount'] for p in pay_dicts), 2),
                'payments_count': len(pay_dicts),
                'principal_collected': round(principal_collected, 2),
                'interest_income': round(interest_income, 2),
                'penalty_income': round(penalty_income, 2),
                'admin_fees': round(admin_fees, 2),
                'total_income': round(interest_income + penalty_income + admin_fees, 2),
                'new_customers': len([c for c in customers if in_period(c.created_at)]),
                'loans_completed': len([l for l in loans if in_period(l.completion_date)]),
                'outstanding': round(outstanding, 2),
                'active_loans': len(book),
                'par30': pct_of(par30_amount, outstanding) or 0.0,
                'collection_rate': pct_of(due_paid, due_total),
                'due_in_period': float(due_total),
                'paid_on_due': float(due_paid),
                'on_time_rate': pct_of(len(on_time), len(due_rows)),
                'instalments_due': len(due_rows),
                'instalments_on_time': len(on_time),
            },
            'funnel': funnel,
            'trend': list(trend.values()),
            'branches': branch_rows,
            'officers': officer_rows,
            'collectors': collector_rows,
            'portfolio_mix': portfolio_mix,
            'collections': {
                'by_method': sorted(by_method.values(), key=lambda r: r['amount'], reverse=True),
                'daily': [{'date': k, 'amount': round(v, 2)} for k, v in sorted(daily.items())],
                'projection': sorted(projection.values(), key=lambda r: r['month']),
                'overdue_now': float(overdue_now),
            },
            'customers': {
                'total': len(customers),
                'with_active_loans': len(borrowers),
                'age': count_by(customers, age, AGE_LABELS),
                'employment_status': count_by(customers, lambda c: c.employment_status),
                'city': count_by(customers, lambda c: (c.city or '').strip().title() or None)[:12],
                'new_by_month': [{'label': r['label'], 'count': r['new_customers']} for r in trend.values()],
            }
        }
        return jsonify(round_money(result)), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


def round_money(value):
    """Round every decimal number in a report to 2 places."""
    if isinstance(value, float):
        return round(value, 2)
    if isinstance(value, dict):
        return {k: round_money(v) for k, v in value.items()}
    if isinstance(value, list):
        return [round_money(v) for v in value]
    return value


# ============================================================================
# REPORTS (based on ELAND's Mifos report list)
# ============================================================================

REPORT_PARAMS = {
    'as_of': {'label': 'As at', 'type': 'date'},
    'start': {'label': 'From', 'type': 'date'},
    'end': {'label': 'To', 'type': 'date'},
    'branch': {'label': 'Branch', 'type': 'branch'},
    'currency': {'label': 'Currency', 'type': 'select', 'options': ['ALL', 'USD', 'ZiG']},
    'book_currency': {'label': 'Currency', 'type': 'select', 'options': ['CONSOLIDATED', 'USD', 'ZiG']},
    'product': {'label': 'Product', 'type': 'product'},
    'group_by': {'label': 'Show', 'type': 'select'},
    'account': {'label': 'Account', 'type': 'account'},
    'aging_unit': {'label': 'Arrears in', 'type': 'select', 'options': ['months', 'weeks']},
}

REPORTS = [
    # key, category, title, description, params, group_by options
    ('client_listing', 'Clients', 'Client Listing', 'All registered clients with contact and employment details.', ['start', 'end', 'branch'], None),
    ('active_loan_clients', 'Clients', 'Active Loan Clients', 'Clients who currently have an active loan.', ['branch', 'currency', 'product'], None),
    ('client_loans_listing', 'Clients', 'Client Loans Listing', 'Every client with all their loans.', ['branch', 'currency', 'product'], None),
    ('prospective_clients', 'Clients', 'Prospective / Dormant Clients', 'Registered clients who have no open loan (never borrowed, or finished repaying).', ['branch'], None),
    ('birthdays', 'Clients', 'Happy Birthday', 'Clients with birthdays between two dates.', ['start', 'end', 'branch'], None),

    ('loans_pending_approval', 'Loans', 'Loans Pending Approval', 'Applications awaiting review or approval.', ['branch', 'currency', 'product'], None),
    ('loans_awaiting_disbursal', 'Loans', 'Loans Awaiting Disbursal', 'Approved loans not yet paid out.', ['branch', 'currency', 'product', 'group_by'], ['detail', 'branch', 'product', 'month']),
    ('disbursal_report', 'Loans', 'Disbursal Report', 'Loans paid out between two dates.', ['start', 'end', 'branch', 'currency', 'product'], None),
    ('active_loans', 'Loans', 'Active Loans', 'Loans currently being repaid.', ['branch', 'currency', 'product', 'group_by'], ['detail', 'branch', 'product', 'disbursal_month']),
    ('balance_outstanding', 'Loans', 'Balance Outstanding', 'What each active loan still owes: principal, interest and penalties.', ['branch', 'currency', 'product', 'group_by'], ['detail', 'branch', 'product']),
    ('loans_last_instalment', 'Loans', 'Active Loans in Last Instalment', 'Active loans with only the final instalment left.', ['branch', 'currency', 'product'], None),
    ('loans_past_maturity', 'Loans', 'Active Loans Passed Final Maturity', 'Loans still owing after their final instalment date.', ['branch', 'currency', 'product'], None),
    ('loans_fully_repaid', 'Loans', 'Loans Fully Repaid (Obligation Met)', 'Loans closed between two dates.', ['start', 'end', 'branch', 'currency', 'product'], None),
    ('expected_payments', 'Loans', 'Expected Payments by Date', 'Instalments falling due between two dates.', ['start', 'end', 'branch', 'currency', 'product'], None),
    ('expected_cash_flow', 'Loans', 'Branch Expected Cash Flow', 'Instalments still to be collected, by month and branch.', ['start', 'end', 'branch', 'currency'], None),

    ('loans_in_arrears', 'Arrears & PAR', 'Loans in Arrears / Payments Due', 'Overdue loans with the amount due now.', ['branch', 'currency', 'product'], None),
    ('aging_detail', 'Arrears & PAR', 'Aging Detail', 'Each overdue loan with its age bucket.', ['branch', 'currency', 'product', 'aging_unit'], None),
    ('aging_summary', 'Arrears & PAR', 'Aging Summary', 'Overdue balances by age bucket and branch.', ['branch', 'currency', 'product', 'aging_unit'], None),
    ('portfolio_at_risk', 'Arrears & PAR', 'Portfolio at Risk', 'PAR 1 / 30 / 60 / 90 by branch or product.', ['branch', 'currency', 'product', 'group_by'], ['branch', 'product']),

    ('collection_report', 'Collections & Cash', 'Collection Report', 'Loan payments received between two dates.', ['start', 'end', 'branch', 'currency', 'product'], None),
    ('collections_summary', 'Collections & Cash', 'Collections Summary', 'Payments received, summarised.', ['start', 'end', 'branch', 'currency', 'group_by'], ['branch', 'method', 'day', 'staff', 'product']),
    ('daily_teller_cash', 'Collections & Cash', 'Daily Teller Cash Report', 'Cash received and paid out per staff member and currency.', ['start', 'end', 'branch'], None),
    ('disbursement_vault', 'Collections & Cash', 'Disbursement Vault', 'Loan pay-outs by method and currency.', ['start', 'end', 'branch', 'currency'], None),

    ('funds_disbursed', 'Funds', 'Funds Disbursed Between Dates', 'Money lent out, summarised.', ['start', 'end', 'branch', 'currency', 'group_by'], ['branch', 'product', 'currency', 'month']),

    ('trial_balance', 'Accounting', 'Trial Balance', 'Balance of every account at a date.', ['as_of', 'book_currency'], None),
    ('income_statement', 'Accounting', 'Income Statement', 'Income and expenses between two dates.', ['start', 'end', 'book_currency'], None),
    ('balance_sheet', 'Accounting', 'Balance Sheet', 'Assets, liabilities and equity at a date.', ['as_of', 'book_currency'], None),
    ('general_ledger', 'Accounting', 'General Ledger Report', 'Every posting between two dates, by account.', ['start', 'end', 'account', 'book_currency'], None),
    ('cash_book', 'Accounting', 'Cash Book', 'Money in and out of each cash, bank and mobile money account.', ['start', 'end', 'account', 'book_currency'], None),
]
REPORT_INDEX = {r[0]: r for r in REPORTS}
ACCOUNTING_REPORTS = {k for k, cat, *_ in REPORTS if cat == 'Accounting'}
GROUP_LABELS = {'detail': 'Detail', 'branch': 'Summary by branch', 'product': 'Summary by product', 'month': 'Summary by month',
                'disbursal_month': 'Summary by disbursal month', 'method': 'By payment method', 'day': 'By day',
                'staff': 'By staff member', 'currency': 'By currency'}


def can_view_accounting(user):
    return user_scope(user) is None or user.role in ('Administrator', 'Operations Manager', 'Finance Officer')


@app.route('/api/reports', methods=['GET'])
def report_catalog():
    allowed = can_view_accounting(g.user)
    reports = []
    for key, category, title, description, params, groups in REPORTS:
        if category == 'Accounting' and not allowed:
            continue
        spec = []
        for p in params:
            item = {'name': p, **REPORT_PARAMS[p]}
            if p == 'group_by':
                item['options'] = [{'value': o, 'label': GROUP_LABELS[o]} for o in groups]
            spec.append(item)
        reports.append({'key': key, 'category': category, 'title': title, 'description': description, 'params': spec})
    categories = []
    for r in reports:
        if r['category'] not in categories:
            categories.append(r['category'])
    return jsonify({'reports': reports, 'categories': categories}), 200


# ---------------- helpers ----------------

class ReportParams:
    def __init__(self, args):
        today = date.today()
        self.start = parse_date(args.get('start')) or today.replace(day=1)
        self.end = parse_date(args.get('end')) or today
        self.as_of = parse_date(args.get('as_of')) or today
        self.branch_id = scope() or args.get('branch') or None
        cur = args.get('currency') or 'ALL'
        self.currency = None if cur == 'ALL' else normalise_currency(cur)
        self.book_currency = args.get('book_currency') or 'CONSOLIDATED'
        self.product_id = args.get('product') or None
        self.group_by = args.get('group_by') or 'detail'
        self.account = args.get('account') or None
        self.aging_unit = args.get('aging_unit') or 'months'


def report_loans(p, statuses=None):
    q = scoped_loans(Loan.query, p.branch_id)
    if statuses:
        q = q.filter(Loan.status.in_(statuses))
    if p.currency:
        q = q.filter(Loan.currency == p.currency)
    if p.product_id:
        q = q.filter(Loan.product_id == p.product_id)
    return q.all()


def cname(c):
    return f"{c.first_name} {c.last_name}" if c else ''


def loan_row(l, extra=None):
    c = l.customer
    row = {
        'loan_id': l.id, 'client': cname(c), 'national_id': c.national_id if c else '',
        'phone': c.phone if c else '', 'branch': c.branch.name if c and c.branch else '',
        'product': l.product.name if l.product else '', 'currency': l.currency or 'USD',
        'amount': float(l.amount or 0), 'rate': float(l.interest_rate or 0), 'term': l.term_months,
        'status': l.status, 'officer': l.applied_by or '',
    }
    row.update(extra or {})
    return row


def outstanding_parts(l):
    rows = rows_of(l)
    principal = sum((principal_remaining(r) for r in rows), Decimal('0'))
    interest = sum((interest_remaining(r) for r in rows if due_day(r) <= date.today()), Decimal('0'))
    penalty = sum((penalty_due(r) for r in rows), Decimal('0'))
    return float(principal), float(interest), float(penalty)


def summarise(rows, key_fn, money_keys, count_label='loans'):
    """Group rows by (key, currency), counting and totalling money columns."""
    groups = {}
    for r in rows:
        k = (key_fn(r), r.get('currency', ''))
        g_ = groups.setdefault(k, {'group': k[0], 'currency': k[1], count_label: 0, **{m: 0.0 for m in money_keys}})
        g_[count_label] += 1
        for m in money_keys:
            g_[m] += r.get(m) or 0
    return sorted(groups.values(), key=lambda x: (str(x['group']), x['currency']))


def col(key, label, kind='text'):
    return {'key': key, 'label': label, 'type': kind}


def result(title, columns, rows, subtitle='', notes=None, styled=False):
    totals = {}
    for c_ in columns:
        if c_['type'] != 'money':
            continue
        for r in rows:
            if styled and r.get('_style') in ('header', 'total', 'subtotal'):
                continue
            cur = r.get('currency') or r.get('_currency') or 'USD'
            v = r.get(c_['key'])
            if isinstance(v, (int, float)):
                totals.setdefault(c_['key'], {}).setdefault(cur, 0.0)
                totals[c_['key']][cur] += v
    return {'title': title, 'subtitle': subtitle, 'columns': columns, 'rows': rows,
            'totals': {} if styled else {k: {c: round(v, 2) for c, v in t.items()} for k, t in totals.items()},
            'notes': notes or [], 'row_count': len([r for r in rows if not r.get('_style')])}


LOAN_COLS = [col('loan_id', 'Loan'), col('client', 'Client'), col('branch', 'Branch'), col('product', 'Product'),
             col('currency', 'Ccy')]


# ---------------- accounting balances ----------------

def gl_balances(upto=None, since=None):
    """Net debit balance per (account, currency), with USD equivalent at posting rates."""
    q = db.session.query(JournalLine.account_code, JournalLine.currency,
                         db.func.sum(JournalLine.debit), db.func.sum(JournalLine.credit),
                         db.func.sum(JournalLine.debit_usd), db.func.sum(JournalLine.credit_usd)) \
        .join(Journal, JournalLine.journal_id == Journal.id)
    if upto:
        q = q.filter(Journal.entry_date <= upto)
    if since:
        q = q.filter(Journal.entry_date >= since)
    if scope():
        q = q.filter(Journal.branch_id == scope())
    out = {}
    for code, cur, dr, cr, dr_usd, cr_usd in q.group_by(JournalLine.account_code, JournalLine.currency).all():
        out[(code, cur)] = {'net': d(dr) - d(cr), 'net_usd_hist': d(dr_usd) - d(cr_usd) if dr_usd is not None else None}
    return out


def book_amount(entry, cur, account_type, mode, closing_rate):
    """Net debit amount of one balance in the chosen book currency."""
    if mode in ('USD', 'ZiG'):
        return entry['net'] if cur == mode else None
    if cur == 'USD':
        return entry['net']
    # ZiG in the consolidated (USD) books
    if account_type in ('ASSET', 'LIABILITY', 'EQUITY'):
        return q2(entry['net'] / closing_rate) if closing_rate else None
    if entry['net_usd_hist'] is not None:
        return entry['net_usd_hist']
    return q2(entry['net'] / closing_rate) if closing_rate else None


def account_totals(balances, mode, closing_rate):
    accounts = {a.code: a for a in GLAccount.query.all()}
    totals, missing_rate = {}, False
    for (code, cur), entry in balances.items():
        a = accounts.get(code)
        if not a:
            continue
        amount = book_amount(entry, cur, a.account_type, mode, closing_rate)
        if amount is None:
            if mode == 'CONSOLIDATED' and cur == 'ZiG' and entry['net']:
                missing_rate = True
            continue
        totals[code] = totals.get(code, Decimal('0')) + amount
    return accounts, totals, missing_rate


def book_label(mode):
    return {'CONSOLIDATED': 'Consolidated in USD (ZiG converted)', 'USD': 'USD books only', 'ZiG': 'ZiG books only'}.get(mode, mode)


def statement_rows(accounts, amounts, types, sign):
    """Rows for a statement: level-2 headings with their accounts and subtotals. sign=+1 debit-normal, -1 credit-normal."""
    rows, section_total = [], Decimal('0')
    def top_group(code):
        a = accounts[code]
        chain = [a]
        while a.parent_code and a.parent_code in accounts:
            a = accounts[a.parent_code]
            chain.append(a)
        return chain[-2] if len(chain) >= 2 else chain[-1]
    groups = {}
    for code, amount in amounts.items():
        a = accounts[code]
        if a.account_type not in types or a.is_header or amount == 0:
            continue
        groups.setdefault(top_group(code).code, []).append((code, amount * sign))
    for gcode in sorted(groups):
        rows.append({'_style': 'header', 'code': gcode, 'name': accounts[gcode].name})
        sub = Decimal('0')
        for code, amount in sorted(groups[gcode]):
            rows.append({'code': code, 'name': accounts[code].name, 'amount': float(amount), '_indent': 1})
            sub += amount
        rows.append({'_style': 'subtotal', 'name': f'Total {accounts[gcode].name.title()}', 'amount': float(sub)})
        section_total += sub
    return rows, section_total


def fx_plug(totals):
    """In consolidated books the translated balances no longer net to zero: the difference is unrealised FX."""
    return -sum(totals.values(), Decimal('0'))


# ---------------- report runner ----------------

@app.route('/api/reports/<key>', methods=['GET'])
def run_report(key):
    spec = REPORT_INDEX.get(key)
    if not spec:
        return jsonify({'error': 'Report not found'}), 404
    if key in ACCOUNTING_REPORTS and not can_view_accounting(g.user):
        return jsonify({'error': 'Accounting reports are for head office and finance staff'}), 403
    try:
        p = ReportParams(request.args)
        today = date.today()
        if key not in ACCOUNTING_REPORTS:
            for l in report_loans(p, ACTIVE_STATUSES):
                accrue_penalties(l)
            db.session.commit()
        out = build_report(key, p, today)
        branch = db.session.get(Branch, p.branch_id) if p.branch_id else None
        out.update({'key': key, 'category': spec[1], 'generated_at': datetime.now().isoformat(timespec='minutes'),
                    'generated_by': g.user.full_name, 'branch': branch.name if branch else 'All branches'})
        audit('report.run', 'report', key, f"{spec[2]} ({out.get('subtitle', '')})")
        db.session.commit()
        return jsonify(round_money(out)), 200
    except ValueError as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


def period_text(p):
    return f"{p.start.strftime('%d/%m/%Y')} to {p.end.strftime('%d/%m/%Y')}"


def build_report(key, p, today):
    title = REPORT_INDEX[key][2]
    ccy = p.currency or 'All currencies'

    # ================= CLIENTS =================
    if key in ('client_listing', 'birthdays', 'prospective_clients', 'active_loan_clients', 'client_loans_listing'):
        customers = scoped_customers(Customer.query, p.branch_id).order_by(Customer.last_name, Customer.first_name).all()

        if key == 'client_listing':
            rows = [{'client_id': c.id, 'client': cname(c), 'national_id': c.national_id, 'phone': c.phone,
                     'branch': c.branch.name if c.branch else '', 'employer': c.employment_sector or '',
                     'employment': c.employment_status or '', 'registered': as_day(c.created_at).isoformat() if c.created_at else '',
                     'status': c.status} for c in customers
                    if c.created_at and p.start <= as_day(c.created_at) <= p.end]
            cols = [col('client_id', 'Client ID'), col('client', 'Name'), col('national_id', 'National ID'), col('phone', 'Phone'),
                    col('branch', 'Branch'), col('employer', 'Employer'), col('employment', 'Employment'),
                    col('registered', 'Registered', 'date'), col('status', 'Status')]
            return result(title, cols, rows, f"Registered {period_text(p)}")

        if key == 'birthdays':
            def next_birthday(dob):
                for year in (p.start.year, p.start.year + 1):
                    try:
                        day = dob.replace(year=year)
                    except ValueError:
                        day = date(year, 3, 1)
                    if p.start <= day <= p.end:
                        return day
                return None
            rows = []
            for c in customers:
                if c.date_of_birth and (b := next_birthday(c.date_of_birth)):
                    rows.append({'birthday': b.isoformat(), 'client': cname(c), 'age': b.year - c.date_of_birth.year,
                                 'phone': c.phone, 'branch': c.branch.name if c.branch else ''})
            rows.sort(key=lambda r: r['birthday'])
            return result(title, [col('birthday', 'Birthday', 'date'), col('client', 'Client'), col('age', 'Turns', 'number'),
                                  col('phone', 'Phone'), col('branch', 'Branch')], rows, period_text(p))

        open_statuses = ('submitted', 'reviewed', 'approved') + ACTIVE_STATUSES
        if key == 'prospective_clients':
            rows = []
            for c in customers:
                if any(l.status in open_statuses for l in c.loans):
                    continue
                done = [l for l in c.loans if l.status == 'completed']
                last = max((as_day(l.completion_date) for l in done if l.completion_date), default=None)
                rows.append({'client': cname(c), 'phone': c.phone, 'branch': c.branch.name if c.branch else '',
                             'employer': c.employment_sector or '', 'registered': as_day(c.created_at).isoformat() if c.created_at else '',
                             'type': 'Repeat client (previous loan repaid)' if done else 'Never borrowed',
                             'last_repaid': last.isoformat() if last else ''})
            return result(title, [col('client', 'Client'), col('phone', 'Phone'), col('branch', 'Branch'), col('employer', 'Employer'),
                                  col('registered', 'Registered', 'date'), col('type', 'Type'), col('last_repaid', 'Last Loan Repaid', 'date')],
                          rows, 'Clients with no open loan', ['Useful for follow-up and repeat lending.'])

        loans = report_loans(p)
        if key == 'active_loan_clients':
            by_client = {}
            for l in loans:
                if l.status not in ACTIVE_STATUSES:
                    continue
                k = (l.customer_id, l.currency)
                r = by_client.setdefault(k, {'client': cname(l.customer), 'phone': l.customer.phone,
                                             'branch': l.customer.branch.name if l.customer.branch else '',
                                             'employer': l.customer.employment_sector or '', 'currency': l.currency,
                                             'loans': 0, 'outstanding': 0.0})
                r['loans'] += 1
                r['outstanding'] += float(l.outstanding_balance or 0)
            rows = sorted(by_client.values(), key=lambda r: r['client'])
            return result(title, [col('client', 'Client'), col('phone', 'Phone'), col('branch', 'Branch'), col('employer', 'Employer'),
                                  col('currency', 'Ccy'), col('loans', 'Active Loans', 'number'), col('outstanding', 'Outstanding', 'money')],
                          rows, ccy)

        rows = [loan_row(l, {'applied': as_day(l.application_date).isoformat() if l.application_date else '',
                             'outstanding': float(l.outstanding_balance or 0)}) for l in loans]
        rows.sort(key=lambda r: (r['client'], r['applied']))
        return result(title, [col('client', 'Client'), col('national_id', 'National ID'), col('branch', 'Branch'), col('loan_id', 'Loan'),
                              col('product', 'Product'), col('currency', 'Ccy'), col('applied', 'Applied', 'date'),
                              col('amount', 'Amount', 'money'), col('status', 'Status'), col('outstanding', 'Outstanding', 'money')],
                      rows, ccy)

    # ================= LOANS =================
    if key == 'loans_pending_approval':
        rows = [loan_row(l, {'applied': as_day(l.application_date).isoformat() if l.application_date else '',
                             'stage': 'Awaiting review' if l.status == 'submitted' else f'Reviewed by {l.reviewed_by}, awaiting approval',
                             'days_waiting': (today - as_day(l.application_date)).days if l.application_date else None})
                for l in report_loans(p, ('submitted', 'reviewed'))]
        return result(title, LOAN_COLS + [col('applied', 'Applied', 'date'), col('amount', 'Amount', 'money'), col('term', 'Months', 'number'),
                                          col('stage', 'Stage'), col('days_waiting', 'Days Waiting', 'number'), col('officer', 'Captured By')],
                      rows, ccy)

    if key == 'loans_awaiting_disbursal':
        rows = [loan_row(l, {'approved': as_day(l.approval_date).isoformat() if l.approval_date else '', 'approved_by': l.approved_by or '',
                             'month': as_day(l.approval_date).strftime('%Y-%m') if l.approval_date else ''})
                for l in report_loans(p, ('approved',))]
        if p.group_by == 'detail':
            return result(title, LOAN_COLS + [col('amount', 'Amount', 'money'), col('approved', 'Approved', 'date'),
                                              col('approved_by', 'Approved By')], rows, ccy)
        field = {'branch': 'branch', 'product': 'product', 'month': 'month'}[p.group_by]
        return result(title, [col('group', GROUP_LABELS[p.group_by].replace('Summary by ', '').title()), col('currency', 'Ccy'),
                              col('loans', 'Loans', 'number'), col('amount', 'Amount', 'money')],
                      summarise(rows, lambda r: r[field], ['amount']), f"{ccy} · {GROUP_LABELS[p.group_by]}")

    if key == 'disbursal_report':
        rows = []
        for l in report_loans(p):
            day = as_day(l.disbursement_date)
            if day and p.start <= day <= p.end:
                rows.append(loan_row(l, {'disbursed': day.isoformat(), 'fee': float(l.fees or 0),
                                         'financed': float(d(l.amount) + d(l.fees)), 'method': l.disbursement_method or '',
                                         'reference': l.disbursement_reference or '', 'disbursed_by': l.disbursed_by or ''}))
        rows.sort(key=lambda r: r['disbursed'])
        return result(title, LOAN_COLS + [col('disbursed', 'Disbursed', 'date'), col('amount', 'Amount Paid Out', 'money'),
                                          col('fee', 'Admin Fee', 'money'), col('financed', 'Amount Financed', 'money'),
                                          col('rate', 'Rate %', 'percent'), col('term', 'Months', 'number'), col('method', 'Method'),
                                          col('reference', 'Reference'), col('disbursed_by', 'Disbursed By')],
                      rows, f"{period_text(p)} · {ccy}")

    if key in ('active_loans', 'balance_outstanding', 'loans_last_instalment', 'loans_past_maturity'):
        rows = []
        for l in report_loans(p, ACTIVE_STATUSES):
            prin, intr, pen = outstanding_parts(l)
            position = loan_position(l)
            unpaid = [r for r in rows_of(l) if instalment_due(r) > 0]
            extra = {'disbursed': as_day(l.disbursement_date).isoformat() if l.disbursement_date else '',
                     'maturity': as_day(l.maturity_date).isoformat() if l.maturity_date else '',
                     'disbursal_month': as_day(l.disbursement_date).strftime('%Y-%m') if l.disbursement_date else '',
                     'principal': prin, 'interest': intr, 'penalty': pen, 'outstanding': float(l.outstanding_balance or 0),
                     'days_in_arrears': position['days_in_arrears'], 'arrears': position['arrears_amount'],
                     'instalments_left': len(unpaid), 'next_due': position['next_instalment_date'] or '',
                     'next_amount': position['next_instalment_amount']}
            if key == 'loans_last_instalment' and len(unpaid) != 1:
                continue
            if key == 'loans_past_maturity' and not (l.maturity_date and as_day(l.maturity_date) < today):
                continue
            if key == 'loans_past_maturity':
                extra['days_past_maturity'] = (today - as_day(l.maturity_date)).days
            rows.append(loan_row(l, extra))
        rows.sort(key=lambda r: (r['branch'], r['client']))
        if key in ('active_loans', 'balance_outstanding') and p.group_by != 'detail':
            field = {'branch': 'branch', 'product': 'product', 'disbursal_month': 'disbursal_month'}[p.group_by]
            keys = ['amount', 'principal', 'interest', 'penalty', 'outstanding', 'arrears']
            return result(title, [col('group', GROUP_LABELS[p.group_by].replace('Summary by ', '').title()), col('currency', 'Ccy'),
                                  col('loans', 'Loans', 'number'), col('amount', 'Disbursed', 'money'), col('principal', 'Principal Due', 'money'),
                                  col('interest', 'Interest Due', 'money'), col('penalty', 'Penalties', 'money'),
                                  col('outstanding', 'Total Outstanding', 'money'), col('arrears', 'In Arrears', 'money')],
                          summarise(rows, lambda r: r[field], keys), f"{ccy} · {GROUP_LABELS[p.group_by]}")
        if key == 'active_loans':
            cols = LOAN_COLS + [col('disbursed', 'Disbursed', 'date'), col('amount', 'Amount', 'money'), col('rate', 'Rate %', 'percent'),
                                col('term', 'Months', 'number'), col('maturity', 'Maturity', 'date'), col('outstanding', 'Outstanding', 'money'),
                                col('days_in_arrears', 'Days Late', 'number'), col('officer', 'Officer')]
        elif key == 'balance_outstanding':
            cols = LOAN_COLS + [col('principal', 'Principal', 'money'), col('interest', 'Interest Due', 'money'),
                                col('penalty', 'Penalties', 'money'), col('outstanding', 'Total Outstanding', 'money'),
                                col('arrears', 'In Arrears', 'money'), col('days_in_arrears', 'Days Late', 'number')]
        elif key == 'loans_last_instalment':
            cols = LOAN_COLS + [col('phone', 'Phone'), col('next_due', 'Final Instalment Due', 'date'),
                                col('next_amount', 'Final Instalment', 'money'), col('outstanding', 'Outstanding', 'money')]
        else:
            cols = LOAN_COLS + [col('phone', 'Phone'), col('maturity', 'Final Instalment Date', 'date'),
                                col('days_past_maturity', 'Days Past', 'number'), col('outstanding', 'Outstanding', 'money')]
        return result(title, cols, rows, ccy)

    if key == 'loans_fully_repaid':
        rows = []
        for l in report_loans(p, ('completed',)):
            day = as_day(l.completion_date)
            if day and p.start <= day <= p.end:
                paid = sum((d(x.amount) for x in l.payments if x.status == 'completed'), Decimal('0'))
                rows.append(loan_row(l, {'disbursed': as_day(l.disbursement_date).isoformat() if l.disbursement_date else '',
                                         'closed': day.isoformat(), 'total_paid': float(paid),
                                         'early': 'Yes' if l.maturity_date and day < as_day(l.maturity_date) else ''}))
        return result(title, LOAN_COLS + [col('phone', 'Phone'), col('disbursed', 'Disbursed', 'date'), col('closed', 'Repaid On', 'date'),
                                          col('amount', 'Amount', 'money'), col('total_paid', 'Total Paid', 'money'), col('early', 'Settled Early')],
                      rows, f"{period_text(p)} · {ccy}", ['Clients here are good candidates for a repeat loan.'])

    if key in ('expected_payments', 'expected_cash_flow'):
        items = []
        for l in report_loans(p, ACTIVE_STATUSES):
            for r in rows_of(l):
                if p.start <= due_day(r) <= p.end and instalment_due(r) > 0:
                    items.append(loan_row(l, {'due': due_day(r).isoformat(), 'instalment': r.payment_number,
                                              'due_amount': float(instalment_due(r) + penalty_due(r)),
                                              'principal': float(principal_remaining(r)), 'interest': float(interest_remaining(r)),
                                              'month': due_day(r).strftime('%Y-%m'), 'overdue': 'Yes' if due_day(r) < today else ''}))
        if key == 'expected_payments':
            items.sort(key=lambda r: (r['due'], r['client']))
            return result(title, [col('due', 'Due', 'date'), col('client', 'Client'), col('phone', 'Phone'), col('loan_id', 'Loan'),
                                  col('branch', 'Branch'), col('currency', 'Ccy'), col('instalment', '#', 'number'),
                                  col('principal', 'Principal', 'money'), col('interest', 'Interest', 'money'),
                                  col('due_amount', 'Amount Due', 'money'), col('overdue', 'Overdue')],
                          items, f"{period_text(p)} · {ccy}")
        rows = summarise(items, lambda r: (r['month'], r['branch']), ['principal', 'interest', 'due_amount'], 'instalments')
        for r in rows:
            r['month'], r['branch'] = r.pop('group')
        return result(title, [col('month', 'Month'), col('branch', 'Branch'), col('currency', 'Ccy'), col('instalments', 'Instalments', 'number'),
                              col('principal', 'Principal', 'money'), col('interest', 'Interest', 'money'), col('due_amount', 'Expected', 'money')],
                      rows, f"{period_text(p)} · {ccy}")

    # ================= ARREARS & PAR =================
    if key in ('loans_in_arrears', 'aging_detail', 'aging_summary', 'portfolio_at_risk'):
        loans = report_loans(p, ACTIVE_STATUSES)
        week = p.aging_unit == 'weeks'
        buckets = ([('1-4 weeks', 1, 28), ('5-8 weeks', 29, 56), ('9-12 weeks', 57, 84), ('13-26 weeks', 85, 182), ('Over 26 weeks', 183, 10 ** 6)]
                   if week else [('Under 1 month', 1, 30), ('1-2 months', 31, 60), ('2-3 months', 61, 90), ('3-6 months', 91, 180),
                                 ('6-12 months', 181, 365), ('Over 12 months', 366, 10 ** 6)])
        def bucket_of(days):
            return next((b for b, lo, hi in buckets if lo <= days <= hi), '')
        rows = []
        for l in loans:
            pos = loan_position(l)
            rows.append(loan_row(l, {**pos, 'outstanding': float(l.outstanding_balance or 0),
                                     'due_now': pos['arrears_amount'] + pos['penalties_outstanding'],
                                     'bucket': bucket_of(pos['days_in_arrears']) if pos['in_arrears'] else 'Current',
                                     'default': 'Yes' if pos['in_default'] else '',
                                     'employer': l.customer.employment_sector or '' if l.customer else ''}))
        late = sorted([r for r in rows if r['in_arrears']], key=lambda r: -r['days_in_arrears'])
        if key == 'loans_in_arrears':
            return result(title, LOAN_COLS + [col('phone', 'Phone'), col('employer', 'Employer'), col('days_in_arrears', 'Days Late', 'number'),
                                              col('arrears_amount', 'Arrears', 'money'), col('penalties_outstanding', 'Penalties', 'money'),
                                              col('due_now', 'Due Now', 'money'), col('outstanding', 'Outstanding', 'money'),
                                              col('default', 'In Default')], late, ccy)
        if key == 'aging_detail':
            return result(title, LOAN_COLS + [col('phone', 'Phone'), col('days_in_arrears', 'Days Late', 'number'), col('bucket', 'Age'),
                                              col('arrears_amount', 'Arrears', 'money'), col('outstanding', 'Outstanding', 'money')],
                          late, f"{ccy} · arrears in {p.aging_unit}")
        if key == 'aging_summary':
            order = ['Current'] + [b[0] for b in buckets]
            out = summarise(rows, lambda r: (r['branch'], r['bucket']), ['arrears_amount', 'outstanding'])
            for r in out:
                r['branch'], r['bucket'] = r.pop('group')
            out.sort(key=lambda r: (r['branch'], r['currency'], order.index(r['bucket'])))
            return result(title, [col('branch', 'Branch'), col('bucket', 'Age'), col('currency', 'Ccy'), col('loans', 'Loans', 'number'),
                                  col('arrears_amount', 'Arrears', 'money'), col('outstanding', 'Outstanding (at risk)', 'money')],
                          out, f"{ccy} · arrears in {p.aging_unit}")
        field = 'branch' if p.group_by in ('detail', 'branch') else 'product'
        out = {}
        for r in rows:
            k = (r[field], r['currency'])
            o = out.setdefault(k, {'group': k[0], 'currency': k[1], 'loans': 0, 'outstanding': 0.0,
                                   'par1': 0.0, 'par30': 0.0, 'par60': 0.0, 'par90': 0.0})
            o['loans'] += 1
            o['outstanding'] += r['outstanding']
            for days, name in ((0, 'par1'), (30, 'par30'), (60, 'par60'), (90, 'par90')):
                if r['days_in_arrears'] > days:
                    o[name] += r['outstanding']
        final = []
        for o in sorted(out.values(), key=lambda x: (x['group'], x['currency'])):
            for name in ('par1', 'par30', 'par60', 'par90'):
                o[f'{name}_pct'] = round(o[name] / o['outstanding'] * 100, 2) if o['outstanding'] else 0
            final.append(o)
        return result(title, [col('group', field.title()), col('currency', 'Ccy'), col('loans', 'Loans', 'number'),
                              col('outstanding', 'Portfolio', 'money'), col('par1', 'PAR 1', 'money'), col('par1_pct', 'PAR 1 %', 'percent'),
                              col('par30', 'PAR 30', 'money'), col('par30_pct', 'PAR 30 %', 'percent'),
                              col('par60', 'PAR 60', 'money'), col('par60_pct', 'PAR 60 %', 'percent'),
                              col('par90', 'PAR 90', 'money'), col('par90_pct', 'PAR 90 %', 'percent')],
                      final, f"{ccy} · as at {today.strftime('%d/%m/%Y')}",
                      ['PAR x = outstanding balance of loans with an instalment more than x days late.'])

    # ================= COLLECTIONS & CASH =================
    if key in ('collection_report', 'collections_summary', 'daily_teller_cash'):
        q = scoped_payments(Payment.query, p.branch_id).filter(Payment.status == 'completed')
        if p.currency and key != 'daily_teller_cash':
            q = q.filter(Payment.currency == p.currency)
        pays = []
        for pay in q.all():
            day = pay.payment_date or as_day(pay.created_at)
            if not (p.start <= day <= p.end):
                continue
            if p.product_id and (not pay.loan or pay.loan.product_id != p.product_id):
                continue
            pd = payment_to_dict(pay)
            c = pay.customer
            pays.append({'date': day.isoformat(), 'receipt': pay.receipt_number, 'client': cname(c), 'loan_id': pay.loan_id,
                         'branch': c.branch.name if c and c.branch else '', 'product': pay.loan.product.name if pay.loan and pay.loan.product else '',
                         'method': pay.method, 'reference': pay.reference or '', 'staff': pay.received_by or '',
                         'received': pd['received_amount'], 'received_currency': pd['received_currency'],
                         'currency': pd['currency'], 'amount': pd['amount'], 'principal': pd['principal_paid'],
                         'interest': pd['interest_paid'], 'penalty': pd['penalty_paid']})
        pays.sort(key=lambda r: (r['date'], r['receipt'] or ''))
        if key == 'collection_report':
            return result(title, [col('date', 'Date', 'date'), col('receipt', 'Receipt'), col('client', 'Client'), col('loan_id', 'Loan'),
                                  col('branch', 'Branch'), col('method', 'Method'), col('reference', 'Reference'), col('currency', 'Loan Ccy'),
                                  col('amount', 'Amount', 'money'), col('principal', 'Principal', 'money'), col('interest', 'Interest', 'money'),
                                  col('penalty', 'Penalty', 'money'), col('staff', 'Received By')],
                          pays, f"{period_text(p)} · {ccy}",
                          ['Amounts are in the loan currency. Payments made in the other currency were converted at the day\'s rate.'])
        if key == 'collections_summary':
            field = {'branch': 'branch', 'method': 'method', 'day': 'date', 'staff': 'staff', 'product': 'product'}.get(p.group_by, 'branch')
            return result(title, [col('group', GROUP_LABELS.get(p.group_by, 'Branch').replace('By ', '').replace('Summary by ', '').title()),
                                  col('currency', 'Ccy'), col('payments', 'Payments', 'number'), col('amount', 'Collected', 'money'),
                                  col('principal', 'Principal', 'money'), col('interest', 'Interest', 'money'), col('penalty', 'Penalty', 'money')],
                          summarise(pays, lambda r: r[field], ['amount', 'principal', 'interest', 'penalty'], 'payments'),
                          f"{period_text(p)} · {ccy} · {GROUP_LABELS.get(p.group_by, '')}")
        # Daily teller cash: cash actually handed over, in the currency handed over
        cash_in = {}
        for r in pays:
            if r['method'] != 'Cash':
                continue
            k = (r['date'], r['staff'], r['received_currency'])
            o = cash_in.setdefault(k, {'date': k[0], 'staff': k[1], 'currency': k[2], 'receipts': 0, 'cash_in': 0.0, 'cash_out': 0.0})
            o['receipts'] += 1
            o['cash_in'] += r['received']
        for l in report_loans(p):
            day = as_day(l.disbursement_date)
            if day and p.start <= day <= p.end and l.disbursement_method == 'Cash':
                k = (day.isoformat(), l.disbursed_by or '', l.currency)
                o = cash_in.setdefault(k, {'date': k[0], 'staff': k[1], 'currency': k[2], 'receipts': 0, 'cash_in': 0.0, 'cash_out': 0.0})
                o['cash_out'] += float(l.amount)
        rows = sorted(cash_in.values(), key=lambda r: (r['date'], r['staff'], r['currency']))
        for r in rows:
            r['net'] = r['cash_in'] - r['cash_out']
        return result(title, [col('date', 'Date', 'date'), col('staff', 'Staff Member'), col('currency', 'Ccy'),
                              col('receipts', 'Cash Receipts', 'number'), col('cash_in', 'Cash In', 'money'),
                              col('cash_out', 'Cash Paid Out', 'money'), col('net', 'Net Cash', 'money')],
                      rows, period_text(p), ['Cash only, in the currency physically handed over. Use it to balance each till at day end.'])

    if key in ('disbursement_vault', 'funds_disbursed'):
        rows = []
        for l in report_loans(p):
            day = as_day(l.disbursement_date)
            if day and p.start <= day <= p.end:
                rows.append(loan_row(l, {'method': l.disbursement_method or '', 'month': day.strftime('%Y-%m'),
                                         'fee': float(l.fees or 0)}))
        if key == 'disbursement_vault':
            return result(title, [col('group', 'Method'), col('currency', 'Ccy'), col('loans', 'Loans', 'number'), col('amount', 'Paid Out', 'money')],
                          summarise(rows, lambda r: r['method'], ['amount']), f"{period_text(p)} · {ccy}")
        field = {'branch': 'branch', 'product': 'product', 'currency': 'currency', 'month': 'month'}.get(p.group_by, 'branch')
        return result(title, [col('group', field.title()), col('currency', 'Ccy'), col('loans', 'Loans', 'number'),
                              col('amount', 'Disbursed', 'money'), col('fee', 'Admin Fees', 'money')],
                      summarise(rows, lambda r: r[field], ['amount', 'fee']), f"{period_text(p)} · {ccy}")

    # ================= ACCOUNTING =================
    mode = p.book_currency
    rate_row = rate_on(p.as_of if key in ('trial_balance', 'balance_sheet') else p.end)
    closing = d(rate_row.zig_per_usd) if rate_row else None
    rate_note = (f"ZiG converted at {closing} per USD ({rate_row.rate_date.strftime('%d/%m/%Y')}) for balance-sheet accounts; "
                 f"income and expenses at the rate on each transaction date." if mode == 'CONSOLIDATED' and closing else '')
    display_ccy = 'USD' if mode == 'CONSOLIDATED' else mode

    if key == 'trial_balance':
        accounts, totals, missing = account_totals(gl_balances(upto=p.as_of), mode, closing)
        rows = []
        for code in sorted(totals):
            v = totals[code]
            if v == 0:
                continue
            a = accounts[code]
            rows.append({'code': code, 'name': a.name, 'type': a.account_type.title(), 'currency': display_ccy,
                         'debit': float(v) if v > 0 else 0.0, 'credit': float(-v) if v < 0 else 0.0})
        if mode == 'CONSOLIDATED':
            plug = fx_plug(totals)
            if plug:
                rows.append({'code': '', 'name': 'Unrealised FX on translating ZiG balances', 'type': 'Income' if plug < 0 else 'Expense',
                             'currency': 'USD', 'debit': float(plug) if plug > 0 else 0.0, 'credit': float(-plug) if plug < 0 else 0.0})
        notes = [rate_note] if rate_note else []
        if missing:
            notes.append('Some ZiG balances could not be converted because no exchange rate was entered.')
        return result(title, [col('code', 'Code'), col('name', 'Account'), col('type', 'Type'), col('debit', 'Debit', 'money'),
                              col('credit', 'Credit', 'money')], rows, f"As at {p.as_of.strftime('%d/%m/%Y')} · {book_label(mode)}", notes)

    if key == 'income_statement':
        accounts, totals, _ = account_totals(gl_balances(upto=p.end, since=p.start), mode, closing)
        inc_rows, income = statement_rows(accounts, totals, ('INCOME',), -1)
        exp_rows, expense = statement_rows(accounts, totals, ('EXPENSE',), 1)
        rows = [{'_style': 'section', 'name': 'INCOME'}] + inc_rows + [{'_style': 'total', 'name': 'TOTAL INCOME', 'amount': float(income)}]
        rows += [{'_style': 'section', 'name': 'EXPENSES'}] + exp_rows + [{'_style': 'total', 'name': 'TOTAL EXPENSES', 'amount': float(expense)}]
        profit = income - expense
        if mode == 'CONSOLIDATED':
            accounts_all, bs_totals, _ = account_totals(gl_balances(upto=p.end), mode, closing)
            start_totals = account_totals(gl_balances(upto=p.start - timedelta(days=1)), mode, rate_on(p.start - timedelta(days=1)).zig_per_usd
                                          if rate_on(p.start - timedelta(days=1)) else closing)[1]
            fx = -(fx_plug(bs_totals) - fx_plug(start_totals))
            if fx:
                rows.append({'code': '', 'name': 'Unrealised FX on translating ZiG balances', 'amount': float(fx), '_indent': 1})
                profit += fx
        rows.append({'_style': 'grand', 'name': 'NET PROFIT / (LOSS)', 'amount': float(profit)})
        for r in rows:
            r['_currency'] = display_ccy
        return result(title, [col('code', 'Code'), col('name', 'Account'), col('amount', display_ccy, 'money')], rows,
                      f"{period_text(p)} · {book_label(mode)}", [rate_note] if rate_note else [], styled=True)

    if key == 'balance_sheet':
        accounts, totals, _ = account_totals(gl_balances(upto=p.as_of), mode, closing)
        asset_rows, assets = statement_rows(accounts, totals, ('ASSET',), 1)
        liab_rows, liabilities = statement_rows(accounts, totals, ('LIABILITY',), -1)
        eq_rows, equity = statement_rows(accounts, totals, ('EQUITY',), -1)
        pnl = -sum((v for c_, v in totals.items() if accounts[c_].account_type in ('INCOME', 'EXPENSE')), Decimal('0'))
        if mode == 'CONSOLIDATED':
            pnl += -fx_plug(totals)          # translation difference on ZiG balances, shown in profit
        rows = [{'_style': 'section', 'name': 'ASSETS'}] + asset_rows + [{'_style': 'total', 'name': 'TOTAL ASSETS', 'amount': float(assets)}]
        rows += [{'_style': 'section', 'name': 'LIABILITIES'}] + liab_rows + [{'_style': 'total', 'name': 'TOTAL LIABILITIES', 'amount': float(liabilities)}]
        rows += [{'_style': 'section', 'name': 'EQUITY'}] + eq_rows
        rows.append({'code': '', 'name': 'Profit / (loss) to date (not yet closed to retained earnings)', 'amount': float(pnl), '_indent': 1})
        rows.append({'_style': 'total', 'name': 'TOTAL EQUITY', 'amount': float(equity + pnl)})
        rows.append({'_style': 'grand', 'name': 'TOTAL LIABILITIES AND EQUITY', 'amount': float(liabilities + equity + pnl)})
        for r in rows:
            r['_currency'] = display_ccy
        diff = assets - (liabilities + equity + pnl)
        notes = [rate_note] if rate_note else []
        if abs(diff) > Decimal('0.01'):
            notes.append(f'Out of balance by {display_ccy} {diff:,.2f}: check that opening balances have been loaded.')
        return result(title, [col('code', 'Code'), col('name', 'Account'), col('amount', display_ccy, 'money')], rows,
                      f"As at {p.as_of.strftime('%d/%m/%Y')} · {book_label(mode)}", notes, styled=True)

    if key in ('general_ledger', 'cash_book'):
        accounts = {a.code: a for a in GLAccount.query.all()}
        codes = [p.account] if p.account else None
        if key == 'cash_book' and not codes:
            codes = [c_ for c_, a in accounts.items() if not a.is_header and c_.startswith('11')]
        if key == 'general_ledger' and not codes:
            codes = sorted({l.account_code for l in JournalLine.query.join(Journal, JournalLine.journal_id == Journal.id)
                            .filter(Journal.entry_date >= p.start, Journal.entry_date <= p.end).all()})
        rows = []
        for code in sorted(codes):
            a = accounts.get(code)
            if not a:
                continue
            debit_normal = a.account_type in ('ASSET', 'EXPENSE')
            for cur in CURRENCIES:
                if mode in ('USD', 'ZiG') and cur != mode:
                    continue
                q = db.session.query(JournalLine, Journal).join(Journal, JournalLine.journal_id == Journal.id) \
                    .filter(JournalLine.account_code == code, JournalLine.currency == cur)
                if scope():
                    q = q.filter(Journal.branch_id == scope())
                opening = sum((d(l.debit) - d(l.credit) for l, j in q.filter(Journal.entry_date < p.start).all()), Decimal('0'))
                lines = q.filter(Journal.entry_date >= p.start, Journal.entry_date <= p.end) \
                    .order_by(Journal.entry_date, Journal.number, JournalLine.line_no).all()
                if not lines and opening == 0:
                    continue
                sign = 1 if debit_normal else -1
                running = opening
                rows.append({'_style': 'header', 'name': f"{code} {a.name}", 'currency': cur, '_currency': cur})
                rows.append({'name': 'Opening balance', 'balance': float(opening * sign), '_currency': cur, '_indent': 1, 'currency': cur})
                tdr = tcr = Decimal('0')
                for l, j in lines:
                    running += d(l.debit) - d(l.credit)
                    tdr += d(l.debit)
                    tcr += d(l.credit)
                    rows.append({'date': j.entry_date.isoformat(), 'journal': j.number, 'name': l.description or j.description,
                                 'reference': j.reference or '', 'currency': cur, 'debit': float(l.debit or 0), 'credit': float(l.credit or 0),
                                 'balance': float(running * sign), '_currency': cur, '_indent': 1, '_journal_id': j.id})
                rows.append({'_style': 'subtotal', 'name': f"Closing balance {code}", 'currency': cur, 'debit': float(tdr),
                             'credit': float(tcr), 'balance': float(running * sign), '_currency': cur})
        heading = 'Money in = debit, money out = credit.' if key == 'cash_book' else ''
        return result(title, [col('date', 'Date', 'date'), col('journal', 'Journal'), col('name', 'Details'), col('reference', 'Reference'),
                              col('currency', 'Ccy'), col('debit', 'Debit', 'money'), col('credit', 'Credit', 'money'),
                              col('balance', 'Balance', 'money')], rows,
                      f"{period_text(p)} · {'USD and ZiG shown separately' if mode == 'CONSOLIDATED' else mode}",
                      [heading] if heading else [], styled=True)

    raise ValueError('Report not available')


# ============================================================================
# AI-CREDIT: XGBoost PD + SHAP + Isolation Forest + fairness + STP + portfolio risk
# (the data science lives in ai_credit.py; this section wires it to the database)
# ============================================================================

AI_MODEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'ai_credit_model.joblib')
AI_METRICS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'instance', 'ai_credit_metrics.json')
AI_SYNTHETIC_ROWS = 6000
STP_ACTOR = 'Loan Africa STP engine'
TELEMETRY_SECRET = hashlib.sha256((load_secret_key() + '|mno-gateway').encode()).hexdigest()
_ai_cache = {}
_ai_lock = __import__('threading').Lock()


def ai_policy():
    raw = get_setting('stp_policy')
    return {**ai.DEFAULT_POLICY, **(json.loads(raw) if raw else {})}


def ai_metrics():
    if not os.path.exists(AI_METRICS_FILE):
        return None
    stamp = os.path.getmtime(AI_METRICS_FILE)
    if _ai_cache.get('metrics_stamp') != stamp:
        with open(AI_METRICS_FILE, encoding='utf-8') as f:
            _ai_cache.update(metrics=json.load(f), metrics_stamp=stamp)
    return _ai_cache['metrics']


def ai_bundle():
    """The trained AI-Credit bundle; trained on first use if there is none yet."""
    with _ai_lock:
        if not os.path.exists(AI_MODEL_FILE):
            ai_train_and_save(trigger='first use')
        stamp = os.path.getmtime(AI_MODEL_FILE)
        if _ai_cache.get('stamp') != stamp:
            import joblib
            _ai_cache.update(bundle=joblib.load(AI_MODEL_FILE), stamp=stamp)
        return _ai_cache['bundle']


def ai_system_training_frame():
    """Loans in the system with a known outcome, in the model's feature layout."""
    import pandas as pd
    rows = []
    for loan in Loan.query.filter(Loan.disbursement_date.isnot(None), Loan.ai_details.isnot(None)).all():
        outcome = loan_outcome(loan)
        if outcome is None:
            continue
        feats = (json.loads(loan.ai_details) or {}).get('features') or {}
        c = loan.customer
        rows.append({**{f: feats.get(f) for f in ai.FEATURES}, 'defaulted': outcome, 'is_fraud': 0,
                     'gender': ai.gender_for(c.gender, c.title), 'area_type': ai.area_for(c.city, c.area_type)})
    if not rows:
        return None
    frame = pd.DataFrame(rows)
    for f in ai.NUMERIC_FEATURES:
        frame[f] = pd.to_numeric(frame[f], errors='coerce')
    return frame


def ai_train_and_save(include_system=True, rows=AI_SYNTHETIC_ROWS, seed=42, trigger='manual'):
    import joblib
    population = ai.generate_population(rows, seed=seed)
    extra = ai_system_training_frame() if include_system else None
    bundle, metrics = ai.train(population, policy=ai_policy(), extra_rows=extra, seed=seed)
    metrics['trigger'] = trigger
    metrics['trained_by'] = current_name() or 'System'
    os.makedirs(os.path.dirname(AI_MODEL_FILE), exist_ok=True)
    joblib.dump(bundle, AI_MODEL_FILE)
    with open(AI_METRICS_FILE, 'w', encoding='utf-8') as f:
        f.write(ai.to_json(metrics))
    _ai_cache.clear()
    return metrics


# ---------------- applicant data ----------------

def customer_income_usd(c):
    income = d(c.net_salary) + d(c.other_income)
    if not income:
        return None
    value = to_usd(income, c.salary_currency or 'USD')
    return float(value) if value is not None else None


def customer_age(c):
    if not c.date_of_birth:
        return None
    t, dob = date.today(), c.date_of_birth
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))


def customer_employment(c):
    return c.employment_status if c.employment_status in ai.EMPLOYMENT_TYPES else None


def telemetry_values(c):
    return {
        'ecocash_txn_freq': float(c.ecocash_txn_freq) if c.ecocash_txn_freq is not None else None,
        'ecocash_avg_balance': float(c.ecocash_avg_balance) if c.ecocash_avg_balance is not None else None,
        'airtime_topup_freq': float(c.airtime_topup_freq) if c.airtime_topup_freq is not None else None,
        'location_stability': float(c.location_stability) if c.location_stability is not None else None,
    }


def telemetry_verified(c):
    return ai.verify_telemetry(telemetry_values(c), c.telemetry_signature, TELEMETRY_SECRET)


def ensure_telemetry(c, force=False):
    """API-first ingestion: pull EcoCash/airtime/location data from the (simulated) MNO gateway."""
    if c.telemetry_fetched_at and not force:
        return False
    t = ai.fetch_mno_telemetry(c.national_id, c.phone, customer_employment(c) or 'Informal', customer_income_usd(c),
                               ai.area_for(c.city, c.area_type), TELEMETRY_SECRET)
    c.ecocash_txn_freq = int(t['ecocash_txn_freq'])
    c.ecocash_avg_balance = Decimal(str(t['ecocash_avg_balance']))
    c.airtime_topup_freq = int(t['airtime_topup_freq'])
    c.location_stability = Decimal(str(t['location_stability']))
    c.telemetry_history = json.dumps(t['history'])
    c.telemetry_network = t['network'][:80]
    c.telemetry_signature = t['signature']
    c.telemetry_fetched_at = datetime.utcnow()
    audit('telemetry.fetch', 'customer', c.id, f"MNO telemetry ingested and signed ({t['msisdn']})")
    return True


def telemetry_view(c):
    if not c.telemetry_fetched_at:
        return None
    return {**telemetry_values(c), 'history': json.loads(c.telemetry_history) if c.telemetry_history else [],
            'network': c.telemetry_network, 'fetched_at': c.telemetry_fetched_at.isoformat() + 'Z',
            'verified': telemetry_verified(c), 'read_only': True}


def ai_features(customer, product, amount, term_months, interest_rate, currency, exclude_id=None):
    base = score_application(customer, product, amount, term_months, interest_rate, currency, exclude_id=exclude_id)
    f = base['features']
    income_usd = customer_income_usd(customer)
    income_ccy = d(customer.net_salary) + d(customer.other_income)
    expenses = d(customer.monthly_expenses) if customer.monthly_expenses is not None else None
    return {
        **telemetry_values(customer),
        'dti': float(f['dti']) if income_usd else None,
        'net_income_usd': income_usd,
        'expense_ratio': round(float(expenses / income_ccy), 4) if expenses is not None and income_ccy else None,
        'term_months': int(term_months), 'amount_usd': float(f['amount_usd']), 'age': customer_age(customer),
        'prior_loans': int(f['prior_loans']), 'max_days_late': int(f['max_days_late']), 'open_loans': int(f['open_loans']),
        'documents_verified': int(f['documents_verified']), 'currency_mismatch': int(f['currency_mismatch']),
        'employment_status': customer_employment(customer),
    }, base


def ai_run(customer, product, amount, term_months, interest_rate, currency, exclude_id=None):
    bundle = ai_bundle()
    ensure_telemetry(customer)
    feats, policy_card = ai_features(customer, product, amount, term_months, interest_rate, currency, exclude_id)
    aml = ai.screen_watchlist(f"{customer.first_name} {customer.last_name}", customer.national_id)
    result = ai.assess(bundle, feats, policy=ai_policy(), aml=aml, telemetry_ok=telemetry_verified(customer))
    result['policy_scorecard'] = {'score': policy_card['score'], 'rating': policy_card['rating']}
    return json.loads(ai.to_json(result))


def ai_assess_loan(loan, apply_stp=False):
    """Score a loan with the AI-Credit engine and store the result. STP may approve it on the spot."""
    try:
        result = ai_run(loan.customer, loan.product, loan.amount, loan.term_months, loan.interest_rate or 0,
                        loan.currency or 'USD', exclude_id=loan.id)
    except Exception:
        app.logger.exception('AI-Credit assessment failed for %s', loan.id)
        return None
    loan.ai_score = result['score']
    loan.ai_pd = Decimal(str(result['pd']))
    loan.ai_band = result['band']
    loan.ai_route = result['decision']['route']
    loan.fraud_suspected = bool(result['fraud']['suspected'])
    loan.anomaly_score = Decimal(str(result['fraud']['anomaly_score']))
    loan.aml_status = (result.get('aml') or {}).get('status')
    loan.ai_details = json.dumps(result)
    loan.ai_scored_at = datetime.utcnow()
    audit('ai.assess', 'loan', loan.id,
          f"AI-Credit {result['score']} ({result['band']}), PD {result['pd'] * 100:.1f}%, route {loan.ai_route}")
    if apply_stp and loan.status == 'submitted' and loan.ai_route == 'AUTO_APPROVE':
        now = datetime.utcnow()
        loan.status = 'approved'
        loan.reviewed_by = loan.approved_by = STP_ACTOR
        loan.reviewed_at = loan.approval_date = now
        loan.decision_notes = 'Straight-through approval by the Loan Africa AI-Credit engine'
        audit('loan.stp_approve', 'loan', loan.id, f"Auto-approved at score {result['score']}: every STP control passed")
    return result


def ai_summary(loan):
    if loan.ai_score is None:
        return None
    return {'score': loan.ai_score, 'pd': float(loan.ai_pd) if loan.ai_pd is not None else None, 'band': loan.ai_band,
            'route': loan.ai_route, 'fraud_suspected': bool(loan.fraud_suspected), 'aml_status': loan.aml_status,
            'tone': ai.band_for(loan.ai_score)['tone'],
            'scored_at': loan.ai_scored_at.isoformat() + 'Z' if loan.ai_scored_at else None}


def ai_detail(loan):
    if not loan.ai_details:
        return None
    detail = json.loads(loan.ai_details)
    detail['scored_at'] = loan.ai_scored_at.isoformat() + 'Z' if loan.ai_scored_at else None
    detail['telemetry'] = telemetry_view(loan.customer)
    return detail


def scored_loan(loan):
    """Backfill: loans created before the AI engine get scored the first time someone looks."""
    if loan.ai_score is None and loan.customer:
        ai_assess_loan(loan, apply_stp=False)
        db.session.commit()
    return loan


# ---------------- model, policy, scoring endpoints ----------------

@app.route('/api/ai/model', methods=['GET'])
def ai_model_status():
    metrics = ai_metrics()
    scored = scoped_loans(Loan.query).filter(Loan.ai_score.isnot(None)).all()
    bundle = ai_bundle() if metrics else None
    routes = {}
    for l in scored:
        routes[l.ai_route or 'UNKNOWN'] = routes.get(l.ai_route or 'UNKNOWN', 0) + 1
    live = {
        'applications_scored': len(scored),
        'avg_score': round(sum(l.ai_score for l in scored) / len(scored), 1) if scored else None,
        'psi': ai.psi(bundle, [l.ai_score for l in scored]) if bundle and len(scored) >= 20 else None,
        'routes': routes,
        'backtest': ai_backtest(),
    }
    return jsonify({'trained': metrics is not None, 'metrics': metrics, 'policy': ai_policy(),
                    'default_policy': ai.DEFAULT_POLICY, 'live': live,
                    'scenarios': ai.SCENARIOS, 'sensitivity': {k: v for k, v in ai.SENSITIVITY.items() if k != 'unemployment_per_pp'}}), 200


@app.route('/api/ai/model/train', methods=['POST'])
def ai_train_model():
    data = request.get_json(silent=True) or {}
    try:
        rows = max(2000, min(int(data.get('rows') or AI_SYNTHETIC_ROWS), 20000))
        metrics = ai_train_and_save(include_system=data.get('include_system', True) is not False, rows=rows,
                                    seed=int(data.get('seed') or 42), trigger='manual retrain')
    except Exception as e:
        app.logger.exception('AI training failed')
        return jsonify({'error': f'Training failed: {e}'}), 500
    audit('ai.train', 'ai_model', ai.MODEL_VERSION,
          f"Trained on {metrics['rows']} rows; test AUC {metrics['champion']['auc']}, CV AUC {metrics['cv_auc']['mean']}")
    db.session.commit()
    return jsonify({'success': True, 'summary': {k: metrics[k] for k in ('trained_at', 'rows', 'default_rate', 'cv_auc')},
                    'auc': metrics['champion']['auc']}), 201


@app.route('/api/ai/policy', methods=['GET'])
def ai_get_policy():
    return jsonify({'policy': ai_policy(), 'default_policy': ai.DEFAULT_POLICY}), 200


@app.route('/api/ai/policy', methods=['PUT'])
def ai_update_policy():
    data = request.get_json() or {}
    policy = ai_policy()
    try:
        for key in ('auto_approve_min_score', 'approval_cutoff', 'decline_below', 'min_documents_verified'):
            if key in data:
                policy[key] = int(data[key])
        if 'max_auto_amount_usd' in data:
            policy['max_auto_amount_usd'] = float(data['max_auto_amount_usd'])
        if 'lgd_unsecured' in data:
            policy['lgd_unsecured'] = float(data['lgd_unsecured'])
        for key in ('enabled', 'fraud_blocks_stp'):
            if key in data:
                policy[key] = bool(data[key])
    except (TypeError, ValueError):
        return jsonify({'error': 'Policy values must be numbers'}), 400
    if not 0 <= policy['decline_below'] <= policy['approval_cutoff'] <= policy['auto_approve_min_score'] <= 1000:
        return jsonify({'error': 'Thresholds must satisfy: decline line <= approval cutoff <= auto-approve score <= 1000'}), 400
    if not 0.05 <= policy['lgd_unsecured'] <= 1:
        return jsonify({'error': 'LGD must be between 5% and 100%'}), 400
    set_setting('stp_policy', json.dumps(policy))
    audit('ai.policy', 'stp_policy', 'stp', json.dumps(policy))
    db.session.commit()
    return jsonify({'success': True, 'policy': policy}), 200


@app.route('/api/ai/score/preview', methods=['POST'])
def ai_score_preview():
    data = request.get_json() or {}
    customer, blocked = customer_for_action(data.get('customer_id'))
    if blocked:
        return blocked
    product = db.session.get(LoanProduct, data.get('product_id') or '')
    try:
        amount = d(data.get('amount'))
        term = int(data.get('term_months') or 0)
        rate = d(data.get('interest_rate') if data.get('interest_rate') not in (None, '') else (product.interest_rate if product else 0))
    except (InvalidOperation, ValueError):
        return jsonify({'error': 'Amount, term and rate must be numbers'}), 400
    if amount <= 0 or term <= 0:
        return jsonify({'error': 'Enter the amount and term to see the AI-Credit score'}), 400
    result = ai_run(customer, product, amount, term, rate, normalise_currency(data.get('currency'), 'USD'))
    db.session.commit()      # telemetry may have been fetched
    result['telemetry'] = telemetry_view(customer)
    return jsonify(result), 200


@app.route('/api/ai/loans/<loan_id>', methods=['GET'])
def ai_loan_detail(loan_id):
    loan = find_loan(loan_id)
    if not loan:
        return jsonify({'error': 'Loan not found'}), 404
    scored_loan(loan)
    return jsonify({'loan_id': loan.id, 'status': loan.status, 'ai': ai_detail(loan), 'policy': ai_policy()}), 200


@app.route('/api/ai/loans/<loan_id>/rescore', methods=['POST'])
def ai_rescore_loan(loan_id):
    loan = find_loan(loan_id)
    if not loan:
        return jsonify({'error': 'Loan not found'}), 404
    if loan.status not in ('submitted', 'reviewed', 'approved'):
        return jsonify({'error': 'Only loans that have not been disbursed can be re-scored'}), 400
    if (request.get_json(silent=True) or {}).get('refresh_telemetry'):
        ensure_telemetry(loan.customer, force=True)
    old = loan.ai_score
    result = ai_assess_loan(loan, apply_stp=loan.status == 'submitted')
    if not result:
        db.session.rollback()
        return jsonify({'error': 'The AI-Credit engine could not score this loan'}), 500
    audit('ai.rescore', 'loan', loan.id, f"AI-Credit {old} -> {result['score']}")
    db.session.commit()
    return jsonify({'loan_id': loan.id, 'status': loan.status, 'ai': ai_detail(loan)}), 200


@app.route('/api/ai/customers/<customer_id>/telemetry', methods=['POST'])
def ai_fetch_telemetry(customer_id):
    customer, blocked = customer_for_action(customer_id)
    if blocked:
        return blocked
    ensure_telemetry(customer, force=True)
    db.session.commit()
    return jsonify({'telemetry': telemetry_view(customer)}), 200


@app.route('/api/ai/customers/<customer_id>/health', methods=['GET'])
def ai_customer_health(customer_id):
    """Financial health: the borrower's standing, drivers and what would raise their score."""
    customer = find_customer(customer_id)
    if not customer:
        return jsonify({'error': 'Customer not found'}), 404
    health = ai_health_for(customer)
    db.session.commit()
    return jsonify(health), 200


def ai_health_for(customer, loan=None):
    loan = loan or next(iter(sorted([l for l in customer.loans if l.status != 'rejected'],
                                    key=lambda l: l.created_at or datetime.min, reverse=True)), None)
    if loan:
        product, amount, term, rate, currency = loan.product, loan.amount, loan.term_months, loan.interest_rate or 0, loan.currency or 'USD'
        basis = f"Loan {loan.id}"
    else:
        product = LoanProduct.query.filter_by(is_active=True).first()
        income = customer_income_usd(customer) or 300
        amount, term = Decimal(str(round(max(100, income * 1.5), -1))), 6
        rate, currency = (product.interest_rate if product else 0), 'USD'
        basis = f"A typical request (USD {amount:,.0f} over {term} months)"
    result = ai_run(customer, product, amount, term, rate, currency, exclude_id=loan.id if loan else None)
    return {'customer_id': customer.id, 'name': f"{customer.first_name} {customer.last_name}", 'basis': basis,
            'score': result['score'], 'band': result['band'], 'risk_level': result['risk_level'], 'tone': result['tone'],
            'pd': result['pd'], 'drivers': result['explanation']['drivers'], 'base_points': result['explanation']['base_points'],
            'tips': result['tips'], 'telemetry': telemetry_view(customer), 'bands': [
                {'from': f, 'band': b, 'risk_level': lvl, 'tone': t} for f, b, lvl, t in ai.SCORE_BANDS]}


# ---------------- fairness ----------------

def demographics(c):
    return {'gender': ai.gender_for(c.gender, c.title), 'area_type': ai.area_for(c.city, c.area_type),
            'age_group': ai.age_group(customer_age(c))}


@app.route('/api/ai/fairness', methods=['GET'])
def ai_fairness():
    import pandas as pd
    metrics = ai_metrics() or {}
    policy = ai_policy()
    loans = [l for l in scoped_loans(Loan.query).filter(Loan.ai_score.isnot(None)).all() if l.customer]
    live = {'applications': len(loans)}
    if loans:
        frame = pd.DataFrame([{**demographics(l.customer), 'score': l.ai_score, 'fraud': bool(l.fraud_suspected),
                               'status': l.status} for l in loans])
        model_approved = (frame['score'] >= policy['approval_cutoff']) & ~frame['fraud']
        live['model_recommendation'] = ai.fairness_report(frame, model_approved.to_numpy())
        decided = frame[frame['status'].isin(['approved', 'active', 'completed', 'defaulted', 'rejected'])]
        live['decided'] = int(len(decided))
        live['human_decisions'] = ai.fairness_report(decided, (decided['status'] != 'rejected').to_numpy()) if len(decided) else []
        live['mix'] = {attr: frame[attr].fillna('Unknown').value_counts().to_dict() for attr in ('gender', 'area_type', 'age_group')}
        live['avg_score'] = {attr: {k: round(float(v), 1) for k, v in frame.groupby(frame[attr].fillna('Unknown'))['score'].mean().items()}
                             for attr in ('gender', 'area_type', 'age_group')}
    return jsonify({'rule': 'DIR = P(approved | unprivileged) / P(approved | privileged) >= 0.80',
                    'cutoff': policy['approval_cutoff'], 'test_set': metrics.get('fairness'), 'live': live,
                    'note': 'Gender, area and age group are never model inputs; they are recorded only to audit outcomes.'}), 200


# ---------------- portfolio risk: ECL, PAR, vintages, stress ----------------

def dpd_on(rows, day):
    for r in rows:
        due = due_day(r)
        if due >= day:
            return 0
        paid = instalment_due(r) <= 0 and r.actual_payment_date and as_day(r.actual_payment_date) <= day
        if not paid:
            return (day - due).days
    return 0


def balance_on(rows, day):
    return sum((d(r.total_payment) for r in rows
                if not (instalment_due(r) <= 0 and r.actual_payment_date and as_day(r.actual_payment_date) <= day)), Decimal('0'))


def first_30dpd_day(rows, today):
    for r in rows:
        threshold = due_day(r) + timedelta(days=31)
        if instalment_due(r) <= 0 and r.actual_payment_date:
            if as_day(r.actual_payment_date) >= threshold:
                return threshold
        elif threshold <= today:
            return threshold
    return None


def risk_book(policy=None):
    """Every open loan with its ECL inputs, in USD."""
    policy = policy or ai_policy()
    book = []
    for loan in scoped_loans(Loan.query).filter(Loan.status.in_(ACTIVE_STATUSES)).all():
        if not loan.customer:
            continue
        scored_loan(loan)
        rows = rows_of(loan)
        pos = loan_position(loan) if rows else {'days_in_arrears': 0}
        dpd = pos.get('days_in_arrears', 0)
        exposure = sum((principal_remaining(r) for r in rows), Decimal('0')) + \
            sum((interest_remaining(r) for r in rows if due_day(r) < date.today()), Decimal('0'))
        ead = to_usd(exposure, loan.currency or 'USD')
        if ead is None:
            continue
        ead = float(ead)
        pd_value = float(loan.ai_pd) if loan.ai_pd is not None else 0.15
        stage, pd_used, lgd = ai.ecl_inputs(pd_value, dpd, loan.status, ead,
                                            to_usd(loan.collateral_value, loan.currency or 'USD') if loan.collateral_value else None,
                                            policy['lgd_unsecured'])
        c = loan.customer
        book.append({'loan_id': loan.id, 'customer': f"{c.first_name} {c.last_name}", 'currency': loan.currency or 'USD',
                     'product': loan.product.name if loan.product else 'Unassigned',
                     'branch': loan.branch.name if loan.branch else (c.branch.name if c.branch else 'Unassigned'),
                     'employment_status': customer_employment(c), 'currency_mismatch': int((c.salary_currency or 'USD') != (loan.currency or 'USD')),
                     'dpd': dpd, 'stage': stage, 'pd': pd_value, 'pd_used': pd_used, 'lgd': lgd, 'ead_usd': ead,
                     'ecl': pd_used * lgd * ead, 'score': loan.ai_score, 'band': loan.ai_band})
    return book


def ai_backtest():
    """How the AI bands have performed on loans whose outcome is now known."""
    from sklearn.metrics import roc_auc_score
    bands = {b: {'band': b, 'loans': 0, 'defaulted': 0} for _, b, _, _ in ai.SCORE_BANDS}
    ys, ps = [], []
    for loan in scoped_loans(Loan.query).filter(Loan.ai_band.isnot(None), Loan.disbursement_date.isnot(None)).all():
        outcome = loan_outcome(loan)
        if outcome is None or loan.ai_band not in bands:
            continue
        bands[loan.ai_band]['loans'] += 1
        bands[loan.ai_band]['defaulted'] += outcome
        ys.append(outcome)
        ps.append(float(loan.ai_pd or 0))
    rows = []
    for b in bands.values():
        b['default_rate'] = round(b['defaulted'] / b['loans'], 4) if b['loans'] else None
        rows.append(b)
    auc = round(float(roc_auc_score(ys, ps)), 4) if len(set(ys)) == 2 and min(ys.count(0), ys.count(1)) >= 5 else None
    return {'bands': rows, 'loans_with_outcomes': len(ys), 'defaulted': sum(ys), 'auc': auc,
            'predicted_default_rate': round(sum(ps) / len(ps), 4) if ps else None,
            'observed_default_rate': round(sum(ys) / len(ys), 4) if ys else None}


def month_end(day):
    return date(day.year, day.month, calendar.monthrange(day.year, day.month)[1])


@app.route('/api/ai/portfolio', methods=['GET'])
def ai_portfolio():
    policy = ai_policy()
    book = risk_book(policy)
    total = sum(l['ead_usd'] for l in book)
    ecl = sum(l['ecl'] for l in book)

    def par(days):
        amount = sum(l['ead_usd'] for l in book if l['dpd'] > days)
        return {'amount': round(amount, 2), 'ratio': round(amount / total, 4) if total else 0,
                'loans': len([l for l in book if l['dpd'] > days])}

    stages = []
    for s in (1, 2, 3):
        members = [l for l in book if l['stage'] == s]
        ead = sum(l['ead_usd'] for l in members)
        loss = sum(l['ecl'] for l in members)
        stages.append({'stage': s, 'loans': len(members), 'ead': round(ead, 2), 'ecl': round(loss, 2),
                       'coverage': round(loss / ead, 4) if ead else 0})

    def concentration(key):
        groups = {}
        for l in book:
            g = groups.setdefault(l[key] or 'Unknown', {'name': l[key] or 'Unknown', 'loans': 0, 'ead': 0.0, 'ecl': 0.0})
            g['loans'] += 1
            g['ead'] += l['ead_usd']
            g['ecl'] += l['ecl']
        out = sorted(groups.values(), key=lambda g: -g['ead'])
        for g in out:
            g['share'] = round(g['ead'] / total, 4) if total else 0
            g['ead'], g['ecl'] = round(g['ead'], 2), round(g['ecl'], 2)
        hhi = round(sum(g['share'] ** 2 for g in out), 4)
        return {'groups': out, 'hhi': hhi}

    # PAR trend and vintage curves, rebuilt from the repayment schedules
    today = date.today()
    loans = [l for l in scoped_loans(Loan.query).filter(Loan.disbursement_date.isnot(None)).all() if l.customer]
    sched = {l.id: rows_of(l) for l in loans}
    trend = []
    for back in range(11, -1, -1):
        day = today if back == 0 else month_end(add_months(today.replace(day=1), -back))
        out_total, out_par30, out_par1 = Decimal('0'), Decimal('0'), Decimal('0')
        for l in loans:
            if as_day(l.disbursement_date) > day or (l.completion_date and as_day(l.completion_date) <= day):
                continue
            bal = to_usd(balance_on(sched[l.id], day), l.currency or 'USD') or Decimal('0')
            dpd = dpd_on(sched[l.id], day)
            out_total += bal
            out_par30 += bal if dpd > 30 else 0
            out_par1 += bal if dpd > 0 else 0
        trend.append({'month': day.strftime('%b %y'), 'outstanding': float(q2(out_total)),
                      'par30': round(float(out_par30 / out_total), 4) if out_total else 0,
                      'par1': round(float(out_par1 / out_total), 4) if out_total else 0})

    cohorts = {}
    for l in loans:
        start = as_day(l.disbursement_date)
        key = f"{start.year}-Q{(start.month - 1) // 3 + 1}"
        cohorts.setdefault(key, []).append((start, first_30dpd_day(sched[l.id], today)))
    vintages = []
    for key in sorted(cohorts):
        members = cohorts[key]
        curve = []
        for mob in range(1, 13):
            # Only once every loan in the cohort has reached this month on book (no right-censoring),
            # so the curve is a true cumulative rate and can never fall.
            if len(members) < 3 or any(add_months(s, mob) > today for s, _ in members):
                curve.append({'mob': mob, 'rate': None})
                continue
            bad = sum(1 for s, e in members if e and e <= add_months(s, mob))
            curve.append({'mob': mob, 'rate': round(bad / len(members), 4), 'n': len(members)})
        vintages.append({'cohort': key, 'loans': len(members), 'curve': curve})

    top = sorted(book, key=lambda l: -l['ecl'])[:10]
    return jsonify({
        'as_of': today.isoformat(), 'currency': 'USD', 'loans': len(book),
        'exposure': round(total, 2), 'ecl': round(ecl, 2), 'coverage': round(ecl / total, 4) if total else 0,
        'weighted_pd': round(sum(l['pd'] * l['ead_usd'] for l in book) / total, 4) if total else 0,
        'lgd': policy['lgd_unsecured'],
        'par': {'par1': par(0), 'par30': par(30), 'par60': par(60), 'par90': par(90)},
        'stages': stages,
        'concentration': {'product': concentration('product'), 'branch': concentration('branch'),
                          'employment': concentration('employment_status'), 'currency': concentration('currency')},
        'trend': trend, 'vintages': vintages, 'backtest': ai_backtest(),
        'top_ecl': [{k: (round(v, 4) if isinstance(v, float) else v) for k, v in l.items()} for l in top],
        'score_vs_dpd': [{'score': l['score'], 'dpd': l['dpd'], 'ead': round(l['ead_usd'], 2), 'stage': l['stage']}
                         for l in book if l['score'] is not None],
    }), 200


@app.route('/api/ai/stress', methods=['POST'])
def ai_stress_test():
    data = request.get_json(silent=True) or {}
    book = risk_book()
    try:
        custom = {'label': 'Custom', **{k: float(data.get(k, 0) or 0) for k in
                                        ('fx_depreciation', 'inflation_pp', 'unemployment_pp', 'lgd_uplift')}}
    except (TypeError, ValueError):
        return jsonify({'error': 'Scenario values must be numbers'}), 400
    results = [ai.run_stress(book, sc) for sc in ai.SCENARIOS.values()] + [ai.run_stress(book, custom)]
    return jsonify({'loans': len(book), 'scenarios': results,
                    'monte_carlo': ai.monte_carlo(book, custom, rho=float(data.get('rho') or 0.12)),
                    'assumptions': {**ai.SENSITIVITY, 'unemployment_per_pp': {str(k): v for k, v in ai.SENSITIVITY['unemployment_per_pp'].items()}}}), 200


# ---------------- dashboard insights ----------------

@app.route('/api/ai/insights', methods=['GET'])
def ai_insights():
    metrics = ai_metrics()
    policy = ai_policy()
    scored = [l for l in scoped_loans(Loan.query).filter(Loan.ai_score.isnot(None)).order_by(Loan.created_at.desc()).all()
              if l.customer]
    routes = {}
    for l in scored:
        routes[l.ai_route or 'UNKNOWN'] = routes.get(l.ai_route or 'UNKNOWN', 0) + 1
    counts = [0] * 15                                   # 250-299 ... 950-1000, tails folded in
    for l in scored:
        counts[min(max((l.ai_score - 250) // 50, 0), 14)] += 1
    hist = [{'from': 250 + 50 * i, 'count': n} for i, n in enumerate(counts)]
    today = date.today()
    monthly = []
    for back in range(11, -1, -1):
        start = add_months(today.replace(day=1), -back)
        end = add_months(start, 1)
        apps = [l for l in scored if l.application_date and start <= as_day(l.application_date) < end]
        monthly.append({'month': start.strftime('%b'), 'applications': len(apps),
                        'auto_approved': len([l for l in apps if l.ai_route == 'AUTO_APPROVE']),
                        'avg_score': round(sum(l.ai_score for l in apps) / len(apps)) if apps else None})
    customers = scoped_customers(Customer.query).all()
    book = risk_book(policy)
    exposure = sum(l['ead_usd'] for l in book)
    ecl = sum(l['ecl'] for l in book)
    par30 = sum(l['ead_usd'] for l in book if l['dpd'] > 30)
    import pandas as pd
    min_dir = None
    if scored:
        frame = pd.DataFrame([{**demographics(l.customer), 'score': l.ai_score, 'fraud': bool(l.fraud_suspected)} for l in scored])
        approved = ((frame['score'] >= policy['approval_cutoff']) & ~frame['fraud']).to_numpy()
        dirs = [r['dir'] for r in ai.fairness_report(frame, approved) if r['dir'] is not None]
        min_dir = round(min(dirs), 4) if dirs else None
    return jsonify({
        'model': {'trained': metrics is not None, 'auc': metrics['champion']['auc'] if metrics else None,
                  'gini': metrics['champion']['gini'] if metrics else None, 'ks': metrics['champion']['ks'] if metrics else None,
                  'cv_auc': metrics['cv_auc']['mean'] if metrics else None, 'trained_at': metrics['trained_at'] if metrics else None,
                  'version': ai.MODEL_VERSION,
                  'psi': ai.psi(ai_bundle(), [l.ai_score for l in scored]) if metrics and len(scored) >= 20 else None},
        'applications': {'scored': len(scored), 'routes': routes,
                         'stp_rate': round(routes.get('AUTO_APPROVE', 0) / len(scored), 4) if scored else 0,
                         'avg_score': round(sum(l.ai_score for l in scored) / len(scored), 1) if scored else None,
                         'fraud_flags': len([l for l in scored if l.fraud_suspected]),
                         'aml_hits': len([l for l in scored if l.aml_status == 'hit']),
                         'aml_potential': len([l for l in scored if l.aml_status == 'potential']),
                         'hist': hist, 'monthly': monthly},
        'risk': {'exposure': round(exposure, 2), 'ecl': round(ecl, 2), 'coverage': round(ecl / exposure, 4) if exposure else 0,
                 'par30': round(par30 / exposure, 4) if exposure else 0, 'open_loans': len(book)},
        'fairness': {'min_dir': min_dir, 'passes': (min_dir >= 0.8) if min_dir is not None else None},
        'alt_data': {'customers': len(customers), 'with_telemetry': len([c for c in customers if c.telemetry_fetched_at])},
        'recent': [{'loan_id': l.id, 'customer': f"{l.customer.first_name} {l.customer.last_name}",
                    'amount': float(l.amount), 'currency': l.currency or 'USD', 'score': l.ai_score, 'band': l.ai_band,
                    'tone': ai.band_for(l.ai_score)['tone'], 'route': l.ai_route, 'status': l.status,
                    'fraud': bool(l.fraud_suspected),
                    'date': l.application_date.date().isoformat() if l.application_date else None} for l in scored[:8]],
        'policy': policy,
    }), 200


# ---------------- tamper-evident audit log ----------------

@app.route('/api/admin/audit/verify', methods=['GET'])
def audit_verify():
    entries = AuditLog.query.filter(AuditLog.chain_seq.isnot(None)).order_by(AuditLog.chain_seq).all()
    legacy = AuditLog.query.filter(AuditLog.chain_seq.is_(None)).count()
    prev, broken = '0' * 64, None
    for e in entries:
        if e.prev_hash != prev or audit_digest(e) != e.entry_hash:
            broken = {'seq': e.chain_seq, 'id': e.id, 'action': e.action,
                      'time': e.created_at.isoformat() if e.created_at else None,
                      'problem': 'Entry was altered' if audit_digest(e) != e.entry_hash else 'Chain link is broken (entry removed or reordered)'}
            break
        prev = e.entry_hash
    return jsonify({'intact': broken is None, 'entries_checked': len(entries), 'legacy_unchained': legacy,
                    'head': entries[-1].entry_hash if entries else None, 'first_break': broken,
                    'verified_at': datetime.utcnow().isoformat(timespec='seconds') + 'Z'}), 200


# ---------------- borrower portal (public, by loan reference + national ID) ----------------

_track_attempts = {}
STATUS_STEPS = [('submitted', 'Application received'), ('reviewed', 'Reviewed'), ('approved', 'Approved'),
                ('active', 'Money disbursed'), ('completed', 'Fully repaid')]


@app.route('/api/public/track', methods=['POST'])
def public_track():
    ip = (request.headers.get('X-Forwarded-For') or request.remote_addr or '?')[:45]
    now = datetime.utcnow()
    recent = [t for t in _track_attempts.get(ip, []) if (now - t).total_seconds() < 600]
    if len(recent) >= 20:
        return jsonify({'error': 'Too many attempts. Please wait a few minutes and try again.'}), 429
    _track_attempts[ip] = recent + [now]

    data = request.get_json(silent=True) or {}
    reference = (data.get('reference') or '').strip().upper()
    nid = ''.join(ch for ch in (data.get('national_id') or '').upper() if ch.isalnum())
    loan = db.session.get(Loan, reference) if reference else None
    if not loan or not loan.customer or ''.join(ch for ch in (loan.customer.national_id or '').upper() if ch.isalnum()) != nid:
        return jsonify({'error': 'No application matches that reference and ID number.'}), 404
    c = loan.customer
    health = ai_health_for(c, loan)
    db.session.commit()
    order = [s for s, _ in STATUS_STEPS]
    reached = order.index(loan.status) if loan.status in order else (-1 if loan.status != 'defaulted' else order.index('active'))
    dates = {'submitted': loan.application_date, 'reviewed': loan.reviewed_at, 'approved': loan.approval_date,
             'active': loan.disbursement_date, 'completed': loan.completion_date}
    rows = rows_of(loan)
    pos = loan_position(loan) if rows else {}
    paid_rows = len([r for r in rows if instalment_due(r) <= 0])
    return jsonify({
        'first_name': c.first_name, 'loan_id': loan.id, 'status': loan.status,
        'rejected': loan.status == 'rejected', 'stp': loan.approved_by == STP_ACTOR,
        'timeline': [{'step': s, 'label': label, 'done': i <= reached,
                      'date': dates[s].date().isoformat() if dates.get(s) else None} for i, (s, label) in enumerate(STATUS_STEPS)],
        'amount': float(loan.amount), 'currency': loan.currency or 'USD', 'term_months': loan.term_months,
        'monthly_payment': calculate_repayment(amount_financed(loan), loan.interest_rate or 0, loan.term_months)[0] if loan.term_months else None,
        'outstanding': float(loan.outstanding_balance or 0) if rows else None,
        'instalments': {'paid': paid_rows, 'total': len(rows)},
        'next_instalment': {'amount': pos.get('next_instalment_amount'), 'date': pos.get('next_instalment_date')} if rows else None,
        'days_in_arrears': pos.get('days_in_arrears', 0),
        'health': {k: health[k] for k in ('score', 'band', 'risk_level', 'tone', 'base_points', 'tips', 'bands')},
        'drivers': [{'reason': x['reason'], 'points': x['points'], 'direction': x['direction'], 'label': x['label'],
                     'alt_data': x['alt_data']} for x in health['drivers'][:6]],
        'telemetry': {k: (health['telemetry'] or {}).get(k) for k in
                      ('ecocash_txn_freq', 'ecocash_avg_balance', 'airtime_topup_freq', 'location_stability', 'history')}
        if health['telemetry'] else None,
    }), 200


# ============================================================================
# ERROR HANDLERS
# ============================================================================

@app.errorhandler(404)
def not_found(e):
    return jsonify({'error': 'Endpoint not found', 'status': 404}), 404

@app.errorhandler(413)
def file_too_large(e):
    return jsonify({'error': f'File is too large. Maximum size is {MAX_UPLOAD_MB} MB.'}), 413

@app.errorhandler(500)
def internal_error(e):
    db.session.rollback()
    return jsonify({'error': 'Internal server error', 'status': 500}), 500

# ============================================================================
# DATABASE MANAGEMENT COMMANDS (CLI)
# ============================================================================

@app.cli.command()
def init_db():
    """Initialize the database."""
    with app.app_context():
        print("Creating database tables...")
        db.create_all()
        print("✓ Database initialized successfully")

@app.cli.command()
def drop_db():
    """Drop all database tables (destructive)."""
    if input("Are you sure? Type 'yes' to confirm: ") == 'yes':
        with app.app_context():
            print("Dropping all tables...")
            db.drop_all()
            print("✓ All tables dropped")

@app.cli.command()
def seed_db():
    """Seed database with sample data."""
    from database_config import init_db
    with app.app_context():
        init_db(app, db)

# ============================================================================
# REQUEST/RESPONSE LOGGING
# ============================================================================

@app.after_request
def after_request(response):
    """Log all requests."""
    if request.method != 'OPTIONS':
        print(f"{request.method} {request.path} - {response.status_code}")
    return response

# ============================================================================
# MAIN
# ============================================================================

if __name__ == '__main__':
    print("\n" + "="*80)
    print("Loan Africa - Microlending Management System")
    print("="*80)
    print(f"Environment: {ENVIRONMENT}")
    print(f"Database: {app.config.get('SQLALCHEMY_DATABASE_URI', 'Not configured')}")
    print("\nStarting Flask server on http://127.0.0.1:5000")
    print("Press CTRL+C to quit")
    print("="*80 + "\n")
    
    app.run(
        host='127.0.0.1',
        port=5000,
        debug=(ENVIRONMENT == 'development'),
        use_reloader=(ENVIRONMENT == 'development')
    )
