import React from 'react';
import { FiTrendingUp, FiArrowUpRight, FiArrowDownRight } from 'react-icons/fi';
import ScoreGauge from './ScoreGauge';
import { signed } from './format';

// Borrower-facing financial health: the gauge, what is helping, what is holding the score back,
// and model-tested next moves (each tip was re-scored by the model: the uplift is real, not a guess).
function FinancialHealth({ health, audience = 'staff' }) {
  if (!health) return null;
  const drivers = health.drivers || [];
  const helping = drivers.filter(d => d.direction === 'positive').slice(0, 4);
  const holding = drivers.filter(d => d.direction === 'negative').slice(0, 4);
  const you = audience === 'borrower';

  return (
    <div className="ai-health">
      <div className="ai-health-top">
        <ScoreGauge score={health.score} band={health.band} riskLevel={health.risk_level} tone={health.tone} size={280}
          caption={you ? 'Your AI-Credit score' : health.basis} />
        <div className="ai-health-lists">
          <div>
            <p className="ai-list-title"><FiArrowUpRight size={14} /> {you ? 'What is helping you' : 'Helping'}</p>
            {helping.length ? helping.map(d => (
              <div key={d.label} className="ai-driver">
                <span>{d.reason.replace(/^[+-] /, '')}</span>
                <b className="pos">{signed(d.points)}</b>
              </div>
            )) : <p className="sw-muted sw-small">Nothing strongly positive yet.</p>}
          </div>
          <div>
            <p className="ai-list-title"><FiArrowDownRight size={14} /> {you ? 'What is holding you back' : 'Holding back'}</p>
            {holding.length ? holding.map(d => (
              <div key={d.label} className="ai-driver">
                <span>{d.reason.replace(/^[+-] /, '')}</span>
                <b className="neg">{signed(d.points)}</b>
              </div>
            )) : <p className="sw-muted sw-small">No negative drivers.</p>}
          </div>
        </div>
      </div>

      {(health.tips || []).length > 0 && (
        <div className="ai-tips">
          <p className="ai-list-title"><FiTrendingUp size={14} /> {you ? 'Your next moves' : 'Actionable tips (model-tested what-ifs)'}</p>
          <div className="ai-tip-grid">
            {health.tips.map((t, i) => (
              <div key={t.feature} className="ai-tip" style={{ animationDelay: `${i * 70}ms` }}>
                <div className="ai-tip-uplift">
                  <span>+{t.uplift}</span>
                  <small>points</small>
                </div>
                <p>{t.tip}</p>
                <span className="ai-tip-new">Score would be about {t.new_score}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default FinancialHealth;
