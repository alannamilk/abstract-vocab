import { AmbientSoundEngine } from "./audio.js";
import { SCHEMA_PALETTE, renderSchemaSVG } from "./schemas_svg.js";
import { StaticVocabBackend } from "./static_backend.js";

const sound = new AmbientSoundEngine();
let staticEngine = null;
let useStaticMode = window.location.hostname.endsWith("github.io");

const state = {
  activeView: "arena",
  deck: "CORE",
  energyMode: "balanced",
  combo: 0,
  stepCount: 0,
  currentCard: null,
  revealed: false,
  hintShown: false,
  blitzAnswered: false,
  cardShownAt: 0,
  typedIndex: 0,
  typedError: false,
  traceCycles: 0,
  hesitationTimer: null,
  suggestedMode: null,
  dashboard: null,
  exploreRootFilter: "",
};

const $ = (id) => document.getElementById(id);

async function apiGet(url) {
  if (!useStaticMode) {
    try {
      const res = await fetch(url);
      if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
        return await res.json();
      }
      useStaticMode = true;
    } catch (_) {
      useStaticMode = true;
    }
  }
  if (!staticEngine) staticEngine = new StaticVocabBackend();
  return staticEngine.handleGet(url);
}

async function apiPost(url, payload) {
  if (!useStaticMode) {
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
        return await res.json();
      }
      useStaticMode = true;
    } catch (_) {
      useStaticMode = true;
    }
  }
  if (!staticEngine) staticEngine = new StaticVocabBackend();
  return staticEngine.handlePost(url, payload);
}

function escapeHtml(str = "") {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function spawnSpark(text, color = "#34d399", anchorId = "comboVal") {
  const el = document.createElement("div");
  el.className = "float-spark";
  el.textContent = text;
  el.style.color = color;
  const target = $(anchorId) || $("comboVal");
  const rect = target.getBoundingClientRect();
  el.style.left = `${Math.max(20, rect.left)}px`;
  el.style.top = `${Math.max(20, rect.top - 4)}px`;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 720);
}

function applySchemaTheme(schemaCode) {
  const pal = SCHEMA_PALETTE[schemaCode] || SCHEMA_PALETTE.ANCHOR;
  document.documentElement.style.setProperty("--schema-accent", pal.accent);
  document.documentElement.style.setProperty("--schema-glow", pal.glow);
}

function focusGhostTyper() {
  const active = document.activeElement;
  if (active && (active.id === "customNoteInput" || active.id === "exploreSearchInput" || active.id === "dailyLimitInput" || active.tagName === "SELECT")) {
    return;
  }
  const gt = $("ghostTyper");
  if (gt && state.activeView === "arena") {
    gt.value = "";
    gt.focus({ preventScroll: true });
  }
}

async function refreshDashboard() {
  const data = await apiGet(`/api/dashboard?deck=${encodeURIComponent(state.deck)}`);
  state.dashboard = data;

  const p = data.progress;
  $("dueVal").textContent = p.total_due;
  $("todayVal").textContent = `${p.today_new} / ${p.today_reviews}`;
  $("litVal").textContent = `${p.encountered}/${p.total}`;
  $("retVal").textContent = `${p.avg_retention}%`;

  $("smoothQuickBtn").style.display = p.review_due > 35 ? "inline-block" : "none";

  const schemaSel = $("exploreSchemaFilter");
  if (schemaSel.options.length <= 1 && data.schemas) {
    data.schemas.forEach((s) => {
      const opt = document.createElement("option");
      opt.value = s.schema_code;
      opt.textContent = `${s.schema_symbol} ${s.schema_name}`;
      schemaSel.appendChild(opt);
    });
  }

  renderMatrixView(data);
}

/**
 * Render calligraphy red-tracing characters with blinking cursor on the next expected letter
 */
function renderWordChars(word) {
  const container = $("wordDisplay");
  container.innerHTML = "";
  [...word].forEach((ch, idx) => {
    const span = document.createElement("span");
    span.className = "word-char";
    if (idx < state.typedIndex) {
      span.classList.add("typed-ok");
    } else if (idx === state.typedIndex) {
      span.classList.add("cursor-now");
      if (state.typedError) span.classList.add("typed-err");
    }
    span.textContent = ch === " " ? "\u00A0" : ch;
    container.appendChild(span);
  });

  const statusEl = $("traceStatus");
  if (state.typedIndex > 0) {
    statusEl.textContent = `⌨️ 正在跟打 (${state.typedIndex}/${word.length}) · Backspace 可回退`;
    $("wordTraceBox").classList.add("typing-active");
  } else if (state.traceCycles > 0) {
    statusEl.textContent = `✦ 已跟打 ${state.traceCycles} 遍（可继续敲字母复练加深记忆）`;
    $("wordTraceBox").classList.remove("typing-active");
  } else {
    statusEl.textContent = `▸ 直接敲键盘字母点亮跟打（敲完自动揭晓）`;
    $("wordTraceBox").classList.remove("typing-active");
  }
}

function advanceAutoSkipChars(word) {
  // Automatically glide over spaces or punctuation if next char isn't alphanumeric
  while (state.typedIndex < word.length && !/[a-zA-Z]/.test(word[state.typedIndex])) {
    state.typedIndex += 1;
  }
}

function handleTraceLetter(charLower) {
  if (!state.currentCard) return;
  const targetWord = state.currentCard.word;
  advanceAutoSkipChars(targetWord);
  if (state.typedIndex >= targetWord.length) {
    state.typedIndex = 0;
    advanceAutoSkipChars(targetWord);
  }

  const expected = (targetWord[state.typedIndex] || "").toLowerCase();
  if (charLower === expected) {
    const stepNow = state.typedIndex;
    state.typedIndex += 1;
    state.typedError = false;
    advanceAutoSkipChars(targetWord);

    if (state.typedIndex >= targetWord.length) {
      // Fire zero-latency completion audio FIRST before any DOM layout work!
      sound.playWordComplete();
      state.traceCycles += 1;
      renderWordChars(targetWord);
      spawnSpark(`✦ 拼写点亮 ×${state.traceCycles}`, "#38bdf8", "wordTraceBox");
      if (!state.revealed) {
        revealCard(true);
      }
      const cardId = state.currentCard.id;
      setTimeout(() => {
        if (state.currentCard && state.currentCard.id === cardId && state.typedIndex >= targetWord.length) {
          state.typedIndex = 0;
          renderWordChars(targetWord);
        }
      }, 420);
    } else {
      // Fire zero-latency keystroke audio FIRST before DOM update!
      sound.playKeyTick(false, stepNow, targetWord.length);
      renderWordChars(targetWord);
    }
  } else {
    // Fire error boing FIRST before DOM update!
    sound.playKeyTick(true, state.typedIndex, targetWord.length);
    state.typedError = true;
    renderWordChars(targetWord);
  }
}

/**
 * Highlight target word (and its inflections like -ed, -ing, -s, -es, British/US -se/-ze) inside an English sentence
 */
function highlightWordInSentence(sentenceEn, targetWord) {
  const safeSent = escapeHtml(sentenceEn || "");
  const cleanTarget = (targetWord || "").trim().replace(/[^a-zA-Z]/g, "");
  if (cleanTarget.length < 2) return safeSent;

  // Build stem for matching inflections (e.g. paralyse -> paralys -> matches paralysed, paralyses, paralyze, paralyzing!)
  let stem = cleanTarget.toLowerCase();
  if (stem.endsWith("se") || stem.endsWith("ze")) {
    stem = stem.slice(0, -2) + "[sz]";
  } else if (stem.endsWith("e") && stem.length >= 4) {
    stem = escapeHtml(stem.slice(0, -1));
  } else if (stem.endsWith("y") && stem.length >= 4) {
    stem = escapeHtml(stem.slice(0, -1)) + "(?:y|i)";
  } else {
    stem = escapeHtml(stem);
  }

  try {
    const re = new RegExp(`\\b(${stem}[a-zA-Z]{0,5})\\b`, "gi");
    return safeSent.replace(re, "<mark>$1</mark>");
  } catch (_) {
    return safeSent;
  }
}

function renderSplitPuzzle(card, showFullConclusion = false) {
  const blocksEl = $("splitBlocks");
  const arrowEl = $("splitArrowLine");

  const morphs = card.morphemes && card.morphemes.length > 0
    ? card.morphemes
    : [{ part: card.word, role: "root", gloss: card.schema_name }];

  blocksEl.innerHTML = morphs
    .map((m, idx) => {
      const roleClass = m.role === "prefix" ? "role-prefix" : m.role === "suffix" ? "role-suffix" : "role-root";
      const plus = idx < morphs.length - 1 ? `<div class="split-plus">+</div>` : "";
      return `
        <div class="split-block ${roleClass}">
          <div class="sb-part">${escapeHtml(m.part)}</div>
          <div class="sb-meaning">${escapeHtml(m.gloss)}</div>
        </div>
        ${plus}
      `;
    })
    .join("");

  if (showFullConclusion) {
    // meta_sense now holds the concise 1-line punchy derivation (e.g. "半边身体松脱分开 ➔ 使瘫痪；使麻痹")
    arrowEl.innerHTML = `💡 ${escapeHtml(card.meta_sense || card.logic_formula)}`;
    arrowEl.style.display = "block";
  } else {
    arrowEl.style.display = "none";
  }
}

function showHint(playSound = true) {
  if (!state.currentCard) return;
  if (state.revealed) {
    if (playSound) sound.playSchemaReveal(state.currentCard.schema_code);
    return;
  }
  state.hintShown = true;
  $("schemaBox").classList.remove("masked");
  renderSplitPuzzle(state.currentCard, false);
  $("splitPanel").style.display = "block";
  if (playSound) sound.playSchemaReveal(state.currentCard.schema_code);
}

function renderCard(card) {
  clearTimeout(state.hesitationTimer);
  state.currentCard = card;
  state.revealed = false;
  state.hintShown = false;
  state.blitzAnswered = false;
  state.typedIndex = 0;
  state.typedError = false;
  state.traceCycles = 0;
  state.cardShownAt = performance.now();

  applySchemaTheme(card.schema_code);

  const badges = [];
  (card.tags || []).forEach((t) => badges.push(`<span class="pill exam">${escapeHtml(t)}</span>`));
  const qMap = {
    new: "✦ 新词初见",
    root_resonance: "⚡ 同词根共振",
    relearning: "↻ 瞬时重塑",
    review: "◈ 曲线巩固",
    mercy_review: "🌙 保底唤醒",
    mercy_light_new: "🌙 轻量热身",
    ahead_practice: "✦ 超前漫游",
  };
  badges.push(`<span class="${card.queue_source === "root_resonance" ? "pill resonance" : "pill"}">${qMap[card.queue_source] || "◈ 提取"}</span>`);
  if (card.is_blitz) badges.push(`<span class="pill blitz-pill">⚡ 闪电快选</span>`);
  if (card.memory.stability > 0) {
    badges.push(`<span class="pill">S=${card.memory.stability}d · ${card.memory.retrievability}%</span>`);
  }
  $("badgeGroup").innerHTML = badges.join("");

  const starBtn = $("starBtn");
  starBtn.classList.toggle("starred", Boolean(card.memory.starred));
  starBtn.innerHTML = `${card.memory.starred ? "★ 已星标" : "☆ 星标"} <kbd>/</kbd>`;

  advanceAutoSkipChars(card.word);
  renderWordChars(card.word);

  const phParts = [];
  if (card.ukphone) phParts.push(`UK /${escapeHtml(card.ukphone)}/`);
  if (card.usphone) phParts.push(`US /${escapeHtml(card.usphone)}/`);
  $("phoneticsText").textContent = phParts.join("  ");

  $("schemaSvgWrap").innerHTML = renderSchemaSVG(card.schema_code);
  $("schemaCaption").innerHTML = `<span>${escapeHtml(card.schema_symbol)}</span><span>${escapeHtml(card.schema_name)}</span>`;
  $("schemaSubText").textContent = card.cross_metaphor || "按 0 预先点亮图表与拆词积木";

  if (state.energyMode === "mercy") {
    $("schemaBox").classList.remove("masked");
    renderSplitPuzzle(card, false);
    $("splitPanel").style.display = "block";
    state.hintShown = true;
  } else {
    $("schemaBox").classList.add("masked");
    $("splitPanel").style.display = "none";
    state.hesitationTimer = setTimeout(() => {
      if (!state.revealed && !state.hintShown) showHint(false);
    }, 8500);
  }

  // Left & Right panes pre-reveal state
  $("leftMeaningCard").style.display = "none";
  $("rightBlueprint").style.display = "none";
  $("ratingGrid").style.display = "none";

  if (card.is_blitz && card.quiz_options && card.quiz_options.length === 4) {
    $("unrevealedGuide").style.display = "none";
    $("blitzZone").style.display = "block";
    $("revealBtn").style.display = "none";
    $("blitzGrid").innerHTML = card.quiz_options
      .map(
        (opt, i) => `
        <button class="blitz-opt" data-idx="${i}" data-correct="${opt.correct}">
          <kbd>${i + 1}</kbd>
          <span>${escapeHtml(opt.cn)}</span>
        </button>`
      )
      .join("");
    $("blitzGrid").querySelectorAll(".blitz-opt").forEach((btn) => {
      btn.addEventListener("click", () => handleBlitzChoice(Number(btn.dataset.idx)));
    });
  } else {
    $("blitzZone").style.display = "none";
    $("unrevealedGuide").style.display = "flex";
    $("revealBtn").style.display = "flex";
  }

  [1, 2, 3, 4].forEach((r) => {
    $(`ivl-${r}`).textContent = card.intervals[r] || "";
  });

  if (sound.ttsAutoplay) sound.speakWord(card.word);
  focusGhostTyper();
}

/**
 * Render multi-POS Chinese definitions cleanly into structured badge lines
 */
function renderStructuredCn(cnSummary = "") {
  const raw = String(cnSummary || "").trim();
  if (!raw) return "";
  // Split on ' ｜ ' or newline or before POS markers like n. / v. / adj. / adv.
  const segments = raw
    .split(/\s*(?:｜|\n)\s*|(?<=[；;。])\s*(?=(?:n|v|vt|vi|adj|a|adv|ad|prep|conj|pron|num|int|aux)\.\s*)/i)
    .map((s) => s.trim())
    .filter(Boolean);

  if (segments.length === 0) return escapeHtml(raw);

  return segments
    .slice(0, 4)
    .map((seg) => {
      const m = seg.match(/^([a-zA-Z&\/]{1,6}\.)\s*(.+)$/);
      if (m) {
        return `<div class="pos-line"><span class="pos-tag">${escapeHtml(m[1])}</span><span>${escapeHtml(m[2])}</span></div>`;
      }
      return `<div class="pos-line"><span>${escapeHtml(seg)}</span></div>`;
    })
    .join("");
}

function populateBlueprintDetails(card) {
  $("cnMeaning").innerHTML = renderStructuredCn(card.cn_summary);
  $("enEssence").textContent = card.en_def || "";
  $("customNoteInput").value = card.custom_note || "";

  renderSplitPuzzle(card, true);
  $("splitPanel").style.display = "block";

  // Populate highlighted easy-to-understand sentences!
  const usageList = $("usageList");
  const sents = card.sentences && card.sentences.length > 0 ? card.sentences.slice(0, 2) : [];
  if (sents.length > 0) {
    usageList.innerHTML = sents
      .map(
        (s, idx) => `
        <div class="usage-item">
          <div class="usage-en">
            <span>${highlightWordInSentence(s.en, card.word)}</span>
            <button class="sent-speak-btn" data-sent-idx="${idx}" title="朗读整句">🔊</button>
          </div>
          <div class="usage-cn">${escapeHtml(s.cn)}</div>
        </div>`
      )
      .join("");
    usageList.querySelectorAll(".sent-speak-btn").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        const sObj = sents[Number(btn.dataset.sentIdx)];
        if (sObj && sObj.en) sound.speakWord(sObj.en);
      });
    });
    $("usageCard").style.display = "flex";
  } else {
    $("usageCard").style.display = "none";
  }

  const extraBox = $("extraContextBox");
  const pieces = [];

  if (card.phrases && card.phrases.length > 0) {
    const pStr = card.phrases
      .slice(0, 3)
      .map((p) => `<strong>${escapeHtml(p.en)}</strong> <span style="color:var(--text-secondary)">${escapeHtml(p.cn)}</span>`)
      .join(" &nbsp;·&nbsp; ");
    pieces.push(`<div style="font-size:12px;">🔗 常用搭配：${pStr}</div>`);
  }

  const rootItems = [];
  (card.siblings || []).slice(0, 4).forEach((s) => {
    rootItems.push(
      `<button class="sibling-pill" data-wid="${s.id}">${escapeHtml(s.word)}<span>${escapeHtml(s.cn_summary)}</span></button>`
    );
  });
  if (rootItems.length === 0 && card.rel_words && card.rel_words.length > 0) {
    card.rel_words.slice(0, 4).forEach((rw) => {
      rootItems.push(
        `<span class="sibling-pill" style="cursor:default;">${escapeHtml(rw.word)}<span>${escapeHtml(rw.tran.slice(0, 14))}</span></span>`
      );
    });
  }
  if (rootItems.length > 0) {
    const rTitle = card.primary_root ? `同根串联 [${card.primary_root}]` : "同族派生词";
    pieces.push(
      `<div style="${pieces.length ? "margin-top:6px;padding-top:6px;border-top:1px solid rgba(148,163,184,0.1);" : ""}"><div class="info-title">🌌 ${escapeHtml(rTitle)}</div><div class="constellation-row">${rootItems.join("")}</div></div>`
    );
  }

  if (pieces.length > 0) {
    extraBox.innerHTML = pieces.join("");
    extraBox.style.display = "block";
    extraBox.querySelectorAll("button.sibling-pill[data-wid]").forEach((btn) => {
      btn.addEventListener("click", () => openWordModal(Number(btn.dataset.wid)));
    });
  } else {
    extraBox.style.display = "none";
  }
}

function revealCard(silent = false) {
  if (!state.currentCard || state.revealed) return;
  if (!silent) sound.playSchemaReveal(state.currentCard.schema_code);
  clearTimeout(state.hesitationTimer);
  state.revealed = true;

  $("schemaBox").classList.remove("masked");
  $("unrevealedGuide").style.display = "none";
  $("blitzZone").style.display = "none";

  populateBlueprintDetails(state.currentCard);

  $("leftMeaningCard").style.display = "block";
  $("rightBlueprint").style.display = "flex";
  $("revealBtn").style.display = "none";
  $("ratingGrid").style.display = "grid";
}

function handleBlitzChoice(choiceIdx) {
  if (!state.currentCard || state.blitzAnswered) return;
  state.blitzAnswered = true;
  const opts = $("blitzGrid").querySelectorAll(".blitz-opt");
  const chosenBtn = opts[choiceIdx];
  if (!chosenBtn) return;

  const isCorrect = chosenBtn.dataset.correct === "true";
  opts.forEach((b) => {
    if (b.dataset.correct === "true") b.classList.add("correct");
  });

  if (isCorrect) {
    sound.playEasy(state.combo + 1);
    spawnSpark("⚡ 快选命中!", "#34d399");
    setTimeout(() => revealCard(true), 240);
  } else {
    chosenBtn.classList.add("wrong");
    state.combo = 0;
    updateComboUI();
    sound.playAgain();
    setTimeout(() => revealCard(true), 420);
  }
}

function updateComboUI(isFast = false) {
  const el = $("comboVal");
  el.textContent = `×${state.combo}`;
  el.classList.toggle("combo-hot", state.combo >= 5);
  $("speedTag").innerHTML = isFast ? `<span style="color:#34d399;font-weight:700;">⚡极速</span>` : "";
}

async function submitRating(rating) {
  if (!state.currentCard) return;
  const card = state.currentCard;
  const elapsedMs = Math.round(performance.now() - state.cardShownAt);
  const isFast = rating >= 3 && elapsedMs < 1800;

  if (rating === 1) {
    state.combo = 0;
    sound.playAgain();
  } else if (rating === 2) {
    state.combo = Math.max(1, state.combo);
    sound.playHard();
  } else if (rating === 3) {
    state.combo += 1;
    sound.playGood(state.combo);
    spawnSpark(isFast ? `⚡ 极速 ×${state.combo}` : `+1 锚定 (${card.intervals[3]})`, "#38bdf8");
  } else if (rating === 4) {
    state.combo += 2;
    sound.playEasy(state.combo);
    spawnSpark(`✦ 秒杀 ×${state.combo}`, "#34d399");
  }

  updateComboUI(isFast);

  const arenaEl = $("arenaCard");
  arenaEl.classList.add("pop");
  setTimeout(() => arenaEl.classList.remove("pop"), 120);

  state.stepCount += 1;
  const lastRoot = card.primary_root || "";
  const prevId = card.id;

  const res = await apiPost("/api/review", {
    word_id: prevId,
    rating,
    response_ms: elapsedMs,
    energy_mode: state.energyMode,
    combo: state.combo,
  });

  if (res.suggest_mode && res.suggest_mode !== state.energyMode) {
    showModeSuggestion(res.suggest_mode);
  }

  await Promise.all([loadNextCard(prevId, lastRoot), refreshDashboard()]);
}

function showModeSuggestion(targetMode) {
  state.suggestedMode = targetMode;
  $("modeToastText").textContent =
    targetMode === "mercy"
      ? "🌙 状态感知：近期提取阻力升高，是否切至【保底模式】（自动点亮空间图式、暂停新词减压）？"
      : "⚡ 状态感知：提取速度极快！是否切至【冲刺模式】（高频闪电挑战与词根串联）？";
  $("modeToast").classList.add("visible");
}

async function loadNextCard(excludeId = 0, lastRoot = "") {
  const url = `/api/session/next?deck=${encodeURIComponent(state.deck)}&energy_mode=${encodeURIComponent(
    state.energyMode
  )}&exclude_id=${excludeId}&last_root=${encodeURIComponent(lastRoot)}&step=${state.stepCount}`;
  const data = await apiGet(url);
  if (data.empty || !data.card) {
    $("wordDisplay").textContent = "🎉 当前词本暂无词条";
    $("phoneticsText").textContent = "若选择了星标词本，请先在训练中按 / 键收藏词汇。";
    return;
  }
  renderCard(data.card);
}

async function setEnergyMode(mode, persist = true) {
  state.energyMode = mode;
  document.querySelectorAll(".energy-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === mode);
  });
  $("modeToast").classList.remove("visible");
  if (persist) await apiPost("/api/settings", { energy_mode: mode });
  if (state.currentCard && !state.revealed && mode === "mercy") showHint(false);
}

function renderMatrixView(data) {
  $("heatmapRow").innerHTML = (data.heatmap || [])
    .map((h) => {
      const alpha = h.count === 0 ? 0.03 : Math.min(0.75, 0.14 + h.count / 80);
      const border = h.count > 0 ? "rgba(56,189,248,0.45)" : "var(--border-subtle)";
      return `
        <div class="heat-cell" style="background:rgba(56,189,248,${alpha});border-color:${border};">
          <div style="color:var(--text-secondary);">${escapeHtml(h.date)}</div>
          <div style="font-weight:700;margin-top:2px;color:#f8fafc;">${h.count}</div>
        </div>
      `;
    })
    .join("");

  const grid = $("schemaMatrixGrid");
  grid.innerHTML = (data.schemas || [])
    .map((s) => {
      const pal = SCHEMA_PALETTE[s.schema_code] || SCHEMA_PALETTE.ANCHOR;
      const pct = s.total > 0 ? Math.round((s.lit * 100) / s.total) : 0;
      return `
        <div class="schema-tile" data-schema="${escapeHtml(s.schema_code)}">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span style="font-weight:700;color:${pal.accent};font-size:13px;">${escapeHtml(s.schema_name)}</span>
            <span style="font-family:var(--font-mono);font-size:11px;color:var(--text-secondary);">${escapeHtml(s.schema_symbol)}</span>
          </div>
          <div style="height:64px;margin:4px 0;">${renderSchemaSVG(s.schema_code)}</div>
          <div style="display:flex;justify-content:space-between;font-size:11.5px;color:var(--text-secondary);">
            <span>${s.lit} / ${s.total} 词</span>
            <span>${pct}%</span>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width:${pct}%;background:${pal.accent};"></div>
          </div>
        </div>
      `;
    })
    .join("");

  grid.querySelectorAll(".schema-tile").forEach((tile) => {
    tile.addEventListener("click", () => {
      switchView("explore");
      $("exploreSchemaFilter").value = tile.dataset.schema;
      runExploreSearch();
    });
  });
}

async function runExploreSearch() {
  const q = $("exploreSearchInput").value.trim();
  const sc = $("exploreSchemaFilter").value;
  const url = `/api/explore?deck=${encodeURIComponent(state.deck === "STARRED" ? "STARRED" : "ALL")}&q=${encodeURIComponent(
    q
  )}&schema=${encodeURIComponent(sc)}&root=${encodeURIComponent(state.exploreRootFilter)}`;
  const data = await apiGet(url);
  const list = $("exploreList");
  if (!data.items || data.items.length === 0) {
    list.innerHTML = `<div style="color:var(--text-secondary);padding:12px;">未找到匹配词条。</div>`;
    return;
  }
  list.innerHTML = data.items
    .map((it) => {
      const pal = SCHEMA_PALETTE[it.schema_code] || SCHEMA_PALETTE.ANCHOR;
      return `
        <div class="explore-item" data-wid="${it.id}">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <strong style="font-size:16px;">${escapeHtml(it.word)}</strong>
            <span class="pill" style="color:${pal.accent};border-color:${pal.accent}55;">${escapeHtml(it.schema_symbol)} ${escapeHtml(it.schema_name)}</span>
          </div>
          <div style="font-size:12.5px;color:#cbd5e1;margin:4px 0;">${escapeHtml(it.cn_summary)}</div>
          <div style="font-size:11px;font-family:var(--font-mono);color:var(--text-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
            ${escapeHtml(it.logic_formula)}
          </div>
        </div>
      `;
    })
    .join("");

  list.querySelectorAll(".explore-item").forEach((el) => {
    el.addEventListener("click", () => openWordModal(Number(el.dataset.wid)));
  });
}

async function openWordModal(wordId) {
  const data = await apiGet(`/api/word/${wordId}`);
  if (!data.card) return;
  const c = data.card;
  const pal = SCHEMA_PALETTE[c.schema_code] || SCHEMA_PALETTE.ANCHOR;
  const blocksHtml = (c.morphemes && c.morphemes.length ? c.morphemes : [{ part: c.word, role: "root", gloss: c.schema_name }])
    .map((m, idx, arr) => {
      const rc = m.role === "prefix" ? "role-prefix" : m.role === "suffix" ? "role-suffix" : "role-root";
      return `<div class="split-block ${rc}"><div class="sb-part">${escapeHtml(m.part)}</div><div class="sb-meaning">${escapeHtml(m.gloss)}</div></div>${idx < arr.length - 1 ? '<div class="split-plus">+</div>' : ""}`;
    })
    .join("");
  const sentsHtml = (c.sentences || [])
    .slice(0, 2)
    .map((s) => `<div class="usage-item"><div class="usage-en"><span>${highlightWordInSentence(s.en, c.word)}</span></div><div class="usage-cn">${escapeHtml(s.cn)}</div></div>`)
    .join("");

  $("modalWordTitle").innerHTML = `${escapeHtml(c.word)} <span style="font-size:13px;font-weight:400;color:var(--text-secondary);font-family:var(--font-mono);">/${escapeHtml(c.usphone)}/</span>`;
  $("modalBodyContent").innerHTML = `
    <div style="display:grid;grid-template-columns:1fr 150px;gap:12px;align-items:center;margin-bottom:10px;">
      <div>
        <div class="cn-meaning-banner" style="margin-bottom:5px;">${renderStructuredCn(c.cn_summary)}</div>
        <div style="font-size:12px;color:#93c5fd;font-style:italic;">${escapeHtml(c.en_def)}</div>
      </div>
      <div style="background:#070b14;border:1px solid ${pal.accent}66;border-radius:10px;padding:6px;text-align:center;">
        <div style="height:64px;">${renderSchemaSVG(c.schema_code)}</div>
        <div style="font-size:11.5px;color:${pal.accent};font-weight:700;">${escapeHtml(c.schema_name)}</div>
      </div>
    </div>
    <div class="split-panel" style="margin-bottom:10px;">
      <div class="info-title" style="color:${pal.accent};margin-bottom:6px;">🧩 词汇结构拆分</div>
      <div class="split-blocks">${blocksHtml}</div>
      <div class="split-arrow-line">💡 ${escapeHtml(c.meta_sense || c.logic_formula)}</div>
    </div>
    ${sentsHtml ? `<div class="usage-card"><div class="info-title" style="color:${pal.accent};margin-bottom:0;">💬 实用好懂例句</div>${sentsHtml}</div>` : ""}
  `;
  $("wordModal").classList.add("open");
}

function switchView(viewName) {
  state.activeView = viewName;
  document.querySelectorAll(".nav-tab").forEach((t) => {
    t.classList.toggle("active", t.dataset.view === viewName);
  });
  document.querySelectorAll(".view-section").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${viewName}`);
  });
  if (viewName === "explore") runExploreSearch();
  else if (viewName === "matrix") refreshDashboard();
  else focusGhostTyper();
}

async function toggleStar() {
  if (!state.currentCard) return;
  const nextStar = !state.currentCard.memory.starred;
  state.currentCard.memory.starred = nextStar;
  const starBtn = $("starBtn");
  starBtn.classList.toggle("starred", nextStar);
  starBtn.innerHTML = `${nextStar ? "★ 已星标" : "☆ 星标"} <kbd>/</kbd>`;
  sound.playKeyTick(false);
  await apiPost("/api/word/star", { word_id: state.currentCard.id, starred: nextStar });
  refreshDashboard();
}

async function saveCustomNote() {
  if (!state.currentCard) return;
  const note = $("customNoteInput").value.trim();
  state.currentCard.custom_note = note;
  await apiPost("/api/word/note", { word_id: state.currentCard.id, note });
  sound.playKeyTick(false);
  spawnSpark("✍️ 笔记已保存", "#c084fc");
  $("customNoteInput").blur();
  focusGhostTyper();
}

async function runBacklogSmooth() {
  const res = await apiPost("/api/mercy/smooth", { keep_today: 20 });
  sound.playEasy(3);
  alert(res.message);
  await refreshDashboard();
}

function bindEvents() {
  document.querySelectorAll(".nav-tab").forEach((tab) => {
    tab.addEventListener("click", () => switchView(tab.dataset.view));
  });

  $("helpOpenBtn").addEventListener("click", () => $("helpModal").classList.add("open"));
  $("closeHelpBtn").addEventListener("click", () => {
    $("helpModal").classList.remove("open");
    focusGhostTyper();
  });
  $("helpModal").addEventListener("click", (e) => {
    if (e.target === $("helpModal")) {
      $("helpModal").classList.remove("open");
      focusGhostTyper();
    }
  });

  $("wordTraceBox").addEventListener("click", () => focusGhostTyper());
  $("arenaCard").addEventListener("click", (e) => {
    const t = e.target.tagName;
    if (t !== "INPUT" && t !== "BUTTON" && t !== "SELECT") {
      focusGhostTyper();
    }
  });

  // Keep ghostTyper emptied so IME compositions never accumulate
  const gt = $("ghostTyper");
  gt.addEventListener("input", () => {
    gt.value = "";
  });

  $("deckSelect").addEventListener("change", async (e) => {
    state.deck = e.target.value;
    e.target.blur();
    await apiPost("/api/settings", { active_deck: state.deck });
    await Promise.all([refreshDashboard(), loadNextCard()]);
  });

  document.querySelectorAll(".energy-btn").forEach((btn) => {
    btn.addEventListener("click", () => setEnergyMode(btn.dataset.mode));
  });

  $("modeToastAccept").addEventListener("click", () => {
    if (state.suggestedMode) setEnergyMode(state.suggestedMode);
  });
  $("modeToastDismiss").addEventListener("click", () => $("modeToast").classList.remove("visible"));

  const styleLabels = {
    quirky: "🎲百变",
    bubble: "🫧啵啵",
    cyber8bit: "👾电玩",
    percussion: "🪵木鱼",
  };

  $("sfxStyleBtn").addEventListener("click", async () => {
    if (!sound.enabled) {
      sound.setConfig({ enabled: true });
      $("sfxToggleBtn").textContent = "🔔";
    }
    const nextMode = sound.cycleStyleMode();
    $("sfxStyleBtn").textContent = styleLabels[nextMode] || "🎲百变";
    await apiPost("/api/settings", { sfx_style: nextMode, sfx_enabled: "true" });
    focusGhostTyper();
  });

  $("sfxToggleBtn").addEventListener("click", async () => {
    const next = !sound.enabled;
    sound.setConfig({ enabled: next });
    $("sfxToggleBtn").textContent = next ? "🔔" : "🔕";
    if (next) sound.playQuirkyPreview();
    await apiPost("/api/settings", { sfx_enabled: String(next) });
    focusGhostTyper();
  });

  $("volSlider").addEventListener("input", (e) => {
    sound.setConfig({ volume: Number(e.target.value) / 100 });
  });
  $("volSlider").addEventListener("change", async (e) => {
    const v = Number(e.target.value) / 100;
    sound.playQuirkyPreview();
    await apiPost("/api/settings", { sfx_volume: String(v) });
    focusGhostTyper();
  });

  $("ttsAutoBtn").addEventListener("click", async () => {
    const next = !sound.ttsAutoplay;
    sound.setConfig({ ttsAutoplay: next });
    $("ttsAutoBtn").style.opacity = next ? "1" : "0.45";
    if (next && state.currentCard) sound.speakWord(state.currentCard.word);
    await apiPost("/api/settings", { tts_autoplay: String(next) });
  });

  $("hintBtn").addEventListener("click", () => showHint(true));
  $("schemaBox").addEventListener("click", () => showHint(true));
  $("speakBtn").addEventListener("click", () => {
    if (state.currentCard) sound.speakWord(state.currentCard.word);
  });
  $("starBtn").addEventListener("click", toggleStar);
  $("revealBtn").addEventListener("click", () => revealCard(false));
  $("saveNoteBtn").addEventListener("click", saveCustomNote);
  $("customNoteInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      saveCustomNote();
    }
  });

  document.querySelectorAll(".rate-btn").forEach((btn) => {
    btn.addEventListener("click", () => submitRating(Number(btn.dataset.rate)));
  });

  $("dailyLimitInput").addEventListener("change", async (e) => {
    const val = Math.max(5, Math.min(200, Number(e.target.value) || 25));
    e.target.value = val;
    await apiPost("/api/settings", { daily_new_limit: String(val) });
    refreshDashboard();
  });
  $("smoothBacklogBtn").addEventListener("click", runBacklogSmooth);
  $("smoothQuickBtn").addEventListener("click", runBacklogSmooth);

  let searchTimer = null;
  $("exploreSearchInput").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(runExploreSearch, 180);
  });
  $("exploreSchemaFilter").addEventListener("change", runExploreSearch);
  $("clearFilterBtn").addEventListener("click", () => {
    $("exploreSearchInput").value = "";
    $("exploreSchemaFilter").value = "";
    state.exploreRootFilter = "";
    runExploreSearch();
  });

  $("closeModalBtn").addEventListener("click", () => {
    $("wordModal").classList.remove("open");
    focusGhostTyper();
  });
  $("wordModal").addEventListener("click", (e) => {
    if (e.target === $("wordModal")) {
      $("wordModal").classList.remove("open");
      focusGhostTyper();
    }
  });

  // Global Full-Keyboard Handler (with physical KeyA..KeyZ fallback so even Chinese IME works!)
  window.addEventListener("keydown", (e) => {
    if ($("wordModal").classList.contains("open") || $("helpModal").classList.contains("open")) {
      if (e.key === "Escape") {
        $("wordModal").classList.remove("open");
        $("helpModal").classList.remove("open");
        focusGhostTyper();
      }
      return;
    }

    const activeEl = document.activeElement;
    const isRealInput =
      activeEl &&
      activeEl.id !== "ghostTyper" &&
      (activeEl.tagName === "INPUT" || activeEl.tagName === "TEXTAREA" || activeEl.tagName === "SELECT");

    if (isRealInput) {
      if (e.key === "Escape") {
        activeEl.blur();
        focusGhostTyper();
      }
      return;
    }

    if (state.activeView !== "arena" || !state.currentCard) return;

    // Mac-friendly Hint Hotkeys: '0' (same number row as 1~4!) or ',' (Comma) or '`' (Backquote)
    if (
      !e.metaKey &&
      !e.ctrlKey &&
      !e.altKey &&
      (e.key === "0" || e.code === "Digit0" || e.key === "," || e.code === "Comma" || e.key === "`" || e.code === "Backquote")
    ) {
      e.preventDefault();
      if (!state.revealed) showHint(true);
      return;
    }

    // Space or Enter: Reveal -> or Confirm Good (3)
    if (e.code === "Space" || e.key === "Enter") {
      e.preventDefault();
      if (!state.revealed) revealCard(false);
      else submitRating(3);
      return;
    }

    // 1..4 keys: Blitz choice or FSRS Rating
    if (["1", "2", "3", "4"].includes(e.key) || ["Digit1", "Digit2", "Digit3", "Digit4"].includes(e.code)) {
      if (!e.metaKey && !e.ctrlKey && !e.altKey) {
        e.preventDefault();
        const num = ["1", "2", "3", "4"].includes(e.key) ? Number(e.key) : Number(e.code.replace("Digit", ""));
        if (!state.revealed && state.currentCard.is_blitz && !state.blitzAnswered) {
          handleBlitzChoice(num - 1);
        } else {
          if (!state.revealed) revealCard(true);
          submitRating(num);
        }
        return;
      }
    }

    // Backspace during red-tracing
    if (e.key === "Backspace" && state.typedIndex > 0) {
      e.preventDefault();
      state.typedIndex = Math.max(0, state.typedIndex - 1);
      state.typedError = false;
      renderWordChars(state.currentCard.word);
      return;
    }

    // Non-letter dedicated quick hotkeys: ';' for pronunciation, '/' for star
    if (!e.metaKey && !e.ctrlKey && !e.altKey) {
      if (e.key === ";" || e.code === "Semicolon") {
        e.preventDefault();
        sound.speakWord(state.currentCard.word);
        return;
      }
      if (e.key === "/" || e.code === "Slash") {
        e.preventDefault();
        toggleStar();
        return;
      }

      // Red-Tracing Letter Detection (supports both English layout & Chinese IME via physical e.code KeyA..KeyZ!)
      let letter = "";
      if (/^[a-zA-Z]$/.test(e.key)) {
        letter = e.key.toLowerCase();
        $("imeWarn").classList.remove("visible");
      } else if ((e.key === "Process" || e.keyCode === 229 || e.isComposing) && /^Key[A-Z]$/.test(e.code)) {
        letter = e.code.slice(3).toLowerCase();
        $("imeWarn").classList.add("visible");
      }

      if (letter) {
        e.preventDefault();
        if ($("ghostTyper")) $("ghostTyper").value = "";
        handleTraceLetter(letter);
      }
    }
  });
}

async function init() {
  bindEvents();
  const dash = await apiGet("/api/dashboard");
  const s = dash.settings || {};

  state.deck = s.active_deck || "CORE";
  state.energyMode = s.energy_mode || "balanced";
  $("deckSelect").value = state.deck;
  $("dailyLimitInput").value = s.daily_new_limit || "25";

  const sfxEnabled = s.sfx_enabled !== "false";
  let sfxVol = parseFloat(s.sfx_volume || "0.78");
  if (sfxVol === 0.35) {
    // Auto-upgrade legacy quiet default to punchy 0.78!
    sfxVol = 0.78;
    apiPost("/api/settings", { sfx_volume: "0.78" });
  }
  const sfxStyle = s.sfx_style || "quirky";
  const ttsAuto = s.tts_autoplay === "true";

  const styleLabelsInit = { quirky: "🎲百变", bubble: "🫧啵啵", cyber8bit: "👾电玩", percussion: "🪵木鱼" };
  sound.setConfig({ enabled: sfxEnabled, volume: sfxVol, ttsAutoplay: ttsAuto, styleMode: sfxStyle });
  $("sfxToggleBtn").textContent = sfxEnabled ? "🔔" : "🔕";
  $("sfxStyleBtn").textContent = styleLabelsInit[sfxStyle] || "🎲百变";
  $("volSlider").value = Math.round(sfxVol * 100);
  $("ttsAutoBtn").style.opacity = ttsAuto ? "1" : "0.45";

  await setEnergyMode(state.energyMode, false);
  await Promise.all([refreshDashboard(), loadNextCard()]);
}

init();
