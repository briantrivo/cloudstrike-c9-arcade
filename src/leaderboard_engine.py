"""Booth kiosk leaderboard store with tag sanitization and anti-cheat score sanity checks."""

from __future__ import annotations

import json
import re
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .scoring_engine import DIFFICULTIES, booth_rank

DEFAULT_SEEDS: list[dict[str, Any]] = [
    {"tag": "C9_BLABER", "score": 15400, "accuracy_pct": 88.5, "avg_reaction_ms": 238, "difficulty": "overdrive", "rank": "STRATOSPHERE LEGEND"},
    {"tag": "C9_OXY", "score": 14650, "accuracy_pct": 86.0, "avg_reaction_ms": 225, "difficulty": "pro", "rank": "STRATOSPHERE LEGEND"},
    {"tag": "JETBRAINS", "score": 11200, "accuracy_pct": 81.2, "avg_reaction_ms": 274, "difficulty": "pro", "rank": "CLOUD9 SKY ACE"},
    {"tag": "GDC_VISITOR", "score": 7400, "accuracy_pct": 74.0, "avg_reaction_ms": 318, "difficulty": "casual", "rank": "BLUE THUNDER"},
]


def sanitize_player_tag(raw_tag: str) -> str:
    """Clean player booth handle to 2..14 uppercase alphanumeric/underscore chars."""
    cleaned = re.sub(r"[^A-Za-z0-9_]", "", str(raw_tag or "").strip().upper())
    if len(cleaned) < 2 or len(cleaned) > 14:
        raise ValueError("Player tag must be 2–14 alphanumeric/underscore characters (e.g. C9_BRIAN).")
    return cleaned


class BoothLeaderboard:
    """Thread-safe JSON-backed event booth leaderboard."""

    def __init__(self, store_path: Path | None = None) -> None:
        self._lock = threading.Lock()
        self._path = store_path
        if self._path and self._path.exists():
            try:
                loaded = json.loads(self._path.read_text(encoding="utf-8"))
                self._entries: list[dict[str, Any]] = list(loaded) if isinstance(loaded, list) else list(DEFAULT_SEEDS)
            except Exception:
                self._entries = list(DEFAULT_SEEDS)
        else:
            self._entries = list(DEFAULT_SEEDS)
            self._persist()

    def _persist(self) -> None:
        if not self._path:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self._entries, indent=2), encoding="utf-8")

    def top(self, limit: int = 10) -> list[dict[str, Any]]:
        with self._lock:
            ordered = sorted(
                self._entries,
                key=lambda x: (int(x["score"]), float(x["accuracy_pct"])),
                reverse=True,
            )
            return ordered[: max(1, min(limit, 50))]

    def submit_score(
        self,
        tag: str,
        score: int,
        accuracy_pct: float,
        avg_reaction_ms: int,
        difficulty: str = "pro",
    ) -> dict[str, Any]:
        clean_tag = sanitize_player_tag(tag)
        diff = str(difficulty or "pro").strip().lower()
        if diff not in DIFFICULTIES:
            raise ValueError(f"Unsupported difficulty '{difficulty}'.")
        sc = int(score)
        acc = round(float(accuracy_pct), 1)
        react = int(avg_reaction_ms)
        if sc < 0 or sc > 95000:
            raise ValueError("Score out of realistic 45-second booth run range (0..95000).")
        if acc < 0.0 or acc > 100.0:
            raise ValueError("Accuracy percentage must be 0..100.")
        if react < 0 or react > 5000:
            raise ValueError("Reaction ms must be 0..5000.")

        rank_info = booth_rank(sc, acc)
        entry = {
            "tag": clean_tag,
            "score": sc,
            "accuracy_pct": acc,
            "avg_reaction_ms": react,
            "difficulty": diff,
            "rank": rank_info["rank"],
            "recorded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        with self._lock:
            self._entries.append(entry)
            self._persist()
        return {"entry": entry, "standings": self.top(10)}
