// Shared formatting and chart constants for the AI / risk screens.

// Categorical series, validated (dataviz six checks, light surface). Assign in order, never cycle.
export const SERIES = ['#008f86', '#eb6834', '#6250d6', '#eda100', '#e34948', '#2a78d6', '#e87ba4', '#008300'];

// Diverging pair for SHAP: risk-reducing (teal) vs risk-raising (orange)
export const GOOD = '#008f86';
export const BAD = '#eb6834';

// Status (reserved meaning; always shown with a label)
export const TONE = {
  good: { fill: '#0ca30c', ink: '#006300', soft: '#e8f6e8' },
  warning: { fill: '#fab219', ink: '#8a5a00', soft: '#fdf4e1' },
  serious: { fill: '#ec835a', ink: '#a4441c', soft: '#fcefe9' },
  critical: { fill: '#d03b3b', ink: '#b42323', soft: '#fbeaea' },
  neutral: { fill: '#7a858d', ink: '#4a545c', soft: '#f6f7f7' }
};

// Sequential teal ramp (light -> dark), for heatmaps
export const TEAL_RAMP = ['#e3f3f1', '#c1e5e1', '#94d2cb', '#5fb9b0', '#2a9d93', '#008f86', '#017871', '#016a71', '#0b4f53'];

export const GRID = '#eceeee';
export const AXIS = '#c9cfd1';
export const TICK = { fill: '#7a858d', fontSize: 11, fontFamily: 'Roboto, sans-serif' };

export const money = (value, currency = 'USD', digits = 0) => {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—';
  const n = Number(value);
  const abs = Math.abs(n);
  const prefix = currency === 'USD' ? '$' : `${currency} `;
  if (abs >= 1e6) return `${n < 0 ? '−' : ''}${prefix}${(abs / 1e6).toFixed(2)}M`;
  if (abs >= 1e4) return `${n < 0 ? '−' : ''}${prefix}${(abs / 1e3).toFixed(1)}k`;
  return `${n < 0 ? '−' : ''}${prefix}${abs.toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
};

export const moneyFull = (value, currency = 'USD') =>
  value === null || value === undefined ? '—'
    : `${currency === 'USD' ? '$' : `${currency} `}${Number(value).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

export const pct = (value, digits = 1) =>
  value === null || value === undefined || Number.isNaN(Number(value)) ? '—' : `${(Number(value) * 100).toFixed(digits)}%`;

export const num = (value, digits = 0) =>
  value === null || value === undefined || Number.isNaN(Number(value)) ? '—'
    : Number(value).toLocaleString(undefined, { minimumFractionDigits: digits, maximumFractionDigits: digits });

export const signed = (value, digits = 0) => {
  if (value === null || value === undefined) return '—';
  const n = Number(value);
  return `${n > 0 ? '+' : n < 0 ? '−' : '±'}${Math.abs(n).toFixed(digits)}`;
};

export const ROUTES = {
  AUTO_APPROVE: { label: 'Straight-through approval', short: 'STP approved', tone: 'good' },
  REFER: { label: 'Refer to underwriter', short: 'Referred', tone: 'warning' },
  REFER_FRAUD: { label: 'Refer: fraud review', short: 'Fraud review', tone: 'serious' },
  BLOCK_AML: { label: 'Blocked: compliance', short: 'AML block', tone: 'critical' },
  DECLINE_RECOMMENDED: { label: 'Decline recommended', short: 'Decline rec.', tone: 'critical' }
};

export const BANDS = [
  { from: 750, band: 'Excellent', tone: 'good' },
  { from: 650, band: 'Good', tone: 'good' },
  { from: 550, band: 'Fair', tone: 'warning' },
  { from: 450, band: 'Weak', tone: 'serious' },
  { from: 0, band: 'Poor', tone: 'critical' }
];

export const bandFor = (score) => BANDS.find(b => score >= b.from) || BANDS[BANDS.length - 1];

export const errorText = (err, fallback = 'Something went wrong') =>
  err?.response?.data?.error || (err?.response ? fallback : 'Cannot reach the server. Is the backend running?');
