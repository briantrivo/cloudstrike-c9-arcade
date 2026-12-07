"""Zero-dependency HTTP server for CloudStrike Arcade booth kiosk UI & telemetry API."""

from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .leaderboard_engine import BoothLeaderboard
from .scoring_engine import evaluate_event_stream

ROOT_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = ROOT_DIR / "web"


class CloudStrikeHandler(BaseHTTPRequestHandler):
    """Serve interactive cyber-arcade Canvas game and booth leaderboard endpoints."""

    leaderboard = BoothLeaderboard(ROOT_DIR / "data" / "leaderboard.json")

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    def _send_json(self, status: int, data: Any) -> None:
        raw = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length > 0 else b"{}"
        return json.loads(raw.decode("utf-8"))

    def do_OPTIONS(self) -> None:  # noqa: N802
        self._send_json(HTTPStatus.NO_CONTENT, {})

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        if path == "/api/health":
            self._send_json(HTTPStatus.OK, {"status": "ok", "service": "cloudstrike-c9-arcade"})
            return
        if path == "/api/leaderboard":
            self._send_json(HTTPStatus.OK, {"standings": self.leaderboard.top(10)})
            return

        target = WEB_DIR / ("index.html" if path in ("/", "") else path.lstrip("/"))
        if target.is_file():
            ctype, _ = mimetypes.guess_type(str(target))
            data = target.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown path: {path}"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path
        try:
            body = self._read_json()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON body: {exc}"})
            return

        try:
            if path == "/api/score/evaluate":
                summary = evaluate_event_stream(
                    events=body.get("events", []),
                    difficulty=str(body.get("difficulty", "pro")),
                )
                self._send_json(HTTPStatus.OK, summary.to_dict())
                return

            if path == "/api/score/submit":
                res = self.leaderboard.submit_score(
                    tag=str(body.get("tag", "")),
                    score=int(body.get("score", 0)),
                    accuracy_pct=float(body.get("accuracy_pct", 0.0)),
                    avg_reaction_ms=int(body.get("avg_reaction_ms", 0)),
                    difficulty=str(body.get("difficulty", "pro")),
                )
                self._send_json(HTTPStatus.OK, res)
                return
        except ValueError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown endpoint: {path}"})


def create_server(host: str = "127.0.0.1", port: int = 8793) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), CloudStrikeHandler)


if __name__ == "__main__":
    srv = create_server()
    print("CloudStrike C9 Arcade listening on http://127.0.0.1:8793")
    srv.serve_forever()
