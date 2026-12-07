"""Comprehensive unittest suite for CloudStrike Arcade (Cloud9 x JetBrains Cat 3)."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.leaderboard_engine import BoothLeaderboard, sanitize_player_tag  # noqa: E402
from src.scoring_engine import (  # noqa: E402
    ROUND_DURATION_SECONDS,
    booth_rank,
    combo_multiplier,
    evaluate_event_stream,
)
from src.server import CloudStrikeHandler, create_server  # noqa: E402


class TestCloudStrikeArcade(unittest.TestCase):
    def test_01_combo_multiplier_tiers(self):
        self.assertEqual(combo_multiplier(0), 1)
        self.assertEqual(combo_multiplier(4), 1)
        self.assertEqual(combo_multiplier(5), 2)
        self.assertEqual(combo_multiplier(11), 2)
        self.assertEqual(combo_multiplier(12), 3)
        self.assertEqual(combo_multiplier(20), 4)

    def test_02_booth_rank_tiers(self):
        self.assertEqual(booth_rank(15000, 85.0)["rank"], "STRATOSPHERE LEGEND")
        self.assertEqual(booth_rank(9000, 75.0)["rank"], "CLOUD9 SKY ACE")
        self.assertEqual(booth_rank(4500, 60.0)["rank"], "BLUE THUNDER")
        self.assertEqual(booth_rank(1200, 50.0)["rank"], "CLOUD ROOKIE")

    def test_03_event_stream_accumulates_combo_and_overdrive_bonus(self):
        events = [
            {"kind": "sky_core", "time_sec": 1.0, "reaction_ms": 300},
            {"kind": "sky_core", "time_sec": 2.0, "reaction_ms": 280},
            {"kind": "sky_core", "time_sec": 3.0, "reaction_ms": 260},
            {"kind": "sky_core", "time_sec": 4.0, "reaction_ms": 250},
            {"kind": "overdrive_orb", "time_sec": 5.0, "reaction_ms": 240},  # streak 5 -> 2x
        ]
        res = evaluate_event_stream(events, difficulty="casual")
        # 4 * 100 * 1 + 300 * 2 = 1000
        self.assertEqual(res.score, 1000)
        self.assertEqual(res.max_streak, 5)
        self.assertEqual(res.accuracy_pct, 100.0)
        self.assertEqual(res.avg_reaction_ms, 266)

    def test_04_glitch_drone_applies_penalty_and_resets_streak(self):
        events = [
            {"kind": "precision_ring", "time_sec": 1.0, "reaction_ms": 220},
            {"kind": "glitch_drone", "time_sec": 2.0},
            {"kind": "sky_core", "time_sec": 3.0, "reaction_ms": 310},
        ]
        res = evaluate_event_stream(events, difficulty="casual")
        # 200 - 150 + 100 = 150
        self.assertEqual(res.score, 150)
        self.assertEqual(res.glitches_hit, 1)
        self.assertEqual(res.hits, 2)

    def test_05_miss_resets_streak_without_crashing(self):
        events = [
            {"kind": "sky_core", "time_sec": 1.0, "reaction_ms": 300},
            {"kind": "miss", "time_sec": 1.5},
            {"kind": "sky_core", "time_sec": 2.0, "reaction_ms": 300},
        ]
        res = evaluate_event_stream(events, difficulty="pro")
        self.assertEqual(res.misses, 1)
        self.assertEqual(res.max_streak, 1)
        self.assertEqual(res.accuracy_pct, 66.7)

    def test_06_rejects_bad_difficulty_and_out_of_window_timestamp(self):
        with self.assertRaises(ValueError):
            evaluate_event_stream([], difficulty="nightmare")
        with self.assertRaises(ValueError):
            evaluate_event_stream([{"kind": "sky_core", "time_sec": ROUND_DURATION_SECONDS + 10}])

    def test_07_rejects_suspicious_reaction_time_bounds(self):
        with self.assertRaises(ValueError):
            evaluate_event_stream([{"kind": "sky_core", "time_sec": 1.0, "reaction_ms": 15}])

    def test_08_sanitize_player_tag_rules(self):
        self.assertEqual(sanitize_player_tag(" c9-brian! "), "C9BRIAN")
        self.assertEqual(sanitize_player_tag("oxy_val"), "OXY_VAL")
        with self.assertRaises(ValueError):
            sanitize_player_tag("a")
        with self.assertRaises(ValueError):
            sanitize_player_tag("TOOLONGPLAYERTAG12345")

    def test_09_leaderboard_persists_and_sorts_top_entries(self):
        with tempfile.TemporaryDirectory() as td:
            lb_file = Path(td) / "lb.json"
            lb = BoothLeaderboard(lb_file)
            lb.submit_score("BRIAN_9", 16200, 91.0, 210, "overdrive")
            top = lb.top(5)
            self.assertEqual(top[0]["tag"], "BRIAN_9")
            self.assertEqual(top[0]["rank"], "STRATOSPHERE LEGEND")
            lb2 = BoothLeaderboard(lb_file)
            self.assertEqual(lb2.top(1)[0]["tag"], "BRIAN_9")

    def test_10_leaderboard_rejects_impossible_score(self):
        lb = BoothLeaderboard(None)
        with self.assertRaises(ValueError):
            lb.submit_score("CHEAT", 999999, 100.0, 200, "pro")

    def test_11_pro_and_overdrive_difficulty_multipliers(self):
        evs = [{"kind": "precision_ring", "time_sec": 1.0, "reaction_ms": 200}]
        pro_res = evaluate_event_stream(evs, difficulty="pro")
        od_res = evaluate_event_stream(evs, difficulty="overdrive")
        self.assertEqual(pro_res.score, 250)
        self.assertEqual(od_res.score, 300)

    def test_12_score_cannot_drop_below_zero(self):
        evs = [{"kind": "glitch_drone", "time_sec": 1.0}, {"kind": "glitch_drone", "time_sec": 2.0}]
        res = evaluate_event_stream(evs, difficulty="pro")
        self.assertEqual(res.score, 0)

    def test_13_empty_events_safe_zero_summary(self):
        res = evaluate_event_stream([], difficulty="pro")
        self.assertEqual(res.score, 0)
        self.assertEqual(res.avg_reaction_ms, 0)
        self.assertEqual(res.rank, "CLOUD ROOKIE")

    def test_14_http_server_endpoints_end_to_end(self):
        with tempfile.TemporaryDirectory() as td:
            CloudStrikeHandler.leaderboard = BoothLeaderboard(Path(td) / "api_lb.json")
            srv = create_server("127.0.0.1", 0)
            port = srv.server_address[1]
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            try:
                opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                base = f"http://127.0.0.1:{port}"
                with opener.open(f"{base}/api/health", timeout=5) as r:
                    self.assertEqual(json.loads(r.read().decode())["status"], "ok")

                with opener.open(f"{base}/api/leaderboard", timeout=5) as r:
                    self.assertGreaterEqual(len(json.loads(r.read().decode())["standings"]), 4)

                req_eval = urllib.request.Request(
                    f"{base}/api/score/evaluate",
                    data=json.dumps({"difficulty": "pro", "events": [{"kind": "overdrive_orb", "time_sec": 1.2, "reaction_ms": 210}]}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with opener.open(req_eval, timeout=5) as r:
                    self.assertEqual(json.loads(r.read().decode())["score"], 375)

                req_sub = urllib.request.Request(
                    f"{base}/api/score/submit",
                    data=json.dumps({"tag": "OHANA_PRO", "score": 16800, "accuracy_pct": 92.0, "avg_reaction_ms": 205, "difficulty": "overdrive"}).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with opener.open(req_sub, timeout=5) as r:
                    self.assertEqual(json.loads(r.read().decode())["standings"][0]["tag"], "OHANA_PRO")
            finally:
                srv.shutdown()
                srv.server_close()

    def test_15_http_server_rejects_invalid_tag_with_400(self):
        srv = create_server("127.0.0.1", 0)
        port = srv.server_address[1]
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/score/submit",
                data=json.dumps({"tag": "X", "score": 500, "accuracy_pct": 80.0, "avg_reaction_ms": 300}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                opener.open(req, timeout=5)
            self.assertEqual(ctx.exception.code, 400)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
