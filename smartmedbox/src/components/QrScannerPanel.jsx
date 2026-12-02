import React, { useEffect, useState } from 'react';
import QRCode from 'qrcode';
import { QrCode, ShieldCheck, Calendar, PackageCheck, Printer, ScanLine } from 'lucide-react';
import { QR_PACK_CATALOG } from '../data/mockDatabase';

export default function QrScannerPanel({ linkedPacks, onScanPack }) {
  const [selectedCode, setSelectedCode] = useState('GLM-2026-412');
  const [qrDataUrl, setQrDataUrl] = useState('');
  const [manualInput, setManualInput] = useState('GLM-2026-412');
  const [scanResult, setScanResult] = useState(null);

  const activeCatalogItem = QR_PACK_CATALOG[selectedCode] || QR_PACK_CATALOG['GLM-2026-412'];

  useEffect(() => {
    const baseUrl = window.location.origin + window.location.pathname;
    const payload = `${baseUrl}?qr=${activeCatalogItem.qrCodeId}`;
    QRCode.toDataURL(payload, { width: 220, margin: 1, color: { dark: '#0f172a', light: '#ffffff' } })
      .then(setQrDataUrl)
      .catch(() => {});
  }, [activeCatalogItem.qrCodeId]);

  const handleTriggerScan = (codeToScan) => {
    const clean = (codeToScan || '').trim().toUpperCase();
    const found = QR_PACK_CATALOG[clean];
    if (!found) {
      setScanResult({
        ok: false,
        message: `QR "${clean}" not found in pharmacy registry. Potential counterfeit or unverified pack.`,
      });
      return;
    }
    onScanPack(found.qrCodeId);
    setScanResult({
      ok: true,
      pack: found,
      message: `${found.name} verified (Batch ${found.batchNumber}, Exp ${found.expiryDate}) and linked to patient profile!`,
    });
  };

  return (
    <div className="grid-2">
      {/* Left: Bottle Cap / Blister Pack QR Generator & Print Link */}
      <div className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 16 }}>
        <div>
          <span className="badge badge-blue">PACK &amp; CAP VERIFICATION</span>
          <h2 style={{ margin: '10px 0 6px', fontSize: 20 }}>Bottle Cap &amp; Blister Pack QR Code</h2>
          <p style={{ margin: 0, fontSize: 13, color: 'var(--text-muted)' }}>
            Point your smartphone camera at this QR code (or print the label) to open the verified drug record directly.
          </p>

          <div style={{ display: 'flex', gap: 8, marginTop: 14, flexWrap: 'wrap' }}>
            {Object.values(QR_PACK_CATALOG).map((item) => (
              <button
                key={item.qrCodeId}
                className={`btn ${selectedCode === item.qrCodeId ? 'btn-primary' : 'btn-outline'}`}
                onClick={() => {
                  setSelectedCode(item.qrCodeId);
                  setManualInput(item.qrCodeId);
                }}
                style={{ fontSize: 12, padding: '8px 12px' }}
              >
                {item.name}
              </button>
            ))}
          </div>

          <div
            style={{
              marginTop: 16,
              padding: 18,
              borderRadius: 14,
              background: 'var(--surface-alt)',
              border: '1px solid var(--border)',
              display: 'flex',
              alignItems: 'center',
              gap: 18,
              flexWrap: 'wrap',
            }}
          >
            {qrDataUrl && (
              <img
                src={qrDataUrl}
                alt={`QR for ${activeCatalogItem.name}`}
                style={{ width: 150, height: 150, borderRadius: 10, border: '1px solid var(--border)', background: '#fff', padding: 6 }}
              />
            )}
            <div style={{ flex: 1, minWidth: 200 }}>
              <div style={{ fontWeight: 800, fontSize: 17 }}>{activeCatalogItem.name}</div>
              <div style={{ fontSize: 13, color: 'var(--text-muted)', marginTop: 4 }}>
                {activeCatalogItem.dispensedQty} Tablets • {activeCatalogItem.manufacturer}
              </div>
              <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 4, fontSize: 13 }}>
                <span><strong>Batch:</strong> {activeCatalogItem.batchNumber}</span>
                <span><strong>Expiry:</strong> {activeCatalogItem.expiryDate}</span>
                <span><strong>Smart Box Slot:</strong> {activeCatalogItem.cellId}</span>
              </div>
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <a
            href="./printable-qr-label.html"
            target="_blank"
            rel="noreferrer"
            className="btn btn-outline"
            style={{ textDecoration: 'none', flex: 1 }}
          >
            <Printer size={16} />
            Open Printable Bottle Cap Label
          </a>
        </div>
      </div>

      {/* Right: In-App Scanner & Authenticity Result */}
      <div className="card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: 16 }}>
        <div>
          <span className="badge badge-teal">IN-APP QR SCANNER</span>
          <h2 style={{ margin: '10px 0 6px', fontSize: 20 }}>Verify Authenticity, Batch &amp; Expiry</h2>
          <p style={{ margin: 0, fontSize: 13, color: 'var(--text-muted)' }}>
            Simulate scanning a dispensed QR pack or enter a batch QR ID to link it to the patient profile.
          </p>

          <div style={{ display: 'flex', gap: 10, marginTop: 16 }}>
            <input
              type="text"
              value={manualInput}
              onChange={(e) => setManualInput(e.target.value)}
              placeholder="Enter QR Code ID (e.g. GLM-2026-412)"
              style={{
                flex: 1,
                padding: '10px 14px',
                borderRadius: 12,
                border: '1px solid var(--border)',
                fontSize: 14,
              }}
            />
            <button className="btn btn-primary" onClick={() => handleTriggerScan(manualInput)}>
              <ScanLine size={16} />
              Scan &amp; Verify
            </button>
          </div>

          {scanResult && (
            <div
              style={{
                marginTop: 16,
                padding: 16,
                borderRadius: 14,
                background: scanResult.ok ? 'var(--success-soft)' : 'var(--danger-soft)',
                border: `1px solid ${scanResult.ok ? '#86efac' : '#fca5a5'}`,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 700, color: scanResult.ok ? 'var(--success)' : 'var(--danger)' }}>
                <ShieldCheck size={18} />
                {scanResult.ok ? 'AUTHENTICITY VERIFIED' : 'VERIFICATION FAILED'}
              </div>
              <p style={{ margin: '6px 0 0', fontSize: 13 }}>{scanResult.message}</p>
              {scanResult.ok && (
                <div style={{ display: 'flex', gap: 16, marginTop: 10, fontSize: 12, fontWeight: 600 }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                    <PackageCheck size={14} /> Batch: {scanResult.pack.batchNumber}
                  </span>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                    <Calendar size={14} /> Exp: {scanResult.pack.expiryDate}
                  </span>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Linked Packs */}
        <div style={{ borderTop: '1px solid var(--border)', paddingTop: 14 }}>
          <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--text-muted)', marginBottom: 8 }}>
            LINKED MEDICINE PACKS ({linkedPacks.length})
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {linkedPacks.map((p) => (
              <div
                key={p.qrCodeId}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '8px 12px',
                  borderRadius: 10,
                  background: 'var(--surface-alt)',
                  fontSize: 13,
                }}
              >
                <span>
                  <QrCode size={14} style={{ verticalAlign: 'middle', marginRight: 6, color: 'var(--primary)' }} />
                  <strong>{p.name}</strong> ({p.batchNumber})
                </span>
                <span className="badge badge-green">Exp {p.expiryDate}</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
