# Planning transfers around the chips — pre-registration
Written 2027-01-01, before any code or run.

Why: the transfer planner runs first and the chip planner second, and nothing
goes back. So in the week a Bench Boost is due, the transfers are still chosen
with the bench counted at 12% (`config.BENCH_WEIGHT`), when it's about to count
in full. In GW19 that was the difference between two transfers. The same gap
exists for the Triple Captain (the armband is worth three copies, not two) and
the Free Hit (your own squad doesn't play that week, and a transfer made in it
is wasted).

## The change
`planner.plan_around_chips`: plan the transfers, place the chips on the squads
that plan gives, plan the transfers again knowing which chip is played in which
week, and repeat until the placement stops changing (at most three replans). Of
the plans made, the one with the highest total is used: its decay-weighted
points plus the value of every placed chip. The first plan is today's, so the
result is never worse than today's by the model's own numbers. Inside the
solver, for a week with a chip:

- **Bench Boost**: bench players count in full.
- **Triple Captain**: the captain counts once more.
- **Free Hit**: the squad's own points that week count for (almost) nothing, no
  transfers are made in it, and the saved free transfers carry over unchanged.

Chip timing itself stays with `chip_planner`, as tested in
research/2026-11-chips. The Wildcard isn't part of this test.

## The test (`season_sim`)
Two policies, each playing its own season with its own chips, identical apart
from the change:

- `production_chips` (reference): what runs today. Transfers first, then the
  chips placed on the squads that plan holds; a chip placed in the current week
  is played.
- `production_plan_chips` (candidate): the same, through `plan_around_chips`.

In both, a Free Hit week makes no transfers and keeps the saved ones. Chip rules
as in 2026-27 for every season: one each of Bench Boost, Triple Captain and Free
Hit per half, the first half's by GW19, played from GW3.

Seeds 42, 7, 13, 101, 2024; 2024-25 and 2025-26, as `simulate.yml` runs them,
`--bag-size 1`. Scored on realised points including chips, paired by gameweek
(`data_engine.evaluation --block 4`).

## Decision
This removes an inconsistency rather than adding a belief about football, and it
can only matter around six chip weeks a season, which is fewer points than the
harness can tell from noise. So the bar is "not worse", fixed here:

- pooled mean difference **zero or above**: one confirmation run on 2022-23 and
  2023-24. It ships unless the candidate is behind in both of those.
- pooled mean difference **below zero**: it stays off.

If it ships on a result whose interval spans zero, the write-up says "no
detectable effect, shipped because the old order contradicted itself", not that
it gains points.

## Descriptive only
Chip points per season in each arm, how often the two arms' transfers differ,
and how many replans it takes. Nothing is decided from these.
