import React from 'react';
import {
  AbsoluteFill,
  Sequence,
  useCurrentFrame,
  useVideoConfig,
  spring,
  interpolate,
  Audio,
  staticFile,
  Img
} from 'remotion';

// High-end SaaS Components
const GlowBackground = ({ color = '#10b981', intensity = 0.25 }) => {
  const frame = useCurrentFrame();
  const shiftX = Math.sin(frame / 40) * 120;
  const shiftY = Math.cos(frame / 35) * 80;

  return (
    <AbsoluteFill style={{ backgroundColor: '#090d16', overflow: 'hidden' }}>
      {/* Background grid pattern */}
      <div
        style={{
          position: 'absolute',
          inset: 0,
          backgroundImage: `radial-gradient(rgba(255, 255, 255, 0.08) 1px, transparent 1px)`,
          backgroundSize: '40px 40px',
          opacity: 0.6,
        }}
      />
      {/* Dynamic blurred radial glow orb */}
      <div
        style={{
          position: 'absolute',
          top: `calc(40% + ${shiftY}px)`,
          left: `calc(50% + ${shiftX}px)`,
          width: 900,
          height: 600,
          transform: 'translate(-50%, -50%)',
          borderRadius: '50%',
          background: color,
          filter: 'blur(160px)',
          opacity: intensity,
        }}
      />
    </AbsoluteFill>
  );
};

const HeaderNav = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const opacity = interpolate(frame, [0, 15], [0, 1], { extrapolateRight: 'clamp' });
  const translateY = spring({ frame, fps, from: -30, to: 0, damping: 15 });

  return (
    <div
      style={{
        position: 'absolute',
        top: 36,
        left: 80,
        right: 80,
        height: 64,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '0 28px',
        background: 'rgba(15, 23, 42, 0.75)',
        backdropFilter: 'blur(16px)',
        borderRadius: 18,
        border: '1px solid rgba(255, 255, 255, 0.12)',
        boxShadow: '0 20px 40px rgba(0,0,0,0.4)',
        opacity,
        transform: `translateY(${translateY}px)`,
        zIndex: 100,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
        <div
          style={{
            width: 32,
            height: 32,
            borderRadius: 8,
            background: 'linear-gradient(135deg, #10b981 0%, #059669 100%)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            boxShadow: '0 0 20px rgba(16, 185, 129, 0.5)',
          }}
        >
          <span style={{ fontSize: 18 }}>💊</span>
        </div>
        <span style={{ color: '#fff', fontWeight: 800, fontSize: 24, letterSpacing: '-0.02em', fontFamily: 'system-ui' }}>
          SAFE CAP<span style={{ color: '#10b981' }}>⁺</span>
        </span>
        <span style={{ color: '#64748b', fontSize: 18, marginLeft: 8, fontFamily: 'system-ui' }}>
          | &nbsp; Neuro-Symbolic Medication Safety
        </span>
      </div>

      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 10,
          padding: '6px 18px',
          borderRadius: 24,
          background: 'rgba(56, 189, 248, 0.12)',
          border: '1px solid rgba(56, 189, 248, 0.3)',
        }}
      >
        <span style={{ fontSize: 15 }}>🏛️</span>
        <span style={{ color: '#38bdf8', fontSize: 15, fontWeight: 700, fontFamily: 'system-ui' }}>
          CIIA-6 National Innovation Exhibition
        </span>
      </div>
    </div>
  );
};

// 3D Perspective Window Mockup
const WindowMockup = ({ src, title, delay = 0, tilt = 12 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const progress = spring({
    frame: frame - delay,
    fps,
    config: { damping: 14, mass: 0.8, stiffness: 100 },
  });

  const scale = interpolate(progress, [0, 1], [0.85, 1]);
  const opacity = interpolate(progress, [0, 1], [0, 1]);
  const rotateX = interpolate(progress, [0, 1], [20, 4]);
  const rotateY = interpolate(progress, [0, 1], [-25, -tilt]);

  return (
    <div
      style={{
        perspective: 1200,
        opacity,
        transform: `scale(${scale})`,
        transition: 'all 0.1s ease',
      }}
    >
      <div
        style={{
          width: 980,
          height: 620,
          background: '#0f172a',
          borderRadius: 20,
          border: '1px solid rgba(255, 255, 255, 0.15)',
          boxShadow: '0 35px 80px -15px rgba(0, 0, 0, 0.8), 0 0 50px rgba(16, 185, 129, 0.2)',
          transform: `rotateX(${rotateX}deg) rotateY(${rotateY}deg)`,
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        {/* Window Chrome Title Bar */}
        <div
          style={{
            height: 44,
            background: 'rgba(30, 41, 59, 0.9)',
            borderBottom: '1px solid rgba(255, 255, 255, 0.08)',
            display: 'flex',
            alignItems: 'center',
            padding: '0 18px',
            gap: 8,
          }}
        >
          <div style={{ width: 12, height: 12, borderRadius: '50%', background: '#ef4444' }} />
          <div style={{ width: 12, height: 12, borderRadius: '50%', background: '#f59e0b' }} />
          <div style={{ width: 12, height: 12, borderRadius: '50%', background: '#10b981' }} />
          <span style={{ color: '#94a3b8', fontSize: 14, marginLeft: 16, fontFamily: 'system-ui', fontWeight: 500 }}>
            {title}
          </span>
        </div>
        <div style={{ flex: 1, position: 'relative' }}>
          <Img src={src} style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
        </div>
      </div>
    </div>
  );
};

// Scene 1: The Crisis (Frames 0 - 450 / 15s)
const SceneCrisis = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const titleProgress = spring({ frame, fps, config: { damping: 15 } });
  const titleY = interpolate(titleProgress, [0, 1], [40, 0]);

  return (
    <AbsoluteFill>
      <GlowBackground color="#ef4444" intensity={0.28} />
      <HeaderNav />

      <div style={{ position: 'absolute', top: 160, left: 100, right: 100 }}>
        <div
          style={{
            display: 'inline-block',
            padding: '6px 16px',
            borderRadius: 20,
            background: 'rgba(239, 68, 68, 0.18)',
            border: '1px solid rgba(239, 68, 68, 0.4)',
            color: '#f87171',
            fontWeight: 700,
            fontSize: 16,
            fontFamily: 'system-ui',
            marginBottom: 20,
          }}
        >
          THE GERIATRIC CRISIS
        </div>

        <h1
          style={{
            color: '#ffffff',
            fontSize: 72,
            fontWeight: 800,
            margin: 0,
            fontFamily: 'system-ui',
            letterSpacing: '-0.03em',
            lineHeight: 1.1,
            transform: `translateY(${titleY}px)`,
          }}
        >
          5 Million Senior Patients. <br />
          <span style={{ color: '#ef4444' }}>Zero Active Protection.</span>
        </h1>

        <p style={{ color: '#94a3b8', fontSize: 26, marginTop: 24, maxWidth: 880, fontFamily: 'system-ui', lineHeight: 1.4 }}>
          Standard prescription bottles are passive plastic vials. Routine reminder apps are simple alarms that notify patients to swallow pills—without knowing if the combination could cause internal bleeding or cardiac arrest.
        </p>

        {/* Bento Stat Cards */}
        <div style={{ display: 'flex', gap: 32, marginTop: 60 }}>
          {[
            { num: '5 to 8+', label: 'Daily Prescriptions per Senior', color: '#f87171', delay: 10 },
            { num: '₹18,000 Cr', label: 'Annual Indian ADE Burden', color: '#fb923c', delay: 20 },
            { num: '1.3M+', label: 'Preventable Adverse Events', color: '#ef4444', delay: 30 },
          ].map((card, i) => {
            const cardSpring = spring({ frame: frame - card.delay, fps, config: { damping: 12 } });
            const cardScale = interpolate(cardSpring, [0, 1], [0.8, 1]);
            const cardOp = interpolate(cardSpring, [0, 1], [0, 1]);

            return (
              <div
                key={i}
                style={{
                  flex: 1,
                  background: 'rgba(24, 32, 54, 0.8)',
                  backdropFilter: 'blur(12px)',
                  padding: '36px 32px',
                  borderRadius: 24,
                  border: '1px solid rgba(255, 255, 255, 0.1)',
                  boxShadow: '0 20px 40px rgba(0,0,0,0.5)',
                  transform: `scale(${cardScale})`,
                  opacity: cardOp,
                }}
              >
                <div style={{ fontSize: 56, fontWeight: 900, color: card.color, fontFamily: 'system-ui' }}>
                  {card.num}
                </div>
                <div style={{ fontSize: 20, color: '#e2e8f0', marginTop: 12, fontFamily: 'system-ui', fontWeight: 500 }}>
                  {card.label}
                </div>
                <div style={{ height: 4, width: 80, background: card.color, marginTop: 24, borderRadius: 2 }} />
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

// Scene 2: The Physical Solution & Dashboard (Frames 450 - 900 / 15s)
const SceneSolution = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill>
      <GlowBackground color="#10b981" intensity={0.25} />
      <HeaderNav />

      <div style={{ position: 'absolute', top: 160, left: 100, width: 680 }}>
        <div
          style={{
            display: 'inline-block',
            padding: '6px 16px',
            borderRadius: 20,
            background: 'rgba(16, 185, 129, 0.18)',
            border: '1px solid rgba(16, 185, 129, 0.4)',
            color: '#34d399',
            fontWeight: 700,
            fontSize: 16,
            fontFamily: 'system-ui',
            marginBottom: 20,
          }}
        >
          HARDWARE RETROFIT &amp; SMART INGESTION
        </div>

        <h1
          style={{
            color: '#ffffff',
            fontSize: 64,
            fontWeight: 800,
            margin: 0,
            fontFamily: 'system-ui',
            letterSpacing: '-0.03em',
            lineHeight: 1.15,
          }}
        >
          Push &amp; Turn Bottle. <br />
          <span style={{ color: '#10b981' }}>Sub-₹0.50 Thermal QR.</span>
        </h1>

        <p style={{ color: '#94a3b8', fontSize: 24, marginTop: 24, fontFamily: 'system-ui', lineHeight: 1.4 }}>
          No expensive ₹2,500 IoT electronics or batteries. A simple thermal label on standard child-resistant bottles enables zero-typing smartphone camera onboarding for senior citizens.
        </p>

        <div style={{ marginTop: 40, display: 'flex', flexDirection: 'column', gap: 16 }}>
          {[
            'Standard 4.00" × 2.30" high-density thermal label',
            'HMAC-SHA256 cryptographically authenticated QR code',
            '1-Click patient dose verification with audio confirmation',
          ].map((text, i) => (
            <div key={i} style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
              <div style={{ width: 24, height: 24, borderRadius: '50%', background: '#10b981', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                <span style={{ color: '#fff', fontSize: 14 }}>✓</span>
              </div>
              <span style={{ color: '#e2e8f0', fontSize: 20, fontFamily: 'system-ui' }}>{text}</span>
            </div>
          ))}
        </div>
      </div>

      <div style={{ position: 'absolute', top: 180, right: 80 }}>
        <WindowMockup
          src={staticFile('assets/screens/dashboard.png')}
          title="Live Patient Portal — Mrs. Sumitra Kulkarni"
          tilt={10}
        />
      </div>
    </AbsoluteFill>
  );
};

// Scene 3: Molecular AI & Cardiotoxicity (Frames 900 - 1350 / 15s)
const SceneMolecularAI = () => {
  return (
    <AbsoluteFill>
      <GlowBackground color="#8b5cf6" intensity={0.28} />
      <HeaderNav />

      <div style={{ position: 'absolute', top: 160, left: 100, width: 680 }}>
        <div
          style={{
            display: 'inline-block',
            padding: '6px 16px',
            borderRadius: 20,
            background: 'rgba(139, 92, 246, 0.18)',
            border: '1px solid rgba(139, 92, 246, 0.4)',
            color: '#a78bfa',
            fontWeight: 700,
            fontSize: 16,
            fontFamily: 'system-ui',
            marginBottom: 20,
          }}
        >
          NEURO-SYMBOLIC PHARMACOLOGY
        </div>

        <h1
          style={{
            color: '#ffffff',
            fontSize: 64,
            fontWeight: 800,
            margin: 0,
            fontFamily: 'system-ui',
            letterSpacing: '-0.03em',
            lineHeight: 1.15,
          }}
        >
          hERG Cardiotoxicity. <br />
          <span style={{ color: '#a78bfa' }}>ROC-AUC 0.8627.</span>
        </h1>

        <p style={{ color: '#94a3b8', fontSize: 24, marginTop: 24, fontFamily: 'system-ui', lineHeight: 1.4 }}>
          Trained on 655 ChEMBL bioactives with 2048-bit Morgan Fingerprints. Dual-stream Graph Neural Networks inspect 12 Tox21 pathways with real empirical split-conformal bounds.
        </p>

        {/* Live metric badge */}
        <div
          style={{
            marginTop: 40,
            padding: '24px 28px',
            borderRadius: 20,
            background: 'rgba(30, 27, 75, 0.7)',
            border: '1px solid rgba(139, 92, 246, 0.3)',
          }}
        >
          <div style={{ color: '#a78bfa', fontSize: 16, fontWeight: 700, fontFamily: 'system-ui' }}>
            CRITICAL INTERACTION DETECTED
          </div>
          <div style={{ color: '#ffffff', fontSize: 28, fontWeight: 800, marginTop: 8, fontFamily: 'system-ui' }}>
            Warfarin + Amiodarone
          </div>
          <div style={{ color: '#cbd5e1', fontSize: 18, marginTop: 6, fontFamily: 'system-ui' }}>
            hERG Blockade (0.6719) &amp; CYP2C9 metabolic conflict flagged in &lt; 5 ms.
          </div>
        </div>
      </div>

      <div style={{ position: 'absolute', top: 180, right: 80 }}>
        <WindowMockup
          src={staticFile('assets/screens/safety.png')}
          title="Live Molecular Safety Screen — MedGuard AI"
          tilt={10}
        />
      </div>
    </AbsoluteFill>
  );
};

// Scene 4: Vernacular Voice & Caregiver Loop (Frames 1350 - 1800 / 15s)
const SceneCaregiverAndVoice = () => {
  return (
    <AbsoluteFill>
      <GlowBackground color="#f59e0b" intensity={0.25} />
      <HeaderNav />

      <div style={{ position: 'absolute', top: 160, left: 100, width: 680 }}>
        <div
          style={{
            display: 'inline-block',
            padding: '6px 16px',
            borderRadius: 20,
            background: 'rgba(245, 158, 11, 0.18)',
            border: '1px solid rgba(245, 158, 11, 0.4)',
            color: '#fbbf24',
            fontWeight: 700,
            fontSize: 16,
            fontFamily: 'system-ui',
            marginBottom: 20,
          }}
        >
          VERNACULAR AUDIO &amp; CAREGIVER ESCALATION
        </div>

        <h1
          style={{
            color: '#ffffff',
            fontSize: 64,
            fontWeight: 800,
            margin: 0,
            fontFamily: 'system-ui',
            letterSpacing: '-0.03em',
            lineHeight: 1.15,
          }}
        >
          Spoken Marathi &amp; Hindi. <br />
          <span style={{ color: '#fbbf24' }}>Real-Time Family Alerts.</span>
        </h1>

        <p style={{ color: '#94a3b8', fontSize: 24, marginTop: 24, fontFamily: 'system-ui', lineHeight: 1.4 }}>
          Speaks clear instructions aloud in the patient's native language. If a high-criticality dose is missed, Server-Sent Events push alerts directly to Rahul Kulkarni's caregiver dashboard.
        </p>

        {/* Spoken Audio Banner */}
        <div
          style={{
            marginTop: 36,
            padding: '24px 28px',
            borderRadius: 20,
            background: 'rgba(45, 28, 10, 0.8)',
            border: '1px solid rgba(245, 158, 11, 0.4)',
          }}
        >
          <div style={{ color: '#fbbf24', fontSize: 18, fontWeight: 700, fontFamily: 'system-ui' }}>
            🔊 मराठी ऑडिओ सूचना (Live Spoken Marathi):
          </div>
          <div style={{ color: '#ffffff', fontSize: 24, fontWeight: 700, marginTop: 8, fontFamily: 'system-ui' }}>
            "सावधान: वॉरफेरिन सोबत कॉम्बीफ्लॅम घेऊ नका..."
          </div>
        </div>
      </div>

      <div style={{ position: 'absolute', top: 180, right: 80 }}>
        <WindowMockup
          src={staticFile('assets/screens/caregiver.png')}
          title="Caregiver Terminal — Real-Time Alert Monitor"
          tilt={10}
        />
      </div>
    </AbsoluteFill>
  );
};

// Scene 5: Outro & Commercial Scale (Frames 1800 - 2250 / 15s)
const SceneOutro = () => {
  return (
    <AbsoluteFill>
      <GlowBackground color="#10b981" intensity={0.3} />
      <HeaderNav />

      <div style={{ position: 'absolute', top: 220, left: 100, right: 100, textAlign: 'center' }}>
        <div
          style={{
            display: 'inline-block',
            padding: '8px 24px',
            borderRadius: 24,
            background: 'rgba(16, 185, 129, 0.2)',
            border: '1px solid rgba(16, 185, 129, 0.5)',
            color: '#34d399',
            fontWeight: 800,
            fontSize: 18,
            fontFamily: 'system-ui',
            marginBottom: 24,
          }}
        >
          🏛️ CIIA-6 NATIONAL INNOVATION EXHIBITION
        </div>

        <h1
          style={{
            color: '#ffffff',
            fontSize: 78,
            fontWeight: 900,
            fontFamily: 'system-ui',
            letterSpacing: '-0.04em',
            margin: 0,
          }}
        >
          SAFE CAP<span style={{ color: '#10b981' }}>⁺</span>
        </h1>

        <p style={{ color: '#94a3b8', fontSize: 32, marginTop: 18, fontFamily: 'system-ui' }}>
          Ready for National Scale Across Primary Health Centers &amp; Hospitals.
        </p>

        {/* Key USPs */}
        <div style={{ display: 'flex', gap: 32, justifyContent: 'center', marginTop: 60 }}>
          {[
            { title: 'Sub-₹0.50 Unit Economics', sub: 'Standard thermal printing retrofit' },
            { title: '21 CFR Part 11 Ledger', sub: 'SHA-256 tamper-evident log' },
            { title: 'Live Deployed Web App', sub: 'https://safecap-medguard.web.app' },
          ].map((card, i) => (
            <div
              key={i}
              style={{
                width: 360,
                background: 'rgba(20, 27, 45, 0.8)',
                backdropFilter: 'blur(16px)',
                padding: '32px 24px',
                borderRadius: 24,
                border: '1px solid rgba(16, 185, 129, 0.3)',
                boxShadow: '0 20px 50px rgba(0,0,0,0.5)',
              }}
            >
              <div style={{ color: '#34d399', fontSize: 26, fontWeight: 800, fontFamily: 'system-ui' }}>
                {card.title}
              </div>
              <div style={{ color: '#cbd5e1', fontSize: 18, marginTop: 10, fontFamily: 'system-ui' }}>
                {card.sub}
              </div>
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const Trailer = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: '#090d16' }}>
      {/* Voiceover tracks synced across sequences */}
      <Sequence from={0} durationInFrames={450}>
        <SceneCrisis />
        <Audio src={staticFile('audio/scene1_hook.mp3')} />
      </Sequence>

      <Sequence from={450} durationInFrames={450}>
        <SceneSolution />
        <Audio src={staticFile('audio/scene2_solution.mp3')} />
      </Sequence>

      <Sequence from={900} durationInFrames={450}>
        <SceneMolecularAI />
        <Audio src={staticFile('audio/scene5_ai_engine.mp3')} />
      </Sequence>

      <Sequence from={1350} durationInFrames={450}>
        <SceneCaregiverAndVoice />
        <Audio src={staticFile('audio/scene4_vernacular.mp3')} />
      </Sequence>

      <Sequence from={1800} durationInFrames={450}>
        <SceneOutro />
        <Audio src={staticFile('audio/scene8_commercialization.mp3')} />
      </Sequence>
    </AbsoluteFill>
  );
};
