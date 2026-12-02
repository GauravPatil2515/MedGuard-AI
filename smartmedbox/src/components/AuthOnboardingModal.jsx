import React, { useState } from 'react';
import { Phone, Mail, Shield, Stethoscope, UserCheck } from 'lucide-react';

export default function AuthOnboardingModal({ patient, onUpdatePatient, onClose }) {
  const [authMethod, setAuthMethod] = useState('otp');
  const [phone, setPhone] = useState(patient.phone);
  const [otp, setOtp] = useState('4829');
  const [email, setEmail] = useState(patient.email);
  const [name, setName] = useState(patient.name);
  const [condition, setCondition] = useState(patient.condition);
  const [doctorConsent, setDoctorConsent] = useState(patient.linkedDoctor.consentGranted);

  const handleSave = (e) => {
    e.preventDefault();
    onUpdatePatient({
      ...patient,
      name,
      phone,
      email,
      condition,
      linkedDoctor: {
        ...patient.linkedDoctor,
        consentGranted: doctorConsent,
      },
    });
    onClose();
  };

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        background: 'rgba(15, 23, 42, 0.55)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: 16,
        zIndex: 1000,
      }}
    >
      <div className="card" style={{ maxWidth: 480, width: '100%', padding: 24 }}>
        <span className="badge badge-blue">PATIENT &amp; GUARDIAN PROFILE</span>
        <h2 style={{ margin: '10px 0 4px', fontSize: 20 }}>Sign In &amp; Link Doctor</h2>
        <p style={{ margin: '0 0 16px', fontSize: 13, color: 'var(--text-muted)' }}>
          Sign in via Phone + OTP, Email, or Social Login and manage doctor consent.
        </p>

        {/* Auth Method Selector */}
        <div style={{ display: 'flex', gap: 8, marginBottom: 14 }}>
          <button
            type="button"
            className={`btn ${authMethod === 'otp' ? 'btn-primary' : 'btn-outline'}`}
            onClick={() => setAuthMethod('otp')}
            style={{ flex: 1, fontSize: 12 }}
          >
            <Phone size={14} /> Phone + OTP
          </button>
          <button
            type="button"
            className={`btn ${authMethod === 'email' ? 'btn-primary' : 'btn-outline'}`}
            onClick={() => setAuthMethod('email')}
            style={{ flex: 1, fontSize: 12 }}
          >
            <Mail size={14} /> Email
          </button>
          <button
            type="button"
            className={`btn ${authMethod === 'social' ? 'btn-primary' : 'btn-outline'}`}
            onClick={() => setAuthMethod('social')}
            style={{ flex: 1, fontSize: 12 }}
          >
            <Shield size={14} /> Google
          </button>
        </div>

        <form onSubmit={handleSave} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          {authMethod === 'otp' && (
            <div className="grid-2">
              <div>
                <label style={{ fontSize: 12, fontWeight: 600 }}>Phone Number</label>
                <input
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  style={{ width: '100%', padding: '9px 12px', borderRadius: 10, border: '1px solid var(--border)', marginTop: 4 }}
                />
              </div>
              <div>
                <label style={{ fontSize: 12, fontWeight: 600 }}>One-Time Password</label>
                <input
                  value={otp}
                  onChange={(e) => setOtp(e.target.value)}
                  style={{ width: '100%', padding: '9px 12px', borderRadius: 10, border: '1px solid var(--border)', marginTop: 4 }}
                />
              </div>
            </div>
          )}

          {authMethod === 'email' && (
            <div>
              <label style={{ fontSize: 12, fontWeight: 600 }}>Email Address</label>
              <input
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                style={{ width: '100%', padding: '9px 12px', borderRadius: 10, border: '1px solid var(--border)', marginTop: 4 }}
              />
            </div>
          )}

          <div>
            <label style={{ fontSize: 12, fontWeight: 600 }}>Patient Name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              style={{ width: '100%', padding: '9px 12px', borderRadius: 10, border: '1px solid var(--border)', marginTop: 4 }}
            />
          </div>

          <div>
            <label style={{ fontSize: 12, fontWeight: 600 }}>Medical Condition</label>
            <input
              value={condition}
              onChange={(e) => setCondition(e.target.value)}
              style={{ width: '100%', padding: '9px 12px', borderRadius: 10, border: '1px solid var(--border)', marginTop: 4 }}
            />
          </div>

          {/* Doctor Consent Link */}
          <label
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              padding: 12,
              borderRadius: 12,
              background: 'var(--primary-soft)',
              border: '1px solid #bfdbfe',
              cursor: 'pointer',
              fontSize: 13,
            }}
          >
            <input
              type="checkbox"
              checked={doctorConsent}
              onChange={(e) => setDoctorConsent(e.target.checked)}
            />
            <Stethoscope size={16} color="#2563eb" />
            <span>
              <strong>Consent:</strong> Share live adherence reports with {patient.linkedDoctor.name}
            </span>
          </label>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 6 }}>
            <button type="button" className="btn btn-outline" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary">
              <UserCheck size={16} /> Save &amp; Continue
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
