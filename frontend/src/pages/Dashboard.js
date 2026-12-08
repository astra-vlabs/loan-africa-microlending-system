import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, PieChart, Pie, Cell, ReferenceLine, AreaChart, Area
} from 'recharts';
import { FiArrowRight, FiZap, FiShield, FiActivity, FiCpu, FiAlertTriangle, FiCalendar } from 'react-icons/fi';
import { analyticsAPI, aiAPI } from '../api';
import { useAuth } from '../auth/AuthContext';
import ChartTooltip from '../components/ChartTooltip';
import { Card, Stat, Chip, Loading, LegendItem } from '../components/ai/ui';
import { SERIES, GRID, TICK, TONE, ROUTES, money, pct, num, errorText } from '../components/ai/format';
import '../styles/Dashboard.css';

const greeting = () => {
  const h = new Date().getHours();
  return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
};

const parTone = (r) => (r <= 0.05 ? 'good' : r <= 0.1 ? 'warning' : 'critical');
const ROUTE_ORDER = ['AUTO_APPROVE', 'REFER', 'REFER_FRAUD', 'DECLINE_RECOMMENDED', 'BLOCK_AML'];

function Dashboard() {
  const { user } = useAuth();
  const [stats, setStats] = useState(null);
  const [ai, setAi] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([analyticsAPI.getDashboardStats(), aiAPI.insights()])
      .then(([s, i]) => { setStats(s.data); setAi(i.data); })
      .catch(err => setError(errorText(err, 'Could not load the overview')));
  }, []);

  if (error) return <div className="sw-callout sw-callout-critical">{error}</div>;
  if (!stats || !ai) return <Loading label="Preparing your overview" />;

  const p = stats.portfolio;
  const m = stats.this_month;
  const apps = ai.applications;
  const risk = ai.risk;
  const first = (user?.full_name || '').split(' ')[0];
  const today = new Date().toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long' });

  const routeData = ROUTE_ORDER.filter(r => apps.routes[r]).map(r => ({ route: r, name: ROUTES[r].short, value: apps.routes[r] }));
  const routeColour = { AUTO_APPROVE: SERIES[0], REFER: SERIES[1], REFER_FRAUD: SERIES[2], DECLINE_RECOMMENDED: SERIES[3], BLOCK_AML: SERIES[4] };
  const monthly = apps.monthly.map(x => ({ ...x, other: x.applications - x.auto_approved }));
  const hist = apps.hist.map(h => ({ ...h, label: `${h.from}` }));
  const trend = (stats.trend || []).map(t => ({ ...t, month: t.month.split(' ')[0] }));

  const story = [
    `${money(p.outstanding)} outstanding across ${num(stats.loans.active)} open loans`,
    `PAR30 at ${pct(risk.par30)}`,
    apps.scored ? `${pct(apps.stp_rate, 0)} of ${num(apps.scored)} applications cleared straight-through` : null
  ].filter(Boolean).join(' · ');

  return (
    <div className="db2">
      <header className="sw-page-head">
        <div>
          <p className="sw-eyebrow">{today}</p>
          <h1 className="sw-title">{greeting()}, {first}.</h1>
          <p className="sw-subtitle">{story}.</p>
        </div>
        <div className="sw-head-actions">
          <Link to="/risk" className="sw-btn sw-btn-secondary"><FiShield size={15} /> Risk &amp; fairness</Link>
          <Link to="/loans" className="sw-btn sw-btn-primary">New application <FiArrowRight size={15} /></Link>
        </div>
      </header>

      <div className="sw-grid sw-grid-12">
        <Card night className="span-5 db2-hero" delay={0}>
          <p className="db2-hero-label">Portfolio outstanding</p>
          <p className="db2-hero-value">{money(p.outstanding, 'USD', 0)}</p>
          <div className="db2-hero-spark">
            <ResponsiveContainer width="100%" height={84}>
              <AreaChart data={trend} margin={{ top: 4, right: 0, left: 0, bottom: 0 }}>
                <Area type="monotone" dataKey="collected" stroke="#4e99a3" strokeWidth={2} fill="#4e99a3" fillOpacity={0.14} />
                <Tooltip content={<ChartTooltip formatter={v => money(v)} />} />
              </AreaChart>
            </ResponsiveContainer>
            <span className="db2-hero-spark-label">Collections, last 6 months</span>
          </div>
          <div className="db2-hero-row">
            <div><span>Active loans</span><b>{num(stats.loans.active)}</b></div>
            <div><span>Collected this month</span><b>{money(m.collected_amount)}</b></div>
            <div><span>Collection rate</span><b>{m.collection_rate == null ? '—' : `${m.collection_rate.toFixed(0)}%`}</b></div>
          </div>
        </Card>

        <div className="span-7 db2-kpis">
          <Card delay={60}>
            <Stat label="Portfolio at risk (30+ days)" value={pct(risk.par30)}
              foot={<Chip tone={parTone(risk.par30)}>{risk.par30 <= 0.05 ? 'Healthy' : risk.par30 <= 0.1 ? 'Watch' : 'At risk'}</Chip>}
              info="Outstanding balance of loans more than 30 days overdue, as a share of the book" />
          </Card>
          <Card delay={100}>
            <Stat label="Expected credit loss" value={money(risk.ecl)}
              foot={<span>{pct(risk.coverage)} coverage · PD × LGD × EAD</span>}
              info="IFRS 9-style ECL from the AI probability of default, loss given default and exposure" />
          </Card>
          <Card delay={140}>
            <Stat label="Straight-through approvals" value={pct(apps.stp_rate, 0)}
              foot={<span><FiZap size={12} /> {num(apps.routes.AUTO_APPROVE || 0)} of {num(apps.scored)} applications</span>}
              info="Low-risk applications approved instantly by the STP engine with every control passing" />
          </Card>
          <Card delay={180}>
            <Stat label="Fairness (four-fifths rule)" value={ai.fairness.min_dir == null ? '—' : ai.fairness.min_dir.toFixed(2)}
              foot={ai.fairness.passes == null ? <span>Not enough decisions yet</span>
                : <Chip tone={ai.fairness.passes ? 'good' : 'critical'}>{ai.fairness.passes ? 'Passes 0.80' : 'Below 0.80'}</Chip>}
              info="Lowest disparate impact ratio across gender, area and age group for AI recommendations" />
          </Card>
        </div>

        <Card className="span-8" title="Applications and AI decisions" sub="Monthly applications scored by the AI-Credit engine" delay={220}
          action={<div className="sw-legend"><LegendItem color={SERIES[0]} label="Straight-through" /><LegendItem color={SERIES[1]} label="Human review" /></div>}>
          <ResponsiveContainer width="100%" height={330}>
            <BarChart data={monthly} margin={{ top: 8, right: 4, left: -18, bottom: 0 }} barCategoryGap="32%">
              <CartesianGrid vertical={false} stroke={GRID} />
              <XAxis dataKey="month" tick={TICK} tickLine={false} axisLine={false} />
              <YAxis tick={TICK} tickLine={false} axisLine={false} allowDecimals={false} />
              <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={v => num(v)} />} />
              <Bar dataKey="auto_approved" name="Straight-through" stackId="a" fill={SERIES[0]} stroke="#fff" strokeWidth={1} />
              <Bar dataKey="other" name="Human review" stackId="a" fill={SERIES[1]} radius={[4, 4, 0, 0]} stroke="#fff" strokeWidth={1} />
            </BarChart>
          </ResponsiveContainer>
        </Card>

        <Card className="span-4" title="Decision routes" sub="Where the STP engine sent each application" delay={260}>
          <div className="db2-donut">
            <ResponsiveContainer width="100%" height={180}>
              <PieChart>
                <Pie data={routeData} dataKey="value" nameKey="name" innerRadius={58} outerRadius={84} paddingAngle={1} stroke="#fff" strokeWidth={2}>
                  {routeData.map(r => <Cell key={r.route} fill={routeColour[r.route]} />)}
                </Pie>
                <Tooltip content={<ChartTooltip hideLabel formatter={v => `${num(v)} applications`} />} />
              </PieChart>
            </ResponsiveContainer>
            <div className="db2-donut-center"><b>{num(apps.scored)}</b><span>scored</span></div>
          </div>
          <div className="db2-route-list">
            {routeData.map(r => (
              <div key={r.route} className="db2-route-row">
                <LegendItem color={routeColour[r.route]} label={r.name} />
                <b>{num(r.value)}</b>
              </div>
            ))}
          </div>
        </Card>

        <Card className="span-6" title="AI-Credit score distribution" sub="Applications by score; lines mark the approval cut-off and the STP threshold" delay={300}>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={hist} margin={{ top: 16, right: 8, left: -18, bottom: 0 }} barCategoryGap="12%">
              <CartesianGrid vertical={false} stroke={GRID} />
              <XAxis dataKey="label" tick={TICK} tickLine={false} axisLine={false} />
              <YAxis tick={TICK} tickLine={false} axisLine={false} allowDecimals={false} />
              <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }}
                content={<ChartTooltip labelFormatter={l => `Score ${l}–${Number(l) + 49}`} formatter={v => `${num(v)} applications`} />} />
              <Bar dataKey="count" name="Applications" fill={SERIES[0]} radius={[4, 4, 0, 0]} />
              <ReferenceLine x={`${Math.floor(ai.policy.approval_cutoff / 50) * 50}`} stroke="#15191d" strokeDasharray="3 3"
                label={{ value: `Cut-off ${ai.policy.approval_cutoff}`, position: 'top', fill: '#4a545c', fontSize: 11 }} />
              <ReferenceLine x={`${Math.floor(ai.policy.auto_approve_min_score / 50) * 50}`} stroke="#016a71"
                label={{ value: `STP ${ai.policy.auto_approve_min_score}`, position: 'top', fill: '#016a71', fontSize: 11 }} />
            </BarChart>
          </ResponsiveContainer>
        </Card>

        <Card className="span-6" title="Disbursed and collected" sub="Last six months, USD"
          action={<div className="sw-legend"><LegendItem color={SERIES[0]} label="Disbursed" /><LegendItem color={SERIES[1]} label="Collected" /></div>} delay={340}>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={trend} margin={{ top: 16, right: 4, left: -8, bottom: 0 }} barGap={2} barCategoryGap="28%">
              <CartesianGrid vertical={false} stroke={GRID} />
              <XAxis dataKey="month" tick={TICK} tickLine={false} axisLine={false} />
              <YAxis tick={TICK} tickLine={false} axisLine={false} tickFormatter={v => money(v)} />
              <Tooltip cursor={{ fill: 'rgba(21,25,29,0.04)' }} content={<ChartTooltip formatter={v => money(v, 'USD', 2)} />} />
              <Bar dataKey="disbursed" name="Disbursed" fill={SERIES[0]} radius={[4, 4, 0, 0]} />
              <Bar dataKey="collected" name="Collected" fill={SERIES[1]} radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Card>

        <Card className="span-5" title="Latest AI decisions" sub="Score, route and outcome as applications arrive"
          action={<Link to="/loans" className="sw-btn sw-btn-ghost sw-btn-sm">All loans <FiArrowRight size={13} /></Link>} delay={380}>
          <div className="ai-decision-feed">
            {ai.recent.length === 0 && <p className="sw-muted">No applications scored yet.</p>}
            {ai.recent.map(r => {
              const route = ROUTES[r.route] || { short: r.route, tone: 'neutral' };
              return (
                <div key={r.loan_id} className="ai-feed-row">
                  <span className="ai-feed-score" style={{ color: TONE[r.tone]?.ink }}>{r.score}</span>
                  <div className="ai-feed-main">
                    <b>{r.customer}</b>
                    <small>{money(r.amount, r.currency)} · {r.loan_id} · {r.status}</small>
                  </div>
                  <Chip tone={route.tone}>{route.short}</Chip>
                </div>
              );
            })}
          </div>
        </Card>

        <Card className="span-4" title="Due in the next 7 days" sub={`${stats.upcoming.length} instalments`} delay={420}>
          {stats.upcoming.length === 0 ? <p className="sw-muted">Nothing due this week.</p> : (
            <div className="db2-list">
              {stats.upcoming.slice(0, 6).map(u => (
                <div key={`${u.loan_id}-${u.instalment}`} className="db2-list-row">
                  <span className="db2-date"><FiCalendar size={12} /> {new Date(u.due_date).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })}</span>
                  <span className="sw-ellipsis">{u.customer_name}</span>
                  <b>{money(u.amount, 'USD', 2)}</b>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="span-3" title="Most overdue" delay={460}>
          {stats.top_arrears.length === 0 ? <p className="sw-muted">No loans in arrears.</p> : (
            <div className="db2-list">
              {stats.top_arrears.map(a => (
                <div key={a.loan_id} className="db2-list-row compact">
                  <span className="sw-ellipsis">{a.customer_name}</span>
                  <Chip tone={a.days_in_arrears > 30 ? 'critical' : 'warning'} dot={false}>{a.days_in_arrears}d</Chip>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="span-12 db2-model" quiet delay={500}>
          <div className="db2-model-row">
            <div className="sw-row" style={{ gap: 12 }}>
              <span className="ai-panel-icon"><FiCpu size={16} /></span>
              <div>
                <p className="sw-card-title">AI-Credit model health</p>
                <p className="sw-card-sub">{ai.model.version} · trained {ai.model.trained_at ? new Date(ai.model.trained_at).toLocaleString() : 'not yet'}</p>
              </div>
            </div>
            <div className="db2-model-stats">
              <div><span>ROC-AUC</span><b>{ai.model.auc?.toFixed(3) ?? '—'}</b></div>
              <div><span>Gini</span><b>{ai.model.gini?.toFixed(3) ?? '—'}</b></div>
              <div><span>KS</span><b>{ai.model.ks?.toFixed(3) ?? '—'}</b></div>
              <div><span>Drift (PSI)</span><b>{ai.model.psi == null ? '—' : ai.model.psi.toFixed(3)}</b></div>
              <div><span>Fraud flags</span><b>{num(apps.fraud_flags)}</b></div>
              <div><span>Alt-data coverage</span><b>{ai.alt_data.customers ? pct(ai.alt_data.with_telemetry / ai.alt_data.customers, 0) : '—'}</b></div>
            </div>
            <Link to="/ai-lab" className="sw-btn sw-btn-dark sw-btn-sm"><FiActivity size={14} /> Open AI Lab</Link>
          </div>
          {ai.model.psi != null && ai.model.psi > 0.25 && (
            <div className="sw-callout sw-callout-warning" style={{ marginTop: 12 }}>
              <FiAlertTriangle size={14} /> Applicant population has shifted (PSI {ai.model.psi.toFixed(2)} &gt; 0.25). Consider retraining the model.
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}

export default Dashboard;
