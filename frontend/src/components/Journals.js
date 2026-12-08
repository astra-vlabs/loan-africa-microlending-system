import React, { useState, useEffect, useCallback } from 'react';
import { FiX, FiSearch, FiPlus, FiRotateCcw, FiTrash2, FiCheckCircle, FiAlertCircle } from 'react-icons/fi';
import { accountingAPI } from '../api';
import { formatMoney } from '../utils/currency';
import AccountPicker from './AccountPicker';

const today = () => new Date().toISOString().slice(0, 10);
const monthStart = () => today().slice(0, 8) + '01';
const fmt = (v) => (v ? Number(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '');
const dateText = (iso) => new Date(iso).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
const emptyLine = () => ({ account_code: '', currency: 'USD', debit: '', credit: '', description: '' });

// ---------------------------------------------------------------------------
// One journal with its lines
// ---------------------------------------------------------------------------
export function JournalDetail({ journalId, canPost, onClose, onChanged, onOpenAccount }) {
  const [journal, setJournal] = useState(null);

  const load = useCallback(() => {
    accountingAPI.journal(journalId)
      .then(response => setJournal(response.data.journal))
      .catch(error => alert(error.response?.data?.error || 'Could not open the journal.'));
  }, [journalId]);

  useEffect(() => {
    load();
  }, [load]);

  const reverse = async () => {
    const reason = window.prompt(`Reverse ${journal.number}? This posts the exact opposite entry.\n\nReason:`);
    if (!reason) return;
    try {
      await accountingAPI.reverseJournal(journal.journal_id, reason);
      load();
      onChanged && onChanged();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not reverse the journal.');
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{journal ? `${journal.number} · ${journal.source_label}` : 'Journal'}</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>
        {!journal ? <div className="loading">Loading...</div> : (
          <>
            <div className="journal-head">
              <div><span>Date</span><strong>{dateText(journal.entry_date)}</strong></div>
              <div><span>Description</span><strong>{journal.description}</strong></div>
              {journal.reference && <div><span>Reference</span><strong>{journal.reference}</strong></div>}
              {journal.loan_id && <div><span>Loan</span><strong>{journal.loan_id}</strong></div>}
              <div><span>Posted by</span><strong>{journal.created_by} · {new Date(journal.created_at).toLocaleString('en-GB')}</strong></div>
              <div>
                <span>Status</span>
                <strong>
                  <span className={`status-badge ${journal.status === 'posted' ? 'completed' : 'rejected'}`}>{journal.status}</span>
                  {journal.reversed_by && ` by ${journal.reversed_by}`}
                  {journal.reverses && ` (reverses ${journal.reverses})`}
                </strong>
              </div>
              {journal.reversal_reason && <div><span>Reason</span><strong>{journal.reversal_reason}</strong></div>}
            </div>
            <div className="loans-table-container">
              <table className="loans-table journal-lines">
                <thead>
                  <tr><th>Account</th><th>Details</th><th>Ccy</th><th className="num">Debit</th><th className="num">Credit</th><th className="num">USD equivalent</th></tr>
                </thead>
                <tbody>
                  {journal.lines.map(l => (
                    <tr key={l.line_no}>
                      <td>
                        <button className="link-btn" onClick={() => onOpenAccount && onOpenAccount(l.account_code)}>{l.account_code}</button>
                        {' '}{l.account_name}
                      </td>
                      <td className="sub-cell">{l.description}</td>
                      <td><span className={`ccy-tag ${l.currency}`}>{l.currency}</span></td>
                      <td className="num">{fmt(l.debit)}</td>
                      <td className="num">{fmt(l.credit)}</td>
                      <td className="num sub-cell">
                        {l.currency === 'USD' ? '' : l.debit_usd !== null ? fmt(l.debit_usd || l.credit_usd) : 'no rate'}
                        {l.exchange_rate ? ` @ ${l.exchange_rate}` : ''}
                      </td>
                    </tr>
                  ))}
                </tbody>
                <tfoot>
                  {Object.entries(journal.totals).map(([cur, total]) => (
                    <tr key={cur}>
                      <td colSpan="3"><strong>Total {cur}</strong></td>
                      <td className="num"><strong>{fmt(total)}</strong></td>
                      <td className="num"><strong>{fmt(total)}</strong></td>
                      <td />
                    </tr>
                  ))}
                </tfoot>
              </table>
            </div>
            <div className="modal-actions">
              {canPost && journal.source === 'manual' && journal.status === 'posted' && (
                <button className="btn-danger" onClick={reverse}><FiRotateCcw size={15} /> Reverse</button>
              )}
              <button className="btn-secondary" onClick={onClose}>Close</button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// New manual journal
// ---------------------------------------------------------------------------
export function NewJournal({ accounts, booksStart, onClose, onPosted }) {
  const [form, setForm] = useState({ entry_date: today(), description: '', reference: '' });
  const [lines, setLines] = useState([emptyLine(), emptyLine()]);
  const [saving, setSaving] = useState(false);
  const postable = accounts.filter(a => !a.is_header && !a.disabled && a.manual_allowed);
  const byCode = Object.fromEntries(postable.map(a => [a.code, a]));

  const setLine = (i, field, value) => {
    const next = lines.map((l, n) => (n === i ? { ...l, [field]: value } : l));
    if (field === 'account_code' && byCode[value] && byCode[value].currency !== 'Multi') next[i].currency = byCode[value].currency;
    if (field === 'debit' && value) next[i].credit = '';
    if (field === 'credit' && value) next[i].debit = '';
    setLines(next);
  };

  const totals = {};
  lines.forEach(l => {
    if (!l.debit && !l.credit) return;
    const t = totals[l.currency] || { debit: 0, credit: 0 };
    t.debit += Number(l.debit || 0);
    t.credit += Number(l.credit || 0);
    totals[l.currency] = t;
  });
  const balanced = Object.keys(totals).length > 0 &&
    Object.values(totals).every(t => Math.round(t.debit * 100) === Math.round(t.credit * 100) && t.debit > 0);

  const submit = async (e) => {
    e.preventDefault();
    if (!balanced) {
      alert('Each currency must balance: total debits must equal total credits.');
      return;
    }
    setSaving(true);
    try {
      const response = await accountingAPI.postJournal({ ...form, lines });
      onPosted && onPosted(response.data.journal);
    } catch (error) {
      alert(error.response?.data?.error || 'Could not post the journal.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-wide journal-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>New Journal</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>
        <form onSubmit={submit} className="modal-form">
          <div className="form-row">
            <div className="form-group form-group-small" style={{ flexBasis: 170 }}>
              <label>Date *</label>
              <input type="date" min={booksStart} max={today()} value={form.entry_date}
                onChange={(e) => setForm({ ...form, entry_date: e.target.value })} required />
            </div>
            <div className="form-group">
              <label>Description *</label>
              <input type="text" value={form.description} placeholder="e.g. Rent for September - Harare branch"
                onChange={(e) => setForm({ ...form, description: e.target.value })} required />
            </div>
            <div className="form-group form-group-small" style={{ flexBasis: 180 }}>
              <label>Reference</label>
              <input type="text" value={form.reference} placeholder="Invoice / voucher no."
                onChange={(e) => setForm({ ...form, reference: e.target.value })} />
            </div>
          </div>

          <div className="journal-entry">
            <div className="journal-entry-row head">
              <span>Account</span><span>Ccy</span><span>Debit</span><span>Credit</span><span>Line details</span><span />
            </div>
            {lines.map((l, i) => {
              const account = byCode[l.account_code];
              return (
                <div className="journal-entry-row" key={i}>
                  <AccountPicker accounts={postable} value={l.account_code} onChange={(code) => setLine(i, 'account_code', code)} />
                  <select value={l.currency} onChange={(e) => setLine(i, 'currency', e.target.value)}
                    disabled={account && account.currency !== 'Multi'}>
                    <option value="USD">USD</option>
                    <option value="ZiG">ZiG</option>
                  </select>
                  <input type="number" min="0" step="0.01" value={l.debit} onChange={(e) => setLine(i, 'debit', e.target.value)} />
                  <input type="number" min="0" step="0.01" value={l.credit} onChange={(e) => setLine(i, 'credit', e.target.value)} />
                  <input type="text" value={l.description} onChange={(e) => setLine(i, 'description', e.target.value)} />
                  <button type="button" className="btn-icon delete" title="Remove line" disabled={lines.length <= 2}
                    onClick={() => setLines(lines.filter((_, n) => n !== i))}><FiTrash2 size={15} /></button>
                </div>
              );
            })}
            <button type="button" className="btn-secondary add-line" onClick={() => setLines([...lines, emptyLine()])}>
              <FiPlus size={14} /> Add line
            </button>
          </div>

          <div className={`journal-balance ${balanced ? 'ok' : 'bad'}`}>
            {Object.keys(totals).length === 0 ? <span>Enter the amounts.</span> : Object.entries(totals).map(([cur, t]) => {
              const diff = Math.round((t.debit - t.credit) * 100) / 100;
              return (
                <span key={cur}>
                  {diff === 0 ? <FiCheckCircle /> : <FiAlertCircle />} {cur}: debits {fmt(t.debit) || '0.00'} · credits {fmt(t.credit) || '0.00'}
                  {diff !== 0 && <b> · out by {fmt(Math.abs(diff))}</b>}
                </span>
              );
            })}
          </div>
          <small className="field-hint neutral">
            Only accounts that allow manual entries are listed. Loan, receivable and loan income accounts are posted by the system.
            Each currency must balance on its own. The journal is posted immediately and recorded in the audit log.
          </small>

          <div className="modal-actions">
            <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
            <button type="submit" className="btn-primary" disabled={saving || !balanced}>{saving ? 'Posting...' : 'Post Journal'}</button>
          </div>
        </form>
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Account ledger (drill-down)
// ---------------------------------------------------------------------------
export function AccountLedger({ code, onClose, onOpenJournal }) {
  const [range, setRange] = useState({ start: '', end: '' });
  const [data, setData] = useState(null);

  const load = useCallback(() => {
    accountingAPI.ledger(code, Object.fromEntries(Object.entries(range).filter(([, v]) => v)))
      .then(response => setData(response.data))
      .catch(error => alert(error.response?.data?.error || 'Could not load the ledger.'));
  }, [code, range]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal modal-wide" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{data ? `${data.account.code} ${data.account.name}` : code}</h3>
          <button onClick={onClose} className="btn-close"><FiX size={24} /></button>
        </div>
        <div className="coa-filters">
          <label>From <input type="date" value={range.start} onChange={(e) => setRange({ ...range, start: e.target.value })} /></label>
          <label>To <input type="date" value={range.end} onChange={(e) => setRange({ ...range, end: e.target.value })} /></label>
          {data && (
            <span className="coa-count">
              Balance ({data.balance_side}): {Object.entries(data.closing).map(([c, v]) => formatMoney(v, c)).join(' · ') || '0.00'}
            </span>
          )}
        </div>
        {!data ? <div className="loading">Loading...</div> : (
          <div className="loans-table-container ledger-scroll">
            <table className="loans-table">
              <thead>
                <tr><th>Date</th><th>Journal</th><th>Details</th><th>Ccy</th><th className="num">Debit</th><th className="num">Credit</th><th className="num">Balance</th></tr>
              </thead>
              <tbody>
                {Object.entries(data.opening).map(([cur, v]) => (
                  <tr key={`o-${cur}`} className="coa-header"><td colSpan="3">Opening balance</td><td>{cur}</td><td /><td /><td className="num">{fmt(v) || '0.00'}</td></tr>
                ))}
                {data.rows.length === 0 && <tr><td colSpan="7" className="empty-row">No postings.</td></tr>}
                {data.rows.map((r, i) => (
                  <tr key={i} className={r.status === 'reversed' ? 'row-reversed' : ''}>
                    <td>{dateText(r.entry_date)}</td>
                    <td><button className="link-btn" onClick={() => onOpenJournal(r.journal_id)}>{r.number}</button></td>
                    <td>{r.journal_description}{r.description !== r.journal_description && <div className="sub">{r.description}</div>}</td>
                    <td><span className={`ccy-tag ${r.currency}`}>{r.currency}</span></td>
                    <td className="num">{fmt(r.debit)}</td>
                    <td className="num">{fmt(r.credit)}</td>
                    <td className="num"><strong>{fmt(r.balance) || '0.00'}</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Journal list
// ---------------------------------------------------------------------------
export function JournalList({ canPost, onOpenJournal, onNewJournal, refreshKey }) {
  const [filters, setFilters] = useState({ start: monthStart(), end: today(), source: '', search: '' });
  const [data, setData] = useState(null);

  const load = useCallback(() => {
    accountingAPI.journals(Object.fromEntries(Object.entries(filters).filter(([, v]) => v)))
      .then(response => setData(response.data))
      .catch(error => console.error('Error loading journals:', error));
  }, [filters]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  const set = (field) => (e) => setFilters({ ...filters, [field]: e.target.value });

  return (
    <>
      <div className="coa-filters">
        <label>From <input type="date" value={filters.start} onChange={set('start')} /></label>
        <label>To <input type="date" value={filters.end} onChange={set('end')} /></label>
        <select value={filters.source} onChange={set('source')}>
          <option value="">All types</option>
          {data && Object.entries(data.sources).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
        </select>
        <div className="search-bar">
          <FiSearch size={18} />
          <input className="search-input" placeholder="Journal no., loan, reference or description..." value={filters.search} onChange={set('search')} />
        </div>
        {canPost && <button className="btn-primary" onClick={onNewJournal}><FiPlus size={16} /> New Journal</button>}
      </div>
      {data && (
        <p className="journal-count">
          {data.total} journal(s){data.total > data.shown ? `, newest ${data.shown} shown` : ''} · books start {dateText(data.books_start_date)}
        </p>
      )}
      <div className="loans-table-container">
        <table className="loans-table">
          <thead>
            <tr><th>Journal</th><th>Date</th><th>Type</th><th>Description</th><th className="num">Amount</th><th>By</th><th>Status</th></tr>
          </thead>
          <tbody>
            {!data && <tr><td colSpan="7" className="empty-row">Loading...</td></tr>}
            {data && data.journals.length === 0 && <tr><td colSpan="7" className="empty-row">No journals in this period.</td></tr>}
            {data && data.journals.map(j => (
              <tr key={j.journal_id} className={`clickable ${j.status === 'reversed' ? 'row-reversed' : ''}`} onClick={() => onOpenJournal(j.journal_id)}>
                <td className="loan-id">{j.number}</td>
                <td>{dateText(j.entry_date)}</td>
                <td><span className={`src-tag ${j.source}`}>{j.source_label}</span></td>
                <td>{j.description}{j.reference && <div className="sub">Ref {j.reference}</div>}</td>
                <td className="num">{Object.entries(j.totals).map(([c, v]) => <div key={c}>{formatMoney(v, c)}</div>)}</td>
                <td>{j.created_by}</td>
                <td><span className={`status-badge ${j.status === 'posted' ? 'completed' : 'rejected'}`}>{j.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
