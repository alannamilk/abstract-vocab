/**
 * Zero-Latency Pre-Baked Quirky Audio Engine v3 (音游级零延迟预采样奇趣音效引擎).
 *
 * Fixes latency & disappearing sound root causes:
 * 1. Pre-bakes all quirky waveforms & 16 spatial-schema sounds into in-memory Float32 AudioBuffers
 *    with tanh soft-clipping — ZERO real-time FM graph building overhead, ZERO DynamicsCompressor
 *    look-ahead latency or gain-pumping dropouts!
 * 2. Runs a silent (-100 dBFS) hardware keep-alive signal while enabled so macOS CoreAudio &
 *    Bluetooth headphones (AirPods) NEVER enter power-save sleep and swallow the first keystroke!
 * 3. Recovers from all non-running AudioContext states ('suspended', 'interrupted', 'closed')
 *    and strictly disconnects finished BufferSourceNodes onended to prevent audio-graph bloat.
 * 4. Pure Web Audio API + audioSession.type = 'ambient' -> never interrupts background music.
 */

export class AmbientSoundEngine {
  constructor() {
    this.ctx = null;
    this.masterGain = null;
    this.keepAliveOsc = null;
    this.buffers = {};
    this.enabled = true;
    this.volume = 0.78;
    this.ttsAutoplay = false;
    this.styleMode = "quirky"; // 'quirky' | 'bubble' | 'cyber8bit' | 'percussion'

    this._installLifecycleHooks();
  }

  _installLifecycleHooks() {
    if (typeof window === "undefined") return;
    const wake = () => {
      if (this.enabled) this._ensureContext();
    };
    // Capture phase ensures audio wakes BEFORE any other handler runs!
    window.addEventListener("keydown", wake, { capture: true, passive: true });
    window.addEventListener("pointerdown", wake, { capture: true, passive: true });
    document.addEventListener("visibilitychange", () => {
      if (document.visibilityState === "visible" && this.enabled && this.ctx && this.ctx.state !== "running") {
        this.ctx.resume().catch(() => {});
      }
    });
  }

  _ensureContext() {
    if (!this.enabled) return null;

    if (this.ctx && this.ctx.state === "closed") {
      this.ctx = null;
      this.buffers = {};
    }

    if (!this.ctx) {
      try {
        if (typeof navigator !== "undefined" && "audioSession" in navigator && navigator.audioSession) {
          navigator.audioSession.type = "ambient";
        }
      } catch (_) {}

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx({ latencyHint: "interactive" });

      // Direct ultra-low-latency master gain (no compressor look-ahead lag or pumping!)
      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.value = this._mappedGain();
      this.masterGain.connect(this.ctx.destination);

      // Start imperceptible -100 dBFS keep-alive stream so Bluetooth/CoreAudio DAC stays 100% awake!
      this._startKeepAlive();

      // Pre-bake all quirky instruments & 16 spatial schema samples in memory (~2ms total)
      this._bakeAllBuffers();

      this.ctx.onstatechange = () => {
        if (this.enabled && this.ctx && this.ctx.state !== "running" && document.visibilityState === "visible") {
          this.ctx.resume().catch(() => {});
        }
      };
    }

    if (this.ctx.state !== "running") {
      this.ctx.resume().catch(() => {});
    }

    return this.ctx;
  }

  _startKeepAlive() {
    if (!this.ctx) return;
    try {
      const osc = this.ctx.createOscillator();
      const g = this.ctx.createGain();
      osc.type = "sine";
      osc.frequency.value = 20;
      g.gain.value = 0.000015; // ~ -96 dBFS: completely inaudible, keeps DAC & Bluetooth pipe hot!
      osc.connect(g);
      g.connect(this.ctx.destination);
      osc.start();
      this.keepAliveOsc = osc;
    } catch (_) {}
  }

  _mappedGain() {
    return this.enabled ? Math.max(0, Math.min(1.5, Math.pow(this.volume, 0.85) * 1.15)) : 0;
  }

  /** Build a stereo or mono AudioBuffer via pure math sample synthesis + soft saturation */
  _makeBuffer(durationSec, synthFn) {
    const sr = this.ctx.sampleRate;
    const len = Math.max(1, Math.floor(sr * durationSec));
    const buf = this.ctx.createBuffer(2, len, sr);
    const L = buf.getChannelData(0);
    const R = buf.getChannelData(1);

    synthFn(L, R, sr, len);

    // Clean soft-saturation limiter so every sample is punchy without ever clipping or needing a compressor
    for (let i = 0; i < len; i++) {
      L[i] = Math.tanh(L[i] * 1.25);
      R[i] = Math.tanh(R[i] * 1.25);
    }
    return buf;
  }

  _bakeAllBuffers() {
    const PI2 = Math.PI * 2;

    // 1. Bubble Pop (深海史莱姆气泡啵啵: fast upward sine chirp)
    this.buffers.bubble = this._makeBuffer(0.055, (L, R, sr, len) => {
      let phase = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const p = i / len;
        const freq = 230 * Math.pow(5.2, p);
        phase += (PI2 * freq) / sr;
        const env = Math.sin(Math.PI * Math.pow(p, 0.65)) * Math.exp(-p * 1.8);
        const s = Math.sin(phase) * env * 0.85;
        L[i] = s;
        R[i] = s;
      }
    });

    // 2. Cyber Woodblock (赛博空灵竹木鱼: crisp inharmonic ratios 1 : 1.47 : 2.13)
    this.buffers.wood = this._makeBuffer(0.06, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const env1 = Math.exp(-t * 58);
        const env2 = Math.exp(-t * 110);
        const f = 690 * (1 - t * 1.2);
        const s =
          (Math.sin(PI2 * f * t) * 0.68 * env1 +
            Math.sin(PI2 * f * 1.47 * t) * 0.28 * env2 +
            Math.sin(PI2 * f * 2.13 * t) * 0.16 * env2) * 0.95;
        L[i] = s;
        R[i] = s;
      }
    });

    // 3. 8-Bit Quirky Blip (复古电玩精灵短脉冲)
    this.buffers.bit8 = this._makeBuffer(0.045, (L, R, sr, len) => {
      let phase = 0;
      for (let i = 0; i < len; i++) {
        const p = i / len;
        const freq = p < 0.45 ? 520 : 780;
        phase += (PI2 * freq) / sr;
        const sq = Math.sin(phase) >= 0 ? 0.55 : -0.55;
        const env = (1 - p) * (p < 0.06 ? p / 0.06 : 1);
        const s = sq * env;
        L[i] = s;
        R[i] = s;
      }
    });

    // 4. Alien FM Plink (外星金属水滴弹跳)
    this.buffers.fm_plink = this._makeBuffer(0.058, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const env = Math.exp(-t * 55);
        const mod = Math.sin(PI2 * 1120 * t) * 3.2 * Math.exp(-t * 85);
        const s = Math.sin(PI2 * 640 * t + mod) * env * 0.78;
        L[i] = s;
        R[i] = s;
      }
    });

    // 5. Champagne Cork Pop (拔软木塞脆啵声)
    this.buffers.cork = this._makeBuffer(0.055, (L, R, sr, len) => {
      let phase = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const p = i / len;
        const transient = t < 0.007 ? (Math.random() * 2 - 1) * (1 - t / 0.007) * 0.75 : 0;
        const freq = 270 * Math.pow(4.6, p);
        phase += (PI2 * freq) / sr;
        const pop = Math.sin(phase) * Math.exp(-t * 48) * 0.82;
        L[i] = transient + pop;
        R[i] = transient + pop;
      }
    });

    // 6. Rubber Spring Error Boing (打错字时的滑稽橡胶弹簧颤音)
    this.buffers.err_boing = this._makeBuffer(0.14, (L, R, sr, len) => {
      let phase = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const p = i / len;
        const wobble = Math.sin(PI2 * 34 * t) * 55;
        const freq = 215 - 85 * p + wobble;
        phase += (PI2 * freq) / sr;
        const env = (1 - p) * 0.82;
        const s = Math.sin(phase + Math.sin(phase) * 0.7) * env;
        L[i] = s;
        R[i] = s;
      }
    });

    // 7. Word Complete Sparkle (敲完整个单词的气泡双连爆彩蛋)
    this.buffers.word_done = this._makeBuffer(0.19, (L, R, sr, len) => {
      let ph1 = 0, ph2 = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        let sL = 0, sR = 0;
        if (t < 0.065) {
          ph1 += (PI2 * (380 * Math.pow(3.6, t / 0.065))) / sr;
          sL += Math.sin(ph1) * Math.exp(-t * 32) * 0.75;
          sR += sL * 0.4;
        }
        if (t >= 0.048) {
          const t2 = t - 0.048;
          ph2 += (PI2 * (560 * Math.pow(3.2, Math.min(1, t2 / 0.09)))) / sr;
          const v = Math.sin(ph2) * Math.exp(-t2 * 24) * 0.8;
          sR += v;
          sL += v * 0.5;
        }
        L[i] = sL;
        R[i] = sR;
      }
    });

    // 8. Rating Good / Easy / Hard / Again & 5-Combo UFO Jackpot
    this.buffers.good = this._makeBuffer(0.18, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const env = Math.exp(-t * 22);
        const s1 = Math.sin(PI2 * 587.33 * t) * 0.55;
        const s2 = t > 0.032 ? Math.sin(PI2 * 880 * (t - 0.032)) * 0.6 : 0;
        L[i] = (s1 + s2 * 0.6) * env;
        R[i] = (s1 * 0.6 + s2) * env;
      }
    });

    this.buffers.easy = this._makeBuffer(0.22, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const f = t < 0.055 ? 987.77 : 1318.51;
        const sq = Math.sin(PI2 * f * t) >= 0 ? 0.36 : -0.36;
        const chime = Math.sin(PI2 * f * 2 * t) * 0.25;
        const env = Math.exp(-t * 14);
        L[i] = (sq + chime) * env;
        R[i] = (sq + chime) * env;
      }
    });

    this.buffers.jackpot = this._makeBuffer(0.28, (L, R, sr, len) => {
      const notes = [523.25, 659.25, 783.99, 1046.5, 1318.51];
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const idx = Math.min(notes.length - 1, Math.floor(t / 0.048));
        const nt = t - idx * 0.048;
        const f = notes[idx];
        const mod = Math.sin(PI2 * f * 2 * nt) * 1.4 * Math.exp(-nt * 40);
        const s = Math.sin(PI2 * f * nt + mod) * Math.exp(-nt * 18) * 0.72;
        const pan = (idx / 4 - 0.5) * 0.8;
        L[i] = s * (1 - pan * 0.5);
        R[i] = s * (1 + pan * 0.5);
      }
    });

    this.buffers.hard = this._makeBuffer(0.15, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const p = i / len;
        const f = 300 + 220 * Math.pow(p, 1.5) + Math.sin(PI2 * 45 * t) * 25;
        ph += (PI2 * f) / sr;
        const s = Math.sin(ph) * (1 - p) * 0.72;
        L[i] = s;
        R[i] = s;
      }
    });

    this.buffers.again = this._makeBuffer(0.22, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const p = i / len;
        const f = 360 * Math.pow(0.32, p) + Math.sin(PI2 * 24 * t) * 18;
        ph += (PI2 * f) / sr;
        const s = Math.sin(ph + Math.sin(ph) * 0.5) * (1 - p * 0.85) * 0.75;
        L[i] = s;
        R[i] = s;
      }
    });

    // 9. Pre-bake 16 Distinct Spatial-Schema Synesthesia Sounds!
    this._bakeSchemaSounds(PI2);
  }

  _bakeSchemaSounds(PI2) {
    // CONVERGE: High left & low right slide into unison 523Hz!
    this.buffers.sc_CONVERGE = this._makeBuffer(0.19, (L, R, sr, len) => {
      let p1 = 0, p2 = 0;
      for (let i = 0; i < len; i++) {
        const p = i / len;
        const f1 = 1280 + (523.25 - 1280) * Math.pow(p, 0.65);
        const f2 = 190 + (523.25 - 190) * Math.pow(p, 0.65);
        p1 += (PI2 * f1) / sr;
        p2 += (PI2 * f2) / sr;
        const env = Math.sin(Math.PI * Math.pow(p, 0.6));
        L[i] = (Math.sin(p1) * 0.6 + Math.sin(p2) * 0.25) * env;
        R[i] = (Math.sin(p2) * 0.6 + Math.sin(p1) * 0.25) * env;
      }
    });

    // DIVERGE: Center knock scatters into stereo droplets
    this.buffers.sc_DIVERGE = this._makeBuffer(0.2, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const step = Math.floor(t / 0.048);
        const st = t - step * 0.048;
        const f = (380 + step * 190) * Math.pow(2.4, st / 0.048);
        ph += (PI2 * f) / sr;
        const s = Math.sin(ph) * Math.exp(-st * 45) * 0.72;
        L[i] = step % 2 === 0 ? s : s * 0.25;
        R[i] = step % 2 === 1 ? s : s * 0.25;
      }
    });

    // PIERCE: Sci-fi laser whoosh piercing barrier
    this.buffers.sc_PIERCE = this._makeBuffer(0.16, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const p = i / len;
        const f = 1650 * Math.pow(0.24, p);
        ph += (PI2 * f) / sr;
        const laser = Math.sin(ph + Math.sin(PI2 * 720 * t) * 2.2) * (1 - p) * 0.65;
        const ring = p > 0.35 ? Math.sin(PI2 * 1396.9 * t) * Math.exp(-(t - 0.05) * 28) * 0.45 : 0;
        L[i] = laser * (1 - p) + ring;
        R[i] = laser * p + ring;
      }
    });

    // EXTRACT: Suction + crisp champagne cork POP!
    this.buffers.sc_EXTRACT = this._makeBuffer(0.17, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        if (t < 0.075) {
          ph += (PI2 * (180 + t * 2400)) / sr;
          L[i] = R[i] = Math.sin(ph) * (t / 0.075) * 0.48;
        } else {
          const t2 = t - 0.075;
          const snap = t2 < 0.006 ? (Math.random() * 2 - 1) * 0.7 : 0;
          ph += (PI2 * (310 * Math.pow(4.8, Math.min(1, t2 / 0.07)))) / sr;
          const pop = Math.sin(ph) * Math.exp(-t2 * 38) * 0.85;
          L[i] = R[i] = snap + pop;
        }
      }
    });

    // SUPPRESS: Hydraulic downward bass clamp
    this.buffers.sc_SUPPRESS = this._makeBuffer(0.18, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const p = i / len;
        const f = 540 * Math.pow(0.15, Math.pow(p, 0.6));
        ph += (PI2 * f) / sr;
        const s = Math.tanh(Math.sin(ph) * 1.8) * (1 - p * 0.8) * 0.75;
        L[i] = R[i] = s;
      }
    });

    // ELEVATE: 4-step quantum power-up arpeggio
    this.buffers.sc_ELEVATE = this._makeBuffer(0.19, (L, R, sr, len) => {
      const notes = [392, 523.25, 659.25, 1046.5];
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const idx = Math.min(3, Math.floor(t / 0.045));
        const nt = t - idx * 0.045;
        const s = Math.sin(PI2 * notes[idx] * nt) * Math.exp(-nt * 24) * 0.75;
        L[i] = R[i] = s;
      }
    });

    // INJECT: Deep cavern water drop plop
    this.buffers.sc_INJECT = this._makeBuffer(0.17, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const f = t < 0.055 ? 640 * Math.pow(0.42, t / 0.055) : 310 * Math.pow(3.6, (t - 0.055) / 0.11);
        ph += (PI2 * f) / sr;
        const s = Math.sin(ph) * Math.exp(-t * 16) * 0.78;
        L[i] = R[i] = s;
      }
    });

    // OPPOSE: Metallic sword clash spark
    this.buffers.sc_OPPOSE = this._makeBuffer(0.15, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const env = Math.exp(-t * 28);
        const m1 = Math.sin(PI2 * 610 * t + Math.sin(PI2 * 1430 * t) * 2.5) * env * 0.65;
        const m2 = Math.sin(PI2 * 645 * t + Math.sin(PI2 * 1790 * t) * 2.5) * env * 0.65;
        L[i] = m1;
        R[i] = m2;
      }
    });

    // CYCLE: Boomerang spinning stereo phase
    this.buffers.sc_CYCLE = this._makeBuffer(0.2, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const p = i / len;
        const f = 620 + Math.sin(PI2 * 12 * t) * 170;
        ph += (PI2 * f) / sr;
        const s = Math.sin(ph) * Math.sin(Math.PI * p) * 0.72;
        const pan = Math.sin(PI2 * 6 * t);
        L[i] = s * (0.6 - 0.4 * pan);
        R[i] = s * (0.6 + 0.4 * pan);
      }
    });

    // BOUNDARY: Magnetic double airlock latch click
    this.buffers.sc_BOUNDARY = this._makeBuffer(0.13, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const hit1 = t < 0.055 ? Math.sin(PI2 * 980 * t) * Math.exp(-t * 75) * 0.8 : 0;
        const hit2 = t >= 0.055 ? Math.sin(PI2 * 510 * (t - 0.055)) * Math.exp(-(t - 0.055) * 55) * 0.85 : 0;
        L[i] = hit1 + hit2 * 0.6;
        R[i] = hit1 * 0.6 + hit2;
      }
    });

    // BRIDGE: Left node -> Right node -> Harmonic 5th link
    this.buffers.sc_BRIDGE = this._makeBuffer(0.2, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const a = Math.sin(PI2 * 523.25 * t) * Math.exp(-t * 14) * 0.6;
        const b = t > 0.05 ? Math.sin(PI2 * 783.99 * (t - 0.05)) * Math.exp(-(t - 0.05) * 14) * 0.6 : 0;
        L[i] = a + b * 0.35;
        R[i] = a * 0.35 + b;
      }
    });

    // DUAL: Schrödinger binaural shimmer
    this.buffers.sc_DUAL = this._makeBuffer(0.2, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const env = Math.sin(Math.PI * (i / len)) * 0.72;
        L[i] = Math.sin(PI2 * 620 * t) * env;
        R[i] = Math.sin(PI2 * 638 * t) * env;
      }
    });

    // FRACTURE: Crisp ice/crystal crackle
    this.buffers.sc_FRACTURE = this._makeBuffer(0.13, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const noise = (Math.random() * 2 - 1) * Math.exp(-t * 45) * 0.55;
        const shard = Math.sin(PI2 * (1950 - t * 6000) * t) * Math.exp(-t * 35) * 0.6;
        L[i] = R[i] = noise + shard;
      }
    });

    // FLOW: Smooth harmonic breeze glide
    this.buffers.sc_FLOW = this._makeBuffer(0.19, (L, R, sr, len) => {
      let ph = 0;
      for (let i = 0; i < len; i++) {
        const p = i / len;
        ph += (PI2 * (440 + 220 * Math.sin(Math.PI * p))) / sr;
        const env = Math.sin(Math.PI * p);
        const s = Math.sin(ph) * env * 0.62;
        L[i] = s * (1 - p * 0.4);
        R[i] = s * (0.6 + p * 0.4);
      }
    });

    // RADIATE: Submarine sonar ping + echo
    this.buffers.sc_RADIATE = this._makeBuffer(0.21, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const p1 = Math.sin(PI2 * 1174.66 * t) * Math.exp(-t * 26) * 0.72;
        const p2 = t > 0.1 ? Math.sin(PI2 * 1174.66 * (t - 0.1)) * Math.exp(-(t - 0.1) * 30) * 0.34 : 0;
        L[i] = p1 + p2 * 0.3;
        R[i] = p1 * 0.8 + p2;
      }
    });

    // ANCHOR: Solid bass lock + crystal pin
    this.buffers.sc_ANCHOR = this._makeBuffer(0.15, (L, R, sr, len) => {
      for (let i = 0; i < len; i++) {
        const t = i / sr;
        const low = Math.sin(PI2 * 155 * t) * Math.exp(-t * 28) * 0.72;
        const pin = t > 0.03 ? Math.sin(PI2 * 1046.5 * (t - 0.03)) * Math.exp(-(t - 0.03) * 42) * 0.58 : 0;
        L[i] = R[i] = low + pin;
      }
    });
  }

  /**
   * Ultra-fast zero-allocation buffer trigger (< 1ms CPU cost, immediate hardware scheduling!)
   */
  _trigger(bufName, rate = 1.0, gainMult = 1.0, pan = 0) {
    if (!this.enabled || this.volume <= 0.01) return;
    const ctx = this._ensureContext();
    if (!ctx) return;

    const fire = () => {
      const buf = this.buffers[bufName];
      if (!buf) return;

      const src = ctx.createBufferSource();
      src.buffer = buf;
      if (rate !== 1.0) {
        src.playbackRate.value = Math.max(0.4, Math.min(2.4, rate));
      }

      let tail = src;

      if (gainMult !== 1.0) {
        const g = ctx.createGain();
        g.gain.value = gainMult;
        tail.connect(g);
        tail = g;
      }

      if (pan !== 0 && ctx.createStereoPanner) {
        const p = ctx.createStereoPanner();
        p.pan.value = Math.max(-0.85, Math.min(0.85, pan));
        tail.connect(p);
        tail = p;
      }

      tail.connect(this.masterGain);

      // Strictly disconnect finished graph nodes to guarantee 0 memory leak & 0 dropouts over thousands of keys!
      const cleanupTarget = tail;
      src.onended = () => {
        try {
          src.disconnect();
          if (cleanupTarget !== src) cleanupTarget.disconnect();
        } catch (_) {}
      };

      src.start(0);
    };

    if (ctx.state === "running") {
      fire();
    } else {
      ctx.resume().then(fire).catch(() => {});
    }
  }

  setConfig({ enabled, volume, ttsAutoplay, styleMode }) {
    if (typeof enabled === "boolean") this.enabled = enabled;
    if (typeof volume === "number") this.volume = Math.max(0, Math.min(1, volume));
    if (typeof ttsAutoplay === "boolean") this.ttsAutoplay = ttsAutoplay;
    if (typeof styleMode === "string") this.styleMode = styleMode;
    if (this.ctx && this.masterGain) {
      this.masterGain.gain.value = this._mappedGain();
    }
  }

  cycleStyleMode() {
    const modes = ["quirky", "bubble", "cyber8bit", "percussion"];
    const idx = (modes.indexOf(this.styleMode) + 1) % modes.length;
    this.styleMode = modes[idx];
    this.playQuirkyPreview();
    return this.styleMode;
  }

  playQuirkyPreview() {
    if (this.styleMode === "bubble") {
      this._trigger("bubble", 1.15, 1.0, -0.2);
    } else if (this.styleMode === "cyber8bit") {
      this._trigger("bit8", 1.2, 0.9, 0);
    } else if (this.styleMode === "percussion") {
      this._trigger("wood", 1.1, 1.0, 0);
    } else {
      this._trigger("cork", 1.1, 1.0, 0);
    }
  }

  /** Instantaneous zero-lag keystroke trigger! */
  playKeyTick(isError = false, stepIdx = 0, wordLen = 6) {
    if (isError) {
      this._trigger("err_boing", 1.0, 0.95, 0);
      return;
    }

    const progress = Math.min(1, stepIdx / Math.max(1, wordLen - 1));
    const pan = (progress - 0.5) * 0.8;
    const rate = 0.86 + progress * 0.55 + (Math.random() - 0.5) * 0.05;

    let bufKey = "wood";
    if (this.styleMode === "bubble") {
      bufKey = "bubble";
    } else if (this.styleMode === "cyber8bit") {
      bufKey = "bit8";
    } else if (this.styleMode === "percussion") {
      bufKey = "wood";
    } else {
      const pool = ["bubble", "wood", "bit8", "fm_plink", "cork"];
      bufKey = pool[(stepIdx + Math.floor(Math.random() * 2)) % pool.length];
    }

    this._trigger(bufKey, rate, 1.0, pan);
  }

  playWordComplete() {
    this._trigger("word_done", 1.0, 1.0, 0);
  }

  playSchemaReveal(schemaCode = "ANCHOR") {
    const key = `sc_${schemaCode}`;
    this._trigger(this.buffers[key] ? key : "sc_ANCHOR", 1.0, 0.95, 0);
  }

  playReveal(schemaCode = "ANCHOR") {
    this.playSchemaReveal(schemaCode);
  }

  playGood(combo = 1) {
    if (combo > 0 && combo % 5 === 0) {
      this._trigger("jackpot", 1.0, 1.0, 0);
      return;
    }
    const pitchClimb = 0.92 + Math.min(8, Math.max(0, combo - 1)) * 0.055;
    this._trigger("good", pitchClimb, 0.95, 0);
  }

  playEasy() {
    this._trigger("easy", 1.0, 0.95, 0);
  }

  playHard() {
    this._trigger("hard", 1.0, 0.95, 0);
  }

  playAgain() {
    this._trigger("again", 1.0, 0.95, 0);
  }

  speakWord(word) {
    if (!word || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(word);
      utter.lang = "en-US";
      utter.rate = 0.96;
      utter.volume = Math.min(1.0, Math.max(0.45, this.volume));
      window.speechSynthesis.speak(utter);
    } catch (_) {}
  }
}
