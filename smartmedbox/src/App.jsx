import React, { Suspense, lazy, useEffect, useMemo, useState } from 'react';
import {
  Bell,
  BellRing,
  Bluetooth,
  CheckCircle2,
  Clock,
  Info,
  Lock,
  LogOut,
  Moon,
  Package,
  Pill,
  PlusCircle,
  QrCode,
  RotateCcw,
  Search,
  ShieldCheck,
  SkipForward,
  Sparkles,
  Star,
  Stethoscope,
  Sun,
  Users,
  Volume2,
  VolumeX,
} from 'lucide-react';
import { INITIAL_PATIENTS_DATA, QR_PACK_CATALOG } from './data/mockDatabase';
import { playSuccessChime, startMedicationAlarm, stopMedicationAlarm } from './utils/alarmAudio';
import LandingAuthScreen from './components/LandingAuthScreen';

const SmartBox3DView = lazy(() => import('./components/SmartBox3DView'));
const QrScannerPanel = lazy(() => import('./components/QrScannerPanel'));
const AuthOnboardingModal = lazy(() => import('./components/AuthOnboardingModal'));

const STORAGE_KEY = 'smartmedbox_partitioned_v3';

const TABS = [
  { id: 'dashboard', label: 'Home', icon: Pill },
  { id: 'smartbox', label: 'Box', icon: Package },
  { id: 'qr', label: 'Scan', icon: QrCode },
  { id: 'caregiver', label: 'Care', icon: Users },
];

export default function App() {
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [scannedLandingPack, setScannedLandingPack] = useState(null);
  const [role, setRole] = useState('PATIENT'); // PATIENT | CAREGIVER | DOCTOR
  const [activePatientId, setActivePatientId] = useState('PT-RAMESH');
  const [patientsData, setPatientsData] = useState(INITIAL_PATIENTS_DATA);
  const [activeTab, setActiveTab] = useState('dashboard');
  const [bleConnected, setBleConnected] = useState(true);
  const [activeAlarmMedId, setActiveAlarmMedId] = useState(null);
  const [snoozedUntil, setSnoozedUntil] = useState(null);
  const [selectedMedId, setSelectedMedId] = useState('GLM-2026-412');
  const [searchQuery, setSearchQuery] = useState('');
  const [timeFilter, setTimeFilter] = useState('all');
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [toastMessage, setToastMessage] = useState('');
  const [newRxName, setNewRxName] = useState('Atorvastatin 10 mg');
  const [newRxQty, setNewRxQty] = useState(30);

  useEffect(() => {
    try {
      const saved = localStorage.getItem(STORAGE_KEY);
      if (saved) {
        const parsed = JSON.parse(saved);
        if (parsed.patientsData) setPatientsData(parsed.patientsData);
        if (parsed.activePatientId) setActivePatientId(parsed.activePatientId);
      }
    } catch {
      // ignore
    }

    const params = new URLSearchParams(window.location.search);
    const qrParam = params.get('qr');
    if (qrParam && QR_PACK_CATALOG[qrParam.toUpperCase()]) {
      const pack = QR_PACK_CATALOG[qrParam.toUpperCase()];
      setScannedLandingPack(pack);
      setActivePatientId(pack.patientId);
      setSelectedMedId(pack.qrCodeId);
      setActiveTab('dashboard');
      setToastMessage(`Verified ${pack.name} • Batch ${pack.batchNumber}`);
    }
  }, []);

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ patientsData, activePatientId }));
    } catch {
      // ignore
    }
  }, [patientsData, activePatientId]);

  useEffect(() => {
    if (!toastMessage) return;
    const t = setTimeout(() => setToastMessage(''), 4000);
    return () => clearTimeout(t);
  }, [toastMessage]);

  // Partitioned current patient state
  const currentRecord = patientsData[activePatientId] || patientsData['PT-RAMESH'];
  const patient = currentRecord.profile;
  const medicines = currentRecord.medicines;
  const adherenceLog = currentRecord.adherenceLog;

  const selectedMed = useMemo(
    () => medicines.find((m) => m.qrCodeId === selectedMedId) || medicines[0],
    [medicines, selectedMedId]
  );

  const filteredMedicines = useMemo(() => {
    return medicines.filter((m) => {
      const q = searchQuery.trim().toLowerCase();
      const matchesSearch =
        !q ||
        m.name.toLowerCase().includes(q) ||
        m.brandName.toLowerCase().includes(q) ||
        m.batchNumber.toLowerCase().includes(q);
      if (!matchesSearch) return false;
      if (timeFilter === 'morning') return m.dosageGuide.timing.includes('AM');
      if (timeFilter === 'evening') return m.dosageGuide.timing.includes('PM');
      if (timeFilter === 'weekly') return m.dosageGuide.frequency.toLowerCase().includes('weekly');
      return true;
    });
  }, [medicines, searchQuery, timeFilter]);

  const adherenceRate = useMemo(() => {
    if (adherenceLog.length === 0) return 100;
    const taken = adherenceLog.filter((l) => l.status !== 'SKIPPED').length;
    return Math.round((taken / adherenceLog.length) * 100);
  }, [adherenceLog]);

  const updateCurrentPatient = (updater) => {
    setPatientsData((prev) => ({
      ...prev,
      [activePatientId]: updater(prev[activePatientId]),
    }));
  };

  const makeLogEntry = (med, status, method, remainingAfter) => {
    const now = new Date();
    return {
      id: `LOG-${Date.now()}`,
      date: now.toISOString().split('T')[0],
      time: now.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      medicine: med.name,
      cellId: med.cellId,
      status,
      method,
      remainingAfter,
    };
  };

  const handleTriggerAlarm = (medId) => {
    setActiveAlarmMedId(medId || medicines[0]?.qrCodeId);
    setSnoozedUntil(null);
    startMedicationAlarm();
  };

  const handleSnoozeAlarm = () => {
    stopMedicationAlarm();
    const med = medicines.find((m) => m.qrCodeId === activeAlarmMedId);
    setActiveAlarmMedId(null);
    const target = new Date(Date.now() + 10 * 60000).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    });
    setSnoozedUntil(target);
    setToastMessage(`Snoozed ${med?.name || 'dose'} until ${target}`);
  };

  const handleManualDoseAction = (medId, status) => {
    if (role !== 'PATIENT') {
      setToastMessage('Switch to Patient role to log personal doses.');
      return;
    }
    stopMedicationAlarm();
    if (activeAlarmMedId === medId) setActiveAlarmMedId(null);

    const medObj = medicines.find((m) => m.qrCodeId === medId);
    if (!medObj) return;
    const nextQty = status === 'TAKEN' ? Math.max(0, medObj.remainingQty - 1) : medObj.remainingQty;

    updateCurrentPatient((rec) => ({
      ...rec,
      medicines: rec.medicines.map((m) =>
        m.qrCodeId === medId ? { ...m, remainingQty: nextQty } : m
      ),
      adherenceLog: [
        makeLogEntry(medObj, status, status === 'TAKEN' ? 'App Confirmation' : 'Skipped', nextQty),
        ...rec.adherenceLog,
      ],
    }));

    if (status === 'TAKEN') playSuccessChime();
    setToastMessage(
      status === 'TAKEN'
        ? `${medObj.name} logged as taken (${nextQty} left)`
        : `${medObj.name} marked skipped`
    );
  };

  const handleSimulateBoxRemoval = (medId) => {
    stopMedicationAlarm();
    if (activeAlarmMedId === medId) setActiveAlarmMedId(null);

    const medObj = medicines.find((m) => m.qrCodeId === medId);
    if (!medObj || medObj.remainingQty <= 0) return;
    const nextQty = medObj.remainingQty - 1;
    const deltaG = (medObj.tabletWeightMg / 1000).toFixed(2);

    updateCurrentPatient((rec) => ({
      ...rec,
      medicines: rec.medicines.map((m) =>
        m.qrCodeId === medId ? { ...m, remainingQty: nextQty } : m
      ),
      adherenceLog: [
        makeLogEntry(medObj, 'TAKEN', `Smart Box Weight (-${deltaG} g)`, nextQty),
        ...rec.adherenceLog,
      ],
    }));

    playSuccessChime();
    setToastMessage(`Smart Box: -${deltaG}g in ${medObj.cellId} • ${nextQty} tablets left`);
  };

  const handleRefillCell = (medId) => {
    updateCurrentPatient((rec) => ({
      ...rec,
      medicines: rec.medicines.map((m) =>
        m.qrCodeId === medId ? { ...m, remainingQty: m.dispensedQty } : m
      ),
    }));
    setToastMessage('Pack refilled and cell weight recalibrated.');
  };

  const handleScanPack = (qrCodeId) => {
    const pack = QR_PACK_CATALOG[qrCodeId];
    if (!pack) return;
    setActivePatientId(pack.patientId);
    setSelectedMedId(qrCodeId);
    setToastMessage(`Verified & linked ${pack.name} to ${patientsData[pack.patientId].profile.name}`);
  };

  const handleDispenseNewPack = (e) => {
    e.preventDefault();
    if (!newRxName.trim()) return;
    const batch = `RX-2026-${Math.floor(100 + Math.random() * 899)}`;
    const newPack = {
      qrCodeId: batch,
      patientId: activePatientId,
      cellId: `CELL-${Math.min(4, medicines.length + 1)}`,
      name: newRxName.trim(),
      brandName: newRxName.trim(),
      composition: `${newRxName.trim()} (Standard Oral Formulation)`,
      form: 'Oral Tablet',
      dispensedQty: Number(newRxQty) || 30,
      remainingQty: Number(newRxQty) || 30,
      tabletWeightMg: 250,
      batchNumber: batch,
      expiryDate: '2028-06-30',
      manufacturer: 'Dispensed by Clinic Pharmacy',
      authenticityStatus: 'VERIFIED AUTHENTIC',
      uses: 'Prescribed by linked physician for ongoing care.',
      sideEffects: 'Follow physician guidance.',
      warnings: 'Take as scheduled.',
      storage: 'Store below 25°C in dry Smart Box cell.',
      dosageGuide: {
        dose: '1 Tablet',
        frequency: 'Once Daily',
        timing: '09:00 AM — After Breakfast',
      },
    };
    updateCurrentPatient((rec) => ({
      ...rec,
      medicines: [...rec.medicines, newPack],
    }));
    setSelectedMedId(batch);
    setToastMessage(`Dispensed ${newPack.name} (${newPack.dispensedQty} tabs) • Batch ${batch}`);
  };

  const handleToggleConsent = () => {
    updateCurrentPatient((rec) => ({
      ...rec,
      profile: {
        ...rec.profile,
        linkedDoctor: {
          ...rec.profile.linkedDoctor,
          consentGranted: !rec.profile.linkedDoctor.consentGranted,
        },
      },
    }));
  };

  const handleReset = () => {
    stopMedicationAlarm();
    setActiveAlarmMedId(null);
    setSnoozedUntil(null);
    setPatientsData(INITIAL_PATIENTS_DATA);
    setActivePatientId('PT-RAMESH');
    setSelectedMedId('GLM-2026-412');
    localStorage.removeItem(STORAGE_KEY);
    setToastMessage('Records reset cleanly.');
  };

  const activeAlarmMed = medicines.find((m) => m.qrCodeId === activeAlarmMedId);
  const primaryMed = medicines[0];
  const initials = patient.name
    .split(' ')
    .map((n) => n[0])
    .slice(0, 2)
    .join('');

  // Partition gate: Doctor only sees data if patient granted consent
  const doctorBlocked = role === 'DOCTOR' && !patient.linkedDoctor.consentGranted;

  const handleEnterApp = ({ role: chosenRole, name, phone, email }) => {
    setRole(chosenRole);
    if (chosenRole === 'PATIENT' && name) {
      updateCurrentPatient((rec) => ({
        ...rec,
        profile: { ...rec.profile, name, phone, email },
      }));
    }
    setActiveTab(chosenRole === 'PATIENT' ? 'dashboard' : 'caregiver');
    setIsAuthenticated(true);
  };

  if (!isAuthenticated) {
    return (
      <LandingAuthScreen
        scannedPack={scannedLandingPack}
        onEnterApp={handleEnterApp}
      />
    );
  }

  return (
    <div className="app-shell">
      <main className="app-main">
        {/* Top Greeting + Role Partition Bar */}
        <header
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: 18,
            gap: 12,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <button
              onClick={() => setShowAuthModal(true)}
              style={{
                width: 44,
                height: 44,
                borderRadius: '50%',
                border: '2px solid #fff',
                background: 'var(--primary-grad)',
                color: '#fff',
                fontWeight: 800,
                fontSize: 14,
                boxShadow: '0 6px 16px rgba(68, 97, 242, 0.25)',
              }}
              title="Profile & Consent Settings"
            >
              {initials}
            </button>
            <div>
              <div style={{ fontSize: 15.5, fontWeight: 800, color: 'var(--text)' }}>
                {role === 'PATIENT'
                  ? `Hi, ${patient.name.split(' ')[0]}`
                  : role === 'CAREGIVER'
                  ? `Caregiver: ${patient.caregiverName.split(' ')[0]}`
                  : patient.linkedDoctor.name}
              </div>
              <div style={{ fontSize: 12, color: 'var(--text-muted)', fontWeight: 500 }}>
                {role === 'PATIENT'
                  ? bleConnected
                    ? 'Smart Box Connected • BLE'
                    : 'Smart Box Offline'
                  : `Viewing: ${patient.name}`}
              </div>
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
            {/* Role-Based Switcher */}
            <div className="role-switcher">
              {['PATIENT', 'CAREGIVER', 'DOCTOR'].map((r) => (
                <button
                  key={r}
                  onClick={() => {
                    setRole(r);
                    if (r === 'CAREGIVER' || r === 'DOCTOR') setActiveTab('caregiver');
                    else setActiveTab('dashboard');
                  }}
                  className={`role-pill ${role === r ? 'active' : ''}`}
                >
                  {r === 'PATIENT' ? 'Patient' : r === 'CAREGIVER' ? 'Caregiver' : 'Doctor'}
                </button>
              ))}
            </div>

            <button
              className="icon-circle"
              onClick={() =>
                activeAlarmMedId
                  ? stopMedicationAlarm() || setActiveAlarmMedId(null)
                  : handleTriggerAlarm(primaryMed?.qrCodeId)
              }
              title={activeAlarmMedId ? 'Silence Alarm' : 'Test Reminder Alarm'}
              style={
                activeAlarmMedId
                  ? { background: '#fef2f2', color: '#ef4444', borderColor: '#fecaca' }
                  : undefined
              }
            >
              {activeAlarmMedId ? <VolumeX size={17} /> : <Bell size={17} />}
            </button>

            <button className="icon-circle" onClick={handleReset} title="Reset Data">
              <RotateCcw size={16} />
            </button>

            <button
              className="icon-circle"
              onClick={() => {
                stopMedicationAlarm();
                setActiveAlarmMedId(null);
                setIsAuthenticated(false);
              }}
              title="Sign Out / Switch Role"
            >
              <LogOut size={16} />
            </button>
          </div>
        </header>

        {/* Patient Partition Selector (for Caregiver/Doctor or multi-user showcase) */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: 10,
            marginBottom: 16,
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)' }}>
              Active Record:
            </span>
            {Object.values(patientsData).map((rec) => (
              <button
                key={rec.profile.id}
                onClick={() => {
                  setActivePatientId(rec.profile.id);
                  setSelectedMedId(rec.medicines[0]?.qrCodeId);
                }}
                className={`btn ${activePatientId === rec.profile.id ? 'btn-primary' : 'btn-outline'}`}
                style={{ padding: '6px 12px', fontSize: 12 }}
              >
                {rec.profile.name}
              </button>
            ))}
          </div>

          {role === 'PATIENT' && (
            <button
              onClick={handleToggleConsent}
              className={`badge ${patient.linkedDoctor.consentGranted ? 'badge-green' : 'badge-amber'}`}
              style={{ border: 'none', cursor: 'pointer' }}
            >
              <Stethoscope size={13} />
              {patient.linkedDoctor.consentGranted
                ? 'Doctor Sharing: ON'
                : 'Doctor Sharing: PAUSED'}
            </button>
          )}
        </div>

        {/* Active Alarm Banner */}
        {activeAlarmMed && (
          <div
            className="card alarm-pulse animate-in"
            style={{
              marginBottom: 18,
              background: '#fef2f2',
              border: '1.5px solid #fca5a5',
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: 12,
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <div
                style={{
                  width: 42,
                  height: 42,
                  borderRadius: 14,
                  background: '#fee2e2',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: '#dc2626',
                }}
              >
                <Volume2 size={22} />
              </div>
              <div>
                <div style={{ fontWeight: 800, fontSize: 15, color: '#991b1b' }}>
                  Reminder: {activeAlarmMed.name} ({activeAlarmMed.dosageGuide.dose})
                </div>
                <div style={{ fontSize: 12.5, color: '#b91c1c' }}>
                  {activeAlarmMed.dosageGuide.timing} • {activeAlarmMed.cellId} LED active
                </div>
              </div>
            </div>
            <div style={{ display: 'flex', gap: 8 }}>
              <button className="btn btn-success" onClick={() => handleManualDoseAction(activeAlarmMed.qrCodeId, 'TAKEN')}>
                <CheckCircle2 size={15} /> Taken
              </button>
              <button className="btn btn-amber" onClick={handleSnoozeAlarm}>
                <Clock size={15} /> Snooze
              </button>
              <button className="btn btn-outline" onClick={() => handleManualDoseAction(activeAlarmMed.qrCodeId, 'SKIPPED')}>
                <SkipForward size={15} /> Skip
              </button>
            </div>
          </div>
        )}

        {/* Toast */}
        {toastMessage && (
          <div
            className="animate-in"
            style={{
              marginBottom: 16,
              padding: '11px 16px',
              borderRadius: 14,
              background: '#15192c',
              color: '#fff',
              fontSize: 13,
              fontWeight: 600,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
            }}
          >
            <span>✓ {toastMessage}</span>
            {snoozedUntil && <span className="badge badge-amber">Snoozed {snoozedUntil}</span>}
          </div>
        )}

        {/* DOCTOR PRIVACY LOCK WHEN CONSENT IS REVOKED */}
        {doctorBlocked ? (
          <div className="card animate-in" style={{ textAlign: 'center', padding: '48px 24px' }}>
            <div
              style={{
                width: 60,
                height: 60,
                borderRadius: '50%',
                background: 'var(--amber-soft)',
                color: '#b45309',
                display: 'inline-flex',
                alignItems: 'center',
                justifyContent: 'center',
                marginBottom: 14,
              }}
            >
              <Lock size={28} />
            </div>
            <h2 style={{ margin: '0 0 8px', fontSize: 20 }}>Patient Consent Required</h2>
            <p style={{ margin: '0 auto 18px', maxWidth: 460, fontSize: 13.5, color: 'var(--text-muted)' }}>
              <strong>{patient.name}</strong> has paused physician access to their adherence &amp; Smart Box records. Switch to <strong>Patient</strong> role and enable <em>Doctor Sharing</em> to grant access.
            </p>
            <button className="btn btn-primary" onClick={() => setRole('PATIENT')}>
              Switch to Patient View
            </button>
          </div>
        ) : (
          <>
            {/* TAB 1: HOME */}
            {activeTab === 'dashboard' && (
              <div className="animate-in" style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
                {/* Search & Quick Filter Row */}
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center', justifyContent: 'space-between' }}>
                  <div className="search-box" style={{ flex: 1, minWidth: 230 }}>
                    <Search size={17} color="#7c859d" />
                    <input
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      placeholder="Search medicine, batch, or schedule..."
                    />
                  </div>

                  <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
                    {[
                      { id: 'all', label: 'All Meds', icon: Sparkles },
                      { id: 'morning', label: 'Morning', icon: Sun },
                      { id: 'evening', label: 'Evening', icon: Moon },
                      { id: 'weekly', label: 'Weekly', icon: Clock },
                    ].map((f) => {
                      const FIcon = f.icon;
                      const active = timeFilter === f.id;
                      return (
                        <button
                          key={f.id}
                          onClick={() => setTimeFilter(f.id)}
                          className={`btn ${active ? 'btn-primary' : 'btn-outline'}`}
                          style={{ padding: '9px 14px', fontSize: 12.5 }}
                        >
                          <FIcon size={14} /> {f.label}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Hero Blue Gradient Card */}
                {primaryMed && (
                  <div className="hero-card">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 14 }}>
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12, flexWrap: 'wrap' }}>
                          <span className="badge badge-glass">
                            <Star size={12} fill="#fbbf24" color="#fbbf24" /> {adherenceRate}% Adherence
                          </span>
                          <span className="badge badge-glass">
                            <Bluetooth size={12} /> {primaryMed.cellId} • {((primaryMed.remainingQty * primaryMed.tabletWeightMg) / 1000).toFixed(2)} g
                          </span>
                        </div>
                        <div style={{ fontSize: 13, opacity: 0.85, fontWeight: 600 }}>
                          {patient.condition} • Next Dose
                        </div>
                        <h2 style={{ margin: '4px 0 6px', fontSize: 27, fontWeight: 800, letterSpacing: '-0.02em' }}>
                          {primaryMed.name}
                        </h2>
                        <div style={{ fontSize: 13.5, opacity: 0.92 }}>
                          {primaryMed.dosageGuide.timing} • <strong>{primaryMed.remainingQty}</strong> of {primaryMed.dispensedQty} tablets left
                        </div>
                      </div>

                      <div style={{ display: 'flex', flexDirection: 'column', gap: 10, alignItems: 'flex-end' }}>
                        <button className="btn btn-white" onClick={() => handleSimulateBoxRemoval(primaryMed.qrCodeId)}>
                          <Package size={15} /> Log Box Dose (-1)
                        </button>
                        <button
                          className="btn"
                          style={{ background: 'rgba(255,255,255,0.18)', color: '#fff' }}
                          onClick={() => handleTriggerAlarm(primaryMed.qrCodeId)}
                        >
                          <BellRing size={15} /> Trigger Alarm
                        </button>
                      </div>
                    </div>
                  </div>
                )}

                {/* Interactive 4-Step Flow Strip */}
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 10 }}>
                  {[
                    { step: '1. QR Verify', desc: 'Scan bottle & batch', tab: 'qr', icon: QrCode },
                    { step: '2. Alarm', desc: 'Schedule & snooze', action: () => handleTriggerAlarm(primaryMed?.qrCodeId), icon: BellRing },
                    { step: '3. Smart Box', desc: 'Weight sensor sync', tab: 'smartbox', icon: Package },
                    { step: '4. Care Sync', desc: 'Family & doctor log', tab: 'caregiver', icon: Users },
                  ].map((item) => {
                    const SIcon = item.icon;
                    return (
                      <button
                        key={item.step}
                        onClick={() => (item.action ? item.action() : setActiveTab(item.tab))}
                        className="card card-interactive"
                        style={{
                          textAlign: 'left',
                          padding: '12px 14px',
                          display: 'flex',
                          alignItems: 'center',
                          gap: 10,
                          borderRadius: 16,
                        }}
                      >
                        <div
                          style={{
                            width: 34,
                            height: 34,
                            borderRadius: 10,
                            background: 'var(--primary-soft)',
                            color: 'var(--primary)',
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'center',
                            flexShrink: 0,
                          }}
                        >
                          <SIcon size={17} />
                        </div>
                        <div>
                          <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--text)' }}>{item.step}</div>
                          <div style={{ fontSize: 11.5, color: 'var(--text-muted)' }}>{item.desc}</div>
                        </div>
                      </button>
                    );
                  })}
                </div>

                {/* Medicines & Drug Monograph */}
                <div className="grid-2">
                  <div className="card">
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
                      <h3 style={{ margin: 0, fontSize: 16, fontWeight: 800 }}>Active Prescriptions</h3>
                      <span style={{ fontSize: 12.5, color: 'var(--text-muted)', fontWeight: 600 }}>
                        {filteredMedicines.length} packs
                      </span>
                    </div>

                    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                      {filteredMedicines.map((med) => {
                        const isSelected = selectedMed?.qrCodeId === med.qrCodeId;
                        return (
                          <div
                            key={med.qrCodeId}
                            onClick={() => setSelectedMedId(med.qrCodeId)}
                            style={{
                              padding: 14,
                              borderRadius: 18,
                              border: isSelected ? '1.5px solid var(--primary)' : '1px solid var(--border)',
                              background: isSelected ? 'var(--primary-soft)' : 'var(--surface-soft)',
                              cursor: 'pointer',
                              transition: 'all 0.15s ease',
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
                              <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
                                <div
                                  style={{
                                    width: 40,
                                    height: 40,
                                    borderRadius: 12,
                                    background: '#fff',
                                    display: 'flex',
                                    alignItems: 'center',
                                    justifyContent: 'center',
                                    color: 'var(--primary)',
                                    boxShadow: '0 2px 8px rgba(21,25,44,0.05)',
                                  }}
                                >
                                  <Pill size={19} />
                                </div>
                                <div>
                                  <div style={{ fontWeight: 700, fontSize: 14.5 }}>{med.name}</div>
                                  <div style={{ fontSize: 12, color: 'var(--text-muted)' }}>
                                    {med.dosageGuide.timing}
                                  </div>
                                </div>
                              </div>
                              <span className="badge badge-blue">
                                {med.remainingQty}/{med.dispensedQty}
                              </span>
                            </div>

                            {role === 'PATIENT' && (
                              <div style={{ display: 'flex', gap: 8, marginTop: 12 }}>
                                <button
                                  className="btn btn-primary"
                                  style={{ padding: '7px 14px', fontSize: 12 }}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleManualDoseAction(med.qrCodeId, 'TAKEN');
                                  }}
                                >
                                  <CheckCircle2 size={14} /> Take
                                </button>
                                <button
                                  className="btn btn-outline"
                                  style={{ padding: '7px 12px', fontSize: 12 }}
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    handleManualDoseAction(med.qrCodeId, 'SKIPPED');
                                  }}
                                >
                                  Skip
                                </button>
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Drug Info Sheet */}
                  {selectedMed && (
                    <div className="card">
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                        <span className="badge badge-green">
                          <ShieldCheck size={13} /> Authentic Pack
                        </span>
                        <span style={{ fontSize: 12, color: 'var(--text-muted)', fontWeight: 600 }}>
                          Batch {selectedMed.batchNumber} • Exp {selectedMed.expiryDate}
                        </span>
                      </div>

                      <h3 style={{ margin: '0 0 3px', fontSize: 19, fontWeight: 800 }}>{selectedMed.name}</h3>
                      <div style={{ fontSize: 12.5, color: 'var(--text-muted)', marginBottom: 16 }}>
                        {selectedMed.composition} • {selectedMed.manufacturer}
                      </div>

                      <div style={{ display: 'flex', flexDirection: 'column', gap: 12, fontSize: 13, lineHeight: 1.5 }}>
                        <div>
                          <div style={{ fontWeight: 700, marginBottom: 2 }}>Uses</div>
                          <div style={{ color: 'var(--text-muted)' }}>{selectedMed.uses}</div>
                        </div>
                        <div>
                          <div style={{ fontWeight: 700, marginBottom: 2 }}>Dosage Guide</div>
                          <div style={{ color: 'var(--text-muted)' }}>
                            {selectedMed.dosageGuide.dose} • {selectedMed.dosageGuide.frequency} ({selectedMed.dosageGuide.timing})
                          </div>
                        </div>
                        <div>
                          <div style={{ fontWeight: 700, color: 'var(--danger)', marginBottom: 2 }}>Side Effects &amp; Warnings</div>
                          <div style={{ color: 'var(--text-muted)' }}>
                            {selectedMed.sideEffects} {selectedMed.warnings}
                          </div>
                        </div>
                        <div style={{ padding: 12, borderRadius: 14, background: 'var(--surface-soft)', fontSize: 12.5 }}>
                          <Info size={14} style={{ verticalAlign: 'middle', marginRight: 6, color: 'var(--primary)' }} />
                          <strong>Storage:</strong> {selectedMed.storage}
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* TAB 2: SMART BOX */}
            {activeTab === 'smartbox' && (
              <div className="animate-in">
                <Suspense fallback={<div className="card" style={{ textAlign: 'center', padding: 36, color: 'var(--text-muted)' }}>Loading Smart Box...</div>}>
                  <SmartBox3DView
                    medicines={medicines}
                    bleConnected={bleConnected}
                    onToggleBle={() => setBleConnected((v) => !v)}
                    onSimulateBoxRemoval={handleSimulateBoxRemoval}
                    onRefillCell={handleRefillCell}
                    activeAlarmCellId={activeAlarmMed?.cellId || null}
                  />
                </Suspense>
              </div>
            )}

            {/* TAB 3: QR SCANNER */}
            {activeTab === 'qr' && (
              <div className="animate-in">
                <Suspense fallback={<div className="card" style={{ textAlign: 'center', padding: 36, color: 'var(--text-muted)' }}>Loading QR Scanner...</div>}>
                  <QrScannerPanel linkedPacks={medicines} onScanPack={handleScanPack} />
                </Suspense>
              </div>
            )}

            {/* TAB 4: CAREGIVER & DOCTOR REPORTS */}
            {activeTab === 'caregiver' && (
              <div className="animate-in" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
                <div className="grid-3">
                  <div className="card">
                    <div style={{ fontSize: 12, color: 'var(--text-muted)', fontWeight: 600 }}>Patient</div>
                    <div style={{ fontSize: 18, fontWeight: 800, marginTop: 4 }}>{patient.name}</div>
                    <div style={{ fontSize: 12.5, color: 'var(--text-muted)' }}>{patient.phone}</div>
                  </div>
                  <div className="card">
                    <div style={{ fontSize: 12, color: 'var(--text-muted)', fontWeight: 600 }}>Caregiver</div>
                    <div style={{ fontSize: 17, fontWeight: 800, marginTop: 4 }}>{patient.caregiverName}</div>
                    <div style={{ fontSize: 12.5, color: 'var(--primary)', fontWeight: 600 }}>{patient.caregiverPhone}</div>
                  </div>
                  <div className="card">
                    <div style={{ fontSize: 12, color: 'var(--text-muted)', fontWeight: 600 }}>Linked Physician</div>
                    <div style={{ fontSize: 15, fontWeight: 800, marginTop: 4 }}>
                      <Stethoscope size={14} style={{ verticalAlign: 'middle', marginRight: 5, color: 'var(--primary)' }} />
                      {patient.linkedDoctor.name}
                    </div>
                    <div style={{ fontSize: 12, color: patient.linkedDoctor.consentGranted ? 'var(--success)' : 'var(--amber)', fontWeight: 600 }}>
                      {patient.linkedDoctor.consentGranted ? '✓ Live Sharing Active' : 'Sharing Paused'}
                    </div>
                  </div>
                </div>

                {/* Doctor-Only Dispense New Pack Control */}
                {role === 'DOCTOR' && (
                  <form className="card" onSubmit={handleDispenseNewPack} style={{ display: 'flex', flexWrap: 'wrap', gap: 10, alignItems: 'flex-end' }}>
                    <div style={{ flex: 1, minWidth: 200 }}>
                      <label style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)' }}>
                        Dispense New Prescription (Doctor Only)
                      </label>
                      <input
                        value={newRxName}
                        onChange={(e) => setNewRxName(e.target.value)}
                        style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid var(--border)', marginTop: 4 }}
                      />
                    </div>
                    <div style={{ width: 110 }}>
                      <label style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)' }}>Tablets</label>
                      <input
                        type="number"
                        value={newRxQty}
                        onChange={(e) => setNewRxQty(e.target.value)}
                        style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid var(--border)', marginTop: 4 }}
                      />
                    </div>
                    <button type="submit" className="btn btn-primary">
                      <PlusCircle size={15} /> Dispense &amp; Assign Cell
                    </button>
                  </form>
                )}

                <div className="card">
                  <h3 style={{ margin: '0 0 12px', fontSize: 16, fontWeight: 800 }}>Adherence &amp; Box Sensor History</h3>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                    {adherenceLog.map((log) => (
                      <div
                        key={log.id}
                        style={{
                          display: 'flex',
                          flexWrap: 'wrap',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: 10,
                          padding: '12px 14px',
                          borderRadius: 14,
                          background: 'var(--surface-soft)',
                          fontSize: 13,
                        }}
                      >
                        <div>
                          <strong>{log.medicine}</strong>{' '}
                          <span style={{ color: 'var(--text-muted)' }}>• {log.cellId}</span>
                          <div style={{ fontSize: 12, color: 'var(--text-muted)', marginTop: 2 }}>
                            {log.date} at {log.time} • {log.method}
                          </div>
                        </div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                          <span style={{ fontSize: 12, fontWeight: 700 }}>{log.remainingAfter} left</span>
                          <span className={`badge ${log.status === 'SKIPPED' ? 'badge-red' : 'badge-green'}`}>
                            {log.status}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}
          </>
        )}
      </main>

      {/* Floating Capsule Navigation Bar */}
      <div className="floating-nav-wrap">
        <nav className="floating-nav">
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`floating-nav-btn ${active ? 'active' : ''}`}
              >
                <Icon size={17} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {showAuthModal && (
        <Suspense fallback={null}>
          <AuthOnboardingModal
            patient={patient}
            onUpdatePatient={(updated) =>
              updateCurrentPatient((rec) => ({ ...rec, profile: updated }))
            }
            onClose={() => setShowAuthModal(false)}
          />
        </Suspense>
      )}
    </div>
  );
}
