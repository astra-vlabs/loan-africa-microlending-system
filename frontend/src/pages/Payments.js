import React, { useState, useEffect, useCallback } from 'react';
import { FiPlus, FiSearch, FiPrinter, FiRotateCcw, FiDollarSign, FiPhone, FiUpload } from 'react-icons/fi';
import { paymentAPI } from '../api';
import { formatMoney, formatTotals } from '../utils/currency';
import RecordPayment from '../components/RecordPayment';
import ImportPayments from '../components/ImportPayments';
import { useAuth } from '../auth/AuthContext';
import { openPrintWindow, printReceipt } from '../utils/printDocuments';
import '../styles/Loans.css';
import '../styles/CustomerForm.css';
import '../styles/LoanForm.css';
import '../styles/Payments.css';
import '../styles/StaffAdmin.css';

const money = (value, currency) => formatMoney(value, currency || 'USD');

function Payments() {
  const { can } = useAuth();
  const canRecord = can('payments.record');
  const canReverse = can('payments.reverse');
  const [payments, setPayments] = useState([]);
  const [summary, setSummary] = useState({});
  const [arrears, setArrears] = useState([]);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('payments');
  const [searchTerm, setSearchTerm] = useState('');
  const [showRecord, setShowRecord] = useState(false);
  const [preselectedLoan, setPreselectedLoan] = useState('');
  const [showImport, setShowImport] = useState(false);

  const loadData = useCallback(async () => {
    try {
      const [paymentsResponse, arrearsResponse] = await Promise.all([
        paymentAPI.listPayments(),
        paymentAPI.getArrears()
      ]);
      setPayments(paymentsResponse.data.payments || []);
      setSummary(paymentsResponse.data.summary || {});
      setArrears(arrearsResponse.data.arrears || []);
    } catch (error) {
      console.error('Error loading payments:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const openRecord = (loanId = '') => {
    setPreselectedLoan(loanId);
    setShowRecord(true);
  };

  const handlePrint = (payment) => {
    const win = openPrintWindow();
    if (win) printReceipt(win, payment);
  };

  const handleReverse = async (payment) => {
    const reason = window.prompt(
      `Reverse receipt ${payment.receipt_number} for ${money(payment.received_amount, payment.received_currency)}?\n\nEnter the reason:`
    );
    if (!reason) return;
    try {
      await paymentAPI.reversePayment(payment.payment_id, { reason });
      alert(`Receipt ${payment.receipt_number} reversed. The loan balance has been restored.`);
      loadData();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not reverse the payment.');
    }
  };

  const term = searchTerm.toLowerCase();
  const filteredPayments = payments.filter(p =>
    !term ||
    p.receipt_number?.toLowerCase().includes(term) ||
    p.customer_name?.toLowerCase().includes(term) ||
    p.loan_id?.toLowerCase().includes(term) ||
    p.reference?.toLowerCase().includes(term)
  );
  const filteredArrears = arrears.filter(a =>
    !term || a.customer_name?.toLowerCase().includes(term) || a.loan_id?.toLowerCase().includes(term)
  );
  const totalArrears = arrears.reduce((totals, a) => {
    const cur = a.currency || 'USD';
    totals[cur] = (totals[cur] || 0) + a.arrears_amount + a.penalties_outstanding;
    return totals;
  }, {});
  const collected = (key) => {
    const totals = {};
    Object.entries(summary.by_currency || {}).forEach(([cur, values]) => { totals[cur] = values[key]; });
    return formatTotals(totals);
  };
  const inDefault = arrears.filter(a => a.in_default).length;

  if (loading) {
    return <div className="loans"><div className="loading">Loading payments...</div></div>;
  }

  return (
    <div className="loans payments-page">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Finance</div>
          <h1 className="sw-title">Payments &amp; collections</h1>
          <p className="sw-subtitle">Record repayments, print receipts and follow up on loans that have fallen behind.</p>
        </div>
        {canRecord && (
          <div className="sw-head-actions">
            <button className="btn-secondary import-btn" onClick={() => setShowImport(true)}>
              <FiUpload size={18} /> Import payments
            </button>
            <button className="btn-primary" onClick={() => openRecord()}>
              <FiPlus size={20} />
              Record payment
            </button>
          </div>
        )}
      </div>

      <div className="loans-summary">
        <div className="summary-card">
          <p className="summary-label">Collected today</p>
          <h3 className="summary-value multi-currency">{collected('collected_today')}</h3>
          <span className="summary-subtext">{new Date().toLocaleDateString('en-GB')}</span>
        </div>
        <div className="summary-card">
          <p className="summary-label">Collected this month</p>
          <h3 className="summary-value multi-currency">{collected('collected_this_month')}</h3>
          <span className="summary-subtext">All methods</span>
        </div>
        <div className="summary-card">
          <p className="summary-label">Total collected</p>
          <h3 className="summary-value multi-currency">{collected('collected_total')}</h3>
          <span className="summary-subtext">{summary.count || 0} payments</span>
        </div>
        <div className="summary-card">
          <p className="summary-label">In arrears</p>
          <h3 className="summary-value arrears-value multi-currency">{formatTotals(totalArrears)}</h3>
          <span className="summary-subtext">{arrears.length} loans, {inDefault} in default</span>
        </div>
      </div>

      <div className="filters-section">
        <div className="sw-tabs">
          <button className={`sw-tab ${tab === 'payments' ? 'active' : ''}`} onClick={() => setTab('payments')}>
            Payments ({payments.length})
          </button>
          <button className={`sw-tab ${tab === 'arrears' ? 'active' : ''}`} onClick={() => setTab('arrears')}>
            Arrears ({arrears.length})
          </button>
        </div>
        <div className="search-bar">
          <FiSearch size={20} />
          <input
            type="text"
            placeholder={tab === 'payments' ? 'Search receipt, customer, loan or reference...' : 'Search customer or loan...'}
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="search-input"
          />
        </div>
      </div>

      {tab === 'payments' ? (
        <div className="loans-table-container">
          <table className="loans-table">
            <thead>
              <tr>
                <th>Receipt</th>
                <th>Date</th>
                <th>Customer</th>
                <th>Loan</th>
                <th className="num">Amount</th>
                <th>Method</th>
                <th>Reference</th>
                <th>Received by</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredPayments.length === 0 && (
                <tr><td colSpan="10" className="empty-row">No payments recorded yet.</td></tr>
              )}
              {filteredPayments.map(p => (
                <tr key={p.payment_id} className={p.status === 'reversed' ? 'row-reversed' : ''}>
                  <td className="loan-id">{p.receipt_number}</td>
                  <td className="nowrap">{p.payment_date}</td>
                  <td className="customer-name">{p.customer_name}</td>
                  <td className="loan-id">{p.loan_id}</td>
                  <td className="amount">
                    {money(p.received_amount, p.received_currency)}
                    {p.converted && <div className="sub">= {money(p.amount, p.currency)} on the loan</div>}
                    {p.is_settlement && <div className="tag">settlement</div>}
                  </td>
                  <td>
                    {p.method}
                    {p.bank_name && <div className="sub">{p.bank_name}</div>}
                    {p.bank_account && <div className="sub">Acc {p.bank_account}</div>}
                    {p.cheque_number && <div className="sub">Cheque {p.cheque_number}</div>}
                    {p.phone_number && <div className="sub">{p.phone_number}</div>}
                    {p.employer_name && <div className="sub">{p.employer_name}</div>}
                    {p.employment_number && <div className="sub">Emp {p.employment_number}</div>}
                  </td>
                  <td>
                    {p.reference || '—'}
                    {p.import_batch && <div className="sub">imported · {p.import_batch}</div>}
                  </td>
                  <td>{p.received_by}</td>
                  <td>
                    <span className={`status-badge ${p.status}`}>{p.status}</span>
                  </td>
                  <td className="actions">
                    <button className="btn-icon" onClick={() => handlePrint(p)} title="Print Receipt">
                      <FiPrinter size={18} />
                    </button>
                    {p.status === 'completed' && canReverse && (
                      <button className="btn-icon delete" onClick={() => handleReverse(p)} title="Reverse Payment">
                        <FiRotateCcw size={18} />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="loans-table-container">
          <table className="loans-table">
            <thead>
              <tr>
                <th>Customer</th>
                <th>Loan</th>
                <th>Days overdue</th>
                <th className="num">Arrears</th>
                <th className="num">Penalty owing</th>
                <th className="num">Total due now</th>
                <th className="num">Outstanding</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredArrears.length === 0 && (
                <tr><td colSpan="8" className="empty-row">No loans in arrears.</td></tr>
              )}
              {filteredArrears.map(a => (
                <tr key={a.loan_id}>
                  <td className="customer-name">
                    {a.customer_name}
                    {a.customer_phone && (
                      <div className="sub"><FiPhone size={12} /> {a.customer_phone}</div>
                    )}
                    {a.employer && <div className="sub">{a.employer}</div>}
                  </td>
                  <td className="loan-id">{a.loan_id}</td>
                  <td>
                    <span className={`status-badge ${a.in_default ? 'defaulted' : 'overdue'}`}>
                      {a.days_in_arrears} days{a.in_default ? ' · default' : ''}
                    </span>
                  </td>
                  <td className="num">{money(a.arrears_amount, a.currency)}</td>
                  <td className="num">{money(a.penalties_outstanding, a.currency)}</td>
                  <td className="num"><strong>{money(a.arrears_amount + a.penalties_outstanding, a.currency)}</strong></td>
                  <td className="num">{money(a.outstanding_balance, a.currency)}</td>
                  <td className="actions">
                    {canRecord && (
                      <button className="btn-icon approve" onClick={() => openRecord(a.loan_id)} title="Record Payment">
                        <FiDollarSign size={18} />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showImport && (
        <ImportPayments onClose={() => setShowImport(false)} onImported={loadData} />
      )}

      {showRecord && (
        <RecordPayment
          preselectedLoanId={preselectedLoan}
          onClose={() => setShowRecord(false)}
          onRecorded={loadData}
        />
      )}
    </div>
  );
}

export default Payments;
