# Is each factor weighted right? — pre-registration
Written 2026-12-20, before any of the runs below. Runs on GitHub Actions.

Why: the user asked what is off in the model's weights and what should be
added. The November audit (research/2026-11-model-audit) asked where
projections miss. It never asked whether each input group moves them by the
right amount, and 43 earlier studies only added or removed inputs.

## Seen before writing this (declared)
- The audit's saved replays, split by position: defenders scored more than
  projected in 2025-26 GW2-19 (+0.25 a match) and 2026-27 GW2-10 (+0.17).
- **The training data mixes two rulebooks.** FPL added defensive-contribution
  points in 2025-26 (2 points, 10+ actions for defenders, 12+ for
  midfielders and forwards). The 2023-24 and 2024-25 rows the live model
  trains on have neither the points nor the counts.
- One smoke-test gameweek (2025-26 GW20) of the direction check in part 1.
- October's history check (GW2-6 2026-27): training on 2025-26 alone came
  out +9.8 over five gameweeks, under its bar.

## Part 1 — the weight check (measurement, decides nothing live)
`collect.py` replays the live model walk-forward over 2023-24 (trained on
2022-23), 2024-25 (2023-24), 2025-26 (2023-24, 2024-25) and 2026-27 GW2-15
(live training data), past seasons on last season's team ratings as live.
It keeps how many points each input moved every projection (tree
contributions; they add up to the projection exactly).

On rows with a start chance of 50%+ who played 60+ minutes, the miss
(actual minus points-if-60+) is regressed on the seven input groups'
contributions together, gameweek averages removed. Coefficient 0 = weighted
right; +0.3 = should move projections 30% more; −0.3 = 30% less.
Intervals: bootstrap over gameweeks, 99.3% (95% shared over seven groups).

**A group counts as wrongly weighted only if** its coefficient has the same
sign in all three past seasons AND the pooled three-season interval excludes
zero. 2026-27 is reported beside it. 2022-23 is only trained on, never
scored: it stays untouched.

Second measurement: raise one input by a standard deviation, hold the rest,
and count how often the projection moves the wrong way
(`config.KNOWN_DIRECTIONS`).

If any group passes, a `factor_reweight` variant is written up in an
addendum BEFORE it is run, with each season's correction measured only on
other seasons.

## Part 2 — four changes, squad points
Backtest, seeds 42, 7, 13, 101, 2024, --bag-size 1, paired against
lagged_ratings, --block 4. 2024-25 trains on itself, 2025-26 on 2024-25 too.

- **directions**: an input may only move the points projection the way
  football says it can. Inputs with a debatable sign are left free.
- **shallow_trees**: trees three deep, not four. Six was clearly worse
  (−145); nobody tried fewer.
- **linear_blend**: points-if-60+ is half trees, half a per-position linear
  model on the same inputs.
- **dc_rescored**: the 2024-25 training rows get the defensive-contribution
  counts and points today's rules would have given them, rebuilt from
  public match stats (the formula awards FPL's own points in 99.8% of
  2025-26 appearances).

Rule for directions, shallow_trees and linear_blend: "better" (pooled 95%
interval above zero AND ahead in both seasons) earns ONE run on the
held-back 2022-23 and 2023-24, and ships only if ahead in both. If two pass,
the combination must at least match the better one. Anything else: not used.

Rule for dc_rescored. It can't touch the 2024-25 replay (that season really
was played under the old rules) or the held-back seasons, so the usual rule
can't be applied. It corrects wrong labels rather than adding an idea, so
the bar is "right, and not worse":
- 2025-26 backtest, five-seed average at or above zero, AND
- 2026-27 GW2-15 replayed with the live training data (`live_replay.py`,
  same five seeds), five-seed average at or above zero.
Both: recommended to the user to ship. Either one behind: not used. This is
a weaker bar than usual and is stated as such wherever it is reported.

Accuracy (MAE, rank correlation) is descriptive. Points decide.

## Addendum, 2026-12-20 — factor_reweight
Written after reading part 1 (`weights.txt`) and the 2026-27 replay of
dc_rescored (−38, behind on 5 of 5 seeds: not used). The backtest of the
other variants had finished but had NOT been opened.

Part 1: five of seven groups pass as wrongly weighted, all in the same
direction, too strong: defending −0.71, minutes and rotation −0.85, recent
form −0.40, season form −0.41, team and fixture −0.24. Price and ownership
is right (+0.00).

- **factor_reweight**: lagged_ratings, with each of those five groups' push
  on points-if-60+ scaled back by its coefficient, measured only on the other
  past seasons (`corrections.json`), around the gameweek's average likely
  starter so the overall level doesn't move. Floored at −1 (ignore the
  group).
- Unlike the uniform pull toward the average tested in October (−1), this
  changes the order of players: price and ownership keeps its full weight
  and the rest lose some of theirs.
- Declared leak: WHICH groups to correct was decided on all three seasons;
  HOW MUCH was not.
- Same run settings and the same rule as directions, shallow_trees and
  linear_blend. It is the fifth try in this batch; the held-back check is
  what guards against luck. 2023-24 was measured in part 1, so if it gets
  that far 2022-23 is the deciding season and 2023-24 must not be behind.
