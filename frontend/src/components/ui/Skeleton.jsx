import React from 'react';

/**
 * Loading placeholder. Uses the shared teal / canvas CSS variables and the
 * shimmer defined in index.css (which is disabled under reduced-motion).
 */
export default function Skeleton({ variant = 'card', count = 1, label = 'Loading data' }) {
  const items = Array.from({ length: Math.max(1, count) }, (_, i) => i);

  if (variant === 'page') {
    return (
      <div role="status" aria-live="polite" style={{ display: 'flex', flexDirection: 'column', gap: '20px', padding: '4px 0' }}>
        <span className="sr-only">{label}</span>
        <div className="mg-skeleton" style={{ height: '28px', width: '45%', borderRadius: 'var(--radius-sm)' }} />
        <div className="mg-skeleton" style={{ height: '16px', width: '65%' }} />
        {items.map((i) => (
          <div key={i} className="mg-card" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
            <div className="mg-skeleton" style={{ height: '20px', width: '55%' }} />
            <div className="mg-skeleton" style={{ height: '14px', width: '80%' }} />
            <div className="mg-skeleton" style={{ height: '14px', width: '65%' }} />
          </div>
        ))}
      </div>
    );
  }

  if (variant === 'chart') {
    return (
      <div role="status" aria-live="polite" className="mg-card" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <span className="sr-only">{label}</span>
        <div className="mg-skeleton" style={{ height: '24px', width: '50%' }} />
        <div className="mg-skeleton" style={{ height: '180px', width: '100%', borderRadius: 'var(--radius-md)' }} />
        <div className="mg-skeleton" style={{ height: '14px', width: '70%' }} />
      </div>
    );
  }

  return (
    <div role="status" aria-live="polite" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      <span className="sr-only">{label}</span>
      {items.map((i) => (
        <div key={i} className="mg-card" style={{ padding: '20px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
          <div className="mg-skeleton" style={{ height: '18px', width: `${55 + (i % 3) * 10}%` }} />
          <div className="mg-skeleton" style={{ height: '12px', width: '85%' }} />
          <div className="mg-skeleton" style={{ height: '12px', width: '60%' }} />
        </div>
      ))}
    </div>
  );
}
