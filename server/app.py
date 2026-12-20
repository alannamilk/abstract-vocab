"""
Local Persistent Backend Server for Abstract Vocab Studio (四六级 + 雅思抽象图式记忆工坊).
Zero external dependencies (Python 3.12 stdlib: http.server + sqlite3).
"""

from __future__ import annotations
import argparse
import json
import mimetypes
import random
import shutil
import sqlite3
import sys
import time
import urllib.parse
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional

SERVER_DIR = Path(__file__).resolve().parent
PROJECT_DIR = SERVER_DIR.parent
WEB_DIR = PROJECT_DIR / "web"
DB_PATH = PROJECT_DIR / "data" / "vocab.db"
SEED_DB_PATH = PROJECT_DIR / "data" / "seed_vocab.db"


def ensure_local_db() -> None:
    if not DB_PATH.exists() and SEED_DB_PATH.exists():
        shutil.copy2(SEED_DB_PATH, DB_PATH)

sys.path.insert(0, str(SERVER_DIR))
from fsrs import CardMemoryState, HumanizedFSRS, retrievability

FSRS_ENGINE = HumanizedFSRS()


def get_db() -> sqlite3.Connection:
    ensure_local_db()
    conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    conn.row_factory = sqlite3.Row
    return conn


def deck_where_clause(deck: str) -> str:
    d = (deck or "CORE").upper()
    if d == "CET4":
        return "w.is_cet4 = 1"
    if d == "CET6":
        return "w.is_cet6 = 1"
    if d == "IELTS":
        return "w.is_ielts = 1"
    if d == "CORE":
        return "w.is_core_overlap = 1"
    if d == "STARRED":
        return "COALESCE(m.starred, 0) = 1"
    return "1=1"


def start_of_today_ts() -> float:
    now = datetime.now()
    midnight = datetime(now.year, now.month, now.day)
    return midnight.timestamp()


def serialize_word_card(conn: sqlite3.Connection, row: sqlite3.Row, energy_mode: str, now_ts: float, include_quiz: bool = False) -> Dict[str, Any]:
    state = int(row["state"] or 0)
    stability = float(row["stability"] or 0.0)
    difficulty = float(row["difficulty"] or 5.0)
    reps = int(row["reps"] or 0)
    lapses = int(row["lapses"] or 0)
    last_review = float(row["last_review"] or 0.0)
    due = float(row["due"] or 0.0)
    starred = int(row["starred"] or 0)

    card_state = CardMemoryState(
        state=state,
        stability=stability,
        difficulty=difficulty,
        reps=reps,
        lapses=lapses,
        last_review=last_review,
        due=due,
    )
    intervals = FSRS_ENGINE.preview_intervals(card_state, now_ts=now_ts, energy_mode=energy_mode)

    cur_r = 1.0 if state == 0 else retrievability(max(0.0, (now_ts - last_review) / 86400.0), max(stability, 0.1))

    # Fetch up to 5 sibling words sharing the same primary_root in exam vocabulary for topological clustering!
    siblings = []
    proot = row["primary_root"] or ""
    if proot and not proot.startswith("音义簇"):
        sib_rows = conn.execute(
            """
            SELECT id, word, cn_summary, schema_code, schema_symbol
            FROM words
            WHERE primary_root = ? AND id != ?
            ORDER BY freq_score DESC
            LIMIT 5
            """,
            (proot, row["id"]),
        ).fetchall()
        siblings = [
            {
                "id": sr["id"],
                "word": sr["word"],
                "cn_summary": sr["cn_summary"].split("｜")[0].split("；")[0][:20].strip(),
                "schema_code": sr["schema_code"],
                "schema_symbol": sr["schema_symbol"],
            }
            for sr in sib_rows
        ]

    # Optional Lightning Blitz distractors (preferring confusable / same-schema or similar-length words)
    quiz_options = []
    if include_quiz:
        dist_rows = conn.execute(
            """
            SELECT id, word, cn_summary, schema_name
            FROM words
            WHERE id != ? AND ABS(LENGTH(word) - LENGTH(?)) <= 3
            ORDER BY RANDOM()
            LIMIT 3
            """,
            (row["id"], row["word"]),
        ).fetchall()
        quiz_options = [
            {
                "id": row["id"],
                "cn": " · ".join(p.strip()[:18] for p in row["cn_summary"].split("｜")[:2]),
                "correct": True,
            }
        ] + [
            {
                "id": dr["id"],
                "cn": " · ".join(p.strip()[:18] for p in dr["cn_summary"].split("｜")[:2]),
                "correct": False,
            }
            for dr in dist_rows
        ]
        random.shuffle(quiz_options)

    return {
        "id": row["id"],
        "word": row["word"],
        "usphone": row["usphone"] or "",
        "ukphone": row["ukphone"] or "",
        "tags": row["tags"].split(",") if row["tags"] else [],
        "cn_summary": row["cn_summary"],
        "en_def": row["en_def"] or "",
        "schema_code": row["schema_code"],
        "schema_name": row["schema_name"],
        "schema_symbol": row["schema_symbol"],
        "logic_formula": row["logic_formula"],
        "meta_sense": row["meta_sense"],
        "cross_metaphor": row["cross_metaphor"],
        "morphemes": json.loads(row["morphemes_json"] or "[]"),
        "primary_root": proot,
        "siblings": siblings,
        "rel_words": json.loads(row["rel_words_json"] or "[]"),
        "synonyms": json.loads(row["synonyms_json"] or "{}"),
        "phrases": json.loads(row["phrases_json"] or "[]"),
        "sentences": json.loads(row["sentences_json"] or "[]"),
        "custom_note": row["custom_note"] or "",
        "memory": {
            "state": state,
            "stability": round(stability, 2),
            "difficulty": round(difficulty, 2),
            "reps": reps,
            "lapses": lapses,
            "retrievability": round(cur_r * 100, 1),
            "starred": bool(starred),
        },
        "intervals": intervals,
        "quiz_options": quiz_options,
    }


def get_settings(conn: sqlite3.Connection) -> Dict[str, str]:
    rows = conn.execute("SELECT key, value FROM user_settings").fetchall()
    return {r["key"]: r["value"] for r in rows}


def api_dashboard(conn: sqlite3.Connection, params: Dict[str, List[str]]) -> Dict[str, Any]:
    settings = get_settings(conn)
    deck = (params.get("deck", [settings.get("active_deck", "CORE")])[0]).upper()
    where_sql = deck_where_clause(deck)
    now_ts = time.time()
    today_ts = start_of_today_ts()

    # Deck counts
    deck_totals = conn.execute(
        """
        SELECT
            COUNT(*) AS all_cnt,
            SUM(is_core_overlap) AS core_cnt,
            SUM(is_ielts) AS ielts_cnt,
            SUM(is_cet4) AS cet4_cnt,
            SUM(is_cet6) AS cet6_cnt
        FROM words
        """
    ).fetchone()
    starred_cnt = conn.execute("SELECT COUNT(*) FROM memory_state WHERE starred = 1").fetchone()[0]

    stats = conn.execute(
        f"""
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN COALESCE(m.state, 0) > 0 THEN 1 ELSE 0 END) AS encountered,
            SUM(CASE WHEN COALESCE(m.state, 0) = 2 AND COALESCE(m.stability, 0) >= 14 THEN 1 ELSE 0 END) AS mature,
            SUM(CASE WHEN COALESCE(m.state, 0) IN (1, 3) AND COALESCE(m.due, 0) <= ? THEN 1 ELSE 0 END) AS learning_due,
            SUM(CASE WHEN COALESCE(m.state, 0) = 2 AND COALESCE(m.due, 0) <= ? THEN 1 ELSE 0 END) AS review_due
        FROM words w
        LEFT JOIN memory_state m ON w.id = m.word_id
        WHERE {where_sql}
        """,
        (now_ts + 300, now_ts),
    ).fetchone()

    # Today's activity
    today_reviews = conn.execute(
        "SELECT COUNT(*) FROM review_logs WHERE reviewed_at >= ?",
        (today_ts,),
    ).fetchone()[0]

    today_new = conn.execute(
        """
        SELECT COUNT(DISTINCT word_id)
        FROM review_logs
        WHERE reviewed_at >= ?
          AND word_id IN (SELECT word_id FROM memory_state WHERE reps <= 2 AND last_review >= ?)
        """,
        (today_ts, today_ts),
    ).fetchone()[0]

    # 14-day pulse heatmap & streak
    fourteen_days_ago = today_ts - 13 * 86400
    log_days = conn.execute(
        """
        SELECT CAST((reviewed_at - ?) / 86400 AS INT) AS day_idx, COUNT(*) AS cnt
        FROM review_logs
        WHERE reviewed_at >= ?
        GROUP BY day_idx
        """,
        (fourteen_days_ago, fourteen_days_ago),
    ).fetchall()
    day_map = {int(r["day_idx"]): int(r["cnt"]) for r in log_days}
    heatmap = []
    for i in range(14):
        dt = datetime.fromtimestamp(fourteen_days_ago + i * 86400)
        heatmap.append({"date": dt.strftime("%m-%d"), "count": day_map.get(i, 0)})

    # Compute streak
    streak = 0
    for i in range(13, -1, -1):
        if day_map.get(i, 0) > 0:
            streak += 1
        elif i < 13:
            break

    # Average retrievability across learned cards
    active_cards = conn.execute(
        "SELECT stability, last_review FROM memory_state WHERE state > 0 AND stability > 0 LIMIT 2000"
    ).fetchall()
    if active_cards:
        avg_r = sum(
            retrievability(max(0.0, (now_ts - r["last_review"]) / 86400.0), r["stability"])
            for r in active_cards
        ) / len(active_cards)
        avg_r_pct = round(avg_r * 100, 1)
    else:
        avg_r_pct = 100.0

    # 16 Geometric Schemas illumination progress
    schema_rows = conn.execute(
        f"""
        SELECT
            w.schema_code,
            w.schema_name,
            w.schema_symbol,
            COUNT(*) AS total,
            SUM(CASE WHEN COALESCE(m.state, 0) > 0 THEN 1 ELSE 0 END) AS lit
        FROM words w
        LEFT JOIN memory_state m ON w.id = m.word_id
        WHERE {where_sql}
        GROUP BY w.schema_code
        ORDER BY lit DESC, total DESC
        """
    ).fetchall()

    return {
        "settings": settings,
        "active_deck": deck,
        "decks": {
            "CORE": {"name": "三考高频核心交集", "total": deck_totals["core_cnt"] or 0, "desc": "四六级+雅思重叠高杠杆骨架词"},
            "IELTS": {"name": "雅思全量词库 (IELTS)", "total": deck_totals["ielts_cnt"] or 0, "desc": "涵盖听力/阅读/写作真题全词汇"},
            "CET4": {"name": "四级考纲全量 (CET-4)", "total": deck_totals["cet4_cnt"] or 0, "desc": "四级核心与基石词汇全覆盖"},
            "CET6": {"name": "六级进阶全量 (CET-6)", "total": deck_totals["cet6_cnt"] or 0, "desc": "六级高阶学术与阅读辨析词"},
            "ALL": {"name": "全库大满贯合集", "total": deck_totals["all_cnt"] or 0, "desc": "全部 10,554 个去重考纲词汇"},
            "STARRED": {"name": "星标重点词本", "total": starred_cnt, "desc": "你手动收藏的高难/妙喻词汇"},
        },
        "progress": {
            "total": stats["total"] or 0,
            "encountered": stats["encountered"] or 0,
            "mature": stats["mature"] or 0,
            "learning_due": stats["learning_due"] or 0,
            "review_due": stats["review_due"] or 0,
            "total_due": (stats["learning_due"] or 0) + (stats["review_due"] or 0),
            "today_reviews": today_reviews,
            "today_new": today_new,
            "daily_new_limit": int(settings.get("daily_new_limit", "25")),
            "avg_retention": avg_r_pct,
            "streak": streak,
        },
        "heatmap": heatmap,
        "schemas": [dict(r) for r in schema_rows],
    }


def api_next_card(conn: sqlite3.Connection, params: Dict[str, List[str]]) -> Dict[str, Any]:
    settings = get_settings(conn)
    deck = (params.get("deck", [settings.get("active_deck", "CORE")])[0]).upper()
    energy_mode = params.get("energy_mode", [settings.get("energy_mode", "balanced")])[0]
    exclude_id = int(params.get("exclude_id", ["0"])[0] or 0)
    last_root = (params.get("last_root", [""])[0] or "").strip()
    step_count = int(params.get("step", ["0"])[0] or 0)

    where_sql = deck_where_clause(deck)
    now_ts = time.time()
    today_ts = start_of_today_ts()

    base_select = """
        SELECT w.*,
               m.state, m.stability, m.difficulty, m.reps, m.lapses, m.last_review, m.due, m.starred
        FROM words w
        LEFT JOIN memory_state m ON w.id = m.word_id
    """

    chosen = None
    queue_source = "review"

    # 1. Urgent short-term learning/relearning cards due right now (or within 45s)
    chosen = conn.execute(
        f"""
        {base_select}
        WHERE ({where_sql}) AND w.id != ?
          AND COALESCE(m.state, 0) IN (1, 3)
          AND COALESCE(m.due, 0) <= ?
        ORDER BY m.due ASC
        LIMIT 1
        """,
        (exclude_id, now_ts + 45),
    ).fetchone()
    if chosen:
        queue_source = "relearning"

    # 2. Check daily new quota & Mercy mode rules
    daily_new_limit = int(settings.get("daily_new_limit", "25"))
    today_first_learns = conn.execute(
        """
        SELECT COUNT(*) FROM memory_state
        WHERE reps = 1 AND last_review >= ?
        """,
        (today_ts,),
    ).fetchone()[0]

    # Decide between Due Review vs New Card interleaving
    if not chosen:
        due_review = conn.execute(
            f"""
            {base_select}
            WHERE ({where_sql}) AND w.id != ?
              AND COALESCE(m.state, 0) = 2
              AND COALESCE(m.due, 0) <= ?
            ORDER BY m.due ASC
            LIMIT 1
            """,
            (exclude_id, now_ts),
        ).fetchone()

        # In Mercy mode: prioritize due reviews only, cap pressure, only show new if user has 0 learned cards total
        if energy_mode == "mercy":
            if due_review:
                chosen = due_review
                queue_source = "mercy_review"
            else:
                # Check soon-due learning cards within 15 mins
                soon_learn = conn.execute(
                    f"""
                    {base_select}
                    WHERE ({where_sql}) AND w.id != ?
                      AND COALESCE(m.state, 0) IN (1, 3)
                    ORDER BY m.due ASC
                    LIMIT 1
                    """,
                    (exclude_id,),
                ).fetchone()
                if soon_learn:
                    chosen = soon_learn
                    queue_source = "relearning"
                else:
                    # Gentle warmup new card even in mercy mode if nothing due, clearly labeled
                    chosen = conn.execute(
                        f"""
                        {base_select}
                        WHERE ({where_sql}) AND w.id != ?
                          AND COALESCE(m.state, 0) = 0
                        ORDER BY w.freq_score DESC, w.id ASC
                        LIMIT 1
                        """,
                        (exclude_id,),
                    ).fetchone()
                    queue_source = "mercy_light_new"
        else:
            # Flow or Balanced mode: interleave 1 new card every ~2 due reviews (or whenever no due review)
            can_introduce_new = today_first_learns < (daily_new_limit * (2 if energy_mode == "flow" else 1))
            prefer_new_now = (not due_review) or (can_introduce_new and (step_count % 3 == 1))

            if prefer_new_now:
                # Topological Root Resonance: 40% chance to chain a new word from the SAME root family just learned!
                if last_root and not last_root.startswith("音义簇") and random.random() < 0.45:
                    chosen = conn.execute(
                        f"""
                        {base_select}
                        WHERE ({where_sql}) AND w.id != ?
                          AND COALESCE(m.state, 0) = 0
                          AND w.primary_root = ?
                        ORDER BY w.freq_score DESC
                        LIMIT 1
                        """,
                        (exclude_id, last_root),
                    ).fetchone()
                    if chosen:
                        queue_source = "root_resonance"

                if not chosen:
                    chosen = conn.execute(
                        f"""
                        {base_select}
                        WHERE ({where_sql}) AND w.id != ?
                          AND COALESCE(m.state, 0) = 0
                        ORDER BY w.freq_score DESC, w.id ASC
                        LIMIT 1
                        """,
                        (exclude_id,),
                    ).fetchone()
                    if chosen:
                        queue_source = "new"

            if not chosen and due_review:
                chosen = due_review
                queue_source = "review"

    # 3. Fallback: learning cards due within next 20 mins, or extra ahead-of-time practice
    if not chosen:
        chosen = conn.execute(
            f"""
            {base_select}
            WHERE ({where_sql}) AND w.id != ?
              AND COALESCE(m.state, 0) IN (1, 3)
            ORDER BY m.due ASC
            LIMIT 1
            """,
            (exclude_id,),
        ).fetchone()
        if chosen:
            queue_source = "relearning"

    if not chosen:
        chosen = conn.execute(
            f"""
            {base_select}
            WHERE ({where_sql}) AND w.id != ?
            ORDER BY COALESCE(m.state, 0) ASC, COALESCE(m.due, 0) ASC, w.freq_score DESC
            LIMIT 1
            """,
            (exclude_id,),
        ).fetchone()
        queue_source = "ahead_practice"

    if not chosen:
        return {"empty": True, "deck": deck}

    # Trigger a Lightning Blitz micro-challenge every 6th step in Flow mode (or 8th in Balanced) to fight boredom!
    blitz_period = 6 if energy_mode == "flow" else (8 if energy_mode == "balanced" else 999)
    include_quiz = (step_count > 0 and step_count % blitz_period == 0)

    card_payload = serialize_word_card(conn, chosen, energy_mode=energy_mode, now_ts=now_ts, include_quiz=include_quiz)
    card_payload["queue_source"] = queue_source
    card_payload["is_blitz"] = include_quiz and len(card_payload["quiz_options"]) == 4
    return {"empty": False, "card": card_payload}


def api_submit_review(conn: sqlite3.Connection, body: Dict[str, Any]) -> Dict[str, Any]:
    word_id = int(body["word_id"])
    rating = int(body["rating"])
    response_ms = int(body.get("response_ms", 3000))
    energy_mode = str(body.get("energy_mode", "balanced"))
    combo = int(body.get("combo", 0))
    now_ts = time.time()

    existing = conn.execute(
        "SELECT * FROM memory_state WHERE word_id = ?",
        (word_id,),
    ).fetchone()

    if existing:
        cur_card = CardMemoryState(
            state=int(existing["state"]),
            stability=float(existing["stability"]),
            difficulty=float(existing["difficulty"]),
            reps=int(existing["reps"]),
            lapses=int(existing["lapses"]),
            last_review=float(existing["last_review"]),
            due=float(existing["due"]),
        )
        starred = int(existing["starred"])
    else:
        cur_card = CardMemoryState()
        starred = 0

    updated, meta = FSRS_ENGINE.step(
        cur_card,
        rating=rating,
        now_ts=now_ts,
        energy_mode=energy_mode,
        response_ms=response_ms,
    )

    conn.execute(
        """
        INSERT INTO memory_state (word_id, state, stability, difficulty, reps, lapses, last_review, due, starred)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(word_id) DO UPDATE SET
            state=excluded.state,
            stability=excluded.stability,
            difficulty=excluded.difficulty,
            reps=excluded.reps,
            lapses=excluded.lapses,
            last_review=excluded.last_review,
            due=excluded.due
        """,
        (
            word_id,
            updated.state,
            updated.stability,
            updated.difficulty,
            updated.reps,
            updated.lapses,
            updated.last_review,
            updated.due,
            starred,
        ),
    )

    conn.execute(
        """
        INSERT INTO review_logs (word_id, rating, response_ms, energy_mode, combo, reviewed_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (word_id, rating, response_ms, energy_mode, combo, now_ts),
    )
    conn.commit()

    # Adaptive Cognitive Fatigue / Flow State Detection over last 10 cards in past 15 mins
    recent = conn.execute(
        """
        SELECT rating, response_ms
        FROM review_logs
        WHERE reviewed_at >= ?
        ORDER BY id DESC
        LIMIT 10
        """,
        (now_ts - 900,),
    ).fetchall()

    suggest_mode = None
    if len(recent) >= 8:
        fails = sum(1 for r in recent if r["rating"] == 1)
        avg_ms = sum(min(r["response_ms"], 15000) for r in recent) / len(recent)
        if energy_mode != "mercy" and (fails >= 4 or (fails >= 3 and avg_ms > 8500)):
            suggest_mode = "mercy"
        elif energy_mode == "balanced" and fails == 0 and avg_ms < 2600:
            suggest_mode = "flow"

    return {
        "ok": True,
        "updated": {
            "state": updated.state,
            "stability": updated.stability,
            "difficulty": updated.difficulty,
            "due_human": meta["due_human"],
            "stability_delta": meta["stability_delta"],
            "speed_boost": meta["speed_boost"],
        },
        "suggest_mode": suggest_mode,
    }


def api_smooth_backlog(conn: sqlite3.Connection, body: Dict[str, Any]) -> Dict[str, Any]:
    """Humanized backlog smoother: gently spread excess overdue reviews across the next 5 days."""
    keep_today = int(body.get("keep_today", 20))
    now_ts = time.time()
    overdue_rows = conn.execute(
        """
        SELECT word_id, stability
        FROM memory_state
        WHERE state = 2 AND due <= ?
        ORDER BY stability ASC, due ASC
        """,
        (now_ts,),
    ).fetchall()

    if len(overdue_rows) <= keep_today:
        return {"ok": True, "smoothed": 0, "message": "当前待复习量处于轻松舒适区间，无需分摊。"}

    to_defer = overdue_rows[keep_today:]
    for idx, r in enumerate(to_defer):
        # Spread across 1 to 5 days smoothly; more stable words get deferred further
        day_offset = 1.0 + (idx % 5) + random.uniform(0.05, 0.75)
        new_due = now_ts + day_offset * 86400.0
        conn.execute("UPDATE memory_state SET due = ? WHERE word_id = ?", (new_due, r["word_id"]))

    conn.commit()
    return {
        "ok": True,
        "smoothed": len(to_defer),
        "remaining_today": keep_today,
        "message": f"已将 {len(to_defer)} 个积压词按稳定度平滑分摊至未来 5 天，今日仅保留最关键的 {keep_today} 词。",
    }


def api_explore(conn: sqlite3.Connection, params: Dict[str, List[str]]) -> Dict[str, Any]:
    q = (params.get("q", [""])[0] or "").strip()
    schema = (params.get("schema", [""])[0] or "").strip().upper()
    root = (params.get("root", [""])[0] or "").strip()
    deck = (params.get("deck", ["ALL"])[0] or "ALL").upper()
    limit = min(80, int(params.get("limit", ["40"])[0] or 40))

    clauses = [deck_where_clause(deck)]
    args: List[Any] = []

    if schema:
        clauses.append("w.schema_code = ?")
        args.append(schema)
    if root:
        clauses.append("w.primary_root = ?")
        args.append(root)
    if q:
        clauses.append("(w.word_lower LIKE ? OR w.cn_summary LIKE ? OR w.primary_root LIKE ? OR w.logic_formula LIKE ?)")
        like_q = f"%{q.lower()}%"
        args.extend([like_q, like_q, like_q, like_q])

    where_full = " AND ".join(f"({c})" for c in clauses)
    rows = conn.execute(
        f"""
        SELECT w.id, w.word, w.usphone, w.tags, w.cn_summary, w.schema_code, w.schema_name,
               w.schema_symbol, w.logic_formula, w.primary_root,
               COALESCE(m.state, 0) AS state, COALESCE(m.stability, 0) AS stability, COALESCE(m.starred, 0) AS starred
        FROM words w
        LEFT JOIN memory_state m ON w.id = m.word_id
        WHERE {where_full}
        ORDER BY w.freq_score DESC, w.id ASC
        LIMIT ?
        """,
        (*args, limit),
    ).fetchall()

    return {"items": [dict(r) for r in rows]}


def api_word_detail(conn: sqlite3.Connection, word_id: int) -> Dict[str, Any]:
    row = conn.execute(
        """
        SELECT w.*, m.state, m.stability, m.difficulty, m.reps, m.lapses, m.last_review, m.due, m.starred
        FROM words w
        LEFT JOIN memory_state m ON w.id = m.word_id
        WHERE w.id = ?
        """,
        (word_id,),
    ).fetchone()
    if not row:
        return {"error": "Not found"}
    return {"card": serialize_word_card(conn, row, energy_mode="balanced", now_ts=time.time(), include_quiz=False)}


class VocabRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        # Clean quiet logs
        pass

    def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw) if raw else {}

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        params = urllib.parse.parse_qs(parsed.query)

        if path.startswith("/api/"):
            conn = get_db()
            try:
                if path == "/api/dashboard":
                    self._send_json(api_dashboard(conn, params))
                elif path == "/api/session/next":
                    self._send_json(api_next_card(conn, params))
                elif path == "/api/explore":
                    self._send_json(api_explore(conn, params))
                elif path.startswith("/api/word/"):
                    wid = int(path.rsplit("/", 1)[-1])
                    self._send_json(api_word_detail(conn, wid))
                else:
                    self._send_json({"error": "Unknown endpoint"}, status=404)
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            finally:
                conn.close()
            return

        # Serve static frontend assets from WEB_DIR
        rel = "index.html" if path in ("", "/") else path.lstrip("/")
        target = (WEB_DIR / rel).resolve()
        if not str(target).startswith(str(WEB_DIR.resolve())) or not target.is_file():
            self.send_error(404, "File Not Found")
            return

        ctype, _ = mimetypes.guess_type(str(target))
        if target.suffix == ".js":
            ctype = "application/javascript; charset=utf-8"
        elif target.suffix == ".css":
            ctype = "text/css; charset=utf-8"
        elif target.suffix == ".html":
            ctype = "text/html; charset=utf-8"

        content = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(content)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_json_body()

        conn = get_db()
        try:
            if path == "/api/review":
                self._send_json(api_submit_review(conn, body))
            elif path == "/api/settings":
                for k, v in body.items():
                    conn.execute(
                        "INSERT INTO user_settings (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                        (str(k), str(v)),
                    )
                conn.commit()
                self._send_json({"ok": True, "settings": get_settings(conn)})
            elif path == "/api/word/note":
                wid = int(body["word_id"])
                note = str(body.get("note", "")).strip()
                conn.execute("UPDATE words SET custom_note = ? WHERE id = ?", (note, wid))
                conn.commit()
                self._send_json({"ok": True, "note": note})
            elif path == "/api/word/star":
                wid = int(body["word_id"])
                starred = 1 if body.get("starred") else 0
                conn.execute(
                    """
                    INSERT INTO memory_state (word_id, starred) VALUES (?, ?)
                    ON CONFLICT(word_id) DO UPDATE SET starred=excluded.starred
                    """,
                    (wid, starred),
                )
                conn.commit()
                self._send_json({"ok": True, "starred": bool(starred)})
            elif path == "/api/mercy/smooth":
                self._send_json(api_smooth_backlog(conn, body))
            else:
                self._send_json({"error": "Unknown POST endpoint"}, status=404)
        except Exception as e:
            self._send_json({"error": str(e)}, status=500)
        finally:
            conn.close()


def main():
    parser = argparse.ArgumentParser(description="Abstract Vocab Studio Local Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    ensure_local_db()
    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}. Please run scripts/build_db.py first.")
        sys.exit(1)

    server = ThreadingHTTPServer((args.host, args.port), VocabRequestHandler)
    print(f"✦ Abstract Vocab Studio running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
        server.server_close()


if __name__ == "__main__":
    main()
