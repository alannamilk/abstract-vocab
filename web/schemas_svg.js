/**
 * 16 Dynamic Cognitive Geometric Image-Schemas (SVG Visualizers).
 * Renders animated vector fields, attractors, phase boundaries, and force diagrams
 * so abstract thinkers anchor vocabulary via spatial topology rather than rote translation.
 */

export const SCHEMA_PALETTE = {
  CONVERGE:  { accent: "#38bdf8", glow: "rgba(56,189,248,0.25)", tag: "向心坍缩" },
  DIVERGE:   { accent: "#fb923c", glow: "rgba(251,146,60,0.25)", tag: "离心色散" },
  PIERCE:    { accent: "#2dd4bf", glow: "rgba(45,212,191,0.25)", tag: "隧穿破界" },
  EXTRACT:   { accent: "#facc15", glow: "rgba(250,204,21,0.25)", tag: "逆向萃取" },
  SUPPRESS:  { accent: "#818cf8", glow: "rgba(129,140,248,0.25)", tag: "法向钳位" },
  ELEVATE:   { accent: "#34d399", glow: "rgba(52,211,153,0.25)", tag: "能级跃迁" },
  INJECT:    { accent: "#c084fc", glow: "rgba(192,132,252,0.25)", tag: "势阱注入" },
  OPPOSE:    { accent: "#f87171", glow: "rgba(248,113,113,0.25)", tag: "正反对冲" },
  CYCLE:     { accent: "#60a5fa", glow: "rgba(96,165,250,0.25)", tag: "递归闭环" },
  BOUNDARY:  { accent: "#f472b6", glow: "rgba(244,114,182,0.25)", tag: "拓扑禁区" },
  BRIDGE:    { accent: "#22d3ee", glow: "rgba(34,211,238,0.25)", tag: "张量桥接" },
  DUAL:      { accent: "#a78bfa", glow: "rgba(167,139,250,0.25)", tag: "双态叠加" },
  FRACTURE:  { accent: "#fb7185", glow: "rgba(251,113,133,0.25)", tag: "奇点解理" },
  ANCHOR:    { accent: "#67e8f9", glow: "rgba(103,232,249,0.25)", tag: "不动点锁定" },
  FLOW:      { accent: "#38bdf8", glow: "rgba(56,189,248,0.25)", tag: "梯度层流" },
  RADIATE:   { accent: "#fbbf24", glow: "rgba(251,191,36,0.25)", tag: "全向显影" },
};

export function renderSchemaSVG(code = "ANCHOR") {
  const pal = SCHEMA_PALETTE[code] || SCHEMA_PALETTE.ANCHOR;
  const c = pal.accent;

  const defs = `
    <defs>
      <marker id="arr-${code}" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto-start-reverse">
        <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill="${c}" />
      </marker>
      <radialGradient id="rg-${code}" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="${c}" stop-opacity="0.35"/>
        <stop offset="100%" stop-color="${c}" stop-opacity="0"/>
      </radialGradient>
    </defs>
  `;

  let body = "";
  switch (code) {
    case "CONVERGE":
      body = `
        <circle cx="100" cy="60" r="38" fill="url(#rg-${code})" class="svg-pulse"/>
        <circle cx="100" cy="60" r="24" fill="none" stroke="${c}" stroke-opacity="0.28" stroke-dasharray="3 3"/>
        <line x1="26" y1="22" x2="86" y2="52" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <line x1="26" y1="98" x2="86" y2="68" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <line x1="174" y1="22" x2="114" y2="52" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <line x1="174" y1="98" x2="114" y2="68" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <circle cx="100" cy="60" r="7" fill="${c}"/>
      `;
      break;

    case "DIVERGE":
      body = `
        <circle cx="100" cy="60" r="36" fill="url(#rg-${code})"/>
        <circle cx="100" cy="60" r="6" fill="none" stroke="${c}" stroke-width="2"/>
        <line x1="107" y1="55" x2="168" y2="22" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <line x1="107" y1="65" x2="168" y2="98" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <line x1="93" y1="55" x2="32" y2="22" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <line x1="93" y1="65" x2="32" y2="98" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
      `;
      break;

    case "PIERCE":
      body = `
        <rect x="88" y="16" width="24" height="88" rx="4" fill="${c}" fill-opacity="0.12" stroke="${c}" stroke-opacity="0.5" stroke-dasharray="4 3"/>
        <line x1="22" y1="60" x2="174" y2="60" stroke="${c}" stroke-width="2.8" marker-end="url(#arr-${code})" class="svg-flow-fast"/>
        <circle cx="100" cy="60" r="11" fill="none" stroke="${c}" stroke-width="1.6" class="svg-pulse"/>
      `;
      break;

    case "EXTRACT":
      body = `
        <rect x="28" y="24" width="66" height="72" rx="10" fill="${c}" fill-opacity="0.08" stroke="${c}" stroke-opacity="0.45" stroke-width="1.8"/>
        <circle cx="61" cy="60" r="6" fill="none" stroke="${c}" stroke-opacity="0.4" stroke-dasharray="2 2"/>
        <path d="M 61 60 L 152 60" stroke="${c}" stroke-width="2.5" marker-end="url(#arr-${code})" class="svg-flow-fast"/>
        <circle cx="166" cy="60" r="8" fill="${c}" class="svg-pulse"/>
      `;
      break;

    case "SUPPRESS":
      body = `
        <line x1="28" y1="74" x2="172" y2="74" stroke="${c}" stroke-width="2.2"/>
        <path d="M 55 96 Q 100 68 145 96" fill="none" stroke="${c}" stroke-opacity="0.38" stroke-width="1.8" stroke-dasharray="3 3"/>
        <line x1="65" y1="22" x2="65" y2="64" stroke="${c}" stroke-width="2.2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <line x1="100" y1="16" x2="100" y2="64" stroke="${c}" stroke-width="2.8" marker-end="url(#arr-${code})" class="svg-flow"/>
        <line x1="135" y1="22" x2="135" y2="64" stroke="${c}" stroke-width="2.2" marker-end="url(#arr-${code})" class="svg-flow"/>
      `;
      break;

    case "ELEVATE":
      body = `
        <line x1="26" y1="78" x2="174" y2="78" stroke="${c}" stroke-opacity="0.35" stroke-dasharray="4 4"/>
        <path d="M 34 94 C 75 92, 95 62, 152 24" fill="none" stroke="${c}" stroke-width="2.8" marker-end="url(#arr-${code})" class="svg-flow-fast"/>
        <circle cx="158" cy="20" r="14" fill="url(#rg-${code})" class="svg-pulse"/>
      `;
      break;

    case "INJECT":
      body = `
        <rect x="96" y="22" width="74" height="76" rx="14" fill="url(#rg-${code})" stroke="${c}" stroke-width="2"/>
        <line x1="24" y1="60" x2="124" y2="60" stroke="${c}" stroke-width="2.6" marker-end="url(#arr-${code})" class="svg-flow-fast"/>
        <circle cx="136" cy="60" r="7" fill="${c}" class="svg-pulse"/>
      `;
      break;

    case "OPPOSE":
      body = `
        <line x1="100" y1="22" x2="100" y2="98" stroke="${c}" stroke-width="2" stroke-dasharray="3 3"/>
        <line x1="24" y1="60" x2="89" y2="60" stroke="${c}" stroke-width="2.6" marker-end="url(#arr-${code})"/>
        <line x1="176" y1="60" x2="111" y2="60" stroke="${c}" stroke-width="2.6" marker-end="url(#arr-${code})"/>
        <circle cx="100" cy="60" r="16" fill="url(#rg-${code})" class="svg-pulse"/>
      `;
      break;

    case "CYCLE":
      body = `
        <path d="M 62 42 A 38 30 0 1 1 58 76" fill="none" stroke="${c}" stroke-width="2.4" marker-end="url(#arr-${code})" class="svg-flow"/>
        <circle cx="100" cy="60" r="5" fill="${c}"/>
      `;
      break;

    case "BOUNDARY":
      body = `
        <rect x="44" y="20" width="112" height="80" rx="16" fill="${c}" fill-opacity="0.09" stroke="${c}" stroke-width="2.4"/>
        <circle cx="100" cy="60" r="6" fill="${c}"/>
        <circle cx="24" cy="40" r="3.5" fill="${c}" fill-opacity="0.4"/>
        <circle cx="176" cy="80" r="3.5" fill="${c}" fill-opacity="0.4"/>
        <line x1="18" y1="78" x2="36" y2="68" stroke="${c}" stroke-opacity="0.45" stroke-width="1.6"/>
      `;
      break;

    case "BRIDGE":
      body = `
        <circle cx="46" cy="60" r="16" fill="url(#rg-${code})" stroke="${c}" stroke-width="2"/>
        <circle cx="154" cy="60" r="16" fill="url(#rg-${code})" stroke="${c}" stroke-width="2"/>
        <circle cx="46" cy="60" r="5" fill="${c}"/>
        <circle cx="154" cy="60" r="5" fill="${c}"/>
        <line x1="64" y1="55" x2="136" y2="55" stroke="${c}" stroke-width="2.2" class="svg-flow"/>
        <line x1="136" y1="65" x2="64" y2="65" stroke="${c}" stroke-width="2.2" class="svg-flow"/>
      `;
      break;

    case "DUAL":
      body = `
        <circle cx="74" cy="60" r="28" fill="${c}" fill-opacity="0.1" stroke="${c}" stroke-width="1.8"/>
        <circle cx="126" cy="60" r="28" fill="${c}" fill-opacity="0.1" stroke="${c}" stroke-width="1.8"/>
        <circle cx="100" cy="60" r="5.5" fill="${c}" class="svg-pulse"/>
      `;
      break;

    case "FRACTURE":
      body = `
        <line x1="24" y1="60" x2="84" y2="60" stroke="${c}" stroke-width="3"/>
        <line x1="116" y1="60" x2="176" y2="60" stroke="${c}" stroke-width="3"/>
        <polyline points="106,20 92,56 108,62 94,100" fill="none" stroke="${c}" stroke-width="2.4" class="svg-pulse"/>
      `;
      break;

    case "FLOW":
      body = `
        <path d="M 22 42 Q 66 26, 102 42 T 176 42" fill="none" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})" class="svg-flow"/>
        <path d="M 22 62 Q 66 46, 102 62 T 176 62" fill="none" stroke="${c}" stroke-width="2.4" marker-end="url(#arr-${code})" class="svg-flow-fast"/>
        <path d="M 22 82 Q 66 66, 102 82 T 176 82" fill="none" stroke="${c}" stroke-opacity="0.65" stroke-width="1.8" marker-end="url(#arr-${code})" class="svg-flow"/>
      `;
      break;

    case "RADIATE":
      body = `
        <circle cx="100" cy="60" r="38" fill="url(#rg-${code})" class="svg-pulse"/>
        <circle cx="100" cy="60" r="9" fill="${c}"/>
        <circle cx="100" cy="60" r="22" fill="none" stroke="${c}" stroke-opacity="0.55" stroke-width="1.6"/>
        <line x1="100" y1="44" x2="100" y2="16" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})"/>
        <line x1="115" y1="52" x2="160" y2="28" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})"/>
        <line x1="115" y1="68" x2="160" y2="92" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})"/>
        <line x1="85" y1="52" x2="40" y2="28" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})"/>
        <line x1="85" y1="68" x2="40" y2="92" stroke="${c}" stroke-width="2" marker-end="url(#arr-${code})"/>
      `;
      break;

    case "ANCHOR":
    default:
      body = `
        <line x1="30" y1="60" x2="170" y2="60" stroke="${c}" stroke-opacity="0.25" stroke-dasharray="3 3"/>
        <line x1="100" y1="18" x2="100" y2="102" stroke="${c}" stroke-opacity="0.25" stroke-dasharray="3 3"/>
        <polygon points="100,26 134,60 100,94 66,60" fill="${c}" fill-opacity="0.12" stroke="${c}" stroke-width="2.2"/>
        <circle cx="100" cy="60" r="6.5" fill="${c}"/>
      `;
      break;
  }

  return `
    <svg viewBox="0 0 200 120" class="schema-svg" aria-label="${code}">
      ${defs}
      ${body}
    </svg>
  `;
}
