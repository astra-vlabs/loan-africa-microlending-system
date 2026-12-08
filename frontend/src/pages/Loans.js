import React, { useState, useEffect, useCallback } from 'react';
import {
  FiSearch, FiPlus, FiEye, FiX, FiAlertTriangle,
  FiCheck, FiXCircle, FiSend, FiCalendar, FiPrinter, FiFileText, FiDollarSign, FiClipboard
} from 'react-icons/fi';
import { loanAPI, customerAPI, branchAPI, fxAPI, productAPI, creditScoreAPI } from '../api';
import { CURRENCIES, formatMoney, convertMoney, totalsByCurrency, formatTotals } from '../utils/currency';
import { openPrintWindow, printApplicationForm, printLoanAgreement } from '../utils/printDocuments';
import { REQUIRED_DOCUMENT_TYPES } from '../components/CustomerDocuments';
import RecordPayment from '../components/RecordPayment';
import ScoreCard, { RATING_CLASS } from '../components/ScoreCard';
import '../styles/ScoreCard.css';
import { useAuth } from '../auth/AuthContext';
import AIDecisionPanel from '../components/ai/AIDecisionPanel';
import { ROUTES } from '../components/ai/format';
import '../styles/Payments.css';
import '../styles/Loans.css';
import '../styles/CustomerForm.css';
import '../styles/LoanForm.css';

// Used only when a product does not set its own values
const DEFAULT_AFFORDABILITY_LIMIT = 0.4;   // 40% of net salary
const DEFAULT_ADMIN_FEE_RATE = 0.02;       // 2%, added to the loan and repaid in the instalments

const SECURITY_TYPES = [
  'Payroll deduction (stop order)',
  'Employer guarantee',
  'Personal guarantor',
  'Motor vehicle',
  'Household goods',
  'Immovable property',
  'Cash collateral',
  'Other'
];

const DISBURSEMENT_METHODS = ['Bank transfer', 'EcoCash', 'OneMoney', 'Cash', 'Cheque'];

const STATUS_LABELS = {
  submitted: 'awaiting review',
  reviewed: 'reviewed - awaiting approval',
  approved: 'approved - awaiting disbursement'
};
const statusLabel = (status) => STATUS_LABELS[status] || status;

const today = () => new Date().toISOString().slice(0, 10);

const emptyLoanForm = {
  product_id: '',
  customer_id: '',
  currency: 'USD',
  amount: '',
  term_months: '12',
  interest_rate: '20',
  loan_purpose: '',
  collateral_type: SECURITY_TYPES[0],
  collateral_value: ''
};

const getMockLoans = () => [
  {
    loan_id: 'LOAN-4BCF5122',
    customer_id: 'CUST-ED32AAEB',
    customer_name: 'Tendai Mwangi',
    amount: 35000,
    status: 'active',
    interest_rate: 18,
    term_months: 24,
    disbursement_date: '2026-07-24',
    maturity_date: '2028-07-24',
    outstanding_balance: 33000,
    amount_paid: 1650,
    last_payment_date: '2026-09-24',
    loan_purpose: 'School fees',
    collateral_type: 'Payroll deduction (stop order)'
  }
];

// Monthly instalment on a reducing-balance loan (same formula as the backend)
const calculateRepayment = (amount, annualRate, months, feeRate = DEFAULT_ADMIN_FEE_RATE) => {
  const principal = Number(amount);
  const n = Number(months);
  const r = Number(annualRate) / 100 / 12;
  if (!principal || !n || principal <= 0 || n <= 0) return null;
  const adminFee = Math.round(principal * feeRate * 100) / 100;
  const financed = principal + adminFee;
  const monthly = r === 0 ? financed / n : (financed * r) / (1 - Math.pow(1 + r, -n));
  const total = monthly * n;
  return { monthly, total, interest: total - financed, adminFee, financed, netPayout: principal };
};

const money = (value, currency) => formatMoney(value, currency || 'USD');

const customerName = (c) => c.name || `${c.first_name || ''} ${c.last_name || ''}`.trim();

function Loans() {
  const { user, can } = useAuth();
  const seesAll = !!user.sees_all_branches;
  const [branches, setBranches] = useState([]);
  const [branchFilter, setBranchFilter] = useState('');

  useEffect(() => {
    if (!seesAll) return;
    branchAPI.list()
      .then(response => setBranches((response.data.branches || []).filter(b => !b.is_all_branches)))
      .catch(() => setBranches([]));
  }, [seesAll]);
  const [loans, setLoans] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchTerm, setSearchTerm] = useState('');
  const [filterStatus, setFilterStatus] = useState('all');
  const [selectedLoan, setSelectedLoan] = useState(null);
  const [showDetails, setShowDetails] = useState(false);

  // New loan application
  const [showApplication, setShowApplication] = useState(false);
  const [customers, setCustomers] = useState([]);
  const [loanForm, setLoanForm] = useState(emptyLoanForm);
  const [submitting, setSubmitting] = useState(false);
  const [zigPerUsd, setZigPerUsd] = useState(null);
  const [products, setProducts] = useState([]);
  const [scorePreview, setScorePreview] = useState(null);
  const [scoring, setScoring] = useState(false);

  // Approve / reject / disburse / schedule
  const [actionLoan, setActionLoan] = useState(null);
  const [actionType, setActionType] = useState(null); // 'approve' | 'reject' | 'disburse' | 'schedule'
  const [actionForm, setActionForm] = useState({});
  const [schedule, setSchedule] = useState([]);
  const [paymentLoanId, setPaymentLoanId] = useState(null);

  const fetchLoans = useCallback(async () => {
    try {
      const response = await loanAPI.listLoans();
      setLoans(response.data.loans || []);
    } catch (error) {
      console.error('Error fetching loans:', error);
      setLoans(getMockLoans());
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchLoans();
  }, [fetchLoans]);

  const handleViewDetails = (loan) => {
    setSelectedLoan(loan);
    setShowDetails(true);
  };

  useEffect(() => {
    fxAPI.current()
      .then(response => setZigPerUsd(response.data.rate?.zig_per_usd || null))
      .catch(() => setZigPerUsd(null));
  }, []);

  const openApplication = async () => {
    setLoanForm(emptyLoanForm);
    setShowApplication(true);
    productAPI.list(true)
      .then(response => setProducts(response.data.products || []))
      .catch(() => setProducts([]));
    try {
      const response = await customerAPI.listCustomers();
      setCustomers((response.data.customers || []).filter(c => c.can_act !== false));
    } catch (error) {
      console.error('Error fetching customers:', error);
      setCustomers([]);
    }
  };

  const updateLoanField = (field) => (e) => {
    setLoanForm({ ...loanForm, [field]: e.target.value });
  };

  // Live credit score while the application is being filled in
  useEffect(() => {
    const { customer_id: customerId, product_id: productId, amount, term_months: term, interest_rate: rate, currency } = loanForm;
    if (!showApplication || !customerId || !productId || !(Number(amount) > 0) || !(Number(term) > 0)) {
      setScorePreview(null);
      return undefined;
    }
    setScoring(true);
    const timer = setTimeout(() => {
      creditScoreAPI.preview({ customer_id: customerId, product_id: productId, amount, term_months: term, interest_rate: rate, currency })
        .then(response => setScorePreview(response.data))
        .catch(() => setScorePreview(null))
        .finally(() => setScoring(false));
    }, 450);
    return () => clearTimeout(timer);
  }, [showApplication, loanForm]);

  const storedScore = (loan) => (loan && loan.credit_score !== null && loan.credit_score !== undefined ? {
    score: loan.credit_score, max_score: 1000, rating: loan.risk_rating, recommendation: loan.score_recommendation,
    factors: loan.score_factors, flags: loan.score_flags, default_probability: loan.default_probability
  } : null);

  const rescore = async (loan) => {
    try {
      const response = await creditScoreAPI.rescore(loan.loan_id);
      setActionLoan({ ...loan, ...response.data });
      fetchLoans();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not re-score the loan.');
    }
  };

  const chooseProduct = (e) => {
    const next = products.find(p => p.product_id === e.target.value);
    if (!next) {
      setLoanForm({ ...loanForm, product_id: '' });
      return;
    }
    setLoanForm({
      ...loanForm,
      product_id: next.product_id,
      currency: next.currencies.includes(loanForm.currency) ? loanForm.currency : next.currencies[0],
      interest_rate: String(next.interest_rate),
      term_months: String(next.default_term || Math.min(Math.max(Number(loanForm.term_months) || next.min_term, next.min_term), next.max_term))
    });
  };

  const selectedCustomer = customers.find(c => c.customer_id === loanForm.customer_id);
  const product = products.find(p => p.product_id === loanForm.product_id);
  const feeRate = product ? product.admin_fee_rate / 100 : DEFAULT_ADMIN_FEE_RATE;
  const affordabilityLimit = product && product.max_salary_share ? product.max_salary_share / 100 : DEFAULT_AFFORDABILITY_LIMIT;
  const repayment = calculateRepayment(loanForm.amount, loanForm.interest_rate, loanForm.term_months, feeRate);
  const amountLimits = product
    ? (loanForm.currency === 'USD' ? [product.min_amount_usd, product.max_amount_usd] : [product.min_amount_zig, product.max_amount_zig])
    : [null, null];
  // Salary in the loan's currency (converted at today's rate if the customer is paid in the other currency)
  const salaryCurrency = selectedCustomer?.salary_currency || 'USD';
  const netSalary = convertMoney(Number(selectedCustomer?.net_salary) || 0, salaryCurrency, loanForm.currency, zigPerUsd) || 0;
  const salaryShare = repayment && netSalary ? repayment.monthly / netSalary : null;
  const overLimit = salaryShare !== null && salaryShare > affordabilityLimit;
  const notEligible = product && selectedCustomer?.employment_status &&
    !product.eligible_employment.includes(selectedCustomer.employment_status);
  const missingDocuments = selectedCustomer
    ? REQUIRED_DOCUMENT_TYPES.filter(type => !(selectedCustomer.uploaded_document_types || []).includes(type))
    : [];

  const handleSubmitApplication = async (e) => {
    e.preventDefault();

    if (overLimit && !window.confirm(
      `The monthly instalment is ${(salaryShare * 100).toFixed(0)}% of this customer's net salary, ` +
      `above the ${affordabilityLimit * 100}% guideline for this product. Submit anyway?`
    )) {
      return;
    }

    setSubmitting(true);
    try {
      const response = await loanAPI.createLoan({
        ...loanForm,
        amount: Number(loanForm.amount),
        term_months: Number(loanForm.term_months),
        interest_rate: Number(loanForm.interest_rate),
        collateral_value: loanForm.collateral_value === '' ? null : Number(loanForm.collateral_value)
      });
      const ai = response.data.ai;
      alert(ai
        ? `Loan application ${response.data.loan_id} submitted.

AI-Credit score ${ai.score} (${ai.band}), probability of default ${(ai.pd * 100).toFixed(1)}%.
${ai.decision.label}: ${ai.decision.explanation}`
        : `Loan application ${response.data.loan_id} submitted successfully.`);
      setShowApplication(false);
      fetchLoans();
    } catch (error) {
      console.error('Error creating loan:', error);
      alert(error.response?.data?.error || 'Error submitting loan application. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  const openAction = async (loan, type) => {
    setActionLoan(loan);
    setActionType(type);
    setSchedule([]);
    if (type === 'review' || type === 'approve') setActionForm({ notes: '' });
    if (type === 'reject') setActionForm({ reason: '' });
    if (type === 'disburse') {
      setActionForm({ disbursement_date: today(), method: DISBURSEMENT_METHODS[0], reference: '' });
    }
    if (type === 'schedule') {
      try {
        const response = await loanAPI.getPaymentSchedule(loan.loan_id);
        setSchedule(response.data.schedule || []);
      } catch (error) {
        console.error('Error fetching schedule:', error);
        alert(error.response?.data?.error || 'Could not load the repayment schedule.');
      }
    }
  };

  const closeAction = () => {
    setActionLoan(null);
    setActionType(null);
  };

  const updateActionField = (field) => (e) => {
    setActionForm({ ...actionForm, [field]: e.target.value });
  };

  const handleActionSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      if (actionType === 'review') {
        await loanAPI.reviewLoan(actionLoan.loan_id, actionForm);
        alert(`Loan ${actionLoan.loan_id} reviewed. A different manager must now approve it.`);
      } else if (actionType === 'approve') {
        await loanAPI.approveLoan(actionLoan.loan_id, actionForm);
        alert(`Loan ${actionLoan.loan_id} approved. It can now be disbursed.`);
      } else if (actionType === 'reject') {
        await loanAPI.rejectLoan(actionLoan.loan_id, actionForm);
        alert(`Loan ${actionLoan.loan_id} rejected.`);
      } else if (actionType === 'disburse') {
        const response = await loanAPI.disburseLoan(actionLoan.loan_id, actionForm);
        alert(
          `Loan ${actionLoan.loan_id} disbursed. First instalment due ` +
          `${response.data.first_payment_due}, final instalment ${response.data.maturity_date}.`
        );
      }
      closeAction();
      fetchLoans();
    } catch (error) {
      console.error(`Error during ${actionType}:`, error);
      alert(error.response?.data?.error || 'Something went wrong. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  // Print the filled-in application form or the loan agreement
  const handlePrint = async (loan, type) => {
    const win = openPrintWindow();
    if (!win) return;
    try {
      const customerResponse = await customerAPI.getCustomer(loan.customer_id);
      if (type === 'application') {
        printApplicationForm(win, loan, customerResponse.data);
      } else {
        let loanSchedule = [];
        if (['active', 'completed', 'defaulted'].includes(loan.status)) {
          const scheduleResponse = await loanAPI.getPaymentSchedule(loan.loan_id);
          loanSchedule = scheduleResponse.data.schedule || [];
        }
        printLoanAgreement(win, loan, customerResponse.data, loanSchedule);
      }
    } catch (error) {
      console.error('Error preparing document:', error);
      win.close();
      alert(error.response?.data?.error || 'Could not prepare the document. Is the backend running?');
    }
  };

  const canPrintAgreement = (loan) =>
    ['approved', 'active', 'completed', 'defaulted'].includes(loan.status);

  const filteredLoans = loans.filter(loan => {
    const matchesSearch =
      loan.loan_id?.includes(searchTerm.toUpperCase()) ||
      loan.customer_name?.toLowerCase().includes(searchTerm.toLowerCase());

    const matchesStatus = filterStatus === 'all' || loan.status === filterStatus;
    const matchesBranch = !branchFilter || loan.customer_branch_id === branchFilter;

    return matchesSearch && matchesStatus && matchesBranch;
  });

  const totalPortfolioValue = totalsByCurrency(loans, 'amount');
  const totalOutstanding = totalsByCurrency(loans, 'outstanding_balance');
  const activeCount = loans.filter(loan => loan.status === 'active').length;
  const pendingCount = loans.filter(loan => loan.status === 'submitted').length;
  const averageRate = loans.length
    ? loans.reduce((sum, loan) => sum + (loan.interest_rate || 0), 0) / loans.length
    : 0;

  if (loading) {
    return <div className="loans loans-list-page"><div className="loading">Loading loans...</div></div>;
  }

  return (
    <div className="loans loans-list-page">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Lending</div>
          <h1 className="sw-title">
            Loans{!seesAll && user.branch ? <span className="sw-title-meta"> · {user.branch}</span> : ''}
          </h1>
          <p className="sw-subtitle">Take applications, move each loan through review, approval and disbursement, and follow it to the last instalment.</p>
        </div>
        <div className="sw-head-actions">
          {can('loans.apply') && (
            <button className="btn-primary" onClick={openApplication}>
              <FiPlus size={20} />
              New application
            </button>
          )}
        </div>
      </div>

      {/* Summary strip */}
      <div className="loans-summary">
        <div className="summary-card">
          <p className="summary-label">Total portfolio</p>
          <h3 className="summary-value multi-currency">{formatTotals(totalPortfolioValue)}</h3>
          <span className="summary-subtext">{activeCount} active, {pendingCount} awaiting approval</span>
        </div>
        <div className="summary-card">
          <p className="summary-label">Outstanding balance</p>
          <h3 className="summary-value multi-currency">{formatTotals(totalOutstanding)}</h3>
          <span className="summary-subtext">Amount due</span>
        </div>
        <div className="summary-card">
          <p className="summary-label">Average interest rate</p>
          <h3 className="summary-value">{averageRate.toFixed(1)}%</h3>
          <span className="summary-subtext">Per annum</span>
        </div>
        <div className="summary-card">
          <p className="summary-label">Total loans</p>
          <h3 className="summary-value">{loans.length}</h3>
          <span className="summary-subtext">All statuses</span>
        </div>
      </div>

      {/* Filters */}
      <div className="filters-section">
        <div className="search-bar">
          <FiSearch size={20} />
          <input
            type="text"
            placeholder="Search by loan ID or customer"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="search-input"
          />
        </div>

        {seesAll && branches.length > 0 && (
          <select
            value={branchFilter}
            onChange={(e) => setBranchFilter(e.target.value)}
            className="filter-select"
          >
            <option value="">All branches</option>
            {branches.map(b => <option key={b.branch_id} value={b.branch_id}>{b.name}</option>)}
          </select>
        )}

        <select
          value={filterStatus}
          onChange={(e) => setFilterStatus(e.target.value)}
          className="filter-select"
        >
          <option value="all">All statuses</option>
          <option value="submitted">Awaiting review</option>
          <option value="reviewed">Awaiting approval</option>
          <option value="approved">Approved (to disburse)</option>
          <option value="active">Active</option>
          <option value="completed">Completed</option>
          <option value="defaulted">Defaulted</option>
          <option value="rejected">Rejected</option>
        </select>
      </div>

      {/* Loans Table */}
      <div className="loans-table-container">
        <table className="loans-table">
          <thead>
            <tr>
              <th>Loan ID</th>
              <th>Customer</th>
              <th className="num">Amount</th>
              <th>Status</th>
              <th className="num">Rate</th>
              <th className="num">Term</th>
              <th className="num">Monthly</th>
              <th className="num">Outstanding</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {filteredLoans.length === 0 && (
              <tr>
                <td colSpan="9" className="empty-row">
                  No loans yet. Choose "New application" to add one.
                </td>
              </tr>
            )}
            {filteredLoans.map(loan => (
              <tr key={loan.loan_id}>
                <td className="loan-id">{loan.loan_id}</td>
                <td className="customer-name">
                  {loan.customer_name}
                  {loan.product_name && <div className="sub">{loan.product_name}</div>}
                  {seesAll && loan.customer_branch_name && <div className="sub">{loan.customer_branch_name}</div>}
                </td>
                <td className="amount">{money(loan.amount, loan.currency)}</td>
                <td>
                  <span className={`status-badge ${loan.status}`}>
                    {statusLabel(loan.status)}
                  </span>
                  {loan.ai && (
                    <div className="ai-list-badge" title={`AI-Credit ${loan.ai.score} (${loan.ai.band}), PD ${(loan.ai.pd * 100).toFixed(1)}%`}>
                      <span className={`sw-chip sw-chip-${loan.ai.tone === 'good' ? 'good' : loan.ai.tone === 'warning' ? 'warning' : loan.ai.tone === 'serious' ? 'serious' : 'critical'}`}>
                        AI {loan.ai.score} · {loan.ai.band}
                      </span>
                      {['submitted', 'reviewed', 'approved'].includes(loan.status) && ROUTES[loan.ai.route] && (
                        <span className="sw-chip">{ROUTES[loan.ai.route].short}</span>
                      )}
                      {loan.ai.fraud_suspected && <span className="sw-chip sw-chip-serious">Fraud flag</span>}
                    </div>
                  )}
                  {!loan.ai && loan.risk_rating && ['submitted', 'reviewed', 'approved'].includes(loan.status) && (
                    <div>
                      <span className={`risk-badge ${RATING_CLASS[loan.risk_rating]}`} title={loan.score_recommendation}>
                        {loan.credit_score} · {loan.risk_rating}
                      </span>
                    </div>
                  )}
                  {loan.in_arrears && (
                    <div>
                      <span className={`status-badge ${loan.in_default ? 'defaulted' : 'overdue'}`}>
                        {loan.days_in_arrears} days overdue{loan.in_default ? ' · default' : ''}
                      </span>
                    </div>
                  )}
                </td>
                <td className="num">{loan.interest_rate}%</td>
                <td className="num">{loan.term_months}m</td>
                <td className="num">{money(loan.monthly_payment, loan.currency)}</td>
                <td className="outstanding num">{money(loan.outstanding_balance, loan.currency)}</td>
                <td className="actions">
                  <button
                    className="btn-icon"
                    onClick={() => handleViewDetails(loan)}
                    title="View Details"
                  >
                    <FiEye size={18} />
                  </button>
                  {loan.status === 'submitted' && can('loans.review') && (
                    <button
                      className="btn-icon approve"
                      onClick={() => openAction(loan, 'review')}
                      title="Review & Verify"
                    >
                      <FiClipboard size={18} />
                    </button>
                  )}
                  {loan.status === 'reviewed' && can('loans.approve') && (
                    loan.reviewed_by_id === user.user_id ? (
                      <span className="btn-icon disabled" title="You reviewed this loan - a different manager must approve it">
                        <FiCheck size={18} />
                      </span>
                    ) : (
                      <button
                        className="btn-icon approve"
                        onClick={() => openAction(loan, 'approve')}
                        title="Approve"
                      >
                        <FiCheck size={18} />
                      </button>
                    )
                  )}
                  {['submitted', 'reviewed'].includes(loan.status) && can('loans.reject') && (
                    <button
                      className="btn-icon delete"
                      onClick={() => openAction(loan, 'reject')}
                      title="Reject"
                    >
                      <FiXCircle size={18} />
                    </button>
                  )}
                  {loan.status === 'approved' && can('loans.disburse') && (
                    <button
                      className="btn-icon approve"
                      onClick={() => openAction(loan, 'disburse')}
                      title="Disburse"
                    >
                      <FiSend size={18} />
                    </button>
                  )}
                  {['active', 'defaulted'].includes(loan.status) && can('payments.record') && (
                    <button
                      className="btn-icon approve"
                      onClick={() => setPaymentLoanId(loan.loan_id)}
                      title="Record Payment"
                    >
                      <FiDollarSign size={18} />
                    </button>
                  )}
                  {['active', 'completed', 'defaulted'].includes(loan.status) && (
                    <button
                      className="btn-icon"
                      onClick={() => openAction(loan, 'schedule')}
                      title="Repayment Schedule"
                    >
                      <FiCalendar size={18} />
                    </button>
                  )}
                  <button
                    className="btn-icon"
                    onClick={() => handlePrint(loan, 'application')}
                    title="Print Application Form"
                  >
                    <FiPrinter size={18} />
                  </button>
                  {canPrintAgreement(loan) && (
                    <button
                      className="btn-icon"
                      onClick={() => handlePrint(loan, 'agreement')}
                      title="Print Loan Agreement"
                    >
                      <FiFileText size={18} />
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* New Loan Application Modal */}
      {showApplication && (
        <div className="modal-overlay" onClick={() => setShowApplication(false)}>
          <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>New loan application</h3>
              <button onClick={() => setShowApplication(false)} className="btn-close">
                <FiX size={24} />
              </button>
            </div>

            <form onSubmit={handleSubmitApplication} className="modal-form">
              <h4 className="form-section-title">Loan product</h4>
              <div className="form-group">
                <label>Product *</label>
                <select value={loanForm.product_id} onChange={chooseProduct} required>
                  <option value="">Choose a loan product...</option>
                  {products.map(p => (
                    <option key={p.product_id} value={p.product_id}>{p.name} ({p.code}) · {p.currencies.join(' / ')}</option>
                  ))}
                </select>
                {products.length === 0 && (
                  <small className="field-hint">No active loan products. An administrator must set one up under Loan Products.</small>
                )}
              </div>
              {product && (
                <div className="product-summary">
                  <div><span>Interest</span><strong>{product.min_interest_rate ?? product.interest_rate}% – {product.max_interest_rate ?? product.interest_rate}% p.a.</strong></div>
                  <div><span>Term</span><strong>{product.min_term} – {product.max_term} months</strong></div>
                  <div><span>Admin fee</span><strong>{product.admin_fee_rate}%</strong></div>
                  <div><span>Penalty</span><strong>{product.penalty_rate}% / month{product.penalty_grace_days ? ` after ${product.penalty_grace_days} days` : ''}</strong></div>
                  <div><span>For</span><strong>{product.eligible_employment.join(', ')} employees</strong></div>
                  {product.max_salary_share && <div><span>Affordability</span><strong>up to {product.max_salary_share}% of salary</strong></div>}
                </div>
              )}

              <h4 className="form-section-title">Applicant</h4>

              <div className="form-group">
                <label>Customer *</label>
                <select value={loanForm.customer_id} onChange={updateLoanField('customer_id')} required>
                  <option value="">Select a registered customer...</option>
                  {customers.map(c => (
                    <option key={c.customer_id} value={c.customer_id}>
                      {customerName(c)} ({c.national_id || c.customer_id})
                    </option>
                  ))}
                </select>
                {customers.length === 0 && (
                  <small className="field-hint">
                    No customers found. Register the customer on the Customers page first.
                  </small>
                )}
              </div>

              {selectedCustomer && (
                <div className="applicant-summary">
                  <div><span>Employer / sector</span><strong>{selectedCustomer.employment_sector || '—'}</strong></div>
                  <div><span>Employment status</span><strong>{selectedCustomer.employment_status || '—'}</strong></div>
                  <div><span>Net salary</span><strong>{money(selectedCustomer.net_salary, selectedCustomer.salary_currency)}</strong></div>
                  <div><span>Other income</span><strong>{money(selectedCustomer.other_income, selectedCustomer.salary_currency)}</strong></div>
                  <div><span>Bank</span><strong>{[selectedCustomer.bank_name, selectedCustomer.bank_branch].filter(Boolean).join(', ') || '—'}</strong></div>
                  <div><span>Declaration</span><strong>{selectedCustomer.declaration_accepted ? 'Accepted' : 'Not accepted'}</strong></div>
                  <div>
                    <span>Required documents</span>
                    <strong>{REQUIRED_DOCUMENT_TYPES.length - missingDocuments.length} of {REQUIRED_DOCUMENT_TYPES.length}</strong>
                  </div>
                </div>
              )}

              {notEligible && (
                <p className="repayment-warning docs-missing-warning">
                  <FiAlertTriangle size={16} />
                  {product.name} is only for {product.eligible_employment.join(', ')} employees. This customer is {selectedCustomer.employment_status}.
                </p>
              )}

              {selectedCustomer && missingDocuments.length > 0 && (
                <p className="repayment-warning docs-missing-warning">
                  <FiAlertTriangle size={16} />
                  Missing documents: {missingDocuments.join(', ')}. Upload them on the Customers page
                  (folder icon) before this loan is approved.
                </p>
              )}

              <h4 className="form-section-title">Loan application</h4>

              <div className="form-row">
                <div className="form-group form-group-small">
                  <label>Currency *</label>
                  <select value={loanForm.currency} onChange={updateLoanField('currency')}>
                    {(product ? product.currencies : CURRENCIES).map(cur => <option key={cur} value={cur}>{cur}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Amount requested ({loanForm.currency}) *</label>
                  <input
                    type="number"
                    min={amountLimits[0] || 1}
                    max={amountLimits[1] || undefined}
                    step="0.01"
                    value={loanForm.amount}
                    onChange={updateLoanField('amount')}
                    required
                  />
                  {(amountLimits[0] || amountLimits[1]) && (
                    <small className="field-hint neutral">
                      {amountLimits[0] ? `From ${money(amountLimits[0], loanForm.currency)}` : ''}
                      {amountLimits[0] && amountLimits[1] ? ' ' : ''}
                      {amountLimits[1] ? `up to ${money(amountLimits[1], loanForm.currency)}` : ''}
                    </small>
                  )}
                </div>
                <div className="form-group">
                  <label>Tenure (months) *</label>
                  <input
                    type="number"
                    min={product ? product.min_term : 1}
                    max={product ? product.max_term : 120}
                    value={loanForm.term_months}
                    onChange={updateLoanField('term_months')}
                    required
                  />
                </div>
                <div className="form-group">
                  <label>Interest rate (% per annum) *</label>
                  <input
                    type="number"
                    min={product?.min_interest_rate ?? 0}
                    max={product?.max_interest_rate ?? 100}
                    step="0.1"
                    value={loanForm.interest_rate}
                    onChange={updateLoanField('interest_rate')}
                    required
                  />
                </div>
              </div>

              <div className="form-group">
                <label>Purpose of the loan *</label>
                <input
                  type="text"
                  placeholder="e.g. School fees, business stock, home improvement"
                  value={loanForm.loan_purpose}
                  onChange={updateLoanField('loan_purpose')}
                  required
                />
              </div>

              <div className="form-row">
                <div className="form-group">
                  <label>Type of security *</label>
                  <select value={loanForm.collateral_type} onChange={updateLoanField('collateral_type')}>
                    {SECURITY_TYPES.map(type => <option key={type}>{type}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Security value ({loanForm.currency})</label>
                  <input
                    type="number"
                    min="0"
                    step="0.01"
                    value={loanForm.collateral_value}
                    onChange={updateLoanField('collateral_value')}
                  />
                </div>
              </div>

              {/* Repayment calculation */}
              {repayment && (
                <div className={`repayment-summary ${overLimit ? 'warning' : ''}`}>
                  <div>
                    <span>Monthly instalment</span>
                    <strong>{money(repayment.monthly, loanForm.currency)}</strong>
                  </div>
                  <div>
                    <span>Total interest</span>
                    <strong>{money(repayment.interest, loanForm.currency)}</strong>
                  </div>
                  <div>
                    <span>Total repayment</span>
                    <strong>{money(repayment.total, loanForm.currency)}</strong>
                  </div>
                  <div>
                    <span>Admin fee ({feeRate * 100}%, added to loan)</span>
                    <strong>{money(repayment.adminFee, loanForm.currency)}</strong>
                  </div>
                  <div>
                    <span>Amount financed</span>
                    <strong>{money(repayment.financed, loanForm.currency)}</strong>
                  </div>
                  <div>
                    <span>Paid out to customer</span>
                    <strong>{money(repayment.netPayout, loanForm.currency)}</strong>
                  </div>
                  {salaryShare !== null && (
                    <div>
                      <span>
                        Share of net salary
                        {salaryCurrency !== loanForm.currency && (
                          <small className="fx-note"> (salary converted from {salaryCurrency} at {zigPerUsd} ZiG/USD)</small>
                        )}
                      </span>
                      <strong>{(salaryShare * 100).toFixed(1)}%</strong>
                    </div>
                  )}
                  {selectedCustomer && salaryCurrency !== loanForm.currency && !zigPerUsd && (
                    <p className="repayment-warning">
                      The customer is paid in {salaryCurrency}, but no exchange rate has been entered, so affordability cannot be checked.
                    </p>
                  )}
                  {overLimit && (
                    <p className="repayment-warning">
                      <FiAlertTriangle size={16} />
                      The instalment is above {affordabilityLimit * 100}% of the customer's net salary (this product's guideline).
                      Consider a smaller amount or a longer tenure.
                    </p>
                  )}
                </div>
              )}

              <h4 className="form-section-title">Credit score</h4>
              {scorePreview || scoring ? (
                <ScoreCard result={scorePreview} loading={scoring} />
              ) : (
                <p className="field-hint neutral">Choose the product and customer and enter the amount and term to see the credit score.</p>
              )}

              <div className="modal-actions">
                <button type="button" onClick={() => setShowApplication(false)} className="btn-secondary">
                  Cancel
                </button>
                <button type="submit" className="btn-primary" disabled={submitting}>
                  {submitting ? 'Submitting...' : 'Submit application'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {paymentLoanId && (
        <RecordPayment
          preselectedLoanId={paymentLoanId}
          onClose={() => setPaymentLoanId(null)}
          onRecorded={fetchLoans}
        />
      )}

      {/* Approve / Reject / Disburse / Schedule Modal */}
      {actionLoan && actionType && (
        <div className="modal-overlay" onClick={closeAction}>
          <div
            className={`modal ${['schedule', 'review', 'approve', 'reject'].includes(actionType) ? 'modal-wide loan-action-wide' : ''}`}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="modal-header">
              <h3>
                {actionType === 'review' && 'Review and verify'}
                {actionType === 'approve' && 'Approve loan'}
                {actionType === 'reject' && 'Reject loan'}
                {actionType === 'disburse' && 'Disburse loan'}
                {actionType === 'schedule' && 'Repayment schedule'}
                {' · '}{actionLoan.loan_id}
              </h3>
              <button onClick={closeAction} className="btn-close">
                <FiX size={24} />
              </button>
            </div>

            <div className="action-loan-summary">
              <div><span>Customer</span><strong>{actionLoan.customer_name}</strong></div>
              <div><span>Amount</span><strong>{money(actionLoan.amount, actionLoan.currency)}</strong></div>
              <div><span>Tenure</span><strong>{actionLoan.term_months} months @ {actionLoan.interest_rate}%</strong></div>
              <div><span>Monthly instalment</span><strong>{money(actionLoan.monthly_payment, actionLoan.currency)}</strong></div>
              <div><span>Purpose</span><strong>{actionLoan.loan_purpose || '—'}</strong></div>
              <div><span>Security</span><strong>{actionLoan.collateral_type || '—'}</strong></div>
            </div>

            {['review', 'approve', 'reject'].includes(actionType) && (
              <section className="sw-section"><AIDecisionPanel loanId={actionLoan.loan_id} status={actionLoan.status} /></section>
            )}

            {['review', 'approve', 'reject'].includes(actionType) && (
              <div className="action-score">
                {storedScore(actionLoan) ? <ScoreCard result={storedScore(actionLoan)} /> : <p className="field-hint neutral">This loan has not been scored yet.</p>}
                {can('loans.review') && (
                  <button type="button" className="btn-secondary small" onClick={() => rescore(actionLoan)}
                    title="Recalculate with the latest documents, loans and exchange rate">
                    Re-score now{actionLoan.scored_at ? ` (last scored ${new Date(actionLoan.scored_at).toLocaleDateString('en-GB')})` : ''}
                  </button>
                )}
              </div>
            )}

            {actionType === 'schedule' ? (
              <>
                <div className="schedule-table-container">
                  <table className="loans-table schedule-table">
                    <thead>
                      <tr>
                        <th>#</th>
                        <th>Due date</th>
                        <th className="num">Principal</th>
                        <th className="num">Interest</th>
                        <th className="num">Instalment</th>
                        <th className="num">Paid</th>
                        <th className="num">Penalty</th>
                        <th className="num">Balance</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {schedule.map(row => (
                        <tr key={row.payment_number}>
                          <td className="sw-muted">{row.payment_number}</td>
                          <td className="nowrap">{row.due_date}</td>
                          <td className="num">{money(row.principal, actionLoan.currency)}</td>
                          <td className="num">{money(row.interest, actionLoan.currency)}</td>
                          <td className="num"><strong>{money(row.total, actionLoan.currency)}</strong></td>
                          <td className="num">
                            {money(row.paid, actionLoan.currency)}
                            {row.paid_date && <div className="sub">{row.paid_date}</div>}
                          </td>
                          <td className="num">
                            {row.penalty > 0 ? money(row.penalty, actionLoan.currency) : '—'}
                            {row.penalty_outstanding > 0 && <div className="sub">owing {money(row.penalty_outstanding, actionLoan.currency)}</div>}
                          </td>
                          <td className="num">{money(row.balance, actionLoan.currency)}</td>
                          <td>
                            <span className={`status-badge ${row.status}`}>{row.status}</span>
                            {row.days_overdue > 0 && <div className="sub">{row.days_overdue} days late</div>}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <div className="modal-actions">
                  <button onClick={closeAction} className="btn-secondary">Close</button>
                </div>
              </>
            ) : (
              <form onSubmit={handleActionSubmit} className="modal-form">
                {actionType === 'review' && (
                  <>
                    <p className="signing-as">
                      Signing as <strong>{user.full_name}</strong> ({user.role}) in the
                      "Reviewed and verified by" section. A different manager will then approve the loan.
                    </p>
                    <div className="form-group">
                      <label>Review notes</label>
                      <textarea
                        rows="3"
                        placeholder="e.g. Documents checked, employer confirmed, affordability OK"
                        value={actionForm.notes}
                        onChange={updateActionField('notes')}
                      />
                    </div>
                  </>
                )}

                {actionType === 'approve' && (
                  <>
                    <p className="signing-as">
                      Reviewed and verified by <strong>{actionLoan.reviewed_by}</strong>
                      {actionLoan.reviewed_at ? ` on ${actionLoan.reviewed_at.slice(0, 10)}` : ''}.
                      You are signing as <strong>{user.full_name}</strong> ({user.role}), the approving officer.
                    </p>
                    {actionLoan.decision_notes && (
                      <p className="field-hint neutral">Review notes: {actionLoan.decision_notes}</p>
                    )}
                    {user.approval_limit != null && actionLoan.amount > user.approval_limit && (
                      <p className="repayment-warning docs-missing-warning">
                        This loan is above your approval limit of {money(user.approval_limit, 'USD')}.
                      </p>
                    )}
                    <div className="form-group">
                      <label>Approval notes</label>
                      <textarea rows="3" value={actionForm.notes} onChange={updateActionField('notes')} />
                    </div>
                  </>
                )}

                {actionType === 'reject' && (
                  <>
                    <p className="signing-as">Rejecting as <strong>{user.full_name}</strong> ({user.role}).</p>
                    <div className="form-group">
                      <label>Reason for rejection *</label>
                      <textarea rows="3" value={actionForm.reason} onChange={updateActionField('reason')} required />
                    </div>
                  </>
                )}

                {actionType === 'disburse' && (
                  <>
                    <div className="form-row">
                      <div className="form-group">
                        <label>Disbursement date *</label>
                        <input type="date" value={actionForm.disbursement_date} onChange={updateActionField('disbursement_date')} required />
                      </div>
                      <div className="form-group">
                        <label>Method *</label>
                        <select value={actionForm.method} onChange={updateActionField('method')}>
                          {DISBURSEMENT_METHODS.map(m => <option key={m}>{m}</option>)}
                        </select>
                      </div>
                    </div>
                    <div className="form-group">
                      <label>Reference / transaction ID</label>
                      <input
                        type="text"
                        placeholder="e.g. bank transfer or EcoCash reference"
                        value={actionForm.reference}
                        onChange={updateActionField('reference')}
                      />
                    </div>
                    <div className="payout-box">
                      <div className="payout-total">
                        <span>Amount to pay out</span>
                        <strong>{money(actionLoan.amount, actionLoan.currency)}</strong>
                      </div>
                      <div>
                        <span>Admin fee ({actionLoan.admin_fee_percent}%) added to loan balance</span>
                        <strong>+ {money(actionLoan.admin_fee || actionLoan.amount * actionLoan.admin_fee_percent / 100, actionLoan.currency)}</strong>
                      </div>
                      <div>
                        <span>Amount financed</span>
                        <strong>
                          {money(actionLoan.amount_financed ?? actionLoan.amount * (1 + actionLoan.admin_fee_percent / 100), actionLoan.currency)}
                        </strong>
                      </div>
                    </div>
                    <small className="field-hint neutral">
                      The repayment schedule will be generated with the first instalment due one month after this date.
                    </small>
                  </>
                )}

                <div className="modal-actions">
                  <button type="button" onClick={closeAction} className="btn-secondary">Cancel</button>
                  <button
                    type="submit"
                    className={actionType === 'reject' ? 'btn-danger' : 'btn-primary'}
                    disabled={submitting}
                  >
                    {submitting ? 'Saving...' : (
                      actionType === 'review' ? 'Confirm review'
                        : actionType === 'approve' ? 'Approve loan'
                        : actionType === 'reject' ? 'Reject loan'
                          : 'Confirm disbursement'
                    )}
                  </button>
                </div>
              </form>
            )}
          </div>
        </div>
      )}

      {/* Details Modal */}
      {showDetails && selectedLoan && (
        <div className="modal-overlay" onClick={() => setShowDetails(false)}>
          <div className="modal modal-wide loan-detail-modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Loan {selectedLoan.loan_id}</h3>
              <button onClick={() => setShowDetails(false)} className="btn-close">
                <FiX size={24} />
              </button>
            </div>

            <div className="loan-hero">
              <div className="loan-hero-who">
                <span className={`status-badge ${selectedLoan.status}`}>{statusLabel(selectedLoan.status)}</span>
                <div className="loan-hero-name">{selectedLoan.customer_name}</div>
                <div className="loan-hero-sub">{selectedLoan.product_name || '—'} · {selectedLoan.term_months} months at {selectedLoan.interest_rate}%</div>
              </div>
              <div className="loan-hero-figures">
                <div><span>Amount</span><strong>{money(selectedLoan.amount, selectedLoan.currency)}</strong></div>
                <div><span>Monthly</span><strong>{money(selectedLoan.monthly_payment, selectedLoan.currency)}</strong></div>
                <div><span>Outstanding</span><strong>{money(selectedLoan.outstanding_balance, selectedLoan.currency)}</strong></div>
              </div>
            </div>

            {storedScore(selectedLoan) && <ScoreCard result={storedScore(selectedLoan)} compact />}

            <div className="loan-details-grid">
              <div className="detail-group">
                <h4>Loan information</h4>
                <div className="detail-item">
                  <span className="detail-label">Loan ID</span>
                  <span className="detail-value">{selectedLoan.loan_id}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Customer</span>
                  <span className="detail-value">{selectedLoan.customer_name}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Amount</span>
                  <span className="detail-value">{money(selectedLoan.amount, selectedLoan.currency)}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Purpose</span>
                  <span className="detail-value">{selectedLoan.loan_purpose || '—'}</span>
                </div>
              </div>

              <div className="detail-group">
                <h4>Dates</h4>
                <div className="detail-item">
                  <span className="detail-label">Application date</span>
                  <span className="detail-value">{selectedLoan.application_date || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Disbursement date</span>
                  <span className="detail-value">{selectedLoan.disbursement_date || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Maturity date</span>
                  <span className="detail-value">{selectedLoan.maturity_date || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Next payment due</span>
                  <span className="detail-value">{selectedLoan.next_payment_due || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Last payment</span>
                  <span className="detail-value">{selectedLoan.last_payment_date || '—'}</span>
                </div>
              </div>

              <div className="detail-group">
                <h4>Terms and security</h4>
                <div className="detail-item">
                  <span className="detail-label">Product</span>
                  <span className="detail-value">{selectedLoan.product_name || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Penalty / default</span>
                  <span className="detail-value">
                    {selectedLoan.penalty_rate}% per month
                    {selectedLoan.penalty_grace_days ? ` after ${selectedLoan.penalty_grace_days} days` : ''} · default after {selectedLoan.default_days} days
                  </span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Interest rate</span>
                  <span className="detail-value">{selectedLoan.interest_rate}% per annum</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Tenure</span>
                  <span className="detail-value">{selectedLoan.term_months} months</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Monthly instalment</span>
                  <span className="detail-value">{money(selectedLoan.monthly_payment, selectedLoan.currency)}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Type of security</span>
                  <span className="detail-value">{selectedLoan.collateral_type || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Security value</span>
                  <span className="detail-value">{money(selectedLoan.collateral_value, selectedLoan.currency)}</span>
                </div>
              </div>

              <div className="detail-group">
                <h4>Payment status</h4>
                <div className="detail-item">
                  <span className="detail-label">Status</span>
                  <span className={`detail-value status-${selectedLoan.status}`}>
                    {statusLabel(selectedLoan.status)}
                  </span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Total repayment</span>
                  <span className="detail-value">{money(selectedLoan.total_repayment, selectedLoan.currency)}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Admin fee (added to loan)</span>
                  <span className="detail-value">{money(selectedLoan.admin_fee, selectedLoan.currency)}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Amount financed</span>
                  <span className="detail-value">{money(selectedLoan.amount_financed, selectedLoan.currency)}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Paid out</span>
                  <span className="detail-value">{money(selectedLoan.net_disbursement, selectedLoan.currency)}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Amount paid</span>
                  <span className="detail-value">{money(selectedLoan.amount_paid, selectedLoan.currency)}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Outstanding</span>
                  <span className="detail-value">{money(selectedLoan.outstanding_balance, selectedLoan.currency)}</span>
                </div>
              </div>

              <div className="detail-group detail-wide">
                <h4>For and on behalf of ELAND</h4>
                <div className="detail-item">
                  <span className="detail-label">Reviewed and verified by</span>
                  <span className="detail-value">{selectedLoan.reviewed_by || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Approving officer</span>
                  <span className="detail-value">{selectedLoan.approved_by || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Decision date</span>
                  <span className="detail-value">{selectedLoan.approval_date || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Application captured by</span>
                  <span className="detail-value">{selectedLoan.applied_by || '—'}</span>
                </div>
                <div className="detail-item">
                  <span className="detail-label">Branch</span>
                  <span className="detail-value">{selectedLoan.branch_name || '—'}</span>
                </div>
                {selectedLoan.rejected_by && (
                  <div className="detail-item">
                    <span className="detail-label">Rejected by</span>
                    <span className="detail-value">{selectedLoan.rejected_by}</span>
                  </div>
                )}
                {selectedLoan.disbursed_by && (
                  <div className="detail-item">
                    <span className="detail-label">Disbursed by</span>
                    <span className="detail-value">{selectedLoan.disbursed_by}</span>
                  </div>
                )}
                {selectedLoan.decision_notes && (
                  <div className="detail-item">
                    <span className="detail-label">Notes</span>
                    <span className="detail-value">{selectedLoan.decision_notes}</span>
                  </div>
                )}
                {selectedLoan.rejection_reason && (
                  <div className="detail-item">
                    <span className="detail-label">Rejection reason</span>
                    <span className="detail-value">{selectedLoan.rejection_reason}</span>
                  </div>
                )}
                {selectedLoan.disbursement_method && (
                  <div className="detail-item">
                    <span className="detail-label">Disbursed via</span>
                    <span className="detail-value">
                      {selectedLoan.disbursement_method}
                      {selectedLoan.disbursement_reference ? ` (${selectedLoan.disbursement_reference})` : ''}
                    </span>
                  </div>
                )}
              </div>
            </div>

            <section className="sw-section">
              <AIDecisionPanel loanId={selectedLoan.loan_id} status={selectedLoan.status} />
            </section>

            <div className="modal-actions">
              <button onClick={() => setShowDetails(false)} className="btn-secondary">
                Close
              </button>
              <button onClick={() => handlePrint(selectedLoan, 'application')} className="btn-secondary">
                <FiPrinter size={16} /> Application form
              </button>
              {canPrintAgreement(selectedLoan) && (
                <button onClick={() => handlePrint(selectedLoan, 'agreement')} className="btn-primary">
                  <FiFileText size={16} /> Loan agreement
                </button>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default Loans;
