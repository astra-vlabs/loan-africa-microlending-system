import React, { useEffect, useState } from 'react';
import { TONE, bandFor } from './format';

// 0-1000 AI-Credit score on a half-circle. Band ticks at 450/550/650/750; the arc colour carries the
// band's status tone and the band is always written out underneath (never colour alone).
function ScoreGauge({ score, band, riskLevel, tone, size = 260, caption, dark = false }) {
  const [shown, setShown] = useState(0);
  useEffect(() => {
    const id = requestAnimationFrame(() => setShown(score || 0));
    return () => cancelAnimationFrame(id);
  }, [score]);

  const b = band ? { band, tone: tone || bandFor(score).tone } : bandFor(score || 0);
  const w = 240;
  const r = 100;
  const cx = w / 2;
  const cy = 112;
  const len = Math.PI * r;
  const frac = Math.max(0, Math.min(1, shown / 1000));
  const point = (v, rr) => {
    const t = Math.PI * (1 - v / 1000);
    return [cx + rr * Math.cos(t), cy - rr * Math.sin(t)];
  };
  const ticks = [450, 550, 650, 750];
  const track = dark ? 'rgba(255,255,255,0.12)' : 'var(--surface-3)';
  const ink = dark ? '#fff' : 'var(--ink)';
  const muted = dark ? 'var(--ink-inverse-2)' : 'var(--ink-3)';
  const arcColour = TONE[b.tone]?.fill || 'var(--series-1)';

  return (
    <div className="ai-gauge" style={{ width: size, maxWidth: '100%' }}>
      <svg viewBox={`0 0 ${w} 136`} width="100%" role="img" aria-label={`AI-Credit score ${score} of 1000, ${b.band}`}>
        <path d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`} fill="none" stroke={track} strokeWidth="12" strokeLinecap="round" />
        <path
          d={`M ${cx - r} ${cy} A ${r} ${r} 0 0 1 ${cx + r} ${cy}`}
          fill="none"
          stroke={arcColour}
          strokeWidth="12"
          strokeLinecap="round"
          strokeDasharray={len}
          strokeDashoffset={len * (1 - frac)}
          style={{ transition: 'stroke-dashoffset 1200ms cubic-bezier(0.22, 1, 0.36, 1)' }}
        />
        {ticks.map(t => {
          const [x1, y1] = point(t, r - 11);
          const [x2, y2] = point(t, r - 17);
          const [lx, ly] = point(t, r + 15);
          return (
            <g key={t}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={muted} strokeWidth="1.5" strokeLinecap="round" />
              <text x={lx} y={ly + 3} textAnchor="middle" fontSize="9" fill={muted} fontFamily="Roboto, sans-serif">{t}</text>
            </g>
          );
        })}
        <text x={cx - r} y={cy + 20} textAnchor="middle" fontSize="9" fill={muted} fontFamily="Roboto, sans-serif">0</text>
        <text x={cx + r} y={cy + 20} textAnchor="middle" fontSize="9" fill={muted} fontFamily="Roboto, sans-serif">1000</text>
      </svg>
      <div className="ai-gauge-center">
        <span className="ai-gauge-value" style={{ color: ink }}>{score ?? '—'}</span>
        <span className="ai-gauge-band" style={{ color: dark ? '#fff' : TONE[b.tone]?.ink }}>
          {b.band}{riskLevel ? <span style={{ color: muted }}> · {riskLevel}</span> : null}
        </span>
      </div>
      {caption && <p className="ai-gauge-caption" style={{ color: muted }}>{caption}</p>}
    </div>
  );
}

export default ScoreGauge;
