"""
FSRS v4.5 (Free Spaced Repetition Scheduler) + Humanized Elastic Memory Curve Engine.
Designed for low-friction retention, anti-backlog mercy smoothing, and flow-state pacing.
"""

from __future__ import annotations
import math
import time
from dataclasses import dataclass
from typing import Dict, Any, Tuple

# Default FSRS-4.5 empirically optimized weights (17 parameters)
DEFAULT_W = [
    0.4872, 1.4003, 3.7145, 13.8206,  # w0..w3: initial stability for Again, Hard, Good, Easy
    5.1618, 1.2298, 0.8975, 0.031,    # w4..w7: initial difficulty & mean reversion
    1.6474, 0.1367, 1.0461,           # w8..w10: recall stability growth
    2.1072, 0.0793, 0.3246, 1.587,    # w11..w14: forget stability recovery
    0.2272, 2.8755                    # w15..w16: hard penalty & easy bonus
]

DECAY = -0.5
FACTOR = 19.0 / 81.0  # Ensures R(S, S) = 0.90


def clamp(val: float, low: float, high: float) -> float:
    return max(low, min(high, val))


def retrievability(elapsed_days: float, stability: float) -> float:
    """Calculate current recall probability R in [0, 1]."""
    if stability <= 0:
        return 0.0
    if elapsed_days <= 0:
        return 1.0
    return math.pow(1.0 + FACTOR * (elapsed_days / stability), DECAY)


def next_interval(stability: float, request_retention: float = 0.90, max_ivl: int = 3650) -> float:
    """Calculate optimal next review interval in days for target retention."""
    if stability <= 0:
        return 0.0
    ivl = (stability / FACTOR) * (math.pow(request_retention, 1.0 / DECAY) - 1.0)
    return clamp(ivl, 0.01, float(max_ivl))


@dataclass
class CardMemoryState:
    state: int = 0          # 0=New, 1=Learning, 2=Review, 3=Relearning
    stability: float = 0.0  # S (in days)
    difficulty: float = 5.0 # D in [1, 10]
    reps: int = 0
    lapses: int = 0
    last_review: float = 0.0  # Unix timestamp (seconds)
    due: float = 0.0          # Unix timestamp (seconds)


class HumanizedFSRS:
    """
    FSRS scheduler augmented with:
    - Energy mode adaptation (flow / balanced / mercy)
    - Fast-response recognition & gentle anti-frustration floors
    - Preview of all 4 rating intervals for UI transparency
    """

    def __init__(self, weights=None):
        self.w = weights or DEFAULT_W

    def _init_difficulty(self, rating: int) -> float:
        # rating in {1, 2, 3, 4}
        d = self.w[4] - self.w[5] * (rating - 3)
        return clamp(d, 1.0, 10.0)

    def _init_stability(self, rating: int) -> float:
        return max(0.1, self.w[rating - 1])

    def _next_difficulty(self, d: float, rating: int) -> float:
        next_d = d - self.w[6] * (rating - 3)
        # Mean reversion toward w[4] (Easy initial difficulty) so cards don't get stuck in "ease hell"
        reverted = self.w[7] * self._init_difficulty(3) + (1.0 - self.w[7]) * next_d
        return clamp(reverted, 1.0, 10.0)

    def _next_recall_stability(self, d: float, s: float, r: float, rating: int) -> float:
        hard_penalty = self.w[15] if rating == 2 else 1.0
        easy_bonus = self.w[16] if rating == 4 else 1.0
        growth = (
            math.exp(self.w[8])
            * (11.0 - d)
            * math.pow(max(s, 0.1), -self.w[9])
            * (math.exp((1.0 - r) * self.w[10]) - 1.0)
            * hard_penalty
            * easy_bonus
        )
        return clamp(s * (1.0 + growth), 0.1, 3650.0)

    def _next_forget_stability(self, d: float, s: float, r: float) -> float:
        new_s = (
            self.w[11]
            * math.pow(d, -self.w[12])
            * (math.pow(max(s, 0.1) + 1.0, self.w[13]) - 1.0)
            * math.exp((1.0 - r) * self.w[14])
        )
        # Humanized mercy floor: never completely wipe hard-earned long-term stability to zero
        return clamp(new_s, 0.2, max(0.5, s * 0.65))

    def step(
        self,
        card: CardMemoryState,
        rating: int,
        now_ts: float | None = None,
        energy_mode: str = "balanced",
        response_ms: int = 3000,
    ) -> Tuple[CardMemoryState, Dict[str, Any]]:
        """
        Compute next memory state after user rates card:
        rating: 1=Again (断片), 2=Hard (模糊), 3=Good (锚定), 4=Easy (秒杀)
        energy_mode: 'flow' | 'balanced' | 'mercy'
        """
        now = now_ts if now_ts is not None else time.time()
        rating = int(clamp(rating, 1, 4))

        # Target retention adapts to energy mode:
        # Mercy mode lowers strictness slightly (0.87) so intervals expand gently and pressure drops
        target_retention = {
            "flow": 0.90,
            "balanced": 0.90,
            "mercy": 0.86,
        }.get(energy_mode, 0.90)

        elapsed_days = 0.0
        if card.last_review > 0:
            elapsed_days = max(0.0, (now - card.last_review) / 86400.0)

        prev_r = 1.0 if card.state == 0 else retrievability(elapsed_days, max(card.stability, 0.1))

        # Subtle speed bonus: effortless <1.6s Good recall gets a 6% stability boost
        speed_boost = 1.06 if (rating >= 3 and 250 < response_ms < 1600) else 1.0

        if card.state == 0:
            # First encounter
            new_d = self._init_difficulty(rating)
            new_s = self._init_stability(rating) * speed_boost
            new_lapses = card.lapses + (1 if rating == 1 else 0)
            new_reps = card.reps + 1

            if rating == 1:
                new_state = 1  # Learning (re-show in ~2 min within session)
                due_seconds = 120
            elif rating == 2:
                new_state = 1  # Learning (~10 min)
                due_seconds = 600
            elif rating == 3:
                new_state = 2  # Graduated to Review (~1-3 days)
                ivl_days = max(1.0, round(next_interval(new_s, target_retention), 1))
                due_seconds = int(ivl_days * 86400)
            else:
                new_state = 2  # Easy fast-track (~5-10 days)
                ivl_days = max(4.0, round(next_interval(new_s, target_retention), 1))
                due_seconds = int(ivl_days * 86400)

        elif card.state in (1, 3):
            # Short-term learning / relearning step
            new_d = self._next_difficulty(card.difficulty, rating)
            new_reps = card.reps + 1
            new_lapses = card.lapses

            if rating == 1:
                # Mercy mode reduces frustration penalty on difficulty
                if energy_mode == "mercy":
                    new_d = clamp(card.difficulty + 0.25, 1.0, 10.0)
                new_s = max(0.2, card.stability * 0.75)
                new_state = card.state
                due_seconds = 90
            elif rating == 2:
                new_s = max(0.4, card.stability * 1.1)
                new_state = card.state
                due_seconds = 480
            elif rating == 3:
                new_s = max(1.2, self._next_recall_stability(new_d, max(card.stability, 0.5), min(prev_r, 0.92), 3)) * speed_boost
                new_state = 2
                ivl_days = max(1.0, next_interval(new_s, target_retention))
                due_seconds = int(ivl_days * 86400)
            else:
                new_s = max(3.5, self._next_recall_stability(new_d, max(card.stability, 1.0), min(prev_r, 0.90), 4)) * speed_boost
                new_state = 2
                ivl_days = max(3.5, next_interval(new_s, target_retention))
                due_seconds = int(ivl_days * 86400)

        else:
            # Long-term Review state (state == 2)
            new_reps = card.reps + 1
            if rating == 1:
                new_lapses = card.lapses + 1
                new_d = self._next_difficulty(card.difficulty, 1)
                if energy_mode == "mercy":
                    new_d = clamp((card.difficulty + new_d) / 2.0, 1.0, 10.0)
                new_s = self._next_forget_stability(new_d, card.stability, prev_r)
                new_state = 3  # Relearning
                due_seconds = 120
            else:
                new_lapses = card.lapses
                new_d = self._next_difficulty(card.difficulty, rating)
                new_s = self._next_recall_stability(new_d, card.stability, prev_r, rating) * speed_boost
                new_state = 2
                ivl_days = max(1.0, next_interval(new_s, target_retention))
                # Ensure monotonic logical progression
                if rating == 2:
                    ivl_days = max(1.0, min(ivl_days, max(1.2, elapsed_days * 1.25)))
                elif rating == 4:
                    ivl_days = max(ivl_days, elapsed_days * 1.8 + 2.0)
                due_seconds = int(ivl_days * 86400)

        updated = CardMemoryState(
            state=new_state,
            stability=round(new_s, 3),
            difficulty=round(new_d, 3),
            reps=new_reps,
            lapses=new_lapses,
            last_review=now,
            due=now + due_seconds,
        )

        meta = {
            "prev_retrievability": round(prev_r, 3),
            "due_seconds": due_seconds,
            "due_human": format_interval(due_seconds),
            "stability_delta": round(updated.stability - card.stability, 2),
            "speed_boost": speed_boost > 1.0,
        }
        return updated, meta

    def preview_intervals(self, card: CardMemoryState, now_ts: float | None = None, energy_mode: str = "balanced") -> Dict[int, str]:
        now = now_ts if now_ts is not None else time.time()
        out = {}
        for r in (1, 2, 3, 4):
            _, meta = self.step(card, r, now_ts=now, energy_mode=energy_mode)
            out[r] = meta["due_human"]
        return out


def format_interval(seconds: int) -> str:
    if seconds < 3600:
        mins = max(1, round(seconds / 60))
        return f"{mins} 分钟"
    if seconds < 86400:
        hrs = round(seconds / 3600, 1)
        return f"{hrs:g} 小时"
    days = seconds / 86400.0
    if days < 30:
        return f"{round(days, 1):g} 天"
    if days < 365:
        return f"{round(days / 30.0, 1):g} 个月"
    return f"{round(days / 365.0, 1):g} 年"
