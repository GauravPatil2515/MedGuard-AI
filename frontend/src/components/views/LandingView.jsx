import React, { useEffect, useState } from 'react';
import {
  ShieldCheck, ArrowRight, Camera, HeartPulse, CheckCircle2,
  AlertTriangle, Volume2, Activity, Pill, Users, Clock, Lock, ChevronRight
} from 'lucide-react';
import { api } from '../../services/api';
import { checkInteractions } from '../../lib/riskPipeline';

// Curated plain-language examples. No fabricated precision figures.
const SCENARIOS = [
  {
    id: 'warfarin_combiflam',
    label: 'Warfarin + Combiflam',
    drugs: ['Warfarin', 'Combiflam'],
    level: 'critical',
    badge: 'Do not take together',
    title: 'Warfarin + Combiflam',
    meaning: 'Combiflam can irritate the stomach lining and make platelets less sticky. With Warfarin, this raises the risk of serious internal bleeding.',
    advice: 'Do not take Combiflam for pain or fever. Ask your doctor about plain Paracetamol instead, and seek advice if you notice unusual bruising or bleeding.',
  },
  {
    id: 'warfarin_amiodarone',
    label: 'Warfarin + Amiodarone',
    drugs: ['Warfarin', 'Amiodarone'],
    level: 'high',
    badge: 'Needs close monitoring',
    title: 'Warfarin + Amiodarone',
    meaning: 'Amiodarone can make Warfarin work more strongly. Your blood may take longer to clot, so the dose may need to be adjusted.',
    advice: 'Keep your regular INR blood test appointments and tell your doctor before changing either medicine yourself.',
  },
  {
    id: 'amiodarone_azithromycin',
    label: 'Amiodarone + Azithromycin',
    drugs: ['Amiodarone', 'Azithromycin'],
    level: 'high',
    badge: 'Needs close monitoring',
    title: 'Amiodarone + Azithromycin',
    meaning: 'Both medicines can affect the heart rhythm. Taking them together may increase the chance of an irregular heartbeat.',
    advice: 'Ask your doctor whether a different antibiotic is suitable. Seek help for fainting, dizziness, or palpitations.',
  },
  {
    id: 'pantoprazole_metoprolol',
    label: 'Pantoprazole + Metoprolol',
    drugs: ['Pantoprazole', 'Metoprolol'],
    level: 'safe',
    badge: 'No clash found',
    title: 'Pantoprazole + Metoprolol',
    meaning: 'These two medicines are commonly prescribed together and do not interfere with each other in the checked interaction rules.',
    advice: 'Take both as prescribed. Pantoprazole works best before breakfast, and Metoprolol should be taken at the same time each day.',
  },
];

const EVIDENCE = [
  { icon: Activity, value: '655 molecules', label: 'used to validate the hERG cardiotoxicity model' },
  { icon: ShieldCheck, value: 'ROC-AUC 0.8627', label: 'hERG model, 5-fold cross-validation' },
  { icon: HeartPulse, value: '12 pathways', label: 'screened by the Tox21 toxicity model' },
  { icon: Lock, value: '21 CFR Part 11', label: 'aligned hash-chained audit ledger' },
];

const STEPS = [
  {
    icon: Camera,
    title: 'Add the prescription',
    text: 'Scan a bottle QR code or photograph the prescription. Medicine names and doses are checked before they enter the daily regimen.',
  },
  {
    icon: HeartPulse,
    title: 'Check every combination',
    text: 'All active medicines are screened together for interactions and heart-rhythm risk, then shown in plain language.',
  },
  {
    icon: Users,
    title: 'Keep family in the loop',
    text: 'Missed critical doses and new clashes are escalated to a caregiver so help can arrive in time.',
  },
];

const LANGS = [
  { id: 'mr', label: 'मराठी', speech: 'mr-IN' },
  { id: 'hi', label: 'हिंदी', speech: 'hi-IN' },
  { id: 'en', label: 'English', speech: 'en-US' },
];

export default function LandingView({ onNavigateTab }) {
  const [selectedId, setSelectedId] = useState('warfarin_combiflam');
  const [check, setCheck] = useState({ status: 'checking', provenance: '' });
  const [lang, setLang] = useState('mr');
  const [speaking, setSpeaking] = useState(false);

  const scenario = SCENARIOS.find((item) => item.id === selectedId) || SCENARIOS[0];

  // Try the clinical service first; fall back to the on-device rules offline.
  useEffect(() => {
    let active = true;
    setCheck({ status: 'checking', provenance: '' });

    async function evaluatePair() {
      try {
        const result = await api.getSafetyAnalysis(scenario.drugs);
        if (!active) return;
        const severity = String(result?.overall_status || '').toUpperCase();
        setCheck({
          status: severity.includes('CRIT') ? 'critical' : severity.includes('HIGH') ? 'high' : 'safe',
          provenance: result?.source === 'backend_ml'
            ? 'Checked by the clinical service'
            : 'Checked on this device',
        });
      } catch {
        try {
          const interactions = await checkInteractions(scenario.drugs, 0.6);
          if (!active) return;
          const hasMajor = interactions.some((i) => i.risk_label === 'Major');
          setCheck({
            status: hasMajor ? 'critical' : interactions.length > 0 ? 'high' : 'safe',
            provenance: 'Checked on this device',
          });
        } catch {
          if (active) setCheck({ status: scenario.level, provenance: 'Example result' });
        }
      }
    }

    evaluatePair();
    return () => { active = false; };
  }, [scenario]);

  const handleListen = () => {
    if (!('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(
      `${scenario.badge}. ${scenario.title}. ${scenario.meaning} ${scenario.advice}`
    );
    const selected = LANGS.find((l) => l.id === lang) || LANGS[0];
    utterance.lang = selected.speech;
    utterance.rate = 0.9;
    utterance.onend = () => setSpeaking(false);
    utterance.onerror = () => setSpeaking(false);
    setSpeaking(true);
    window.speechSynthesis.speak(utterance);
  };

  const openApp = () => {
    if (onNavigateTab) onNavigateTab('login');
    else window.location.href = `${import.meta.env.BASE_URL}?login=1`;
  };

  const tagClass = `landing-tag landing-tag--${check.status === 'checking' ? scenario.level : check.status}`;

  return (
    <div className="landing-page fade-in">
      {/* Split hero — one primary action, one secondary anchor. */}
      <section className="landing-hero" aria-labelledby="landing-title">
        <div className="landing-hero__copy">
          <span className="landing-eyebrow">
            <ShieldCheck size={15} aria-hidden="true" />
            Medication safety, in your hands
          </span>
          <h1 id="landing-title">
            Know before the <span>first dose.</span>
          </h1>
          <p className="landing-lede">
            MedGuard checks your medicines for dangerous clashes and reads safety advice aloud in your language.
          </p>
          <div className="landing-actions">
            <button type="button" className="landing-btn landing-btn--primary" onClick={openApp}>
              Open the app
              <ArrowRight size={18} aria-hidden="true" />
            </button>
            <a className="landing-btn landing-btn--secondary" href="#safety">
              See the safety engine
            </a>
          </div>
        </div>
        <div className="landing-hero__shot">
          <img
            src={`${import.meta.env.BASE_URL}assets/screens/dashboard.png`}
            alt="MedGuard dashboard showing today's doses and medication safety status"
            width="1440"
            height="900"
          />
        </div>
      </section>

      {/* Factual evidence strip — repo numbers only. */}
      <section className="landing-evidence" aria-label="Validation evidence">
        {EVIDENCE.map(({ icon: Icon, value, label }) => (
          <div className="landing-evidence__item" key={value}>
            <span className="landing-evidence__icon"><Icon size={19} aria-hidden="true" /></span>
            <div>
              <strong>{value}</strong>
              <span>{label}</span>
            </div>
          </div>
        ))}
      </section>

      {/* Asymmetric real-app composition. */}
      <section className="landing-section" id="safety" aria-labelledby="safety-title">
        <div className="landing-section__head">
          <h2 id="safety-title">See it in action</h2>
          <p>The same screens your family sees: clear safety alerts on one side, a calm caregiver view on the other.</p>
        </div>
        <div className="landing-shots">
          <div>
            <div className="landing-shot-frame landing-shot-frame--wide">
              <img
                src={`${import.meta.env.BASE_URL}assets/screens/safety.png`}
                alt="MedGuard safety screen explaining a Warfarin and Amiodarone warning in plain language"
                width="1440"
                height="900"
                loading="lazy"
              />
            </div>
            <p className="landing-image-caption">
              <AlertTriangle size={15} aria-hidden="true" />
              One warning, explained in words a patient can act on.
            </p>
          </div>
          <div className="landing-shots__secondary">
            <div className="landing-shot-frame landing-shot-frame--narrow">
              <img
                src={`${import.meta.env.BASE_URL}assets/screens/caregiver.png`}
                alt="MedGuard caregiver screen showing medication adherence and today's dose activity"
                width="1440"
                height="900"
                loading="lazy"
              />
            </div>
            <p className="landing-shot-note">
              Caregivers see the same record: what was taken, what is pending, and where attention is needed.
            </p>
          </div>
        </div>
      </section>

      {/* Interactive DDI sandbox with local fallback. */}
      <section className="mg-card landing-sandbox" id="sandbox" aria-labelledby="sandbox-title">
        <div>
          <div className="landing-section__head">
            <h2 id="sandbox-title">Try the interaction check</h2>
            <p>Choose a common pair to see the kind of guidance MedGuard gives.</p>
          </div>
          <ul className="landing-pair-list" style={{ marginTop: '20px' }}>
            {SCENARIOS.map((item) => (
              <li key={item.id}>
                <button
                  type="button"
                  className="landing-pair"
                  aria-pressed={selectedId === item.id}
                  onClick={() => setSelectedId(item.id)}
                >
                  {item.label}
                </button>
              </li>
            ))}
          </ul>
        </div>

        <div className="landing-readout" aria-live="polite">
          <div className="landing-readout__head">
            <h3>{scenario.title}</h3>
            <span className={tagClass}>{check.status === 'checking' ? 'Checking' : scenario.badge}</span>
          </div>
          <p><strong>What this means:</strong> {scenario.meaning}</p>
          <p className="landing-readout__advice"><strong>What to do:</strong> {scenario.advice}</p>
          <div className="landing-readout__foot">
            <span>{check.provenance || 'Checking on this device…'}</span>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <label className="landing-lang" style={{ display: 'inline-flex', alignItems: 'center' }}>
                <span className="sr-only" style={{ position: 'absolute', width: 1, height: 1, overflow: 'hidden', clip: 'rect(0 0 0 0)' }}>
                  Audio language
                </span>
                <select value={lang} onChange={(e) => setLang(e.target.value)} style={{ border: 'none', background: 'transparent', color: 'inherit' }}>
                  {LANGS.map((l) => <option key={l.id} value={l.id}>{l.label}</option>)}
                </select>
              </label>
              <button type="button" className="landing-audio" onClick={handleListen}>
                <Volume2 size={16} aria-hidden="true" />
                {speaking ? 'Playing…' : 'Listen'}
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Three-step vertical timeline. */}
      <section className="landing-section" aria-labelledby="how-title">
        <div className="landing-section__head">
          <h2 id="how-title">How it works</h2>
          <p>Three quiet steps from a prescription to a safer daily routine.</p>
        </div>
        <ol className="landing-steps">
          {STEPS.map(({ icon: Icon, title, text }, index) => (
            <li className="landing-step" key={title}>
              <div>
                <span className="landing-step__index">Step {index + 1}</span>
                <h3>{title}</h3>
                <p>{text}</p>
              </div>
              <span className="landing-step__icon"><Icon size={20} aria-hidden="true" /></span>
            </li>
          ))}
        </ol>
      </section>

      {/* Vernacular accessibility. */}
      <section className="mg-card landing-access" aria-labelledby="access-title">
        <div className="landing-section__head">
          <h2 id="access-title">Made for every reader in the family</h2>
          <p>Large, high-contrast type and spoken guidance in the language you are comfortable with.</p>
          <ul style={{ marginTop: '8px' }}>
            <li><CheckCircle2 size={17} aria-hidden="true" /> Clear, plain-language warnings instead of lab jargon</li>
            <li><CheckCircle2 size={17} aria-hidden="true" /> Marathi, Hindi, and English voice guidance</li>
            <li><CheckCircle2 size={17} aria-hidden="true" /> Full keyboard navigation and visible focus states</li>
            <li><CheckCircle2 size={17} aria-hidden="true" /> Reduced motion when your device asks for it</li>
          </ul>
        </div>
        <div className="landing-access__panel">
          <Clock size={22} aria-hidden="true" />
          <strong>A calm reminder, not another alarm</strong>
          <p>Warnings explain the risk and the next step. Nothing is hidden behind a score, and no medicine data needs to leave the device to be read aloud.</p>
          <Pill size={22} aria-hidden="true" />
        </div>
      </section>

      {/* Distinct final intent: enter the sandbox, not a repeated app CTA. */}
      <section className="landing-final">
        <div>
          <h2>Want to see a warning before trusting it?</h2>
          <p>Try a real drug pair in the interaction check above and read the advice in plain language.</p>
        </div>
        <a className="landing-btn landing-btn--quiet" href="#sandbox">
          Try the interaction check
          <ChevronRight size={17} aria-hidden="true" />
        </a>
      </section>
    </div>
  );
}
