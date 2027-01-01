# Planning transfers around the chips (January 2027)

Pre-registered in `PREREGISTRATION.md` (commit 5258baa), before any code or
run. `planner.plan_around_chips` plans the transfers, places the chips, and
plans the transfers again for that placement. Season simulator with each policy
playing its own chips, GitHub Actions (simulate.yml), 5 seeds a season,
`--bag-size 1`, code at commit d712a14.

| Together vs transfers first (5 seeds) | Pooled | Season 1 | Season 2 | Runs won | Verdict |
|---|---:|---:|---:|---:|---|
| 2024-25, 2025-26 (run 53157821916) | +3 [−40, +44] | 0 [−26, +24] | +3 [−31, +37] | 6 / 10 | no detectable effect |
| 2022-23, 2023-24 (held back, decides) | running | | | | |

The pooled mean is above zero, so by the rule written first it goes to its one
confirmation run.

## What happened (descriptive)
- The two seasons drift apart once one transfer differs: 0 to 30 gameweeks a
  run scored differently, and one run was identical.
- Chips added 65 points a season planned first-then-after and 75 together.
- **The first Free Hit was played in GW3 or GW4 in every run, and lost 11 points
  on average** (+15 to −33) in both arms. Nothing is decided on it here; it's
  the reason for research/2027-01-chip-bar.
