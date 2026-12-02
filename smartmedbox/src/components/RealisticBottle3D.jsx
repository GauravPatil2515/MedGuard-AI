import React, { useState } from 'react';
import { QrCode, Rotate3d } from 'lucide-react';

export default function RealisticBottle3D({
  medicine,
  capOpen,
  qrScanning,
  qrVerified,
  viewMode = '3d',
  onToggleCap,
}) {
  const [tilt, setTilt] = useState({ x: 4, y: -14 });

  const handleMouseMove = (e) => {
    if (viewMode !== '3d') return;
    const rect = e.currentTarget.getBoundingClientRect();
    const nx = (e.clientX - rect.left) / rect.width - 0.5;
    const ny = (e.clientY - rect.top) / rect.height - 0.5;
    setTilt({ x: -ny * 14, y: nx * 24 });
  };

  const handleMouseLeave = () => {
    setTilt({ x: 4, y: -14 });
  };

  const remainingRatio = Math.max(0, Math.min(1, medicine.remainingQty / medicine.dispensedQty));
  const visiblePills = Math.max(0, Math.round(remainingRatio * 14));

  return (
    <div
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '18px 12px 10px',
        perspective: 1000,
        userSelect: 'none',
      }}
    >
      <div
        style={{
          transform:
            viewMode === '3d'
              ? `rotateX(${tilt.x}deg) rotateY(${tilt.y}deg)`
              : 'rotateX(0deg) rotateY(0deg)',
          transition: 'transform 0.28s cubic-bezier(0.22, 1, 0.36, 1)',
          transformStyle: 'preserve-3d',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          position: 'relative',
        }}
      >
        {/* 3D Ribbed Child-Resistant Push-and-Turn Cap */}
        <div
          onClick={onToggleCap}
          title="Click to twist & open cap"
          style={{
            width: 112,
            height: 44,
            cursor: 'pointer',
            position: 'relative',
            zIndex: 10,
            transform: capOpen
              ? 'translateY(-28px) rotateZ(-16deg) rotateX(12deg)'
              : 'translateY(0px)',
            transition: 'transform 0.45s cubic-bezier(0.22, 1, 0.36, 1)',
          }}
        >
          {/* Top Elliptical Cap Surface with QR */}
          <div
            style={{
              position: 'absolute',
              top: -8,
              left: 4,
              right: 4,
              height: 18,
              borderRadius: '50%',
              background: 'linear-gradient(180deg, #ffffff 0%, #e2e8f0 100%)',
              border: '1.5px solid #cbd5e1',
              boxShadow: 'inset 0 2px 4px rgba(255,255,255,0.9)',
            }}
          />

          {/* Cylindrical Ribbed Cap Side */}
          <div
            style={{
              position: 'absolute',
              top: 2,
              left: 0,
              right: 0,
              bottom: 0,
              borderRadius: '10px 10px 6px 6px',
              background:
                viewMode === '3d'
                  ? 'repeating-linear-gradient(90deg, #f8fafc 0px, #f8fafc 5px, #cbd5e1 5px, #cbd5e1 8px)'
                  : '#f8fafc',
              border: '1.5px solid #94a3b8',
              boxShadow:
                viewMode === '3d'
                  ? '0 10px 20px rgba(15, 23, 42, 0.18), inset -12px 0 18px rgba(15,23,42,0.12), inset 10px 0 14px rgba(255,255,255,0.85)'
                  : 'none',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            {/* Front QR Badge on Cap */}
            <div
              style={{
                background: '#fff',
                padding: '3px 7px',
                borderRadius: 6,
                border: '1.5px solid #4f6ef7',
                display: 'flex',
                alignItems: 'center',
                gap: 4,
                boxShadow: '0 2px 6px rgba(79,110,247,0.2)',
              }}
            >
              <QrCode size={15} color="#4f6ef7" />
              <span style={{ fontSize: 9, fontWeight: 800, color: '#0f172a' }}>QR</span>
            </div>
          </div>

          {/* Laser Scan Beam Animation */}
          {qrScanning && (
            <div
              className="qr-scan-beam"
              style={{
                position: 'absolute',
                left: -6,
                right: -6,
                height: 3,
                background: '#10b981',
                boxShadow: '0 0 14px 3px rgba(16, 185, 129, 0.85)',
                borderRadius: 99,
                zIndex: 20,
              }}
            />
          )}
        </div>

        {/* Bottle Threaded Neck */}
        <div
          style={{
            width: 84,
            height: 14,
            background:
              viewMode === '3d'
                ? 'linear-gradient(90deg, #94a3b8 0%, #f1f5f9 35%, #cbd5e1 75%, #64748b 100%)'
                : '#e2e8f0',
            borderLeft: '1px solid #64748b',
            borderRight: '1px solid #64748b',
            marginTop: -2,
            zIndex: 5,
          }}
        />

        {/* Tapered Amber Bottle Shoulder */}
        <div
          style={{
            width: 136,
            height: 22,
            clipPath: 'polygon(18% 0%, 82% 0%, 100% 100%, 0% 100%)',
            background:
              viewMode === '3d'
                ? 'linear-gradient(90deg, #78350f 0%, #d97706 28%, #f59e0b 45%, #b45309 75%, #451a03 100%)'
                : '#fef3c7',
            marginTop: -1,
          }}
        />

        {/* Cylindrical Amber Bottle Body */}
        <div
          style={{
            width: 136,
            height: 162,
            borderRadius: '4px 4px 18px 18px',
            background:
              viewMode === '3d'
                ? 'linear-gradient(90deg, #5c2808 0%, #b45309 22%, #f59e0b 36%, #d97706 58%, #92400e 84%, #451a03 100%)'
                : '#fffbeb',
            border: viewMode === '3d' ? '1.5px solid #451a03' : '2px dashed #d97706',
            boxShadow:
              viewMode === '3d'
                ? '0 22px 38px rgba(69, 26, 3, 0.35), inset 0 -10px 16px rgba(0,0,0,0.35)'
                : 'none',
            position: 'relative',
            overflow: 'hidden',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '0 8px',
          }}
        >
          {/* Vertical Glossy Glass Specular Highlight */}
          {viewMode === '3d' && (
            <div
              style={{
                position: 'absolute',
                top: 0,
                bottom: 0,
                left: 24,
                width: 14,
                background: 'linear-gradient(180deg, rgba(255,255,255,0.42), rgba(255,255,255,0.08))',
                filter: 'blur(2px)',
                pointerEvents: 'none',
              }}
            />
          )}

          {/* Visible 3D Tablets Inside Bottom of Bottle */}
          <div
            style={{
              position: 'absolute',
              bottom: 8,
              left: 10,
              right: 10,
              display: 'flex',
              flexWrap: 'wrap-reverse',
              justifyContent: 'center',
              gap: 3,
              opacity: 0.72,
              pointerEvents: 'none',
            }}
          >
            {Array.from({ length: visiblePills }).map((_, idx) => (
              <span
                key={idx}
                style={{
                  width: 14,
                  height: 8,
                  borderRadius: 99,
                  background: 'radial-gradient(circle at 35% 30%, #ffffff, #cbd5e1)',
                  boxShadow: '0 1px 2px rgba(0,0,0,0.35)',
                }}
              />
            ))}
          </div>

          {/* Wrapped Pharmacy Label */}
          <div
            style={{
              width: '100%',
              background:
                viewMode === '3d'
                  ? 'linear-gradient(90deg, #e2e8f0 0%, #ffffff 28%, #ffffff 78%, #cbd5e1 100%)'
                  : '#ffffff',
              borderRadius: 8,
              padding: '9px 8px',
              textAlign: 'center',
              border: '1px solid rgba(255,255,255,0.8)',
              boxShadow: '0 4px 12px rgba(0,0,0,0.22)',
              position: 'relative',
              zIndex: 4,
              marginTop: -18,
            }}
          >
            <div style={{ fontSize: 8.5, fontWeight: 800, color: '#4f6ef7', letterSpacing: '0.05em' }}>
              SMARTMEDBOX RX
            </div>
            <div style={{ fontSize: 12, fontWeight: 800, color: '#0f172a', marginTop: 2, lineHeight: 1.15 }}>
              {medicine.name}
            </div>
            <div style={{ fontSize: 9.5, color: '#64748b', marginTop: 2 }}>
              {medicine.remainingQty}/{medicine.dispensedQty} Tabs • {medicine.batchNumber}
            </div>
            <div
              style={{
                marginTop: 5,
                fontSize: 8.5,
                fontWeight: 700,
                color: qrVerified ? '#10b981' : '#f59e0b',
              }}
            >
              {qrScanning ? 'Verifying QR...' : qrVerified ? '✓ Authentic • Exp ' + medicine.expiryDate : 'Tap Scan QR'}
            </div>
          </div>
        </div>

        {/* Realistic Ground Contact Shadow */}
        {viewMode === '3d' && (
          <div
            style={{
              width: 118,
              height: 16,
              marginTop: -6,
              borderRadius: '50%',
              background: 'radial-gradient(ellipse at center, rgba(15,23,42,0.28) 0%, rgba(15,23,42,0) 70%)',
            }}
          />
        )}
      </div>

      <div
        style={{
          fontSize: 11.5,
          color: 'var(--text-muted)',
          marginTop: 6,
          fontWeight: 600,
          display: 'flex',
          alignItems: 'center',
          gap: 5,
        }}
      >
        <Rotate3d size={14} color="var(--primary)" />
        {viewMode === '3d' ? 'Hover to tilt 3D bottle • Click cap to open' : '2D Technical Bottle Cutaway'}
      </div>
    </div>
  );
}
