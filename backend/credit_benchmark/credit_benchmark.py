"""
Credit scoring benchmark on the German Credit (Statlog) dataset.

Reproduces the figures reported in Chapter 4 of the project document.
Dataset: Hofmann, H. (1994). Statlog (German Credit Data). UCI Machine Learning Repository.
         1,000 loans: 700 repaid (good), 300 defaulted (bad).

Run:  python credit_benchmark.py german.csv
Writes: german_credit_system_features.csv  (can be uploaded on the Credit Scoring page)
        credit_benchmark_results.json
"""
import json
import sys

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SEED = 42
COLUMNS = ['status', 'duration', 'credit_history', 'purpose', 'amount', 'savings', 'employment',
           'installment_rate', 'personal_status', 'other_debtors', 'residence', 'property', 'age',
           'other_plans', 'housing', 'existing_credits', 'job', 'dependants', 'telephone',
           'foreign_worker', 'target']
CATEGORICAL = ['status', 'credit_history', 'purpose', 'savings', 'employment', 'personal_status',
               'other_debtors', 'property', 'other_plans', 'housing', 'job', 'telephone', 'foreign_worker']
NUMERIC = ['duration', 'amount', 'installment_rate', 'residence', 'age', 'existing_credits', 'dependants']

# The features used by the ELAND system (same order as ML_FEATURES in wsgi_with_postgres.py)
SYSTEM_FEATURES = ['dti', 'employment_level', 'open_loans', 'prior_loans', 'max_days_late',
                   'documents_verified', 'age', 'term_months', 'amount_usd', 'currency_mismatch',
                   'interest_rate']


def evaluate(models, X, y):
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.30, random_state=SEED, stratify=y)
    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    out = {}
    for name, model in models.items():
        cv = cross_val_score(model, X_train, y_train, cv=folds, scoring='roc_auc')
        model.fit(X_train, y_train)
        prob = model.predict_proba(X_test)[:, 1]
        pred = (prob >= 0.5).astype(int)
        tn, fp, fn, tp = confusion_matrix(y_test, pred, labels=[0, 1]).ravel()
        out[name] = {
            'accuracy': round(accuracy_score(y_test, pred), 4),
            'precision': round(precision_score(y_test, pred, zero_division=0), 4),
            'recall': round(recall_score(y_test, pred, zero_division=0), 4),
            'f1': round(f1_score(y_test, pred, zero_division=0), 4),
            'auc': round(roc_auc_score(y_test, prob), 4),
            'cv_auc_mean': round(float(cv.mean()), 4), 'cv_auc_std': round(float(cv.std()), 4),
            'confusion': {'tn': int(tn), 'fp': int(fp), 'fn': int(fn), 'tp': int(tp)},
        }
    return out, len(y_train), len(y_test)


def to_system_features(df):
    """Map German Credit attributes onto the features the ELAND system collects (proxies where needed)."""
    return pd.DataFrame({
        # installment as % of disposable income, codes 1-4 (higher = larger share) -> ratio proxy
        'dti': df['installment_rate'].map({1: 0.15, 2: 0.25, 3: 0.35, 4: 0.45}),
        # employment since: unemployed / <1 yr -> 0, 1-4 yrs -> 1, 4+ yrs -> 2
        'employment_level': df['employment'].map({'A71': 0, 'A72': 0, 'A73': 1, 'A74': 2, 'A75': 2}),
        'open_loans': (df['existing_credits'] - 1).clip(lower=0),
        'prior_loans': df['existing_credits'],
        # A33 = delays in paying off in the past
        'max_days_late': np.where(df['credit_history'] == 'A33', 30, 0),
        'documents_verified': 4,          # not in the dataset: held constant
        'age': df['age'],
        'term_months': df['duration'],
        'amount_usd': df['amount'],       # in DM; scale does not affect the models
        'currency_mismatch': 0,           # not in the dataset: held constant
        'interest_rate': 24,              # not in the dataset: held constant
    })


def scorecard_points(r):
    """The system's rule-based scorecard (see SCORECARD in wsgi_with_postgres.py)."""
    dti = r['dti']
    pts = 250 if dti <= 0.20 else 200 if dti <= 0.30 else 140 if dti <= 0.40 else 70 if dti <= 0.50 else 0
    if r['prior_loans'] == 0:
        pts += 120
    else:
        late = r['max_days_late']
        pts += 200 if late <= 0 else 170 if late <= 7 else 130 if late <= 15 else 80 if late <= 30 else 30
    pts += {2: 150, 1: 90, 0: 40}.get(r['employment_level'], 0)
    n = r['open_loans']
    pts += 100 if n == 0 else 60 if n == 1 else 30 if n == 2 else 0
    pts += min(100, r['documents_verified'] * 25)
    age = r['age']
    pts += 80 if 25 <= age <= 55 else 50 if (21 <= age <= 24 or 56 <= age <= 60) else 25 if (18 <= age <= 20 or 61 <= age <= 65) else 10
    t = r['term_months']
    pts += 70 if t <= 6 else 60 if t <= 12 else 40 if t <= 24 else 20
    pts += 20 if r['currency_mismatch'] else 50
    return pts


def rating(score):
    return 'Low' if score >= 750 else 'Medium' if score >= 600 else 'High' if score >= 450 else 'Very High'


def main(path):
    df = pd.read_csv(path, header=None, names=COLUMNS)
    y = (df['target'] == 2).astype(int).values          # 1 = defaulted
    results = {'dataset': {'loans': len(df), 'defaulted': int(y.sum()), 'repaid': int(len(y) - y.sum())}}

    # ---- Experiment 1: full 20-attribute benchmark (as in the literature)
    prep = ColumnTransformer([('cat', OneHotEncoder(handle_unknown='ignore'), CATEGORICAL),
                              ('num', StandardScaler(), NUMERIC)])
    models = {
        'Logistic regression': make_pipeline(prep, LogisticRegression(max_iter=2000, class_weight='balanced')),
        'Random forest': make_pipeline(prep, RandomForestClassifier(n_estimators=300, min_samples_leaf=3,
                                                                     class_weight='balanced', random_state=SEED)),
    }
    results['full_attributes'], ntr, nte = evaluate(models, df.drop(columns='target'), y)
    results['split'] = {'train': ntr, 'test': nte}

    # ---- Experiment 2: only the features the ELAND system collects (same settings as the system)
    sys_df = to_system_features(df)
    models = {
        'Logistic regression': make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, class_weight='balanced')),
        'Random forest': RandomForestClassifier(n_estimators=300, min_samples_leaf=3, class_weight='balanced', random_state=SEED),
    }
    results['system_features'], _, _ = evaluate(models, sys_df[SYSTEM_FEATURES].values.astype(float), y)

    # ---- Experiment 3: the rule-based scorecard, on the same test loans
    X_train, X_test, y_train, y_test = train_test_split(sys_df, y, test_size=0.30, random_state=SEED, stratify=y)
    scores = X_test.apply(scorecard_points, axis=1).values
    results['scorecard'] = {'auc': round(roc_auc_score(y_test, -scores), 4)}   # higher score = lower risk
    bands = {}
    all_scores = sys_df.apply(scorecard_points, axis=1)
    for s, outcome in zip(all_scores, y):
        b = bands.setdefault(rating(s), {'loans': 0, 'defaulted': 0})
        b['loans'] += 1
        b['defaulted'] += int(outcome)
    for b in bands.values():
        b['default_rate'] = round(b['defaulted'] / b['loans'] * 100, 1)
    results['scorecard']['bands'] = {k: bands[k] for k in ['Low', 'Medium', 'High', 'Very High'] if k in bands}

    # ---- Training file for the Credit Scoring page
    out = sys_df.copy()
    out['defaulted'] = np.where(y == 1, 'Yes', 'No')
    out.to_csv('german_credit_system_features.csv', index=False)
    with open('credit_benchmark_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'german.csv')
