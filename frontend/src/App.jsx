import React, { useState, useEffect, lazy, Suspense } from 'react';
import { Routes, Route, Navigate, useNavigate, useLocation } from 'react-router-dom';

// Auth Context
import { useAuth } from './context/AuthContext';

// Unified UI System Components
import AppHeader from './components/ui/AppHeader';
import BottomNav from './components/ui/BottomNav';
import AuditLedgerModal from './components/AuditLedgerModal';
import Skeleton from './components/ui/Skeleton';

// Views used on the primary screens stay eager; secondary / staff-only views
// are loaded on demand so the dose-taking screen is interactive sooner.
import DashboardView from './components/views/DashboardView';
import CaregiverView from './components/views/CaregiverView';
import CopilotView from './components/views/CopilotView';
import SafetyView from './components/views/SafetyView';
import AdherenceView from './components/views/AdherenceView';
import MedicationsView from './components/views/MedicationsView';
import LoginPage from './components/LoginPage';

const LandingView = lazy(() => import('./components/views/LandingView'));
const MolecularView = lazy(() => import('./components/views/MolecularView'));
const ScannerView = lazy(() => import('./components/views/ScannerView'));
const FdaSignalsView = lazy(() => import('./components/views/FdaSignalsView'));
const AdminScannerView = lazy(() => import('./components/views/AdminScannerView'));

// Unified Reactive Store (On-Device + AES-GCM Encrypted)
import { 
  loadPatientRecord, 
  logDoseStatus, 
  addTreatment,
  removeTreatment,
  updateRiskStatus
} from './lib/patientRecordStore';
import { getApiBase, hasRemoteBackend, isDemoMode } from './lib/api';
import { subscribeToCaregiverAlerts } from './lib/firebase';
import { api } from './services/api';
import { t } from './lib/i18n';

const API_BASE = getApiBase();

// Hardcoded fallback used when a QR preset cannot be fetched from a remote backend.
const QR_PRESET_FALLBACK = {
  patient_name: "Mrs. Sumitra Kulkarni",
  age: 68,
  diagnosis: "Post-CABG • Atrial Fibrillation"
};

// Protected Route Component
function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading, isAuthenticated } = useAuth();
  
  if (loading) {
    return (
      <div style={{ 
        minHeight: '100vh', 
        display: 'flex', 
        flexDirection: 'column', 
        alignItems: 'center', 
        justifyContent: 'center',
        background: 'var(--mg-canvas)'
      }}>
        <div style={{ 
          width: '48px', height: '48px', borderRadius: '50%',
          border: '3px solid var(--mg-primary)', borderTopColor: 'transparent',
          animation: 'spin 0.8s linear infinite'
        }} />
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    );
  }
  
  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }
  
  if (allowedRoles && user && !allowedRoles.includes(user.role)) {
    return <Navigate to="/" replace />;
  }
  
  return children;
}

// Public Route (redirects if authenticated)
function PublicRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();
  
  if (loading) {
    return (
      <div style={{ 
        minHeight: '100vh', 
        display: 'flex', 
        flexDirection: 'column', 
        alignItems: 'center', 
        justifyContent: 'center',
        background: 'var(--mg-canvas)'
      }}>
        <div style={{ 
          width: '48px', height: '48px', borderRadius: '50%',
          border: '3px solid var(--mg-primary)', borderTopColor: 'transparent',
          animation: 'spin 0.8s linear infinite'
        }} />
      </div>
    );
  }
  
  if (isAuthenticated) {
    return <Navigate to="/" replace />;
  }
  
  return children;
}

// Main App Component with Auth
function AppContent() {
  const { user, isAuthenticated, login, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [showLoginScreen, setShowLoginScreen] = useState(() =>
    new URLSearchParams(window.location.search).has('login')
  );

  // Role separation: caregivers monitor, staff scan/administer, patients take doses.
  const isCaregiver = user?.role === 'CAREGIVER';
  const isStaff = user?.role === 'ADMIN' || user?.role === 'CLINICIAN';
  const demoMode = isDemoMode();
  
  const [activeTab, setActiveTab] = useState('home');
  const [selectedLang, setSelectedLang] = useState('en');
  const [isBackendHealthy, setIsBackendHealthy] = useState(true);
  const [isAuditModalOpen, setIsAuditModalOpen] = useState(false);
  const [caregiverAlert, setCaregiverAlert] = useState(null);

  // Synchronize activeTab with URL pathname
  useEffect(() => {
    const rawPath = location.pathname.replace(/^\//, '');
    setActiveTab(rawPath || 'home');
  }, [location.pathname]);

  const handleNavigateTab = (tab) => {
    setActiveTab(tab);
    if (tab === 'home') {
      navigate('/');
    } else {
      navigate(`/${tab}`);
    }
  };

  // Emergency call handler
  const handleEmergencyCall = () => {
    // India's national emergency number; no fabricated caregiver number.
    window.location.href = 'tel:108';
  };

  const handleSignOut = () => {
    logout();
    navigate('/login');
  };

  // Specific, actionable copy for the two escalation types we subscribe to.
  const getAlertMessage = (alert) => {
    if (alert?.type === 'PRESCRIPTION_RISK_ALERT') {
      return 'High-risk combination flagged — physician review needed';
    }
    if (alert?.type === 'CRITICAL_MISSED_DOSE_ALERT') {
      return `Missed ${alert.drug_name || alert.drug || alert.medicine || 'dose'} — call caregiver now`;
    }
    return 'Caregiver alert received';
  };

  // Load patient record from local store (for backward compat)
  const [patientRecord, setPatientRecord] = useState(null);
  const [loadingRecord, setLoadingRecord] = useState(true);

  // Patient Demographic Metadata
  const [patientData, setPatientData] = useState({ ...QR_PRESET_FALLBACK });

  // Check URL for role parameter on load
  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const roleParam = urlParams.get('role');
    // Note: Role switching now happens via login, not URL param
  }, []);

  // QR deep links: ?rx=<id> loads the cardiac preset and opens medications,
  // ?audit=<id> opens the 21 CFR Part 11 audit ledger. No auth is required here.
  useEffect(() => {
    const urlParams = new URLSearchParams(window.location.search);
    const rxParam = urlParams.get('rx');
    const auditParam = urlParams.get('audit');

    if (auditParam) {
      setIsAuditModalOpen(true);
    }

    if (rxParam) {
      const applyPreset = (preset = QR_PRESET_FALLBACK) => {
        setPatientData({
          patient_name: preset.patient_name || QR_PRESET_FALLBACK.patient_name,
          age: preset.age || QR_PRESET_FALLBACK.age,
          diagnosis: preset.diagnosis || QR_PRESET_FALLBACK.diagnosis
        });
      };

      const loadRxPreset = async () => {
        if (hasRemoteBackend()) {
          try {
            const res = await fetch(`${API_BASE}/rx/preset/mrs_kulkarni_cardiac`);
            if (res.ok) {
              const data = await res.json();
              applyPreset(data?.prescription);
            } else {
              applyPreset();
            }
          } catch (err) {
            console.warn("QR preset sync notice:", err.message);
            applyPreset();
          }
        } else {
          applyPreset();
        }
        navigate('/medications');
      };

      loadRxPreset();
    }
  }, [navigate]);

  // 1. Initial Load: Load local encrypted record and sync backend if available
  useEffect(() => {
    async function init() {
      try {
        const record = await loadPatientRecord('patient_mrs_kulkarni_01');
        setPatientRecord(record);
      } catch (e) {
        console.error("Failed to load patient record:", e);
      } finally {
        setLoadingRecord(false);
      }
      checkHealth();
      if (hasRemoteBackend()) {
        loadBackendPreset('mrs_kulkarni_cardiac');
      }
    }
    init();
  }, []);

  // 2. Live Caregiver Alert Telemetry (SSE when remote backend active + Firebase RTDB + Local Edge Events)
  useEffect(() => {
    let eventSource;
    if (hasRemoteBackend()) {
      try {
        eventSource = new EventSource(`${API_BASE}/caregiver/stream`);
        eventSource.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            if (data.type === 'CRITICAL_MISSED_DOSE_ALERT' || data.type === 'PRESCRIPTION_RISK_ALERT') {
              setCaregiverAlert(data);
            }
          } catch (e) {
            console.warn("SSE parse error", e);
          }
        };
        eventSource.onerror = () => {
          if (eventSource) eventSource.close();
        };
      } catch (e) {
        console.warn("SSE connection error", e);
      }
    }

    const patientId = user?.patient_id || user?.id || 'patient_mrs_kulkarni_01';
    const unsubscribeFirebase = subscribeToCaregiverAlerts(patientId, (alertData) => {
      if (alertData && (alertData.type === 'CRITICAL_MISSED_DOSE_ALERT' || alertData.type === 'PRESCRIPTION_RISK_ALERT')) {
        // Only show recent alerts (last 2 minutes) to avoid re-surfacing stale history on reload
        if (!alertData.timestamp || Date.now() - alertData.timestamp < 120000) {
          setCaregiverAlert(alertData);
        }
      }
    });

    const handleLocalAlert = (evt) => {
      if (evt?.detail) setCaregiverAlert(evt.detail);
    };
    window.addEventListener('medguard:caregiver-alert', handleLocalAlert);

    return () => {
      if (eventSource) eventSource.close();
      if (unsubscribeFirebase) unsubscribeFirebase();
      window.removeEventListener('medguard:caregiver-alert', handleLocalAlert);
    };
  }, [user]);

  const checkHealth = async () => {
    try {
      const res = await api.healthCheck();
      setIsBackendHealthy(res?.status === 'healthy');
    } catch {
      setIsBackendHealthy(false);
    }
  };

  const loadBackendPreset = async (presetId) => {
    try {
      const res = await fetch(`${API_BASE}/rx/preset/${presetId}`);
      if (res.ok) {
        const data = await res.json();
        if (data.prescription) {
          setPatientData({
            patient_name: data.prescription.patient_name || "Mrs. Kulkarni",
            age: data.prescription.age || 68,
            diagnosis: data.prescription.diagnosis || "Post-CABG • Atrial Fibrillation"
          });
        }
      }
    } catch (err) {
      console.warn("Preset sync notice:", err.message);
    }
  };

  // 3. Central Reactive Action: Dose Taken / Missed
  const handleDoseAction = async (doseId, status) => {
    if (!patientRecord) return;
    try {
      // Re-read the encrypted record first so rapid actions never overwrite each other.
      const currentRecord = await loadPatientRecord(patientRecord.patientId || 'patient_mrs_kulkarni_01');
      const updated = await logDoseStatus(currentRecord, doseId, status);
      setPatientRecord(updated);

      const targetDose = (currentRecord.todayDoses || []).find(d => d.id === doseId);
      if (targetDose) {
        api.logDose({
          patient_id: currentRecord.patientId || "patient_mrs_kulkarni_01",
          drug_name: targetDose.drugName,
          status: status,
          criticality: targetDose.criticality || "HIGH"
        }).catch(() => {});
      }
    } catch (err) {
      console.error("Dose action error:", err);
    }
  };

  // 4. Central Reactive Action: Add Prescribed Medication & Run Pairwise DDI
  const handleAddTreatment = async (treatmentData) => {
    if (!patientRecord) return null;
    try {
      const updated = await addTreatment(patientRecord, treatmentData);
      setPatientRecord(updated);
      return updated;
    } catch (err) {
      console.error("Add treatment error:", err);
      return null;
    }
  };

  // 5. Remove a treatment and reflect the re-evaluated safety state immediately
  const handleRemoveTreatment = async (treatmentId) => {
    if (!patientRecord) return;
    try {
      const currentRecord = await loadPatientRecord(patientRecord.patientId || 'patient_mrs_kulkarni_01');
      const updated = await removeTreatment(currentRecord, treatmentId);
      setPatientRecord(updated);
    } catch (err) {
      console.error('Remove treatment error:', err);
    }
  };

  // 6. Acknowledge a risk flag and keep the header count / Safety view in sync
  const handleAcknowledgeRisk = async (riskId, newStatus = 'acknowledged') => {
    if (!patientRecord) return;
    try {
      const currentRecord = await loadPatientRecord(patientRecord.patientId || 'patient_mrs_kulkarni_01');
      const updated = await updateRiskStatus(currentRecord, riskId, newStatus);
      setPatientRecord(updated);
    } catch (err) {
      console.error('Acknowledge risk error:', err);
    }
  };

  // 7. Refresh the shared record after a scan adds a treatment (recomputes clashes)
  const refreshRecord = async () => {
    const patientId = patientRecord?.patientId || user?.patient_id || user?.id || 'patient_mrs_kulkarni_01';
    try {
      const record = await loadPatientRecord(patientId);
      setPatientRecord(record);
      return record;
    } catch (err) {
      console.error('Record refresh error:', err);
      return null;
    }
  };

  // Dynamically compute unresolved critical risk count
  const criticalAlertCount = (patientRecord?.riskEvents || []).filter(
    r => r.status === 'unresolved' && (r.severity === 'Major' || r.severity === 'High Risk')
  ).length;

  // Role & Session Control Component
  const RoleSelector = () => {
    if (!isAuthenticated) return null;
    
    return (
      <div style={{
        display: 'flex', gap: '8px', padding: '4px 10px',
        background: '#f1f5f9', borderRadius: 'var(--radius-full)',
        alignItems: 'center', flexShrink: 0
      }}>
        <span style={{
          fontSize: '0.72rem', fontWeight: 700, textTransform: 'uppercase',
          color: isStaff ? '#1d4ed8' : 'var(--mg-primary)',
          padding: '2px 8px', borderRadius: 'var(--radius-full)',
          background: '#ffffff'
        }}>
          {isStaff ? (user?.role === 'ADMIN' ? 'Admin' : 'Clinician') : 'Patient'}
        </span>
        <button
          onClick={handleSignOut}
          style={{
            padding: '4px 10px', borderRadius: 'var(--radius-full)',
            fontSize: '0.74rem', fontWeight: 600,
            background: 'transparent',
            color: 'var(--mg-text-muted)',
            border: 'none', cursor: 'pointer'
          }}
          title="Sign out or switch account"
        >
          Sign Out
        </button>
      </div>
    );
  };

  // Normalize URL when already authenticated on /login
  useEffect(() => {
    if (isAuthenticated && location.pathname === '/login') {
      navigate(isCaregiver ? '/caregiver' : isStaff ? '/admin' : '/', { replace: true });
    }
  }, [isAuthenticated, isCaregiver, isStaff, location.pathname, navigate]);

  // CAREGIVER is a monitoring role: no patient dose-taking UI or bottom dock.
  if (isCaregiver && isAuthenticated) {
    return (
      <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', background: 'var(--mg-canvas)' }}>
        <header style={{
          position: 'sticky', top: 0, zIndex: 100,
          background: 'var(--mg-card)', borderBottom: '1px solid var(--mg-card-border)'
        }}>
          <div style={{
            maxWidth: '1280px', margin: '0 auto', padding: '10px 16px', minHeight: '64px',
            display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px', flexWrap: 'wrap'
          }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <div style={{
                width: '34px', height: '34px', borderRadius: '10px', flexShrink: 0,
                background: 'var(--mg-primary)', color: '#ffffff',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontWeight: 800, fontSize: '0.78rem'
              }}>CG</div>
              <strong style={{ fontSize: '1rem', color: 'var(--mg-text-main)', whiteSpace: 'nowrap' }}>
                {t('caregiver', selectedLang)}
              </strong>
              <span style={{
                fontSize: '0.68rem', fontWeight: 800, letterSpacing: '0.04em',
                padding: '3px 8px', borderRadius: 'var(--radius-full)',
                background: 'var(--mg-accent-soft)', color: 'var(--mg-primary)', whiteSpace: 'nowrap'
              }}>CAREGIVER</span>
              {demoMode && (
                <span style={{
                  fontSize: '0.68rem', fontWeight: 800, padding: '3px 8px',
                  borderRadius: 'var(--radius-full)', background: 'var(--mg-warning-soft)',
                  color: 'var(--mg-warning)', border: '1px solid var(--mg-warning-border)'
                }}>{t('demoBadge', selectedLang)}</span>
              )}
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <select
                value={selectedLang}
                onChange={(e) => setSelectedLang(e.target.value)}
                aria-label="Select language"
                style={{
                  padding: '6px 10px', borderRadius: 'var(--radius-full)',
                  border: '1px solid var(--mg-card-border)', background: '#fff',
                  fontSize: '0.8rem', fontWeight: 600, color: 'var(--mg-text-main)'
                }}
              >
                <option value="mr">मराठी</option>
                <option value="hi">हिंदी</option>
                <option value="en">English</option>
              </select>
              <button
                type="button"
                onClick={() => setIsAuditModalOpen(true)}
                className="btn-ghost"
                style={{ padding: '7px 12px', fontSize: '0.8rem' }}
              >
                Audit Ledger
              </button>
              <button
                type="button"
                onClick={handleEmergencyCall}
                className="btn-danger"
                style={{ padding: '7px 12px', fontSize: '0.8rem', borderRadius: 'var(--radius-full)', whiteSpace: 'nowrap' }}
              >
                108 SOS
              </button>
              <button
                type="button"
                onClick={handleSignOut}
                className="btn-ghost"
                style={{ padding: '7px 14px', fontSize: '0.82rem' }}
              >
                Sign Out
              </button>
            </div>
          </div>
        </header>
        <main className="app-shell">
          {caregiverAlert && (
            <div role="alert" className="mg-card" style={{
              padding: '14px 18px', marginBottom: '20px',
              background: 'var(--mg-danger-soft)', border: '2px solid var(--mg-danger-border)',
              color: '#991b1b', fontWeight: 700, display: 'flex',
              alignItems: 'center', justifyContent: 'space-between', gap: '12px', flexWrap: 'wrap'
            }}>
              <span>⚠️ {getAlertMessage(caregiverAlert)}</span>
              <button type="button" className="btn-ghost" onClick={() => setCaregiverAlert(null)}>Dismiss</button>
            </div>
          )}
          <div className="mg-page-enter">
            <CaregiverView
              onNavigateTab={handleNavigateTab}
              selectedLang={selectedLang}
              onEmergencyCall={handleEmergencyCall}
              patientRecord={patientRecord}
            />
          </div>
        </main>
        <AuditLedgerModal
          isOpen={isAuditModalOpen}
          onClose={() => setIsAuditModalOpen(false)}
          API_BASE={API_BASE}
        />
      </div>
    );
  }

  if (loadingRecord) {
    return (
      <div style={{ 
        minHeight: '100vh', 
        display: 'flex', 
        flexDirection: 'column', 
        alignItems: 'center', 
        justifyContent: 'center',
        background: 'var(--mg-canvas)'
      }}>
        <div style={{ 
          width: '48px', height: '48px', borderRadius: '50%',
          border: '3px solid var(--mg-primary)', borderTopColor: 'transparent',
          animation: 'spin 0.8s linear infinite'
        }} />
        <p style={{ marginTop: '16px', color: 'var(--mg-text-muted)', fontSize: '0.95rem' }}>
          Loading your medications...
        </p>
        <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>
      </div>
    );
  }

  // Show interactive LandingView first, with smooth switch to LoginPage
  if (!isAuthenticated) {
    if (showLoginScreen) {
      return (
        <PublicRoute>
          <LoginPage
            onLoginSuccess={() => window.location.reload()}
            onBackToTour={() => setShowLoginScreen(false)}
          />
        </PublicRoute>
      );
    }

    return (
      <PublicRoute>
        <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column', background: 'var(--mg-canvas)' }}>
          <header style={{
            position: 'sticky', top: 0, zIndex: 100,
            background: 'rgba(255, 255, 255, 0.88)', backdropFilter: 'blur(12px)',
            borderBottom: '1px solid var(--mg-card-border)'
          }}>
            <div style={{
              maxWidth: '1200px', margin: '0 auto', padding: '0 20px', height: '64px',
              display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '12px'
            }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                <div style={{
                  width: '36px', height: '36px', borderRadius: '10px',
                  background: 'var(--mg-primary)', color: '#ffffff',
                  display: 'flex', alignItems: 'center', justifyContent: 'center',
                  fontWeight: 800, fontSize: '0.85rem'
                }}>SC⁺</div>
                <strong style={{ fontSize: '1.1rem', color: 'var(--mg-text-main)' }}>
                  SAFE CAP⁺ <span style={{ fontWeight: 500, color: 'var(--mg-text-muted)', fontSize: '0.88rem' }}>| MedGuard AI</span>
                </strong>
              </div>
              <button
                type="button"
                onClick={() => setShowLoginScreen(true)}
                className="btn-primary"
                style={{ padding: '9px 18px', fontSize: '0.88rem' }}
              >
                Sign In / Demo
              </button>
            </div>
          </header>
          <main style={{ flex: 1 }}>
            <Suspense fallback={<div style={{ padding: '40px 20px' }}><Skeleton variant="page" count={3} label="Loading overview" /></div>}>
              <LandingView onNavigateTab={(tab) => {
                if (tab === 'login' || tab === 'dashboard') setShowLoginScreen(true);
              }} />
            </Suspense>
          </main>
        </div>
      </PublicRoute>
    );
  }

  return (
    <div style={{ minHeight: '100vh', display: 'flex', flexDirection: 'column' }}>
      
      {/* Reusable Clean App Header */}
      <AppHeader
        activeTab={activeTab}
        setActiveTab={handleNavigateTab}
        patientName={patientData.patient_name}
        selectedLang={selectedLang}
        setSelectedLang={setSelectedLang}
        isBackendHealthy={isBackendHealthy}
        criticalAlertCount={criticalAlertCount}
        onEmergencyCall={handleEmergencyCall}
        roleSelector={<RoleSelector />}
        onOpenAuditLedger={() => setIsAuditModalOpen(true)}
        demoMode={demoMode}
      />

      {/* Main Content Area */}
      <main className="app-shell">
        <Suspense fallback={<div style={{ padding: '24px 16px' }}><Skeleton variant="page" count={3} label="Loading view" /></div>}>

        {/* Real-time Caregiver Escalation Banner */}
        {caregiverAlert && (
          <div 
            className="mg-card fade-in"
            style={{
              padding: '16px 20px',
              background: 'var(--mg-danger-soft)',
              borderColor: 'var(--mg-danger-border)',
              marginBottom: '20px',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '12px',
              border: '2px solid var(--mg-danger-border)'
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span style={{ width: '10px', height: '10px', borderRadius: '50%', background: 'var(--mg-danger)' }} className="pulse-dot" />
              <strong style={{ fontSize: '0.95rem', color: '#991b1b' }}>
                ⚠️ {getAlertMessage(caregiverAlert)}
              </strong>
            </div>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                onClick={() => {
                  handleNavigateTab(caregiverAlert?.type === 'PRESCRIPTION_RISK_ALERT' ? 'safety' : 'caregiver');
                  setCaregiverAlert(null);
                }}
                className="btn-primary"
                style={{ padding: '8px 16px', fontSize: '0.85rem' }}
              >
                View Details
              </button>
              <button
                onClick={() => setCaregiverAlert(null)}
                className="btn-ghost"
                style={{ padding: '8px 12px', fontSize: '0.85rem' }}
              >
                Dismiss
              </button>
            </div>
          </div>
        )}

        {/* Admin Scanner View - ADMIN and CLINICIAN only */}
        {isStaff && (
          <ProtectedRoute allowedRoles={['ADMIN', 'CLINICIAN']}>
            <Routes>
              <Route path="*" element={<AdminScannerView
                onNavigateTab={handleNavigateTab}
                selectedLang={selectedLang}
                onAddTreatment={handleAddTreatment}
                onRefreshRecord={refreshRecord}
                API_BASE={API_BASE}
                patientName={patientData.patient_name}
              />} />
            </Routes>
          </ProtectedRoute>
        )}

        {/* User Views - General Clinical Suite */}
        {!isStaff && (
          <ProtectedRoute>
            <div key={activeTab} className="mg-page-enter">
              <Routes>
              <Route path="/" element={<DashboardView
                patientData={patientData}
                patientRecord={patientRecord}
                onNavigateTab={handleNavigateTab}
                onDoseAction={handleDoseAction}
                selectedLang={selectedLang}
                onEmergencyCall={handleEmergencyCall}
                API_BASE={API_BASE}
              />} />
              <Route path="/scanner" element={<ScannerView
                onNavigateTab={handleNavigateTab}
                onRefreshRecord={refreshRecord}
                patientRecord={patientRecord}
              />} />
              <Route path="/caregiver" element={<CaregiverView
                onNavigateTab={handleNavigateTab}
                selectedLang={selectedLang}
                onEmergencyCall={handleEmergencyCall}
                patientRecord={patientRecord}
              />} />
              <Route path="/copilot" element={<CopilotView
                patientRecord={patientRecord}
                API_BASE={API_BASE}
              />} />
              <Route path="/safety" element={<SafetyView
                patientRecord={patientRecord}
                onAcknowledgeRisk={handleAcknowledgeRisk}
                onNavigateTab={handleNavigateTab}
                selectedLang={selectedLang}
                onEmergencyCall={handleEmergencyCall}
                API_BASE={API_BASE}
              />} />
              <Route path="/adherence" element={<AdherenceView
                onNavigateTab={handleNavigateTab}
                selectedLang={selectedLang}
                patientRecord={patientRecord}
                onDoseAction={handleDoseAction}
              />} />
              <Route path="/medications" element={<MedicationsView
                patientData={patientData}
                patientRecord={patientRecord}
                onRemoveTreatment={handleRemoveTreatment}
                onDoseAction={handleDoseAction}
                API_BASE={API_BASE}
              />} />
              <Route path="/molecular" element={<MolecularView
                onNavigateTab={handleNavigateTab}
              />} />
              <Route path="/fda" element={<FdaSignalsView
                API_BASE={API_BASE}
                patientRecord={patientRecord}
              />} />
              <Route path="/landing" element={<LandingView
                onNavigateTab={handleNavigateTab}
              />} />
              <Route path="/admin" element={<AdminScannerView
                onNavigateTab={handleNavigateTab}
                selectedLang={selectedLang}
                onAddTreatment={handleAddTreatment}
                API_BASE={API_BASE}
                patientName={patientData.patient_name}
              />} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
            </div>
          </ProtectedRoute>
        )}
        </Suspense>

      </main>

      {/* Mobile Bottom Dock Navigation - Only for non-staff users */}
      {!isStaff && (
        <BottomNav
          activeTab={activeTab}
          onSelectTab={handleNavigateTab}
          selectedLang={selectedLang}
          onOpenAuditLedger={() => setIsAuditModalOpen(true)}
          onSignOut={handleSignOut}
        />
      )}

      {/* 21 CFR Part 11 Audit Ledger Modal */}
      <AuditLedgerModal
        isOpen={isAuditModalOpen}
        onClose={() => setIsAuditModalOpen(false)}
        API_BASE={API_BASE}
      />

    </div>
  );
}

export default function App() {
  return <AppContent />;
}