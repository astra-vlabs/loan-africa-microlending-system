import React, { useState } from 'react';
import { GOOD, BAD, signed } from './format';

// SHAP waterfall in score points: start at the average applicant, add each feature's exact
// TreeSHAP contribution, land on this applicant's score. Teal raises the score, orange lowers it.
function ShapWaterfall({ basePoints, drivers = [], limit = 9, score }) {
  const [hover, setHover] = useState(null);
  if (!drivers.length) return null;

  const top = drivers.slice(0, limit);
  const rest = drivers.slice(limit);
  const restPoints = rest.reduce((s, d) => s + d.points, 0);
  const rows = [...top];
  if (rest.length) rows.push({ feature: '_rest', reason: `${rest.length} other factors`, points: restPoints, direction: restPoints >= 0 ? 'positive' : 'negative' });

  let running = basePoints;
  const steps = rows.map(d => {
    const start = running;
    running += d.points;
    return { ...d, start, end: running };
  });
  const final = running;
  const all = [basePoints, final, ...steps.flatMap(s => [s.start, s.end])];
  const lo = Math.min(...all) - 12;
  const hi = Math.max(...all) + 12;
  const x = (v) => ((v - lo) / (hi - lo)) * 100;

  return (
    <div className="ai-waterfall">
      <div className="ai-wf-row ai-wf-anchor">
        <span className="ai-wf-label">Average applicant</span>
        <div className="ai-wf-track">
          <span className="ai-wf-mark" style={{ left: `${x(basePoints)}%` }} />
        </div>
        <span className="ai-wf-value">{Math.round(basePoints)}</span>
      </div>
      {steps.map((s, i) => {
        const left = Math.min(x(s.start), x(s.end));
        const width = Math.max(Math.abs(x(s.end) - x(s.start)), 0.6);
        const positive = s.points >= 0;
        return (
          <div key={s.feature + i} className={`ai-wf-row ${hover === i ? 'is-hover' : ''}`}
            onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}
            title={s.label ? `${s.label}: ${s.value ?? '—'}` : s.reason}>
            <span className="ai-wf-label">
              {s.reason?.replace(/^[+-] /, '')}
              {s.alt_data && <em className="ai-alt-tag">alt-data</em>}
            </span>
            <div className="ai-wf-track">
              <span className="ai-wf-guide" style={{ left: `${x(s.start)}%` }} />
              <span className="ai-wf-bar" style={{
                left: `${left}%`, width: `${width}%`, background: positive ? GOOD : BAD,
                animationDelay: `${120 + i * 50}ms`
              }} />
            </div>
            <span className="ai-wf-value" style={{ color: positive ? 'var(--good-ink)' : 'var(--serious-ink)' }}>{signed(s.points)}</span>
          </div>
        );
      })}
      <div className="ai-wf-row ai-wf-total">
        <span className="ai-wf-label">AI-Credit score</span>
        <div className="ai-wf-track">
          <span className="ai-wf-mark strong" style={{ left: `${x(final)}%` }} />
        </div>
        <span className="ai-wf-value">{score ?? Math.round(Math.max(0, Math.min(1000, final)))}</span>
      </div>
      <div className="sw-legend" style={{ marginTop: 12 }}>
        <span className="sw-legend-item"><span className="sw-legend-swatch" style={{ background: GOOD }} />Raises the score (lowers risk)</span>
        <span className="sw-legend-item"><span className="sw-legend-swatch" style={{ background: BAD }} />Lowers the score (raises risk)</span>
      </div>
    </div>
  );
}

export default ShapWaterfall;
