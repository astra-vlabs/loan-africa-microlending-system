import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  LineChart, Line, BarChart, Bar, ScatterChart, Scatter, XAxis, YAxis, ZAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ReferenceLine, Cell
} from 'recharts';
import { FiShield, FiCheckCircle, FiAlertOctagon, FiLock, FiInfo } from 'react-icons/fi';
import { aiAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import ChartTooltip from '../components/ChartTooltip';
import { PageHead, Card, Stat, Chip, UnderlineTabs, Segmented, Loading, LegendItem, Meter } from '../components/ai/ui';
import { SERIES, GRID, TICK, TONE, money, moneyFull, pct, num, errorText } from '../components/ai/format';
import '../styles/ai.css';

const STAGE_TONE = { 1: 'good', 2: 'warning', 3: 'critical' };
const STAGE_LABEL = { 1: 'Stage 1 · performing', 2: 'Stage 2 · under-performing', 3: 'Stage 3 · credit-impaired' };
const ATTR_LABEL = { gender: 'Gender', area_type: 'Area', age_group: 'Age group' };

function RiskCenter() {
  const { can } = useAuth();
  const [tab, setTab] = useState('portfolio');
  const tabs = [
    { value: 'portfolio', label: 'Portfolio risk' },
    { value: 'stress', label: 'Stress testing' },
    { value: 'fairness', label: 'Fairness monitor' },
    ...(can('audit.view') ? [{ value: 'audit', label: 'Audit integrity' }] : [])
  ];
  return (
    <div>
      <PageHead eyebrow="AI & Risk" title="Risk & Fairness"
        subtitle="Expected credit loss, portfolio at risk and macro stress, alongside a live check that AI decisions treat every group fairly." />
      <UnderlineTabs value={tab} onChange={setTab} options={tabs} />
      {tab === 'portfolio' && <Portfolio />}
      {tab === 'stress' && <Stress />}
      {tab === 'fairness' && <Fairness />}
      {tab === 'audit' && <Audit />}
    </div>
  );
}

// ---------------------------------------------------------------- Portfolio risk

function Portfolio() {
  const [d, setD] = useState(null);
  const [error, setError] = useState('');
  useEffect(() => { aiAPI.portfolio().then(r => setD(r.data)).catch(err => setError(errorText(err))); }, []);
  const vintage = useMemo(() => {
    if (!d) return { rows: [], cohorts: [] };
    const cohorts = d.vintages.filter(v => v.curve.some(p => p.rate != null)).slice(-6);
    const rows = Array.from({ length: 12 }, (_, i) => {
      const row = { mob: i + 1 };
      cohorts.forEach(c => { row[c.cohort] = c.curve[i]?.rate ?? null; });
      return row;
    });
    return { rows, cohorts };
  }, [d]);

  if (error) return <div className="sw-callout sw-callout-critical">{error}</div>;
  if (!d) return <Loading label="Valuing the portfolio" />;

  const par = d.par;
  const parTone = par.par30.ratio <= 0.05 ? 'good' : par.par30.ratio <= 0.1 ? 'warning' : 'critical';
  const products = d.concentration.product.groups;
  const branches = d.concentration.branch.groups.slice(0, 8);
  const scatter = [1, 2, 3].map(s => d.score_vs_dpd.filter(p => p.stage === s));

  return (
    <div className="sw-grid sw-grid-12">
      <div className="span-12 ai-kpi-row">
        <div><Stat label="Exposure at default" value={money(d.exposure)} foot={`${num(d.loans)} open loans · USD`} /></div>
        <div><Stat label="Expected credit loss" value={money(d.ecl)} foot="Σ PD × LGD × EAD" /></div>
        <div><Stat label="Coverage" value={pct(d.coverage)} foot="ECL ÷ exposure" /></div>
        <div><Stat label="EAD-weighted PD" value={pct(d.weighted_pd)} foot={`LGD ${pct(d.lgd, 0)} unsecured`} /></div>
        <div><Stat label="PAR 30" value={pct(par.par30.ratio)} foot={<Chip tone={parTone}>{par.par30.loans} loans · {money(par.par30.amount)}</Chip>} /></div>
        <div><Stat label="PAR 90" value={pct(par.par90.ratio)} foot={`PAR 1 ${pct(par.par1.ratio)} · PAR 60 ${pct(par.par60.ratio)}`} /></div>
      </div>

      {d.stages.map(s => (
        <Card key={s.stage} className="span-4" title={STAGE_LABEL[s.stage]}
          sub={s.stage === 1 ? '0–30 days past due · PD from the AI model' : s.stage === 2 ? '31–89 days · lifetime PD uplift' : '90+ days or defaulted · PD = 100%'}
          action={<Chip tone={STAGE_TONE[s.stage]}>{num(s.loans)} loans</Chip>}>
          <div className="sw-row-between" style={{ alignItems: 'flex-end' }}>
            <Stat label="Expected loss" value={money(s.ecl)} />
            <Stat label="Exposure" value={money(s.ead)} />
          </div>
          <div style={{ marginTop: 16 }}>
            <Meter value={s.coverage} max={1} color={TONE[STAGE_TONE[s.stage]].fill} />
            <p className="sw-small sw-muted" style={{ marginTop: 6 }}>{pct(s.coverage)} coverage</p>
          </div>
        </Card>
      ))}

      <Card className="span-7" title="Portfolio at risk, last 12 months" sub="Rebuilt month by month from the repayment schedules"
        action={<div className="sw-legend"><LegendItem line color={SERIES[0]} label="PAR 30" /><LegendItem line color={SERIES[1]} label="PAR 1" /></div>}>
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={d.trend} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="month" tick={TICK} tickLine={false} axisLine={false} />
            <YAxis tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => `${(v * 100).toFixed(0)}%`} />
            <Tooltip content={<ChartTooltip formatter={v => pct(v)} />} />
            <ReferenceLine y={0.05} stroke="#c9cfd1" strokeDasharray="4 4" label={{ value: '5% tolerance', position: 'insideTopRight', fill: '#7a858d', fontSize: 11 }} />
            <Line type="linear" dataKey="par30" name="PAR 30" stroke={SERIES[0]} strokeWidth={2} dot={{ r: 3, fill: SERIES[0], strokeWidth: 0 }} />
            <Line type="linear" dataKey="par1" name="PAR 1" stroke={SERIES[1]} strokeWidth={2} dot={{ r: 3, fill: SERIES[1], strokeWidth: 0 }} />
          </LineChart>
        </ResponsiveContainer>
      </Card>

      <Card className="span-5" title="Vintage curves" sub="Share of each quarter's loans that ever reached 30+ days past due, by month on book"
        action={<div className="sw-legend">{vintage.cohorts.map((c, i) => <LegendItem key={c.cohort} line color={SERIES[i]} label={c.cohort} />)}</div>}>
        <ResponsiveContainer width="100%" height={260}>
          <LineChart data={vintage.rows} margin={{ top: 8, right: 12, left: -8, bottom: 0 }}>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="mob" tick={TICK} tickLine={false} axisLine={false} />
            <YAxis tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => `${(v * 100).toFixed(0)}%`} />
            <Tooltip content={<ChartTooltip labelFormatter={v => `Month on book ${v}`} formatter={v => (v == null ? '—' : pct(v))} />} />
            {vintage.cohorts.map((c, i) => (
              <Line key={c.cohort} type="linear" dataKey={c.cohort} name={c.cohort} stroke={SERIES[i]} strokeWidth={2} dot={{ r: 3, fill: SERIES[i], strokeWidth: 0 }} connectNulls={false} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </Card>

      <Card className="span-6" title="Concentration by product" sub={`Share of exposure · HHI ${d.concentration.product.hhi.toFixed(3)} (above 0.25 = concentrated)`}>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={products} layout="vertical" margin={{ top: 0, right: 56, left: 8, bottom: 0 }} barCategoryGap="30%">
            <XAxis type="number" hide domain={[0, 1]} />
            <YAxis type="category" dataKey="name" width={140} tick={{ ...TICK, fill: '#4a545c' }} tickLine={false} axisLine={false} />
            <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={(v, n, e) => `${pct(v)} · ${money(e.payload.ead)} · ECL ${money(e.payload.ecl)}`} />} />
            <Bar dataKey="share" name="Share of exposure" fill={SERIES[0]} radius={[0, 4, 4, 0]} label={{ position: 'right', formatter: v => pct(v, 0), fill: '#4a545c', fontSize: 11 }} />
          </BarChart>
        </ResponsiveContainer>
      </Card>

      <Card className="span-6" title="Concentration by branch" sub={`Top ${branches.length} branches · HHI ${d.concentration.branch.hhi.toFixed(3)}`}>
        <ResponsiveContainer width="100%" height={250}>
          <BarChart data={branches} layout="vertical" margin={{ top: 0, right: 56, left: 8, bottom: 0 }} barCategoryGap="26%">
            <XAxis type="number" hide domain={[0, 'dataMax']} />
            <YAxis type="category" dataKey="name" width={140} tick={{ ...TICK, fill: '#4a545c' }} tickLine={false} axisLine={false} />
            <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={(v, n, e) => `${pct(v)} · ${money(e.payload.ead)}`} />} />
            <Bar dataKey="share" name="Share of exposure" fill={SERIES[0]} radius={[0, 4, 4, 0]} label={{ position: 'right', formatter: v => pct(v, 0), fill: '#4a545c', fontSize: 11 }} />
          </BarChart>
        </ResponsiveContainer>
      </Card>

      <Card className="span-5" title="Score at application vs days past due today" sub="Do low scores turn into arrears? Each dot is an open loan"
        action={<div className="sw-legend">{[1, 2, 3].map(s => <LegendItem key={s} color={TONE[STAGE_TONE[s]].fill} label={`Stage ${s}`} />)}</div>}>
        <ResponsiveContainer width="100%" height={560}>
          <ScatterChart margin={{ top: 8, right: 12, left: -8, bottom: 16 }}>
            <CartesianGrid stroke={GRID} />
            <XAxis type="number" dataKey="score" domain={[200, 1000]} ticks={[200, 400, 600, 800, 1000]} tick={TICK} tickLine={false} axisLine={false} name="AI score"
              label={{ value: 'AI-Credit score at application', position: 'insideBottom', offset: -10, fill: '#7a858d', fontSize: 11 }} />
            <YAxis type="number" dataKey="dpd" tick={TICK} tickLine={false} axisLine={false} name="Days past due" />
            <ZAxis type="number" dataKey="ead" range={[30, 220]} name="Exposure" />
            <Tooltip cursor={false} content={<ChartTooltip hideLabel formatter={(v, n) => [n === 'Exposure' ? money(v) : num(v), n]} />} />
            {scatter.map((pts, i) => (
              <Scatter key={i} name={`Stage ${i + 1}`} data={pts} fill={TONE[STAGE_TONE[i + 1]].fill} fillOpacity={0.75} stroke="#fff" strokeWidth={1} />
            ))}
          </ScatterChart>
        </ResponsiveContainer>
      </Card>

      <Card className="span-7" title="Largest expected losses" sub="Where provisions concentrate">
        <div className="sw-table-wrap">
          <table className="sw-table">
            <thead><tr><th>Loan</th><th>Customer</th><th>Stage</th><th className="r">DPD</th><th className="r">Score</th><th className="r">PD used</th><th className="r">EAD</th><th className="r">ECL</th></tr></thead>
            <tbody>
              {d.top_ecl.map(l => (
                <tr key={l.loan_id}>
                  <td className="sw-mono" style={{ whiteSpace: 'nowrap' }}>{l.loan_id}</td>
                  <td className="sw-ellipsis" style={{ maxWidth: 160 }}>{l.customer}</td>
                  <td><Chip tone={STAGE_TONE[l.stage]}>{l.stage}</Chip></td>
                  <td className="r">{l.dpd}</td>
                  <td className="r">{l.score ?? '—'}</td>
                  <td className="r">{pct(l.pd_used)}</td>
                  <td className="r">{moneyFull(l.ead_usd)}</td>
                  <td className="r"><b style={{ fontWeight: 500 }}>{moneyFull(l.ecl)}</b></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Stress testing

function Slider({ label, value, onChange, min, max, step, unit }) {
  return (
    <div className="ai-slider">
      <div className="ai-slider-top"><span>{label}</span><b>{unit === '%' ? `${value}%` : unit === 'pp' ? `+${value} pp` : value}</b></div>
      <input type="range" className="sw-range" min={min} max={max} step={step} value={value} onChange={e => onChange(Number(e.target.value))} />
    </div>
  );
}

function Stress() {
  const [params, setParams] = useState({ fx_depreciation: 30, inflation_pp: 15, unemployment_pp: 3, lgd_uplift: 10, rho: 0.12 });
  const [d, setD] = useState(null);
  const [error, setError] = useState('');
  const timer = useRef();

  useEffect(() => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => {
      aiAPI.stress(params).then(r => setD(r.data)).catch(err => setError(errorText(err)));
    }, 250);
    return () => clearTimeout(timer.current);
  }, [params]);

  const set = (k) => (v) => setParams({ ...params, [k]: v });
  const preset = (p) => setParams({ ...params, ...p });
  if (error) return <div className="sw-callout sw-callout-critical">{error}</div>;

  const mc = d?.monte_carlo;
  const hist = mc ? mc.hist.map(h => ({ ...h, mid: (h.from + h.to) / 2 })) : [];
  const nearest = (v) => hist.reduce((b, h) => (Math.abs(h.mid - v) < Math.abs(b.mid - v) ? h : b), hist[0] || { mid: 0 }).mid;
  const base = d?.scenarios.find(s => s.scenario === 'Baseline');

  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-4" title="Macro scenario" sub="Move the sliders; the portfolio is re-stressed loan by loan">
        <div className="sw-row sw-wrap" style={{ marginBottom: 20, gap: 8 }}>
          <button className="sw-btn sw-btn-secondary sw-btn-sm" onClick={() => preset({ fx_depreciation: 0, inflation_pp: 0, unemployment_pp: 0, lgd_uplift: 0 })}>Baseline</button>
          <button className="sw-btn sw-btn-secondary sw-btn-sm" onClick={() => preset({ fx_depreciation: 30, inflation_pp: 15, unemployment_pp: 3, lgd_uplift: 10 })}>Adverse</button>
          <button className="sw-btn sw-btn-secondary sw-btn-sm" onClick={() => preset({ fx_depreciation: 80, inflation_pp: 40, unemployment_pp: 6, lgd_uplift: 20 })}>Severe</button>
        </div>
        <div className="sw-stack" style={{ gap: 20 }}>
          <Slider label="ZiG depreciation vs USD" value={params.fx_depreciation} onChange={set('fx_depreciation')} min={0} max={150} step={5} unit="%" />
          <Slider label="Inflation shock" value={params.inflation_pp} onChange={set('inflation_pp')} min={0} max={80} step={5} unit="pp" />
          <Slider label="Unemployment shock" value={params.unemployment_pp} onChange={set('unemployment_pp')} min={0} max={12} step={0.5} unit="pp" />
          <Slider label="LGD uplift (collateral haircut)" value={params.lgd_uplift} onChange={set('lgd_uplift')} min={0} max={60} step={5} unit="%" />
          <Slider label="Default correlation (ρ)" value={params.rho} onChange={set('rho')} min={0.02} max={0.3} step={0.01} />
        </div>
        <div className="sw-callout" style={{ marginTop: 20 }}>
          <FiInfo size={14} />
          <span>Shocks shift each loan's PD on the log-odds scale. Informal workers are the most sensitive to unemployment, and currency-mismatched borrowers to FX. ZiG exposures also lose USD value.</span>
        </div>
      </Card>

      <div className="span-8 sw-stack" style={{ gap: 16 }}>
        {!d ? <Card><Loading label="Stressing the portfolio" /></Card> : (
          <>
            <Card title="Expected credit loss by scenario" sub={`${num(d.loans)} open loans · USD`}>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={d.scenarios} margin={{ top: 20, right: 8, left: -4, bottom: 0 }} barCategoryGap="38%">
                  <CartesianGrid stroke={GRID} vertical={false} />
                  <XAxis dataKey="scenario" tick={TICK} tickLine={false} axisLine={false} />
                  <YAxis tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => money(v)} />
                  <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={(v, n, e) => `${money(v)} · ${pct(e.payload.coverage)} coverage`} />} />
                  <Bar dataKey="total_loss" name="ECL + FX loss" radius={[4, 4, 0, 0]}
                    label={{ position: 'top', formatter: v => money(v), fill: '#4a545c', fontSize: 11 }}>
                    {d.scenarios.map(s => <Cell key={s.scenario} fill={s.scenario === 'Custom' ? '#016a71' : SERIES[0]} fillOpacity={s.scenario === 'Custom' ? 1 : 0.55} />)}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
              <div className="sw-table-wrap">
                <table className="sw-table">
                  <thead><tr><th>Scenario</th><th className="r">ECL</th><th className="r">FX loss</th><th className="r">Coverage</th><th className="r">Avg PD</th><th className="r">Expected defaults</th><th className="r">vs baseline</th></tr></thead>
                  <tbody>
                    {d.scenarios.map(s => (
                      <tr key={s.scenario}>
                        <td>{s.scenario === 'Custom' ? <b style={{ fontWeight: 500 }}>Your scenario</b> : s.scenario}</td>
                        <td className="r">{moneyFull(s.ecl)}</td>
                        <td className="r">{moneyFull(s.fx_translation_loss)}</td>
                        <td className="r">{pct(s.coverage)}</td>
                        <td className="r">{pct(s.avg_pd)}</td>
                        <td className="r">{s.expected_defaults}</td>
                        <td className="r">{base ? `${s.total_loss >= base.total_loss ? '+' : ''}${pct((s.total_loss - base.total_loss) / (base.total_loss || 1), 0)}` : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            {mc && (
              <Card title="Monte Carlo loss distribution" sub={`${num(mc.sims)} simulated years · Vasicek one-factor model, ρ = ${mc.rho}`}
                action={<div className="sw-legend"><LegendItem line color="#15191d" label="Expected loss" /><LegendItem line color={SERIES[1]} label="VaR 99%" /></div>}>
                <div className="sw-grid sw-grid-4" style={{ marginBottom: 16 }}>
                  <Stat label="Expected loss" value={money(mc.expected_loss)} />
                  <Stat label="VaR 95%" value={money(mc.var_95)} />
                  <Stat label="VaR 99%" value={money(mc.var_99)} />
                  <Stat label="Capital (unexpected loss)" value={money(mc.unexpected_loss_99)} foot={`ES 99% ${money(mc.es_99)}`} />
                </div>
                <ResponsiveContainer width="100%" height={200}>
                  <BarChart data={hist} margin={{ top: 8, right: 8, left: -12, bottom: 0 }} barCategoryGap="6%">
                    <CartesianGrid stroke={GRID} vertical={false} />
                    <XAxis dataKey="mid" tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => money(v)} interval={5} />
                    <YAxis tick={TICK} tickLine={false} axisLine={false} />
                    <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip labelFormatter={v => `Loss ≈ ${money(v)}`} formatter={v => `${num(v)} years`} />} />
                    <Bar dataKey="count" name="Simulations" fill={SERIES[0]} radius={[3, 3, 0, 0]} />
                    <ReferenceLine x={nearest(mc.expected_loss)} stroke="#15191d" strokeDasharray="3 3" />
                    <ReferenceLine x={nearest(mc.var_99)} stroke={SERIES[1]} strokeWidth={2} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
            )}
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- Fairness

function DirRow({ row }) {
  const dir = row.dir;
  const smallest = Math.min(...row.groups.map(g => g.n));
  const tone = dir == null ? 'neutral' : dir >= 0.8 ? 'good' : 'critical';
  const width = dir == null ? 0 : Math.min(1.25, dir) / 1.25 * 100;
  return (
    <div className="ai-dir-row">
      <div>
        <b style={{ fontWeight: 500, fontSize: 14 }}>{ATTR_LABEL[row.attribute]}</b>
        <p className="sw-small sw-muted">{row.unprivileged} vs {row.privileged}</p>
      </div>
      <div>
        <div className="ai-dir-track">
          <span className="ai-dir-fill" style={{ width: `${width}%`, background: TONE[tone].fill }} />
          <span className="ai-dir-line" style={{ left: `${(0.8 / 1.25) * 100}%` }} />
        </div>
        <div className="sw-row sw-small sw-muted" style={{ marginTop: 8, gap: 16 }}>
          {row.groups.map(g => (
            <span key={g.group}>{g.group}: {g.approval_rate == null ? '—' : pct(g.approval_rate, 0)} approved (n={g.n})</span>
          ))}
          {row.equal_opportunity_gap != null && <span>Equal-opportunity gap {pct(row.equal_opportunity_gap)}</span>}
        </div>
      </div>
      <div style={{ textAlign: 'right' }}>
        <div style={{ fontSize: 24, fontWeight: 400, letterSpacing: '-0.02em' }}>{dir == null ? '—' : dir.toFixed(2)}</div>
        {dir == null ? <Chip>No data</Chip> : smallest < 30
          ? <Chip tone="warning" title="Fewer than 30 people in one group: treat as indicative">Small sample</Chip>
          : <Chip tone={tone}>{dir >= 0.8 ? 'Pass' : 'Fail'}</Chip>}
      </div>
    </div>
  );
}

function Fairness() {
  const [d, setD] = useState(null);
  const [source, setSource] = useState('live');
  const [error, setError] = useState('');
  useEffect(() => { aiAPI.fairness().then(r => setD(r.data)).catch(err => setError(errorText(err))); }, []);
  if (error) return <div className="sw-callout sw-callout-critical">{error}</div>;
  if (!d) return <Loading label="Auditing decisions" />;

  const rows = source === 'live' ? (d.live.model_recommendation || []) : source === 'human' ? (d.live.human_decisions || []) : (d.test_set || []);
  const valid = rows.filter(r => r.dir != null);
  const allPass = valid.length > 0 && valid.every(r => r.passes_four_fifths);
  const grouped = rows.map(r => ({
    attribute: ATTR_LABEL[r.attribute],
    privileged: r.groups[0]?.approval_rate, unprivileged: r.groups[1]?.approval_rate,
    pName: r.privileged, uName: r.unprivileged
  }));

  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-8" title="Disparate impact ratio" sub={d.rule}
        action={<Segmented value={source} onChange={setSource} options={[
          { value: 'live', label: 'AI recommendations' }, { value: 'human', label: 'Final decisions' }, { value: 'test', label: 'Model test set' }
        ]} />}>
        <div className={`sw-callout ${valid.length === 0 ? '' : allPass ? 'sw-callout-good' : 'sw-callout-critical'}`} style={{ marginBottom: 24 }}>
          {valid.length === 0 ? <FiInfo size={16} /> : allPass ? <FiCheckCircle size={16} /> : <FiAlertOctagon size={16} />}
          <span>
            {valid.length === 0 ? 'Not enough decisions yet to audit this view.'
              : allPass ? 'Every group is approved at no less than 80% of the reference group\'s rate: the four-fifths rule is met.'
                : 'At least one group falls below the four-fifths line. Review the drivers before the next model release.'}
          </span>
        </div>
        <div className="ai-dir">
          {rows.map(r => <DirRow key={r.attribute} row={r} />)}
        </div>
      </Card>

      <div className="span-4 sw-stack" style={{ gap: 16 }}>
        <Card title="How the monitor works">
          <p className="sw-small sw-ink-2" style={{ lineHeight: '19px' }}>{d.note}</p>
          <p className="lab-formula" style={{ marginTop: 12, fontSize: 12, whiteSpace: 'normal' }}>DIR = P(approved | group) ÷ P(approved | reference) ≥ 0.80</p>
          <p className="sw-small sw-muted" style={{ marginTop: 8 }}>
            An application counts as approved by the AI when its score is at least {d.cutoff} and it is not flagged for fraud.
            "Final decisions" uses what staff actually decided.
          </p>
        </Card>
        {d.live.mix && (
          <Card title="Applicant mix" sub={`${num(d.live.applications)} scored applications`}>
            {Object.entries(d.live.mix).map(([attr, mix]) => (
              <div key={attr} style={{ marginBottom: 12 }}>
                <p className="sw-small sw-muted" style={{ marginBottom: 6 }}>{ATTR_LABEL[attr]}</p>
                <div className="sw-row sw-wrap" style={{ gap: 6 }}>
                  {Object.entries(mix).map(([k, v]) => <Chip key={k} dot={false}>{k} · {v}</Chip>)}
                </div>
              </div>
            ))}
          </Card>
        )}
      </div>

      <Card className="span-12" title="Approval rate by group" sub="Reference group vs comparison group, for the selected view"
        action={<div className="sw-legend"><LegendItem color={SERIES[0]} label="Reference group" /><LegendItem color={SERIES[1]} label="Comparison group" /></div>}>
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={grouped} margin={{ top: 16, right: 8, left: -12, bottom: 0 }} barGap={2} barCategoryGap="36%">
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="attribute" tick={TICK} tickLine={false} axisLine={false} />
            <YAxis domain={[0, 1]} tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => `${Math.round(v * 100)}%`} />
            <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={(v, n, e) => [pct(v), n === 'Reference group' ? e.payload.pName : e.payload.uName]} />} />
            <Bar dataKey="privileged" name="Reference group" fill={SERIES[0]} radius={[4, 4, 0, 0]} />
            <Bar dataKey="unprivileged" name="Comparison group" fill={SERIES[1]} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </Card>
    </div>
  );
}

// ---------------------------------------------------------------- Audit integrity

function Audit() {
  const [d, setD] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const verify = () => {
    setBusy(true);
    setError('');
    aiAPI.verifyAudit().then(r => setD(r.data)).catch(err => setError(errorText(err))).finally(() => setBusy(false));
  };
  useEffect(verify, []);

  return (
    <div className="sw-grid sw-grid-12">
      <Card className="span-7" title="Tamper-evident audit log" sub="Every entry stores the SHA-256 hash of the one before it, so editing or deleting history breaks the chain">
        {error && <div className="sw-callout sw-callout-critical">{error}</div>}
        {!d ? <Loading label="Walking the hash chain" /> : (
          <>
            <div className={`ai-route`} style={{ background: d.intact ? TONE.good.soft : TONE.critical.soft, color: d.intact ? TONE.good.ink : TONE.critical.ink }}>
              {d.intact ? <FiShield size={18} /> : <FiAlertOctagon size={18} />}
              <div>
                <strong>{d.intact ? 'Chain intact' : 'Chain broken'}</strong>
                <p>{d.intact ? `All ${num(d.entries_checked)} chained entries verified.` : `${d.first_break.problem} at entry #${d.first_break.seq} (${d.first_break.action}).`}</p>
              </div>
            </div>
            <div className="sw-grid sw-grid-3" style={{ marginTop: 20 }}>
              <Stat label="Entries verified" value={num(d.entries_checked)} />
              <Stat label="Before chaining began" value={num(d.legacy_unchained)} foot="older entries without hashes" />
              <Stat label="Verified at" value={new Date(d.verified_at).toLocaleTimeString()} />
            </div>
            {d.head && (
              <div style={{ marginTop: 20 }}>
                <p className="sw-small sw-muted" style={{ marginBottom: 6 }}><FiLock size={11} /> Current head hash</p>
                <p className="lab-formula" style={{ fontSize: 12 }}>{d.head}</p>
              </div>
            )}
            <button className="sw-btn sw-btn-secondary" style={{ marginTop: 20 }} onClick={verify} disabled={busy}>{busy ? 'Verifying…' : 'Verify again'}</button>
          </>
        )}
      </Card>
      <Card className="span-5" title="Controls in place" quiet>
        {[
          ['Role-based access', 'Five roles, with permissions checked on every API call.'],
          ['Maker-checker', 'The person who reviews a loan can never approve it.'],
          ['Hashed passwords', 'Salted hashes, lockout after repeated failures, and sessions that expire.'],
          ['AML / KYC screening', 'Every applicant is screened against the watchlist before scoring.'],
          ['Signed telemetry', 'HMAC-signed operator data; a forged value fails verification and blocks STP.']
        ].map(([t, x]) => (
          <div key={t} className="lab-archetype"><b>{t}</b><p>{x}</p></div>
        ))}
      </Card>
    </div>
  );
}

export default RiskCenter;
