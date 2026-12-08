import React from 'react';
import { FiInfo } from 'react-icons/fi';
import { TONE } from './format';

export function PageHead({ eyebrow, title, subtitle, children }) {
  return (
    <header className="sw-page-head">
      <div>
        {eyebrow && <p className="sw-eyebrow">{eyebrow}</p>}
        <h1 className="sw-title">{title}</h1>
        {subtitle && <p className="sw-subtitle">{subtitle}</p>}
      </div>
      {children && <div className="sw-head-actions">{children}</div>}
    </header>
  );
}

export function Card({ title, sub, action, children, className = '', style, quiet, night, delay = 0 }) {
  return (
    <section
      className={`sw-card ${quiet ? 'sw-card-quiet' : ''} ${night ? 'sw-card-night' : ''} ${className}`}
      style={{ animationDelay: `${delay}ms`, ...style }}
    >
      {(title || action) && (
        <div className="sw-card-head">
          <div>
            {title && <h3 className="sw-card-title">{title}</h3>}
            {sub && <p className="sw-card-sub">{sub}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}

export function Stat({ label, value, unit, foot, hero, info, tone }) {
  return (
    <div className={`sw-stat ${hero ? 'sw-stat-hero' : ''}`}>
      <span className="sw-stat-label">
        {label}
        {info && <span title={info} style={{ display: 'inline-flex', color: 'var(--ink-3)', cursor: 'help' }}><FiInfo size={12} /></span>}
      </span>
      <span className="sw-stat-value" style={tone ? { color: TONE[tone]?.ink } : undefined}>
        {value}{unit && <small>{unit}</small>}
      </span>
      {foot && <span className="sw-stat-foot">{foot}</span>}
    </div>
  );
}

export function Chip({ tone = 'neutral', children, dot = true, title }) {
  const cls = tone === 'neutral' ? '' : tone === 'accent' ? 'sw-chip-accent' : `sw-chip-${tone}`;
  return <span className={`sw-chip ${cls} ${dot ? 'sw-chip-dot' : ''}`} title={title}>{children}</span>;
}

export function Segmented({ value, onChange, options }) {
  return (
    <div className="sw-tabs" role="tablist">
      {options.map(o => (
        <button key={o.value} role="tab" aria-selected={value === o.value}
          className={`sw-tab ${value === o.value ? 'active' : ''}`} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function UnderlineTabs({ value, onChange, options }) {
  return (
    <nav className="sw-underline-tabs" role="tablist">
      {options.map(o => (
        <button key={o.value} role="tab" aria-selected={value === o.value}
          className={`sw-underline-tab ${value === o.value ? 'active' : ''}`} onClick={() => onChange(o.value)}>
          {o.label}
        </button>
      ))}
    </nav>
  );
}

export function Loading({ label = 'Loading' }) {
  return (
    <div className="sw-row" style={{ justifyContent: 'center', padding: '64px 0', color: 'var(--ink-3)' }}>
      <div className="sw-spinner" /> <span>{label}…</span>
    </div>
  );
}

export function Empty({ title, children }) {
  return (
    <div className="sw-empty">
      {title && <h4>{title}</h4>}
      {children}
    </div>
  );
}

export function Meter({ value, max = 1, color = 'var(--series-1)', marker, height = 6 }) {
  const w = Math.max(0, Math.min(1, (value || 0) / max)) * 100;
  return (
    <div style={{ position: 'relative' }}>
      <div className="sw-meter" style={{ height }}><span style={{ width: `${w}%`, background: color }} /></div>
      {marker !== undefined && (
        <span style={{
          position: 'absolute', top: -3, left: `${Math.min(100, (marker / max) * 100)}%`, width: 2, height: height + 6,
          background: 'var(--ink)', borderRadius: 1, transform: 'translateX(-1px)'
        }} />
      )}
    </div>
  );
}

export function LegendItem({ color, label, line }) {
  return (
    <span className="sw-legend-item">
      <span className={line ? 'sw-legend-line' : 'sw-legend-swatch'} style={{ background: color }} />
      {label}
    </span>
  );
}
