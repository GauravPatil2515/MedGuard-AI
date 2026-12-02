// Lightweight Web Audio API sound generator for scheduled alarms & box chimes
let audioCtx = null;
let alarmInterval = null;

function getAudioContext() {
  if (!audioCtx && typeof window !== 'undefined') {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (AudioCtx) {
      audioCtx = new AudioCtx();
    }
  }
  if (audioCtx && audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

export function playTone(freq = 880, duration = 0.18, type = 'sine', volume = 0.2) {
  const ctx = getAudioContext();
  if (!ctx) return;
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, ctx.currentTime);
  gain.gain.setValueAtTime(volume, ctx.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + duration);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start();
  osc.stop(ctx.currentTime + duration);
}

export function playSuccessChime() {
  playTone(587.33, 0.12, 'triangle', 0.18);
  setTimeout(() => playTone(880, 0.22, 'triangle', 0.2), 110);
}

export function startMedicationAlarm() {
  stopMedicationAlarm();
  const pulse = () => {
    playTone(987.77, 0.15, 'square', 0.12);
    setTimeout(() => playTone(1318.51, 0.18, 'square', 0.12), 180);
  };
  pulse();
  alarmInterval = setInterval(pulse, 1400);
}

export function stopMedicationAlarm() {
  if (alarmInterval) {
    clearInterval(alarmInterval);
    alarmInterval = null;
  }
}
