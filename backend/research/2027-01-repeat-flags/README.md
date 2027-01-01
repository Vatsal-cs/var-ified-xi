# The cut for often-flagged players (January 2027) — bug fixed

Not pre-registered: a check on a live-only rule after it was found, run with
`check.py`. Nothing here was tuned.

Since July 2026 the live model cut a player's projection by 15% once they had 3
entries in the injury log. The log gets an entry per flagged day, so one knock
lasting three days cost a player 15% for the rest of the season. By GW19 that
was 205 of 483 available players. No backtest ever applied it.

Live projections of 2+ points, GW10-18, players with no flag at the deadline:

| | Projected | Scored |
|---|---:|---:|
| With the cut (569 player-weeks) | 2.69 | 3.29 |
| The same players without it | 3.17 | 3.29 |
| Players never cut | 3.15 | 3.33 |

- The cut players scored 0.60 [+0.32, +0.88] more than projected.
- Counting real injuries doesn't rescue the rule: players with three or more
  separate injuries (69 player-weeks) were projected 2.70 and scored 4.42.
- `config.REPEAT_FLAG_DAMPEN_FACTOR` is now 1.0. FPL's own chance of playing
  still lowers anyone flagged now.
