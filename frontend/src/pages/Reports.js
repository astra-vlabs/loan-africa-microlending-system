import React, { useState, useEffect, useMemo } from 'react';
import { FiPlay, FiDownload, FiPrinter, FiFileText, FiArrowLeft } from 'react-icons/fi';
import { reportAPI, branchAPI, productAPI, accountingAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import { JournalDetail } from '../components/Journals';
import '../styles/Loans.css';
import '../styles/Accounting.css';
import '../styles/Reports.css';

const today = () => new Date().toISOString().slice(0, 10);
const monthStart = () => today().slice(0, 8) + '01';
const CURRENCY_LABELS = { ALL: 'All currencies (shown separately)', USD: 'USD only', ZiG: 'ZiG only',
  CONSOLIDATED: 'Consolidated in USD (ZiG converted)' };

const fmtNumber = (v, type) => {
  if (v === null || v === undefined || v === '') return '';
  if (type === 'money') {
    const n = Number(v);
    const text = Math.abs(n).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return n < 0 ? `(${text})` : text;
  }
  if (type === 'percent') return `${Number(v).toFixed(2)}%`;
  if (type === 'date') return v ? new Date(v).toLocaleDateString('en-GB') : '';
  return v;
};

const exportCSV = (report) => {
  const escape = (value) => {
    const text = value === null || value === undefined ? '' : String(value);
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  const lines = [[report.title], [report.subtitle], [`Branch: ${report.branch}`], []].map(r => r.map(escape).join(','));
  lines.push(report.columns.map(c => escape(c.label)).join(','));
  report.rows.forEach(r => lines.push(report.columns.map(c => escape(r[c.key])).join(',')));
  Object.entries(report.totals || {}).length && lines.push('');
  const currencies = [...new Set(Object.values(report.totals || {}).flatMap(t => Object.keys(t)))];
  currencies.forEach(cur => {
    lines.push(report.columns.map((c, i) => escape(i === 0 ? `Total ${cur}` : report.totals[c.key]?.[cur] ?? '')).join(','));
  });
  const blob = new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${report.key}_${today()}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
};

function Reports() {
  const { user } = useAuth();
  const [catalog, setCatalog] = useState({ reports: [], categories: [] });
  const [category, setCategory] = useState('All');
  const [selected, setSelected] = useState(null);
  const [params, setParams] = useState({});
  const [report, setReport] = useState(null);
  const [running, setRunning] = useState(false);
  const [branches, setBranches] = useState([]);
  const [products, setProducts] = useState([]);
  const [accounts, setAccounts] = useState([]);
  const [openJournal, setOpenJournal] = useState(null);

  useEffect(() => {
    reportAPI.catalog().then(r => setCatalog(r.data)).catch(() => {});
    branchAPI.list().then(r => setBranches((r.data.branches || []).filter(b => !b.is_all_branches))).catch(() => {});
    productAPI.list().then(r => setProducts(r.data.products || [])).catch(() => {});
  }, []);

  const needsAccounts = selected && selected.params.some(p => p.type === 'account');
  useEffect(() => {
    if (needsAccounts && accounts.length === 0) {
      accountingAPI.accounts().then(r => setAccounts((r.data.accounts || []).filter(a => !a.is_header))).catch(() => {});
    }
  }, [needsAccounts, accounts.length]);

  const shown = useMemo(
    () => catalog.reports.filter(r => category === 'All' || r.category === category),
    [catalog, category]
  );

  const choose = (r) => {
    const defaults = {};
    r.params.forEach(p => {
      if (p.name === 'start') defaults.start = monthStart();
      if (p.name === 'end' || p.name === 'as_of') defaults[p.name] = today();
      if (p.type === 'select') defaults[p.name] = p.options[0]?.value ?? p.options[0];
    });
    setSelected(r);
    setParams(defaults);
    setReport(null);
  };

  const run = async (e) => {
    if (e) e.preventDefault();
    setRunning(true);
    try {
      const clean = Object.fromEntries(Object.entries(params).filter(([, v]) => v !== '' && v !== undefined));
      const response = await reportAPI.run(selected.key, clean);
      setReport(response.data);
    } catch (error) {
      alert(error.response?.data?.error || 'Could not run the report.');
    } finally {
      setRunning(false);
    }
  };

  const set = (name) => (e) => setParams({ ...params, [name]: e.target.value });
  const accountOptions = selected?.key === 'cash_book' ? accounts.filter(a => a.code.startsWith('11')) : accounts;

  const renderParam = (p) => {
    if (p.type === 'date') return <input type="date" value={params[p.name] || ''} onChange={set(p.name)} />;
    if (p.type === 'branch') {
      if (!user.sees_all_branches) return <span className="rp-fixed">{user.branch}</span>;
      return (
        <select value={params.branch || ''} onChange={set('branch')}>
          <option value="">All branches</option>
          {branches.map(b => <option key={b.branch_id} value={b.branch_id}>{b.name}</option>)}
        </select>
      );
    }
    if (p.type === 'product') {
      return (
        <select value={params.product || ''} onChange={set('product')}>
          <option value="">All products</option>
          {products.map(pr => <option key={pr.product_id} value={pr.product_id}>{pr.name}</option>)}
        </select>
      );
    }
    if (p.type === 'account') {
      return (
        <select value={params.account || ''} onChange={set('account')}>
          <option value="">{selected.key === 'cash_book' ? 'All cash, bank and wallet accounts' : 'All accounts with postings'}</option>
          {accountOptions.map(a => <option key={a.code} value={a.code}>{a.code} {a.name}</option>)}
        </select>
      );
    }
    return (
      <select value={params[p.name] || ''} onChange={set(p.name)}>
        {p.options.map(o => {
          const value = o.value ?? o;
          return <option key={value} value={value}>{o.label ?? CURRENCY_LABELS[value] ?? value}</option>;
        })}
      </select>
    );
  };

  const totalCurrencies = report ? [...new Set(Object.values(report.totals || {}).flatMap(t => Object.keys(t)))] : [];

  return (
    <div className="loans reports-page">
      <div className="sw-page-head no-print">
        <div>
          <div className="sw-eyebrow">Insights</div>
          <h1 className="sw-title">Reports</h1>
          <p className="sw-subtitle">Run portfolio, collections and accounting reports for any period, then export them to Excel or print them.</p>
        </div>
      </div>

      <div className="report-menu no-print sw-tabs">
        {['All', ...catalog.categories].map(c => (
          <button key={c} className={`sw-tab ${category === c ? 'active' : ''}`} onClick={() => { setCategory(c); setSelected(null); setReport(null); }}>
            {c}
          </button>
        ))}
      </div>

      {!selected && (
        <div className="report-list">
          {(category === 'All' ? catalog.categories : [category]).map(cat => (
            <div key={cat} className="report-group">
              {category === 'All' && <h4>{cat}</h4>}
              {shown.filter(r => r.category === cat).map(r => (
                <button key={r.key} className="report-item" onClick={() => choose(r)}>
                  <span className="report-item-icon"><FiFileText size={18} /></span>
                  <div><strong>{r.title}</strong><span>{r.description}</span></div>
                </button>
              ))}
            </div>
          ))}
        </div>
      )}

      {selected && (
        <>
          <form className="sw-card report-params no-print" onSubmit={run}>
            <button type="button" className="btn-secondary" onClick={() => { setSelected(null); setReport(null); }}>
              <FiArrowLeft size={15} /> All reports
            </button>
            <div className="rp-title">
              <strong>{selected.title}</strong>
              <span>{selected.description}</span>
            </div>
            <div className="rp-fields">
              {selected.params.map(p => (
                <label key={p.name}>
                  <span>{p.label}</span>
                  {renderParam(p)}
                </label>
              ))}
            </div>
            <div className="rp-actions">
              <button type="submit" className="btn-primary" disabled={running}><FiPlay size={15} /> {running ? 'Running...' : 'Run Report'}</button>
              {report && <button type="button" className="btn-secondary" onClick={() => exportCSV(report)}><FiDownload size={15} /> Excel</button>}
              {report && <button type="button" className="btn-secondary" onClick={() => window.print()}><FiPrinter size={15} /> Print</button>}
            </div>
          </form>

          {report && (
            <div className="sw-card report-output">
              <div className="ro-head">
                <h3>{report.title}</h3>
                <p>{report.subtitle} · {report.branch}</p>
                <p className="ro-meta">Printed {new Date(report.generated_at).toLocaleString('en-GB')} by {report.generated_by}</p>
                {report.notes.filter(Boolean).map(n => <p key={n} className="ro-note">{n}</p>)}
              </div>
              <div className="loans-table-container">
                <table className="loans-table report-table">
                  <thead>
                    <tr>{report.columns.map(c => <th key={c.key} className={['money', 'number', 'percent'].includes(c.type) ? 'num' : ''}>{c.label}</th>)}</tr>
                  </thead>
                  <tbody>
                    {report.rows.length === 0 && (
                      <tr><td colSpan={report.columns.length} className="empty-row">Nothing to show for these choices.</td></tr>
                    )}
                    {report.rows.map((r, i) => (
                      <tr key={i} className={`${r._style ? `rs-${r._style}` : ''} ${r._journal_id ? 'clickable' : ''}`}
                        onClick={() => r._journal_id && setOpenJournal(r._journal_id)}>
                        {report.columns.map((c, ci) => (
                          <td key={c.key}
                            className={['money', 'number', 'percent'].includes(c.type) ? 'num' : ''}
                            style={ci === 1 && r._indent ? { paddingLeft: 12 + r._indent * 18 } : undefined}>
                            {c.key === 'currency' && r[c.key] ? <span className={`ccy-tag ${r[c.key]}`}>{r[c.key]}</span> : fmtNumber(r[c.key], c.type)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                  {totalCurrencies.length > 0 && (
                    <tfoot>
                      {totalCurrencies.map(cur => (
                        <tr key={cur} className="rs-total">
                          {report.columns.map((c, ci) => (
                            <td key={c.key} className={c.type === 'money' ? 'num' : ''}>
                              {ci === 0 ? `Total ${cur}` : c.type === 'money' ? fmtNumber(report.totals[c.key]?.[cur], 'money') : ''}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tfoot>
                  )}
                </table>
              </div>
              <p className="ro-count no-print">{report.row_count} row(s)</p>
            </div>
          )}
        </>
      )}

      {openJournal && <JournalDetail journalId={openJournal} canPost={false} onClose={() => setOpenJournal(null)} />}
    </div>
  );
}

export default Reports;
