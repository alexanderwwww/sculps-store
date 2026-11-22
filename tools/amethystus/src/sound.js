// Soft chiptune blips, original, made with WebAudio square/triangle oscillators. Off by default; the SOUND menu
// item (a click) turns it on, which is also what browsers require before audio may start.
let ac = null, on = false, last = 0;
export function soundOn() { return on; }
export function setSound(v) {
  on = !!v;
  if (on && !ac) { try { ac = new (window.AudioContext || window.webkitAudioContext)(); } catch { on = false; } }
  if (ac && ac.state === "suspended") ac.resume().catch(() => {});
  return on;
}
function tone(freq, dur, type = "square", vol = 0.03, when = 0) {
  if (!on || !ac) return;
  const t = ac.currentTime + when, o = ac.createOscillator(), g = ac.createGain();
  o.type = type; o.frequency.setValueAtTime(freq, t);
  g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(vol, t + 0.005); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  o.connect(g).connect(ac.destination); o.start(t); o.stop(t + dur + 0.02);
}
// one letter of dialogue: very short and quiet, rate-limited
export function blip(pitch = 0) { const n = performance.now(); if (n - last < 45) return; last = n; tone(660 + pitch * 40, 0.035, "square", 0.018); }
export function select() { tone(880, 0.05, "square", 0.03); tone(1320, 0.06, "square", 0.025, 0.05); }
export function note() { tone(523, 0.07, "triangle", 0.05); tone(784, 0.09, "triangle", 0.045, 0.07); }
export function alarm() { tone(330, 0.12, "square", 0.04); tone(247, 0.16, "square", 0.04, 0.12); }
// the couple's buttons: a little rising chime when the other one presses something
export function chime() { tone(784, 0.09, "triangle", 0.045); tone(988, 0.09, "triangle", 0.045, 0.09); tone(1319, 0.16, "triangle", 0.04, 0.18); }
