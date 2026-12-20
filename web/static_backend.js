/**
 * Client-Side Serverless Engine for GitHub Pages / Vercel Online Play.
 * Automatically activates when Python local server (/api/*) is absent.
 * Includes full FSRS-4.5 scheduler + per-visitor localStorage persistence!
 */

const DEFAULT_W = [
  0.4872, 1.4003, 3.7145, 13.8206,
  5.1618, 1.2298, 0.8975, 0.031,
  1.6474, 0.1367, 1.0461,
  2.1072, 0.0793, 0.3246, 1.587,
  0.2272, 2.8755
];
const DECAY = -0.5;
const FACTOR = 19.0 / 81.0;
const STORAGE_KEY = "schema_abstract_vocab_v1";

function clamp(v, lo, hi) {
  return Math.max(lo, Math.min(hi, v));
}

function retrievability(elapsedDays, stability) {
  if (stability <= 0) return 0.0;
  if (elapsedDays <= 0) return 1.0;
  return Math.pow(1.0 + FACTOR * (elapsedDays / stability), DECAY);
}

function nextInterval(stability, reqRetention = 0.90) {
  if (stability <= 0) return 0.0;
  const ivl = (stability / FACTOR) * (Math.pow(reqRetention, 1.0 / DECAY) - 1.0);
  return clamp(ivl, 0.01, 3650.0);
}

function formatInterval(seconds) {
  if (seconds < 3600) return `${Math.max(1, Math.round(seconds / 60))} 分钟`;
  if (seconds < 86400) return `${Number((seconds / 3600).toFixed(1))} 小时`;
  const d = seconds / 86400;
  if (d < 30) return `${Number(d.toFixed(1))} 天`;
  if (d < 365) return `${Number((d / 30).toFixed(1))} 个月`;
  return `${Number((d / 365).toFixed(1))} 年`;
}

function fsrsStep(card, rating, nowSec, energyMode = "balanced", responseMs = 3000) {
  const w = DEFAULT_W;
  const r = clamp(Math.round(rating), 1, 4);
  const targetRetention = energyMode === "mercy" ? 0.86 : 0.90;

  const state = card.state || 0;
  const stability = card.stability || 0;
  const difficulty = card.difficulty || 5.0;
  const reps = card.reps || 0;
  const lapses = card.lapses || 0;
  const lastReview = card.last_review || 0;

  const elapsedDays = lastReview > 0 ? Math.max(0, (nowSec - lastReview) / 86400) : 0;
  const prevR = state === 0 ? 1.0 : retrievability(elapsedDays, Math.max(stability, 0.1));
  const speedBoost = r >= 3 && responseMs > 250 && responseMs < 1600 ? 1.06 : 1.0;

  const initD = (rt) => clamp(w[4] - w[5] * (rt - 3), 1, 10);
  const nextD = (d, rt) => {
    const nd = d - w[6] * (rt - 3);
    return clamp(w[7] * initD(3) + (1 - w[7]) * nd, 1, 10);
  };
  const nextRecallS = (d, s, pr, rt) => {
    const hp = rt === 2 ? w[15] : 1.0;
    const eb = rt === 4 ? w[16] : 1.0;
    const growth =
      Math.exp(w[8]) *
      (11 - d) *
      Math.pow(Math.max(s, 0.1), -w[9]) *
      (Math.exp((1 - pr) * w[10]) - 1) *
      hp *
      eb;
    return clamp(s * (1 + growth), 0.1, 3650);
  };
  const nextForgetS = (d, s, pr) => {
    const ns = w[11] * Math.pow(d, -w[12]) * (Math.pow(Math.max(s, 0.1) + 1, w[13]) - 1) * Math.exp((1 - pr) * w[14]);
    return clamp(ns, 0.2, Math.max(0.5, s * 0.65));
  };

  let newD, newS, newState, newLapses = lapses, newReps = reps + 1, dueSec = 120;

  if (state === 0) {
    newD = initD(r);
    newS = Math.max(0.1, w[r - 1]) * speedBoost;
    if (r === 1) newLapses += 1;
    if (r === 1) { newState = 1; dueSec = 120; }
    else if (r === 2) { newState = 1; dueSec = 600; }
    else if (r === 3) { newState = 2; dueSec = Math.round(Math.max(1, nextInterval(newS, targetRetention)) * 86400); }
    else { newState = 2; dueSec = Math.round(Math.max(4, nextInterval(newS, targetRetention)) * 86400); }
  } else if (state === 1 || state === 3) {
    newD = nextD(difficulty, r);
    if (r === 1) {
      if (energyMode === "mercy") newD = clamp(difficulty + 0.25, 1, 10);
      newS = Math.max(0.2, stability * 0.75);
      newState = state;
      dueSec = 90;
    } else if (r === 2) {
      newS = Math.max(0.4, stability * 1.1);
      newState = state;
      dueSec = 480;
    } else if (r === 3) {
      newS = Math.max(1.2, nextRecallS(newD, Math.max(stability, 0.5), Math.min(prevR, 0.92), 3)) * speedBoost;
      newState = 2;
      dueSec = Math.round(Math.max(1, nextInterval(newS, targetRetention)) * 86400);
    } else {
      newS = Math.max(3.5, nextRecallS(newD, Math.max(stability, 1.0), Math.min(prevR, 0.9), 4)) * speedBoost;
      newState = 2;
      dueSec = Math.round(Math.max(3.5, nextInterval(newS, targetRetention)) * 86400);
    }
  } else {
    if (r === 1) {
      newLapses += 1;
      newD = nextD(difficulty, 1);
      if (energyMode === "mercy") newD = clamp((difficulty + newD) / 2, 1, 10);
      newS = nextForgetS(newD, stability, prevR);
      newState = 3;
      dueSec = 120;
    } else {
      newD = nextD(difficulty, r);
      newS = nextRecallS(newD, stability, prevR, r) * speedBoost;
      newState = 2;
      let ivlDays = Math.max(1, nextInterval(newS, targetRetention));
      if (r === 2) ivlDays = Math.max(1, Math.min(ivlDays, Math.max(1.2, elapsedDays * 1.25)));
      else if (r === 4) ivlDays = Math.max(ivlDays, elapsedDays * 1.8 + 2);
      dueSec = Math.round(ivlDays * 86400);
    }
  }

  return {
    updated: {
      state: newState,
      stability: Number(newS.toFixed(3)),
      difficulty: Number(newD.toFixed(3)),
      reps: newReps,
      lapses: newLapses,
      last_review: nowSec,
      due: nowSec + dueSec,
      starred: Boolean(card.starred),
    },
    meta: {
      due_seconds: dueSec,
      due_human: formatInterval(dueSec),
      stability_delta: Number((newS - stability).toFixed(2)),
      speed_boost: speedBoost > 1.0,
    },
  };
}

export class StaticVocabBackend {
  constructor() {
    this.loaded = false;
    this.words = [];
    this.byId = new Map();
    this.byRoot = new Map();
    this.schemasMeta = {};
    this.store = this._loadStore();
  }

  _loadStore() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) return JSON.parse(raw);
    } catch (_) {}
    return {
      settings: {
        active_deck: "CORE",
        energy_mode: "balanced",
        daily_new_limit: "25",
        sfx_enabled: "true",
        sfx_volume: "0.78",
        sfx_style: "quirky",
        tts_autoplay: "false",
      },
      memory: {}, // wordId -> {state, stability, difficulty, reps, lapses, last_review, due, starred}
      notes: {},  // wordId -> string
      logs: [],   // [{w, r, ms, t}]
    };
  }

  _saveStore() {
    try {
      // Keep last 4000 logs to prevent localStorage bloat
      if (this.store.logs.length > 4000) {
        this.store.logs = this.store.logs.slice(-4000);
      }
      localStorage.setItem(STORAGE_KEY, JSON.stringify(this.store));
    } catch (_) {}
  }

  async ensureLoaded() {
    if (this.loaded) return;
    const res = await fetch("./data/vocab_bundle.json");
    const bundle = await res.json();
    this.schemasMeta = bundle.schemas || {};
    this.words = bundle.words.map((arr) => {
      const sc = arr[8];
      const sm = this.schemasMeta[sc] || { name: sc, symbol: "◈" };
      const obj = {
        id: arr[0],
        word: arr[1],
        word_lower: arr[1].toLowerCase(),
        usphone: arr[2],
        ukphone: arr[3],
        tags: arr[4] ? arr[4].split(",") : [],
        flags: arr[5], // 1=CET4, 2=CET6, 4=IELTS, 8=CORE
        cn_summary: arr[6],
        en_def: arr[7],
        schema_code: sc,
        schema_name: sm.name,
        schema_symbol: sm.symbol,
        logic_formula: arr[9],
        meta_sense: arr[10],
        cross_metaphor: arr[11],
        morphemes: arr[12],
        primary_root: arr[13],
        rel_words: arr[14],
        phrases: arr[15],
        sentences: arr[16],
      };
      this.byId.set(obj.id, obj);
      if (obj.primary_root && !obj.primary_root.startsWith("音义簇")) {
        if (!this.byRoot.has(obj.primary_root)) this.byRoot.set(obj.primary_root, []);
        this.byRoot.get(obj.primary_root).push(obj);
      }
      return obj;
    });
    this.loaded = true;
  }

  _inDeck(w, deck) {
    const d = (deck || "CORE").toUpperCase();
    if (d === "CET4") return (w.flags & 1) !== 0;
    if (d === "CET6") return (w.flags & 2) !== 0;
    if (d === "IELTS") return (w.flags & 4) !== 0;
    if (d === "CORE") return (w.flags & 8) !== 0;
    if (d === "STARRED") return Boolean(this.store.memory[w.id]?.starred);
    return true;
  }

  _startOfTodaySec() {
    const now = new Date();
    return new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime() / 1000;
  }

  _serializeCard(w, energyMode, nowSec, includeQuiz = false) {
    const m = this.store.memory[w.id] || {
      state: 0, stability: 0, difficulty: 5.0, reps: 0, lapses: 0, last_review: 0, due: 0, starred: false,
    };
    const intervals = {};
    [1, 2, 3, 4].forEach((r) => {
      intervals[r] = fsrsStep(m, r, nowSec, energyMode).meta.due_human;
    });
    const curR = m.state === 0 ? 1.0 : retrievability(Math.max(0, (nowSec - m.last_review) / 86400), Math.max(m.stability, 0.1));

    const siblings = (this.byRoot.get(w.primary_root) || [])
      .filter((s) => s.id !== w.id)
      .slice(0, 5)
      .map((s) => ({
        id: s.id,
        word: s.word,
        cn_summary: s.cn_summary.split("｜")[0].split("；")[0].slice(0, 20).trim(),
        schema_code: s.schema_code,
        schema_symbol: s.schema_symbol,
      }));

    let quizOptions = [];
    if (includeQuiz) {
      const pool = this.words.filter((x) => x.id !== w.id && Math.abs(x.word.length - w.word.length) <= 3);
      const picks = [];
      for (let i = 0; i < 3 && pool.length > 0; i++) {
        const p = pool[Math.floor(Math.random() * pool.length)];
        if (!picks.some((k) => k.id === p.id)) picks.push(p);
      }
      const shortQuizCn = (txt) => txt.split("｜").slice(0, 2).map((p) => p.trim().slice(0, 18)).join(" · ");
      quizOptions = [
        { id: w.id, cn: shortQuizCn(w.cn_summary), correct: true },
        ...picks.map((p) => ({ id: p.id, cn: shortQuizCn(p.cn_summary), correct: false })),
      ].sort(() => Math.random() - 0.5);
    }

    return {
      ...w,
      siblings,
      custom_note: this.store.notes[w.id] || "",
      memory: {
        state: m.state,
        stability: Number((m.stability || 0).toFixed(2)),
        difficulty: Number((m.difficulty || 5).toFixed(2)),
        reps: m.reps || 0,
        lapses: m.lapses || 0,
        retrievability: Number((curR * 100).toFixed(1)),
        starred: Boolean(m.starred),
      },
      intervals,
      quiz_options: quizOptions,
    };
  }

  async handleGet(urlStr) {
    await this.ensureLoaded();
    const u = new URL(urlStr, window.location.origin);
    const path = u.pathname;
    const p = u.searchParams;
    const nowSec = Date.now() / 1000;
    const todaySec = this._startOfTodaySec();

    if (path === "/api/dashboard") {
      const deck = (p.get("deck") || this.store.settings.active_deck || "CORE").toUpperCase();
      const deckWords = this.words.filter((w) => this._inDeck(w, deck));
      let encountered = 0, mature = 0, learningDue = 0, reviewDue = 0;
      const schemaMap = {};

      deckWords.forEach((w) => {
        const m = this.store.memory[w.id];
        if (!schemaMap[w.schema_code]) {
          schemaMap[w.schema_code] = {
            schema_code: w.schema_code,
            schema_name: w.schema_name,
            schema_symbol: w.schema_symbol,
            total: 0,
            lit: 0,
          };
        }
        schemaMap[w.schema_code].total += 1;
        if (m && m.state > 0) {
          encountered += 1;
          schemaMap[w.schema_code].lit += 1;
          if (m.state === 2 && m.stability >= 14) mature += 1;
          if ((m.state === 1 || m.state === 3) && m.due <= nowSec + 300) learningDue += 1;
          if (m.state === 2 && m.due <= nowSec) reviewDue += 1;
        }
      });

      const todayLogs = this.store.logs.filter((l) => l.t >= todaySec);
      const todayNewSet = new Set(
        todayLogs.filter((l) => (this.store.memory[l.w]?.reps || 0) <= 2).map((l) => l.w)
      );

      // 14-day heatmap
      const start14 = todaySec - 13 * 86400;
      const dayBuckets = {};
      this.store.logs.forEach((l) => {
        if (l.t >= start14) {
          const idx = Math.floor((l.t - start14) / 86400);
          dayBuckets[idx] = (dayBuckets[idx] || 0) + 1;
        }
      });
      const heatmap = [];
      for (let i = 0; i < 14; i++) {
        const dt = new Date((start14 + i * 86400) * 1000);
        const mm = String(dt.getMonth() + 1).padStart(2, "0");
        const dd = String(dt.getDate()).padStart(2, "0");
        heatmap.push({ date: `${mm}-${dd}`, count: dayBuckets[i] || 0 });
      }

      const activeMem = Object.values(this.store.memory).filter((m) => m.state > 0 && m.stability > 0);
      const avgR = activeMem.length
        ? (activeMem.reduce((acc, m) => acc + retrievability(Math.max(0, (nowSec - m.last_review) / 86400), m.stability), 0) / activeMem.length) * 100
        : 100.0;

      return {
        settings: this.store.settings,
        active_deck: deck,
        decks: {
          CORE: { total: this.words.filter((w) => (w.flags & 8) !== 0).length },
          IELTS: { total: this.words.filter((w) => (w.flags & 4) !== 0).length },
          CET4: { total: this.words.filter((w) => (w.flags & 1) !== 0).length },
          CET6: { total: this.words.filter((w) => (w.flags & 2) !== 0).length },
          ALL: { total: this.words.length },
          STARRED: { total: Object.values(this.store.memory).filter((m) => m.starred).length },
        },
        progress: {
          total: deckWords.length,
          encountered,
          mature,
          learning_due: learningDue,
          review_due: reviewDue,
          total_due: learningDue + reviewDue,
          today_reviews: todayLogs.length,
          today_new: todayNewSet.size,
          daily_new_limit: Number(this.store.settings.daily_new_limit || 25),
          avg_retention: Number(avgR.toFixed(1)),
          streak: 1,
        },
        heatmap,
        schemas: Object.values(schemaMap).sort((a, b) => b.lit - a.lit || b.total - a.total),
      };
    }

    if (path === "/api/session/next") {
      const deck = (p.get("deck") || this.store.settings.active_deck || "CORE").toUpperCase();
      const energyMode = p.get("energy_mode") || this.store.settings.energy_mode || "balanced";
      const excludeId = Number(p.get("exclude_id") || 0);
      const lastRoot = (p.get("last_root") || "").trim();
      const stepCount = Number(p.get("step") || 0);

      const pool = this.words.filter((w) => w.id !== excludeId && this._inDeck(w, deck));
      if (!pool.length) return { empty: true, deck };

      let chosen = null;
      let queueSource = "new";

      // 1. Urgent learning/relearning due
      const urgentLearn = pool
        .filter((w) => {
          const m = this.store.memory[w.id];
          return m && (m.state === 1 || m.state === 3) && m.due <= nowSec + 45;
        })
        .sort((a, b) => this.store.memory[a.id].due - this.store.memory[b.id].due);

      if (urgentLearn.length) {
        chosen = urgentLearn[0];
        queueSource = "relearning";
      }

      if (!chosen) {
        const dueReviews = pool
          .filter((w) => {
            const m = this.store.memory[w.id];
            return m && m.state === 2 && m.due <= nowSec;
          })
          .sort((a, b) => this.store.memory[a.id].due - this.store.memory[b.id].due);

        const dailyLimit = Number(this.store.settings.daily_new_limit || 25);
        const todayFirsts = Object.values(this.store.memory).filter((m) => m.reps === 1 && m.last_review >= todaySec).length;

        if (energyMode === "mercy") {
          if (dueReviews.length) {
            chosen = dueReviews[0];
            queueSource = "mercy_review";
          } else {
            chosen = pool.find((w) => !this.store.memory[w.id] || this.store.memory[w.id].state === 0) || pool[0];
            queueSource = "mercy_light_new";
          }
        } else {
          const canNew = todayFirsts < dailyLimit * (energyMode === "flow" ? 2 : 1);
          const preferNew = !dueReviews.length || (canNew && stepCount % 3 === 1);
          if (preferNew) {
            if (lastRoot && !lastRoot.startsWith("音义簇") && Math.random() < 0.45) {
              chosen = pool.find((w) => w.primary_root === lastRoot && (!this.store.memory[w.id] || this.store.memory[w.id].state === 0));
              if (chosen) queueSource = "root_resonance";
            }
            if (!chosen) {
              chosen = pool.find((w) => !this.store.memory[w.id] || this.store.memory[w.id].state === 0);
              if (chosen) queueSource = "new";
            }
          }
          if (!chosen && dueReviews.length) {
            chosen = dueReviews[0];
            queueSource = "review";
          }
        }
      }

      if (!chosen) {
        chosen = pool[0];
        queueSource = "ahead_practice";
      }

      const blitzPeriod = energyMode === "flow" ? 6 : energyMode === "balanced" ? 8 : 999;
      const includeQuiz = stepCount > 0 && stepCount % blitzPeriod === 0;
      const card = this._serializeCard(chosen, energyMode, nowSec, includeQuiz);
      card.queue_source = queueSource;
      card.is_blitz = includeQuiz && card.quiz_options.length === 4;
      return { empty: false, card };
    }

    if (path === "/api/explore") {
      const q = (p.get("q") || "").trim().toLowerCase();
      const sc = (p.get("schema") || "").trim().toUpperCase();
      const deck = (p.get("deck") || "ALL").toUpperCase();
      const items = [];
      for (const w of this.words) {
        if (!this._inDeck(w, deck)) continue;
        if (sc && w.schema_code !== sc) continue;
        if (q && !(w.word_lower.includes(q) || w.cn_summary.includes(q) || w.primary_root.toLowerCase().includes(q) || w.logic_formula.toLowerCase().includes(q))) {
          continue;
        }
        items.push(w);
        if (items.length >= 40) break;
      }
      return { items };
    }

    if (path.startsWith("/api/word/")) {
      const wid = Number(path.split("/").pop());
      const w = this.byId.get(wid);
      return w ? { card: this._serializeCard(w, "balanced", nowSec, false) } : { error: "Not found" };
    }

    return {};
  }

  async handlePost(urlStr, body) {
    await this.ensureLoaded();
    const nowSec = Date.now() / 1000;

    if (urlStr === "/api/review") {
      const wid = Number(body.word_id);
      const prev = this.store.memory[wid] || { state: 0, stability: 0, difficulty: 5.0, reps: 0, lapses: 0, last_review: 0, due: 0, starred: false };
      const { updated, meta } = fsrsStep(prev, body.rating, nowSec, body.energy_mode, body.response_ms);
      this.store.memory[wid] = updated;
      this.store.logs.push({ w: wid, r: Number(body.rating), ms: Number(body.response_ms || 3000), t: nowSec });
      this._saveStore();

      const recent = this.store.logs.filter((l) => l.t >= nowSec - 900).slice(-10);
      let suggestMode = null;
      if (recent.length >= 8) {
        const fails = recent.filter((l) => l.r === 1).length;
        const avgMs = recent.reduce((a, l) => a + Math.min(l.ms, 15000), 0) / recent.length;
        if (body.energy_mode !== "mercy" && (fails >= 4 || (fails >= 3 && avgMs > 8500))) suggestMode = "mercy";
        else if (body.energy_mode === "balanced" && fails === 0 && avgMs < 2600) suggestMode = "flow";
      }

      return { ok: true, updated: { ...updated, ...meta }, suggest_mode: suggestMode };
    }

    if (urlStr === "/api/settings") {
      Object.assign(this.store.settings, body);
      this._saveStore();
      return { ok: true, settings: this.store.settings };
    }

    if (urlStr === "/api/word/note") {
      this.store.notes[Number(body.word_id)] = String(body.note || "").trim();
      this._saveStore();
      return { ok: true };
    }

    if (urlStr === "/api/word/star") {
      const wid = Number(body.word_id);
      if (!this.store.memory[wid]) {
        this.store.memory[wid] = { state: 0, stability: 0, difficulty: 5.0, reps: 0, lapses: 0, last_review: 0, due: 0, starred: false };
      }
      this.store.memory[wid].starred = Boolean(body.starred);
      this._saveStore();
      return { ok: true, starred: Boolean(body.starred) };
    }

    if (urlStr === "/api/mercy/smooth") {
      const keep = Number(body.keep_today || 20);
      const overdue = Object.entries(this.store.memory)
        .filter(([, m]) => m.state === 2 && m.due <= nowSec)
        .sort((a, b) => a[1].stability - b[1].stability);
      if (overdue.length <= keep) {
        return { ok: true, smoothed: 0, message: "当前待复习量处于轻松舒适区间，无需分摊。" };
      }
      const defer = overdue.slice(keep);
      defer.forEach(([wid], idx) => {
        this.store.memory[wid].due = nowSec + (1 + (idx % 5) + Math.random() * 0.7) * 86400;
      });
      this._saveStore();
      return { ok: true, smoothed: defer.length, message: `已将 ${defer.length} 个积压词平滑分摊至未来 5 天，今日仅保留 ${keep} 词。` };
    }

    return { ok: true };
  }
}
