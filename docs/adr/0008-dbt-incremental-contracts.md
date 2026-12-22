# ADR 0008: Incremental style table, data contracts and public dbt docs

**Date:** 2026-12-22 · **Status:** Accepted

**Context:** every `hammer build` rebuilt all gold tables from zero, even for one new race. Nothing stopped a table from changing its columns by accident, and nothing noticed a missing race.

**Decision:**
1. **Only `fct_lap_style` is incremental.** It reads all ~70 million telemetry rows and took most of the build. The other tables take a second or two each, so making them incremental would add risk and save nothing.
2. **What gets redone:** sessions not in the table yet, plus sessions that silver cleaned again since the last good build (`build.changed_sessions`). Their old rows are deleted first, so nothing is added twice. If any SQL file changes, or with `--force`, the table is rebuilt from zero. A failed build is not recorded, so its sessions are redone next time.
3. **Contracts on all 11 gold tables.** `schema.yml` lists every column and type; the build stops if a table does not match.
4. **Freshness by calendar, not by age.** F1 stops for about 3 months in winter, so "newest row is older than N days" would warn all winter. The check compares our sessions with the season calendar instead.
5. **dbt docs are public** at `/tables/`. The page's script is moved to its own file, so scripts stay as restricted as on the rest of the site (this also blocks dbt's tracking script). The page adds its own styles while it runs, so inline styles are allowed under `/tables/` only.

**Measured (this laptop, 210 sessions, one run each):**

| dbt build | Whole build | `fct_lap_style` only |
|---|---|---|
| Everything from zero | 118 s | 64 s |
| Nothing new | 20 s | 0.6 s |
| Two sessions redone | 19 s | 1.1 s |

The full build was the first of the three, so it also paid for cold disk reads; an earlier full build (2026-12-14) took 47 s, of which this table was 36 s. After redoing two sessions, `fct_lap_style` matched the full rebuild row for row (values rounded to 9 decimals).

**Consequences:** a comment-only edit to a SQL file also triggers one full rebuild (safe, just slower). The freshness check runs during a build, so it cannot notice that the weekly job itself did not run.
