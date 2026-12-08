import React, { useState } from 'react';
import { BarChart, Bar, LineChart, Line, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts';
import { FiLock, FiCheckCircle, FiAlertTriangle, FiRefreshCw, FiDownloadCloud } from 'react-icons/fi';
import { aiAPI } from '../../api';
import ChartTooltip from '../ChartTooltip';
import { SERIES, GRID, TICK, money, num, errorText } from './format';

// Mobile-money telemetry pulled from the (simulated) MNO API. Read-only and HMAC-signed:
// staff can refresh it from the source but never type it in.
function TelemetryCard({ customerId, telemetry, canFetch, onFetched, compact }) {
  const [data, setData] = useState(telemetry);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  React.useEffect(() => setData(telemetry), [telemetry]);

  const fetchNow = async () => {
    setBusy(true);
    setError('');
    try {
      const res = await aiAPI.fetchTelemetry(customerId);
      setData(res.data.telemetry);
      onFetched && onFetched(res.data.telemetry);
    } catch (err) {
      setError(errorText(err, 'Could not reach the MNO gateway'));
    } finally {
      setBusy(false);
    }
  };

  const fields = data ? [
    { label: 'EcoCash transactions', value: num(data.ecocash_txn_freq), unit: '/ month' },
    { label: 'Average wallet balance', value: money(data.ecocash_avg_balance, 'USD', 0), unit: '' },
    { label: 'Airtime top-ups', value: num(data.airtime_topup_freq), unit: '/ month' },
    { label: 'Location stability', value: num(data.location_stability, 1), unit: '%' }
  ] : [];
  const history = data?.history || [];

  return (
    <section className="sw-card ai-telemetry">
      <div className="sw-card-head">
        <div>
          <h3 className="sw-card-title">Mobile-money telemetry</h3>
          <p className="sw-card-sub">Ingested from the operator API, never typed in, so it can't be self-reported.</p>
        </div>
        {data ? (
          data.verified === false
            ? <span className="sw-chip sw-chip-critical"><FiAlertTriangle size={12} /> Signature failed</span>
            : <span className="sw-chip sw-chip-accent"><FiCheckCircle size={12} /> Verified · signed</span>
        ) : null}
      </div>

      {!data ? (
        <div className="ai-telemetry-empty">
          <p>No telemetry yet. It is fetched automatically when an application is scored.</p>
          {canFetch && (
            <button className="sw-btn sw-btn-secondary sw-btn-sm" onClick={fetchNow} disabled={busy}>
              <FiDownloadCloud size={14} /> {busy ? 'Contacting gateway…' : 'Fetch from MNO'}
            </button>
          )}
        </div>
      ) : (
        <>
          <div className="ai-telemetry-grid">
            {fields.map(f => (
              <div key={f.label} className="ai-telemetry-field">
                <span className="ai-telemetry-label"><FiLock size={11} /> {f.label}</span>
                <span className="ai-telemetry-value">{f.value}<small>{f.unit}</small></span>
              </div>
            ))}
          </div>
          {!compact && history.length > 0 && (
            <div className="sw-grid sw-grid-2" style={{ marginTop: 20 }}>
              <div>
                <p className="ai-mini-title">Transactions per month</p>
                <ResponsiveContainer width="100%" height={110}>
                  <BarChart data={history} margin={{ top: 4, right: 0, left: 0, bottom: 0 }} barCategoryGap="28%">
                    <CartesianGrid vertical={false} stroke={GRID} />
                    <XAxis dataKey="month" tick={TICK} tickLine={false} axisLine={false} tickFormatter={m => m.slice(5)} />
                    <YAxis hide domain={[0, 'auto']} />
                    <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={v => num(v)} />} />
                    <Bar dataKey="txn" name="Transactions" fill={SERIES[0]} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div>
                <p className="ai-mini-title">Average wallet balance</p>
                <ResponsiveContainer width="100%" height={110}>
                  <LineChart data={history} margin={{ top: 4, right: 6, left: 6, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke={GRID} />
                    <XAxis dataKey="month" tick={TICK} tickLine={false} axisLine={false} tickFormatter={m => m.slice(5)} />
                    <YAxis hide domain={[0, 'auto']} />
                    <Tooltip content={<ChartTooltip formatter={v => money(v, 'USD', 2)} />} />
                    <Line type="monotone" dataKey="balance" name="Balance" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 3, fill: SERIES[0], strokeWidth: 0 }} activeDot={{ r: 5 }} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
          <div className="ai-telemetry-foot">
            <span>{data.network || 'MNO gateway'}{data.fetched_at ? ` · fetched ${new Date(data.fetched_at).toLocaleString()}` : ''}</span>
            {canFetch && (
              <button className="sw-btn sw-btn-ghost sw-btn-sm" onClick={fetchNow} disabled={busy}>
                <FiRefreshCw size={13} className={busy ? 'ai-spin' : ''} /> {busy ? 'Refreshing…' : 'Refresh from source'}
              </button>
            )}
          </div>
        </>
      )}
      {error && <div className="sw-callout sw-callout-critical" style={{ marginTop: 12 }}>{error}</div>}
    </section>
  );
}

export default TelemetryCard;
