/**
 * Quirky Synesthetic Web Audio Synthesizer (奇趣联觉合成器 v2).
 *
 * - 100% Pure Web Audio API (FM synthesis, resonant filter sweeps, stereo panning,
 *   physical bubble/ cork-pop/ UFO/ 8-bit glitch/ temple-block models).
 * - ZERO <audio> tags + audioSession.type = 'ambient' -> Coexists with background music
 *   without ever pausing Apple Music / Spotify or stealing headphone media keys!
 * - High-presence master bus with DynamicsCompressorNode so sounds feel punchy, crisp,
 *   surprising, and unmistakably audible.
 */

export class AmbientSoundEngine {
  constructor() {
    this.ctx = null;
    this.masterGain = null;
    this.compressor = null;
    this.noiseBuffer = null;
    this.enabled = true;
    this.volume = 0.72; // Strong, punchy default presence!
    this.ttsAutoplay = false;
    this.styleMode = "quirky"; // 'quirky' (random wild mix) | 'bubble' | 'cyber8bit' | 'percussion'

    this._installGlobalUnlock();
  }

  _installGlobalUnlock() {
    if (typeof window === "undefined") return;
    const unlock = () => {
      this._ensureContext();
    };
    window.addEventListener("pointerdown", unlock, { passive: true });
    window.addEventListener("keydown", unlock, { passive: true });
  }

  _ensureContext() {
    if (!this.enabled) return null;
    if (!this.ctx) {
      try {
        if (typeof navigator !== "undefined" && "audioSession" in navigator && navigator.audioSession) {
          navigator.audioSession.type = "ambient";
        }
      } catch (_) {}

      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return null;
      this.ctx = new AudioCtx({ latencyHint: "interactive" });

      // Master Punchy Compressor + Gain Bus
      this.compressor = this.ctx.createDynamicsCompressor();
      this.compressor.threshold.setValueAtTime(-18, this.ctx.currentTime);
      this.compressor.knee.setValueAtTime(12, this.ctx.currentTime);
      this.compressor.ratio.setValueAtTime(4, this.ctx.currentTime);
      this.compressor.attack.setValueAtTime(0.002, this.ctx.currentTime);
      this.compressor.release.setValueAtTime(0.12, this.ctx.currentTime);

      this.masterGain = this.ctx.createGain();
      this.masterGain.gain.setValueAtTime(this._mappedGain(), this.ctx.currentTime);

      this.masterGain.connect(this.compressor);
      this.compressor.connect(this.ctx.destination);

      // Pre-build white noise buffer for crisp snaps/crunches/whooshes
      const sr = this.ctx.sampleRate;
      this.noiseBuffer = this.ctx.createBuffer(1, sr * 0.5, sr);
      const data = this.noiseBuffer.getChannelData(0);
      for (let i = 0; i < data.length; i++) {
        data[i] = Math.random() * 2 - 1;
      }
    }

    if (this.ctx.state === "suspended") {
      this.ctx.resume().catch(() => {});
    }
    return this.ctx;
  }

  _mappedGain() {
    // Non-linear curve with strong audible floor
    return this.enabled ? Math.max(0, Math.min(1.6, Math.pow(this.volume, 0.85) * 1.35)) : 0;
  }

  _withReadyCtx(fn) {
    const ctx = this._ensureContext();
    if (!ctx || !this.enabled || this.volume <= 0.01) return;
    if (ctx.state === "suspended") {
      ctx.resume().then(() => fn(ctx)).catch(() => {});
    } else {
      fn(ctx);
    }
  }

  _out(ctx, pan = 0) {
    if (ctx.createStereoPanner && pan !== 0) {
      const p = ctx.createStereoPanner();
      p.pan.setValueAtTime(Math.max(-0.85, Math.min(0.85, pan)), ctx.currentTime);
      p.connect(this.masterGain);
      return p;
    }
    return this.masterGain;
  }

  setConfig({ enabled, volume, ttsAutoplay, styleMode }) {
    if (typeof enabled === "boolean") this.enabled = enabled;
    if (typeof volume === "number") this.volume = Math.max(0, Math.min(1, volume));
    if (typeof ttsAutoplay === "boolean") this.ttsAutoplay = ttsAutoplay;
    if (typeof styleMode === "string") this.styleMode = styleMode;
    if (this.ctx && this.masterGain) {
      this.masterGain.gain.setTargetAtTime(this._mappedGain(), this.ctx.currentTime, 0.015);
    }
  }

  cycleStyleMode() {
    const modes = ["quirky", "bubble", "cyber8bit", "percussion"];
    const idx = (modes.indexOf(this.styleMode) + 1) % modes.length;
    this.styleMode = modes[idx];
    this.playQuirkyPreview();
    return this.styleMode;
  }

  /** Audible fun test sound when user clicks Dice/Speaker or adjusts volume */
  playQuirkyPreview() {
    this._withReadyCtx((ctx) => {
      const t = ctx.currentTime;
      if (this.styleMode === "bubble") {
        this._synthBubble(ctx, t, 280, 1150, 0.08, -0.3);
        this._synthBubble(ctx, t + 0.07, 360, 1480, 0.09, 0.3);
      } else if (this.styleMode === "cyber8bit") {
        [523.25, 659.25, 783.99, 1046.5].forEach((f, i) => {
          this._synthTone(ctx, "square", f, f * 1.02, t + i * 0.045, 0.055, 0.26, (i - 1.5) * 0.3);
        });
      } else if (this.styleMode === "percussion") {
        this._synthWoodblock(ctx, t, 680, -0.25);
        this._synthWoodblock(ctx, t + 0.065, 920, 0.25);
      } else {
        // Quirky R2-D2 / Boing droid chirp!
        this._synthFM(ctx, t, 420, 980, 310, 600, 0.11, 0.45, -0.3);
        this._synthBubble(ctx, t + 0.09, 320, 1420, 0.08, 0.35);
      }
    });
  }

  // --- Low-level Synthesis Primitives ---

  _synthTone(ctx, type, fStart, fEnd, startTime, dur, amp = 0.4, pan = 0) {
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(Math.max(30, fStart), startTime);
    if (fEnd !== fStart) {
      osc.frequency.exponentialRampToValueAtTime(Math.max(30, fEnd), startTime + dur);
    }
    g.gain.setValueAtTime(0.0001, startTime);
    g.gain.linearRampToValueAtTime(amp, startTime + Math.min(0.008, dur * 0.2));
    g.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);

    osc.connect(g);
    g.connect(this._out(ctx, pan));
    osc.start(startTime);
    osc.stop(startTime + dur + 0.01);
  }

  _synthBubble(ctx, startTime, fLow = 240, fHigh = 1100, dur = 0.065, pan = 0) {
    // Classic tactile water-drop / bubble wrap pop!
    const osc = ctx.createOscillator();
    const g = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(fLow, startTime);
    osc.frequency.exponentialRampToValueAtTime(fHigh, startTime + dur * 0.88);

    g.gain.setValueAtTime(0.0001, startTime);
    g.gain.linearRampToValueAtTime(0.58, startTime + 0.006);
    g.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);

    osc.connect(g);
    g.connect(this._out(ctx, pan));
    osc.start(startTime);
    osc.stop(startTime + dur + 0.01);
  }

  _synthWoodblock(ctx, startTime, baseFreq = 720, pan = 0) {
    // Inharmonic temple block / hollow bamboo knock (ratios 1 : 1.48 : 2.11)
    [1, 1.48, 2.11].forEach((ratio, idx) => {
      const osc = ctx.createOscillator();
      const g = ctx.createGain();
      osc.type = idx === 0 ? "triangle" : "sine";
      osc.frequency.setValueAtTime(baseFreq * ratio, startTime);
      osc.frequency.exponentialRampToValueAtTime(baseFreq * ratio * 0.92, startTime + 0.055);

      const amp = idx === 0 ? 0.55 : (idx === 1 ? 0.24 : 0.12);
      const dur = idx === 0 ? 0.075 : 0.04;
      g.gain.setValueAtTime(0.0001, startTime);
      g.gain.linearRampToValueAtTime(amp, startTime + 0.003);
      g.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);

      osc.connect(g);
      g.connect(this._out(ctx, pan));
      osc.start(startTime);
      osc.stop(startTime + dur + 0.01);
    });
  }

  _synthFM(ctx, startTime, carrierStart, carrierEnd, modFreq, modDepth, dur = 0.12, amp = 0.42, pan = 0) {
    // Weird & wonderful FM sci-fi/springy synthesis
    const carrier = ctx.createOscillator();
    const mod = ctx.createOscillator();
    const modGain = ctx.createGain();
    const outGain = ctx.createGain();

    carrier.type = "sine";
    carrier.frequency.setValueAtTime(carrierStart, startTime);
    carrier.frequency.exponentialRampToValueAtTime(Math.max(40, carrierEnd), startTime + dur);

    mod.type = "triangle";
    mod.frequency.setValueAtTime(modFreq, startTime);
    modGain.gain.setValueAtTime(modDepth, startTime);
    modGain.gain.exponentialRampToValueAtTime(1, startTime + dur);

    outGain.gain.setValueAtTime(0.0001, startTime);
    outGain.gain.linearRampToValueAtTime(amp, startTime + 0.008);
    outGain.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);

    mod.connect(modGain);
    modGain.connect(carrier.frequency);
    carrier.connect(outGain);
    outGain.connect(this._out(ctx, pan));

    mod.start(startTime);
    carrier.start(startTime);
    mod.stop(startTime + dur + 0.01);
    carrier.stop(startTime + dur + 0.01);
  }

  _synthNoiseBurst(ctx, startTime, dur = 0.06, filterType = "bandpass", freqStart = 1800, freqEnd = 600, q = 3.5, amp = 0.45, pan = 0) {
    if (!this.noiseBuffer) return;
    const src = ctx.createBufferSource();
    src.buffer = this.noiseBuffer;

    const filter = ctx.createBiquadFilter();
    filter.type = filterType;
    filter.Q.setValueAtTime(q, startTime);
    filter.frequency.setValueAtTime(freqStart, startTime);
    if (freqEnd !== freqStart) {
      filter.frequency.exponentialRampToValueAtTime(Math.max(60, freqEnd), startTime + dur);
    }

    const g = ctx.createGain();
    g.gain.setValueAtTime(0.0001, startTime);
    g.gain.linearRampToValueAtTime(amp, startTime + 0.004);
    g.gain.exponentialRampToValueAtTime(0.0001, startTime + dur);

    src.connect(filter);
    filter.connect(g);
    g.connect(this._out(ctx, pan));
    src.start(startTime);
    src.stop(startTime + dur + 0.01);
  }

  // --- High-Level Interactive Events ---

  /**
   * Multi-textured quirky typing feedback!
   * Pitch rises progressively as user types further into the word, with stereo bounce & texture variety.
   */
  playKeyTick(isError = false, stepIdx = 0, wordLen = 6) {
    this._withReadyCtx((ctx) => {
      const t = ctx.currentTime;
      if (isError) {
        // Goofy rubbery spring boing- wobble!
        this._synthFM(ctx, t, 210, 115, 28, 190, 0.14, 0.55, 0);
        return;
      }

      const progress = Math.min(1, stepIdx / Math.max(1, wordLen - 1));
      const pan = (progress - 0.5) * 0.9; // Sweeps smoothly from left ear to right ear as you type across the word!
      const pitchMult = 0.85 + progress * 0.65 + (Math.random() - 0.5) * 0.06;

      // Pick texture based on styleMode (or wild per-key variety in 'quirky' mode!)
      let texture = this.styleMode;
      if (texture === "quirky") {
        const pool = ["bubble", "percussion", "cyber8bit", "fm_plink", "cork"];
        texture = pool[(stepIdx + Math.floor(Math.random() * 2)) % pool.length];
      }

      if (texture === "bubble") {
        this._synthBubble(ctx, t, 240 * pitchMult, 1120 * pitchMult, 0.058, pan);
      } else if (texture === "cyber8bit") {
        const f = 440 * pitchMult;
        this._synthTone(ctx, "square", f, f * 1.18, t, 0.042, 0.24, pan);
      } else if (texture === "fm_plink") {
        this._synthFM(ctx, t, 580 * pitchMult, 860 * pitchMult, 820, 440, 0.055, 0.38, pan);
      } else if (texture === "cork") {
        this._synthNoiseBurst(ctx, t, 0.025, "bandpass", 2400 * pitchMult, 900, 5, 0.35, pan);
        this._synthBubble(ctx, t + 0.008, 310 * pitchMult, 960 * pitchMult, 0.048, pan);
      } else {
        this._synthWoodblock(ctx, t, 640 * pitchMult, pan);
      }
    });
  }

  /** Word spelling completion mini-fanfare! */
  playWordComplete() {
    this._withReadyCtx((ctx) => {
      const t = ctx.currentTime;
      // Pop-pop-sparkle!
      this._synthBubble(ctx, t, 350, 1320, 0.065, -0.35);
      this._synthBubble(ctx, t + 0.05, 480, 1680, 0.07, 0.35);
      this._synthFM(ctx, t + 0.095, 1046.5, 1567.98, 523.25, 320, 0.14, 0.38, 0);
    });
  }

  /**
   * 16 DISTINCT SPATIAL-SYNESTHESIA SCHEMA SOUNDS!
   * You literally HEAR the geometric force of the word when revealing or pressing [0] hint!
   */
  playSchemaReveal(schemaCode = "ANCHOR") {
    this._withReadyCtx((ctx) => {
      const t = ctx.currentTime;
      switch (schemaCode) {
        case "CONVERGE": // Two far-apart pitches magnetize into one center unison!
          this._synthTone(ctx, "sine", 1320, 523.25, t, 0.17, 0.35, -0.65);
          this._synthTone(ctx, "triangle", 180, 523.25, t, 0.17, 0.38, 0.65);
          this._synthWoodblock(ctx, t + 0.16, 1046.5, 0);
          break;

        case "DIVERGE": // Center spark scatters outward into stereo droplets!
          this._synthWoodblock(ctx, t, 580, 0);
          [0.04, 0.075, 0.11, 0.145].forEach((dt, i) => {
            const dir = i % 2 === 0 ? -0.7 : 0.7;
            this._synthBubble(ctx, t + dt, 420 + i * 130, 1200 + i * 240, 0.055, dir);
          });
          break;

        case "PIERCE": // Sci-fi laser tunnel swoosh + bright metallic ring!
          this._synthNoiseBurst(ctx, t, 0.12, "bandpass", 600, 3800, 6, 0.42, -0.4);
          this._synthFM(ctx, t + 0.03, 1480, 420, 740, 900, 0.13, 0.4, 0.4);
          break;

        case "EXTRACT": // Tight suction -> Champagne cork POP!
          this._synthTone(ctx, "sine", 190, 360, t, 0.08, 0.32, 0);
          this._synthNoiseBurst(ctx, t + 0.085, 0.03, "highpass", 1800, 1800, 2, 0.45, 0);
          this._synthBubble(ctx, t + 0.09, 260, 1580, 0.085, 0);
          break;

        case "SUPPRESS": // Hydraulic gravity clamp downward thump!
          this._synthTone(ctx, "sawtooth", 520, 92, t, 0.15, 0.28, 0);
          this._synthTone(ctx, "sine", 220, 68, t + 0.03, 0.16, 0.55, 0);
          break;

        case "ELEVATE": // Quantum 8-bit power-up staircase jump!
          [392, 523.25, 659.25, 1046.5].forEach((f, i) => {
            this._synthTone(ctx, "triangle", f, f * 1.08, t + i * 0.04, 0.065, 0.38, (i - 1.5) * 0.25);
          });
          break;

        case "INJECT": // Deep liquid droplet plop into echoing cavern!
          this._synthBubble(ctx, t, 680, 240, 0.07, 0);
          this._synthBubble(ctx, t + 0.065, 340, 1180, 0.09, 0.15);
          break;

        case "OPPOSE": // Two metallic blades clashing!
          this._synthFM(ctx, t, 620, 580, 1130, 1400, 0.13, 0.42, -0.5);
          this._synthFM(ctx, t + 0.02, 590, 640, 1370, 1400, 0.13, 0.42, 0.5);
          break;

        case "CYCLE": // Boomerang UFO spinning wobble!
          [0, 0.05, 0.1, 0.15].forEach((dt, i) => {
            const f = i % 2 === 0 ? 540 : 760;
            this._synthTone(ctx, "sine", f, i % 2 === 0 ? 760 : 540, t + dt, 0.055, 0.36, Math.sin(i * 1.8) * 0.6);
          });
          break;

        case "BOUNDARY": // Crisp magnetic airlock double-latch click!
          this._synthWoodblock(ctx, t, 980, -0.3);
          this._synthWoodblock(ctx, t + 0.055, 520, 0.3);
          break;

        case "BRIDGE": // Left node ping + Right node ping -> Harmonious fifth chord!
          this._synthTone(ctx, "sine", 523.25, 523.25, t, 0.08, 0.36, -0.7);
          this._synthTone(ctx, "sine", 783.99, 783.99, t + 0.055, 0.08, 0.36, 0.7);
          this._synthTone(ctx, "triangle", 1046.5, 1046.5, t + 0.11, 0.13, 0.32, 0);
          break;

        case "DUAL": // Mystical Schrödinger binaural shimmer (two slightly detuned oscillators)!
          this._synthTone(ctx, "sine", 620, 635, t, 0.19, 0.34, -0.55);
          this._synthTone(ctx, "triangle", 638, 622, t, 0.19, 0.34, 0.55);
          break;

        case "FRACTURE": // Ice crystal / glass zap crackle!
          this._synthNoiseBurst(ctx, t, 0.075, "highpass", 2600, 4200, 4, 0.48, 0);
          this._synthFM(ctx, t + 0.015, 1760, 620, 2340, 1800, 0.09, 0.35, 0.3);
          break;

        case "FLOW": // Silky ocean wave filter sweep!
          this._synthNoiseBurst(ctx, t, 0.18, "bandpass", 350, 1650, 4.5, 0.42, 0);
          this._synthTone(ctx, "sine", 440, 659.25, t + 0.02, 0.16, 0.25, 0.2);
          break;

        case "RADIATE": // Submarine sonar ping + sparkling echo!
          this._synthTone(ctx, "sine", 1174.66, 1174.66, t, 0.11, 0.42, 0);
          this._synthTone(ctx, "sine", 1174.66, 1174.66, t + 0.12, 0.09, 0.18, 0.45);
          break;

        case "ANCHOR":
        default: // Gyroscope heavy lock + crystal pin!
          this._synthTone(ctx, "triangle", 180, 130, t, 0.11, 0.48, 0);
          this._synthWoodblock(ctx, t + 0.04, 1046.5, 0);
          break;
      }
    });
  }

  playReveal(schemaCode = "ANCHOR") {
    this.playSchemaReveal(schemaCode);
  }

  /** Ascending harmonic & quirky celebratory combo reward! */
  playGood(combo = 1) {
    this._withReadyCtx((ctx) => {
      const t = ctx.currentTime;
      const scale = [523.25, 587.33, 659.25, 783.99, 880.0, 987.77, 1174.66, 1318.51, 1567.98];
      const base = scale[Math.min(Math.max(0, combo - 1), scale.length - 1)];

      // Every 5th combo triggers a surprise UFO / Coin-Jackpot arpeggio!
      if (combo > 0 && combo % 5 === 0) {
        [1, 1.25, 1.5, 2].forEach((m, i) => {
          this._synthFM(ctx, t + i * 0.042, base * m * 0.75, base * m, 440, 350, 0.09, 0.42, (i - 1.5) * 0.35);
        });
        return;
      }

      // Varied quirky pleasant hit
      const variant = combo % 3;
      if (variant === 1) {
        this._synthBubble(ctx, t, base * 0.5, base * 1.5, 0.075, -0.2);
        this._synthTone(ctx, "triangle", base, base * 1.01, t + 0.03, 0.14, 0.38, 0.2);
      } else if (variant === 2) {
        this._synthWoodblock(ctx, t, base, -0.15);
        this._synthTone(ctx, "sine", base * 1.5, base * 1.5, t + 0.04, 0.13, 0.32, 0.25);
      } else {
        this._synthFM(ctx, t, base, base * 1.25, base * 0.5, 280, 0.14, 0.4, 0);
      }
    });
  }

  /** Sparkling dual-jump laser coin for Easy / Blitz hit! */
  playEasy(combo = 1) {
    this._withReadyCtx((ctx) => {
      const t = ctx.currentTime;
      // Classic super-satisfying coin / star grab + alien shimmer!
      this._synthTone(ctx, "square", 987.77, 987.77, t, 0.055, 0.25, -0.25);
      this._synthTone(ctx, "square", 1318.51, 1318.51, t + 0.055, 0.16, 0.26, 0.25);
      this._synthBubble(ctx, t + 0.04, 600, 1960, 0.09, 0);
    });
  }

  /** Quirky head-scratching upward question chirp ("Hmm??") for Hard */
  playHard() {
    this._withReadyCtx((ctx) => {
      const t = ctx.currentTime;
      this._synthFM(ctx, t, 310, 490, 85, 220, 0.14, 0.42, -0.15);
    });
  }

  /** Playful cartoon deflating slide / spring slip ("Bwooo-puh~") for Again - zero anxiety, super memorable! */
  playAgain() {
    this._withReadyCtx((ctx) => {
      const t = ctx.currentTime;
      this._synthFM(ctx, t, 360, 118, 24, 180, 0.2, 0.5, -0.2);
      this._synthBubble(ctx, t + 0.15, 220, 95, 0.08, 0.2);
    });
  }

  /** Lightweight speech synthesis */
  speakWord(word) {
    if (!word || typeof window === "undefined" || !("speechSynthesis" in window)) return;
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(word);
      utter.lang = "en-US";
      utter.rate = 0.96;
      utter.volume = Math.min(1.0, Math.max(0.4, this.volume));
      window.speechSynthesis.speak(utter);
    } catch (_) {}
  }
}
