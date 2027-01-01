# Planning transfers around the chips (January 2027) — shipped, no detectable effect on points

Pre-registered in `PREREGISTRATION.md` (commit 5258baa), before any code or
run. `planner.plan_around_chips` plans the transfers, places the chips, and
plans the transfers again for that placement. Season simulator with each policy
playing its own chips, GitHub Actions (simulate.yml), 5 seeds a season,
`--bag-size 1`, code at commit d712a14.

| Together vs transfers first (5 seeds) | Pooled | Season 1 | Season 2 | Runs won | Verdict |
|---|---:|---:|---:|---:|---|
| 2024-25, 2025-26 (run 53157821916) | +3 [−40, +44] | 0 [−26, +24] | +3 [−31, +37] | 6 / 10 | no detectable effect |
| 2022-23, 2023-24 (held back, run 53164304328) | +35 [−26, +94] | +5 [−44, +50] | +30 [−6, +69] | 8 / 10 | no detectable effect |
| all four | +38 [−38, +112] | | | 14 / 20 | no detectable effect |

Points are totals over the seasons in the row, not per season. The tuning mean
was above zero and the confirmation was ahead in both held-back seasons, so by
the rule written first it ships (`config.PLAN_AROUND_CHIPS`). The intervals span
zero: it is live because the old order contradicted itself, not because it was
shown to gain points.

## What happened (descriptive)
- The two seasons drift apart once one transfer differs: 0 to 30 gameweeks a
  run scored differently, and one run was identical.
- Chips added 65 points a season with transfers first and 75 together on the
  tuning seasons, 55 and 81 on the held-back ones. Most of the held-back gap is
  the second-half Free Hit (25 a play against 43).
- **On the tuning seasons the first Free Hit was played in GW3 or GW4 in every
  run, and lost 11 points on average** (+15 to −33) in both arms. Nothing is decided on it here; it's
  the reason for research/2027-01-chip-bar.

## Reproduce

```bash
gh workflow run simulate.yml -f seasons="2024-25 2025-26" \
  -f policies="production_chips production_plan_chips" \
  -f seeds="42 7 13 101 2024" -f extra_args="--bag-size 1"
python -m data_engine.evaluation research/2027-01-chip-aware-plan/chips_*.json \
       --reference production_chips --block 4
```
