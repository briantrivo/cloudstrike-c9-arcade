# AI-Powered Workflow Story — Building CloudStrike Arcade with JetBrains PyCharm & Multi-Agent Engineering

**Bonus Category Submission (`Best AI-Powered Workflow Story` — Cloud9 x JetBrains: Sky's The Limit Hackathon 2026)**

---

## 1. Booth Event Kiosk Design Goals
A live Cloud9 booth mini-game at GDC or esports fan zones needs sub-3-second onboarding, tactile `60 FPS` responsiveness, zero external asset copyright risks, and instant leaderboard competition across 45-second runs.

## 2. Clean Domain Separation & JetBrains PyCharm Static Inspection
The engineering workflow split **CloudStrike Arcade** into focused zero-dependency modules under `src/`:
- `src/scoring_engine.py`: Pure event-stream scoring engine, `1x–4x` combo thresholds (`5 / 12 / 20` hits), reaction-time bounds guard (`60..5000 ms`), and rank classification.
- `src/leaderboard_engine.py`: Thread-safe JSON booth persistence + regex player-tag sanitizer + impossible-score guard.
- `src/server.py`: Dual-mode `ThreadingHTTPServer` (`127.0.0.1:8793`) alongside standalone GitHub Pages static mode (`docs/index.html`).

### JetBrains PyCharm Community Edition (`2025.2.6.1`) Verification
```powershell
& "C:\Program Files\JetBrains\PyCharm Community Edition 2025.2.6.1\bin\inspect.bat" `
  "d:\AGENT OHANA\cloudstrike-c9-arcade" `
  "d:\AGENT OHANA\cloudstrike-c9-arcade\inspection_report" `
  -e -d "d:\AGENT OHANA\cloudstrike-c9-arcade\src" -v2
```
All 4 Python modules (`src/__init__.py`, `src/scoring_engine.py`, `src/leaderboard_engine.py`, `src/server.py`) completed PyCharm Default profile inspection with **`INSPECT_EXIT=0`**.

## 3. Automated Testing
`python -m unittest discover -s tests -v` executes **15 deterministic unit & HTTP loopback integration tests** (`15/15 PASS`), verifying every combo tier, Glitch Drone penalty, tag validator, JSON persistence reload, and `400 Bad Request` boundary.
