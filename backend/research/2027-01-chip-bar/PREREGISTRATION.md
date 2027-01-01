# A chip has to clearly beat a normal week — pre-registration
Written 2027-01-01, after the tuning half of research/2027-01-chip-aware-plan
and before any code or run of this one.

Why: the chip planner plays a chip in whichever week has the highest projected
gain, however little that week stands out. In all ten runs of the chip-aware
test it played the first-half Free Hit in GW3 or GW4, and lost 11 points on
average. The suggestion is the site owner's: only play a chip in a week that
gives clearly more than a normal week would, and otherwise save it.

## The rule
For each chip, a **normal week** is the median of its projected gain over the
weeks left until its deadline. The chip may be placed in a week only if

- that week's projected gain is at least **1.5 times** the normal week's, or
- the week is one of the last N before the deadline, N being the number of
  chips still held: there, a chip is used or lost.

Among the weeks allowed, the chips are placed for the highest total, as now.
1.5 is picked by hand, not tuned: it is about what a second match adds to a
captain or a bench. No other value will be run.

## Hiding the calendar
The simulator has so far let the chip planner see every double and blank
gameweek months ahead. Real ones are announced a few weeks before, which is
exactly when waiting pays. So in **both arms**, for weeks more than **4** after
the current one, a club without exactly one match that week has its players'
projections replaced with their own median single-match week. Transfers still
plan on the real calendar over their six weeks, as in every earlier test.

## The test (`season_sim`)
Both arms plan in whichever order the chip-aware test leaves live (transfers and
chips together if it is confirmed, transfers first if not), with the hidden
calendar; they differ only in the rule.

- reference: `production_chips_cal` or `production_plan_chips_cal`
- candidate: the same with `_bar`

Each plays its own season with its own chips: one each of Bench Boost, Triple
Captain and Free Hit per half, the first half's by GW19, from GW3. Seeds 42, 7,
13, 101, 2024; `--bag-size 1`; realised points including chips, paired by
gameweek (`data_engine.evaluation --block 4`).

## Decision
1. 2024-25 and 2025-26: the candidate must be ahead in **both** seasons.
   Otherwise it stays off.
2. If so, one confirmation run on 2022-23 and 2023-24: it ships if the pooled
   mean there is above zero too.

This is weaker than the usual "interval above zero", and is chosen because a
rule that moves about six weeks a season can't clear that in two seasons. The
write-up gives the interval over all four and doesn't claim more than it shows.

## Descriptive only
Points per chip and half in each arm, the weeks they were played in, and how
often a chip was forced out at its deadline. Nothing is decided from these.
