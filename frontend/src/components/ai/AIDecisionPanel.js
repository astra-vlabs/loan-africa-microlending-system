import React, { useEffect, useState, useCallback } from 'react';
import { FiCheck, FiX, FiRefreshCw, FiShield, FiAlertTriangle, FiCpu, FiZap } from 'react-icons/fi';
import { aiAPI } from '../../api';
import { useAuth } from '../../auth/AuthContext';
import ScoreGauge from './ScoreGauge';
import ShapWaterfall from './ShapWaterfall';
import TelemetryCard from './TelemetryCard';
import { Chip, Meter, Loading } from './ui';
import { ROUTES, TONE, pct, signed, errorText } from './format';
import '../../styles/ai.css';

// The loan officer's glass-box view of one AI-Credit decision.
function AIDecisionPanel({ loanId, status }) {
  const { can } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    setError('');
    aiAPI.loan(loanId).then(r => setData(r.data)).catch(err => setError(errorText(err, 'Could not load the AI assessment')));
  }, [loanId]);

  useEffect(() => { load(); }, [load]);

  const rescore = async (refresh) => {
    setBusy(true);
    try {
      const r = await aiAPI.rescore(loanId, refresh);
      setData(r.data);
    } catch (err) {
      setError(errorText(err, 'Could not re-score'));
    } finally {
      setBusy(false);
    }
  };

  if (error) return <div className="sw-callout sw-callout-critical">{error}</div>;
  if (!data) return <Loading label="Loading AI assessment" />;
  const ai = data.ai;
  if (!ai) return <div className="sw-callout">This loan has not been scored by the AI-Credit engine.</div>;

  const route = ROUTES[ai.decision.route] || { label: ai.decision.label, tone: 'neutral' };
  const fraud = ai.fraud;
  const canRescore = can('loans.review') && ['submitted', 'reviewed', 'approved'].includes(data.status || status);

  return (
    <div className="ai-panel">
      <div className="ai-panel-head">
        <div className="sw-row" style={{ gap: 10 }}>
          <span className="ai-panel-icon"><FiCpu size={16} /></span>
          <div>
            <h3 className="sw-card-title">AI-Credit decision</h3>
            <p className="sw-card-sub">XGBoost PD · TreeSHAP reasons · Isolation Forest · STP · model {ai.model_version}</p>
          </div>
        </div>
        {canRescore && (
          <div className="sw-row" style={{ gap: 8 }}>
            <button className="sw-btn sw-btn-ghost sw-btn-sm" onClick={() => rescore(true)} disabled={busy}>
              <FiRefreshCw size={13} className={busy ? 'ai-spin' : ''} /> Refresh telemetry and re-score
            </button>
          </div>
        )}
      </div>

      <div className="ai-panel-hero">
        <ScoreGauge score={ai.score} band={ai.band} riskLevel={ai.risk_level} tone={ai.tone} size={250} />
        <div className="ai-facts">
          <div className={`ai-route ai-route-${route.tone}`} style={{ background: TONE[route.tone]?.soft, color: TONE[route.tone]?.ink }}>
            {ai.decision.route === 'AUTO_APPROVE' ? <FiZap size={16} /> : ai.decision.route === 'BLOCK_AML' ? <FiShield size={16} /> : <FiAlertTriangle size={16} />}
            <div>
              <strong>{route.label}</strong>
              <p>{ai.decision.explanation}</p>
            </div>
          </div>
          <div className="ai-fact-grid">
            <div><span>Probability of default</span><b>{pct(ai.pd)}</b></div>
            <div><span>Challenger (logistic)</span><b>{ai.challenger_score} <small>/ {pct(ai.challenger_pd)}</small></b></div>
            <div><span>Policy scorecard</span><b>{ai.policy_scorecard?.score ?? '—'} <small>{ai.policy_scorecard?.rating}</small></b></div>
            <div><span>Data integrity</span><b>{ai.telemetry_verified ? 'Signed MNO data' : 'Unverified'}</b></div>
          </div>
        </div>
      </div>

      <div className="ai-panel-grid">
        <div className="ai-block">
          <p className="ai-block-title">Why this score: SHAP waterfall</p>
          <ShapWaterfall basePoints={ai.explanation.base_points} drivers={ai.explanation.drivers} score={ai.score} />
        </div>

        <div className="ai-side">
          <div className="ai-block">
            <p className="ai-block-title">Straight-through processing checks</p>
            <ul className="ai-checks">
              {ai.decision.checks.map(c => (
                <li key={c.check} className={c.passed ? 'ok' : 'no'}>
                  <span className="ai-check-icon">{c.passed ? <FiCheck size={12} /> : <FiX size={12} />}</span>
                  <div><b>{c.check}</b><small>{c.detail}</small></div>
                </li>
              ))}
            </ul>
            {!ai.decision.stp_enabled && <p className="sw-small sw-muted" style={{ marginTop: 8 }}>STP is switched off in the policy; every application goes to a human.</p>}
          </div>

          <div className="ai-block">
            <div className="sw-row-between">
              <p className="ai-block-title" style={{ margin: 0 }}>Isolation Forest fraud screen</p>
              {fraud.suspected ? <Chip tone="serious">Anomalous</Chip> : <Chip tone="good">Consistent</Chip>}
            </div>
            <div style={{ margin: '14px 0 6px' }}>
              <Meter value={fraud.anomaly_score} max={0.8} marker={fraud.threshold}
                color={fraud.suspected ? TONE.serious.fill : 'var(--series-1)'} />
            </div>
            <div className="sw-row-between sw-small sw-muted">
              <span>Anomaly score {fraud.anomaly_score.toFixed(3)}</span>
              <span>Flag line {fraud.threshold.toFixed(3)}</span>
            </div>
            {fraud.signals?.length > 0 && (
              <ul className="ai-signals">
                {fraud.signals.map(s => <li key={s.signal}>{s.text}</li>)}
              </ul>
            )}
          </div>

          {ai.aml && (
            <div className="ai-block">
              <div className="sw-row-between">
                <p className="ai-block-title" style={{ margin: 0 }}>AML / KYC watchlist</p>
                <Chip tone={ai.aml.status === 'hit' ? 'critical' : ai.aml.status === 'potential' ? 'warning' : 'good'}>
                  {ai.aml.status === 'hit' ? 'Match' : ai.aml.status === 'potential' ? 'Possible match' : 'Clear'}
                </Chip>
              </div>
              <p className="sw-small sw-ink-2" style={{ marginTop: 10 }}>{ai.aml.summary}</p>
              {ai.aml.best_match && (
                <p className="sw-small sw-muted" style={{ marginTop: 4 }}>
                  Closest entry: {ai.aml.best_match.name} ({ai.aml.best_match.list}, {Math.round(ai.aml.best_match.similarity * 100)}% similar)
                </p>
              )}
            </div>
          )}
        </div>
      </div>

      {ai.tips?.length > 0 && (
        <div className="ai-block" style={{ marginTop: 16 }}>
          <p className="ai-block-title">What would change the decision (counterfactuals re-scored by the model)</p>
          <div className="ai-tip-grid">
            {ai.tips.map(t => (
              <div key={t.feature} className="ai-tip">
                <div className="ai-tip-uplift"><span>{signed(t.uplift)}</span><small>points</small></div>
                <p>{t.tip}</p>
                <span className="ai-tip-new">New score ≈ {t.new_score}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {ai.telemetry && (
        <div style={{ marginTop: 16 }}>
          <TelemetryCard customerId={null} telemetry={ai.telemetry} canFetch={false} />
        </div>
      )}
    </div>
  );
}

export default AIDecisionPanel;
