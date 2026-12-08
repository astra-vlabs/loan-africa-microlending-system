import React, { useState } from 'react';
import { FiArrowRight, FiCheck, FiLock, FiSmartphone } from 'react-icons/fi';
import { publicAPI } from '../api';
import Logo from '../components/Logo';
import FinancialHealth from '../components/ai/FinancialHealth';
import { Meter, Chip } from '../components/ai/ui';
import { moneyFull, num, errorText } from '../components/ai/format';
import '../styles/ai.css';

const STATUS_TEXT = {
  submitted: ['Application received', 'accent'], reviewed: ['Reviewed', 'accent'], approved: ['Approved', 'good'],
  active: ['Repaying', 'good'], completed: ['Fully repaid', 'good'], rejected: ['Not approved', 'critical'], defaulted: ['In arrears', 'critical']
};

// Borrower portal: track an application and see your financial health, no login needed.
function Track() {
  const [form, setForm] = useState({ reference: '', national_id: '' });
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      const r = await publicAPI.track(form.reference.trim(), form.national_id.trim());
      setData(r.data);
    } catch (err) {
      setError(errorText(err, 'We could not find that application'));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="track">
      <header className="track-bar">
        <Logo variant="full" size={28} />
        <span className="sw-muted sw-small">Borrower portal</span>
      </header>

      {!data ? (
        <main className="track-intro">
          <p className="sw-eyebrow">Loan Africa · your financial health</p>
          <h1 className="track-title">Where is my loan,<br />and how can I grow my score?</h1>
          <p className="track-lede">Enter the loan reference from your SMS or form, and your national ID number.</p>
          <form className="track-form" onSubmit={submit}>
            <input className="sw-input" placeholder="Loan reference, e.g. LOAN-3F2A91C0" value={form.reference}
              onChange={e => setForm({ ...form, reference: e.target.value })} required autoFocus />
            <input className="sw-input" placeholder="National ID number" value={form.national_id}
              onChange={e => setForm({ ...form, national_id: e.target.value })} required />
            <button className="sw-btn sw-btn-primary sw-btn-lg" type="submit" disabled={busy}>
              {busy ? 'Checking…' : <>Track <FiArrowRight size={16} /></>}
            </button>
          </form>
          {error && <div className="sw-callout sw-callout-critical" style={{ marginTop: 16, maxWidth: 560 }}>{error}</div>}
          <p className="track-privacy"><FiLock size={12} /> We only show your own application. Your details are never shared.</p>
        </main>
      ) : (
        <main className="track-result">
          <div className="sw-row-between sw-wrap" style={{ marginBottom: 32 }}>
            <div>
              <p className="sw-eyebrow">{data.loan_id}</p>
              <h1 className="track-title" style={{ marginBottom: 0 }}>Hi {data.first_name}.</h1>
            </div>
            <div className="sw-row">
              <Chip tone={(STATUS_TEXT[data.status] || [])[1] || 'neutral'}>{(STATUS_TEXT[data.status] || [data.status])[0]}</Chip>
              <button className="sw-btn sw-btn-ghost sw-btn-sm" onClick={() => { setData(null); setForm({ reference: '', national_id: '' }); }}>Check another</button>
            </div>
          </div>

          {!data.rejected && (
            <ol className="track-steps">
              {data.timeline.map(s => (
                <li key={s.step} className={s.done ? 'done' : ''}>
                  <span className="track-dot">{s.done ? <FiCheck size={12} /> : null}</span>
                  <b>{s.label}</b>
                  <small>{s.date ? new Date(s.date).toLocaleDateString(undefined, { day: 'numeric', month: 'short' }) : '—'}</small>
                </li>
              ))}
            </ol>
          )}
          {data.stp && <div className="sw-callout sw-callout-accent" style={{ marginBottom: 24 }}>Approved instantly by our AI-Credit engine: no waiting for a manual review.</div>}

          <section className="sw-card" style={{ marginBottom: 16 }}>
            <FinancialHealth health={{ ...data.health, drivers: data.drivers }} audience="borrower" />
          </section>

          <div className="sw-grid sw-grid-2">
            <section className="sw-card">
              <h3 className="sw-card-title" style={{ marginBottom: 16 }}>Your loan</h3>
              <div className="track-facts">
                <div><span>Amount</span><b>{moneyFull(data.amount, data.currency)}</b></div>
                <div><span>Monthly instalment</span><b>{data.monthly_payment ? moneyFull(data.monthly_payment, data.currency) : '—'}</b></div>
                <div><span>Term</span><b>{data.term_months} months</b></div>
                {data.next_instalment?.date && <div><span>Next instalment</span><b>{moneyFull(data.next_instalment.amount, data.currency)} · {new Date(data.next_instalment.date).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}</b></div>}
              </div>
              {data.instalments.total > 0 && (
                <div style={{ marginTop: 20 }}>
                  <div className="sw-row-between sw-small sw-muted" style={{ marginBottom: 8 }}>
                    <span>{data.instalments.paid} of {data.instalments.total} instalments paid</span>
                    {data.days_in_arrears > 0 && <span style={{ color: 'var(--critical-ink)' }}>{data.days_in_arrears} days overdue</span>}
                  </div>
                  <Meter value={data.instalments.paid} max={data.instalments.total} height={8} />
                </div>
              )}
            </section>
            {data.telemetry && (
              <section className="sw-card">
                <h3 className="sw-card-title"><FiSmartphone size={15} /> Your mobile-money footprint</h3>
                <p className="sw-card-sub" style={{ marginBottom: 16 }}>Read from your network operator with your consent; it helps people without a bank history get credit.</p>
                <div className="track-facts">
                  <div><span>EcoCash transactions</span><b>{num(data.telemetry.ecocash_txn_freq)} / month</b></div>
                  <div><span>Average wallet balance</span><b>{moneyFull(data.telemetry.ecocash_avg_balance)}</b></div>
                  <div><span>Airtime top-ups</span><b>{num(data.telemetry.airtime_topup_freq)} / month</b></div>
                  <div><span>Location stability</span><b>{num(data.telemetry.location_stability, 0)}%</b></div>
                </div>
              </section>
            )}
          </div>
          <p className="track-privacy" style={{ marginTop: 32 }}>
            Your AI-Credit score runs from 0 to 1000. It is explained by the factors above, never by your gender, age group or where you live.
          </p>
        </main>
      )}
    </div>
  );
}

export default Track;
