import React, { useState, useEffect } from 'react';
import { FiX, FiDownload, FiUpload, FiCheckCircle, FiAlertCircle, FiFileText, FiPrinter } from 'react-icons/fi';
import { paymentAPI } from '../api';
import { openPrintWindow, printReceipts } from '../utils/printDocuments';
import { CURRENCIES, formatMoney, formatTotals } from '../utils/currency';

const FALLBACK_METHODS = ['Payroll deduction (stop order)', 'Bank transfer', 'EcoCash', 'OneMoney', 'InnBucks', 'Cash', 'Cheque'];

const money = (value, currency) => formatMoney(value, currency || 'USD');

const today = () => new Date().toISOString().slice(0, 10);

const toCSV = (header, rows) => {
  const escape = (value) => {
    const text = value === null || value === undefined ? '' : String(value);
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  return '\ufeff' + [header, ...rows].map(row => row.map(escape).join(',')).join('\r\n');
};

const download = (filename, content) => {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
};

function ImportPayments({ onClose, onImported }) {
  const [methods, setMethods] = useState(FALLBACK_METHODS);
  const [defaults, setDefaults] = useState({
    method: 'Payroll deduction (stop order)', payment_date: today(), batch_reference: '', currency: ''
  });
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [showOnly, setShowOnly] = useState('all');

  useEffect(() => {
    paymentAPI.getMethods()
      .then(response => setMethods(response.data.methods || FALLBACK_METHODS))
      .catch(() => setMethods(FALLBACK_METHODS));
  }, []);

  const updateDefault = (field) => (e) => {
    setDefaults({ ...defaults, [field]: e.target.value });
    setPreview(null);       // defaults changed: the file must be checked again
  };

  const downloadTemplate = () => {
    download('payment_import_template.csv', toCSV(
      ['Loan ID', 'National ID', 'Employment Number', 'Customer Name', 'Amount', 'Currency', 'Payment Date', 'Method', 'Reference', 'Notes'],
      [
        ['LOAN-XXXXXXXX', '', '', 'Tendai Moyo', '180.05', 'USD', '', '', '', ''],
        ['', '63-123456A78', '', 'Rudo Chikore', '2500.00', 'ZiG', '', '', '', ''],
        ['', '', 'EC12345', 'Farai Dube', '120.00', '', '', '', '', 'September deduction']
      ]
    ));
  };

  const check = async (chosen) => {
    const target = chosen || file;
    if (!target) return;
    setFile(target);
    setPreview(null);
    setBusy(true);
    try {
      const response = await paymentAPI.importPayments(target, defaults, false);
      setPreview(response.data);
      setShowOnly(response.data.summary.invalid ? 'problems' : 'all');
    } catch (error) {
      alert(error.response?.data?.error || 'Could not read the file.');
    } finally {
      setBusy(false);
    }
  };

  const confirmImport = async () => {
    const { valid, invalid } = preview.summary;
    const message = `Record ${valid} payment(s) totalling ${formatTotals(preview.summary.by_currency || {})}?` +
      (invalid ? `\n\nThe ${invalid} row(s) with problems will be skipped.` : '');
    if (!window.confirm(message)) return;
    setBusy(true);
    try {
      const response = await paymentAPI.importPayments(file, defaults, true);
      setResult(response.data);
      onImported && onImported();
    } catch (error) {
      alert(error.response?.data?.error || 'The import failed. Nothing was saved.');
    } finally {
      setBusy(false);
    }
  };

  const printAll = () => {
    const win = openPrintWindow();
    if (win) printReceipts(win, result.payments);
  };

  const downloadResults = () => {
    download(`payment_import_${result.summary.batch_id}.csv`, toCSV(
      ['Receipt', 'Date', 'Customer', 'Loan', 'Amount', 'Method', 'Reference', 'Balance After'],
      result.payments.map(p => [p.receipt_number, p.payment_date, p.customer_name, p.loan_id, p.amount,
        p.method, p.reference, p.balance_after])
    ));
  };

  const rows = preview?.rows || [];
  const visibleRows = showOnly === 'problems' ? rows.filter(r => !r.ok) : rows;

  return (
    <div className="modal-overlay" onClick={result ? undefined : onClose}>
      <div className="modal modal-wide import-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>Import Payments</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>

        {result ? (
          <>
            <div className="import-done">
              <FiCheckCircle size={40} />
              <h2>{result.summary.created} payment(s) recorded</h2>
              <p>
                Total {formatTotals(result.summary.by_currency || {})} · Batch {result.summary.batch_id}
                {result.summary.invalid > 0 && ` · ${result.summary.invalid} row(s) skipped`}
              </p>
            </div>
            <div className="import-table-wrap">
              <table className="loans-table">
                <thead>
                  <tr><th>Receipt</th><th>Customer</th><th>Loan</th><th>Amount</th><th>Method</th><th>Balance After</th></tr>
                </thead>
                <tbody>
                  {result.payments.map(p => (
                    <tr key={p.payment_id}>
                      <td className="loan-id">{p.receipt_number}</td>
                      <td className="customer-name">{p.customer_name}</td>
                      <td>{p.loan_id}</td>
                      <td>
                        {money(p.received_amount, p.received_currency)}
                        {p.converted && <div className="sub">= {money(p.amount, p.currency)}</div>}
                      </td>
                      <td>{p.method}</td>
                      <td>{money(p.balance_after, p.currency)}{p.balance_after === 0 && <div className="sub">loan paid off</div>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="modal-actions">
              <button className="btn-secondary" onClick={downloadResults}><FiDownload size={16} /> Download List</button>
              <button className="btn-primary" onClick={printAll}><FiPrinter size={16} /> Print All Receipts</button>
              <button className="btn-secondary" onClick={onClose}>Close</button>
            </div>
          </>
        ) : (
          <>
            <div className="import-steps">
              <div>
                <strong>1. Batch details</strong>
                <p>Used for every row that leaves these columns empty.</p>
                <div className="form-group">
                  <label>Payment method</label>
                  <select value={defaults.method} onChange={updateDefault('method')}>
                    {methods.map(m => <option key={m}>{m}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Payment date</label>
                  <input type="date" max={today()} value={defaults.payment_date} onChange={updateDefault('payment_date')} />
                </div>
                <div className="form-group">
                  <label>Currency paid in</label>
                  <select value={defaults.currency} onChange={updateDefault('currency')}>
                    <option value="">Same as each loan</option>
                    {CURRENCIES.map(cur => <option key={cur} value={cur}>{cur}</option>)}
                  </select>
                </div>
                <div className="form-group">
                  <label>Batch reference</label>
                  <input
                    type="text"
                    placeholder="e.g. SSB-SEP-2026 or bank statement no."
                    value={defaults.batch_reference}
                    onChange={updateDefault('batch_reference')}
                  />
                </div>
              </div>
              <div>
                <strong>2. The file</strong>
                <p>One row per payment. Each row needs an <b>Amount</b> and one of <b>Loan ID</b>,
                  <b> National ID</b> or <b>Employment (EC) Number</b>. Payroll schedules and bank exports usually
                  work as they are.</p>
                <p className="import-hint">Add a <b>Customer Name</b> column and the system checks each name matches.
                  Bank, phone and employer details are filled in from the customer's record.</p>
                <button className="btn-secondary" onClick={downloadTemplate}><FiDownload size={15} /> Template</button>
              </div>
              <div>
                <strong>3. Upload and check</strong>
                <p>Excel (.xlsx) or CSV. Nothing is saved until you confirm.</p>
                <label className="docs-drop import-drop">
                  <FiUpload size={20} />
                  <span>{busy && !preview ? 'Checking...' : file ? file.name : 'Choose file'}</span>
                  <input
                    type="file"
                    accept=".csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
                    onChange={(e) => { check(e.target.files[0] || null); e.target.value = ''; }}
                  />
                </label>
                {file && !preview && !busy && (
                  <button className="btn-secondary" onClick={() => check()}>Check again</button>
                )}
              </div>
            </div>

            {preview && (
              <>
                <div className="import-summary">
                  <span><FiFileText /> {preview.summary.total} row(s)</span>
                  <span className="ok"><FiCheckCircle /> {preview.summary.valid} ready · {formatTotals(preview.summary.by_currency || {})}</span>
                  {preview.summary.invalid > 0 && (
                    <span className="bad"><FiAlertCircle /> {preview.summary.invalid} with problems</span>
                  )}
                  <select value={showOnly} onChange={(e) => setShowOnly(e.target.value)}>
                    <option value="all">Show all rows</option>
                    <option value="problems">Show problems only</option>
                  </select>
                </div>
                <div className="import-table-wrap">
                  <table className="loans-table">
                    <thead>
                      <tr>
                        <th>Row</th><th>Customer / Loan</th><th>Amount</th><th>Balance</th>
                        <th>Method / Reference</th><th>Date</th><th>Check</th>
                      </tr>
                    </thead>
                    <tbody>
                      {visibleRows.map(r => (
                        <tr key={r.row} className={r.ok ? '' : 'row-problem'}>
                          <td>{r.row}</td>
                          <td className="customer-name">
                            {r.customer_name || '—'}
                            <div className="sub">{r.loan_id}{r.branch ? ` · ${r.branch}` : ''}</div>
                          </td>
                          <td>
                            {money(r.amount, r.currency)}
                            {r.currency && r.loan_currency && r.currency !== r.loan_currency && r.applied_amount !== null && (
                              <div className="sub">= {money(r.applied_amount, r.loan_currency)} at {r.exchange_rate}</div>
                            )}
                          </td>
                          <td>
                            {r.balance_before !== null ? money(r.balance_before, r.loan_currency) : '—'}
                            {r.balance_after !== null && <div className="sub">after: {money(r.balance_after, r.loan_currency)}</div>}
                          </td>
                          <td>
                            {r.method}
                            {r.reference && <div className="sub">{r.reference}</div>}
                          </td>
                          <td>{r.payment_date}</td>
                          <td>
                            {r.ok
                              ? <span className="import-ok"><FiCheckCircle /> Ready</span>
                              : r.errors.map(e => <div key={e} className="import-error">{e}</div>)}
                            {r.warnings.map(w => <div key={w} className="sub">{w}</div>)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            )}

            <div className="modal-actions">
              <button className="btn-secondary" onClick={onClose}>Cancel</button>
              <button
                className="btn-primary"
                disabled={!preview || !preview.summary.valid || busy}
                onClick={confirmImport}
              >
                {busy && preview ? 'Recording...' : `Record ${preview?.summary.valid || 0} Payments`}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default ImportPayments;
