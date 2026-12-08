import React from 'react';
import { FiAlertTriangle, FiCpu } from 'react-icons/fi';

export const RATING_CLASS = { Low: 'low', Medium: 'medium', High: 'high', 'Very High': 'very-high' };

// Score, rating, recommendation and the reasons behind every point
function ScoreCard({ result, compact = false, loading = false }) {
  if (loading && !result) return <div className="score-card muted">Calculating credit score...</div>;
  if (!result || result.score === null || result.score === undefined) return null;
  const pct = Math.round((result.score / (result.max_score || 1000)) * 100);
  const factors = result.factors || [];
  const flags = result.flags || [];
  return (
    <div className={`score-card ${RATING_CLASS[result.rating] || ''} ${loading ? 'refreshing' : ''}`}>
      <p className="score-eyebrow">Policy scorecard · rules-based, shown for comparison with the AI-Credit score</p>
      <div className="score-head">
        <div className="score-number">
          <strong>{result.score}</strong><span>/ {result.max_score || 1000}</span>
        </div>
        <div className="score-rating">
          <span className={`risk-badge ${RATING_CLASS[result.rating]}`}>{result.rating} risk</span>
          <p>{result.recommendation}</p>
        </div>
        {result.default_probability !== null && result.default_probability !== undefined && (
          <div className="score-model" title="Probability of default from the machine learning model">
            <FiCpu size={14} /> Scorecard model: {(result.default_probability * 100).toFixed(0)}% chance of default
          </div>
        )}
      </div>
      <div className="score-bar"><div style={{ width: `${pct}%` }} /></div>
      {flags.length > 0 && (
        <ul className="score-flags">
          {flags.map(f => <li key={f}><FiAlertTriangle size={13} /> {f}</li>)}
        </ul>
      )}
      {!compact && (
        <table className="score-factors">
          <tbody>
            {factors.map(f => (
              <tr key={f.factor}>
                <td>{f.factor}</td>
                <td className="sf-bar"><div className="sf-track"><div style={{ width: `${(f.points / f.max) * 100}%` }} /></div></td>
                <td className="sf-points">{f.points} / {f.max}</td>
                <td className="sf-reason">{f.reason}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

export default ScoreCard;
