# Bookmakers' player odds, run in shadow this season — pre-registration
Written 2026-12-06, before any shadow projection was computed or compared
with a result. Committed before the code that computes it.

## Why
The November 2026 audit (research/2026-11-model-audit) found the model
calibrated, and the two fixes it tested lost points. More tweaks on the same
free data are unlikely to help. Bookmakers' player odds are the one source
of information the model doesn't have: they price in lineups, penalty duty
and role changes. Since GW12, `data_engine/deadline_snapshot.py` has saved
anytime-goalscorer odds (up to six US bookmakers), assist odds (FanDuel,
over 0.5) and shots-on-target odds before every deadline.

The usual test (five seeds on 2024-25 and 2025-26, then the held-back
seasons) is impossible here: the free plan has no past odds. So this is a
forward test on the live season, with a decision in time for the run-in.

Prior evidence that shapes the design: team-level odds were tested twice
(lab: "Team form from betting odds", "Odds-based ratings replacing last
season's") and did not beat the model's own team ratings. So this test
keeps each team's expected goals and assists where the model's inputs put
them, and uses the bookmakers only to share them out between the team's
players: who scores, not how many.

## The shadow projection (data_engine/odds_shadow.py)
For gameweek g, per match:
1. Goal probability per player: the median over bookmakers of 1/price for
   "anytime goalscorer". Assist probability: 1/price for over 0.5 assists.
   Both capped at 0.95.
2. Expected goals given he plays: lambda = -ln(1 - p). Same for assists.
3. Odds side: u = s * lambda, where s is the model's chance of playing 60+
   minutes ("start_probability" in the projections).
4. Rate side: r = s * (season-to-date expected goals per 90), from FPL's
   per-gameweek data for every gameweek before g. Same for assists with
   expected assists.
5. Only players with an odds price, a model projection and 270+ season
   minutes take part (the "pool"). A team with fewer than three such
   players is left alone.
6. Within each team's pool, u is scaled so the pool's total equals the
   total of r. The team's total expected goals is unchanged; only its
   share between players moves. Each player's shift is u_scaled - r.
7. Points shift = goal points for his position (GK/DEF 6, MID 5, FWD 4) x
   goal shift + 3 x assist shift. Shadow projection = max(0, model
   projection + shift). A double gameweek sums both matches. Anyone outside
   a pool keeps the model's projection.

Inputs come from what was saved before each deadline: the odds file, FPL's
deadline view (each player's club), and the model's projections in the last
`optimized_team.json` committed before the deadline. Each week's shadow is
saved to `data/deadline/<season>/gwNN_shadow.json.gz`. GW12-14 are rebuilt
the same way from the files and commits already saved.

Known simplifications, stated now: odds are conditional on the player
appearing, and s is the chance of 60+ minutes, so a rotation player's
number is cut twice on the odds side. Assist odds come from one bookmaker.
US bookmakers only.

## Picks stay with the model
Nothing here changes a pick before the decision below. Your team, the
transfer plan and the captain keep coming from the model alone.

## Test
- Weeks: GW12-25 (14 gameweeks). A week with no odds file or no projections
  committed before its deadline is dropped and reported, not replaced.
- Primary measure: a best-squad pick every week. For each projection set
  (model, shadow), `optimizer.optimize_squad` picks the best 15 within
  £100.0m at that deadline's prices, 3 per club, legal formations, captain
  by the same projection, default bench weight. Score: real FPL points of
  the starting XI with the captain doubled, or the vice-captain if the
  captain played 0 minutes. No autosubs.
- Statistic: total over the weeks of (shadow - model), with a paired
  bootstrap 95% interval (evaluation.block_bootstrap_totals, 2-week blocks,
  4000 resamples, seed 0).
- Reported, not deciding: the real points of each set's top 20 projected
  players per week; the real points of each set's top projected player
  (the captain pick); how many weeks the two XIs differ.

## Decision (one look, after GW25 is finished)
- **Pass:** total gain above zero AND the 95% interval's lower end above
  zero. From GW26 the planner uses the shadow projection for the coming
  gameweek (later weeks have no odds and stay as they are).
- **Anything else:** not used this season. Collection continues, and the
  summer test, with a full season, decides for 2027-28.
- Either way the result gets a row on the lab page with its numbers.

Results are computed once, by `research/2026-12-odds-shadow/evaluate.py`,
which refuses to run before GW25 is finished. No outcome is compared before
then.

Declared peek: during the season I have seen some GW12-14 scores (my own
team's, and Silva, Hill, Ajer, Muharemović in GW14). No shadow projection
has been computed or compared with any result.

Limitation stated up front: 14 weeks is a small sample, and a gap smaller
than a few points a week will probably come out "too close to call". The
weekly best-squad pick ignores transfers and chips. A pass would be
followed by the season simulator in the summer test.
