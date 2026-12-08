import React, { useState, useEffect, useCallback } from 'react';
import { FiCpu, FiUpload, FiDownload, FiPlay, FiInfo } from 'react-icons/fi';
import { creditScoreAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import { RATING_CLASS } from '../components/ScoreCard';
import '../styles/Loans.css';
import '../styles/Payments.css';
import '../styles/ScoreCard.css';
import '../styles/CreditScoring.css';

const pct = (v) => (v === null || v === undefined ? '—' : `${(v * 100).toFixed(1)}%`);
const FEATURE_LABELS = {
  dti: 'Instalments / income', employment_level: 'Employment status', open_loans: 'Other open loans',
  prior_loans: 'Previous loans', max_days_late: 'Worst days late', documents_verified: 'Documents verified',
  age: 'Age', term_months: 'Term', amount_usd: 'Amount (USD)', currency_mismatch: 'Salary / loan currency differ',
  interest_rate: 'Interest rate'
};

const downloadTemplate = () => {
  const rows = [
    'dti,employment_status,open_loans,prior_loans,max_days_late,documents_verified,age,term_months,amount_usd,salary_currency_matches,interest_rate,defaulted',
    '0.25,Permanent,0,2,0,4,38,12,800,Yes,24,No',
    '0.55,Contract,1,1,40,2,26,24,1500,No,24,Yes'
  ];
  const url = URL.createObjectURL(new Blob(['\ufeff' + rows.join('\r\n')], { type: 'text/csv' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'credit_model_training_template.csv';
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
};

function CreditScoring() {
  const { can } = useAuth();
  const canTrain = can('scoring.manage');
  const [status, setStatus] = useState(null);
  const [validation, setValidation] = useState(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(() => {
    creditScoreAPI.model().then(r => setStatus(r.data)).catch(() => {});
    creditScoreAPI.validation().then(r => setValidation(r.data)).catch(() => {});
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const train = async (file) => {
    const what = file ? `the uploaded file ${file.name}` : "ELAND's loan history in the system";
    if (!window.confirm(`Train the credit model on ${what}? The better of the two models will replace the current one.`)) return;
    setBusy(true);
    try {
      await creditScoreAPI.train(file);
      load();
    } catch (error) {
      alert(error.response?.data?.error || 'Training failed.');
    } finally {
      setBusy(false);
    }
  };

  if (!status) return <div className="loans scoring-page"><div className="loading">Loading credit scoring...</div></div>;
  const model = status.model;
  const need = status.requirements;
  const outcomes = status.system_outcomes;

  return (
    <div className="loans scoring-page">
      <div className="sw-page-head">
        <div>
          <div className="sw-eyebrow">Lending</div>
          <h1 className="sw-title">Credit scoring</h1>
          <p className="sw-subtitle">How every application is scored out of 1,000, and whether the ratings hold up against real repayments.</p>
        </div>
      </div>
      <p className="branch-scope-note">
        Every application is scored out of 1,000 by the scorecard below, and every point is explained to the reviewer.
        When enough loans have been repaid or have defaulted, a machine learning model is trained on those real outcomes
        and adds a probability of default to each score.
      </p>

      <div className="scoring-grid">
        <div className="sw-card sc-card">
          <div className="sw-card-head">
            <div>
              <h3 className="sw-card-title">Scorecard</h3>
              <p className="sw-card-sub">Eight factors, each worth a share of the 1,000 points.</p>
            </div>
          </div>
          <div className="sw-table-wrap">
            <table className="loans-table">
              <thead><tr><th>Factor</th><th className="num">Max points</th><th>How points are given</th></tr></thead>
              <tbody>
                {status.scorecard.map(f => (
                  <tr key={f.factor}><td className="customer-name">{f.factor}</td><td className="num">{f.max}</td><td className="sub-cell">{f.rule}</td></tr>
                ))}
                <tr className="sc-total"><td>Total</td><td className="num">1,000</td><td /></tr>
              </tbody>
            </table>
          </div>
        </div>
        <div className="sw-card sc-card">
          <div className="sw-card-head">
            <div>
              <h3 className="sw-card-title">Risk ratings</h3>
              <p className="sw-card-sub">Score bands and what the reviewer is told to do.</p>
            </div>
          </div>
          <div className="sw-table-wrap">
            <table className="loans-table">
              <thead><tr><th>Score</th><th>Rating</th><th>Recommendation</th></tr></thead>
              <tbody>
                {status.bands.map((b, i) => (
                  <tr key={b.rating}>
                    <td>{i === 0 ? `${b.from} and above` : `${b.from} to ${status.bands[i - 1].from - 1}`}</td>
                    <td><span className={`risk-badge ${RATING_CLASS[b.rating]}`}>{b.rating}</span></td>
                    <td className="sub-cell">{b.recommendation}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="sc-note">Warnings are also raised for arrears, instalments above 60% of income, a product's affordability limit
            being exceeded, a missing declaration, or a model probability of default of 50% or more.</p>
        </div>
      </div>

      <div className="sw-card sc-card">
        <div className="sw-card-head">
          <div>
            <h3 className="sw-card-title"><FiCpu size={16} /> Machine learning model</h3>
            <p className="sw-card-sub">Adds a probability of default to each score once it has been trained on real outcomes.</p>
          </div>
          {canTrain && status.ml_available && (
            <div className="sc-actions">
              <button className="btn-primary" disabled={busy} onClick={() => train(null)}><FiPlay size={15} /> Train on ELAND loan history</button>
              <label className="btn-secondary sc-upload">
                <FiUpload size={15} /> Train on a file
                <input type="file" accept=".csv,.xlsx" onChange={(e) => { if (e.target.files[0]) train(e.target.files[0]); e.target.value = ''; }} />
              </label>
              <button className="btn-secondary" onClick={downloadTemplate}><FiDownload size={15} /> Template</button>
            </div>
          )}
        </div>

        {!status.ml_available && (
          <p className="repayment-warning">The machine learning libraries are not installed on the server. In the backend folder run
            <code> python -m pip install scikit-learn</code>. The scorecard works without them.</p>
        )}

        <p className="sc-outcomes">
          <FiInfo />
          <span>
            Loans in the system with a known outcome: <strong>{outcomes.loans}</strong> ({outcomes.defaulted} defaulted,{' '}
            {outcomes.loans - outcomes.defaulted} repaid or up to date). Training needs at least {need.min_rows} loans with {need.min_per_class} or
            more of each outcome. A loan counts as defaulted if any instalment was paid more than its default period late.
          </span>
        </p>

        {!model ? (
          <p className="sc-empty">No model has been trained yet, so applications are scored by the scorecard alone.</p>
        ) : (
          <>
            <p className="sc-meta">
              In use: <strong>{model.chosen}</strong> · trained {new Date(model.trained_at).toLocaleString('en-GB')} by {model.trained_by} on{' '}
              {model.source} · {model.rows} loans ({model.defaulted} defaulted, {model.repaid} repaid), {model.train_rows} for training and{' '}
              {model.test_rows} held back for testing.
            </p>
            <div className="sw-table-wrap">
              <table className="loans-table">
                <thead>
                  <tr><th>Model</th><th className="num">Accuracy</th><th className="num">Precision</th><th className="num">Recall</th>
                    <th className="num">F1-score</th><th className="num">AUC-ROC</th><th className="num">5-fold CV AUC</th></tr>
                </thead>
                <tbody>
                  {Object.entries(model.models).map(([name, m]) => (
                    <tr key={name} className={name === model.chosen ? 'sc-chosen' : ''}>
                      <td className="customer-name">{name}{name === model.chosen && <span className="sw-chip sw-chip-accent sc-inuse">In use</span>}</td>
                      <td className="num">{pct(m.accuracy)}</td><td className="num">{pct(m.precision)}</td><td className="num">{pct(m.recall)}</td>
                      <td className="num">{m.f1.toFixed(2)}</td><td className="num">{m.auc.toFixed(2)}</td>
                      <td className="num">{m.cv_auc_mean.toFixed(2)} ± {m.cv_auc_std.toFixed(2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="scoring-grid sc-split">
              <div>
                <h4 className="sc-subtitle">Test results ({model.chosen})</h4>
                {(() => {
                  const cm = model.models[model.chosen].confusion;
                  return (
                    <div className="sw-table-wrap">
                      <table className="loans-table confusion">
                        <thead><tr><th /><th>Predicted repaid</th><th>Predicted default</th></tr></thead>
                        <tbody>
                          <tr><td>Actually repaid</td><td>{cm.true_negative}</td><td>{cm.false_positive}</td></tr>
                          <tr><td>Actually defaulted</td><td>{cm.false_negative}</td><td>{cm.true_positive}</td></tr>
                        </tbody>
                      </table>
                    </div>
                  );
                })()}
              </div>
              <div>
                <h4 className="sc-subtitle">What drives the prediction</h4>
                {model.models[model.chosen].importance.map(f => (
                  <div className="imp-row" key={f.feature}>
                    <span>{FEATURE_LABELS[f.feature] || f.feature}</span>
                    <div className="imp-bar"><div style={{ width: `${f.weight * 100}%` }} /></div>
                    <span className="imp-val">{(f.weight * 100).toFixed(1)}%</span>
                  </div>
                ))}
              </div>
            </div>
          </>
        )}
      </div>

      {validation && (
        <div className="sw-card sc-card">
          <div className="sw-card-head">
            <div>
              <h3 className="sw-card-title">Do the ratings work?</h3>
              <p className="sw-card-sub">Default rate of scored loans by the rating they were given at application. A good scorecard shows
                default rates rising from Low to Very High. Based on {validation.loans_with_outcomes} loan(s) with a known outcome.</p>
            </div>
          </div>
          <div className="sw-table-wrap">
            <table className="loans-table">
              <thead><tr><th>Rating</th><th className="num">Loans</th><th className="num">Defaulted</th><th className="num">Default rate</th></tr></thead>
              <tbody>
                {validation.bands.map(b => (
                  <tr key={b.rating}>
                    <td><span className={`risk-badge ${RATING_CLASS[b.rating]}`}>{b.rating}</span></td>
                    <td className="num">{b.loans}</td><td className="num">{b.defaulted}</td>
                    <td className="num">{b.default_rate === null ? '—' : `${b.default_rate}%`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {validation.very_high_vs_low && (
            <p className="sc-meta">Very High risk loans defaulted <strong>{validation.very_high_vs_low} times</strong> as often as Low risk loans.</p>
          )}
        </div>
      )}
    </div>
  );
}

export default CreditScoring;
