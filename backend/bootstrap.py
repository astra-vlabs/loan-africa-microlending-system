"""
Setup helper used by start.bat (safe to run by hand from backend/ with the venv's Python):

    python bootstrap.py verify    # can every runtime package be imported?
    python bootstrap.py init      # database tables and migrations, ELAND branches, AI model (idempotent)
    python bootstrap.py demo      # load the demo portfolio unless it is already there
    python bootstrap.py hasdemo   # exit 0 if the demo portfolio is loaded, 1 if not

Exits 0 on success. On failure it prints one line starting with "ERROR:" that says what to do.
"""

import importlib
import os
import sys
import warnings

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)

# import name -> distribution name (for the version shown)
RUNTIME = {'flask': 'Flask', 'flask_cors': 'Flask-Cors', 'flask_sqlalchemy': 'Flask-SQLAlchemy', 'sqlalchemy': 'SQLAlchemy',
           'dotenv': 'python-dotenv', 'werkzeug': 'Werkzeug', 'itsdangerous': 'itsdangerous', 'numpy': 'numpy',
           'pandas': 'pandas', 'scipy': 'scipy', 'sklearn': 'scikit-learn', 'xgboost': 'xgboost', 'joblib': 'joblib',
           'openpyxl': 'openpyxl'}


def fail(message, code=1):
    print(f"ERROR: {message}", flush=True)
    sys.exit(code)


def verify():
    from importlib.metadata import version, PackageNotFoundError
    missing = []
    for name, dist in RUNTIME.items():
        try:
            importlib.import_module(name)
            try:
                shown = version(dist)
            except PackageNotFoundError:
                shown = ''
            print(f"  ok  {dist} {shown}")
        except Exception as e:                      # ImportError, or a broken binary wheel (OSError / DLL load)
            missing.append(f"{dist} ({e.__class__.__name__}: {e})")
    if missing:
        fail('these packages could not be loaded: ' + '; '.join(missing))
    print('All runtime packages load.')


def load_app():
    try:
        import wsgi_with_postgres as appmod          # creates tables, adds new columns, runs startup migrations
    except Exception as e:
        import traceback
        traceback.print_exc()
        fail(f'the application could not start ({e.__class__.__name__}: {e}). The traceback above shows where.')
    return appmod


def model_usable(appmod):
    """True if the saved AI model loads cleanly in *this* environment and can score an applicant."""
    import ai_credit as ai
    if not os.path.exists(appmod.AI_MODEL_FILE):
        return False, 'no model has been trained yet'
    with warnings.catch_warnings():
        warnings.simplefilter('error')               # a version-mismatch warning means: retrain
        try:
            import joblib
            bundle = joblib.load(appmod.AI_MODEL_FILE)
            sample = ai.generate_population(5, seed=1).iloc[0]
            features = {k: (None if sample[k] != sample[k] else sample[k]) for k in ai.FEATURES}
            ai.assess(bundle, features)
        except Exception as e:
            return False, f'{e.__class__.__name__}: {str(e)[:160]}'
    return True, 'ok'


def init():
    appmod = load_app()
    from models import Branch, StaffUser
    with appmod.app.app_context():
        db_uri = appmod.app.config.get('SQLALCHEMY_DATABASE_URI')
        print(f'  Database ready: {db_uri}')

        if Branch.query.filter_by(is_all_branches=False).count() == 0:
            print('  No branches yet: loading the ELAND branch list...')
            import seed_branches
            seed_branches.main()
        else:
            print(f'  Branches: {Branch.query.filter_by(is_all_branches=False).count()} configured')

        ok, why = model_usable(appmod)
        if ok:
            print('  AI-Credit model: loads and scores correctly in this environment')
        else:
            print(f'  AI-Credit model needs (re)training: {why}')
            print('  Training XGBoost + Isolation Forest (about 10-20 seconds)...', flush=True)
            try:
                metrics = appmod.ai_train_and_save(trigger='start.bat setup')
            except Exception as e:
                fail(f'AI model training failed ({e.__class__.__name__}: {e})')
            print(f"  AI-Credit model trained: test AUC {metrics['champion']['auc']:.3f}, "
                  f"CV AUC {metrics['cv_auc']['mean']:.3f}, {metrics['rows']} rows")

        admins = StaffUser.query.filter_by(role='Administrator', is_active=True).count()
        print('  Staff: ' + (f'{admins} active administrator(s)' if admins else
                             'none yet - you will create the Administrator on first visit'))
    print('Database and AI engine are ready.')


def has_demo():
    appmod = load_app()
    from models import Customer
    with appmod.app.app_context():
        return Customer.query.filter_by(created_by='Demo Data (seeder)').first() is not None


def demo():
    if has_demo():
        print('The demo portfolio is already loaded.')
        return
    import seed_demo_portfolio
    try:
        seed_demo_portfolio.seed()
    except Exception as e:
        fail(f'loading the demo portfolio failed ({e.__class__.__name__}: {e}). Run: python seed_demo_portfolio.py --remove, then try again')


if __name__ == '__main__':
    command = sys.argv[1] if len(sys.argv) > 1 else ''
    if command == 'verify':
        verify()
    elif command == 'init':
        init()
    elif command == 'demo':
        demo()
    elif command == 'hasdemo':
        sys.exit(0 if has_demo() else 1)
    else:
        fail('usage: python bootstrap.py verify|init|demo|hasdemo', code=2)
