"""
Upgrade all 10,554 words with comprehensive, common-first multi-POS Chinese definitions!
Combines:
1. Junior & Senior High School foundational everyday meanings (初中 + 高中 core everyday senses first!)
2. ECDICT comprehensive multi-POS common meanings (filtering out obscure [计]/[医]/[化] domain tags)
3. CET-4 / CET-6 / IELTS exam-tested advanced / polysemous senses ("熟词僻义" preserved right after common senses!)
"""

from __future__ import annotations
import json
import re
import sqlite3
import urllib.parse
import urllib.request
from collections import OrderedDict
from pathlib import Path
from typing import Dict, List, Tuple

PROJECT_DIR = Path(__file__).resolve().parent.parent
CACHE_DIR = PROJECT_DIR / ".raw_cache"
USER_DB_PATH = PROJECT_DIR / "data" / "vocab.db"
SEED_DB_PATH = PROJECT_DIR / "data" / "seed_vocab.db"

POS_NORMALIZE = {
    "n": "n.",
    "noun": "n.",
    "v": "v.",
    "vt": "v.",
    "vi": "v.",
    "vt&vi": "v.",
    "v&n": "v./n.",
    "n&v": "n./v.",
    "a": "adj.",
    "adj": "adj.",
    "ad": "adv.",
    "adv": "adv.",
    "prep": "prep.",
    "conj": "conj.",
    "pron": "pron.",
    "num": "num.",
    "art": "art.",
    "int": "int.",
    "interj": "int.",
    "aux": "aux.",
    "modal": "aux.",
    "abbr": "abbr.",
}


def norm_pos(raw_pos: str) -> str:
    p = raw_pos.strip().lower().rstrip(".")
    return POS_NORMALIZE.get(p, (p + ".") if p and len(p) <= 6 else "")


def split_clean_glosses(text: str) -> List[str]:
    # Remove domain tags like [计], [医], [经], [法], (古), etc.
    t = re.sub(r"\[[^\]]{1,6}\]", "", text)
    t = re.sub(r"【[^】]{1,6}】", "", t)
    # Remove long parenthetical annotations while keeping short helpful ones like (使)
    t = re.sub(r"[（(][^）)]{7,}[）)]", "", t)
    # Split on commas / semicolons outside parentheses
    parts = []
    buf = []
    depth = 0
    for ch in t:
        if ch in "（(":
            depth += 1
            buf.append(ch)
        elif ch in "）)":
            depth = max(0, depth - 1)
            buf.append(ch)
        elif depth == 0 and ch in "，,；;、":
            s = "".join(buf).strip()
            if s:
                parts.append(s)
            buf = []
        else:
            buf.append(ch)
    last = "".join(buf).strip()
    if last:
        parts.append(last)

    cleaned = []
    for p in parts:
        # Strip stray leading POS if embedded
        p2 = re.sub(r"^(?:n|v|vt|vi|adj|a|adv|ad|prep|conj|pron|num)\.\s*", "", p, flags=re.I).strip()
        if p2 and len(p2) <= 18:
            cleaned.append(p2)
    return cleaned


def add_sense_dedup(bucket: List[str], new_item: str, max_items: int = 5) -> None:
    if len(bucket) >= max_items or not new_item:
        return
    # Strip minor punctuation for similarity comparison
    core_new = re.sub(r"[（()）….\s的]", "", new_item)
    if not core_new:
        return
    for existing in bucket:
        core_ex = re.sub(r"[（()）….\s的]", "", existing)
        if core_new == core_ex:
            return
        # If exact substring of an existing short gloss (e.g. "植物" already in, skip redundant "植物" or if "解决" vs "设法解决")
        if len(core_new) >= 2 and (core_new in core_ex or core_ex in core_new):
            # Keep the clearer/more common one already added
            return
    bucket.append(new_item)


def parse_ecdict_translation(tr: str) -> List[Tuple[str, List[str]]]:
    out: List[Tuple[str, List[str]]] = []
    if not tr:
        return out
    for line in tr.replace("\\n", "\n").splitlines():
        line = line.strip()
        if not line or line.startswith("["):
            continue
        m = re.match(r"^([a-zA-Z&]+)\.\s*(.+)$", line)
        if m:
            pos = norm_pos(m.group(1))
            glosses = split_clean_glosses(m.group(2))
        else:
            pos = ""
            glosses = split_clean_glosses(line)
        if glosses:
            out.append((pos, glosses))
    return out


def ensure_book_cached(book_cn: str, local_name: str) -> Path:
    dest = CACHE_DIR / local_name
    if dest.exists() and dest.stat().st_size > 1000:
        return dest
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    url = (
        "https://raw.githubusercontent.com/KyleBing/english-vocabulary/master/full_line_jsonl/simple/"
        + urllib.parse.quote("正序/" + book_cn)
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        dest.write_bytes(r.read())
    return dest


def load_tiered_exam_senses(targets: set) -> Tuple[Dict[str, List[Tuple[str, List[str]]]], Dict[str, List[Tuple[str, List[str]]]]]:
    """
    Tier 1 (Foundation everyday senses): 初中 + 高中
    Tier 2 (University & IELTS exam senses): 四级 + 六级 + 雅思
    """
    foundation: Dict[str, List[Tuple[str, List[str]]]] = {}
    advanced: Dict[str, List[Tuple[str, List[str]]]] = {}

    tier1_books = [("初中.jsonl", "chuzhong_s.jsonl"), ("高中.jsonl", "gaozhong_s.jsonl")]
    tier2_books = [("四级.jsonl", "cet4_s.jsonl"), ("六级.jsonl", "cet6_s.jsonl"), ("雅思.jsonl", "ielts_s.jsonl")]

    for label_list, target_dict in [(tier1_books, foundation), (tier2_books, advanced)]:
        for book_cn, fn in label_list:
            p = ensure_book_cached(book_cn, fn)
            for line in p.read_text("utf-8").splitlines():
                if not line.strip():
                    continue
                obj = json.loads(line)
                w = (obj.get("word") or obj.get("headWord") or "").strip().lower()
                if w not in targets:
                    continue
                # simple jsonl format: {"word": "...", "translations": [{"translation": "...", "type": "n"}]}
                trans = obj.get("translations") or []
                for t in trans:
                    pos = norm_pos(t.get("type") or t.get("pos") or "")
                    tr_str = t.get("translation") or t.get("tranCn") or ""
                    gs = split_clean_glosses(tr_str)
                    if gs:
                        target_dict.setdefault(w, []).append((pos, gs))

    return foundation, advanced


def build_comprehensive_cn(
    w_low: str,
    old_cn: str,
    foundation_map: Dict[str, List[Tuple[str, List[str]]]],
    ecdict_map: Dict[str, Dict[str, str]],
    advanced_map: Dict[str, List[Tuple[str, List[str]]]],
) -> str:
    pos_buckets: "OrderedDict[str, List[str]]" = OrderedDict()

    def ingest(entries: List[Tuple[str, List[str]]], per_source_cap: int, bucket_cap: int):
        for pos, gs in entries:
            key = pos or "释"
            if key not in pos_buckets:
                if len(pos_buckets) >= 4 and key != "释":
                    continue
                pos_buckets[key] = []
            for g in gs[:per_source_cap]:
                add_sense_dedup(pos_buckets[key], g, max_items=bucket_cap)

    # 1. Foundation everyday meanings FIRST (初中 + 高中: guarantees '地址', '植物', '屏幕', '秒/第二', '春天', '句子', '声音', '好的' lead!)
    if w_low in foundation_map:
        ingest(foundation_map[w_low], per_source_cap=3, bucket_cap=5)

    # 2. ECDICT top 3 common senses per POS (fills in comprehensive standard dictionary POS & common meanings!)
    ec = ecdict_map.get(w_low)
    if ec and ec.get("translation"):
        ingest(parse_ecdict_translation(ec["translation"]), per_source_cap=3, bucket_cap=5)

    # 3. CET-4 / CET-6 / IELTS exam-specific / polysemous senses ("熟词僻义" like address=解决, plant=工厂, screen=筛查, second=支持, fine=罚款!)
    if w_low in advanced_map:
        ingest(advanced_map[w_low], per_source_cap=3, bucket_cap=6)

    # 4. Fallback to existing old_cn if nothing matched (for the 6 ultra-rare phrases not in ECDICT)
    if not pos_buckets:
        return old_cn

    # Merge stray un-POS'd "释" bucket if real POS buckets exist
    if "释" in pos_buckets and len(pos_buckets) > 1:
        extra_gs = pos_buckets.pop("释")
        first_key = next(iter(pos_buckets))
        for g in extra_gs:
            add_sense_dedup(pos_buckets[first_key], g, max_items=6)

    lines = []
    for pos, gs in list(pos_buckets.items())[:4]:
        if not gs:
            continue
        prefix = f"{pos} " if pos != "释" else ""
        lines.append(f"{prefix}{'，'.join(gs)}")

    return " ｜ ".join(lines) if lines else old_cn


def apply_to_db(db_path: Path, updates: List[Tuple[str, str, int]]) -> None:
    conn = sqlite3.connect(str(db_path))
    conn.executemany(
        "UPDATE words SET cn_summary = ?, usphone = COALESCE(NULLIF(usphone, ''), ?) WHERE id = ?",
        updates,
    )
    conn.commit()
    conn.close()


def main():
    conn = sqlite3.connect(str(SEED_DB_PATH))
    conn.row_factory = sqlite3.Row
    rows = conn.execute("SELECT id, word, word_lower, cn_summary, usphone FROM words").fetchall()
    conn.close()

    targets = {r["word_lower"] for r in rows}
    ecdict_map = json.loads((CACHE_DIR / "ecdict_matched.json").read_text("utf-8"))
    print("Loading Junior/Senior High + CET4/6 + IELTS tiered senses...")
    foundation_map, advanced_map = load_tiered_exam_senses(targets)

    updates: List[Tuple[str, str, int]] = []
    for r in rows:
        w_low = r["word_lower"]
        new_cn = build_comprehensive_cn(w_low, r["cn_summary"], foundation_map, ecdict_map, advanced_map)
        ec_phone = (ecdict_map.get(w_low, {}).get("phonetic") or "").strip()
        updates.append((new_cn, ec_phone, r["id"]))

    if USER_DB_PATH.exists():
        apply_to_db(USER_DB_PATH, updates)
        print("Updated user database:", USER_DB_PATH)
    if SEED_DB_PATH.exists():
        apply_to_db(SEED_DB_PATH, updates)
        print("Updated seed database:", SEED_DB_PATH)


if __name__ == "__main__":
    main()
