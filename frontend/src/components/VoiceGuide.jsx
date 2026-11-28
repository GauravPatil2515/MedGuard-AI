/**
 * VoiceGuide — practical, voice-first dose guidance.
 *
 * - Speaks dose instructions with the Web Speech API in Marathi / Hindi / English.
 * - Optionally listens for a spoken "taken" / "missed" confirmation using
 *   webkitSpeechRecognition where available.
 *
 * Every capability is feature-detected. Unsupported browsers get a plain,
 * readable message plus a visible fallback button — nothing here throws.
 */

import React, { useEffect, useRef, useState } from 'react';
import { Mic, MicOff, Volume2 } from 'lucide-react';
import { t, speechLang } from '../lib/i18n';

const TAKEN_WORDS = [
  'taken', 'took', 'done', ' घेतली', 'घेतली', 'घेतले', 'हो गेली', 'ल्या',
  'ली गई', 'ले ली', 'ली', 'लिया', 'हो गया',
];

const MISSED_WORDS = [
  'missed', 'miss', 'skipped', 'skip', 'not taken', 'did not take',
  'चुकली', 'चुकले', 'सोडली', 'नाही घेतली',
  'छूट गई', 'छोड़', 'नहीं ली', 'नहीं लिया',
];

function normalizeTranscript(value) {
  return String(value || '')
    .toLowerCase()
    .replace(/[.,!?;:'"()\-_/\\]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function matchStatus(transcript) {
  const text = ` ${normalizeTranscript(transcript)} `;
  // Check "missed" first: "not taken" contains the word "taken".
  if (MISSED_WORDS.some((word) => text.includes(` ${word.trim()} `) || text.includes(word))) return 'MISSED';
  if (TAKEN_WORDS.some((word) => text.includes(` ${word.trim()} `) || text.includes(word))) return 'TAKEN';
  return null;
}

export default function VoiceGuide({
  lang = 'mr',
  text = '',
  mode = 'speak',
  onResult,
  compact = false,
}) {
  const [speaking, setSpeaking] = useState(false);
  const [listening, setListening] = useState(false);
  const [notice, setNotice] = useState('');
  const utteranceRef = useRef(null);
  const recognitionRef = useRef(null);

  // Always clean up speech / microphone resources when the card unmounts.
  useEffect(() => () => {
    try {
      if (utteranceRef.current && 'speechSynthesis' in window) window.speechSynthesis.cancel();
    } catch { /* ignore */ }
    try {
      if (recognitionRef.current) recognitionRef.current.stop();
    } catch { /* ignore */ }
  }, []);

  const handleSpeak = () => {
    setNotice('');
    if (!text) return;
    try {
      if (typeof window === 'undefined' || !('speechSynthesis' in window) || !window.SpeechSynthesisUtterance) {
        setNotice(t('speechUnsupported', lang));
        return;
      }
      const utterance = new window.SpeechSynthesisUtterance(text);
      utterance.lang = speechLang(lang);
      utterance.rate = 0.9;
      utterance.onend = () => setSpeaking(false);
      utterance.onerror = () => setSpeaking(false);
      utteranceRef.current = utterance;
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utterance);
      setSpeaking(true);
    } catch {
      setSpeaking(false);
      setNotice(t('speechUnsupported', lang));
    }
  };

  const handleListen = () => {
    setNotice('');
    try {
      const SpeechRecognition = typeof window !== 'undefined'
        ? (window.SpeechRecognition || window.webkitSpeechRecognition)
        : null;
      if (!SpeechRecognition) {
        setNotice(t('voiceUnsupported', lang));
        return;
      }

      const recognition = new SpeechRecognition();
      recognition.lang = speechLang(lang);
      recognition.continuous = false;
      recognition.interimResults = false;
      recognition.maxAlternatives = 3;

      recognition.onresult = (event) => {
        let transcript = '';
        try {
          for (let i = event.resultIndex; i < event.results.length; i += 1) {
            transcript += ` ${event.results[i][0]?.transcript || ''}`;
          }
        } catch { /* ignore malformed result payloads */ }

        const status = matchStatus(transcript);
        if (status) {
          setNotice(t(status === 'TAKEN' ? 'heardTaken' : 'heardMissed', lang));
          if (typeof onResult === 'function') onResult(status, transcript.trim());
        } else {
          setNotice(t('notUnderstood', lang));
        }
      };
      recognition.onerror = (event) => {
        setListening(false);
        setNotice(t(event?.error === 'not-allowed' ? 'voiceUnsupported' : 'notUnderstood', lang));
      };
      recognition.onend = () => setListening(false);

      recognitionRef.current = recognition;
      recognition.start();
      setListening(true);
    } catch {
      setListening(false);
      setNotice(t('voiceUnsupported', lang));
    }
  };

  const handleStop = () => {
    try {
      if (recognitionRef.current) recognitionRef.current.stop();
    } catch { /* ignore */ }
    setListening(false);
  };

  const handleFallback = (status) => {
    setNotice('');
    if (typeof onResult === 'function') onResult(status, 'fallback button');
  };

  const buttonStyle = {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '6px',
    minHeight: compact ? '44px' : '48px',
    padding: compact ? '8px 12px' : '10px 16px',
    fontSize: compact ? '0.8rem' : '0.86rem',
    fontWeight: 700,
    borderRadius: 'var(--radius-full)',
    cursor: 'pointer',
    whiteSpace: 'nowrap',
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-start', gap: '6px' }}>
      <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
        {mode === 'speak' ? (
          <button
            type="button"
            onClick={handleSpeak}
            className="btn-secondary"
            style={buttonStyle}
            aria-label={t('speakInstructions', lang)}
            disabled={speaking}
          >
            <Volume2 size={16} className={speaking ? 'animate-pulse' : ''} />
            <span>{speaking ? t('speaking', lang) : t('speakInstructions', lang)}</span>
          </button>
        ) : (
          <>
            <button
              type="button"
              onClick={listening ? handleStop : handleListen}
              className="btn-primary"
              style={{ ...buttonStyle, background: listening ? 'var(--mg-danger)' : undefined }}
              aria-label={t('sayTaken', lang)}
              aria-pressed={listening}
              disabled={!onResult}
            >
              {listening ? <MicOff size={16} /> : <Mic size={16} />}
              <span>{listening ? t('listening', lang) : t('sayTaken', lang)}</span>
            </button>
            {/* Always visible: voice is an enhancement, never the only path. */}
            <button
              type="button"
              onClick={() => handleFallback('TAKEN')}
              className="btn-secondary"
              style={buttonStyle}
              aria-label={t('markTaken', lang)}
              disabled={!onResult}
            >
              <span>{t('markTaken', lang)}</span>
            </button>
          </>
        )}
      </div>
      {notice && (
        <p role="status" style={{ fontSize: '0.78rem', color: 'var(--mg-text-muted)', margin: 0, lineHeight: 1.4 }}>
          {notice}
        </p>
      )}
    </div>
  );
}
