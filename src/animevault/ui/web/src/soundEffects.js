/**
 * Lightweight, zero-dependency Web Audio API sound effects for AnimeVault.
 * All cues fail silently if Web Audio is unavailable or blocked.
 */

let sharedCtx = null;

function getAudioContext() {
  if (typeof window === "undefined") return null;
  const Ctx = window.AudioContext || window.webkitAudioContext;
  if (!Ctx) return null;
  try {
    if (!sharedCtx || sharedCtx.state === "closed") {
      sharedCtx = new Ctx();
    }
    if (sharedCtx.state === "suspended") {
      sharedCtx.resume().catch(() => {});
    }
    return sharedCtx;
  } catch {
    return null;
  }
}

function playTone(ctx, { freq, endFreq = null, type = "sine", start = 0, duration = 0.12, gain = 0.06 }) {
  const now = ctx.currentTime + start;
  const osc = ctx.createOscillator();
  const amp = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, now);
  if (endFreq !== null) {
    osc.frequency.exponentialRampToValueAtTime(Math.max(40, endFreq), now + duration);
  }
  amp.gain.setValueAtTime(0.0001, now);
  amp.gain.exponentialRampToValueAtTime(gain, now + Math.min(0.02, duration * 0.25));
  amp.gain.exponentialRampToValueAtTime(0.0001, now + duration);
  osc.connect(amp);
  amp.connect(ctx.destination);
  osc.start(now);
  osc.stop(now + duration + 0.02);
}

const TIER_CHORDS = {
  SSS: [523.25, 659.25, 783.99, 1046.5, 1318.5],
  SS:  [493.88, 622.25, 739.99, 987.77],
  S:   [440.0, 554.37, 659.25, 880.0],
  A:   [392.0, 493.88, 587.33],
  B:   [349.23, 440.0],
  C:   [329.63, 392.0],
  D:   [293.66],
  E:   [261.63],
  F:   [220.0],
};

export function playFlipSound() {
  const ctx = getAudioContext();
  if (!ctx) return;
  try {
    playTone(ctx, { freq: 340, endFreq: 680, type: "triangle", duration: 0.09, gain: 0.045 });
  } catch { /* non-fatal */ }
}

export function playRevealSound(tier) {
  const ctx = getAudioContext();
  if (!ctx) return;
  const key = String(tier ?? "").trim().toUpperCase();
  const notes = TIER_CHORDS[key] || [329.63];
  const isHigh = key === "SSS" || key === "SS" || key === "S";
  try {
    notes.forEach((freq, i) => {
      playTone(ctx, {
        freq,
        type: isHigh ? "triangle" : "sine",
        start: i * 0.055,
        duration: isHigh ? 0.28 : 0.16,
        gain: isHigh ? 0.05 : 0.038,
      });
    });
  } catch { /* non-fatal */ }
}

export function playPullAllSound() {
  const ctx = getAudioContext();
  if (!ctx) return;
  try {
    playTone(ctx, { freq: 260, endFreq: 780, type: "sine", duration: 0.26, gain: 0.045 });
    playTone(ctx, { freq: 520, endFreq: 1040, type: "triangle", start: 0.08, duration: 0.24, gain: 0.03 });
  } catch { /* non-fatal */ }
}

export function playResetSound() {
  const ctx = getAudioContext();
  if (!ctx) return;
  try {
    playTone(ctx, { freq: 420, endFreq: 190, type: "sine", duration: 0.14, gain: 0.04 });
  } catch { /* non-fatal */ }
}

export function playOpenSound() {
  const ctx = getAudioContext();
  if (!ctx) return;
  try {
    playTone(ctx, { freq: 440, type: "sine", duration: 0.08, gain: 0.035 });
    playTone(ctx, { freq: 659.25, type: "sine", start: 0.05, duration: 0.12, gain: 0.035 });
  } catch { /* non-fatal */ }
}
