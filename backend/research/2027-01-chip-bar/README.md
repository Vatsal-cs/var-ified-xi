# A chip only when its week clearly beats a normal one (January 2027) — not used

Pre-registered in `PREREGISTRATION.md` (commit a24135a), before any code or
run. A chip could only go in a week worth 1.5 times its normal week, or in the
last weeks before its deadline. Both arms saw doubles and blanks only four weeks
ahead. Season simulator, 5 seeds a season, `--bag-size 1`.

| Bar vs no bar (5 seeds) | Pooled | 2024-25 | 2025-26 | Runs won |
|---|---:|---:|---:|---:|
| Transfers and chips together (live, decides) | **−33 [−90, +24]** | −5 [−27, +18] | −28 [−82, +23] | 3 / 10 |
| Transfers first | −20 [−51, +10] | +2 [−17, +25] | −22 [−46, 0] | 2 / 10 |

It had to be ahead in both seasons and was behind in both, so it stays off
(`config.CHIP_BAR = None`) and there's no confirmation run.

## What happened (descriptive)
- **Waiting meant playing the chip at the deadline.** With the bar, every
  second-half Bench Boost was played in GW38 and every first-half Bench Boost
  and Triple Captain in GW18 or GW19. Points a play, without the bar and with it:

  | | Without | With |
  |---|---:|---:|
  | Triple Captain, first half | 11.3 | 6.9 |
  | Bench Boost, first half | 12.3 | 11.0 |
  | Bench Boost, second half | 12.8 | 9.5 |
- **It didn't stop the early Free Hit** it was partly meant for. The model sees a
  large gain in GW3 or GW4, so the week clears the bar, and the chip still lost
  11 points on average in both arms.

## Runs
GitHub Actions 53164752559 (commit e9c7b03). One of its ten jobs, 2025-26 seed
13, crashed: a squad over the club limit had no legal plan in a Free Hit week.
That job was run again with the fix (53178142867, commit 6f3b38c), which only
affects weeks that had no legal plan before.

```bash
python -m data_engine.evaluation research/2027-01-chip-bar/bar_*.json \
       --reference production_plan_chips_cal --block 4
```
