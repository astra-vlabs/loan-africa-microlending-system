import React, { useState, useEffect } from 'react';
import { FiX, FiCheckCircle, FiPrinter, FiAlertTriangle } from 'react-icons/fi';
import { loanAPI, paymentAPI, customerAPI, fxAPI } from '../api';
import { CURRENCIES, formatMoney, convertMoney } from '../utils/currency';
import { openPrintWindow, printReceipt } from '../utils/printDocuments';
import { useAuth } from '../auth/AuthContext';
import '../styles/Payments.css';

const FALLBACK_METHODS = ['Cash', 'EcoCash', 'OneMoney', 'InnBucks', 'Bank transfer',
  'Payroll deduction (stop order)', 'Cheque'];
const MOBILE_METHODS = ['EcoCash', 'OneMoney', 'InnBucks'];
const PAYROLL = 'Payroll deduction (stop order)';

const fullName = (c) => (c ? `${c.title ? `${c.title} ` : ''}${c.first_name || ''} ${c.last_name || ''}`.trim() : '');

// Zimbabwe mobile prefixes: Econet 077/078 (EcoCash), NetOne 071 (OneMoney)
const NETWORK_PREFIXES = { EcoCash: ['77', '78'], OneMoney: ['71'] };

const localPrefix = (number) => {
  const digits = String(number || '').replace(/\D/g, '');
  if (digits.startsWith('263')) return digits.slice(3, 5);
  if (digits.startsWith('0')) return digits.slice(1, 3);
  return digits.slice(0, 2);
};

// Pick the customer's number that matches the mobile money network
const pickNumber = (method, customer) => {
  const numbers = [customer?.phone, customer?.alternate_phone].filter(Boolean);
  const prefixes = NETWORK_PREFIXES[method];
  if (prefixes) {
    const match = numbers.find(n => prefixes.includes(localPrefix(n)));
    if (match) return match;
  }
  return numbers[0] || '';
};

// Details filled in from the customer's record for each payment method
const detailsFor = (method, customer) => {
  if (!customer) return {};
  const bank = customer.bank_name
    ? `${customer.bank_name}${customer.bank_branch ? ` (${customer.bank_branch})` : ''}`
    : '';
  if (method === 'Bank transfer' || method === 'Cheque') {
    return { bank_name: bank, bank_account: customer.account_number || '' };
  }
  if (MOBILE_METHODS.includes(method)) {
    return { phone_number: pickNumber(method, customer) };
  }
  if (method === PAYROLL) {
    return {
      employer_name: customer.employment_sector || '',
      employment_number: customer.employment_number || ''
    };
  }
  return {};
};

// What is missing from the customer's record for this method
const missingFor = (method, customer) => {
  if (!customer) return '';
  if ((method === 'Bank transfer' || method === 'Cheque') && !customer.account_number) return 'bank details';
  if (MOBILE_METHODS.includes(method) && !customer.phone && !customer.alternate_phone) return 'a phone number';
  if (method === PAYROLL && (!customer.employment_sector || !customer.employment_number)) return 'employer details';
  return '';
};

const money = (value, currency) => formatMoney(value, currency || 'USD');

const today = () => new Date().toISOString().slice(0, 10);
const round2 = (n) => Math.round(Number(n) * 100) / 100;

function RecordPayment({ preselectedLoanId = '', onClose, onRecorded }) {
  const { user } = useAuth();
  const [loans, setLoans] = useState([]);
  const [methods, setMethods] = useState(FALLBACK_METHODS);
  const [loanId, setLoanId] = useState(preselectedLoanId);
  const [form, setForm] = useState({
    amount: '', currency: '', method: 'Cash', reference: '', phone_number: '',
    bank_name: '', bank_account: '', cheque_number: '',
    employer_name: '', employment_number: '', paid_by: '',
    payment_date: today(), notes: ''
  });
  const [customer, setCustomer] = useState(null);
  const [settle, setSettle] = useState(false);
  const [zigPerUsd, setZigPerUsd] = useState(null);
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState(null);

  useEffect(() => {
    loanAPI.listLoans()
      .then(response => setLoans((response.data.loans || [])
        .filter(l => ['active', 'defaulted'].includes(l.status))))
      .catch(error => console.error('Error loading loans:', error));
    paymentAPI.getMethods()
      .then(response => setMethods(response.data.methods || FALLBACK_METHODS))
      .catch(() => setMethods(FALLBACK_METHODS));
  }, []);

  const loan = loans.find(l => l.loan_id === loanId);
  const loanCurrency = loan?.currency || 'USD';
  const paidIn = form.currency || loanCurrency;
  const convertedAmount = form.amount ? convertMoney(form.amount, paidIn, loanCurrency, zigPerUsd) : null;
  const customerId = loan?.customer_id;

  // Load the borrower's banking details when a loan is chosen
  useEffect(() => {
    setCustomer(null);
    if (!customerId) return;
    customerAPI.getCustomer(customerId)
      .then(response => setCustomer(response.data))
      .catch(error => console.error('Error loading customer:', error));
  }, [customerId]);

  // Fill in the payer's details from the customer's record
  useEffect(() => {
    setForm(current => ({
      ...current,
      paid_by: fullName(customer),
      ...detailsFor(current.method, customer)
    }));
  }, [customer]);

  useEffect(() => {
    setForm(current => ({ ...current, ...detailsFor(form.method, customer) }));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [form.method]);

  const missingDetails = missingFor(form.method, customer);
  const customerNumbers = [customer?.phone, customer?.alternate_phone].filter(Boolean);

  const update = (field) => (e) => {
    setForm({ ...form, [field]: e.target.value });
    if (field === 'amount') setSettle(false);
  };

  // Quick amounts are in the loan's currency; convert them if the customer pays in the other one
  const quickAmount = (amount, isSettlement = false) => {
    const value = convertMoney(amount, loanCurrency, paidIn, zigPerUsd);
    if (value === null) {
      alert(`No exchange rate has been entered for ${form.payment_date}, so the ${paidIn} amount cannot be worked out.`);
      return;
    }
    setForm({ ...form, amount: round2(value).toFixed(2) });
    setSettle(isSettlement);
  };

  const changeCurrency = (e) => {
    const next = e.target.value;
    let amount = form.amount;
    if (settle && loan) {
      const value = convertMoney(loan.settlement_amount, loanCurrency, next, zigPerUsd);
      amount = value === null ? '' : round2(value).toFixed(2);
    }
    setForm({ ...form, currency: next, amount });
  };

  // Exchange rate in force on the payment date
  useEffect(() => {
    fxAPI.current(form.payment_date)
      .then(response => setZigPerUsd(response.data.rate?.zig_per_usd || null))
      .catch(() => setZigPerUsd(null));
  }, [form.payment_date]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!loan) {
      alert('Please select a loan.');
      return;
    }
    if (settle && !window.confirm(
      `Settle loan ${loan.loan_id} in full for ${money(form.amount, paidIn)}? The loan will be closed.`
    )) {
      return;
    }
    setSaving(true);
    try {
      const response = await paymentAPI.recordPayment(loan.loan_id, {
        ...form,
        currency: paidIn,
        amount: Number(form.amount),
        settle
      });
      setResult(response.data);
      onRecorded && onRecorded(response.data.payment);
    } catch (error) {
      console.error('Error recording payment:', error);
      alert(error.response?.data?.error || 'Could not record the payment. Please try again.');
    } finally {
      setSaving(false);
    }
  };

  const handlePrint = () => {
    const win = openPrintWindow();
    if (win) printReceipt(win, result.payment);
  };

  // ---- Success screen ----
  if (result) {
    const p = result.payment;
    return (
      <div className="modal-overlay" onClick={onClose}>
        <div className="modal" onClick={(e) => e.stopPropagation()}>
          <div className="modal-header">
            <h3>Payment Recorded</h3>
            <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
          </div>
          <div className="payment-success">
            <FiCheckCircle size={44} />
            <h2>{money(p.received_amount, p.received_currency)}</h2>
            {p.converted && (
              <p className="fx-note">= {money(p.amount, p.currency)} at {p.exchange_rate} ZiG per USD</p>
            )}
            <p>Receipt <strong>{p.receipt_number}</strong> · {p.customer_name} · {p.loan_id}</p>
          </div>
          <div className="payment-breakdown">
            {p.penalty_paid > 0 && <div><span>Penalty interest</span><strong>{money(p.penalty_paid, p.currency)}</strong></div>}
            <div><span>Interest</span><strong>{money(p.interest_paid, p.currency)}</strong></div>
            <div><span>Principal</span><strong>{money(p.principal_paid, p.currency)}</strong></div>
            {p.is_settlement && <div><span>Interest waived (early settlement)</span><strong>{money(p.interest_waived, p.currency)}</strong></div>}
            <div className="total"><span>Balance remaining</span><strong>{money(p.balance_after, p.currency)}</strong></div>
          </div>
          {result.loan_status === 'completed' && (
            <p className="payment-closed">This loan is now fully paid and has been closed.</p>
          )}
          <div className="modal-actions">
            <button className="btn-secondary" onClick={onClose}>Close</button>
            <button className="btn-primary" onClick={handlePrint}>
              <FiPrinter size={16} /> Print Receipt
            </button>
          </div>
        </div>
      </div>
    );
  }

  // ---- Payment form ----
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Record Payment</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>

        <form onSubmit={handleSubmit} className="modal-form">
          <div className="form-group">
            <label>Loan *</label>
            <select value={loanId} onChange={(e) => { setLoanId(e.target.value); setSettle(false); }} required>
              <option value="">Select an active loan...</option>
              {loans.map(l => (
                <option key={l.loan_id} value={l.loan_id}>
                  {l.customer_name} · {l.loan_id} · balance {money(l.outstanding_balance, l.currency)}
                  {l.in_arrears ? ` · ${l.days_in_arrears} days in arrears` : ''}
                </option>
              ))}
            </select>
          </div>

          {loan && (
            <>
              <div className={`loan-position ${loan.in_default ? 'default' : loan.in_arrears ? 'arrears' : ''}`}>
                <div><span>Outstanding balance</span><strong>{money(loan.outstanding_balance, loanCurrency)}</strong></div>
                <div><span>Next instalment</span><strong>{money(loan.next_instalment_amount, loanCurrency)} due {loan.next_instalment_date || '—'}</strong></div>
                <div><span>Arrears (overdue instalments)</span><strong>{money(loan.arrears_amount, loanCurrency)}</strong></div>
                <div><span>Penalty interest owing</span><strong>{money(loan.penalties_outstanding, loanCurrency)}</strong></div>
                <div><span>Days in arrears</span><strong>{loan.days_in_arrears || 0}</strong></div>
                <div><span>Early settlement amount today</span><strong>{money(loan.settlement_amount, loanCurrency)}</strong></div>
              </div>
              {loan.in_default && (
                <p className="repayment-warning docs-missing-warning">
                  <FiAlertTriangle size={16} />
                  This loan is more than 15 days overdue and is in default under the loan agreement.
                </p>
              )}

              <div className="quick-amounts">
                <span>Quick amounts:</span>
                {loan.arrears_amount + loan.penalties_outstanding > 0 && (
                  <button type="button" onClick={() => quickAmount(loan.arrears_amount + loan.penalties_outstanding)}>
                    Arrears + penalties
                  </button>
                )}
                {loan.next_instalment_amount > 0 && (
                  <button type="button" onClick={() => quickAmount(
                    (loan.arrears_amount > 0 ? loan.arrears_amount : loan.next_instalment_amount) + loan.penalties_outstanding
                  )}>
                    {loan.arrears_amount > 0 ? 'Amount overdue' : 'Next instalment'}
                  </button>
                )}
                {loan.settlement_amount > 0 && (
                  <button type="button" className="settle" onClick={() => quickAmount(loan.settlement_amount, true)}>
                    Settle in full ({money(loan.settlement_amount, loanCurrency)})
                  </button>
                )}
              </div>
            </>
          )}

          <div className="form-row">
            <div className="form-group">
              <label>Amount Received ({paidIn}) *</label>
              <input type="number" min="0.01" step="0.01" value={form.amount} onChange={update('amount')} required />
              {settle && <small className="field-hint neutral">Early settlement: the loan will be closed.</small>}
              {loan && paidIn !== loanCurrency && form.amount && (
                convertedAmount === null ? (
                  <small className="field-hint">No exchange rate entered for this date. Ask an administrator to enter it.</small>
                ) : (
                  <small className="field-hint neutral">
                    = {money(convertedAmount, loanCurrency)} on the loan, at {zigPerUsd} ZiG per USD
                  </small>
                )
              )}
            </div>
            <div className="form-group form-group-small">
              <label>Paid In</label>
              <select value={paidIn} onChange={changeCurrency}>
                {CURRENCIES.map(cur => <option key={cur} value={cur}>{cur}</option>)}
              </select>
            </div>
            <div className="form-group">
              <label>Payment Date *</label>
              <input type="date" max={today()} value={form.payment_date} onChange={update('payment_date')} required />
            </div>
          </div>

          <div className="form-row">
            <div className="form-group">
              <label>Payment Method *</label>
              <select value={form.method} onChange={update('method')}>
                {methods.map(m => <option key={m}>{m}</option>)}
              </select>
            </div>
            {form.method === 'Cheque' ? (
              <div className="form-group">
                <label>Cheque Number *</label>
                <input type="text" value={form.cheque_number} onChange={update('cheque_number')} required />
              </div>
            ) : (
              <div className="form-group">
                <label>
                  {form.method === PAYROLL ? 'Payroll / Stop Order Reference' : 'Reference / Transaction ID'}
                  {form.method !== 'Cash' ? ' *' : ''}
                </label>
                <input
                  type="text"
                  value={form.reference}
                  onChange={update('reference')}
                  placeholder={
                    form.method === 'Cash' ? 'Optional for cash'
                      : form.method === PAYROLL ? 'e.g. SSB schedule / batch number'
                        : 'e.g. MP260924.1234.A12345'
                  }
                  required={form.method !== 'Cash'}
                />
              </div>
            )}
            {(form.method === 'Bank transfer' || form.method === 'Cheque') && (
              <>
                <div className="form-group">
                  <label>{form.method === 'Cheque' ? 'Drawer Bank *' : 'Bank Name *'}</label>
                  <input type="text" value={form.bank_name} onChange={update('bank_name')} required />
                </div>
                <div className="form-group">
                  <label>Account Number *</label>
                  <input type="text" value={form.bank_account} onChange={update('bank_account')} required />
                </div>
              </>
            )}
            {MOBILE_METHODS.includes(form.method) && (
              <div className="form-group">
                <label>Paid From Number *</label>
                <input
                  type="tel"
                  list="customer-numbers"
                  placeholder="+263..."
                  value={form.phone_number}
                  onChange={update('phone_number')}
                  required
                />
                <datalist id="customer-numbers">
                  {customerNumbers.map(n => <option key={n} value={n} />)}
                </datalist>
              </div>
            )}
            {form.method === PAYROLL && (
              <>
                <div className="form-group">
                  <label>Employer / Ministry *</label>
                  <input type="text" value={form.employer_name} onChange={update('employer_name')} required />
                </div>
                <div className="form-group">
                  <label>Employment Number *</label>
                  <input type="text" value={form.employment_number} onChange={update('employment_number')} required />
                </div>
              </>
            )}
          </div>

          {customer && form.method !== 'Cash' && (
            <small className="field-hint neutral">
              {missingDetails
                ? `This customer has no ${missingDetails} on record. Type them in, or add them on the Customers page.`
                : 'Filled in from the customer\'s record. Change anything that is different for this payment.'}
            </small>
          )}

          <div className="form-row">
            <div className="form-group">
              <label>Paid By</label>
              <input
                type="text"
                value={form.paid_by}
                onChange={update('paid_by')}
                placeholder="Name of the person who paid"
              />
            </div>
            <div className="form-group">
              <label>Received By</label>
              <input type="text" value={user.full_name} disabled title="Recorded automatically from your login" />
            </div>
            <div className="form-group">
              <label>Notes</label>
              <input type="text" value={form.notes} onChange={update('notes')} />
            </div>
          </div>

          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn-primary" disabled={saving || !loan}>
              {saving ? 'Saving...' : settle ? 'Settle Loan' : 'Record Payment'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default RecordPayment;
