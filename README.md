# Loan Africa — AI Credit Decisioning and Microlending Management System

A microlending management system for Zimbabwean lenders. It manages customers and their KYC documents, loan products, loan origination through to disbursement, repayments and arrears, double-entry accounting, multi-currency exchange rates, branches, staff and reporting. An AI-credit engine scores thin-file borrowers using simulated mobile-money and telemetry data.

Project documentation is in [docs/project-documentation.pdf](docs/project-documentation.pdf) (and `.docx`). The AI-credit model requirements are in [docs/ai-credit-model-requirements.docx](docs/ai-credit-model-requirements.docx), and application screenshots are in [docs/screenshots/](docs/screenshots/).

## Features

- **Set-up and access:** first-run administrator set-up, login, password change, staff users with roles, bulk staff import from Excel, branches, and an audit log with integrity verification (`/api/admin/audit/verify`).
- **Customers:**
  - customer records with document upload and verification (`backend/uploads/`);
  - customer transfers between branches (request, approve, reject, cancel).
- **Loans:**
  - loan products and terms;
  - application, review, approval or rejection, and disbursement;
  - amortisation schedules.
- **Payments:**
  - record payments, import them from Excel, and reverse them;
  - arrears tracking and reconciliation.
- **Accounting:** chart of accounts, journals with reversal, account ledgers, and accounting settings and roles.
- **Exchange rates:** current and historical FX rates.
- **Analytics and reports:** dashboard statistics, portfolio-at-risk and MIS reports, PDF/Excel exports and receipts.
- **Public loan tracking:** `/api/public/track`, with a matching Track page.
- **AI-credit engine** (`backend/ai_credit.py`):
  - simulated, HMAC-signed MNO telemetry (EcoCash, airtime, location);
  - a synthetic borrower population and a preprocessing pipeline;
  - an XGBoost probability-of-default model with monotonic constraints, scaled to a 0–1000 score;
  - TreeSHAP reason codes and an Isolation Forest fraud screen;
  - fairness checks (disparate impact, four-fifths rule);
  - straight-through processing (auto-approve, refer or block);
  - expected credit loss, stress testing and a Monte Carlo loss model.
- **Credit benchmark** (`backend/credit_benchmark/`): reproduces the report's Chapter 4 figures on the German Credit (Statlog) dataset.

Web pages: Dashboard, Customers, Loans, Loan products, Payments, Credit scoring, AI Lab, Risk centre, Accounting, Analytics, Reports, Staff and admin, Track.

## Project layout

```
backend/
  wsgi_with_postgres.py       the Flask API used by start.bat and the packaged release (port 5000)
  models.py, database_config.py, bootstrap.py, setup_db.py
  ai_credit.py, credit_scoring.py, analytics_engine.py, par_reporting.py, mis_reporting.py, ...
  seed_*.py, reset_admin_password.py
  credit_benchmark/           German Credit benchmark and data
  test_*.py                   API and feature test scripts
  wsgi.py, wsgi_complete_system.py, wsgi_with_payment_processing.py   earlier entry points (not used by the launcher)
  instance/                   SQLite database and trained models (created at run time)
  uploads/                    customer documents (created at run time)
frontend/                     React (Create React App) web app (port 3000)
deploy/
  build_dist.py               builds a self-contained Windows package into dist/
  package/, runtime/          launcher scripts, settings and runtime helpers for that package
release/LoanAfrica-windows-x64.zip   packaged release (built by build_dist.py)
docs/                         project documentation, requirements, screenshots
start.bat                     one-click development launcher
```

## Running (development, Windows)

Requirements: Python 3.10–3.13 and Node.js.

```bat
.\start.bat                 set up whatever is missing, then launch everything
.\start.bat setup           run the full setup only
.\start.bat demo            also load the demo portfolio (140 sample borrowers)
.\start.bat stop            stop the backend and frontend
.\start.bat status          show what is set up and running
options: --no-browser --no-pause --no-demo
```

Keep the leading `.\`, because `start` on its own is a built-in cmd command.

On the first run the launcher:

1. checks Python and Node.js;
2. creates `backend\.venv` and installs `backend/requirements-runtime.txt`;
3. installs the web app and writes `backend\.env`;
4. prepares the database and trains the AI model;
5. starts the API on port 5000 and the web app on port 3000.

Later runs redo only the steps whose inputs changed. On the first visit, create the Administrator account.

`backend/requirements.txt` keeps the full historical dependency list, including PostgreSQL and development tools. `backend/requirements-runtime.txt` is what the running system needs.

## Packaged release

`release/LoanAfrica-windows-x64.zip` is a self-contained package with embedded Python and the backend compiled to bytecode. It needs nothing installed. Extract it, then double-click `LoanAfrica.bat`; see the `README.txt` inside. Rebuild it with:

```bat
backend\.venv\Scripts\python.exe deploy\build_dist.py
```

## Tests

The checks in `backend/` are of two kinds:

- `test_analytics_reporting.py` and `test_payment_processing.py` are unit tests: `backend\.venv\Scripts\python -m pytest backend	est_analytics_reporting.py backend	est_payment_processing.py`.
- `test_all_endpoints.py`, `test_credit_scoring.py`, `test_customer.py`, `test_loan_disbursement.py` and `test_enhanced_features.py` are scripts. Most of them call the running API on port 5000, so start the system first, then run them with the backend venv's Python.

Frontend: `cd frontend && npm test`.
