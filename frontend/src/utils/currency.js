// Currencies used by ELAND and a shared money formatter
export const CURRENCIES = ['USD', 'ZiG'];
export const REPORTING_CURRENCY = 'USD';

export const formatMoney = (value, currency = 'USD') =>
  value === null || value === undefined || value === ''
    ? '—'
    : `${currency || 'USD'} ${Number(value).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

// Convert between USD and ZiG with a "ZiG per 1 USD" rate. Returns null when no rate is known.
export const convertMoney = (value, from, to, zigPerUsd) => {
  const amount = Number(value);
  if (!from || !to || from === to) return amount;
  if (!zigPerUsd) return null;
  return from === 'USD' ? amount * zigPerUsd : amount / zigPerUsd;
};

// Totals of rows that may be in different currencies, e.g. { USD: 1200, ZiG: 35000 }
export const totalsByCurrency = (rows, valueKey, currencyKey = 'currency') => {
  const totals = {};
  rows.forEach(row => {
    const cur = row[currencyKey] || 'USD';
    totals[cur] = (totals[cur] || 0) + Number(row[valueKey] || 0);
  });
  return totals;
};

export const formatTotals = (totals) => {
  const parts = CURRENCIES.filter(cur => totals[cur]).map(cur => formatMoney(totals[cur], cur));
  return parts.length ? parts.join(' · ') : formatMoney(0, 'USD');
};
