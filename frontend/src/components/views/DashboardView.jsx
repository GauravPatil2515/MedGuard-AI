import React, { useState, useEffect, useCallback } from 'react';
import { AlertTriangle, ArrowRight, ShieldCheck, Bell, RefreshCw, QrCode, Volume2, Users } from 'lucide-react';
import PageHeader from '../ui/PageHeader';
import Section from '../ui/Section';
import MedicationCard from '../ui/MedicationCard';
import StatusBadge from '../ui/StatusBadge';
import Skeleton from '../ui/Skeleton';
import ErrorState from '../ui/ErrorState';
import VoiceGuide from '../VoiceGuide';
import { api } from '../../services/api';
import { useAuth } from '../../context/AuthContext';
import { hasRemoteBackend } from '../../lib/api';
import { t } from '../../lib/i18n';

// Only used when the app is explicitly running in on-device edge / demo mode.
const DEMO_DOSES = [
  {
    id: 'sched_metformin_am',
    schedule_id: 'sched_metformin',
    drug_name: 'Metformin 500mg',
    dosage: '500mg',
    scheduled_time: '08:00 AM',
    meal_timing: 'WITH_MEALS',
    status: 'TAKEN',
    criticality: 'HIGH',
  },
  {
    id: 'sched_aspirin_am',
    schedule_id: 'sched_aspirin',
    drug_name: 'Aspirin 75mg',
    dosage: '75mg',
    scheduled_time: '08:00 AM',
    meal_timing: 'AFTER_BREAKFAST',
    status: 'TAKEN',
    criticality: 'HIGH',
  },
  {
    id: 'sched_warfarin_pm',
    schedule_id: 'sched_warfarin',
    drug_name: 'Warfarin 5mg',
    dosage: '5mg',
    scheduled_time: '08:00 PM',
    meal_timing: 'AFTER_FOOD',
    status: 'SCHEDULED',
    criticality: 'HIGH',
  },
  {
    id: 'sched_atorvastatin_pm',
    schedule_id: 'sched_atorvastatin',
    drug_name: 'Atorvastatin 40mg',
    dosage: '40mg',
    scheduled_time: '10:00 PM',
    meal_timing: 'BEFORE_BED',
    status: 'SCHEDULED',
    criticality: 'MEDIUM',
  },
];

export default function DashboardView({
  patientData,
  patientRecord,
  onNavigateTab,
  onDoseAction,
  selectedLang = 'mr',
  onEmergencyCall
}) {
  const { user } = useAuth();
  const [doses, setDoses] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [riskEvents, setRiskEvents] = useState([]);
  const [adherence, setAdherence] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [offline, setOffline] = useState(false);
  const [showOfflineData, setShowOfflineData] = useState(false);

  const patientId = user?.patient_id || user?.id || user?.sub || 'patient_mrs_kulkarni_01';
  // Demo / on-device mode is explicitly opted into via ?demo=1, mg_demo_mode
  // or a static-host deployment. Only then are demo fallbacks acceptable.
  const edgeMode = !hasRemoteBackend();

  // Shared on-device record is the source of truth for doses and safety flags.
  const mapRecordDoses = (record) => (record?.todayDoses || []).map((d) => ({
    id: d.id,
    schedule_id: d.treatmentId || d.id,
    drug_name: d.drugName,
    dosage: d.dosage,
    scheduled_time: d.scheduledTime,
    meal_timing: d.timing,
    status: d.status,
    criticality: d.criticality || 'MEDIUM',
  }));

  // Fetch all dashboard data. Failures are recorded, never disguised as data.
  const fetchDashboardData = useCallback(async () => {
    let failed = false;
    try {
      setError(null);
      const [dosesRes, medicinesRes, riskRes, adherenceRes] = await Promise.all([
        api.getTodaysSchedule(patientId).catch(() => { failed = true; return []; }),
        api.getMedicines().catch(() => { failed = true; return { medicines: [] }; }),
        api.getRiskFlags(patientId).catch(() => { failed = true; return { flags: [], count: 0 }; }),
        api.getAdherence(patientId, 30).catch(() => { failed = true; return null; }),
      ]);

      const responses = [medicinesRes, riskRes, adherenceRes];
      const isOffline = failed || responses.some((r) => r && r.source === 'offline_fallback');
      setOffline(isOffline);

      const resolvedDoses = (dosesRes && dosesRes.length > 0)
        ? dosesRes
        : (isOffline && edgeMode ? DEMO_DOSES : []);

      setDoses(patientRecord ? mapRecordDoses(patientRecord) : resolvedDoses);
      setMedicines(medicinesRes?.medicines || []);
      setRiskEvents(patientRecord ? (patientRecord.riskEvents || []) : (riskRes?.flags || []));
      setAdherence(adherenceRes);
    } catch (err) {
      console.error('Dashboard fetch error:', err);
      setOffline(true);
      setError('Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  }, [patientId, patientRecord, edgeMode]);

  // Initial load
  useEffect(() => {
    fetchDashboardData();
  }, [fetchDashboardData]);

  // React immediately to dose logs / risk acknowledgements made in other views
  useEffect(() => {
    if (!patientRecord) return;
    setDoses(mapRecordDoses(patientRecord));
    setRiskEvents(patientRecord.riskEvents || []);
  }, [patientRecord]);

  const handleRefresh = () => {
    setShowOfflineData(false);
    fetchDashboardData();
  };

  // Computed values from real data
  const pendingDoses = doses.filter(d => d.status === 'PENDING' || d.status === 'SCHEDULED');
  const takenDoses = doses.filter(d => d.status === 'TAKEN');
  const takenCount = takenDoses.length;
  const adherenceRate = doses.length > 0 ? Math.round((takenCount / doses.length) * 100) : 100;
  const unresolvedRisks = riskEvents.filter(r => r.status === 'unresolved');
  const acknowledgedRisks = riskEvents.filter(r => r.status === 'acknowledged');
  const regimenCount = patientRecord?.treatments?.length || medicines.length || 0;
  const missedCount = doses.filter(d => d.status === 'MISSED').length;
  const adherenceTotals = (patientRecord?.adherenceSummary || []).reduce(
    (acc, a) => ({ taken: acc.taken + (a.dosesTaken || 0), total: acc.total + (a.totalScheduled || 0) }),
    { taken: 0, total: 0 }
  );
  const overviewTaken = adherenceTotals.total > 0 ? adherenceTotals.taken : adherence?.taken;
  const overviewTotal = adherenceTotals.total > 0 ? adherenceTotals.total : adherence?.total_doses;
  const overviewRate = adherenceTotals.total > 0
    ? Math.round((adherenceTotals.taken / adherenceTotals.total) * 100)
    : adherence?.adherence_rate;
  // The next clinically critical pending dose is the one worth voice-confirming.
  const dominantDose = pendingDoses.find(d => d.criticality === 'HIGH') || pendingDoses[0];

  const getBottleInfo = (drugName) => {
    const med = medicines.find(m => m.name === drugName || m.brand_name === drugName);
    if (med) {
      return { remaining: med.remaining ?? 30, total: 30 };
    }
    const doseHistory = doses.filter(d => d.drug_name === drugName || d.drugName === drugName);
    const taken = doseHistory.filter(d => d.status === 'TAKEN').length;
    return { remaining: 30 - taken, total: 30 };
  };

  const logDose = async (dose, status) => {
    const drugName = dose.drug_name || dose.drugName;
    if (onDoseAction) {
      // Use the shared store so the header alert count and Safety view update live.
      const matchingDose = (patientRecord?.todayDoses || []).find(
        (d) => d.id === dose.id || d.drugName === drugName
      );
      await onDoseAction(matchingDose?.id || dose.id, status);
    } else {
      await api.logDose({
        patient_id: patientId,
        drug_name: drugName,
        dosage: dose.dosage,
        status,
        criticality: dose.criticality || 'MEDIUM',
        verification_type: 'ONE_CLICK',
      });
    }
    fetchDashboardData();
  };

  const handleTakeDoseClick = async (dose) => {
    try {
      await logDose(dose, 'TAKEN');
    } catch (err) {
      console.error('Failed to log dose:', err);
      setError('Failed to record dose');
    }
  };

  // Spoken confirmation maps straight onto the same dose action handler.
  const handleVoiceDoseAction = async (dose, status) => {
    try {
      await logDose(dose, status);
    } catch (err) {
      console.error('Voice dose action error:', err);
      setError('Failed to record dose');
    }
  };

  const getTimeBadge = (scheduledTime) => {
    const raw = String(scheduledTime || '');
    const isPm = /pm/i.test(raw);
    const isAm = /am/i.test(raw);
    const timePart = raw.includes('T') ? raw.split('T')[1] : raw;
    let hour = parseInt(timePart?.split(':')[0] || '8', 10);
    if (isPm && hour < 12) hour += 12;
    if (isAm && hour === 12) hour = 0;
    if (hour < 12) return 'Morning Dose';
    if (hour < 17) return 'Afternoon Dose';
    return 'Evening Dose';
  };

  const getFoodInstruction = (mealTiming) => {
    const t0 = String(mealTiming || '').toLowerCase();
    if (t0.includes('breakfast')) return 'Take with breakfast';
    if (t0.includes('dinner') || t0.includes('evening')) return 'Take with dinner';
    if (t0.includes('lunch') || t0.includes('afternoon')) return 'Take with lunch';
    if (t0.includes('before')) return 'Take before meal';
    return 'Take with food';
  };

  const buildInstructions = (dose) => {
    const name = dose.drug_name || dose.drugName || '';
    const rawTime = String(dose.scheduled_time || dose.scheduledTime || '');
    const time = rawTime.includes('T') ? rawTime.split('T')[1]?.slice(0, 5) : rawTime;
    const food = getFoodInstruction(dose.meal_timing || dose.mealTiming);
    return [
      t('instructionPrefix', selectedLang), name, dose.dosage,
      t('instructionTime', selectedLang), time,
      t('instructionFood', selectedLang), food,
      dose.criticality === 'HIGH' ? t('criticalReminder', selectedLang) : '',
    ].filter(Boolean).join(' ');
  };

  const offlineBadge = (
    <span style={{
      fontSize: '0.7rem', fontWeight: 800, letterSpacing: '0.04em',
      color: 'var(--mg-warning)', background: 'var(--mg-warning-soft)',
      border: '1px solid var(--mg-warning-border)',
      padding: '4px 10px', borderRadius: 'var(--radius-full)',
    }}>
      {t('offlineBadge', selectedLang)}
    </span>
  );

  // Loading gets a skeleton; offline-without-opt-in gets an explicit error,
  // never silently presented hardcoded doses.
  if (loading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <Skeleton variant="page" count={3} label="Loading today's medications" />
      </div>
    );
  }

  if (offline && !edgeMode && !showOfflineData) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <PageHeader title={t('home', selectedLang)} subtitle="On-device view" />
        <ErrorState
          lang={selectedLang}
          onRetry={handleRefresh}
          detail="The schedule, risk flags and adherence summary could not be verified."
        />
        {patientRecord && (
          <button
            type="button"
            className="btn-secondary"
            onClick={() => setShowOfflineData(true)}
            style={{ alignSelf: 'center', padding: '10px 20px', display: 'inline-flex', alignItems: 'center', gap: '8px' }}
          >
            <Bell size={16} />
            <span>Continue with on-device record</span>
          </button>
        )}
      </div>
    );
  }

  if (error) {
    return (
      <div className="mg-card" style={{ padding: '32px', textAlign: 'center' }}>
        <AlertTriangle size={48} style={{ color: 'var(--mg-danger)', marginBottom: '12px' }} />
        <h3 style={{ margin: '0 0 8px 0', fontSize: '1.1rem', color: 'var(--mg-text-main)' }}>
          Failed to Load Data
        </h3>
        <p style={{ color: 'var(--mg-text-muted)', marginBottom: '16px' }}>{error}</p>
        <button onClick={handleRefresh} className="btn-primary">
          <RefreshCw size={18} />
          <span>{t('retry', selectedLang)}</span>
        </button>
      </div>
    );
  }

  return (
    <div className="fade-in" style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>

      {/* Modern Emerald Hero Card (Subtle clinical summary) */}
      <div className="mg-hero-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '12px' }}>
              <span className="mg-glass-pill">
                <ShieldCheck size={14} /> {adherenceRate}% {t('taken', selectedLang)}
              </span>
              <span className="mg-glass-pill">
                {pendingDoses.length} {pendingDoses.length === 1 ? 'dose due' : 'doses due'}
              </span>
              {unresolvedRisks.length > 0 && (
                <span className="mg-glass-pill" style={{ background: 'rgba(220, 38, 38, 0.35)' }}>
                  <AlertTriangle size={13} /> {unresolvedRisks.length} Safety Alert
                </span>
              )}
            </div>
            <div style={{ fontSize: '0.84rem', opacity: 0.85, fontWeight: 600 }}>
              SAFE CAP⁺ Daily Protection
            </div>
            <h1 style={{ margin: '4px 0 6px', fontSize: '1.7rem', fontWeight: 800, letterSpacing: '-0.025em', color: '#ffffff' }}>
              {patientData?.patient_name || user?.full_name || 'Mrs. Sumitra Kulkarni'}
            </h1>
            <p style={{ margin: 0, fontSize: '0.88rem', opacity: 0.9, maxWidth: '520px' }}>
              Your prescriptions are checked for drug clashes, cardiac safety, and spoken in your language.
            </p>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', alignItems: 'flex-end' }}>
            <button
              type="button"
              onClick={() => onNavigateTab && onNavigateTab('scanner')}
              style={{
                background: '#ffffff', color: 'var(--mg-primary)', border: 'none',
                borderRadius: '999px', padding: '10px 18px', fontWeight: 700,
                fontSize: '0.85rem', cursor: 'pointer', display: 'inline-flex',
                alignItems: 'center', gap: '7px', boxShadow: '0 6px 16px rgba(0,0,0,0.12)'
              }}
            >
              <span>{t('scan', selectedLang)}</span>
              <ArrowRight size={15} />
            </button>
            <button
              type="button"
              onClick={() => onNavigateTab && onNavigateTab('safety')}
              style={{
                background: 'rgba(255,255,255,0.18)', color: '#ffffff', border: 'none',
                borderRadius: '999px', padding: '8px 16px', fontWeight: 600,
                fontSize: '0.82rem', cursor: 'pointer'
              }}
            >
              Safety Check
            </button>
          </div>
        </div>
      </div>

      {/* Subtle 4-Step Care Strip */}
      <div className="mg-quick-strip">
        {[
          { step: 'Scan Cap', desc: 'Verify prescription', tab: 'scanner', icon: QrCode },
          { step: 'Safety Check', desc: 'Clashes & heart risk', tab: 'safety', icon: ShieldCheck },
          { step: 'Care Guide', desc: 'Ask in plain words', tab: 'copilot', icon: Volume2 },
          { step: 'Family Loop', desc: 'Caregiver updates', tab: 'caregiver', icon: Users },
        ].map(({ step, desc, tab, icon: Icon }) => (
          <button
            key={tab}
            type="button"
            onClick={() => onNavigateTab && onNavigateTab(tab)}
            className="mg-card"
            style={{
              padding: '12px 14px',
              textAlign: 'left',
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
              cursor: 'pointer',
              borderRadius: '16px',
            }}
          >
            <div style={{
              width: '34px', height: '34px', borderRadius: '10px',
              background: 'var(--mg-accent-soft)', color: 'var(--mg-primary)',
              display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0
            }}>
              <Icon size={17} />
            </div>
            <div style={{ minWidth: 0 }}>
              <div style={{ fontSize: '0.84rem', fontWeight: 700, color: 'var(--mg-text-main)' }}>{step}</div>
              <div style={{ fontSize: '0.74rem', color: 'var(--mg-text-muted)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>{desc}</div>
            </div>
          </button>
        ))}
      </div>

      {/* Offline provenance is always visible when data comes from the device. */}
      {(edgeMode || (offline && showOfflineData)) && (
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
          {offlineBadge}
          <span style={{ fontSize: '0.82rem', color: 'var(--mg-text-muted)' }}>
            {edgeMode ? 'On-device demo data — not a live clinical record' : 'Showing the on-device record only'}
          </span>
        </div>
      )}

      {/* Safety Alert Banner - Plain Language */}
      {unresolvedRisks.length > 0 && (
        <div
          onClick={() => onNavigateTab && onNavigateTab('safety')}
          className="mg-card"
          style={{
            padding: '16px 20px',
            background: 'var(--mg-danger-soft)',
            borderColor: 'var(--mg-danger-border)',
            cursor: 'pointer',
            display: 'flex',
            flexDirection: 'column',
            gap: '10px'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '12px' }}>
            <div style={{
              width: '40px', height: '40px', borderRadius: 'var(--radius-md)',
              background: '#fee2e2', color: 'var(--mg-danger)',
              display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0
            }}>
              <AlertTriangle size={22} />
            </div>
            <div style={{ flex: 1 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                <span style={{ fontSize: '1.05rem', fontWeight: 800, color: '#991b1b' }}>
                  {t('warning', selectedLang)}
                </span>
                <StatusBadge type="danger" label={`${unresolvedRisks.length} clash${unresolvedRisks.length > 1 ? 'es' : ''} detected`} />
              </div>
              <p style={{ color: '#b91c1c', marginTop: '4px', fontSize: '0.95rem', lineHeight: 1.5 }}>
                {unresolvedRisks.map((r, i) => (
                  <React.Fragment key={r.id || i}>
                    <strong>{r.drugPair?.join(' + ') || 'Medication combination'}</strong>: {r.description?.slice(0, 150)}
                    {i < unresolvedRisks.length - 1 && '; '}
                  </React.Fragment>
                ))}
              </p>
            </div>
          </div>
          <button
            onClick={(e) => { e.stopPropagation(); onNavigateTab && onNavigateTab('safety'); }}
            className="btn-ghost"
            style={{ alignSelf: 'flex-start', padding: '8px 16px', fontSize: '0.85rem', fontWeight: 600, color: 'var(--mg-danger)', borderColor: 'var(--mg-danger)' }}
          >
            View Details & What to Do
            <ArrowRight size={14} />
          </button>
        </div>
      )}

      {/* Risk state: acknowledged risks are still active clinical monitoring, not an all-clear */}
      {unresolvedRisks.length === 0 && doses.length > 0 && !offline && (
        <div className="mg-card" style={{
          padding: '14px 20px',
          background: acknowledgedRisks.length > 0 ? 'var(--mg-warning-soft)' : 'var(--mg-success-soft)',
          borderColor: acknowledgedRisks.length > 0 ? 'var(--mg-warning-border)' : 'rgba(22, 101, 52, 0.2)',
          display: 'flex', alignItems: 'center', gap: '12px'
        }}>
          <div style={{
            width: '36px', height: '36px', borderRadius: '50%',
            background: acknowledgedRisks.length > 0 ? '#fef3c7' : 'var(--mg-accent-soft)',
            color: acknowledgedRisks.length > 0 ? 'var(--mg-warning)' : 'var(--mg-accent)',
            display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0
          }}>
            <ShieldCheck size={18} />
          </div>
          <div>
            <strong style={{ fontSize: '1rem', color: 'var(--mg-primary)' }}>
              {acknowledgedRisks.length > 0 ? 'Known Interactions Under Monitoring' : 'No Known Interactions Today'}
            </strong>
            <span style={{ marginLeft: '8px', color: 'var(--mg-text-muted)', fontSize: '0.9rem' }}>
              {acknowledgedRisks.length > 0
                ? `${acknowledgedRisks.length} acknowledged interaction${acknowledgedRisks.length !== 1 ? 's' : ''} across ${regimenCount} medicines — follow the Safety plan.`
                : `No harmful combinations detected among ${regimenCount} medicines.`}
            </span>
          </div>
        </div>
      )}

      {/* Today's Doses - Main Content */}
      <Section title="Doses Due" subtitle={`${pendingDoses.length} pending • ${takenCount} ${t('taken', selectedLang).toLowerCase()}`}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {doses.length > 0 ? (
            doses.map((dose, idx) => {
              const isTaken = dose.status === 'TAKEN';
              const isPending = dose.status === 'PENDING' || dose.status === 'SCHEDULED';
              const bottle = getBottleInfo(dose.drug_name || dose.drugName);
              const rawTime = String(dose.scheduled_time || dose.scheduledTime || '');
              const formattedTime = rawTime.includes('T') ? rawTime.split('T')[1]?.slice(0, 5) : rawTime;

              return (
                <MedicationCard
                  key={`${dose.id || dose.schedule_id || 'dose'}-${dose.scheduled_time || dose.scheduledTime || idx}`}
                  name={dose.drug_name || dose.drugName}
                  generic={dose.dosage}
                  dose={dose.dosage}
                  timing={`${getTimeBadge(rawTime)}${formattedTime ? ` • ${formattedTime}` : ''}`}
                  frequency={getFoodInstruction(dose.meal_timing || dose.mealTiming)}
                  purpose={dose.criticality === 'HIGH' ? 'Critical medication — do not skip' : 'Daily maintenance'}
                  isHighPriority={dose.criticality === 'HIGH'}
                  isTaken={isTaken}
                  onTake={isPending ? () => handleTakeDoseClick(dose) : null}
                  speakInstructions={
                    <VoiceGuide lang={selectedLang} text={buildInstructions(dose)} compact />
                  }
                  voiceConfirmation={
                    (isPending && dominantDose?.id === dose.id) ? (
                      <VoiceGuide
                        lang={selectedLang}
                        mode="confirm"
                        compact
                        onResult={(status) => handleVoiceDoseAction(dose, status)}
                      />
                    ) : null
                  }
                  bottleCount={bottle.remaining}
                  totalPills={bottle.total}
                />
              );
            })
          ) : (
            <div className="mg-card" style={{ padding: '32px', textAlign: 'center' }}>
              <Bell size={48} style={{ color: 'var(--mg-text-dim)', marginBottom: '12px' }} />
              <h3 style={{ margin: '0 0 8px 0', fontSize: '1.1rem', color: 'var(--mg-text-main)' }}>
                No Doses Scheduled
              </h3>
              <p style={{ color: 'var(--mg-text-muted)', marginBottom: '16px' }}>
                Add a medication from the Scan tab to get started
              </p>
              <button
                onClick={() => onNavigateTab && onNavigateTab('scanner')}
                className="btn-primary"
                style={{ padding: '12px 24px', fontSize: '0.95rem' }}
              >
                Scan Bottle
              </button>
            </div>
          )}
        </div>
      </Section>

      {/* Adherence Summary - Real Data */}
      {(doses.length > 0 || adherence) && (
        <Section title="Today's Progress" subtitle="Your medication adherence">
          <div className="mg-card" style={{ padding: '20px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                <div style={{
                  width: '64px', height: '64px', borderRadius: '50%',
                  background: adherenceRate >= 90 ? 'var(--mg-accent-soft)' : adherenceRate >= 70 ? 'var(--mg-warning-soft)' : 'var(--mg-danger-soft)',
                  display: 'flex', alignItems: 'center', justifyContent: 'center', flexShrink: 0
                }}>
                  <span style={{
                    fontSize: '1.5rem', fontWeight: 800,
                    color: adherenceRate >= 90 ? 'var(--mg-accent)' : adherenceRate >= 70 ? 'var(--mg-warning)' : 'var(--mg-danger)'
                  }}>
                    {adherenceRate}%
                  </span>
                </div>
                <div>
                  <div style={{ fontSize: '1.1rem', fontWeight: 700, color: 'var(--mg-text-main)' }}>
                    {takenCount} of {doses.length} doses {t('taken', selectedLang).toLowerCase()}
                  </div>
                  <div style={{ fontSize: '0.85rem', color: 'var(--mg-text-muted)' }}>
                    {missedCount > 0
                      ? `⚠️ ${missedCount} dose${missedCount !== 1 ? 's' : ''} missed today`
                      : adherenceRate >= 90 ? 'Excellent! Keep it up' : 'On track — keep it up'}
                  </div>
                </div>
              </div>
              <button
                onClick={() => onNavigateTab && onNavigateTab('caregiver')}
                className="btn-ghost"
                style={{ padding: '8px 16px', fontSize: '0.85rem' }}
              >
                View Full History
                <ArrowRight size={14} />
              </button>
            </div>

            {/* 30-day adherence if available */}
            {adherence && adherence.heatmap && (
              <div style={{ marginTop: '8px', paddingTop: '16px', borderTop: '1px solid var(--mg-card-border)' }}>
                <div style={{ fontSize: '0.85rem', fontWeight: 600, color: 'var(--mg-text-main)', marginBottom: '8px' }}>
                  30-Day Overview: {overviewRate}% ({overviewTaken}/{overviewTotal} taken)
                </div>
                <div style={{ display: 'flex', gap: '2px', flexWrap: 'wrap', maxHeight: '80px', overflowY: 'auto' }}>
                  {Object.entries(adherence.heatmap)
                    .sort(([a], [b]) => b.localeCompare(a))
                    .slice(0, 30)
                    .map(([date, data]) => (
                      <div
                        key={date}
                        style={{
                          width: '28px', height: '28px', borderRadius: '6px',
                          background: data.taken > 0 && data.missed === 0 ? 'var(--mg-accent)' :
                            data.missed > 0 ? 'var(--mg-danger)' : 'var(--mg-card-border)',
                          display: 'flex', alignItems: 'center', justifyContent: 'center',
                          fontSize: '0.6rem', fontWeight: 600, color: '#fff',
                          cursor: 'default',
                          title: `${date}: ${data.taken} taken, ${data.missed} missed`
                        }}
                      >
                        {data.taken}
                      </div>
                    ))}
                </div>
              </div>
            )}
          </div>
        </Section>
      )}

    </div>
  );
}
