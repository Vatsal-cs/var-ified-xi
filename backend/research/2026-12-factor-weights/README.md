# Is each factor weighted right? (December 2026)

Pre-registered in `PREREGISTRATION.md` (commit 541bc6e, addendum 400a77c)
before the runs. Asked because the user wanted to know what is off in the
model's weights and what should be added.

## Part 1 — the weights

The live model was replayed over three past seasons and 2026-27 GW2-15,
keeping how many points each input moved every projection. The misses were
then regressed on those pushes. 0 = weighted right, −0.40 = pushes 40% too
hard. About 17,500 starts in the past seasons, 2,200 this season.

| Input group | Off by | 99.3% interval | 2023-24 | 2024-25 | 2025-26 | 2026-27 |
|---|---:|---:|---:|---:|---:|---:|
| Price and ownership | **+0.00** | [−0.17, +0.17] | +0.12 | +0.01 | −0.21 | −0.12 |
| Team and fixture | −0.24 | [−0.44, −0.04] | −0.20 | −0.21 | −0.36 | −0.13 |
| Recent form | −0.40 | [−0.68, −0.09] | −0.20 | −0.71 | −0.40 | −0.51 |
| Season form | −0.41 | [−0.75, −0.03] | −0.60 | −0.25 | −0.60 | −0.42 |
| Defending | −0.71 | [−1.17, −0.23] | −0.88 | −0.66 | −0.84 | −1.75 |
| Minutes and rotation | −0.85 | [−1.47, −0.15] | −0.58 | −1.60 | −0.60 | −3.73 |

**Five of the seven groups push too hard, the same way in every season. None
pushes too softly.** Price and ownership is the one group whose weight is
right. (The seventh, "other", is tiny and can't be measured.)

"Minutes and rotation" here is only its push on points IF he plays an hour.
Its main job, the chance of starting, is a separate model and was not part
of this check.

**Some inputs also point the wrong way** (`weights.txt`). Raise one input by
a standard deviation and hold the rest: the projection falls for 53% of
likely starters with season-long BPS, 42% with three-match xGI and 38% with
five-match xG. Price, home advantage and ownership almost never do this
(2-7%). The overlapping form inputs trade off against each other, so no
single one of them can be read alone.

## Part 2 — fixes, in squad points

| Change | Pooled | 2024-25 | 2025-26 | Runs ahead | Verdict |
|---|---:|---:|---:|---:|---|
| factor_reweight: the five groups scaled back by the measured amount | +9 [−81, +99] | +40 | −31 | 6 of 10 | no detectable effect |
| linear_blend: half trees, half a linear model | +48 [−72, +164] | +34 | +14 | 7 of 10 | no detectable effect |
| shallow_trees: three deep, not four | −19 [−95, +55] | −26 | +6 | 5 of 10 | no detectable effect |
| directions: inputs only push the sensible way | −29 [−172, +116] | −18 | −11 | 3 of 10 | no detectable effect |

**dc_rescored**, the rules fix, had its own bar (not behind in either):

| | Result | Seeds ahead |
|---|---:|---:|
| 2025-26 backtest | 0 [−72, +74] | 2 of 5 |
| 2026-27 GW2-15, live training data | **−38 [−68, −2]** | 0 of 5 |

Behind this season, so **not used**. The mismatch it corrects is real (two
of the live model's three past seasons predate defensive-contribution
points), but training on the corrected scores picked worse squads. Accuracy
was identical. Why isn't known, and one part-season can't settle it.

## Verdict

**The weights are off, and correcting them doesn't win points. The live
model is unchanged.** Nothing goes to the held-back seasons.

- Accuracy improves a little with the reweighting, the blend and the
  shallower trees, as it should if the form inputs are too loud. Squad
  points don't follow: the same players mostly stay on top, and the swaps it
  causes are close calls. October's uniform pull toward the average ended
  the same way.
- The only group weighted right is the market's view, price and ownership.
  That is a reason to add more of it rather than more form: bookmakers'
  player odds, already being collected and tested live
  (`research/2026-12-odds-shadow`, one look after GW25).
- linear_blend came closest. It failed its rule, so it isn't used. If it is
  ever tried again it needs fresh data (2026-27 in full), not these seasons.

Limits: five tries on the same two seasons; each interval is about ±90 to
±145 points wide, so a real gain of 20-40 points would be missed. The weight
check covers players who played an hour, and says how far each group is off
on average, not for any one player.

## Reproduce

```bash
gh workflow run backtest.yml --ref <branch> -f seasons="2024-25 2025-26" -f reference=lagged_ratings \
  -f variants="lagged_ratings directions shallow_trees linear_blend dc_rescored factor_reweight" -f extra_args="--bag-size 1"
gh workflow run factor-weights.yml          # the replays; download with gh run download <run> -D rows
python research/2026-12-factor-weights/analyze.py rows > research/2026-12-factor-weights/weights.txt
python research/2026-12-factor-weights/corrections.py rows
python -m data_engine.evaluation research/2026-12-factor-weights/backtest_*.json --reference lagged_ratings --block 4
python -m data_engine.evaluation research/2026-12-factor-weights/reweight_*.json --reference lagged_ratings --block 4
```

Runs: 50662322784 (replays), 50662322410 (four variants), 50669393886
(factor_reweight).

Surveyed: [OpenFPL](https://arxiv.org/abs/2508.09992) (per-position tree
ensembles, no ablation published), FPL Review's
[goalscoring](https://docs.fplreview.com/articles/massive-data/) and
[model ceiling](https://docs.fplreview.com/articles/ultimate-truth/)
articles, and [Ramezani & Dinh](https://arxiv.org/abs/2505.02170).
