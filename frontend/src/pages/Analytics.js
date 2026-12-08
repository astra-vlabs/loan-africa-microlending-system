import React, { useState, useEffect, useCallback } from 'react';
import {
  ComposedChart, BarChart, Bar, Line, LineChart, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ReferenceLine
} from 'recharts';
import { FiDownload, FiPrinter, FiRefreshCw, FiAlertTriangle } from 'react-icons/fi';
import { analyticsAPI, branchAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import { CURRENCIES, formatMoney } from '../utils/currency';
import ChartTooltip from '../components/ChartTooltip';
import '../styles/Analytics.css';

// ---------------------------------------------------------------------------
// Chart styling (Loan Africa): fixed series order, recessive chrome
// ---------------------------------------------------------------------------
// Same values as --series-1..8 in design-system.css. Assigned in this order, never cycled.
const SERIES = ['#008f86', '#eb6834', '#6250d6', '#eda100', '#e34948', '#2a78d6', '#e87ba4', '#008300'];
const GRID = '#eceeee';
const TICK = { fill: '#7a858d', fontSize: 11 };
const AXIS = { axisLine: false, tickLine: false, tick: TICK };
const BAR_CURSOR = { fill: 'rgba(21, 25, 29, 0.04)' };
const LINE_CURSOR = { stroke: '#c9cfd1', strokeWidth: 1 };
const ACTIVE_DOT = { r: 4, strokeWidth: 2, stroke: '#ffffff' };
const BAR_UP = [4, 4, 0, 0];     // vertical bars: round the data end only
const BAR_RIGHT = [0, 4, 4, 0];  // horizontal bars

function ChartLegend({ items }) {
  return (
    <div className="sw-legend an-legend">
      {items.map(item => (
        <span key={item.label} className="sw-legend-item">
          <i
            className={item.line ? 'sw-legend-line' : 'sw-legend-swatch'}
            style={{ background: item.color }}
          />
          {item.label}
        </span>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------
// Analytics shows one currency at a time; money() uses the one being viewed
let viewCurrency = 'USD';
const money = (value, currency) =>
  value === null || value === undefined ? '—' : formatMoney(value, currency || viewCurrency);

const shortMoney = (value) => {
  const n = Number(value || 0);
  if (Math.abs(n) >= 1e6) return `${(n / 1e6).toFixed(1)}M`;
  if (Math.abs(n) >= 1e3) return `${(n / 1e3).toFixed(1)}K`;
  return n.toFixed(0);
};

const pct = (value) => (value === null || value === undefined ? '—' : `${Number(value).toFixed(1)}%`);
const iso = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;

const PRESETS = {
  this_month: 'This month',
  last_month: 'Last month',
  this_quarter: 'This quarter',
  last_quarter: 'Last quarter',
  this_year: 'This year',
  last_12: 'Last 12 months',
  custom: 'Custom dates'
};

const presetRange = (preset) => {
  const now = new Date();
  const y = now.getFullYear();
  const m = now.getMonth();
  const q = Math.floor(m / 3);
  switch (preset) {
    case 'last_month': return [new Date(y, m - 1, 1), new Date(y, m, 0)];
    case 'this_quarter': return [new Date(y, q * 3, 1), now];
    case 'last_quarter': return [new Date(y, q * 3 - 3, 1), new Date(y, q * 3, 0)];
    case 'this_year': return [new Date(y, 0, 1), now];
    case 'last_12': return [new Date(y, m - 11, 1), now];
    default: return [new Date(y, m, 1), now];
  }
};

// PAR colour: green under 5%, amber under 10%, red above
const parClass = (value) => (value === null || value === undefined ? '' : value < 5 ? 'good' : value < 10 ? 'warn' : 'bad');

// Save a table as a CSV file (opens in Excel)
const exportCSV = (filename, columns, rows) => {
  const escape = (value) => {
    const text = value === null || value === undefined ? '' : String(value);
    return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  const lines = [columns.map(c => escape(c.label)).join(',')];
  rows.forEach(row => lines.push(columns.map(c => escape(row[c.key])).join(',')));
  const blob = new Blob(['\ufeff' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${filename}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
};

// ---------------------------------------------------------------------------
// Reusable pieces
// ---------------------------------------------------------------------------
function Card({ title, subtitle, children, actions }) {
  return (
    <div className="sw-card an-card">
      <div className="sw-card-head an-card-head">
        <div>
          <h3 className="sw-card-title">{title}</h3>
          {subtitle && <p className="sw-card-sub">{subtitle}</p>}
        </div>
        {actions}
      </div>
      {children}
    </div>
  );
}

function DataTable({ columns, rows, filename, empty = 'No data for this period.' }) {
  return (
    <>
      <div className="an-table-actions">
        <button className="btn-secondary small an-export" onClick={() => exportCSV(filename, columns, rows)} disabled={!rows.length}>
          <FiDownload size={14} /> Export to Excel
        </button>
      </div>
      <div className="an-table-wrap">
        <table className="an-table">
          <thead>
            <tr>{columns.map(c => <th key={c.key} className={c.numeric ? 'num' : ''}>{c.label}</th>)}</tr>
          </thead>
          <tbody>
            {rows.length === 0 && <tr><td colSpan={columns.length} className="an-empty">{empty}</td></tr>}
            {rows.map((row, index) => (
              <tr key={index}>
                {columns.map(c => (
                  <td key={c.key} className={`${c.numeric ? 'num' : ''} ${c.className ? c.className(row[c.key], row) : ''}`}>
                    {c.format ? c.format(row[c.key]) : row[c.key]}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}

// Status tones come from PAR (parClass); they are shown as a labelled chip, never colour alone.
// Other tones (green, purple, red) were decorative and are no longer drawn.
const TONE_CHIPS = {
  good: ['sw-chip-good', 'Healthy'],
  warn: ['sw-chip-warning', 'Watch'],
  bad: ['sw-chip-critical', 'At risk']
};

function Kpi({ label, value, note, tone }) {
  const chip = TONE_CHIPS[tone];
  return (
    <div className={`an-kpi sw-stat ${tone || ''}`}>
      <p className="sw-stat-label">
        {label}
        {chip && <span className={`sw-chip sw-chip-dot ${chip[0]}`}>{chip[1]}</span>}
      </p>
      <h4 className="sw-stat-value">{value}</h4>
      {note && <span className="sw-stat-foot">{note}</span>}
    </div>
  );
}

const TABS = [
  ['overview', 'Overview'],
  ['branches', 'Branches'],
  ['officers', 'Loan Officers'],
  ['mix', 'Portfolio Mix'],
  ['collections', 'Collections & Cash Flow'],
  ['customers', 'Customers']
];

const MIX_DIMENSIONS = [
  ['employer', 'Employer / Ministry'],
  ['purpose', 'Loan Purpose'],
  ['security', 'Type of Security'],
  ['size', 'Loan Size'],
  ['tenure', 'Tenure'],
  ['employment_status', 'Employment Status']
];

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------
function Analytics() {
  const { user } = useAuth();
  const seesAll = !!user?.sees_all_branches;
  const [preset, setPreset] = useState('this_year');
  const [range, setRange] = useState(() => presetRange('this_year').map(iso));
  const [branchId, setBranchId] = useState('');
  const [currency, setCurrency] = useState('USD');
  const [branches, setBranches] = useState([]);
  const [tab, setTab] = useState('overview');
  const [mixBy, setMixBy] = useState('employer');
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await analyticsAPI.getReport(range[0], range[1], branchId, currency);
      setData(response.data);
      setError('');
    } catch (err) {
      console.error('Error loading analytics:', err);
      setError(err.response?.data?.error || 'Could not load the report. Check that the backend is running.');
    } finally {
      setLoading(false);
    }
  }, [range, branchId, currency]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (!seesAll) return;
    branchAPI.list()
      .then(response => setBranches((response.data.branches || []).filter(b => !b.is_all_branches)))
      .catch(() => setBranches([]));
  }, [seesAll]);

  const choosePreset = (value) => {
    setPreset(value);
    if (value !== 'custom') setRange(presetRange(value).map(iso));
  };

  if (data) viewCurrency = data.currency || currency;

  const periodText = data
    ? `${new Date(data.period.start).toLocaleDateString('en-GB')} to ${new Date(data.period.end).toLocaleDateString('en-GB')}`
    : '';
  const fileTag = data ? `${data.period.start}_to_${data.period.end}` : 'report';

  return (
    <div className="an">
      {/* Header & filters */}
      <div className="sw-page-head an-header">
        <div>
          <div className="sw-eyebrow">Insights</div>
          <h1 className="sw-title">
            Analytics
            <span className="an-scope">{data?.branch ? ` · ${data.branch.name}` : (seesAll ? ' · All Branches' : '')}</span>
          </h1>
          <p className="sw-subtitle">How lending, collections, income and portfolio risk are moving over the period you choose.</p>
          <p className="an-period">{periodText}</p>
        </div>
        <div className="sw-head-actions an-filters">
          <select value={preset} onChange={(e) => choosePreset(e.target.value)}>
            {Object.entries(PRESETS).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
          {preset === 'custom' && (
            <>
              <input type="date" value={range[0]} onChange={(e) => setRange([e.target.value, range[1]])} />
              <span>to</span>
              <input type="date" value={range[1]} onChange={(e) => setRange([range[0], e.target.value])} />
            </>
          )}
          <div className="currency-switch sw-tabs">
            {CURRENCIES.map(cur => (
              <button key={cur} className={`sw-tab ${currency === cur ? 'active' : ''}`} onClick={() => setCurrency(cur)}>{cur}</button>
            ))}
          </div>
          {seesAll && branches.length > 0 && (
            <select value={branchId} onChange={(e) => setBranchId(e.target.value)}>
              <option value="">All branches</option>
              {branches.map(b => <option key={b.branch_id} value={b.branch_id}>{b.name}</option>)}
            </select>
          )}
          <button className="an-icon-btn" onClick={load} title="Refresh"><FiRefreshCw size={16} className={loading ? 'spin' : ''} /></button>
          <button className="an-icon-btn" onClick={() => window.print()} title="Print this page"><FiPrinter size={16} /></button>
        </div>
      </div>

      <div className="an-tabs sw-tabs">
        {TABS.map(([key, label]) => (
          <button key={key} className={`sw-tab ${tab === key ? 'active' : ''}`} onClick={() => setTab(key)}>{label}</button>
        ))}
      </div>

      {error && <div className="sw-callout sw-callout-critical an-error"><FiAlertTriangle /> {error}</div>}
      {!data && loading && <div className="loading an-loading">Loading report...</div>}

      {data && (
        <div className={loading ? 'an-body is-refreshing' : 'an-body'}>
          <p className="an-currency-note">All amounts in <strong>{data.currency || currency}</strong>. Loans in the other currency are in its own view.</p>
          {tab === 'overview' && <Overview data={data} fileTag={fileTag} />}
          {tab === 'branches' && <Branches data={data} fileTag={fileTag} />}
          {tab === 'officers' && <Officers data={data} fileTag={fileTag} />}
          {tab === 'mix' && <Mix data={data} fileTag={fileTag} mixBy={mixBy} setMixBy={setMixBy} />}
          {tab === 'collections' && <Collections data={data} fileTag={fileTag} />}
          {tab === 'customers' && <Customers data={data} fileTag={fileTag} />}
        </div>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
// Tabs
// ---------------------------------------------------------------------------
function Overview({ data, fileTag }) {
  const o = data.overview;
  const f = data.funnel;
  const funnelSteps = [
    ['Applications received', f.applications],
    ['Reviewed', f.reviewed],
    ['Approved', f.approved],
    ['Disbursed', f.disbursed]
  ];
  const trendColumns = [
    { key: 'label', label: 'Month' },
    { key: 'applications', label: 'Applications', numeric: true },
    { key: 'disbursed', label: 'Disbursed', numeric: true, format: money },
    { key: 'collected', label: 'Collected', numeric: true, format: money },
    { key: 'interest_income', label: 'Interest & Penalty Income', numeric: true, format: money },
    { key: 'new_customers', label: 'New Customers', numeric: true }
  ];

  return (
    <>
      <div className="an-kpis">
        <Kpi label="Disbursed" value={money(o.disbursed_amount)} note={`${o.disbursed_count} loans · average ${money(o.average_loan)}`} />
        <Kpi label="Collected" value={money(o.collected)} note={`${o.payments_count} payments`} tone="green" />
        <Kpi label="Total Income" value={money(o.total_income)} note="interest + penalties + admin fees" tone="purple" />
        <Kpi label="Collection Rate" value={pct(o.collection_rate)} note={`${money(o.paid_on_due)} of ${money(o.due_in_period)} due`} />
        <Kpi label="Paid On Time" value={pct(o.on_time_rate)} note={`${o.instalments_on_time} of ${o.instalments_due} instalments`} />
        <Kpi label="PAR 30 (today)" value={pct(o.par30)} note={`${money(o.outstanding)} outstanding`} tone={parClass(o.par30)} />
        <Kpi label="New Customers" value={o.new_customers} />
        <Kpi label="Loans Fully Repaid" value={o.loans_completed} />
      </div>

      <div className="an-grid">
        <Card title="Income Earned" subtitle="Money earned in the period">
          <table className="an-table compact">
            <tbody>
              <tr><td>Interest collected</td><td className="num">{money(o.interest_income)}</td></tr>
              <tr><td>Penalty interest collected</td><td className="num">{money(o.penalty_income)}</td></tr>
              <tr><td>Admin fees (on loans disbursed)</td><td className="num">{money(o.admin_fees)}</td></tr>
              <tr className="total"><td>Total income</td><td className="num">{money(o.total_income)}</td></tr>
              <tr><td className="muted">Principal repaid (not income)</td><td className="num muted">{money(o.principal_collected)}</td></tr>
            </tbody>
          </table>
        </Card>

        <Card title="Loan Pipeline" subtitle="Applications received in the period">
          <div className="an-funnel">
            {funnelSteps.map(([label, value]) => (
              <div key={label} className="an-funnel-row">
                <span>{label}</span>
                <div className="an-funnel-bar">
                  <div style={{ width: `${f.applications ? (value / f.applications) * 100 : 0}%` }} />
                </div>
                <strong>{value}</strong>
              </div>
            ))}
          </div>
          <div className="an-funnel-stats">
            <div><span>Approval rate</span><strong>{pct(f.approval_rate)}</strong></div>
            <div><span>Rejected</span><strong>{f.rejected}</strong></div>
            <div><span>Still in progress</span><strong>{f.pending}</strong></div>
            <div><span>Avg. days application to payout</span><strong>{f.avg_days_to_disburse ?? '—'}</strong></div>
          </div>
        </Card>
      </div>

      <Card
        title="Monthly Trend"
        subtitle="Money lent out, money collected and income earned each month"
        actions={(
          <ChartLegend items={[
            { label: 'Disbursed', color: SERIES[0] },
            { label: 'Collected', color: SERIES[1] },
            { label: 'Interest & penalty income', color: SERIES[2], line: true }
          ]} />
        )}
      >
        <ResponsiveContainer width="100%" height={300}>
          <ComposedChart data={data.trend} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barGap={2} barCategoryGap="28%">
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="label" {...AXIS} />
            <YAxis tickFormatter={shortMoney} {...AXIS} width={48} />
            <Tooltip content={<ChartTooltip formatter={(value) => money(value)} />} cursor={BAR_CURSOR} />
            <Bar dataKey="disbursed" name="Disbursed" fill={SERIES[0]} radius={BAR_UP} maxBarSize={28} />
            <Bar dataKey="collected" name="Collected" fill={SERIES[1]} radius={BAR_UP} maxBarSize={28} />
            <Line dataKey="interest_income" name="Interest & penalty income" stroke={SERIES[2]} strokeWidth={2} dot={false} activeDot={ACTIVE_DOT} />
          </ComposedChart>
        </ResponsiveContainer>
        <DataTable columns={trendColumns} rows={data.trend} filename={`monthly_trend_${fileTag}`} />
      </Card>
    </>
  );
}

function Branches({ data, fileTag }) {
  const columns = [
    { key: 'branch', label: 'Branch' },
    { key: 'customers', label: 'Customers', numeric: true },
    { key: 'disbursed_count', label: 'Loans Disbursed', numeric: true },
    { key: 'disbursed', label: 'Amount Disbursed', numeric: true, format: money },
    { key: 'collected', label: 'Collected', numeric: true, format: money },
    { key: 'interest_income', label: 'Interest & Penalty Income', numeric: true, format: money },
    { key: 'collection_rate', label: 'Collection Rate', numeric: true, format: pct },
    { key: 'active_loans', label: 'Active Loans', numeric: true },
    { key: 'outstanding', label: 'Outstanding', numeric: true, format: money },
    { key: 'arrears', label: 'Arrears', numeric: true, format: money },
    { key: 'par30', label: 'PAR 30', numeric: true, format: pct, className: (v) => `par ${parClass(v)}` },
    { key: 'in_default', label: 'In Default', numeric: true }
  ];
  return (
    <>
      <Card title="Branch Comparison" subtitle="Disbursements and collections in the period; portfolio figures as at today">
        <DataTable columns={columns} rows={data.branches} filename={`branch_comparison_${fileTag}`} />
      </Card>
      {data.branches.length > 1 && (
        <div className="an-grid">
          <Card
            title="Disbursed vs Collected by Branch"
            actions={(
              <ChartLegend items={[
                { label: 'Disbursed', color: SERIES[0] },
                { label: 'Collected', color: SERIES[1] }
              ]} />
            )}
          >
            <ResponsiveContainer width="100%" height={Math.max(220, data.branches.length * 44)}>
              <BarChart data={data.branches} layout="vertical" margin={{ left: 8, right: 16 }} barGap={2} barCategoryGap="24%">
                <CartesianGrid stroke={GRID} horizontal={false} />
                <XAxis type="number" tickFormatter={shortMoney} {...AXIS} />
                <YAxis type="category" dataKey="branch" width={110} {...AXIS} />
                <Tooltip content={<ChartTooltip formatter={(value) => money(value)} />} cursor={BAR_CURSOR} />
                <Bar dataKey="disbursed" name="Disbursed" fill={SERIES[0]} radius={BAR_RIGHT} maxBarSize={16} />
                <Bar dataKey="collected" name="Collected" fill={SERIES[1]} radius={BAR_RIGHT} maxBarSize={16} />
              </BarChart>
            </ResponsiveContainer>
          </Card>
          <Card title="PAR 30 by Branch" subtitle="Lower is better">
            <ResponsiveContainer width="100%" height={Math.max(220, data.branches.length * 36)}>
              <BarChart data={data.branches} layout="vertical" margin={{ top: 18, left: 8, right: 16 }} barCategoryGap="28%">
                <CartesianGrid stroke={GRID} horizontal={false} />
                <XAxis type="number" unit="%" {...AXIS} />
                <YAxis type="category" dataKey="branch" width={110} {...AXIS} />
                <Tooltip content={<ChartTooltip formatter={(value) => pct(value)} />} cursor={BAR_CURSOR} />
                <ReferenceLine x={5} stroke="#c9cfd1" strokeDasharray="3 3" label={{ value: '5%', position: 'top', fill: '#7a858d', fontSize: 11 }} />
                <ReferenceLine x={10} stroke="#c9cfd1" strokeDasharray="3 3" label={{ value: '10%', position: 'top', fill: '#7a858d', fontSize: 11 }} />
                <Bar dataKey="par30" name="PAR 30" fill={SERIES[0]} radius={BAR_RIGHT} maxBarSize={16} />
              </BarChart>
            </ResponsiveContainer>
          </Card>
        </div>
      )}
    </>
  );
}

function Officers({ data, fileTag }) {
  const officerColumns = [
    { key: 'officer', label: 'Loan Officer (captured by)' },
    { key: 'applications', label: 'Applications', numeric: true },
    { key: 'approved', label: 'Approved', numeric: true },
    { key: 'rejected', label: 'Rejected', numeric: true },
    { key: 'approval_rate', label: 'Approval Rate', numeric: true, format: pct },
    { key: 'disbursed_count', label: 'Loans Disbursed', numeric: true },
    { key: 'disbursed', label: 'Amount Disbursed', numeric: true, format: money },
    { key: 'active_loans', label: 'Active Loans', numeric: true },
    { key: 'outstanding', label: 'Outstanding', numeric: true, format: money },
    { key: 'in_arrears', label: 'Loans in Arrears', numeric: true },
    { key: 'par30', label: 'PAR 30', numeric: true, format: pct, className: (v) => `par ${parClass(v)}` }
  ];
  const collectorColumns = [
    { key: 'staff', label: 'Received By' },
    { key: 'payments', label: 'Payments', numeric: true },
    { key: 'amount', label: 'Amount Collected', numeric: true, format: money }
  ];
  return (
    <>
      <Card
        title="Loan Officer Performance"
        subtitle="Applications and disbursements in the period; loan quality as at today for each officer's loans"
      >
        <DataTable columns={officerColumns} rows={data.officers} filename={`loan_officers_${fileTag}`} />
      </Card>
      <Card title="Payments Received by Staff" subtitle="In the period">
        <DataTable columns={collectorColumns} rows={data.collectors} filename={`collections_by_staff_${fileTag}`} />
      </Card>
    </>
  );
}

function Mix({ data, fileTag, mixBy, setMixBy }) {
  const rows = data.portfolio_mix[mixBy] || [];
  const label = MIX_DIMENSIONS.find(([key]) => key === mixBy)[1] + (mixBy === 'size' ? ` (${data.currency})` : '');
  const columns = [
    { key: 'group', label },
    { key: 'loans', label: 'Active Loans', numeric: true },
    { key: 'outstanding', label: 'Outstanding', numeric: true, format: money },
    { key: 'share', label: 'Share of Portfolio', numeric: true, format: pct },
    { key: 'arrears', label: 'Arrears', numeric: true, format: money },
    { key: 'par30', label: 'PAR 30', numeric: true, format: pct, className: (v) => `par ${parClass(v)}` }
  ];
  return (
    <Card
      title="Portfolio Mix and Risk"
      subtitle="Active loans as at today: where the money is and where the arrears come from"
      actions={rows.length > 0 && (
        <ChartLegend items={[
          { label: 'Outstanding', color: SERIES[0] },
          { label: 'Arrears', color: SERIES[1] }
        ]} />
      )}
    >
      <div className="an-chips">
        {MIX_DIMENSIONS.map(([key, text]) => (
          <button key={key} className={mixBy === key ? 'active' : ''} onClick={() => setMixBy(key)}>{text}</button>
        ))}
      </div>
      {rows.length > 0 && (
        <ResponsiveContainer width="100%" height={Math.max(220, rows.length * 44)}>
          <BarChart data={rows} layout="vertical" margin={{ left: 8, right: 16 }} barGap={2} barCategoryGap="24%">
            <CartesianGrid stroke={GRID} horizontal={false} />
            <XAxis type="number" tickFormatter={shortMoney} {...AXIS} />
            <YAxis type="category" dataKey="group" width={180} {...AXIS} />
            <Tooltip content={<ChartTooltip formatter={(value, name) => (name === 'PAR 30 %' ? pct(value) : money(value))} />} cursor={BAR_CURSOR} />
            <Bar dataKey="outstanding" name="Outstanding" fill={SERIES[0]} radius={BAR_RIGHT} maxBarSize={16} />
            <Bar dataKey="arrears" name="Arrears" fill={SERIES[1]} radius={BAR_RIGHT} maxBarSize={16} />
          </BarChart>
        </ResponsiveContainer>
      )}
      <p className="an-note">PAR 30 for each group is in the table below: under 5% is healthy, 5–10% needs watching, above 10% is at risk.</p>
      <DataTable columns={columns} rows={rows} filename={`portfolio_by_${mixBy}_${fileTag}`} empty="No active loans." />
    </Card>
  );
}

function Collections({ data, fileTag }) {
  const col = data.collections;
  const methodColumns = [
    { key: 'method', label: 'Payment Method' },
    { key: 'payments', label: 'Payments', numeric: true },
    { key: 'amount', label: 'Amount', numeric: true, format: money }
  ];
  const projectionColumns = [
    { key: 'label', label: 'Month' },
    { key: 'instalments', label: 'Instalments Due', numeric: true },
    { key: 'expected', label: 'Expected Collections', numeric: true, format: money }
  ];
  const expectedTotal = col.projection.reduce((sum, r) => sum + r.expected, 0);
  return (
    <>
      <div className="an-kpis">
        <Kpi label="Collected in Period" value={money(data.overview.collected)} tone="green" />
        <Kpi label="Collection Rate" value={pct(data.overview.collection_rate)} note="of instalments due in the period" />
        <Kpi label="Overdue Right Now" value={money(col.overdue_now)} note="instalments + penalties past due" tone="red" />
        <Kpi label="Expected Next 6 Months" value={money(expectedTotal)} note="from repayment schedules" tone="purple" />
      </div>
      <div className="an-grid">
        <Card title="Collections by Method" subtitle="In the period">
          <DataTable columns={methodColumns} rows={col.by_method} filename={`collections_by_method_${fileTag}`} />
        </Card>
        <Card title="Daily Collections" subtitle="In the period">
          {col.daily.length === 0 ? <p className="an-empty">No payments in this period.</p> : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={col.daily} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
                <CartesianGrid stroke={GRID} vertical={false} />
                <XAxis dataKey="date" {...AXIS} minTickGap={16} />
                <YAxis tickFormatter={shortMoney} {...AXIS} width={48} />
                <Tooltip content={<ChartTooltip formatter={(value) => money(value)} />} cursor={LINE_CURSOR} />
                <Line dataKey="amount" name="Collected" stroke={SERIES[0]} strokeWidth={2} dot={false} activeDot={ACTIVE_DOT} />
              </LineChart>
            </ResponsiveContainer>
          )}
        </Card>
      </div>
      <Card title="Expected Collections (Cash Flow)" subtitle="Instalments still to be paid over the next 6 months, from today">
        {col.projection.length > 0 && (
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={col.projection} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap="36%">
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="label" {...AXIS} />
              <YAxis tickFormatter={shortMoney} {...AXIS} width={48} />
              <Tooltip content={<ChartTooltip formatter={(value) => money(value)} />} cursor={BAR_CURSOR} />
              <Bar dataKey="expected" name="Expected" fill={SERIES[0]} radius={BAR_UP} maxBarSize={40} />
            </BarChart>
          </ResponsiveContainer>
        )}
        <DataTable columns={projectionColumns} rows={col.projection} filename={`expected_collections_${fileTag}`} empty="No instalments due in the next 6 months." />
      </Card>
    </>
  );
}

function Customers({ data, fileTag }) {
  const cust = data.customers;
  const groupColumns = (label) => [
    { key: 'group', label },
    { key: 'count', label: 'Customers', numeric: true },
    { key: 'share', label: 'Share', numeric: true, format: pct }
  ];
  return (
    <>
      <div className="an-kpis an-kpis-3">
        <Kpi label="Customers" value={cust.total} />
        <Kpi label="With an Active Loan" value={cust.with_active_loans} tone="green" />
        <Kpi label="New in Period" value={data.overview.new_customers} tone="purple" />
      </div>
      <div className="an-grid">
        <Card title="Age Groups">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={cust.age} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap="36%">
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="group" {...AXIS} />
              <YAxis allowDecimals={false} {...AXIS} width={40} />
              <Tooltip content={<ChartTooltip />} cursor={BAR_CURSOR} />
              <Bar dataKey="count" name="Customers" fill={SERIES[0]} radius={BAR_UP} maxBarSize={40} />
            </BarChart>
          </ResponsiveContainer>
          <DataTable columns={groupColumns('Age group')} rows={cust.age} filename={`customers_by_age_${fileTag}`} />
        </Card>
        <Card title="New Customers per Month">
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={cust.new_by_month} margin={{ top: 8, right: 8, left: 0, bottom: 0 }} barCategoryGap="36%">
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="label" {...AXIS} />
              <YAxis allowDecimals={false} {...AXIS} width={40} />
              <Tooltip content={<ChartTooltip />} cursor={BAR_CURSOR} />
              <Bar dataKey="count" name="New customers" fill={SERIES[0]} radius={BAR_UP} maxBarSize={40} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
      </div>
      <div className="an-grid">
        <Card title="Employment Status">
          <DataTable columns={groupColumns('Employment status')} rows={cust.employment_status} filename={`customers_by_employment_${fileTag}`} />
        </Card>
        <Card title="Top Towns">
          <DataTable columns={groupColumns('Town')} rows={cust.city} filename={`customers_by_town_${fileTag}`} />
        </Card>
      </div>
    </>
  );
}

export default Analytics;
