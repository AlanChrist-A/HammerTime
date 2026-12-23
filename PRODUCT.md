# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users
Two audiences, weighted equally (confirmed 2026-12-22):
- **Recruiters and hiring managers** skimming a data-engineering / ML portfolio. In under a minute they must see that this is a real, tested pipeline with one honest ML result, and be able to play with it.
- **F1 fans** who want to replay a race and dig into why it went the way it did (pace, tyres, corners, battles, pit timing).

## Product Purpose
Hammer Time turns free public F1 timing data (OpenF1, 2023 onwards) into race replays on real circuit outlines and twelve analysis tools, and reports one pre-registered ML question honestly: driving style does not measurably improve next-lap prediction (M1 0.4334 s vs M0 0.4335 s, locked test). Success: a visitor watches a race within one click and understands the engineering behind it.

## Positioning
Every number on the site traces back to a tested pipeline (bronze → silver → gold, Pandera + dbt tests, walk-forward ML, sealed test races). It is an unofficial fan project, not a broadcast or official timing product, and it says what it cannot prove (car positions are estimated from lap timing).

## Operating Context
Static site on Cloudflare Workers, read from exported gzip JSON; a local FastAPI adds live replay over WebSocket; "Ask the data" uses one small Worker function that calls Google Gemini. New races arrive weekly via `hammer update`. Visitors arrive from a resume link or GitHub, often on a laptop, sometimes on a phone.

## Capabilities and Constraints
- Routes: home, season list, replay (timing tower, track status), compare, corners, ideal lap, tyres, battles, weather, season dashboard, anomalies, pit what-if, recap, ask, core result.
- Car positions on the map are estimates and must stay labelled as such.
- Data licence: OpenF1 CC BY-NC-SA 4.0, non-commercial; unofficial, not associated with Formula 1 or any team.
- CSP allows only self-hosted scripts, styles and fonts (no external font or script hosts).

## Brand Commitments
- Name: Hammer Time. Pitch-black ground; the circuit as a thin white line; cars as team-coloured dots (user-pinned).
- Must not feel like: a generic dashboard / admin template or an OpenF1-style data dump; gamer or neon racing clichés (glows, gradients, speed lines). No purple gradients or dark-blue "AI" themes.
- Must not imitate official F1 or F1 TV branding.

## Evidence on Hand
Real data for 93 races (2023-2026), real circuit outlines for 26 circuits, locked-test result in `docs/results/core_result.md`, AI recaps per race. No testimonials, users, or press exist; none may be invented.

## Product Principles
1. Show the race, then explain it: the replay is the proof.
2. Every estimate is labelled; every number is traceable.
3. One honest result beats many flattering ones.
4. Fans and engineers read the same page at two depths.
