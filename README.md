# CloudStrike Arcade — 45s Cyber-Reflex Booth Mini-Game

Built for **Cloud9 x JetBrains: Sky's The Limit Hackathon 2026** (**Category 3: Event Mini Game** + Bonus **Best AI-Powered Workflow Story**).

- **Live Playable Booth Kiosk (GitHub Pages):** https://briantrivo.github.io/cloudstrike-c9-arcade/
- **Public 1080p Demo Video (YouTube):** https://youtu.be/2BMtvsXfIaA
- **GitHub Repository:** https://github.com/briantrivo/cloudstrike-c9-arcade
- **100% Original IP & Procedural Assets:** Pure HTML5 Canvas (`60 FPS`), Web Audio API synthesized SFX, and zero-dependency Python scoring & leaderboard server (`src/scoring_engine.py`, `src/leaderboard_engine.py`, `src/server.py`).
- **License:** MIT

## Features
- **3 Booth Difficulty Presets:** `Casual Fan` (`1.0x`), `Pro Reflex` (`1.25x`), and `Overdrive Kiosk` (`1.5x`) with instant **Spacebar / 1-click** round restart.
- **Combo & Hazard Loop:** Hit `Sky Cores` (`+100`), shrinking `Precision Flick Rings` (`+200`), and `Overdrive Orbs` (`+300`) to climb to `4x` Combo while dodging red `Glitch Drones` (`-150` & streak reset).
- **Anti-Cheat Booth Leaderboard:** Deterministic telemetry replay (`/api/score/evaluate`), tag sanitizer (`2–14` uppercase chars), and rank tiers (`CLOUD ROOKIE` -> `BLUE THUNDER` -> `CLOUD9 SKY ACE` -> `STRATOSPHERE LEGEND`).

## Verification
- `python -m unittest discover -s tests -v`: **`15/15` tests PASS**
- **JetBrains PyCharm Community Edition `2025.2.6.1` (`inspect.bat`):** **`INSPECT_EXIT=0`** across `src/` ([AI_SHOWCASE.md](AI_SHOWCASE.md)).
