import React, { useEffect, useMemo, useState } from 'react';
import {
  LineChart, Line, BarChart, Bar, ScatterChart, Scatter, XAxis, YAxis, ZAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ReferenceLine, Cell, ComposedChart
} from 'recharts';
import { FiCpu, FiRefreshCw, FiCheck, FiArrowUp, FiArrowDown, FiMinus, FiSave } from 'react-icons/fi';
import { aiAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import ChartTooltip from '../components/ChartTooltip';
import { PageHead, Card, Stat, Chip, UnderlineTabs, Loading, LegendItem } from '../components/ai/ui';
import { SERIES, GRID, TICK, GOOD, BAD, TEAL_RAMP, TONE, pct, num, errorText } from '../components/ai/format';
import '../styles/ai.css';

const TABS = [
  { value: 'performance', label: 'Performance' },
  { value: 'explain', label: 'Explainability' },
  { value: 'calibration', label: 'Calibration & lift' },
  { value: 'fraud', label: 'Fraud detection' },
  { value: 'data', label: 'Data & pipeline' },
  { value: 'policy', label: 'Policy & monitoring' },
  { value: 'card', label: 'Model card' }
];

const f3 = v => (v == null ? '—' : Number(v).toFixed(3));
const UNIT_TICKS = [0, 0.2, 0.4, 0.6, 0.8, 1];

// Blend two hex colours (used for discrete heatmap cells, never as a gradient fill)
const mix = (a, b, t) => {
  const pa = [1, 3, 5].map(i => parseInt(a.slice(i, i + 2), 16));
  const pb = [1, 3, 5].map(i => parseInt(b.slice(i, i + 2), 16));
  return `rgb(${pa.map((v, i) => Math.round(v + (pb[i] - v) * t)).join(',')})`;
};

function AILab() {
  const { can } = useAuth();
  const [tab, setTab] = useState('performance');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [training, setTraining] = useState(false);
  const [toast, setToast] = useState('');

  const load = () => aiAPI.model().then(r => setData(r.data)).catch(err => setError(errorText(err, 'Could not load the model')));
  useEffect(() => { load(); }, []);

  const retrain = async (rows, includeSystem) => {
    setTraining(true);
    try {
      const r = await aiAPI.train({ rows, include_system: includeSystem });
      setToast(`Retrained · test AUC ${r.data.auc.toFixed(3)}`);
      await load();
    } catch (err) {
      setToast(errorText(err, 'Training failed'));
    } finally {
      setTraining(false);
      setTimeout(() => setToast(''), 4000);
    }
  };

  if (error) return <div className="sw-callout sw-callout-critical">{error}</div>;
  if (!data) return <Loading label="Loading the AI-Credit model" />;
  if (!data.trained) {
    return (
      <>
        <PageHead eyebrow="AI & Risk" title="AI Credit Lab" subtitle="Train the model to see its performance, explanations and fairness." />
        <Card>
          <p className="sw-ink-2" style={{ marginBottom: 16 }}>No model has been trained yet. It trains automatically on the first application, or now.</p>
          {can('scoring.manage') && <button className="sw-btn sw-btn-primary" onClick={() => retrain(6000, true)} disabled={training}>{training ? 'Training…' : 'Train now'}</button>}
        </Card>
      </>
    );
  }

  const m = data.metrics;
  return (
    <div className="ailab">
      <PageHead eyebrow="AI & Risk" title="AI Credit Lab"
        subtitle="How the AI-Credit engine performs, why it decides what it decides, and whether it is fair: the full data-science pipeline, open to inspection.">
        <Chip tone="accent">{m.version}</Chip>
        {can('scoring.manage') && (
          <button className="sw-btn sw-btn-secondary" onClick={() => retrain(6000, true)} disabled={training}>
            <FiRefreshCw size={14} className={training ? 'ai-spin' : ''} /> {training ? 'Training…' : 'Retrain'}
          </button>
        )}
      </PageHead>

      <div className="ai-kpi-row" style={{ marginBottom: 32 }}>
        <div><Stat label="ROC-AUC (hold-out)" value={f3(m.champion.auc)} foot={`CV ${f3(m.cv_auc.mean)} ± ${f3(m.cv_auc.std)}`} /></div>
        <div><Stat label="Gini" value={f3(m.champion.gini)} foot="2·AUC − 1" /></div>
        <div><Stat label="KS statistic" value={f3(m.champion.ks)} foot={`max separation at score ${m.champion.ks_score}`} /></div>
        <div><Stat label="Brier score" value={f3(m.champion.brier)} foot="lower is better calibrated" /></div>
        <div><Stat label="Training rows" value={num(m.rows)} foot={`${num(m.sources.synthetic)} synthetic · ${num(m.sources.system)} system`} /></div>
        <div><Stat label="Default rate" value={pct(m.default_rate)} foot={`${num(m.features.length)} features · ${m.features.filter(f => f.alt_data).length} alt-data`} /></div>
      </div>

      <UnderlineTabs value={tab} onChange={setTab} options={TABS} />

      {tab === 'performance' && <Performance m={m} />}
      {tab === 'explain' && <Explainability m={m} />}
      {tab === 'calibration' && <Calibration m={m} />}
      {tab === 'fraud' && <Fraud m={m} />}
      {tab === 'data' && <DataPipeline m={m} />}
      {tab === 'policy' && <Policy data={data} onSaved={load} canManage={can('scoring.manage')} retrain={retrain} training={training} />}
      {tab === 'card' && <ModelCard m={m} />}

      {toast && <div className="sw-toast">{toast}</div>}
    </div>
  );
}

// ---------------------------------------------------------------- Performance

function Performance({ m }) {
  const c = m.champion;
  const l = m.challenger;
  const roc = useMemo(() => {
    const pts = new Map();
    c.roc.forEach(p => pts.set(p.x, { fpr: p.x, xgb: p.y }));
    l.roc.forEach(p => pts.set(p.x, { ...(pts.get(p.x) || { fpr: p.x }), lr: p.y }));
    return [...pts.values()].sort((a, b) => a.fpr - b.fpr);
  }, [c, l]);
  const ks = useMemo(() => {
    const pts = new Map();
    c.ks_curve.bad.forEach(p => pts.set(p.x, { score: p.x, bad: p.y }));
    c.ks_curve.good.forEach(p => pts.set(p.x, { ...(pts.get(p.x) || { score: p.x }), good: p.y }));
    return [...pts.values()].sort((a, b) => a.score - b.score);
  }, [c]);
  const rows = [
    ['ROC-AUC', 'auc'], ['Gini', 'gini'], ['KS', 'ks'], ['Brier score', 'brier', true], ['Log loss', 'log_loss', true],
    ['Average precision', 'avg_precision'], ['Accuracy at cut-off', 'accuracy'], ['Precision (bad)', 'precision'],
    ['Recall (bad)', 'recall'], ['F1 (bad)', 'f1']
  ];
  const cm = c.confusion;
  const cmTotal = cm.tn + cm.fp + cm.fn + cm.tp;
  const diff = m.cv_auc.mean - (m.cv_auc_challenger?.mean ?? m.cv_auc.mean);
  const tied = m.cv_auc_challenger && Math.abs(diff) < Math.max(m.cv_auc.std, m.cv_auc_challenger.std);

  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-7" title="ROC curve" sub="True-positive rate against false-positive rate on the hold-out set"
        action={<div className="sw-legend"><LegendItem line color={SERIES[0]} label={`XGBoost ${f3(c.auc)}`} /><LegendItem line color={SERIES[1]} label={`Logistic ${f3(l.auc)}`} /></div>}>
        <ResponsiveContainer width="100%" height={560}>
          <LineChart data={roc} margin={{ top: 8, right: 12, left: -12, bottom: 16 }}>
            <CartesianGrid stroke={GRID} />
            <XAxis type="number" dataKey="fpr" domain={[0, 1]} ticks={UNIT_TICKS} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => v.toFixed(1)}
              label={{ value: 'False-positive rate (good loans wrongly flagged)', position: 'insideBottom', offset: -10, fill: '#7a858d', fontSize: 11 }} />
            <YAxis type="number" domain={[0, 1]} ticks={UNIT_TICKS} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => v.toFixed(1)} />
            <Tooltip content={<ChartTooltip labelFormatter={v => `FPR ${Number(v).toFixed(2)}`} formatter={v => (v == null ? '—' : Number(v).toFixed(3))} />} />
            <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="#c9cfd1" strokeDasharray="4 4" />
            <Line type="stepAfter" dataKey="xgb" name="XGBoost" stroke={SERIES[0]} strokeWidth={2} dot={false} connectNulls />
            <Line type="stepAfter" dataKey="lr" name="Logistic" stroke={SERIES[1]} strokeWidth={2} dot={false} connectNulls />
          </LineChart>
        </ResponsiveContainer>
      </Card>

      <Card className="span-5" title="Champion vs challenger" sub="Hold-out set after the fraud screen; classification at the approval cut-off">
        <table className="sw-table">
          <thead><tr><th>Metric</th><th className="r">XGBoost</th><th className="r">Logistic</th></tr></thead>
          <tbody>
            {rows.map(([label, key, lower]) => {
              const better = lower ? c[key] < l[key] : c[key] > l[key];
              return (
                <tr key={key}>
                  <td>{label}</td>
                  <td className="r" style={{ fontWeight: better ? 500 : 400 }}>{f3(c[key])}</td>
                  <td className="r" style={{ fontWeight: !better ? 500 : 400 }}>{f3(l[key])}</td>
                </tr>
              );
            })}
            <tr><td>5-fold CV AUC</td><td className="r">{f3(m.cv_auc.mean)}</td><td className="r">{f3(m.cv_auc_challenger?.mean)}</td></tr>
          </tbody>
        </table>
        <div className="sw-callout" style={{ marginTop: 16 }}>
          {tied
            ? `Cross-validated AUC differs by ${Math.abs(diff).toFixed(3)}, inside one standard deviation: the models are statistically tied. XGBoost stays champion for its monotonic constraints, native missing-value handling and exact TreeSHAP explanations.`
            : diff > 0
              ? `XGBoost leads by ${diff.toFixed(3)} cross-validated AUC.`
              : `The logistic challenger leads by ${Math.abs(diff).toFixed(3)} cross-validated AUC; review before the next release.`}
        </div>
      </Card>

      <Card className="span-7" title="KS separation" sub="Cumulative share of bad and good loans by score; the widest gap is the KS statistic"
        action={<div className="sw-legend"><LegendItem line color={SERIES[1]} label="Bad loans" /><LegendItem line color={SERIES[0]} label="Good loans" /></div>}>
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={ks} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis type="number" dataKey="score" domain={[200, 1000]} ticks={[200, 300, 400, 500, 600, 700, 800, 900, 1000]} tick={TICK} tickLine={false} axisLine={false} />
            <YAxis domain={[0, 1]} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => `${Math.round(v * 100)}%`} />
            <Tooltip content={<ChartTooltip labelFormatter={v => `Score ${Math.round(v)}`} formatter={v => (v == null ? '—' : pct(v))} />} />
            <ReferenceLine x={c.ks_score} stroke="#15191d" strokeDasharray="3 3" label={{ value: `KS ${f3(c.ks)}`, position: 'insideTopRight', fill: '#4a545c', fontSize: 11 }} />
            <Line type="monotone" dataKey="bad" name="Bad loans" stroke={SERIES[1]} strokeWidth={2} dot={false} connectNulls />
            <Line type="monotone" dataKey="good" name="Good loans" stroke={SERIES[0]} strokeWidth={2} dot={false} connectNulls />
          </LineChart>
        </ResponsiveContainer>
      </Card>

      <Card className="span-5" title="Confusion matrix" sub={`Predicted "bad" = score below ${m.policy_at_training?.approval_cutoff ?? 600}`}>
        <div className="lab-cm">
          <span />
          <span className="lab-cm-h">Predicted good</span>
          <span className="lab-cm-h">Predicted bad</span>
          <span className="lab-cm-v">Actually good</span>
          <div className="lab-cm-cell good"><b>{num(cm.tn)}</b><small>true negatives · {pct(cm.tn / cmTotal, 0)}</small></div>
          <div className="lab-cm-cell"><b>{num(cm.fp)}</b><small>false alarms · {pct(cm.fp / cmTotal, 0)}</small></div>
          <span className="lab-cm-v">Actually bad</span>
          <div className="lab-cm-cell"><b>{num(cm.fn)}</b><small>missed · {pct(cm.fn / cmTotal, 0)}</small></div>
          <div className="lab-cm-cell good"><b>{num(cm.tp)}</b><small>caught · {pct(cm.tp / cmTotal, 0)}</small></div>
        </div>
        {m.end_to_end && (
          <div className="sw-callout sw-callout-accent" style={{ marginTop: 16 }}>
            Hybrid architecture: on the full hold-out set, adding the Isolation Forest lifts AUC from {f3(m.end_to_end.auc_credit_model_only)} (credit model alone)
            to {f3(m.end_to_end.auc_with_fraud_layer)}, by screening out {num(m.end_to_end.screened_out)} anomalous applicants first.
          </div>
        )}
      </Card>

      <Card className="span-12" title="Precision–recall" sub="How many flagged loans are truly bad (precision) as more bad loans are caught (recall)">
        <ResponsiveContainer width="100%" height={220}>
          <LineChart data={c.pr} margin={{ top: 8, right: 12, left: -12, bottom: 4 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis type="number" dataKey="x" domain={[0, 1]} ticks={UNIT_TICKS} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => v.toFixed(1)} />
            <YAxis domain={[0, 1]} ticks={UNIT_TICKS} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => v.toFixed(1)} />
            <Tooltip content={<ChartTooltip labelFormatter={v => `Recall ${Number(v).toFixed(2)}`} formatter={v => Number(v).toFixed(3)} />} />
            <ReferenceLine y={m.default_rate} stroke="#c9cfd1" strokeDasharray="4 4" label={{ value: 'Random guessing', position: 'insideBottomLeft', fill: '#7a858d', fontSize: 11 }} />
            <Line type="monotone" dataKey="y" name="Precision" stroke={SERIES[0]} strokeWidth={2} dot={false} />
          </LineChart>
        </ResponsiveContainer>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Explainability

function Explainability({ m }) {
  const factor = m.scaling.factor;
  const imp = m.importance.map(r => ({ ...r, points: r.mean_abs_points }));
  const altShare = m.importance.filter(r => r.alt_data).reduce((s, r) => s + r.share, 0);
  const swarm = m.beeswarm.slice(0, 8);
  const swarmData = swarm.flatMap((f, row) => f.points.map((p, i) => ({
    x: -p.shap * factor,
    y: swarm.length - row + (((i * 7919) % 100) / 100 - 0.5) * 0.62,
    pct: p.value_pct,
    value: p.value,
    feature: f.label
  })));

  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-5" title="Global feature importance" sub="Mean |SHAP| in score points across the hold-out set">
        <ResponsiveContainer width="100%" height={Math.max(300, imp.length * 30)}>
          <BarChart data={imp} layout="vertical" margin={{ top: 0, right: 24, left: 8, bottom: 0 }} barCategoryGap="22%">
            <CartesianGrid horizontal={false} stroke={GRID} />
            <XAxis type="number" tick={TICK} tickLine={false} axisLine={false} />
            <YAxis type="category" dataKey="label" width={170} interval={0} tick={{ ...TICK, fill: '#4a545c' }} tickLine={false} axisLine={false} />
            <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={(v, n, e) => `${v.toFixed(1)} pts · ${pct(e.payload.share)} share${e.payload.alt_data ? ' · alt-data' : ''}`} />} />
            <Bar dataKey="points" name="Mean |impact|" radius={[0, 4, 4, 0]}>
              {imp.map(r => <Cell key={r.feature} fill={r.alt_data ? SERIES[0] : '#9aa5ab'} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
        <div className="sw-legend" style={{ marginTop: 8 }}>
          <LegendItem color={SERIES[0]} label={`Alternative data · ${pct(altShare, 0)} of total impact`} />
          <LegendItem color="#9aa5ab" label="Traditional data" />
        </div>
      </Card>

      <Card className="span-7" title="SHAP beeswarm" sub="Each dot is one applicant: position is that feature's effect on the score, colour is the feature's value (light = low, dark = high)">
        <ResponsiveContainer width="100%" height={Math.max(300, swarm.length * 44)}>
          <ScatterChart margin={{ top: 8, right: 16, left: 8, bottom: 8 }}>
            <CartesianGrid stroke={GRID} horizontal={false} />
            <XAxis type="number" dataKey="x" tick={TICK} tickLine={false} axisLine={false} name="Score impact"
              label={{ value: 'Impact on score (points)', position: 'insideBottom', offset: -4, fill: '#7a858d', fontSize: 11 }} />
            <YAxis type="number" dataKey="y" domain={[0.4, swarm.length + 0.6]} ticks={swarm.map((_, i) => swarm.length - i)}
              tickFormatter={v => swarm[swarm.length - v]?.label || ''} width={170} tick={{ ...TICK, fill: '#4a545c' }} tickLine={false} axisLine={false} />
            <ZAxis range={[18, 18]} />
            <ReferenceLine x={0} stroke="#c9cfd1" />
            <Tooltip cursor={false} content={({ active, payload }) => active && payload?.length ? (
              <div className="sw-tooltip">
                <div className="sw-tooltip-title">{payload[0].payload.feature}</div>
                <div className="sw-tooltip-row"><span>Value</span><b>{payload[0].payload.value ?? '—'}</b></div>
                <div className="sw-tooltip-row"><span>Impact</span><b>{payload[0].payload.x > 0 ? '+' : ''}{payload[0].payload.x.toFixed(1)} pts</b></div>
              </div>
            ) : null} />
            <Scatter data={swarmData} isAnimationActive={false}>
              {swarmData.map((d, i) => (
                <Cell key={i} fill={d.pct == null ? '#b8c1c6' : TEAL_RAMP[Math.min(8, Math.floor(d.pct * 9))]} fillOpacity={0.9} />
              ))}
            </Scatter>
          </ScatterChart>
        </ResponsiveContainer>
        <div className="lab-ramp">
          <span>Low value</span>
          <div>{TEAL_RAMP.map(c => <i key={c} style={{ background: c }} />)}</div>
          <span>High value</span>
          <span style={{ marginLeft: 16 }}><i style={{ background: '#b8c1c6', display: 'inline-block', width: 10, height: 10, borderRadius: 3, marginRight: 6 }} />Categorical</span>
        </div>
      </Card>

      {m.dependence.map((d, i) => (
        <Card key={d.feature} className="span-3" title={d.label} sub="SHAP dependence: value against score impact">
          <ResponsiveContainer width="100%" height={180}>
            <ScatterChart margin={{ top: 8, right: 8, left: -24, bottom: 0 }}>
              <CartesianGrid stroke={GRID} />
              <XAxis type="number" dataKey="x" tick={TICK} tickLine={false} axisLine={false} name={d.label} domain={['dataMin', 'dataMax']}
                tickCount={4} tickFormatter={v => (Math.abs(v) < 10 ? v.toFixed(2) : Math.round(v))} />
              <YAxis type="number" dataKey="shap_points" tick={TICK} tickLine={false} axisLine={false} name="Points" />
              <ZAxis range={[14, 14]} />
              <ReferenceLine y={0} stroke="#c9cfd1" />
              <Tooltip cursor={false} content={<ChartTooltip hideLabel formatter={(v, n) => [Number(v).toFixed(2), n]} />} />
              <Scatter data={d.points} fill={SERIES[0]} fillOpacity={0.55} isAnimationActive={false} />
            </ScatterChart>
          </ResponsiveContainer>
        </Card>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- Calibration & lift

function Calibration({ m }) {
  const c = m.champion;
  const cal = c.calibration.map(p => ({ predicted: p.predicted, observed: p.observed }));
  const maxP = Math.max(...cal.map(p => Math.max(p.predicted, p.observed)), 0.1);
  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-6" title="Reliability diagram" sub="Predicted PD against the observed default rate, by decile; on the diagonal = perfectly calibrated">
        <ResponsiveContainer width="100%" height={280}>
          <ComposedChart data={cal} margin={{ top: 8, right: 12, left: -8, bottom: 8 }}>
            <CartesianGrid stroke={GRID} />
            <XAxis type="number" dataKey="predicted" domain={[0, Math.min(1, maxP * 1.05)]} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => `${Math.round(v * 100)}%`}
              label={{ value: 'Predicted PD', position: 'insideBottom', offset: -4, fill: '#7a858d', fontSize: 11 }} />
            <YAxis type="number" domain={[0, Math.min(1, maxP * 1.05)]} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => `${Math.round(v * 100)}%`} />
            <ReferenceLine segment={[{ x: 0, y: 0 }, { x: Math.min(1, maxP * 1.05), y: Math.min(1, maxP * 1.05) }]} stroke="#c9cfd1" strokeDasharray="4 4" />
            <Tooltip content={<ChartTooltip labelFormatter={v => `Predicted ${pct(v)}`} formatter={v => pct(v)} />} />
            <Line type="monotone" dataKey="observed" name="Observed default rate" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 4, fill: SERIES[0], stroke: '#fff', strokeWidth: 2 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </Card>

      <Card className="span-6" title="Gains by decile" sub="Share of all bad loans captured when declining the riskiest deciles first">
        <ResponsiveContainer width="100%" height={280}>
          <ComposedChart data={c.gains} margin={{ top: 8, right: 12, left: -8, bottom: 8 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="decile" tick={TICK} tickLine={false} axisLine={false} label={{ value: 'Riskiest decile first', position: 'insideBottom', offset: -4, fill: '#7a858d', fontSize: 11 }} />
            <YAxis domain={[0, 1]} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => `${Math.round(v * 100)}%`} />
            <Tooltip content={<ChartTooltip labelFormatter={v => `Decile ${v}`} formatter={(v, n, e) => (n === 'Lift' ? `${e.payload.lift.toFixed(2)}×` : pct(v))} />} />
            <Bar dataKey="bad_rate" name="Bad rate in decile" fill={SERIES[1]} radius={[4, 4, 0, 0]} barSize={22} />
            <Line type="monotone" dataKey="cum_bad_captured" name="Cumulative bad captured" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 3, fill: SERIES[0], strokeWidth: 0 }} />
          </ComposedChart>
        </ResponsiveContainer>
        <div className="sw-legend">
          <LegendItem color={SERIES[1]} label="Bad rate in decile" />
          <LegendItem line color={SERIES[0]} label={`Cumulative capture · top decile lift ${c.gains[0].lift.toFixed(2)}×`} />
        </div>
      </Card>

      <Card className="span-12" title="Score distribution: good vs bad loans" sub="Hold-out set by 50-point score band; good separation means the two groups barely overlap"
        action={<div className="sw-legend"><LegendItem color={SERIES[0]} label="Repaid" /><LegendItem color={SERIES[1]} label="Defaulted" /></div>}>
        <ResponsiveContainer width="100%" height={240}>
          <BarChart data={c.score_hist} margin={{ top: 8, right: 8, left: -12, bottom: 0 }} barGap={2} barCategoryGap="20%">
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="bin" tick={TICK} tickLine={false} axisLine={false} />
            <YAxis tick={TICK} tickLine={false} axisLine={false} />
            <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip labelFormatter={l => `Score ${l}–${Number(l) + 49}`} formatter={v => num(v)} />} />
            <Bar dataKey="good" name="Repaid" fill={SERIES[0]} radius={[4, 4, 0, 0]} />
            <Bar dataKey="bad" name="Defaulted" fill={SERIES[1]} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Fraud

function Fraud({ m }) {
  const f = m.fraud;
  const hist = f.hist.map(h => ({ ...h, label: h.from.toFixed(2) }));
  const thresholdBin = hist.reduce((best, h) => (Math.abs(h.from - f.threshold) < Math.abs(best.from - f.threshold) ? h : best), hist[0]);
  return (
    <div className="sw-grid sw-grid-12">
      <div className="span-12 ai-kpi-row">
        <div><Stat label="Flagged on hold-out" value={num(f.flagged)} foot={`${pct(f.flag_rate)} of applicants`} /></div>
        <div><Stat label="Injected fraud profiles" value={num(f.injected_fraud)} foot="never shown to the model" /></div>
        <div><Stat label="Caught" value={num(f.caught)} foot="unsupervised: no fraud labels used" /></div>
        <div><Stat label="Precision" value={pct(f.precision, 0)} foot="flags that were real fraud" /></div>
        <div><Stat label="Recall" value={pct(f.recall, 0)} foot="fraud that was flagged" /></div>
      </div>
      <Card className="span-8" title="Anomaly score distribution" sub="Isolation Forest path-length score; applicants right of the line are routed to fraud review"
        action={<div className="sw-legend"><LegendItem color={SERIES[0]} label="Genuine" /><LegendItem color={SERIES[1]} label="Fraud archetype" /></div>}>
        <ResponsiveContainer width="100%" height={280}>
          <BarChart data={hist} margin={{ top: 16, right: 8, left: -12, bottom: 0 }} barCategoryGap="8%">
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="label" tick={TICK} tickLine={false} axisLine={false} interval={3} />
            <YAxis tick={TICK} tickLine={false} axisLine={false} scale="sqrt" />
            <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip labelFormatter={l => `Score ≈ ${l}`} formatter={v => num(v)} />} />
            <Bar dataKey="genuine" name="Genuine" stackId="a" fill={SERIES[0]} stroke="#fff" strokeWidth={1} />
            <Bar dataKey="fraud" name="Fraud archetype" stackId="a" fill={SERIES[1]} radius={[4, 4, 0, 0]} stroke="#fff" strokeWidth={1} />
            <ReferenceLine x={thresholdBin.label} stroke="#15191d" strokeDasharray="3 3" label={{ value: `Flag line ${f.threshold.toFixed(2)}`, position: 'top', fill: '#4a545c', fontSize: 11 }} />
          </BarChart>
        </ResponsiveContainer>
        <p className="sw-small sw-muted">Square-root scale so the small fraud tail stays visible.</p>
      </Card>
      <Card className="span-4" title="What it looks for" sub="Consistency ratios, not raw values">
        {[
          ['Synthetic identities', 'Rich on paper, but almost no wallet activity, airtime history or stable network footprint.'],
          ['Income inflation', 'Declared income far above what the EcoCash wallet and transaction pattern can support.'],
          ['Loan stacking', 'Several concurrent loans with a large new request and no track record.']
        ].map(([t, d]) => (
          <div key={t} className="lab-archetype">
            <b>{t}</b>
            <p>{d}</p>
          </div>
        ))}
        <div className="sw-callout" style={{ marginTop: 12 }}>
          A flagged profile can never be approved straight-through, however good its credit score looks.
        </div>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Data & pipeline

function DataPipeline({ m }) {
  const pre = m.preprocessing;
  const corr = m.eda.correlation;
  const labels = Object.fromEntries(m.features.map(f => [f.feature, f.label]));
  const short = (f) => (labels[f] || f).replace(/ \(.*\)/, '').replace(' / month', '');
  const seg = m.eda.segments;
  const segments = ['employment_status', 'area_type', 'gender'].map(a => ({ attr: a, rows: seg.filter(s => s.attribute === a) }));
  const cellColour = (v) => (v >= 0 ? mix('#e9ecec', GOOD, Math.min(1, v)) : mix('#e9ecec', BAD, Math.min(1, -v)));
  const n = corr.features.length;

  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-12" title="Pipeline" sub="From the operator API to a decision in about a tenth of a second">
        <div className="ai-pipeline">
          {[
            ['01', 'Ingest', 'MNO API telemetry, HMAC-signed and read-only, plus the application form'],
            ['02', 'Impute', `Median for numbers, "Unknown" for categories · ${Object.values(pre.missing_imputed).reduce((a, b) => a + b, 0)} cells filled in training`],
            ['03', 'Encode', `One-hot: ${pre.one_hot_columns.length} employment columns`],
            ['04', 'Normalise', `Z-score (StandardScaler) on ${pre.numeric.length} numeric features → ${pre.transformed_width} inputs`],
            ['05', 'Screen', 'Isolation Forest on consistency ratios (fraud layer)'],
            ['06', 'Score', 'XGBoost PD with monotonic constraints → 0-1000 score'],
            ['07', 'Explain & route', 'TreeSHAP reason codes, counterfactual tips, STP decision', true]
          ].map(([no, t, d, dark]) => (
            <div key={no} className={`ai-pipe-step ${dark ? 'dark' : ''}`}>
              <span className="ai-pipe-num">{no}</span>
              <b>{t}</b>
              <small>{d}</small>
            </div>
          ))}
        </div>
      </Card>

      <Card className="span-5" title="Feature dictionary" sub="Monotonic constraints guarantee that improving a behaviour can never lower the score">
        <table className="sw-table">
          <thead><tr><th>Feature</th><th>Source</th><th className="r">Effect on risk</th></tr></thead>
          <tbody>
            {m.features.map(f => (
              <tr key={f.feature}>
                <td>{f.label}</td>
                <td>{f.alt_data ? <Chip tone="accent" dot={false}>MNO API</Chip> : <span className="sw-muted">{f.type === 'categorical' ? 'Form (category)' : 'Form / system'}</span>}</td>
                <td className="r">
                  {f.monotone === 1 ? <span className="lab-mono up"><FiArrowUp size={12} /> raises</span>
                    : f.monotone === -1 ? <span className="lab-mono down"><FiArrowDown size={12} /> lowers</span>
                      : <span className="lab-mono"><FiMinus size={12} /> learned</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {Object.keys(pre.missing_imputed).length > 0 && (
          <div className="sw-callout" style={{ marginTop: 16 }}>
            Imputed in training: {Object.entries(pre.missing_imputed).map(([k, v]) => `${labels[k] || k} (${v})`).join(', ')}.
          </div>
        )}
      </Card>

      <Card className="span-7" title="Feature correlation (Spearman)" sub="Teal = move together, orange = move apart. Hover a cell for the exact value.">
        <div className="lab-heat-wrap">
          <div className="ai-heat" style={{ gridTemplateColumns: `150px repeat(${n}, minmax(0, 1fr))` }}>
            {corr.features.map((rowF, i) => (
              <React.Fragment key={rowF}>
                <span className="ai-heat-label" title={labels[rowF]}>{short(rowF)}</span>
                {corr.matrix[i].map((v, j) => (
                  <span key={j} className="ai-heat-cell" title={`${labels[rowF]} × ${labels[corr.features[j]]}: ${v.toFixed(2)}`}
                    style={{ background: cellColour(v), color: Math.abs(v) > 0.55 ? '#fff' : 'transparent' }}>
                    {Math.abs(v) > 0.55 ? v.toFixed(1) : ''}
                  </span>
                ))}
              </React.Fragment>
            ))}
          </div>
        </div>
        <div className="lab-ramp" style={{ marginTop: 12 }}>
          <span>−1</span>
          <div>{[-1, -0.66, -0.33, 0, 0.33, 0.66, 1].map(v => <i key={v} style={{ background: cellColour(v) }} />)}</div>
          <span>+1</span>
        </div>
      </Card>

      {segments.map(({ attr, rows }) => (
        <Card key={attr} className="span-4" title={`Default rate by ${attr === 'employment_status' ? 'employment' : attr === 'area_type' ? 'area' : 'gender'}`}
          sub="Training population (exploratory analysis)">
          <ResponsiveContainer width="100%" height={Math.max(150, rows.length * 34)}>
            <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 40, left: 8, bottom: 0 }} barCategoryGap="26%">
              <XAxis type="number" hide domain={[0, 'dataMax']} />
              <YAxis type="category" dataKey="segment" width={100} tick={{ ...TICK, fill: '#4a545c' }} tickLine={false} axisLine={false} />
              <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={(v, nme, e) => `${pct(v)} of ${num(e.payload.n)}`} />} />
              <Bar dataKey="default_rate" name="Default rate" fill={SERIES[0]} radius={[0, 4, 4, 0]}
                label={{ position: 'right', formatter: v => pct(v, 0), fill: '#4a545c', fontSize: 11 }} />
            </BarChart>
          </ResponsiveContainer>
        </Card>
      ))}
    </div>
  );
}

// ---------------------------------------------------------------- Policy & monitoring

function Policy({ data, onSaved, canManage, retrain, training }) {
  const [policy, setPolicy] = useState(data.policy);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState('');
  const [rows, setRows] = useState(6000);
  const live = data.live;
  const bt = live.backtest;

  const save = async () => {
    setSaving(true);
    setMsg('');
    try {
      await aiAPI.updatePolicy(policy);
      setMsg('Policy saved. New applications use it immediately.');
      onSaved();
    } catch (err) {
      setMsg(errorText(err, 'Could not save the policy'));
    } finally {
      setSaving(false);
    }
  };
  const set = (k) => (e) => setPolicy({ ...policy, [k]: e.target.type === 'checkbox' ? e.target.checked : e.target.value });
  const psiTone = live.psi == null ? 'neutral' : live.psi < 0.1 ? 'good' : live.psi < 0.25 ? 'warning' : 'critical';

  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-5" title="Straight-through processing policy" sub="Thresholds the STP engine applies to every new application">
        <div className="lab-policy">
          <label className="lab-toggle"><input type="checkbox" checked={!!policy.enabled} onChange={set('enabled')} disabled={!canManage} /> STP enabled</label>
          <label className="lab-toggle"><input type="checkbox" checked={!!policy.fraud_blocks_stp} onChange={set('fraud_blocks_stp')} disabled={!canManage} /> Fraud flag blocks STP</label>
          {[
            ['auto_approve_min_score', 'Auto-approve at or above score', 1],
            ['max_auto_amount_usd', 'Maximum auto-approved amount (USD)', 50],
            ['min_documents_verified', 'KYC documents verified for STP', 1],
            ['approval_cutoff', 'Approval cut-off (fairness & validation)', 1],
            ['decline_below', 'Recommend decline below score', 1],
            ['lgd_unsecured', 'Loss given default, unsecured (0–1)', 0.01]
          ].map(([k, label, step]) => (
            <div key={k} className="sw-field">
              <label className="sw-label">{label}</label>
              <input className="sw-input" type="number" step={step} value={policy[k]} onChange={set(k)} disabled={!canManage} />
            </div>
          ))}
        </div>
        {canManage && (
          <div className="sw-row" style={{ marginTop: 20 }}>
            <button className="sw-btn sw-btn-primary" onClick={save} disabled={saving}><FiSave size={14} /> {saving ? 'Saving…' : 'Save policy'}</button>
            <button className="sw-btn sw-btn-ghost" onClick={() => setPolicy(data.default_policy)}>Reset to defaults</button>
          </div>
        )}
        {msg && <div className="sw-callout" style={{ marginTop: 12 }}>{msg}</div>}
      </Card>

      <div className="span-7 sw-stack" style={{ gap: 16 }}>
        <Card title="Live monitoring" sub="Applications scored in production">
          <div className="sw-grid sw-grid-3">
            <Stat label="Applications scored" value={num(live.applications_scored)} />
            <Stat label="Average live score" value={live.avg_score ?? '—'} />
            <Stat label="Population stability (PSI)" value={live.psi == null ? '—' : live.psi.toFixed(3)}
              foot={<Chip tone={psiTone}>{live.psi == null ? 'Needs 20+ applications' : live.psi < 0.1 ? 'Stable' : live.psi < 0.25 ? 'Moderate shift' : 'Significant shift'}</Chip>} />
          </div>
        </Card>
        <Card title="Back-test on real outcomes" sub={`${num(bt.loans_with_outcomes)} loans with a known outcome · default = any instalment more than the product's default days late`}
          action={bt.auc != null ? <Chip tone="accent">Live AUC {bt.auc.toFixed(3)}</Chip> : null}>
          <ResponsiveContainer width="100%" height={200}>
            <BarChart data={bt.bands.filter(b => b.loans > 0)} margin={{ top: 16, right: 8, left: -12, bottom: 0 }} barCategoryGap="34%">
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="band" tick={TICK} tickLine={false} axisLine={false} />
              <YAxis tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => `${Math.round(v * 100)}%`} />
              <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={(v, n, e) => `${pct(v)} of ${num(e.payload.loans)} loans`} />} />
              <Bar dataKey="default_rate" name="Observed default rate" fill={SERIES[0]} radius={[4, 4, 0, 0]}
                label={{ position: 'top', formatter: v => pct(v, 0), fill: '#4a545c', fontSize: 11 }} />
            </BarChart>
          </ResponsiveContainer>
          <p className="sw-small sw-muted">A good model shows default rates rising steadily from Excellent to Poor.</p>
        </Card>
        {canManage && (
          <Card title="Retrain" sub="Fresh synthetic population plus every loan whose outcome is now known">
            <div className="sw-row sw-wrap">
              <div className="sw-field" style={{ width: 200 }}>
                <label className="sw-label">Synthetic rows</label>
                <input className="sw-input" type="number" step={1000} min={2000} max={20000} value={rows} onChange={e => setRows(Number(e.target.value))} />
              </div>
              <button className="sw-btn sw-btn-dark" style={{ alignSelf: 'flex-end' }} onClick={() => retrain(rows, true)} disabled={training}>
                <FiCpu size={14} /> {training ? 'Training… (about 10 s)' : 'Retrain model'}
              </button>
            </div>
          </Card>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- Model card

function ModelCard({ m }) {
  const s = m.scaling;
  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-7" title="Model card">
        <dl className="lab-dl">
          <dt>Purpose</dt><dd>Probability that a microloan applicant defaults, for automated underwriting and decision support.</dd>
          <dt>Champion</dt><dd>XGBoost, {m.params.n_estimators} trees, depth {m.params.max_depth}, learning rate {m.params.learning_rate}, monotonic constraints on {m.features.filter(f => f.monotone).length} features.</dd>
          <dt>Challenger</dt><dd>Logistic regression on the same pipeline, kept for comparison.</dd>
          <dt>Fraud layer</dt><dd>Isolation Forest (300 trees) on consistency ratios; flagged profiles are excluded from straight-through approval.</dd>
          <dt>Explanations</dt><dd>Exact TreeSHAP contributions, converted to score points. Base score plus contributions equals the final score.</dd>
          <dt>Training data</dt><dd>{num(m.sources.synthetic)} synthetic borrowers from a documented data-generating process (thin-file Zimbabwean profiles, 3% injected fraud archetypes, realistic missingness) plus {num(m.sources.system)} loans with real outcomes from this system.</dd>
          <dt>Validation</dt><dd>Stratified 75/25 hold-out and 5-fold cross-validation. Hold-out AUC {f3(m.champion.auc)}, CV AUC {f3(m.cv_auc.mean)} ± {f3(m.cv_auc.std)}.</dd>
          <dt>Protected attributes</dt><dd>Gender, area and age group are never inputs. They are recorded only to audit outcomes against the four-fifths rule.</dd>
          <dt>Limitations</dt><dd>Mobile-money telemetry is simulated until a live operator API is connected; synthetic training data should be progressively replaced by observed outcomes and the model retrained.</dd>
          <dt>Trained</dt><dd>{new Date(m.trained_at).toLocaleString()} by {m.trained_by} ({m.trigger}).</dd>
        </dl>
      </Card>
      <div className="span-5 sw-stack" style={{ gap: 16 }}>
        <Card title="From PD to a 0–1000 score" sub="Industry points-to-double-the-odds scaling">
          <p className="lab-formula">score = {s.offset.toFixed(1)} + {s.factor.toFixed(2)} · ln((1 − PD) / PD)</p>
          <p className="sw-small sw-muted" style={{ marginTop: 8 }}>{s.pdo} points double the odds of repayment; {s.anchor_score} points equals {s.anchor_odds}:1 odds (PD 10%).</p>
        </Card>
        <Card title="Score bands">
          <table className="sw-table">
            <thead><tr><th>Band</th><th>From</th><th>Risk</th></tr></thead>
            <tbody>
              {m.bands.map(b => (
                <tr key={b.band}>
                  <td><span className="sw-chip sw-chip-dot" style={{ background: TONE[b.tone].soft, color: TONE[b.tone].ink }}>{b.band}</span></td>
                  <td className="r" style={{ textAlign: 'left' }}>{b.from}</td>
                  <td>{b.risk_level}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card quiet>
          <div className="sw-row"><FiCheck size={16} color="var(--good-ink)" /><span className="sw-small sw-ink-2">Every decision is logged in the hash-chained, tamper-evident audit log.</span></div>
        </Card>
      </div>
    </div>
  );
}

export default AILab;
