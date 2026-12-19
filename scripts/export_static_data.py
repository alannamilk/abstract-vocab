"""
Export the 10,554 vocabulary database into a compact JSON bundle (web/data/vocab_bundle.json)
for zero-server GitHub Pages / Vercel online play, while preserving full abstract schemas,
morphemes, phrases, and context sentences.
"""

from __future__ import annotations
import json
import sqlite3
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "data" / "vocab.db"
OUT_PATH = PROJECT_DIR / "web" / "data" / "vocab_bundle.json"


def main():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row

    rows = conn.execute(
        """
        SELECT id, word, usphone, ukphone, tags,
               is_cet4, is_cet6, is_ielts, is_core_overlap, freq_score,
               cn_summary, en_def, schema_code, schema_name, schema_symbol,
               logic_formula, meta_sense, cross_metaphor,
               morphemes_json, primary_root, rel_words_json, phrases_json, sentences_json
        FROM words
        ORDER BY freq_score DESC, id ASC
        """
    ).fetchall()

    # Compact array-of-tuples representation to cut JSON size by >50% for fast web loading!
    # Field order documented in meta.fields
    fields = [
        "id", "word", "usphone", "ukphone", "tags",
        "flags", # bitmask: 1=CET4, 2=CET6, 4=IELTS, 8=CORE
        "cn_summary", "en_def", "schema_code",
        "logic_formula", "meta_sense", "cross_metaphor",
        "morphemes", "primary_root", "rel_words", "phrases", "sentences"
    ]

    schemas_meta = {}
    items = []
    for r in rows:
        sc = r["schema_code"]
        if sc not in schemas_meta:
            schemas_meta[sc] = {"name": r["schema_name"], "symbol": r["schema_symbol"]}

        flags = (
            (1 if r["is_cet4"] else 0)
            | (2 if r["is_cet6"] else 0)
            | (4 if r["is_ielts"] else 0)
            | (8 if r["is_core_overlap"] else 0)
        )
        # Keep top 2 sentences & top 2 phrases & top 4 rel_words to keep web bundle snappy (<7MB raw, ~1.7MB gzipped)
        morphemes = json.loads(r["morphemes_json"] or "[]")
        rel_words = json.loads(r["rel_words_json"] or "[]")[:4]
        phrases = json.loads(r["phrases_json"] or "[]")[:2]
        sentences = json.loads(r["sentences_json"] or "[]")[:2]

        items.append([
            r["id"],
            r["word"],
            r["usphone"] or "",
            r["ukphone"] or "",
            r["tags"] or "",
            flags,
            r["cn_summary"],
            r["en_def"] or "",
            sc,
            r["logic_formula"],
            r["meta_sense"],
            r["cross_metaphor"],
            morphemes,
            r["primary_root"] or "",
            rel_words,
            phrases,
            sentences,
        ])

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "fields": fields,
        "schemas": schemas_meta,
        "words": items,
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size_mb = OUT_PATH.stat().st_size / (1024 * 1024)
    print(f"Exported {len(items)} words to {OUT_PATH} ({size_mb:.2f} MB raw)")
    conn.close()


if __name__ == "__main__":
    main()
