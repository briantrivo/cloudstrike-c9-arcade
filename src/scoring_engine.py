"""Deterministic scoring, combo multiplier, reaction stats & anti-cheat validator for CloudStrike Arcade."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

ROUND_DURATION_SECONDS = 45

TARGET_POINTS: dict[str, int] = {
    "sky_core": 100,
    "precision_ring": 200,
    "overdrive_orb": 300,
    "glitch_drone": -150,
}

DIFFICULTIES: dict[str, dict[str, Any]] = {
    "casual": {"label": "Casual Fan", "spawn_ms": 900, "target_speed": 0.75, "score_mult": 1.0},
    "pro": {"label": "Pro Reflex", "spawn_ms": 620, "target_speed": 1.15, "score_mult": 1.25},
    "overdrive": {"label": "Overdrive Kiosk", "spawn_ms": 440, "target_speed": 1.5, "score_mult": 1.5},
}


def combo_multiplier(streak: int) -> int:
    """Return multiplier 1x (0-4), 2x (5-11), 3x (12-19), 4x (20+)."""
    s = max(0, int(streak))
    if s >= 20:
        return 4
    if s >= 12:
        return 3
    if s >= 5:
        return 2
    return 1


def booth_rank(score: int, accuracy_pct: float) -> dict[str, str]:
    """Assign Cloud9 event booth rank badge based on final score and accuracy."""
    if score >= 14000 and accuracy_pct >= 80.0:
        return {"rank": "STRATOSPHERE LEGEND", "tier": "S+", "prize_note": "Top Booth Speedrunner Badge"}
    if score >= 8500 and accuracy_pct >= 70.0:
        return {"rank": "CLOUD9 SKY ACE", "tier": "S", "prize_note": "Booth Finalist Tier"}
    if score >= 4000:
        return {"rank": "BLUE THUNDER", "tier": "A", "prize_note": "Sharp Reflexes Badge"}
    return {"rank": "CLOUD ROOKIE", "tier": "B", "prize_note": "Keep Practicing at the Kiosk!"}


@dataclass(frozen=True)
class SessionSummary:
    """Evaluated end-of-round booth metrics."""

    difficulty: str
    score: int
    hits: int
    misses: int
    glitches_hit: int
    max_streak: int
    accuracy_pct: float
    avg_reaction_ms: int
    rank: str
    tier: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "difficulty": self.difficulty,
            "score": self.score,
            "hits": self.hits,
            "misses": self.misses,
            "glitches_hit": self.glitches_hit,
            "max_streak": self.max_streak,
            "accuracy_pct": self.accuracy_pct,
            "avg_reaction_ms": self.avg_reaction_ms,
            "rank": self.rank,
            "tier": self.tier,
        }


def evaluate_event_stream(
    events: list[dict[str, Any]],
    difficulty: str = "pro",
) -> SessionSummary:
    """Simulate and validate a full 45-second booth run from raw click/spawn telemetry."""
    diff_key = str(difficulty or "pro").strip().lower()
    if diff_key not in DIFFICULTIES:
        raise ValueError(f"Unsupported difficulty '{difficulty}'. Allowed: {', '.join(DIFFICULTIES.keys())}")
    diff_mult = float(DIFFICULTIES[diff_key]["score_mult"])

    score = 0
    streak = 0
    max_streak = 0
    hits = 0
    misses = 0
    glitches_hit = 0
    reactions: list[int] = []

    for idx, ev in enumerate(events):
        if not isinstance(ev, dict):
            raise ValueError(f"Event #{idx} must be a dict.")
        kind = str(ev.get("kind") or "").strip().lower()
        t_sec = float(ev.get("time_sec", 0.0))
        if t_sec < 0.0 or t_sec > float(ROUND_DURATION_SECONDS + 2):
            raise ValueError(f"Event #{idx} timestamp {t_sec}s outside {ROUND_DURATION_SECONDS}s round window.")

        if kind == "miss":
            misses += 1
            streak = 0
            continue

        if kind not in TARGET_POINTS:
            raise ValueError(f"Unknown target kind '{kind}'.")

        base = TARGET_POINTS[kind]
        if kind == "glitch_drone":
            glitches_hit += 1
            streak = 0
            score = max(0, score + base)
        else:
            hits += 1
            streak += 1
            max_streak = max(max_streak, streak)
            mult = combo_multiplier(streak)
            score += int(round(base * mult * diff_mult))
            react_ms = int(ev.get("reaction_ms", 420))
            if react_ms < 60 or react_ms > 5000:
                raise ValueError(f"Suspicious reaction_ms={react_ms} (allowed 60..5000 ms).")
            reactions.append(react_ms)

    attempts = max(1, hits + misses + glitches_hit)
    acc = round((hits / attempts) * 100.0, 1)
    avg_react = int(round(sum(reactions) / len(reactions))) if reactions else 0
    rank_info = booth_rank(score, acc)
    return SessionSummary(
        difficulty=diff_key,
        score=score,
        hits=hits,
        misses=misses,
        glitches_hit=glitches_hit,
        max_streak=max_streak,
        accuracy_pct=acc,
        avg_reaction_ms=avg_react,
        rank=rank_info["rank"],
        tier=rank_info["tier"],
    )
