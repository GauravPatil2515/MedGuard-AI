import React from 'react';
import { WifiOff, RefreshCw } from 'lucide-react';
import { t } from '../../lib/i18n';

/**
 * Honest empty/error state: no invented scores or demo numbers are shown when
 * a backend response was an offline fallback or a request failed outright.
 */
export default function ErrorState({
  lang = 'en',
  title,
  message,
  detail,
  onRetry,
}) {
  return (
    <div
      role="alert"
      className="mg-card"
      style={{
        padding: '32px 24px',
        textAlign: 'center',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        gap: '10px',
        borderColor: 'var(--mg-warning-border)',
        background: 'var(--mg-warning-soft)',
      }}
    >
      <div style={{
        width: '64px', height: '64px', borderRadius: '50%',
        background: 'var(--mg-card)', color: 'var(--mg-warning)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
      }}>
        <WifiOff size={30} aria-hidden="true" />
      </div>
      <h3 style={{ margin: 0, fontSize: '1.15rem', fontWeight: 800, color: 'var(--mg-warning)' }}>
        {title || t('offlineMessage', lang)}
      </h3>
      <p style={{ margin: 0, maxWidth: '440px', color: 'var(--mg-text-body)', fontSize: '0.92rem', lineHeight: 1.55 }}>
        {message || 'We could not reach the clinical data service. Nothing is being guessed — please retry when a connection is available.'}
      </p>
      {detail && (
        <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--mg-text-muted)' }}>{detail}</p>
      )}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="btn-secondary"
          style={{ marginTop: '8px', padding: '10px 20px', display: 'inline-flex', alignItems: 'center', gap: '8px' }}
        >
          <RefreshCw size={16} />
          <span>{t('retry', lang)}</span>
        </button>
      )}
    </div>
  );
}
