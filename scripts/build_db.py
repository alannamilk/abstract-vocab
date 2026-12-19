"""
Build the complete local SQLite database (vocab.db) for CET-4, CET-6, and IELTS,
integrating 10,500+ words with etymological root matrices, 16 geometric spatial schemas,
meta-sense unifying models, phrases, sentences, and FSRS memory tables.
"""

from __future__ import annotations
import json
import re
import sqlite3
import sys
from pathlib import Path
from typing import Dict, List, Any, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
RAW_DIR = PROJECT_DIR / ".raw_cache"
DB_PATH = PROJECT_DIR / "data" / "vocab.db"

sys.path.insert(0, str(SCRIPT_DIR))
from morpheme_knowledge import (
    PREFIX_VECTORS,
    CORE_ROOTS,
    SUFFIX_CATEGORIES,
    PHONESTHEMES,
    clean_cn_gloss,
    synthesize_meta_sense,
)


def build_variant_lookups():
    # Sort prefix variants longest-first for greedy safe matching
    prefix_lookup: List[Tuple[str, str, str, str, str]] = []
    for canon, variants, sym, gloss, schema in PREFIX_VECTORS:
        for v in variants:
            prefix_lookup.append((v, canon, sym, gloss, schema))
    prefix_lookup.sort(key=lambda x: len(x[0]), reverse=True)

    # Sort root variants longest-first
    root_lookup: List[Tuple[str, str, str, str]] = []
    for rkey, (variants, gloss, schema) in CORE_ROOTS.items():
        for v in variants:
            root_lookup.append((v, rkey, gloss, schema))
    root_lookup.sort(key=lambda x: len(x[0]), reverse=True)

    # Sort suffix variants longest-first
    suffix_lookup: List[Tuple[str, str, str]] = []
    for canon, variants, gloss in SUFFIX_CATEGORIES:
        for v in variants:
            suffix_lookup.append((v, canon, gloss))
    suffix_lookup.sort(key=lambda x: len(x[0]), reverse=True)

    return prefix_lookup, root_lookup, suffix_lookup


def load_external_root_indices() -> Tuple[Dict[str, List[Dict[str, str]]], Dict[str, Dict[str, Any]]]:
    """Load Xekin97 8,892 Wiktionary roots & Cigen Chinese root decompositions."""
    word_to_xroots: Dict[str, List[Dict[str, str]]] = {}
    for i in range(1, 10):
        p = RAW_DIR / f"roots-00{i}.json"
        if not p.exists():
            continue
        items = json.loads(p.read_text("utf-8"))
        for it in items:
            r_str = (it.get("root") or "").strip()
            meaning = (it.get("meaning") or "").strip()
            r_class = (it.get("class") or "root").strip()
            if not r_str or not meaning:
                continue
            # Clean overly verbose Wiktionary boilerplate
            short_m = meaning.split(";")[0].strip()
            if len(short_m) > 68:
                short_m = short_m[:65] + "..."
            rec = {"root": r_str, "meaning": short_m, "class": r_class}
            for ex in it.get("example", []):
                w_low = ex.strip().lower()
                if w_low:
                    word_to_xroots.setdefault(w_low, []).append(rec)

    cigen_map: Dict[str, Dict[str, Any]] = {}
    cp = RAW_DIR / "cigen.json"
    if cp.exists():
        cg = json.loads(cp.read_text("utf-8"))
        for ent in cg.get("entries", []):
            w = (ent.get("word") or "").strip().lower()
            if w:
                cigen_map[w] = ent

    return word_to_xroots, cigen_map


def analyze_word_morphemes(
    word: str,
    prefix_lookup,
    root_lookup,
    suffix_lookup,
    xroots: List[Dict[str, str]],
    cigen_entry: Dict[str, Any] | None,
) -> Tuple[List[Dict[str, str]], str, str]:
    """
    Decompose word into cognitive vector morphemes:
    Returns (morpheme_parts, preferred_schema, primary_root_key)
    """
    w = word.lower().strip()
    alpha_w = re.sub(r"[^a-z]", "", w)
    parts: List[Dict[str, str]] = []
    preferred_schema = ""
    primary_root = ""

    if len(alpha_w) < 3:
        return parts, preferred_schema, primary_root

    # 1. Check curated structural match: [optional prefix] + [core root] + [optional suffix]
    matched_prefix = None
    matched_root = None
    matched_suffix = None

    # Try matching core root inside word with strict boundary plausibility
    best_score = -1
    best_combo = None

    for rv, rkey, rgloss, rschema in root_lookup:
        idx = alpha_w.find(rv)
        if idx == -1:
            continue
        left = alpha_w[:idx]
        right = alpha_w[idx + len(rv):]

        # Validate left part (must be empty or a valid prefix or small connecting vowel)
        p_match = None
        if left == "":
            p_score = 3
        else:
            for pv, pcanon, psym, pgloss, pschema in prefix_lookup:
                if left == pv or (len(pv) >= 2 and left in (pv + "o", pv + "i")):
                    p_match = (pcanon, psym, pgloss, pschema, left)
                    break
            if p_match:
                p_score = 5 + len(left)
            elif len(left) <= 2 and len(rv) >= 5:
                p_score = 1
            else:
                continue  # Reject false mid-word substring!

        # Validate right part (must be empty, silent 'e', or plausible suffix chain)
        s_match = None
        if right in ("", "e", "s", "ed"):
            s_score = 3
        else:
            for sv, scanon, sgloss in suffix_lookup:
                if right == sv or right.endswith(sv) and len(right) - len(sv) <= 3:
                    s_match = (scanon, sgloss, right)
                    break
            if s_match:
                s_score = 4 + min(len(right), 4)
            elif len(right) <= 2 and len(rv) >= 4:
                s_score = 1
            else:
                continue

        total_score = len(rv) * 3 + p_score + s_score
        if total_score > best_score:
            best_score = total_score
            best_combo = (p_match, (rv, rkey, rgloss, rschema), s_match)

    if best_combo:
        p_match, r_match, s_match = best_combo
        rv, rkey, rgloss, rschema = r_match
        primary_root = rkey
        if p_match:
            pcanon, psym, pgloss, pschema, p_raw = p_match
            # Refine in-/im- negation vs injection heuristic
            if pcanon.startswith("in-") and any(s_match and s_match[2].endswith(x) for x in ("able", "ible", "al", "id", "ite", "ent", "ant")):
                # Keep flexible; semantic cues will refine if negative
                pass
            parts.append({"part": pcanon, "role": "prefix", "symbol": psym, "gloss": pgloss})
            preferred_schema = pschema
        parts.append({"part": rv, "role": "root", "symbol": "◈", "gloss": rgloss})
        if not preferred_schema:
            preferred_schema = rschema
        if s_match:
            scanon, sgloss, _ = s_match
            parts.append({"part": scanon, "role": "suffix", "symbol": "⇒", "gloss": sgloss})
        return parts, preferred_schema, primary_root

    # 2. Fallback to Cigen Chinese decomposition if available
    if cigen_entry and cigen_entry.get("components"):
        for comp in cigen_entry["components"]:
            m = (comp.get("morpheme") or "").strip()
            h = (comp.get("hint") or "").strip()
            if m:
                role = "root" if h else "prefix"
                parts.append({"part": m, "role": role, "symbol": "◈" if h else "→", "gloss": h or "构词词缀"})
                if role == "root" and not primary_root:
                    primary_root = m
        if parts:
            return parts, preferred_schema, primary_root

    # 3. Fallback to Xekin97 Wiktionary exact etymological index
    if xroots:
        # Filter out self-referential roots (where root == word itself) & deduplicate cognate variants
        filtered_xr = [
            xr for xr in xroots
            if re.sub(r"[^a-z]", "", xr["root"].lower()) not in ("", alpha_w)
        ]
        sorted_xr = sorted(
            filtered_xr,
            key=lambda x: (0 if x["class"] == "root" else (1 if x["class"] == "prefix" else 2), -len(x["root"]))
        )
        seen_r = set()
        seen_m = set()
        for xr in sorted_xr:
            r_clean = xr["root"]
            r_alpha = re.sub(r"[^a-z]", "", r_clean.lower())
            m_sig = xr["meaning"].lower()[:18]
            if r_alpha in seen_r or m_sig in seen_m:
                continue
            # Also skip if an already chosen morpheme starts with or is a prefix of this cognate variant
            if any(existing.startswith(r_alpha) or r_alpha.startswith(existing) for existing in seen_r if len(r_alpha) <= 4):
                continue
            seen_r.add(r_alpha)
            seen_m.add(m_sig)
            role = xr["class"] if xr["class"] in ("prefix", "suffix", "root") else "root"
            sym = "→" if role == "prefix" else ("⇒" if role == "suffix" else "◈")
            parts.append({"part": r_clean, "role": role, "symbol": sym, "gloss": xr["meaning"]})
            if role == "root" and not primary_root:
                primary_root = r_clean.strip("-")
            if len(parts) >= 3:
                break
        if parts:
            # Check if first prefix matches our spatial vector schema
            p0_alpha = re.sub(r"[^a-z]", "", parts[0]["part"].lower())
            for pv, _, _, _, pschema in prefix_lookup:
                if p0_alpha == pv:
                    preferred_schema = pschema
                    break
            return parts, preferred_schema, primary_root

    # 4. Atomic / Germanic word strategy: check clear prefix/suffix + Phonestheme sound-symbolism!
    for ph, ph_short, ph_desc, ph_schema in PHONESTHEMES:
        if alpha_w.startswith(ph) and len(alpha_w) >= 4:
            parts.append({"part": f"{ph}-", "role": "phonestheme", "symbol": "∿", "gloss": ph_desc})
            preferred_schema = ph_schema
            primary_root = f"音义簇:{ph}-"
            # Also attach clear suffix if present
            for sv, scanon, sgloss in suffix_lookup:
                if len(sv) >= 3 and alpha_w.endswith(sv) and len(alpha_w) - len(sv) >= 3:
                    parts.append({"part": scanon, "role": "suffix", "symbol": "⇒", "gloss": sgloss})
                    break
            return parts, preferred_schema, primary_root

    return parts, preferred_schema, primary_root


def parse_full_jsonl_entry(obj: Dict[str, Any]) -> Dict[str, Any]:
    hw = (obj.get("headWord") or "").strip()
    rank = int(obj.get("wordRank") or 5000)
    c = obj.get("content", {}).get("word", {}).get("content", {})

    usphone = (c.get("usphone") or c.get("phone") or "").strip()
    ukphone = (c.get("ukphone") or c.get("phone") or "").strip()
    star = int(c.get("star") or 0)

    trans_list = c.get("trans") or []
    cn_summary, en_def = clean_cn_gloss(trans_list)

    raw_rem = ""
    if isinstance(c.get("remMethod"), dict):
        raw_rem = (c["remMethod"].get("val") or "").strip()

    # Related root-family words
    rel_words = []
    if isinstance(c.get("relWord"), dict):
        for grp in c["relWord"].get("rels", []):
            pos = grp.get("pos", "")
            for w_item in grp.get("words", [])[:4]:
                hwd = (w_item.get("hwd") or "").strip()
                tran = (w_item.get("tran") or "").strip()
                if hwd and hwd.lower() != hw.lower():
                    rel_words.append({"word": hwd, "pos": pos, "tran": tran})

    # Synonyms & Antonyms
    syno_data = {"synonyms": [], "antonyms": []}
    if isinstance(c.get("syno"), dict):
        for s_grp in c["syno"].get("synos", [])[:3]:
            ws = [x.get("w") for x in s_grp.get("hwds", [])[:4] if x.get("w")]
            if ws:
                syno_data["synonyms"].append({
                    "sense": f"{s_grp.get('pos', '')} {s_grp.get('tran', '')}".strip(),
                    "words": ws,
                })
    if isinstance(c.get("antos"), dict):
        ants = [x.get("hwd") for x in c["antos"].get("anto", [])[:5] if x.get("hwd")]
        syno_data["antonyms"] = ants

    # High-frequency phrases
    phrases = []
    if isinstance(c.get("phrase"), dict):
        for p in c["phrase"].get("phrases", [])[:4]:
            pc = (p.get("pContent") or "").strip()
            pcn = (p.get("pCn") or "").strip()
            if pc:
                phrases.append({"en": pc, "cn": pcn})

    # Authentic context sentences
    sentences = []
    if isinstance(c.get("sentence"), dict):
        for s in c["sentence"].get("sentences", [])[:3]:
            sc = (s.get("sContent") or "").strip()
            scn = (s.get("sCn") or "").strip()
            if sc:
                sentences.append({"en": sc, "cn": scn})

    return {
        "word": hw,
        "rank": rank,
        "star": star,
        "usphone": usphone,
        "ukphone": ukphone,
        "cn_summary": cn_summary,
        "en_def": en_def,
        "raw_rem": raw_rem,
        "rel_words": rel_words[:8],
        "syno_data": syno_data,
        "phrases": phrases,
        "sentences": sentences,
    }


def main():
    print("Loading morphological & etymological indices...")
    prefix_lookup, root_lookup, suffix_lookup = build_variant_lookups()
    word_to_xroots, cigen_map = load_external_root_indices()

    merged: Dict[str, Dict[str, Any]] = {}

    # Load full JSONLs in order so rich fields merge cleanly
    sources = [
        ("CET4", "cet4_full.jsonl"),
        ("CET6", "cet6_full.jsonl"),
        ("IELTS", "ielts_full.jsonl"),
    ]
    for tag, fname in sources:
        fpath = RAW_DIR / fname
        for line in fpath.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            obj = json.loads(line)
            parsed = parse_full_jsonl_entry(obj)
            w = parsed["word"]
            if not w:
                continue
            w_low = w.lower()
            if w_low not in merged:
                parsed["tags"] = {tag}
                merged[w_low] = parsed
            else:
                cur = merged[w_low]
                cur["tags"].add(tag)
                cur["rank"] = min(cur["rank"], parsed["rank"])
                cur["star"] = max(cur["star"], parsed["star"])
                if not cur["usphone"] and parsed["usphone"]:
                    cur["usphone"] = parsed["usphone"]
                if not cur["ukphone"] and parsed["ukphone"]:
                    cur["ukphone"] = parsed["ukphone"]
                if not cur["en_def"] and parsed["en_def"]:
                    cur["en_def"] = parsed["en_def"]
                if not cur["raw_rem"] and parsed["raw_rem"]:
                    cur["raw_rem"] = parsed["raw_rem"]
                if len(parsed["rel_words"]) > len(cur["rel_words"]):
                    cur["rel_words"] = parsed["rel_words"]
                if len(parsed["sentences"]) > len(cur["sentences"]):
                    cur["sentences"] = parsed["sentences"]
                if len(parsed["phrases"]) > len(cur["phrases"]):
                    cur["phrases"] = parsed["phrases"]

    # Supplement with comprehensive IELTS_order.json (ensures complete listening/reading coverage)
    extra_path = RAW_DIR / "ielts_extra.json"
    if extra_path.exists():
        extra_items = json.loads(extra_path.read_text("utf-8"))
        for idx, it in enumerate(extra_items):
            w = (it.get("name") or "").strip()
            # Filter noisy abbreviations or pure punctuation entries if empty trans
            trans_arr = it.get("trans") or []
            cn_str = "；".join(t.strip() for t in trans_arr if t and t.strip())
            if not w or not cn_str or len(w) < 2:
                continue
            w_low = w.lower()
            if w_low in merged:
                merged[w_low]["tags"].add("IELTS")
            else:
                merged[w_low] = {
                    "word": w,
                    "rank": 4000 + idx,
                    "star": 1,
                    "usphone": (it.get("usphone") or "").strip(),
                    "ukphone": (it.get("ukphone") or "").strip(),
                    "cn_summary": cn_str,
                    "en_def": "",
                    "raw_rem": "",
                    "rel_words": [],
                    "syno_data": {"synonyms": [], "antonyms": []},
                    "phrases": [],
                    "sentences": [],
                    "tags": {"IELTS"},
                }

    print(f"Total merged vocabulary entries: {len(merged)}")

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()

    cur.executescript(
        """
        PRAGMA journal_mode=WAL;
        PRAGMA synchronous=NORMAL;

        CREATE TABLE words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word TEXT NOT NULL,
            word_lower TEXT UNIQUE NOT NULL,
            usphone TEXT,
            ukphone TEXT,
            tags TEXT NOT NULL,
            is_cet4 INTEGER DEFAULT 0,
            is_cet6 INTEGER DEFAULT 0,
            is_ielts INTEGER DEFAULT 0,
            is_core_overlap INTEGER DEFAULT 0,
            freq_score INTEGER DEFAULT 0,
            cn_summary TEXT NOT NULL,
            en_def TEXT,
            schema_code TEXT NOT NULL,
            schema_name TEXT NOT NULL,
            schema_symbol TEXT NOT NULL,
            logic_formula TEXT NOT NULL,
            meta_sense TEXT NOT NULL,
            cross_metaphor TEXT NOT NULL,
            morphemes_json TEXT NOT NULL,
            primary_root TEXT,
            rel_words_json TEXT NOT NULL,
            synonyms_json TEXT NOT NULL,
            phrases_json TEXT NOT NULL,
            sentences_json TEXT NOT NULL,
            custom_note TEXT DEFAULT ''
        );

        CREATE TABLE memory_state (
            word_id INTEGER PRIMARY KEY,
            state INTEGER DEFAULT 0,
            stability REAL DEFAULT 0.0,
            difficulty REAL DEFAULT 5.0,
            reps INTEGER DEFAULT 0,
            lapses INTEGER DEFAULT 0,
            last_review REAL DEFAULT 0.0,
            due REAL DEFAULT 0.0,
            starred INTEGER DEFAULT 0,
            FOREIGN KEY(word_id) REFERENCES words(id)
        );

        CREATE TABLE review_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL,
            rating INTEGER NOT NULL,
            response_ms INTEGER DEFAULT 0,
            energy_mode TEXT DEFAULT 'balanced',
            combo INTEGER DEFAULT 0,
            reviewed_at REAL NOT NULL
        );

        CREATE TABLE user_settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )

    rows_to_insert = []
    schema_counts: Dict[str, int] = {}
    decomposed_count = 0

    for w_low, rec in merged.items():
        if not rec["cn_summary"]:
            continue
        tags_set = rec["tags"]
        is_cet4 = 1 if "CET4" in tags_set else 0
        is_cet6 = 1 if "CET6" in tags_set else 0
        is_ielts = 1 if "IELTS" in tags_set else 0
        is_core = 1 if (is_cet4 + is_cet6 + is_ielts >= 2 and is_ielts == 1) else 0

        morphemes, pref_schema, primary_root = analyze_word_morphemes(
            rec["word"],
            prefix_lookup,
            root_lookup,
            suffix_lookup,
            word_to_xroots.get(w_low, []),
            cigen_map.get(w_low),
        )
        if morphemes:
            decomposed_count += 1

        blueprint = synthesize_meta_sense(
            word=rec["word"],
            cn_summary=rec["cn_summary"],
            en_def=rec["en_def"],
            morpheme_parts=morphemes,
            schema_key=pref_schema,
            raw_rem=rec["raw_rem"],
        )
        sc = blueprint["schema"]
        schema_counts[sc] = schema_counts.get(sc, 0) + 1

        # Higher freq_score = prioritized earlier in New queue (high exam overlap + rich root leverage + exam star)
        has_rich_root = 1 if (primary_root and not primary_root.startswith("音义簇")) else 0
        freq_score = (
            (is_cet4 + is_cet6 + is_ielts) * 300
            + rec["star"] * 80
            + has_rich_root * 120
            + (60 if rec["sentences"] else 0)
            - min(rec["rank"], 6000) // 30
        )

        tags_str = ",".join(sorted(tags_set))
        rows_to_insert.append(
            (
                rec["word"],
                w_low,
                rec["usphone"],
                rec["ukphone"],
                tags_str,
                is_cet4,
                is_cet6,
                is_ielts,
                is_core,
                freq_score,
                rec["cn_summary"],
                rec["en_def"],
                blueprint["schema"],
                blueprint["schema_name"],
                blueprint["schema_symbol"],
                blueprint["logic_formula"],
                blueprint["meta_sense"],
                blueprint["cross_metaphor"],
                json.dumps(blueprint["morphemes"], ensure_ascii=False),
                primary_root,
                json.dumps(rec["rel_words"], ensure_ascii=False),
                json.dumps(rec["syno_data"], ensure_ascii=False),
                json.dumps(rec["phrases"], ensure_ascii=False),
                json.dumps(rec["sentences"], ensure_ascii=False),
            )
        )

    # Sort before insertion so IDs naturally align with high-leverage core words first
    rows_to_insert.sort(key=lambda r: (-r[9], r[1]))

    cur.executemany(
        """
        INSERT INTO words (
            word, word_lower, usphone, ukphone, tags,
            is_cet4, is_cet6, is_ielts, is_core_overlap, freq_score,
            cn_summary, en_def, schema_code, schema_name, schema_symbol,
            logic_formula, meta_sense, cross_metaphor, morphemes_json, primary_root,
            rel_words_json, synonyms_json, phrases_json, sentences_json
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows_to_insert,
    )

    cur.executescript(
        """
        CREATE INDEX idx_words_cet4 ON words(is_cet4, freq_score DESC);
        CREATE INDEX idx_words_cet6 ON words(is_cet6, freq_score DESC);
        CREATE INDEX idx_words_ielts ON words(is_ielts, freq_score DESC);
        CREATE INDEX idx_words_core ON words(is_core_overlap, freq_score DESC);
        CREATE INDEX idx_words_schema ON words(schema_code);
        CREATE INDEX idx_words_root ON words(primary_root);
        CREATE INDEX idx_mem_due ON memory_state(state, due);
        CREATE INDEX idx_logs_time ON review_logs(reviewed_at);
        """
    )

    default_settings = [
        ("active_deck", "CORE"),      # CORE | IELTS | CET4 | CET6 | ALL
        ("energy_mode", "balanced"),  # flow | balanced | mercy
        ("daily_new_limit", "25"),
        ("sfx_enabled", "true"),
        ("sfx_volume", "0.35"),
        ("tts_autoplay", "false"),    # Off by default so background music stays 100% undisturbed unless user presses [V] or toggles on!
    ]
    cur.executemany("INSERT INTO user_settings (key, value) VALUES (?, ?)", default_settings)

    conn.commit()
    conn.close()

    print(f"Successfully built {DB_PATH}!")
    print(f"Inserted {len(rows_to_insert)} words. Morpheme/Phonestheme coverage: {decomposed_count}/{len(rows_to_insert)} ({decomposed_count*100/len(rows_to_insert):.1f}%)")
    print("Geometric Schema distribution:", json.dumps(schema_counts, ensure_ascii=False))


if __name__ == "__main__":
    main()
