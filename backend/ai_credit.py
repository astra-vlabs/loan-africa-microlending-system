"""
Loan Africa AI-Credit engine (no Flask in here: wsgi_with_postgres.py calls these functions).

  1. Simulated MNO API   - EcoCash / airtime / location telemetry, HMAC-signed so stored values are tamper-evident
  2. Synthetic population - thin-file Zimbabwean borrowers drawn from a documented data-generating process
  3. Pipeline            - median / mode imputation, one-hot encoding, z-score scaling (StandardScaler)
  4. XGBoost             - probability of default (PD) with monotonic constraints, scaled to a 0-1000 score
  5. TreeSHAP            - exact per-applicant contributions (XGBoost's native SHAP), turned into reason codes
  6. Isolation Forest    - unsupervised fraud screen (synthetic identities, income inflation, loan stacking)
  7. Fairness            - disparate impact ratio and the four-fifths rule across gender, area and age group
  8. STP                 - straight-through processing: auto-approve, refer, block
  9. Risk                - ECL = PD x LGD x EAD, macro stress testing and a one-factor Monte Carlo loss model
"""

import difflib
import hashlib
import hmac
import json
import math
from datetime import datetime

import numpy as np
import pandas as pd

MODEL_VERSION = 'loan-africa-ai-credit-1.0'

NUMERIC_FEATURES = [
    'ecocash_txn_freq', 'ecocash_avg_balance', 'airtime_topup_freq', 'location_stability',
    'dti', 'net_income_usd', 'expense_ratio', 'term_months', 'amount_usd', 'age',
    'prior_loans', 'max_days_late', 'open_loans', 'documents_verified', 'currency_mismatch',
]
CATEGORICAL_FEATURES = ['employment_status']
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
EMPLOYMENT_TYPES = ['Permanent', 'Contract', 'Intern', 'Self-employed', 'Informal']
ALT_DATA = ['ecocash_txn_freq', 'ecocash_avg_balance', 'airtime_topup_freq', 'location_stability']

FEATURE_LABELS = {
    'ecocash_txn_freq': 'EcoCash transactions / month',
    'ecocash_avg_balance': 'EcoCash average balance (USD)',
    'airtime_topup_freq': 'Airtime top-ups / month',
    'location_stability': 'Location stability (%)',
    'dti': 'Debt-to-income ratio',
    'net_income_usd': 'Monthly income (USD)',
    'expense_ratio': 'Expenditure / income',
    'term_months': 'Loan tenure (months)',
    'amount_usd': 'Loan amount (USD)',
    'age': 'Age',
    'prior_loans': 'Previous loans',
    'max_days_late': 'Worst days late',
    'open_loans': 'Other open loans',
    'documents_verified': 'KYC documents verified',
    'currency_mismatch': 'Income / loan currency mismatch',
    'employment_status': 'Employment type',
}

# Reason-code wording: (when the feature lowers risk, when it raises risk)
REASON_TEXT = {
    'ecocash_txn_freq': ('High EcoCash transaction volume', 'Low EcoCash transaction volume'),
    'ecocash_avg_balance': ('Healthy EcoCash wallet balance', 'Thin EcoCash wallet balance'),
    'airtime_topup_freq': ('Consistent airtime top-ups', 'Irregular airtime top-ups'),
    'location_stability': ('Stable location pattern', 'Unstable location pattern (flight risk)'),
    'dti': ('Low debt-to-income ratio', 'High debt-to-income ratio'),
    'net_income_usd': ('Strong monthly income', 'Low monthly income'),
    'expense_ratio': ('Spending well below income', 'Spending close to income'),
    'term_months': ('Short loan tenure', 'Long loan tenure'),
    'amount_usd': ('Modest loan amount', 'Large loan amount'),
    'age': ('Age band with lower historical risk', 'Age band with higher historical risk'),
    'prior_loans': ('Proven repayment track record', 'Thin credit file'),
    'max_days_late': ('Clean repayment history', 'Past late payments'),
    'open_loans': ('No other open loans', 'Other open loans'),
    'documents_verified': ('KYC documents verified', 'KYC documents incomplete'),
    'currency_mismatch': ('Income and loan in the same currency', 'Income/loan currency mismatch (FX risk)'),
    'employment_status': ('{} employment', '{} employment'),
}

# +1: a higher value can only raise risk; -1: can only lower it. Guarantees that every tip we give is honest.
MONOTONE = {
    'ecocash_txn_freq': -1, 'ecocash_avg_balance': -1, 'airtime_topup_freq': -1, 'location_stability': -1,
    'dti': 1, 'net_income_usd': -1, 'expense_ratio': 1, 'max_days_late': 1, 'open_loans': 1,
    'documents_verified': -1, 'currency_mismatch': 1,
}

# 0-1000 scaling: 60 points to double the odds, 650 points at 9:1 good:bad odds (PD 10%)
PDO, ANCHOR_SCORE, ANCHOR_ODDS = 60.0, 650.0, 9.0
FACTOR = PDO / math.log(2)
OFFSET = ANCHOR_SCORE - FACTOR * math.log(ANCHOR_ODDS)

SCORE_BANDS = [  # floor, band, risk level, status tone
    (750, 'Excellent', 'Very low risk', 'good'),
    (650, 'Good', 'Low risk', 'good'),
    (550, 'Fair', 'Moderate risk', 'warning'),
    (450, 'Weak', 'High risk', 'serious'),
    (0, 'Poor', 'Very high risk', 'critical'),
]

DEFAULT_POLICY = {
    'enabled': True,
    'auto_approve_min_score': 700,     # straight-through approval at or above this score...
    'max_auto_amount_usd': 1500,       # ...for loans up to this amount
    'min_documents_verified': 0,       # KYC documents that must be verified for STP
    'approval_cutoff': 600,            # model "approve" line used for fairness and validation
    'decline_below': 480,              # below this the engine recommends a decline (a human confirms)
    'fraud_blocks_stp': True,
    'lgd_unsecured': 0.65,
}

URBAN_CENTRES = {
    'harare', 'bulawayo', 'chitungwiza', 'mutare', 'gweru', 'kwekwe', 'kadoma', 'masvingo', 'chinhoyi',
    'marondera', 'norton', 'ruwa', 'bindura', 'beitbridge', 'victoria falls', 'hwange', 'kariba', 'redcliff',
    'zvishavane', 'chegutu', 'rusape', 'gwanda', 'epworth', 'karoi', 'chiredzi', 'shurugwi', 'plumtree',
}


def area_for(city, explicit=None):
    if explicit in ('Urban', 'Rural'):
        return explicit
    return 'Urban' if (city or '').strip().lower() in URBAN_CENTRES else 'Rural'


def gender_for(explicit=None, title=None):
    if explicit in ('Female', 'Male'):
        return explicit
    return {'mr': 'Male', 'mrs': 'Female', 'miss': 'Female', 'ms': 'Female'}.get((title or '').strip().lower().rstrip('.'))


def age_group(age):
    if age is None or (isinstance(age, float) and math.isnan(age)) or age <= 0:
        return None
    return 'Youth (18-24)' if age < 25 else 'Adult (25+)'


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-z))


def to_score(pd_value):
    p = float(np.clip(pd_value, 1e-4, 1 - 1e-4))
    return int(round(float(np.clip(OFFSET + FACTOR * math.log((1 - p) / p), 0, 1000))))


def scores_from_pd(pds):
    p = np.clip(np.asarray(pds, dtype=float), 1e-4, 1 - 1e-4)
    return np.clip(np.round(OFFSET + FACTOR * np.log((1 - p) / p)), 0, 1000).astype(int)


def band_for(score):
    for floor, band, level, tone in SCORE_BANDS:
        if score >= floor:
            return {'band': band, 'risk_level': level, 'tone': tone}
    return {'band': 'Poor', 'risk_level': 'Very high risk', 'tone': 'critical'}


def annuity(principal, monthly_rate, months):
    principal, months = np.asarray(principal, dtype=float), np.asarray(months, dtype=float)
    return principal * monthly_rate / (1 - (1 + monthly_rate) ** -months)


# ============================================================================
# 1. SIMULATED MNO (MOBILE NETWORK OPERATOR) API
# ============================================================================

TXN_BASE = {'Permanent': 30, 'Contract': 34, 'Intern': 20, 'Self-employed': 58, 'Informal': 52}
INCOME_MEDIAN = {'Permanent': 430, 'Contract': 340, 'Intern': 170, 'Self-employed': 360, 'Informal': 230}
INCOME_SIGMA = {'Permanent': 0.35, 'Contract': 0.4, 'Intern': 0.3, 'Self-employed': 0.6, 'Informal': 0.55}


def simulate_telemetry(rng, employment, income_usd, area, discipline):
    """Vectorised telemetry for n subscribers. discipline is the latent financial behaviour (N(0,1))."""
    employment = np.asarray(employment)
    n = len(employment)
    income_usd = np.asarray(income_usd, dtype=float)
    urban = np.asarray(area) == 'Urban'
    d = np.clip(np.asarray(discipline, dtype=float), -2.5, 2.5)
    base = np.array([TXN_BASE.get(e, 32) for e in employment], dtype=float)
    txn = rng.poisson(base * np.where(urban, 1.15, 0.8) * np.exp(0.2 * d + rng.normal(0, 0.28, n)))
    balance = income_usd * 0.3 * np.exp(0.38 * d + rng.normal(0, 0.42, n))
    airtime = rng.poisson(np.clip(7.5 + 2.4 * d, 0.6, None) * np.where(urban, 1.1, 0.85))
    a = np.clip(np.where(urban, 6.6, 8.8) + 1.6 * d, 1.0, None)
    stability = 100 * rng.beta(a, 2.2)
    return {
        'ecocash_txn_freq': txn.astype(float),
        'ecocash_avg_balance': np.round(balance, 2),
        'airtime_topup_freq': airtime.astype(float),
        'location_stability': np.round(stability, 1),
    }


def _np_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return str(o)


def to_json(obj):
    return json.dumps(obj, default=_np_default)


def _canonical(values):
    core = {k: float(values[k]) for k in ALT_DATA}
    return json.dumps(core, sort_keys=True, separators=(',', ':'))


def sign_telemetry(values, secret):
    return hmac.new(secret.encode(), _canonical(values).encode(), hashlib.sha256).hexdigest()


def verify_telemetry(values, signature, secret):
    if not signature or any(values.get(k) is None for k in ALT_DATA):
        return False
    return hmac.compare_digest(sign_telemetry(values, secret), signature)


def fetch_mno_telemetry(national_id, phone, employment, income_usd, area, secret):
    """
    Pretend call to the operator's API. Deterministic per subscriber (seeded from ID + MSISDN), so the
    same person always gets the same reading. The result is signed; the UI shows it read-only.
    """
    seed = int(hashlib.sha256(f"{national_id}|{phone}".encode()).hexdigest()[:12], 16)
    rng = np.random.default_rng(seed)
    discipline = rng.normal(0, 1)
    employment = employment if employment in EMPLOYMENT_TYPES else 'Informal'
    income = float(income_usd) if income_usd and income_usd > 0 else INCOME_MEDIAN[employment]
    t = simulate_telemetry(rng, [employment], [income], [area], [discipline])
    # Normalise to the precision we store, so the signature verifies after a database round trip
    values = {'ecocash_txn_freq': float(int(t['ecocash_txn_freq'][0])),
              'ecocash_avg_balance': round(float(t['ecocash_avg_balance'][0]), 2),
              'airtime_topup_freq': float(int(t['airtime_topup_freq'][0])),
              'location_stability': round(float(t['location_stability'][0]), 1)}
    history = []
    months = pd.date_range(end=pd.Timestamp.today().normalize(), periods=6, freq='MS')
    for m in months:
        history.append({
            'month': m.strftime('%Y-%m'),
            'txn': int(rng.poisson(max(values['ecocash_txn_freq'], 0.5))),
            'balance': round(values['ecocash_avg_balance'] * float(np.exp(rng.normal(0, 0.16))), 2),
            'airtime': int(rng.poisson(max(values['airtime_topup_freq'], 0.3))),
        })
    digits = ''.join(ch for ch in (phone or '') if ch.isdigit())
    return {
        **values,
        'history': history,
        'network': 'Econet Wireless · EcoCash (simulated API)',
        'msisdn': (f"+{digits[:3]} ••• ••{digits[-3:]}" if len(digits) >= 6 else 'unknown'),
        'fetched_at': datetime.utcnow().isoformat(timespec='seconds') + 'Z',
        'signature': sign_telemetry(values, secret),
    }


# ============================================================================
# 2. SYNTHETIC POPULATION (documented data-generating process)
# ============================================================================

EMP_EFFECT = {'Permanent': -0.45, 'Contract': -0.1, 'Intern': 0.3, 'Self-employed': 0.1, 'Informal': 0.25}


def true_logit(df):
    """The 'ground truth' risk behind the synthetic population. The model never sees this."""
    emp = df['employment_status'].map(EMP_EFFECT).fillna(0.15)
    return (2.6 * (df['dti'] - 0.35)
            - 0.022 * (df['ecocash_txn_freq'] - 35).clip(-35, 80)
            - 0.45 * np.log((df['ecocash_avg_balance'] + 5) / 120)
            - 0.08 * (df['airtime_topup_freq'] - 8)
            - 0.03 * (df['location_stability'] - 75)
            + 1.4 * (df['expense_ratio'].fillna(0.65) - 0.65)
            + 0.03 * (df['term_months'] - 12)
            + 0.03 * df['max_days_late'].clip(0, 90)
            + 0.4 * df['open_loans']
            - 0.12 * np.minimum(df['prior_loans'], 4) * (df['max_days_late'] == 0)
            + emp
            - 0.12 * df['documents_verified']
            + 0.35 * (df['age'] < 23) - 0.1 * ((df['age'] >= 30) & (df['age'] <= 50))
            + 0.3 * df['currency_mismatch']
            - 0.25 * np.log(df['net_income_usd'].clip(40, None) / 300)
            # Threshold effects seen in real portfolios (what a linear scorecard cannot capture)
            + 2.2 * (df['dti'] - 0.5).clip(lower=0)                                   # affordability cliff
            + 0.9 * (df['ecocash_avg_balance'] < 25)                                   # no liquidity buffer
            + 0.045 * (55 - df['location_stability']).clip(lower=0)                    # flight-risk threshold
            + 0.6 * ((df['employment_status'] == 'Informal') & (df['ecocash_txn_freq'] < 15))   # dormant trader
            # Interactions: the same input means different risk in different contexts
            + 1.2 * ((df['dti'] > 0.4) & df['employment_status'].isin(['Informal', 'Self-employed']))  # irregular income can't carry high DTI
            + 0.8 * ((df['prior_loans'] == 0) & (df['age'] < 25))                                    # young and no track record
            - 0.6 * ((df['ecocash_txn_freq'] > 60) & (df['location_stability'] > 80))               # established, rooted trader
            + 0.7 * ((df['term_months'] >= 18) & (df['expense_ratio'].fillna(0.65) > 0.8)))         # long loan, no slack


def draw_profiles(rng, n):
    gender = rng.choice(['Female', 'Male'], n, p=[0.52, 0.48])
    area = rng.choice(['Urban', 'Rural'], n, p=[0.62, 0.38])
    emp_urban = rng.choice(EMPLOYMENT_TYPES, n, p=[0.30, 0.20, 0.06, 0.18, 0.26])
    emp_rural = rng.choice(EMPLOYMENT_TYPES, n, p=[0.16, 0.12, 0.04, 0.22, 0.46])
    employment = np.where(area == 'Urban', emp_urban, emp_rural)
    age = np.clip(np.round(rng.triangular(18, 33, 66, n)), 18, 65)
    median = np.array([INCOME_MEDIAN[e] for e in employment])
    sigma = np.array([INCOME_SIGMA[e] for e in employment])
    income = median * np.exp(rng.normal(0, sigma)) * np.where(area == 'Rural', 0.82, 1.0) * np.where(gender == 'Female', 0.93, 1.0)
    income = np.round(np.clip(income, 60, 4000), 2)
    discipline = rng.normal(0, 1, n)
    return gender, area, employment, age, income, discipline


def generate_population(n=6000, seed=42, fraud_rate=0.03, base_default_rate=0.17):
    rng = np.random.default_rng(seed)
    gender, area, employment, age, income, discipline = draw_profiles(rng, n)
    tele = simulate_telemetry(rng, employment, income, area, discipline)
    df = pd.DataFrame({'gender': gender, 'area_type': area, 'employment_status': employment, 'age': age,
                       'net_income_usd': income, **tele})
    df['expense_ratio'] = np.round(np.clip(rng.beta(6, 3.4, n) - 0.06 * discipline, 0.2, 1.3), 3)
    df['term_months'] = rng.choice([3, 6, 9, 12, 18, 24], n, p=[0.1, 0.22, 0.12, 0.3, 0.14, 0.12])
    df['amount_usd'] = np.round(np.clip(income * rng.uniform(0.8, 4.5, n), 50, 6000) / 10) * 10
    df['open_loans'] = rng.poisson(0.32 + 0.25 * (discipline < -1), n)
    df['prior_loans'] = rng.poisson(1.1, n)
    late_draw = rng.exponential(np.clip(9 - 3 * discipline, 2, None))
    on_time = rng.random(n) < np.clip(0.62 + 0.12 * discipline, 0.15, 0.95)
    df['max_days_late'] = np.where(df['prior_loans'] > 0, np.where(on_time, 0, np.round(late_draw)), 0)
    existing = df['open_loans'] * income * rng.uniform(0.06, 0.14, n)
    df['dti'] = np.round((annuity(df['amount_usd'] * 1.02, 0.06, df['term_months']) + existing) / income, 4)
    df['documents_verified'] = rng.choice(5, n, p=[0.08, 0.07, 0.15, 0.25, 0.45])
    df['currency_mismatch'] = (rng.random(n) < 0.15).astype(int)
    df['is_fraud'] = 0

    # Fraud archetypes (the Isolation Forest never sees this label; it is only used to evaluate it)
    n_fraud = int(n * fraud_rate)
    idx = rng.choice(n, n_fraud, replace=False)
    kinds = rng.choice(['synthetic_identity', 'income_inflation', 'loan_stacking'], n_fraud)
    for i, kind in zip(idx, kinds):
        if kind == 'synthetic_identity':
            df.loc[i, ['ecocash_txn_freq', 'ecocash_avg_balance', 'airtime_topup_freq', 'location_stability']] = [
                rng.integers(0, 4), round(rng.uniform(0, 8), 2), rng.integers(0, 2), round(rng.uniform(2, 22), 1)]
            df.loc[i, 'net_income_usd'] = round(rng.uniform(900, 2500), 2)
            df.loc[i, 'documents_verified'] = 4
        elif kind == 'income_inflation':
            df.loc[i, 'net_income_usd'] = round(df.loc[i, 'net_income_usd'] * rng.uniform(5, 9), 2)
            df.loc[i, 'dti'] = round(df.loc[i, 'dti'] / 6, 4)
            df.loc[i, 'expense_ratio'] = round(rng.uniform(0.15, 0.3), 3)
        else:
            df.loc[i, 'open_loans'] = rng.integers(4, 8)
            df.loc[i, 'prior_loans'] = 0
            df.loc[i, 'amount_usd'] = round(df.loc[i, 'net_income_usd'] * rng.uniform(5, 8) / 10) * 10
        df.loc[i, 'is_fraud'] = 1

    # Labels: calibrate the intercept so the population default rate matches base_default_rate
    z = true_logit(df).to_numpy() + rng.normal(0, 0.5, n)
    lo, hi = -10.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if sigmoid(z + mid).mean() > base_default_rate:
            hi = mid
        else:
            lo = mid
    p = sigmoid(z + (lo + hi) / 2)
    p = np.where(df['is_fraud'] == 1, 0.85, p)
    df['true_pd'] = np.round(p, 4)
    df['defaulted'] = (rng.random(n) < p).astype(int)

    # Real data is messy: knock out some values so the imputation step has work to do
    for col, rate in (('expense_ratio', 0.06), ('location_stability', 0.04), ('ecocash_avg_balance', 0.02)):
        df.loc[rng.random(n) < rate, col] = np.nan
    df.loc[rng.random(n) < 0.03, 'employment_status'] = None
    df['age_group'] = df['age'].map(age_group)
    return df


# ============================================================================
# 3-6. TRAINING: pipeline, XGBoost, baseline, Isolation Forest, evaluation
# ============================================================================

def _original_feature(name):
    """Map a transformed column name (num__dti, cat__employment_status_Informal) back to its feature."""
    name = name.split('__', 1)[-1]
    for f in CATEGORICAL_FEATURES:
        if name.startswith(f + '_') or name == f:
            return f
    return name


def build_preprocessor():
    from sklearn.compose import ColumnTransformer
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    return ColumnTransformer([
        ('num', Pipeline([('impute', SimpleImputer(strategy='median')), ('zscore', StandardScaler())]), NUMERIC_FEATURES),
        ('cat', Pipeline([('impute', SimpleImputer(strategy='constant', fill_value='Unknown')),
                          ('onehot', OneHotEncoder(handle_unknown='ignore', sparse_output=False))]), CATEGORICAL_FEATURES),
    ])


def fraud_matrix(df):
    """Ratio features where fraud shows up as an inconsistency, not just an extreme value."""
    inc = df['net_income_usd'].astype(float).clip(lower=1)
    bal = df['ecocash_avg_balance'].astype(float).fillna(df['ecocash_avg_balance'].median() if len(df) > 1 else 50)
    stab = df['location_stability'].astype(float).fillna(75)
    return pd.DataFrame({
        'log_income': np.log1p(inc),
        'income_to_wallet': np.log((inc + 1) / (bal + 1)),
        'txn_per_100_income': df['ecocash_txn_freq'].astype(float) / (inc / 100 + 1),
        'airtime': df['airtime_topup_freq'].astype(float),
        'location_stability': stab,
        'open_loans': df['open_loans'].astype(float),
        'amount_to_income': df['amount_usd'].astype(float) / inc,
        'dti': df['dti'].astype(float),
    })


FRAUD_SIGNALS = {
    'income_to_wallet': ('high', 'Declared income is far above what the mobile-money wallet supports (possible income inflation)'),
    'txn_per_100_income': ('low', 'Very little mobile-money activity for the declared income'),
    'location_stability': ('low', 'Unstable or brand-new network footprint (possible synthetic identity)'),
    'airtime': ('low', 'Almost no airtime history on the line'),
    'open_loans': ('high', 'Several concurrent loans (possible loan stacking)'),
    'amount_to_income': ('high', 'Requested amount is unusually large relative to income'),
    'log_income': ('high', 'Declared income is an outlier for this segment'),
    'dti': ('low', 'Debt-to-income looks implausibly low for the amount requested'),
}


def _curve(x, y, points=80):
    x, y = np.asarray(x), np.asarray(y)
    if len(x) > points:
        keep = np.unique(np.linspace(0, len(x) - 1, points).astype(int))
        x, y = x[keep], y[keep]
    return [{'x': round(float(a), 4), 'y': round(float(b), 4)} for a, b in zip(x, y)]


def evaluate(y, p, cutoff_score):
    from sklearn.calibration import calibration_curve
    from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss, confusion_matrix,
                                 f1_score, log_loss, precision_recall_curve, precision_score, recall_score,
                                 roc_auc_score, roc_curve)
    y = np.asarray(y)
    p = np.asarray(p)
    scores = scores_from_pd(p)
    pred_bad = (scores < cutoff_score).astype(int)
    fpr, tpr, _ = roc_curve(y, p)
    prec, rec, _ = precision_recall_curve(y, p)
    auc = roc_auc_score(y, p)
    frac_pos, mean_pred = calibration_curve(y, p, n_bins=10, strategy='quantile')
    tn, fp, fn, tp = confusion_matrix(y, pred_bad, labels=[0, 1]).ravel()

    # KS: biggest gap between the cumulative score distributions of good and bad loans
    order = np.argsort(scores)
    s_sorted, y_sorted = scores[order], y[order]
    cum_bad = np.cumsum(y_sorted) / max(y_sorted.sum(), 1)
    cum_good = np.cumsum(1 - y_sorted) / max((1 - y_sorted).sum(), 1)
    gap = cum_bad - cum_good
    ks_i = int(np.argmax(gap))
    ks_curve = _curve(s_sorted, cum_bad, 60)
    ks_good = _curve(s_sorted, cum_good, 60)

    # Gains / lift by decile (riskiest first)
    order_desc = np.argsort(-p)
    deciles = np.array_split(order_desc, 10)
    total_bad = max(y.sum(), 1)
    gains, captured = [], 0
    for i, chunk in enumerate(deciles, start=1):
        bad = int(y[chunk].sum())
        captured += bad
        gains.append({'decile': i, 'bad_rate': round(bad / len(chunk), 4), 'cum_bad_captured': round(captured / total_bad, 4),
                      'lift': round((bad / len(chunk)) / (total_bad / len(y)), 3)})

    # Score distribution of good vs bad loans
    edges = np.arange(200, 951, 50)
    hist = []
    for lo in edges[:-1]:
        hi = lo + 50
        m = (scores >= lo) & (scores < hi) if hi < 950 else (scores >= lo)
        hist.append({'bin': f'{lo}', 'from': int(lo), 'to': int(hi), 'good': int(((y == 0) & m).sum()), 'bad': int(((y == 1) & m).sum())})

    return {
        'auc': round(float(auc), 4), 'gini': round(float(2 * auc - 1), 4), 'ks': round(float(gap[ks_i]), 4),
        'ks_score': int(s_sorted[ks_i]), 'brier': round(float(brier_score_loss(y, p)), 4),
        'log_loss': round(float(log_loss(y, np.clip(p, 1e-6, 1 - 1e-6))), 4),
        'avg_precision': round(float(average_precision_score(y, p)), 4),
        'accuracy': round(float(accuracy_score(y, pred_bad)), 4),
        'precision': round(float(precision_score(y, pred_bad, zero_division=0)), 4),
        'recall': round(float(recall_score(y, pred_bad, zero_division=0)), 4),
        'f1': round(float(f1_score(y, pred_bad, zero_division=0)), 4),
        'confusion': {'tn': int(tn), 'fp': int(fp), 'fn': int(fn), 'tp': int(tp)},
        'roc': _curve(fpr, tpr), 'pr': _curve(rec, prec),
        'calibration': [{'predicted': round(float(a), 4), 'observed': round(float(b), 4)} for a, b in zip(mean_pred, frac_pos)],
        'ks_curve': {'bad': ks_curve, 'good': ks_good}, 'gains': gains, 'score_hist': hist,
    }


def disparate_impact(groups, approved, privileged, unprivileged, good=None):
    groups = np.asarray(groups)
    approved = np.asarray(approved).astype(bool)
    out = {'privileged': privileged, 'unprivileged': unprivileged, 'groups': []}
    rates = {}
    for g in (privileged, unprivileged):
        m = groups == g
        n = int(m.sum())
        rate = float(approved[m].mean()) if n else None
        tpr = float(approved[m & (np.asarray(good) == 1)].mean()) if good is not None and (m & (np.asarray(good) == 1)).sum() else None
        rates[g] = rate
        out['groups'].append({'group': g, 'n': n, 'approval_rate': round(rate, 4) if rate is not None else None,
                              'tpr_good_payers': round(tpr, 4) if tpr is not None else None})
    if rates.get(privileged) and rates.get(unprivileged) is not None:
        dir_ = rates[unprivileged] / rates[privileged]
        out['dir'] = round(dir_, 4)
        out['passes_four_fifths'] = bool(dir_ >= 0.8)
    else:
        out['dir'], out['passes_four_fifths'] = None, None
    tprs = [g['tpr_good_payers'] for g in out['groups'] if g['tpr_good_payers'] is not None]
    out['equal_opportunity_gap'] = round(abs(tprs[0] - tprs[1]), 4) if len(tprs) == 2 else None
    return out


FAIRNESS_AXES = [  # attribute, privileged (reference) group, unprivileged group
    ('gender', 'Male', 'Female'),
    ('area_type', 'Urban', 'Rural'),
    ('age_group', 'Adult (25+)', 'Youth (18-24)'),
]


def fairness_report(df, approved, good=None):
    return [{'attribute': attr, **disparate_impact(df[attr].to_numpy(), approved, priv, unpriv, good)}
            for attr, priv, unpriv in FAIRNESS_AXES if attr in df]


def train(population, policy=None, extra_rows=None, seed=42, cv_folds=5):
    """Fit the full stack. Returns (bundle for joblib, metrics for the AI Lab)."""
    import xgboost as xgb
    from sklearn.base import clone
    from sklearn.ensemble import IsolationForest
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler

    policy = {**DEFAULT_POLICY, **(policy or {})}
    df = population.copy()
    sources = {'synthetic': int(len(df)), 'system': 0}
    if extra_rows is not None and len(extra_rows):
        sources['system'] = int(len(extra_rows))
        df = pd.concat([df, extra_rows], ignore_index=True)
    df['age_group'] = df['age'].map(age_group)

    full_train, full_test = train_test_split(df, test_size=0.25, stratify=df['defaulted'], random_state=seed)

    # Layer 1: Isolation Forest on consistency ratios (unsupervised; is_fraud is only used to grade it)
    fm_tr = fraud_matrix(full_train)
    f_scaler = StandardScaler().fit(fm_tr)
    iforest = IsolationForest(n_estimators=300, contamination=0.035, random_state=seed).fit(f_scaler.transform(fm_tr))
    flag_tr = iforest.predict(f_scaler.transform(fm_tr)) == -1
    fm_te = fraud_matrix(full_test)
    flag_te = iforest.predict(f_scaler.transform(fm_te)) == -1
    anomaly = -iforest.score_samples(f_scaler.transform(fm_te))

    # Layer 2: the credit model learns creditworthiness from applicants who pass the fraud screen
    train_df, test_df = full_train[~flag_tr], full_test[~flag_te]
    X_tr, y_tr = train_df[FEATURES], train_df['defaulted'].to_numpy()
    X_te, y_te = test_df[FEATURES], test_df['defaulted'].to_numpy()

    pre = build_preprocessor()
    Xt_tr = pre.fit_transform(X_tr)
    Xt_te = pre.transform(X_te)
    names = list(pre.get_feature_names_out())
    constraints = tuple(MONOTONE.get(_original_feature(n), 0) for n in names)

    # Hyper-parameters picked by a validation sweep (depth 2-4, learning rate 0.02-0.05, with/without constraints)
    params = dict(n_estimators=600, max_depth=3, learning_rate=0.03, subsample=0.85, colsample_bytree=0.8,
                  min_child_weight=2, reg_lambda=1.5, eval_metric='logloss', random_state=seed,
                  n_jobs=2, monotone_constraints=constraints, tree_method='hist')
    model = xgb.XGBClassifier(**params)
    model.fit(Xt_tr, y_tr)
    baseline = LogisticRegression(max_iter=3000, C=0.5).fit(Xt_tr, y_tr)

    folds = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=seed)
    cv = cross_val_score(Pipeline([('pre', build_preprocessor()), ('xgb', clone(model))]), X_tr, y_tr,
                         cv=folds, scoring='roc_auc')
    cv_lr = cross_val_score(Pipeline([('pre', build_preprocessor()), ('lr', clone(baseline))]), X_tr, y_tr,
                            cv=folds, scoring='roc_auc')

    p_xgb = model.predict_proba(Xt_te)[:, 1]
    p_lr = baseline.predict_proba(Xt_te)[:, 1]
    cutoff = policy['approval_cutoff']
    m_xgb, m_lr = evaluate(y_te, p_xgb, cutoff), evaluate(y_te, p_lr, cutoff)

    # End to end on the whole hold-out set: fraud-flagged applicants are treated as declined / high risk
    from sklearn.metrics import roc_auc_score
    p_all = model.predict_proba(pre.transform(full_test[FEATURES]))[:, 1]
    p_system = np.where(flag_te, np.maximum(p_all, 0.99), p_all)
    y_all = full_test['defaulted'].to_numpy()
    end_to_end = {'auc_credit_model_only': round(float(roc_auc_score(y_all, p_all)), 4),
                  'auc_with_fraud_layer': round(float(roc_auc_score(y_all, p_system)), 4),
                  'screened_out': int(flag_te.sum()), 'rows': int(len(full_test))}

    # SHAP (exact TreeSHAP via XGBoost) on the test set
    booster = model.get_booster()
    contribs = booster.predict(xgb.DMatrix(Xt_te), pred_contribs=True)
    phi = aggregate_contribs(contribs[:, :-1], names)
    mean_abs = {f: float(np.abs(phi[f]).mean()) for f in FEATURES}
    total = sum(mean_abs.values()) or 1
    importance = sorted([{'feature': f, 'label': FEATURE_LABELS[f], 'mean_abs_shap': round(v, 4),
                          'mean_abs_points': round(v * FACTOR, 1), 'share': round(v / total, 4),
                          'alt_data': f in ALT_DATA} for f, v in mean_abs.items()], key=lambda r: -r['mean_abs_shap'])
    rng = np.random.default_rng(seed)
    sample = rng.choice(len(test_df), min(260, len(test_df)), replace=False)
    beeswarm = []
    for item in importance[:10]:
        f = item['feature']
        raw = test_df[f].to_numpy()[sample]
        if f in NUMERIC_FEATURES:
            vals = pd.Series(raw, dtype=float)
            pct = vals.rank(pct=True).fillna(0.5).to_numpy()
        else:
            pct = np.full(len(sample), np.nan)
        beeswarm.append({'feature': f, 'label': FEATURE_LABELS[f], 'points': [
            {'shap': round(float(phi[f][i]), 4), 'value_pct': None if np.isnan(v) else round(float(v), 3),
             'value': (None if raw[k] is None or (isinstance(raw[k], float) and np.isnan(raw[k])) else
                       (round(float(raw[k]), 2) if f in NUMERIC_FEATURES else str(raw[k])))}
            for k, (i, v) in enumerate(zip(sample, pct))]})
    dependence = []
    for item in [r for r in importance if r['feature'] in NUMERIC_FEATURES][:4]:
        f = item['feature']
        xs = test_df[f].to_numpy(dtype=float)[sample]
        dependence.append({'feature': f, 'label': FEATURE_LABELS[f], 'points': [
            {'x': round(float(x), 3), 'shap_points': round(float(-phi[f][i] * FACTOR), 1)}
            for x, i in zip(xs, sample) if not np.isnan(x)]})

    flags = flag_te
    truth = full_test['is_fraud'].fillna(0).to_numpy().astype(bool) if 'is_fraud' in full_test else np.zeros(len(full_test), bool)
    tp = int((flags & truth).sum())
    fraud_eval = {
        'flagged': int(flags.sum()), 'flag_rate': round(float(flags.mean()), 4), 'injected_fraud': int(truth.sum()),
        'caught': tp, 'precision': round(tp / max(int(flags.sum()), 1), 4), 'recall': round(tp / max(int(truth.sum()), 1), 4),
        'hist': _anomaly_hist(anomaly, truth),
        'threshold': round(float(-iforest.offset_), 4),
    }
    fraud_ref = {'median': fm_tr.median().to_dict(), 'iqr': (fm_tr.quantile(0.75) - fm_tr.quantile(0.25)).replace(0, 1).to_dict()}

    # Fairness on the whole hold-out set, using the system decision (fraud flag or score below cutoff = not approved)
    approved = (scores_from_pd(p_all) >= cutoff) & ~flag_te
    fairness = fairness_report(full_test, approved, good=(y_all == 0).astype(int))

    # Data profile (EDA) and preprocessing audit
    missing = {c: int(population[c].isna().sum()) for c in FEATURES if population[c].isna().any()}
    corr = population[NUMERIC_FEATURES].corr(method='spearman').round(3)
    segments = []
    for col in ('employment_status', 'area_type', 'gender'):
        for key, grp in population.groupby(col):
            segments.append({'attribute': col, 'segment': key, 'n': int(len(grp)),
                             'default_rate': round(float(grp['defaulted'].mean()), 4)})
    reference = {f: {q: round(float(population[f].quantile(q / 100)), 4) for q in (10, 25, 50, 75, 90)}
                 for f in NUMERIC_FEATURES}
    train_scores = scores_from_pd(model.predict_proba(Xt_tr)[:, 1])
    psi_edges = [int(v) for v in np.unique(np.percentile(train_scores, np.arange(10, 100, 10)))]

    metrics = {
        'version': MODEL_VERSION, 'trained_at': datetime.utcnow().isoformat(timespec='seconds') + 'Z',
        'rows': int(len(df)), 'train_rows': int(len(train_df)), 'test_rows': int(len(test_df)), 'sources': sources,
        'screened_out_train': int(flag_tr.sum()), 'end_to_end': end_to_end,
        'default_rate': round(float(df['defaulted'].mean()), 4), 'features': [{'feature': f, 'label': FEATURE_LABELS[f],
                                                                              'type': 'categorical' if f in CATEGORICAL_FEATURES else 'numeric',
                                                                              'alt_data': f in ALT_DATA, 'monotone': MONOTONE.get(f, 0)} for f in FEATURES],
        'params': {k: v for k, v in params.items() if k != 'monotone_constraints'},
        'cv_auc': {'mean': round(float(cv.mean()), 4), 'std': round(float(cv.std()), 4), 'folds': [round(float(v), 4) for v in cv]},
        'cv_auc_challenger': {'mean': round(float(cv_lr.mean()), 4), 'std': round(float(cv_lr.std()), 4),
                              'folds': [round(float(v), 4) for v in cv_lr]},
        'champion': {'name': 'XGBoost (monotonic)', **m_xgb}, 'challenger': {'name': 'Logistic regression', **m_lr},
        'importance': importance, 'beeswarm': beeswarm, 'dependence': dependence,
        'fraud': fraud_eval, 'fairness': fairness,
        'preprocessing': {'missing_imputed': missing, 'numeric': NUMERIC_FEATURES, 'categorical': CATEGORICAL_FEATURES,
                          'one_hot_columns': [n.split('__', 1)[-1] for n in names if n.startswith('cat__')],
                          'transformed_width': len(names)},
        'eda': {'correlation': {'features': NUMERIC_FEATURES, 'matrix': corr.values.tolist()}, 'segments': segments},
        'scaling': {'pdo': PDO, 'anchor_score': ANCHOR_SCORE, 'anchor_odds': ANCHOR_ODDS,
                    'factor': round(FACTOR, 3), 'offset': round(OFFSET, 3)},
        'bands': [{'from': f, 'band': b, 'risk_level': lvl, 'tone': t} for f, b, lvl, t in SCORE_BANDS],
        'policy_at_training': policy,
    }
    bundle = {'version': MODEL_VERSION, 'pre': pre, 'xgb': model, 'baseline': baseline, 'names': names,
              'iforest': iforest, 'fraud_scaler': f_scaler, 'fraud_ref': fraud_ref, 'reference': reference,
              'psi_edges': psi_edges, 'psi_expected': _bucket_shares(train_scores, psi_edges),
              'base_value': float(contribs[0, -1]), 'trained_at': metrics['trained_at']}
    return bundle, metrics


def _anomaly_hist(anomaly, truth, bins=24):
    edges = np.linspace(float(anomaly.min()), float(anomaly.max()), bins + 1)
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (anomaly >= lo) & (anomaly <= hi)
        out.append({'from': round(float(lo), 3), 'genuine': int((m & ~truth).sum()), 'fraud': int((m & truth).sum())})
    return out


def _bucket_shares(scores, edges):
    idx = np.searchsorted(edges, scores, side='right')
    counts = np.bincount(idx, minlength=len(edges) + 1).astype(float)
    return (counts / max(counts.sum(), 1)).round(5).tolist()


def psi(bundle, live_scores):
    """Population stability index of live scores against the training distribution."""
    if not len(live_scores):
        return None
    expected = np.clip(np.asarray(bundle['psi_expected']), 1e-4, None)
    actual = np.clip(np.asarray(_bucket_shares(np.asarray(live_scores), bundle['psi_edges'])), 1e-4, None)
    return round(float(((actual - expected) * np.log(actual / expected)).sum()), 4)


def aggregate_contribs(contribs, names):
    """Sum one-hot columns back into their original feature."""
    contribs = np.atleast_2d(contribs)
    out = {f: np.zeros(contribs.shape[0]) for f in FEATURES}
    for j, n in enumerate(names):
        out[_original_feature(n)] += contribs[:, j]
    return out


# ============================================================================
# SCORING ONE APPLICANT
# ============================================================================

def _frame(features_list):
    rows = []
    for f in features_list:
        row = {k: f.get(k) for k in FEATURES}
        for k in NUMERIC_FEATURES:
            row[k] = np.nan if row[k] is None else float(row[k])
        rows.append(row)
    return pd.DataFrame(rows, columns=FEATURES)


def predict_pd(bundle, features_list):
    Xt = bundle['pre'].transform(_frame(features_list))
    return bundle['xgb'].predict_proba(Xt)[:, 1]


def fraud_check(bundle, features):
    fm = fraud_matrix(_frame([features]).assign(ecocash_avg_balance=lambda d: d['ecocash_avg_balance'].fillna(0)))
    z = bundle['fraud_scaler'].transform(fm)
    anomaly = float(-bundle['iforest'].score_samples(z)[0])
    suspected = bool(bundle['iforest'].predict(z)[0] == -1)
    signals = []
    med, iqr = bundle['fraud_ref']['median'], bundle['fraud_ref']['iqr']
    for col, (direction, text) in FRAUD_SIGNALS.items():
        dev = (float(fm[col].iloc[0]) - med[col]) / (iqr[col] or 1)
        strength = dev if direction == 'high' else -dev
        if strength > 1.5:
            signals.append({'signal': col, 'strength': round(strength, 2), 'text': text})
    signals.sort(key=lambda s: -s['strength'])
    return {'suspected': suspected, 'anomaly_score': round(anomaly, 4),
            'threshold': round(float(-bundle['iforest'].offset_), 4), 'signals': signals[:3]}


def explain(bundle, features):
    import xgboost as xgb
    Xt = bundle['pre'].transform(_frame([features]))
    contribs = bundle['xgb'].get_booster().predict(xgb.DMatrix(Xt), pred_contribs=True)[0]
    phi = {f: float(v[0]) for f, v in aggregate_contribs(contribs[:-1], bundle['names']).items()}
    base = float(contribs[-1])
    drivers = []
    for f, v in phi.items():
        if abs(v) < 1e-6:
            continue
        good_text, bad_text = REASON_TEXT[f]
        val = features.get(f)
        text = (good_text if v < 0 else bad_text)
        if f == 'employment_status':
            text = text.format(val or 'Unknown')
        drivers.append({'feature': f, 'label': FEATURE_LABELS[f], 'value': val, 'shap': round(v, 4),
                        'points': round(-v * FACTOR, 1), 'direction': 'positive' if v < 0 else 'negative',
                        'reason': ('+ ' if v < 0 else '- ') + text, 'alt_data': f in ALT_DATA})
    drivers.sort(key=lambda r: -abs(r['shap']))
    return {'base_value': round(base, 4), 'base_points': round(OFFSET - FACTOR * base, 1), 'drivers': drivers}


TIP_TEMPLATES = {
    'ecocash_txn_freq': 'Use EcoCash more often for everyday payments: about {target:.0f} transactions a month instead of {current:.0f}',
    'ecocash_avg_balance': 'Keep more money in your EcoCash wallet: an average of around ${target:,.0f} instead of ${current:,.0f}',
    'airtime_topup_freq': 'Top up airtime regularly: about {target:.0f} times a month instead of {current:.0f}',
    'location_stability': 'Keep your registered line active in one place; a stable footprint lowers flight-risk signals',
    'expense_ratio': 'Bring monthly spending down to about {target:.0%} of income (now {current:.0%})',
    'open_loans': 'Settle your other open loans before taking a new one',
    'documents_verified': 'Complete your KYC: have all 4 required documents verified at the branch',
    'amount_usd': 'Ask for a smaller amount (around ${target:,.0f}) to bring your instalment down',
    'term_months': 'Choose a shorter tenure ({target:.0f} months) if the instalment stays affordable',
}


def counterfactual_tips(bundle, features, score, limit=4):
    """What-if analysis: change one controllable input, re-score, keep the changes that help."""
    ref = bundle['reference']
    cands = []

    def add(feature, target, extra=None):
        current = features.get(feature)
        if current is None or target is None:
            return
        changed = {**features, feature: target, **(extra or {})}
        cands.append((feature, current, target, changed))

    f = features
    if f.get('ecocash_txn_freq') is not None and f['ecocash_txn_freq'] < ref['ecocash_txn_freq'][75]:
        add('ecocash_txn_freq', max(ref['ecocash_txn_freq'][75], f['ecocash_txn_freq'] * 1.4))
    if f.get('ecocash_avg_balance') is not None and f['ecocash_avg_balance'] < ref['ecocash_avg_balance'][75]:
        add('ecocash_avg_balance', max(ref['ecocash_avg_balance'][75], f['ecocash_avg_balance'] * 1.5))
    if f.get('airtime_topup_freq') is not None and f['airtime_topup_freq'] < ref['airtime_topup_freq'][75]:
        add('airtime_topup_freq', ref['airtime_topup_freq'][75])
    if f.get('location_stability') is not None and f['location_stability'] < 85:
        add('location_stability', 90.0)
    if f.get('expense_ratio') is not None and f['expense_ratio'] > 0.55:
        add('expense_ratio', max(0.45, f['expense_ratio'] - 0.15))
    if (f.get('open_loans') or 0) > 0:
        new_dti = max(0.0, (f.get('dti') or 0) * 0.6)
        add('open_loans', 0, {'dti': new_dti})
    if (f.get('documents_verified') or 0) < 4:
        add('documents_verified', 4)
    if f.get('amount_usd') and f.get('dti') and f['dti'] > 0.3:
        add('amount_usd', round(f['amount_usd'] * 0.7, -1), {'dti': f['dti'] * 0.72})
    if not cands:
        return []
    pds = predict_pd(bundle, [c[3] for c in cands])
    tips = []
    for (feature, current, target, _), p in zip(cands, pds):
        new_score = to_score(p)
        uplift = new_score - score
        if uplift < 3:
            continue
        text = TIP_TEMPLATES[feature].format(current=float(current), target=float(target))
        tips.append({'feature': feature, 'label': FEATURE_LABELS[feature], 'current': current, 'target': round(float(target), 2),
                     'new_score': new_score, 'uplift': uplift, 'tip': text, 'alt_data': feature in ALT_DATA})
    tips.sort(key=lambda t: -t['uplift'])
    return tips[:limit]


def stp_decide(score, fraud, aml, policy, telemetry_ok, amount_usd, documents_verified):
    policy = {**DEFAULT_POLICY, **(policy or {})}
    checks = [
        {'check': 'AML / KYC watchlist', 'passed': (aml or {}).get('status') != 'hit',
         'detail': (aml or {}).get('summary', 'Not screened')},
        {'check': 'Isolation Forest fraud screen', 'passed': not fraud['suspected'],
         'detail': 'Anomalous profile' if fraud['suspected'] else 'Consistent with genuine borrowers'},
        {'check': 'Telemetry signature (tamper-proof data)', 'passed': bool(telemetry_ok),
         'detail': 'Signed MNO data verified' if telemetry_ok else 'Missing or altered MNO data'},
        {'check': f"Score at least {policy['auto_approve_min_score']}", 'passed': score >= policy['auto_approve_min_score'],
         'detail': f'AI-Credit score {score}'},
        {'check': f"Amount up to USD {policy['max_auto_amount_usd']:,}", 'passed': amount_usd is not None and amount_usd <= policy['max_auto_amount_usd'],
         'detail': f"USD {amount_usd:,.2f}" if amount_usd is not None else 'No exchange rate for this currency'},
        {'check': f"At least {policy['min_documents_verified']} KYC documents verified",
         'passed': (documents_verified or 0) >= policy['min_documents_verified'], 'detail': f"{documents_verified or 0} of 4 verified"},
    ]
    if (aml or {}).get('status') == 'hit':
        route, label, why = 'BLOCK_AML', 'Blocked: compliance review', 'The applicant matches the AML/KYC watchlist. A compliance officer must clear the match.'
    elif fraud['suspected'] and policy.get('fraud_blocks_stp', True):
        route, label, why = 'REFER_FRAUD', 'Refer: fraud review', 'The Isolation Forest found this profile anomalous, so it is routed to a human underwriter.'
    elif not telemetry_ok:
        route, label, why = 'REFER', 'Refer to underwriter', 'Mobile-money telemetry is missing or failed its signature check.'
    elif score < policy['decline_below']:
        route, label, why = 'DECLINE_RECOMMENDED', 'Decline recommended', f"Score {score} is below the decline line of {policy['decline_below']}. A manager must confirm."
    elif policy.get('enabled') and all(c['passed'] for c in checks):
        route, label, why = 'AUTO_APPROVE', 'Straight-through approval', 'Low risk and every control passed: approved instantly by the STP engine.'
    else:
        route, label, why = 'REFER', 'Refer to underwriter', 'An edge case: a human underwriter reviews the application.'
    return {'route': route, 'label': label, 'explanation': why, 'checks': checks, 'stp_enabled': bool(policy.get('enabled'))}


def assess(bundle, features, policy=None, aml=None, telemetry_ok=True):
    pd_value = float(predict_pd(bundle, [features])[0])
    score = to_score(pd_value)
    challenger_pd = float(bundle['baseline'].predict_proba(bundle['pre'].transform(_frame([features])))[0, 1])
    expl = explain(bundle, features)
    fraud = fraud_check(bundle, features)
    decision = stp_decide(score, fraud, aml, policy, telemetry_ok, features.get('amount_usd'), features.get('documents_verified'))
    return {
        'model_version': bundle['version'], 'trained_at': bundle['trained_at'],
        'pd': round(pd_value, 4), 'score': score, **band_for(score),
        'challenger_pd': round(challenger_pd, 4), 'challenger_score': to_score(challenger_pd),
        'explanation': expl, 'fraud': fraud, 'aml': aml, 'decision': decision,
        'tips': counterfactual_tips(bundle, features, score),
        'features': {k: (None if (isinstance(v, float) and math.isnan(v)) else v) for k, v in features.items()},
        'telemetry_verified': bool(telemetry_ok),
    }


# ============================================================================
# AML / KYC WATCHLIST (fictitious demonstration entries; no real persons)
# ============================================================================

DEMO_WATCHLIST = [
    {'name': 'Tafadzwa Demo Mukanya', 'national_id': '63-000001-X-63', 'list': 'Demo sanctions list', 'reason': 'Fictitious test entry'},
    {'name': 'Rufaro Testpep Chidziva', 'national_id': '08-000002-Y-08', 'list': 'Demo PEP list', 'reason': 'Fictitious politically exposed person'},
    {'name': 'Blessing Samplecase Nhema', 'national_id': '42-000003-Z-42', 'list': 'Demo fraud register', 'reason': 'Fictitious prior fraud case'},
    {'name': 'Nyasha Placeholder Mlambo', 'national_id': '27-000004-W-27', 'list': 'Demo sanctions list', 'reason': 'Fictitious test entry'},
    {'name': 'Kudakwashe Example Tshuma', 'national_id': '58-000005-V-58', 'list': 'Demo fraud register', 'reason': 'Fictitious identity-theft case'},
]


def _norm_name(name):
    return ' '.join(sorted(''.join(ch for ch in (name or '').lower() if ch.isalpha() or ch == ' ').split()))


def screen_watchlist(full_name, national_id, watchlist=None):
    watchlist = watchlist or DEMO_WATCHLIST
    nid = (national_id or '').replace(' ', '').upper()
    best = None
    for entry in watchlist:
        if nid and nid == entry['national_id'].replace(' ', '').upper():
            best = {**entry, 'similarity': 1.0, 'matched_on': 'National ID'}
            break
        sim = difflib.SequenceMatcher(None, _norm_name(full_name), _norm_name(entry['name'])).ratio()
        if not best or sim > best['similarity']:
            best = {**entry, 'similarity': round(sim, 3), 'matched_on': 'Name'}
    if best and best['similarity'] >= 0.9:
        status = 'hit'
    elif best and best['similarity'] >= 0.75:
        status = 'potential'
    else:
        status = 'clear'
    summary = {'hit': f"Match on {best['list']} ({best['matched_on'].lower()}, {best['similarity']:.0%})",
               'potential': f"Possible name match on {best['list']} ({best['similarity']:.0%}); check manually",
               'clear': f"No match across {len(watchlist)} watchlist entries"}[status]
    return {'status': status, 'summary': summary, 'screened_at': datetime.utcnow().isoformat(timespec='seconds') + 'Z',
            'best_match': best if status != 'clear' else None, 'list_size': len(watchlist)}


# ============================================================================
# 9. PORTFOLIO RISK: ECL, STRESS TESTING, MONTE CARLO
# ============================================================================

def stage_for(dpd, status):
    if status == 'defaulted' or dpd >= 90:
        return 3
    if dpd > 30:
        return 2
    return 1


def ecl_inputs(pd_value, dpd, status, ead, collateral, lgd_unsecured):
    stage = stage_for(dpd, status)
    if stage == 3:
        pd_used = 1.0
    elif stage == 2:
        pd_used = min(1.0, pd_value * 2.5 + 0.15)
    else:
        pd_used = pd_value
    lgd = lgd_unsecured
    if collateral and ead > 0:
        lgd = max(0.10, min(lgd_unsecured, 1 - 0.6 * float(collateral) / ead))
    return stage, pd_used, lgd


SCENARIOS = {
    'baseline': {'label': 'Baseline', 'fx_depreciation': 0, 'inflation_pp': 0, 'unemployment_pp': 0, 'lgd_uplift': 0},
    'adverse': {'label': 'Adverse', 'fx_depreciation': 30, 'inflation_pp': 15, 'unemployment_pp': 3, 'lgd_uplift': 10},
    'severe': {'label': 'Severely adverse', 'fx_depreciation': 80, 'inflation_pp': 40, 'unemployment_pp': 6, 'lgd_uplift': 20},
}

# Macro sensitivities (log-odds per unit shock). Documented assumptions, shown in the UI.
SENSITIVITY = {
    'inflation_per_10pp': 0.18,
    'unemployment_per_pp': {'Informal': 0.11, 'Self-employed': 0.09, 'Intern': 0.08, 'Contract': 0.07, 'Permanent': 0.04, None: 0.07},
    'fx_per_25pct_mismatch': 0.35,
    'fx_per_25pct_matched': 0.04,
}


def stressed_pd(pd_value, loan, sc):
    p = float(np.clip(pd_value, 1e-4, 1 - 1e-4))
    z = math.log(p / (1 - p))
    z += SENSITIVITY['inflation_per_10pp'] * sc['inflation_pp'] / 10
    z += SENSITIVITY['unemployment_per_pp'].get(loan.get('employment_status'), 0.07) * sc['unemployment_pp']
    fx_key = 'fx_per_25pct_mismatch' if loan.get('currency_mismatch') else 'fx_per_25pct_matched'
    z += SENSITIVITY[fx_key] * sc['fx_depreciation'] / 25
    return 1 / (1 + math.exp(-z))


def run_stress(loans, sc):
    """loans: dicts with ead_usd, pd, lgd, stage, currency, currency_mismatch, employment_status."""
    total_ead = sum(l['ead_usd'] for l in loans)
    ecl, defaults, fx_loss = 0.0, 0.0, 0.0
    by_stage = {1: [0.0, 0.0], 2: [0.0, 0.0], 3: [0.0, 0.0]}
    for l in loans:
        p = 1.0 if l['stage'] == 3 else stressed_pd(l['pd'], l, sc)
        lgd = min(1.0, l['lgd'] * (1 + sc['lgd_uplift'] / 100))
        ead = l['ead_usd']
        if l.get('currency') == 'ZiG' and sc['fx_depreciation']:
            # the lender's ZiG book shrinks in USD terms
            shrunk = ead / (1 + sc['fx_depreciation'] / 100)
            fx_loss += ead - shrunk
            ead = shrunk
        loss = p * lgd * ead
        ecl += loss
        defaults += p
        by_stage[l['stage']][0] += ead
        by_stage[l['stage']][1] += loss
    return {
        'scenario': sc.get('label', 'Custom'), 'params': {k: sc[k] for k in ('fx_depreciation', 'inflation_pp', 'unemployment_pp', 'lgd_uplift')},
        'ecl': round(ecl, 2), 'fx_translation_loss': round(fx_loss, 2), 'total_loss': round(ecl + fx_loss, 2),
        'exposure': round(total_ead, 2), 'coverage': round(ecl / total_ead, 4) if total_ead else 0,
        'expected_defaults': round(defaults, 1), 'avg_pd': round(defaults / len(loans), 4) if loans else 0,
        'by_stage': [{'stage': s, 'ead': round(v[0], 2), 'ecl': round(v[1], 2)} for s, v in by_stage.items()],
    }


def monte_carlo(loans, sc, rho=0.12, sims=5000, seed=7):
    """Vasicek one-factor model: correlated defaults through a common economic factor."""
    from scipy.stats import norm
    if not loans:
        return None
    rng = np.random.default_rng(seed)
    pds = np.array([1.0 if l['stage'] == 3 else stressed_pd(l['pd'], l, sc) for l in loans])
    pds = np.clip(pds, 1e-6, 1 - 1e-9)
    lgd = np.array([min(1.0, l['lgd'] * (1 + sc['lgd_uplift'] / 100)) for l in loans])
    ead = np.array([l['ead_usd'] for l in loans])
    thresholds = norm.ppf(pds)
    Z = rng.standard_normal((sims, 1))
    eps = rng.standard_normal((sims, len(loans)))
    defaults = (math.sqrt(rho) * Z + math.sqrt(1 - rho) * eps) < thresholds
    losses = (defaults * lgd * ead).sum(axis=1)
    el = float(losses.mean())
    var95, var99 = float(np.percentile(losses, 95)), float(np.percentile(losses, 99))
    es99 = float(losses[losses >= var99].mean()) if (losses >= var99).any() else var99
    counts, edges = np.histogram(losses, bins=32)
    return {
        'sims': sims, 'rho': rho, 'expected_loss': round(el, 2), 'var_95': round(var95, 2), 'var_99': round(var99, 2),
        'es_99': round(es99, 2), 'unexpected_loss_99': round(var99 - el, 2), 'max_loss': round(float(losses.max()), 2),
        'hist': [{'from': round(float(a), 2), 'to': round(float(b), 2), 'count': int(c)} for a, b, c in zip(edges[:-1], edges[1:], counts)],
    }
