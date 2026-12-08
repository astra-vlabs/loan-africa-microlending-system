"""
Demo portfolio for Loan Africa: ~140 borrowers and 15 months of loan history, so the AI-Credit,
risk and analytics screens have something to show.

    python seed_demo_portfolio.py            # add the demo portfolio (skips if it is already there)
    python seed_demo_portfolio.py --remove   # delete everything this script created

How it works
  * Borrowers are drawn from the same data-generating process the AI model was trained on, so
    repayment behaviour really does follow the risk drivers (the model is tested, not decorated).
  * Customers, products, loans, reviews, approvals, disbursements and STP decisions go through the
    real API, signed in as two dedicated seeder accounts (never your own login).
  * Repayments are replayed day by day with the system's own allocation and penalty rules.
  * Everything is in USD, and dated before the accounting "books start" date, so the general ledger
    is untouched. Audit-log entries are kept on --remove: the log is append-only by design.
"""

import random
import sys
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

import numpy as np
from werkzeug.security import generate_password_hash

import ai_credit as ai
from wsgi_with_postgres import (app, make_token, rows_of, instalment_due, penalty_due, due_day, accrue_penalties,
                                allocate_payment, refresh_loan, next_receipt_number, post_payment_journal, add_months,
                                ai_train_and_save, q2, d)
from models import db, Branch, StaffUser, Customer, Loan, LoanProduct, Payment, PaymentSchedule, Document, CustomerTransfer

SEEDER = 'Demo Data (seeder)'
APPROVER = 'Demo Data (approver)'
TAG = 'demo-seed'
N_CUSTOMERS = 140
TODAY = date.today()

FIRST_F = ['Rutendo', 'Chipo', 'Nyasha', 'Tsitsi', 'Ruvimbo', 'Tendai', 'Fadzai', 'Vimbai', 'Rumbidzai', 'Thandiwe',
           'Nokuthula', 'Sibongile', 'Tariro', 'Kudzai', 'Chiedza', 'Memory', 'Precious', 'Shamiso', 'Nomsa', 'Lindiwe']
FIRST_M = ['Tatenda', 'Tinashe', 'Farai', 'Takudzwa', 'Simbarashe', 'Tafara', 'Kudakwashe', 'Blessing', 'Tonderai',
           'Sipho', 'Themba', 'Munyaradzi', 'Panashe', 'Ngonidzashe', 'Tawanda', 'Brighton', 'Admire', 'Lovemore', 'Mthokozisi', 'Godknows']
SURNAMES = ['Moyo', 'Ncube', 'Sibanda', 'Dube', 'Ndlovu', 'Chikwanha', 'Mpofu', 'Nyathi', 'Mhlanga', 'Chirwa', 'Mutasa',
            'Gumbo', 'Marufu', 'Zhou', 'Mapfumo', 'Chinembiri', 'Mandaza', 'Shumba', 'Muchenje', 'Banda', 'Makoni',
            'Hove', 'Matanda', 'Chigumba', 'Nhamo', 'Masuku', 'Tshabalala', 'Mlambo', 'Musariri', 'Kanengoni']
RURAL_TOWNS = ['Gokwe', 'Murehwa', 'Mutoko', 'Chipinge', 'Nyanga', 'Lupane', 'Mt Darwin', 'Guruve', 'Chivhu', 'Murambinda', 'Ngundu']
OCCUPATION = {'Permanent': ['Teacher', 'Nurse', 'Police officer', 'Clerk', 'Accounts assistant'],
              'Contract': ['Field officer', 'Driver', 'Security guard', 'Sales representative'],
              'Intern': ['Graduate trainee', 'Intern'],
              'Self-employed': ['Hairdresser', 'Welder', 'Tailor', 'Mechanic', 'Poultry farmer'],
              'Informal': ['Market vendor', 'Cross-border trader', 'Tuckshop owner', 'Vegetable vendor', 'Airtime vendor']}
SECTOR = {'Permanent': 'Ministry of Primary and Secondary Education', 'Contract': 'Private sector',
          'Intern': 'Private sector', 'Self-employed': 'Own business', 'Informal': 'Informal trade'}

PRODUCTS = [
    {'name': 'Salary Advance', 'code': 'SALADV', 'currencies': ['USD'], 'interest_rate': 48, 'min_interest_rate': 36, 'max_interest_rate': 60,
     'min_term': 3, 'max_term': 24, 'default_term': 12, 'min_amount_usd': 50, 'max_amount_usd': 3000, 'admin_fee_rate': 2,
     'penalty_rate': 5, 'penalty_grace_days': 0, 'default_days': 15, 'max_salary_share': 40,
     'eligible_employment': 'Permanent,Contract,Intern', 'description': 'Payroll-backed loan for salaried employees'},
    {'name': 'Informal Trader Loan', 'code': 'TRADER', 'currencies': ['USD'], 'interest_rate': 72, 'min_interest_rate': 60, 'max_interest_rate': 84,
     'min_term': 1, 'max_term': 12, 'default_term': 6, 'min_amount_usd': 30, 'max_amount_usd': 1500, 'admin_fee_rate': 2,
     'penalty_rate': 5, 'penalty_grace_days': 0, 'default_days': 15,
     'eligible_employment': 'Informal,Self-employed', 'description': 'Thin-file working capital, scored on mobile-money behaviour'},
    {'name': 'SME Growth Loan', 'code': 'SMEGRO', 'currencies': ['USD'], 'interest_rate': 60, 'min_interest_rate': 48, 'max_interest_rate': 72,
     'min_term': 3, 'max_term': 24, 'default_term': 12, 'min_amount_usd': 200, 'max_amount_usd': 6000, 'admin_fee_rate': 2,
     'penalty_rate': 5, 'penalty_grace_days': 0, 'default_days': 15,
     'eligible_employment': 'Self-employed,Informal,Permanent,Contract', 'description': 'Asset and stock finance for small businesses'},
]


def ok(resp, what):
    if resp.status_code >= 300:
        raise RuntimeError(f"{what} failed ({resp.status_code}): {resp.get_json()}")
    return resp.get_json()


def seeder_user(username, full_name):
    user = StaffUser.query.filter_by(username=username).first()
    if not user:
        user = StaffUser(id=str(uuid.uuid4()), username=username, full_name=full_name, role='Operations Manager',
                         password_hash=generate_password_hash(uuid.uuid4().hex), must_change_password=False,
                         created_by='seed_demo_portfolio.py')
        db.session.add(user)
    user.is_active = True
    user.must_change_password = False
    db.session.commit()
    return user


def calibrate_intercept(base_rate=0.17):
    pop = ai.generate_population(4000, seed=11)
    z = ai.true_logit(pop).to_numpy()
    z = z[np.isfinite(z)]                     # the population has deliberately missing values
    lo, hi = -10.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if ai.sigmoid(z + mid).mean() > base_rate else (mid, hi)
    assert -9.9 < (lo + hi) / 2 < 9.9, 'intercept calibration did not converge'
    return (lo + hi) / 2


def true_pd(features, intercept):
    import pandas as pd
    row = {k: features.get(k) for k in ai.FEATURES}
    frame = pd.DataFrame([row])
    for k in ai.NUMERIC_FEATURES:
        frame[k] = pd.to_numeric(frame[k], errors='coerce')
    frame['expense_ratio'] = frame['expense_ratio'].fillna(0.65)
    frame['location_stability'] = frame['location_stability'].fillna(75)
    frame['ecocash_avg_balance'] = frame['ecocash_avg_balance'].fillna(60)
    frame['dti'] = frame['dti'].fillna(0.4)
    frame['age'] = frame['age'].fillna(33)
    return float(ai.sigmoid(ai.true_logit(frame).iloc[0] + intercept))


def backdate(loan, field, when):
    setattr(loan, field, datetime.combine(when, datetime.min.time()) + timedelta(hours=random.randint(8, 16), minutes=random.randint(0, 59)))


def pay(loan, amount, day, method, customer):
    """The core of record_payment, replayed on a past date."""
    accrue_penalties(loan, day)
    amount = q2(amount)
    lines, leftover = allocate_payment(loan, amount, as_of=day)
    applied = amount - leftover
    if applied <= 0:
        return None
    refresh_loan(loan)
    loan.last_payment_date = datetime.combine(day, datetime.min.time())
    ref = None if method == 'Cash' else f"{method[:3].upper()}{uuid.uuid4().hex[:9].upper()}"
    payment = Payment(
        id=f"PAY-{uuid.uuid4().hex[:10].upper()}", loan_id=loan.id, customer_id=loan.customer_id, amount=applied,
        currency=loan.currency or 'USD', received_amount=applied, received_currency=loan.currency or 'USD', method=method,
        status='completed', reference=ref, phone_number=customer.phone if method == 'EcoCash' else None,
        employer_name=customer.employment_sector if method.startswith('Payroll') else None,
        employment_number=customer.employment_number if method.startswith('Payroll') else None,
        bank_name='CBZ Bank' if method == 'Bank transfer' else None, bank_account='0000000000' if method == 'Bank transfer' else None,
        paid_by=f"{customer.first_name} {customer.last_name}", branch_id=loan.branch_id, payment_date=day,
        receipt_number=next_receipt_number(day), received_by=SEEDER, notes=TAG,
        completed_at=datetime.combine(day, datetime.min.time()) + timedelta(hours=11),
        created_at=datetime.combine(day, datetime.min.time()) + timedelta(hours=11),
        allocation=__import__('json').dumps({'lines': lines, 'settlement': False}))
    db.session.add(payment)
    db.session.flush()
    post_payment_journal(payment, loan, lines)
    return payment


def replay_repayments(loan, customer, risk, rng):
    """Pay each instalment that has fallen due, with lateness and default driven by the borrower's true risk."""
    rows = rows_of(loan)
    defaulter = rng.random() < risk * 0.6          # lifetime default, scaled to a healthy microfinance book
    stop_after = rng.integers(1, max(2, len(rows))) if defaulter else len(rows) + 1
    on_time = float(np.clip(0.94 - 1.3 * risk, 0.35, 0.97))
    method = {'Permanent': 'Payroll deduction (stop order)', 'Contract': 'Bank transfer'}.get(customer.employment_status, 'EcoCash')
    if rng.random() < 0.15:
        method = 'Cash'
    for i, r in enumerate(rows):
        due = due_day(r)
        if due > TODAY or i >= stop_after:
            break
        u = rng.random()
        late_share = 1 - on_time                   # of the late payments, riskier borrowers are later
        late = 0 if u < on_time else int(rng.integers(1, 8)) if u < on_time + late_share * (0.85 - risk) else int(rng.integers(8, 30))
        day = due + timedelta(days=late)
        if day > TODAY:
            break
        accrue_penalties(loan, day)
        owed = sum((instalment_due(x) + penalty_due(x) for x in rows if due_day(x) <= due), Decimal('0'))
        if owed > 0:
            pay(loan, owed, day, method, customer)
    # a few disciplined borrowers settle early
    if not defaulter and loan.status == 'active' and rng.random() < 0.06:
        last = max([due_day(r) for r in rows if due_day(r) <= TODAY], default=None)
        if last and (TODAY - last).days > 3:
            pay(loan, sum((instalment_due(x) + penalty_due(x) for x in rows), Decimal('0')), last + timedelta(days=2), method, customer)


def nid(rng):
    return f"{rng.integers(10, 90)}-{rng.integers(100000, 999999)}-{chr(65 + rng.integers(0, 26))}-{rng.integers(10, 90)}"


def seed():
    rng = np.random.default_rng(2026)
    random.seed(2026)
    with app.app_context():
        if Customer.query.filter_by(created_by=SEEDER).first():
            print('The demo portfolio is already loaded. Run with --remove first to rebuild it.')
            return

        # Branches: customers must belong to a real branch. Load ELAND's official list if none exist yet.
        if Branch.query.filter_by(is_all_branches=False).count() == 0:
            import seed_branches
            seed_branches.main()
        branches = [b for b in Branch.query.filter_by(is_active=True).all() if not b.is_all_branches]

        reviewer, approver = seeder_user('demo.seeder', SEEDER), seeder_user('demo.approver', APPROVER)
        client = app.test_client()
        h1 = {'Authorization': f'Bearer {make_token(reviewer)}'}
        h2 = {'Authorization': f'Bearer {make_token(approver)}'}

        print('Training the AI-Credit model on the synthetic population...')
        ai_train_and_save(trigger='demo seed (synthetic only)')

        products = {p.code: p for p in LoanProduct.query.filter_by(is_active=True).all()}
        for spec in PRODUCTS:
            if spec['code'] not in products:
                out = ok(client.post('/api/v3/products', json=spec, headers=h1), f"product {spec['code']}")
                print('  product', spec['name'])
        db.session.expire_all()
        products = {p.code: p for p in LoanProduct.query.filter_by(is_active=True).all()}

        intercept = calibrate_intercept()
        gender, area, employment, age, income, _ = ai.draw_profiles(rng, N_CUSTOMERS)
        used_names, used_phones = set(), set()
        people = []
        for i in range(N_CUSTOMERS):
            g = gender[i]
            while True:
                first = random.choice(FIRST_F if g == 'Female' else FIRST_M)
                last = random.choice(SURNAMES)
                if (first, last) not in used_names:
                    used_names.add((first, last))
                    break
            while True:
                phone = f"+2637{random.choice('13678')}{rng.integers(1000000, 9999999)}"
                if phone not in used_phones:
                    used_phones.add(phone)
                    break
            emp = employment[i]
            city = (random.choice([b.city for b in branches if b.city] or ['Harare']) if area[i] == 'Urban' else random.choice(RURAL_TOWNS))
            branch = next((b for b in branches if b.city and b.city.lower() == city.lower()), None) or random.choice(branches)
            years = int(age[i])
            dob = TODAY - timedelta(days=years * 365 + int(rng.integers(0, 364)))
            expense_ratio = float(np.clip(rng.beta(6, 3.4) - 0.04, 0.25, 1.1))
            people.append({
                'title': 'Mr' if g == 'Male' else random.choice(['Mrs', 'Ms', 'Miss']), 'first_name': first, 'last_name': last,
                'national_id': nid(rng), 'phone': phone, 'date_of_birth': dob.isoformat(), 'gender': g, 'area_type': area[i],
                'address': f"{rng.integers(1, 4999)} {random.choice(['Samora Machel Ave', 'Main St', 'Market Rd', 'Mbuya Nehanda St', 'Leopold Takawira St'])}",
                'city': city, 'country': 'Zimbabwe', 'employment_status': emp, 'occupation': random.choice(OCCUPATION[emp]),
                'employment_sector': SECTOR[emp], 'employment_number': f"EC{rng.integers(100000, 999999)}" if emp in ('Permanent', 'Contract') else None,
                'net_salary': round(float(income[i]), 2), 'salary_currency': 'USD', 'other_income': 0,
                'monthly_expenses': round(float(income[i]) * expense_ratio, 2), 'declaration_accepted': True,
                'branch_id': branch.id,
            })
        # Two applicants who resemble the (fictitious) AML watchlist, and three who will inflate their income
        people[3].update({'first_name': 'Tafadzwa', 'last_name': 'Mukanya', 'title': 'Mr', 'gender': 'Male'})
        people[17].update({'first_name': 'Rufaro', 'last_name': 'Chidziva', 'title': 'Ms', 'gender': 'Female'})
        inflators = {5, 44, 90}

        print(f'Creating {N_CUSTOMERS} customers...')
        customers = []
        for i, p in enumerate(people):
            out = ok(client.post('/api/v1/customers', json=p, headers=h1), f"customer {p['first_name']}")
            c = db.session.get(Customer, out['customer_id'])
            c.created_by = SEEDER
            customers.append(c)
            ok(client.post(f'/api/ai/customers/{c.id}/telemetry', headers=h1), 'telemetry')   # true behaviour on the network
            if i in inflators:
                ok(client.put(f'/api/v1/customers/{c.id}/update', json={'net_salary': round(float(c.net_salary) * 6.5, 2),
                                                                       'monthly_expenses': round(float(c.net_salary) * 1.1, 2)}, headers=h1), 'inflate')
        db.session.commit()

        def product_for(c):
            if c.employment_status in ('Informal', 'Self-employed'):
                return products['TRADER'] if rng.random() < 0.65 else products['SMEGRO']
            return products['SALADV']

        def apply(c, when, amount_factor=None, term=None):
            prod = product_for(c)
            income_v = float(c.net_salary or 200)
            lo, hi = float(prod.min_amount_usd or 30), float(prod.max_amount_usd or 5000)
            amount = round(float(np.clip(income_v * (amount_factor or rng.uniform(0.8, 4.5)), lo, hi)), -1) or lo
            term = term or int(rng.choice([t for t in (3, 6, 9, 12, 18, 24) if prod.min_term <= t <= prod.max_term]))
            body = {'customer_id': c.id, 'product_id': prod.id, 'amount': amount, 'term_months': term, 'currency': 'USD',
                    'loan_purpose': random.choice(['School fees', 'Stock purchase', 'Home improvement', 'Medical bills',
                                                   'Business expansion', 'Agricultural inputs', 'Equipment']),
                    'collateral_type': random.choice(['Payroll stop order', 'Household goods', 'Guarantor', 'Business stock'])}
            out = ok(client.post('/api/v3/loans/create', json=body, headers=h1), f'loan for {c.first_name}')
            loan = db.session.get(Loan, out['loan_id'])
            backdate(loan, 'application_date', when)
            loan.created_at = loan.application_date
            if loan.status == 'approved':                     # STP decided at the moment of application
                loan.reviewed_at = loan.approval_date = loan.application_date + timedelta(seconds=2)
            return loan

        def decide_and_disburse(loan, when, c):
            """Human decisions where STP did not decide, then disbursement."""
            route = loan.ai_route
            recent = (TODAY - when).days < 6
            if loan.status == 'submitted':
                if recent and rng.random() < 0.6:
                    return                                                   # still waiting in the queue
                if route in ('DECLINE_RECOMMENDED', 'BLOCK_AML') or (route == 'REFER_FRAUD' and rng.random() < 0.8):
                    ok(client.post(f'/api/v3/loans/{loan.id}/reject', headers=h1, json={
                        'reason': {'DECLINE_RECOMMENDED': 'Affordability and risk drivers too weak (AI decline recommendation confirmed)',
                                   'BLOCK_AML': 'Compliance: watchlist match not cleared',
                                   'REFER_FRAUD': 'Inconsistent income and mobile-money evidence'}.get(route, 'Declined')}), 'reject')
                    backdate(loan, 'approval_date', when + timedelta(days=1))
                    return
                if (loan.ai_score or 0) < 560 and rng.random() < 0.45:
                    ok(client.post(f'/api/v3/loans/{loan.id}/reject', headers=h1, json={'reason': 'Underwriter judgement: high risk'}), 'reject')
                    backdate(loan, 'approval_date', when + timedelta(days=1))
                    return
                ok(client.post(f'/api/v3/loans/{loan.id}/review', headers=h1, json={'notes': 'Documents and affordability checked'}), 'review')
                backdate(loan, 'reviewed_at', when + timedelta(days=1))
                if recent and rng.random() < 0.5:
                    return
                ok(client.post(f'/api/v3/loans/{loan.id}/approve', headers=h2, json={}), 'approve')
                backdate(loan, 'approval_date', when + timedelta(days=2))
            if loan.status == 'approved':
                if recent and rng.random() < 0.5:
                    return
                out_day = min(TODAY, when + timedelta(days=int(rng.integers(1, 4))))
                ok(client.post(f'/api/v3/loans/{loan.id}/disburse', headers=h1, json={
                    'method': 'EcoCash' if c.employment_status in ('Informal', 'Self-employed') else 'Bank transfer',
                    'disbursement_date': out_day.isoformat(), 'reference': f"DSB{uuid.uuid4().hex[:8].upper()}"}), 'disburse')

        print('Applications, decisions, disbursements and repayments...')
        loans = []
        stats = {}
        for c in customers:
            if rng.random() > 0.9:
                continue                                                     # registered, never borrowed
            days_ago = int(min(455, rng.exponential(150))) + 1
            when = TODAY - timedelta(days=days_ago)
            loan = apply(c, when)
            stats[loan.ai_route] = stats.get(loan.ai_route, 0) + 1
            decide_and_disburse(loan, when, c)
            db.session.commit()
            loans.append((loan, c))

        # Repeat borrowers: a second loan after a short first loan
        for loan, c in list(loans):
            if loan.status == 'active':
                feats = (__import__('json').loads(loan.ai_details) or {}).get('features', {})
                replay_repayments(loan, c, true_pd(feats, intercept), rng)
                db.session.commit()
        for loan, c in list(loans):
            if loan.status == 'completed' and loan.completion_date and rng.random() < 0.7:
                when = max(as_date(loan.last_payment_date or loan.completion_date) + timedelta(days=int(rng.integers(5, 40))), as_date(loan.application_date))
                if when >= TODAY - timedelta(days=2):
                    continue
                second = apply(c, when, amount_factor=rng.uniform(1.0, 3.5))
                stats[second.ai_route] = stats.get(second.ai_route, 0) + 1
                decide_and_disburse(second, when, c)
                db.session.commit()
                if second.status == 'active':
                    feats = (__import__('json').loads(second.ai_details) or {}).get('features', {})
                    replay_repayments(second, c, true_pd(feats, intercept), rng)
                    db.session.commit()

        # Customers registered shortly before their first application (or at some point in the window)
        for c in customers:
            first = min((l.application_date for l in c.loans if l.application_date), default=None)
            start = first - timedelta(days=int(rng.integers(1, 20))) if first else datetime.combine(
                TODAY - timedelta(days=int(rng.integers(5, 450))), datetime.min.time())
            c.created_at = c.declaration_date = start
        db.session.commit()

        # Loan stacking: one borrower piles up applications
        stacker = customers[61]
        for k in range(3):
            l = apply(stacker, TODAY - timedelta(days=20 - k * 6), amount_factor=2.5)
            if l.status == 'submitted':
                ok(client.post(f'/api/v3/loans/{l.id}/review', headers=h1, json={}), 'review')
                ok(client.post(f'/api/v3/loans/{l.id}/approve', headers=h2, json={}), 'approve')
            if l.status == 'approved':
                ok(client.post(f'/api/v3/loans/{l.id}/disburse', headers=h1, json={'method': 'EcoCash', 'disbursement_date': (TODAY - timedelta(days=19 - k * 6)).isoformat(), 'reference': f"DSB{uuid.uuid4().hex[:8].upper()}"}), 'disburse')
            db.session.commit()
        stacked = apply(stacker, TODAY - timedelta(days=1), amount_factor=4)
        stats[stacked.ai_route] = stats.get(stacked.ai_route, 0) + 1

        for loan in Loan.query.filter(Loan.status.in_(('active', 'defaulted'))).all():
            accrue_penalties(loan)
        db.session.commit()

        print('Retraining the AI-Credit model with the observed loan outcomes...')
        metrics = ai_train_and_save(trigger='demo seed (synthetic + system outcomes)')
        reviewer.is_active = approver.is_active = False                      # the seeder accounts cannot be used to log in
        db.session.commit()

        total = Loan.query.join(Customer).filter(Customer.created_by == SEEDER).count()
        print(f"\nDone: {len(customers)} customers, {total} loans. AI routes at application: {stats}")
        print(f"Model: test AUC {metrics['champion']['auc']}, CV AUC {metrics['cv_auc']['mean']}, "
              f"system outcomes used: {metrics['sources']['system']}")


def as_date(value):
    return value.date() if isinstance(value, datetime) else value


def remove():
    from models import Journal, JournalLine
    with app.app_context():
        customers = Customer.query.filter_by(created_by=SEEDER).all()
        ids = [c.id for c in customers]
        if not ids:
            print('No demo portfolio found.')
            return
        loan_ids = [l.id for l in Loan.query.filter(Loan.customer_id.in_(ids)).all()]
        journals = Journal.query.filter(Journal.loan_id.in_(loan_ids)).all() if loan_ids else []
        for j in journals:
            JournalLine.query.filter_by(journal_id=j.id).delete()
            db.session.delete(j)
        Payment.query.filter(Payment.customer_id.in_(ids)).delete(synchronize_session=False)
        if loan_ids:
            PaymentSchedule.query.filter(PaymentSchedule.loan_id.in_(loan_ids)).delete(synchronize_session=False)
        Loan.query.filter(Loan.customer_id.in_(ids)).delete(synchronize_session=False)
        Document.query.filter(Document.customer_id.in_(ids)).delete(synchronize_session=False)
        CustomerTransfer.query.filter(CustomerTransfer.customer_id.in_(ids)).delete(synchronize_session=False)
        Customer.query.filter(Customer.id.in_(ids)).delete(synchronize_session=False)
        for spec in PRODUCTS:
            p = LoanProduct.query.filter_by(code=spec['code']).first()
            if p and not Loan.query.filter_by(product_id=p.id).first():
                db.session.delete(p)
        StaffUser.query.filter(StaffUser.username.in_(['demo.seeder', 'demo.approver'])).delete(synchronize_session=False)
        db.session.commit()
        print(f"Removed {len(ids)} demo customers and {len(loan_ids)} loans (audit-log entries are kept: the log is append-only).")


if __name__ == '__main__':
    remove() if '--remove' in sys.argv else seed()
