import React from 'react';

// Shared recharts tooltip in the Loan Africa style (.sw-tooltip classes from design-system.css).
//
// Usage:
//   <Tooltip
//     content={<ChartTooltip formatter={(value, name, entry) => money(value)} labelFormatter={(label) => label} />}
//     cursor={{ fill: 'rgba(21, 25, 29, 0.04)' }}
//   />
//
// Props (recharts injects active, payload and label):
//   formatter(value, name, entry, index)  -> the value text, or [value, name] like recharts' own formatter
//   labelFormatter(label, payload)        -> the title text
//   hideLabel                             -> leave out the title row (e.g. for pie charts)

const markColour = (entry) =>
  entry.color || entry.stroke || entry.fill || (entry.payload && entry.payload.fill) || 'var(--ink-3)';

const swatchStyle = (colour) => ({
  display: 'inline-block',
  width: 8,
  height: 8,
  borderRadius: 2,
  marginRight: 8,
  flexShrink: 0,
  background: colour
});

const nameStyle = { display: 'inline-flex', alignItems: 'center', minWidth: 0 };

export default function ChartTooltip({ active, payload, label, formatter, labelFormatter, hideLabel }) {
  if (!active || !payload || payload.length === 0) return null;

  const title = labelFormatter ? labelFormatter(label, payload) : label;
  const showTitle = !hideLabel && title !== undefined && title !== null && title !== '';

  return (
    <div className="sw-tooltip">
      {showTitle && <div className="sw-tooltip-title">{title}</div>}
      {payload.map((entry, index) => {
        let value = entry.value;
        let name = entry.name;
        if (formatter) {
          const result = formatter(entry.value, entry.name, entry, index);
          if (Array.isArray(result)) [value, name] = result;
          else value = result;
        }
        return (
          <div className="sw-tooltip-row" key={`${entry.dataKey || entry.name}-${index}`}>
            <span style={nameStyle}>
              <i style={swatchStyle(markColour(entry))} />
              {name}
            </span>
            <b>{value}</b>
          </div>
        );
      })}
    </div>
  );
}
