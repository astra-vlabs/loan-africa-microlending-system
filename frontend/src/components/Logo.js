import React from 'react';

// Loan Africa mark: the original idea (a globe showing Africa) drawn flat for the no-gradient brief:
// a white Africa and Madagascar on the teal tile, with a faint ring for the globe.
// variant="mark" draws the tile only; variant="full" adds the wordmark. tone="light" for dark grounds.
const AFRICA = 'M141.4,25.7 L145.3,26.2 L149.0,24.8 L155.1,24.5 L155.8,26.2 L154.8,27.5 L156.0,28.1 L159.4,28.8 L162.9,30.7 L163.8,29.0 L166.6,28.6 L168.5,29.5 L172.8,29.9 L175.0,29.8 L175.4,31.1 L176.8,33.6 L179.0,36.9 L181.0,39.8 L181.4,41.2 L182.7,42.8 L183.9,45.4 L186.2,47.6 L187.8,49.5 L189.2,50.8 L191.9,50.1 L195.2,49.3 L195.1,50.8 L195.1,52.3 L194.4,55.5 L192.9,57.7 L190.4,59.8 L188.2,62.5 L186.7,64.2 L184.9,66.3 L184.4,69.3 L184.7,72.8 L185.2,74.9 L185.2,78.1 L183.4,80.1 L180.6,82.1 L179.4,84.2 L178.9,87.2 L176.2,89.1 L175.6,91.6 L174.0,92.9 L171.0,95.5 L168.7,96.7 L165.5,96.9 L163.7,97.4 L162.3,96.9 L161.9,95.3 L160.5,91.7 L159.2,89.8 L158.5,86.1 L157.1,83.2 L155.6,80.3 L155.6,78.9 L156.1,76.5 L157.3,74.9 L156.9,71.7 L155.9,68.6 L155.4,67.2 L152.9,64.7 L152.4,62.5 L152.9,60.9 L153.2,58.8 L152.4,57.7 L151.6,57.1 L149.7,57.3 L148.2,55.7 L146.5,55.1 L144.2,55.4 L141.9,56.6 L139.9,56.5 L135.3,57.2 L133.4,56.2 L131.6,54.5 L130.1,52.8 L128.7,50.3 L127.4,48.7 L127.0,46.3 L128.1,44.9 L128.9,41.8 L128.6,39.8 L130.0,37.3 L131.9,34.8 L133.5,33.2 L135.5,32.2 L136.8,31.1 L137.4,29.1 L139.2,27.7 L140.2,27.3 Z';
const MADAGASCAR = 'M193.4,74.9 L194.0,78.6 L192.8,80.7 L190.5,85.7 L189.1,88.2 L187.3,88.7 L186.6,86.7 L186.6,84.7 L187.9,82.2 L187.9,80.1 L190.2,78.9 L192.0,77.0 Z';

function Logo({ variant = 'mark', size = 32, tone = 'dark', className = '' }) {
  const tile = tone === 'light' ? '#ffffff' : '#016a71';
  const land = tone === 'light' ? '#016a71' : '#ffffff';
  const mark = (
    <svg width={size} height={size} viewBox="113 13 96 96" role="img" aria-label="Loan Africa" className={variant === 'mark' ? className : undefined}>
      <rect x="113" y="13" width="96" height="96" rx="27" fill={tile} />
      <circle cx="161" cy="61" r="41" fill="none" stroke={land} strokeOpacity="0.22" strokeWidth="3" />
      <path d={AFRICA} fill={land} />
      <path d={MADAGASCAR} fill={land} />
    </svg>
  );
  if (variant === 'mark') return mark;
  return (
    <span className={`sw-logo ${className}`} style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
      {mark}
      <span style={{ fontSize: size * 0.62, fontWeight: 500, letterSpacing: '-0.02em', color: tone === 'light' ? '#fff' : 'var(--ink)', whiteSpace: 'nowrap' }}>
        Loan Africa
      </span>
    </span>
  );
}

export default Logo;
