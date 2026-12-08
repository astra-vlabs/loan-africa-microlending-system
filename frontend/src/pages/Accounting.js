import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { FiPlus, FiEdit2, FiX, FiSearch, FiLock, FiSlash, FiCheck } from 'react-icons/fi';
import { accountingAPI } from '../api';
import { JournalList, JournalDetail, NewJournal, AccountLedger } from '../components/Journals';
import { useAuth } from '../auth/AuthContext';
import '../styles/Loans.css';
import '../styles/CustomerForm.css';
import '../styles/LoanForm.css';
import '../styles/Payments.css';
import '../styles/Accounting.css';

const TYPE_LABELS = { ASSET: 'Assets', LIABILITY: 'Liabilities', EQUITY: 'Equity', INCOME: 'Income', EXPENSE: 'Expenses' };
const emptyAccount = { code: '', name: '', parent_code: '', currency: 'Multi', is_header: false, notes: '' };
const currencyLabel = (c) => (c === 'Multi' ? 'USD + ZiG' : c);

function Accounting() {
  const { can } = useAuth();
  const canManage = can('accounts.manage');
  const canPost = can('journals.post');
  const isAdmin = can('users.manage');
  const [tab, setTab] = useState('journals');
  const [openJournal, setOpenJournal] = useState(null);
  const [openAccount, setOpenAccount] = useState(null);
  const [newJournal, setNewJournal] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [settings, setSettings] = useState(null);
  const [accounts, setAccounts] = useState([]);
  const [roles, setRoles] = useState([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('');
  const [currencyFilter, setCurrencyFilter] = useState('');
  const [showDisabled, setShowDisabled] = useState(false);
  const [editing, setEditing] = useState(null);     // account being edited
  const [adding, setAdding] = useState(false);
  const [form, setForm] = useState(emptyAccount);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      const response = await accountingAPI.accounts();
      setAccounts(response.data.accounts || []);
      setRoles(response.data.roles || []);
    } catch (error) {
      console.error('Error loading accounts:', error);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    accountingAPI.settings().then(response => setSettings(response.data)).catch(() => setSettings(null));
  }, [load]);

  const changeStart = async (value) => {
    if (!window.confirm(`Start the books on ${value}? Everything before this date must come from the opening balances.`)) return;
    try {
      await accountingAPI.updateSettings({ books_start_date: value });
      const response = await accountingAPI.settings();
      setSettings(response.data);
    } catch (error) {
      alert(error.response?.data?.error || 'Could not change the start date.');
    }
  };

  const byCode = useMemo(() => Object.fromEntries(accounts.map(a => [a.code, a])), [accounts]);
  const depth = (a) => {
    let n = 0;
    let p = a.parent_code;
    while (p && byCode[p] && n < 10) { n += 1; p = byCode[p].parent_code; }
    return n;
  };

  const term = search.trim().toLowerCase();
  const visible = accounts.filter(a =>
    (showDisabled || !a.disabled) &&
    (!typeFilter || a.account_type === typeFilter) &&
    (!currencyFilter || a.currency === currencyFilter || a.is_header) &&
    (!term || a.code.includes(term) || a.name.toLowerCase().includes(term))
  );
  const headers = accounts.filter(a => a.is_header && !a.disabled);

  const saveChanges = async (code, data, message) => {
    try {
      await accountingAPI.updateAccount(code, data);
      load();
      return true;
    } catch (error) {
      alert(error.response?.data?.error || message);
      return false;
    }
  };

  const openEdit = (a) => {
    setForm({ ...emptyAccount, name: a.name, notes: a.notes || '' });
    setEditing(a);
  };

  const submitEdit = async (e) => {
    e.preventDefault();
    setSaving(true);
    const data = { notes: form.notes };
    if (!editing.product_id) data.name = form.name;
    if (await saveChanges(editing.code, data, 'Could not save the account.')) setEditing(null);
    setSaving(false);
  };

  const submitAdd = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await accountingAPI.createAccount(form);
      setAdding(false);
      load();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not create the account.');
    } finally {
      setSaving(false);
    }
  };

  const changeRole = async (role, code) => {
    try {
      await accountingAPI.updateRole(role, code);
      load();
    } catch (error) {
      alert(error.response?.data?.error || 'Could not change the default account.');
    }
  };

  const update = (field) => (e) => setForm({ ...form, [field]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });

  return (
    <div className="loans accounting-page">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Finance</div>
          <h1 className="sw-title">Accounting</h1>
          <p className="sw-subtitle">The double-entry general ledger in USD and ZiG: journals, the chart of accounts and where the system posts.</p>
        </div>
        {tab === 'chart' && canManage && (
          <div className="sw-head-actions">
            <button className="btn-primary" onClick={() => { setForm(emptyAccount); setAdding(true); }}>
              <FiPlus size={20} /> Add account
            </button>
          </div>
        )}
      </div>

      <div className="filters-section sw-mb-6">
        <div className="sw-tabs">
          <button className={`sw-tab ${tab === 'journals' ? 'active' : ''}`} onClick={() => setTab('journals')}>Journals</button>
          <button className={`sw-tab ${tab === 'chart' ? 'active' : ''}`} onClick={() => setTab('chart')}>Chart of accounts</button>
          <button className={`sw-tab ${tab === 'roles' ? 'active' : ''}`} onClick={() => setTab('roles')}>Default accounts</button>
          <button className={`sw-tab ${tab === 'settings' ? 'active' : ''}`} onClick={() => setTab('settings')}>Settings</button>
        </div>
      </div>

      {loading && <div className="loading">Loading...</div>}

      {!loading && tab === 'chart' && (
        <>
          <div className="coa-filters">
            <div className="search-bar">
              <FiSearch size={18} />
              <input className="search-input" placeholder="Search code or name..." value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <select value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
              <option value="">All types</option>
              {Object.entries(TYPE_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <select value={currencyFilter} onChange={(e) => setCurrencyFilter(e.target.value)}>
              <option value="">All currencies</option>
              <option value="USD">USD accounts</option>
              <option value="ZiG">ZiG accounts</option>
              <option value="Multi">USD + ZiG accounts</option>
            </select>
            <label className="show-others">
              <input type="checkbox" checked={showDisabled} onChange={(e) => setShowDisabled(e.target.checked)} /> Show disabled
            </label>
            <span className="coa-count">{visible.filter(a => !a.is_header).length} accounts</span>
          </div>

          <div className="loans-table-container">
            <table className="loans-table coa-table">
              <thead>
                <tr>
                  <th>Code</th><th>Account</th><th>Type</th><th>Currency</th><th>Posting</th><th>Used for</th>
                  {canManage && <th>Actions</th>}
                </tr>
              </thead>
              <tbody>
                {visible.map(a => (
                  <tr key={a.code} className={`${a.is_header ? 'coa-header' : ''} ${a.disabled ? 'row-inactive' : ''} depth-${Math.min(depth(a), 3)}`}>
                    <td className="loan-id">
                      {a.is_header ? a.code : <button className="link-btn" onClick={() => setOpenAccount(a.code)}>{a.code}</button>}
                    </td>
                    <td style={{ paddingLeft: 12 + depth(a) * 18 }}>
                      {a.name}
                      {a.disabled && <span className="status-badge rejected coa-tag">disabled</span>}
                      {a.notes && !a.is_header && <div className="sub">{a.notes}</div>}
                    </td>
                    <td>{a.account_type.toLowerCase()}</td>
                    <td>{!a.is_header && <span className={`ccy-tag ${a.currency}`}>{currencyLabel(a.currency)}</span>}</td>
                    <td>
                      {a.is_header ? <span className="sub">heading</span>
                        : a.manual_allowed ? <span className="sub">manual + system</span>
                          : <span className="coa-system"><FiLock size={12} /> system only</span>}
                    </td>
                    <td className="coa-use">{[...(a.roles || []), a.system_use].filter(Boolean).join(' · ')}</td>
                    {canManage && (
                      <td className="actions">
                        <button className="btn-icon" onClick={() => openEdit(a)} title="Edit"><FiEdit2 size={15} /></button>
                        {!a.is_header && (a.manual_allowed ? (
                          <button className="btn-icon" title="Block manual journals"
                            onClick={() => saveChanges(a.code, { manual_allowed: false }, 'Could not change the account.')}><FiLock size={15} /></button>
                        ) : (
                          <button className="btn-icon" title="Allow manual journals"
                            onClick={() => saveChanges(a.code, { manual_allowed: true }, 'Could not change the account.')}><FiCheck size={15} /></button>
                        ))}
                        <button className={`btn-icon ${a.disabled ? 'approve' : 'delete'}`} title={a.disabled ? 'Enable' : 'Disable'}
                          onClick={() => saveChanges(a.code, { disabled: !a.disabled }, 'Could not change the account.')}>
                          {a.disabled ? <FiCheck size={15} /> : <FiSlash size={15} />}
                        </button>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {!loading && tab === 'roles' && (
        <>
          <p className="branch-scope-note">
            These are the accounts the system posts to automatically. For example, to send ZiG bank transfers to a different
            bank account, change "Bank transfers ... (ZiG)". Only accounts in the right currency can be chosen.
          </p>
          <div className="loans-table-container">
            <table className="loans-table">
              <thead><tr><th>Automatic posting</th><th>Currency</th><th>Account used</th></tr></thead>
              <tbody>
                {roles.map(r => {
                  const options = accounts.filter(a => !a.is_header && !a.disabled && !a.product_id &&
                    (!r.currency || a.currency === r.currency || a.currency === 'Multi'));
                  return (
                    <tr key={r.role}>
                      <td className="customer-name">{r.label}</td>
                      <td>{r.currency ? <span className={`ccy-tag ${r.currency}`}>{r.currency}</span> : <span className="sub">any</span>}</td>
                      <td>
                        {canManage ? (
                          <select className="role-select" value={r.account_code} onChange={(e) => changeRole(r.role, e.target.value)}>
                            {options.map(a => <option key={a.code} value={a.code}>{a.code} {a.name}</option>)}
                          </select>
                        ) : (
                          <span>{r.account_code} {byCode[r.account_code]?.name}</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      )}

      {tab === 'journals' && (
        <JournalList
          canPost={canPost}
          refreshKey={refreshKey}
          onOpenJournal={setOpenJournal}
          onNewJournal={() => setNewJournal(true)}
        />
      )}

      {tab === 'settings' && settings && (
        <div className="settings-card sw-card">
          <h4>Books start date</h4>
          <p>
            Journals are posted automatically from <strong>{new Date(settings.books_start_date).toLocaleDateString('en-GB')}</strong>.
            Loans, receivables and bank balances before that date are brought in with the opening balances upload.
          </p>
          {settings.journals_posted === 0 && isAdmin ? (
            <label>Change to <input type="date" defaultValue={settings.books_start_date} onBlur={(e) => e.target.value !== settings.books_start_date && changeStart(e.target.value)} /></label>
          ) : (
            <p className="sub">{settings.journals_posted} journal(s) posted: the start date is now fixed.</p>
          )}
        </div>
      )}

      {openJournal && (
        <JournalDetail
          journalId={openJournal}
          canPost={canPost}
          onClose={() => setOpenJournal(null)}
          onChanged={() => setRefreshKey(k => k + 1)}
          onOpenAccount={(code) => { setOpenJournal(null); setOpenAccount(code); }}
        />
      )}
      {openAccount && (
        <AccountLedger
          code={openAccount}
          onClose={() => setOpenAccount(null)}
          onOpenJournal={(id) => { setOpenAccount(null); setOpenJournal(id); }}
        />
      )}
      {newJournal && (
        <NewJournal
          accounts={accounts}
          booksStart={settings?.books_start_date}
          onClose={() => setNewJournal(false)}
          onPosted={(j) => { setNewJournal(false); setRefreshKey(k => k + 1); setOpenJournal(j.journal_id); }}
        />
      )}

      {editing && (
        <div className="modal-overlay" onClick={() => setEditing(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Edit {editing.code}</h3>
              <button onClick={() => setEditing(null)} className="btn-close"><FiX size={24} /></button>
            </div>
            <form onSubmit={submitEdit} className="modal-form">
              <div className="form-group">
                <label>Account Name</label>
                <input type="text" value={form.name} onChange={update('name')} disabled={!!editing.product_id} required />
                {editing.product_id && <small className="field-hint neutral">Named after its loan product. Rename the product instead.</small>}
              </div>
              <div className="form-group">
                <label>Notes</label>
                <input type="text" value={form.notes} onChange={update('notes')} />
              </div>
              <div className="modal-actions">
                <button type="button" className="btn-secondary" onClick={() => setEditing(null)}>Cancel</button>
                <button type="submit" className="btn-primary" disabled={saving}>{saving ? 'Saving...' : 'Save'}</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {adding && (
        <div className="modal-overlay" onClick={() => setAdding(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Add account</h3>
              <button onClick={() => setAdding(false)} className="btn-close"><FiX size={24} /></button>
            </div>
            <form onSubmit={submitAdd} className="modal-form">
              <div className="form-group">
                <label>Under heading *</label>
                <select value={form.parent_code} onChange={update('parent_code')} required>
                  <option value="">Choose...</option>
                  {headers.map(h => <option key={h.code} value={h.code}>{h.code} {h.name}</option>)}
                </select>
              </div>
              <div className="form-row">
                <div className="form-group form-group-small" style={{ flexBasis: 130 }}>
                  <label>GL Code *</label>
                  <input type="text" inputMode="numeric" maxLength={6} value={form.code} onChange={update('code')} required
                    placeholder={form.parent_code ? `${form.parent_code[0]}...` : ''} />
                </div>
                <div className="form-group">
                  <label>Account Name *</label>
                  <input type="text" value={form.name} onChange={update('name')} required />
                </div>
              </div>
              <div className="form-row">
                <div className="form-group">
                  <label>Currency</label>
                  <select value={form.currency} onChange={update('currency')}>
                    <option value="Multi">USD + ZiG (one account, both currencies)</option>
                    <option value="USD">USD only</option>
                    <option value="ZiG">ZiG only</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="check-inline">
                    <input type="checkbox" checked={form.is_header} onChange={update('is_header')} /> This is a heading (no postings)
                  </label>
                </div>
              </div>
              <div className="form-group">
                <label>Notes</label>
                <input type="text" value={form.notes} onChange={update('notes')} />
              </div>
              <small className="field-hint neutral">The account type is taken from the heading. For a new bank account, choose 1120 Cash in Banks and one currency.</small>
              <div className="modal-actions">
                <button type="button" className="btn-secondary" onClick={() => setAdding(false)}>Cancel</button>
                <button type="submit" className="btn-primary" disabled={saving}>{saving ? 'Saving...' : 'Create Account'}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default Accounting;
