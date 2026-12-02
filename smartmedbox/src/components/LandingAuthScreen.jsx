import React, { useState } from 'react';
import {
  ArrowRight,
  BellRing,
  Bluetooth,
  CheckCircle2,
  Mail,
  Package,
  Phone,
  QrCode,
  Shield,
  ShieldCheck,
  Stethoscope,
  User,
  Users,
} from 'lucide-react';

const ROLES = [
  {
    id: 'PATIENT',
    title: 'Patient',
    subtitle: 'Schedule, alarms & Smart Box',
    defaultName: 'Ramesh Deshmukh',
    icon: User,
  },
  {
    id: 'CAREGIVER',
    title: 'Caregiver',
    subtitle: 'Monitor family adherence',
    defaultName: 'Sneha Deshmukh',
    icon: Users,
  },
  {
    id: 'DOCTOR',
    title: 'Doctor',
    subtitle: 'Reports & prescriptions',
    defaultName: 'Dr. Arvind Joshi',
    icon: Stethoscope,
  },
];

export default function LandingAuthScreen({ scannedPack, onEnterApp }) {
  const [selectedRole, setSelectedRole] = useState('PATIENT');
  const [mode, setMode] = useState('signin'); // signin | signup
  const [authMethod, setAuthMethod] = useState('otp'); // otp | email | google
  const [phone, setPhone] = useState('+91 98204 51120');
  const [otp, setOtp] = useState('4829');
  const [email, setEmail] = useState('ramesh.deshmukh@example.com');
  const [fullName, setFullName] = useState('Ramesh Deshmukh');

  const activeRoleObj = ROLES.find((r) => r.id === selectedRole);

  const handleSubmit = (e) => {
    e.preventDefault();
    onEnterApp({
      role: selectedRole,
      name: mode === 'signup' && fullName.trim() ? fullName.trim() : activeRoleObj.defaultName,
      phone,
      email,
    });
  };

  return (
    <div className="app-shell" style={{ justifyContent: 'center', padding: '28px 18px' }}>
      <div
        className="animate-in"
        style={{
          maxWidth: 980,
          width: '100%',
          margin: '0 auto',
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
          gap: 24,
          alignItems: 'center',
        }}
      >
        {/* Left Hero Column */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div
              style={{
                width: 48,
                height: 48,
                borderRadius: 15,
                background: 'var(--primary-grad)',
                color: '#fff',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                boxShadow: '0 10px 24px rgba(68, 97, 242, 0.28)',
              }}
            >
              <Package size={25} />
            </div>
            <div>
              <div style={{ fontSize: 21, fontWeight: 800, letterSpacing: '-0.02em' }}>SmartMedBox</div>
              <div style={{ fontSize: 12.5, color: 'var(--text-muted)', fontWeight: 600 }}>
                Medication Care &amp; Smart Pillbox
              </div>
            </div>
          </div>

          <h1
            style={{
              margin: 0,
              fontSize: 36,
              lineHeight: 1.15,
              fontWeight: 800,
              letterSpacing: '-0.03em',
            }}
          >
            Never Miss a Dose. <br />
            <span style={{ color: 'var(--primary)' }}>Verified by Weight &amp; QR.</span>
          </h1>

          <p style={{ margin: 0, fontSize: 15, lineHeight: 1.55, color: 'var(--text-muted)' }}>
            Scan your medicine pack QR to verify authenticity and expiry, receive timely audio reminders, and track every tablet automatically via Bluetooth weight sensors.
          </p>

          {scannedPack && (
            <div
              className="card"
              style={{
                background: 'var(--success-soft)',
                borderColor: '#86efac',
                padding: '14px 16px',
                display: 'flex',
                alignItems: 'center',
                gap: 12,
              }}
            >
              <ShieldCheck size={24} color="#10b981" />
              <div>
                <div style={{ fontWeight: 800, fontSize: 14, color: '#065f46' }}>
                  QR Pack Verified: {scannedPack.name}
                </div>
                <div style={{ fontSize: 12, color: '#047857' }}>
                  Batch {scannedPack.batchNumber} • Exp {scannedPack.expiryDate} • Sign in to link pack
                </div>
              </div>
            </div>
          )}

          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {[
              { icon: QrCode, text: 'Instant QR batch, authenticity & expiry check' },
              { icon: BellRing, text: 'Scheduled alarms with snooze & dose logging' },
              { icon: Bluetooth, text: '4-cell Bluetooth weight sensors track remaining tablets' },
            ].map((item, idx) => {
              const Icon = item.icon;
              return (
                <div key={idx} style={{ display: 'flex', alignItems: 'center', gap: 10, fontSize: 13.5, fontWeight: 600 }}>
                  <div
                    style={{
                      width: 32,
                      height: 32,
                      borderRadius: 10,
                      background: 'var(--primary-soft)',
                      color: 'var(--primary)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      flexShrink: 0,
                    }}
                  >
                    <Icon size={16} />
                  </div>
                  <span>{item.text}</span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Right Role-Based Sign-In / Sign-Up Card */}
        <div className="card" style={{ padding: 26, borderRadius: 26 }}>
          {/* Sign In / Sign Up Toggle */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: '1fr 1fr',
              background: 'var(--surface-soft)',
              padding: 4,
              borderRadius: 14,
              border: '1px solid var(--border)',
              marginBottom: 18,
            }}
          >
            {[
              { id: 'signin', label: 'Sign In' },
              { id: 'signup', label: 'Create Account' },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setMode(t.id)}
                style={{
                  padding: '9px 12px',
                  borderRadius: 10,
                  border: 'none',
                  background: mode === t.id ? '#fff' : 'transparent',
                  color: mode === t.id ? 'var(--primary)' : 'var(--text-muted)',
                  fontWeight: 700,
                  fontSize: 13,
                  boxShadow: mode === t.id ? '0 2px 8px rgba(21,25,44,0.06)' : 'none',
                }}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* Role Selection */}
          <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', marginBottom: 8 }}>
            SELECT YOUR ROLE
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 8, marginBottom: 18 }}>
            {ROLES.map((r) => {
              const Icon = r.icon;
              const active = selectedRole === r.id;
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => {
                    setSelectedRole(r.id);
                    setFullName(r.defaultName);
                  }}
                  style={{
                    padding: '12px 8px',
                    borderRadius: 16,
                    border: active ? '2px solid var(--primary)' : '1px solid var(--border)',
                    background: active ? 'var(--primary-soft)' : '#fff',
                    display: 'flex',
                    flexDirection: 'column',
                    alignItems: 'center',
                    gap: 5,
                    textAlign: 'center',
                    transition: 'all 0.15s ease',
                  }}
                >
                  <div
                    style={{
                      width: 34,
                      height: 34,
                      borderRadius: 10,
                      background: active ? 'var(--primary)' : 'var(--surface-soft)',
                      color: active ? '#fff' : 'var(--text-muted)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                    }}
                  >
                    <Icon size={17} />
                  </div>
                  <div style={{ fontSize: 12.5, fontWeight: 800, color: 'var(--text)' }}>{r.title}</div>
                  <div style={{ fontSize: 10.5, color: 'var(--text-muted)', lineHeight: 1.2 }}>{r.subtitle}</div>
                </button>
              );
            })}
          </div>

          {/* Auth Method Pills */}
          <div style={{ display: 'flex', gap: 8, marginBottom: 14 }}>
            {[
              { id: 'otp', label: 'Phone + OTP', icon: Phone },
              { id: 'email', label: 'Email', icon: Mail },
              { id: 'google', label: 'Google', icon: Shield },
            ].map((m) => {
              const MIcon = m.icon;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setAuthMethod(m.id)}
                  className={`btn ${authMethod === m.id ? 'btn-primary' : 'btn-outline'}`}
                  style={{ flex: 1, padding: '8px 10px', fontSize: 12 }}
                >
                  <MIcon size={13} /> {m.label}
                </button>
              );
            })}
          </div>

          {/* Form Inputs */}
          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {mode === 'signup' && (
              <div>
                <label style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)' }}>Full Name</label>
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Enter your name"
                  style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid var(--border)', marginTop: 4, fontSize: 13.5 }}
                />
              </div>
            )}

            {authMethod === 'otp' && (
              <div style={{ display: 'grid', gridTemplateColumns: '1.5fr 1fr', gap: 10 }}>
                <div>
                  <label style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)' }}>Phone Number</label>
                  <input
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid var(--border)', marginTop: 4, fontSize: 13.5 }}
                  />
                </div>
                <div>
                  <label style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)' }}>OTP</label>
                  <input
                    value={otp}
                    onChange={(e) => setOtp(e.target.value)}
                    style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid var(--border)', marginTop: 4, fontSize: 13.5 }}
                  />
                </div>
              </div>
            )}

            {authMethod === 'email' && (
              <div>
                <label style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)' }}>Email Address</label>
                <input
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  style={{ width: '100%', padding: '10px 12px', borderRadius: 12, border: '1px solid var(--border)', marginTop: 4, fontSize: 13.5 }}
                />
              </div>
            )}

            {authMethod === 'google' && (
              <div
                style={{
                  padding: '12px 14px',
                  borderRadius: 12,
                  background: 'var(--surface-soft)',
                  border: '1px solid var(--border)',
                  fontSize: 12.5,
                  color: 'var(--text-muted)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 8,
                }}
              >
                <CheckCircle2 size={16} color="#10b981" />
                Signed in with Google as <strong style={{ color: 'var(--text)' }}>{email}</strong>
              </div>
            )}

            <button type="submit" className="btn btn-primary" style={{ padding: '13px 18px', fontSize: 14, marginTop: 4 }}>
              {mode === 'signup' ? `Sign Up & Continue as ${activeRoleObj.title}` : `Continue as ${activeRoleObj.title}`}
              <ArrowRight size={16} />
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
