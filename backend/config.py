"""
File: config.py
Path: var-ified-xi/backend/config.py

Central configuration: API endpoints, squad rules, MILP weights, and file paths.
Nothing in this file makes network calls — pure constants.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BACKEND_ROOT = Path(__file__).resolve().parent
DATA_DIR = BACKEND_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
OUTPUT_DIR = DATA_DIR / "output"
MODELS_DIR = BACKEND_ROOT / "models"

# Where the frontend expects its static data file.
# Adjust if your frontend folder name/location differs.
FRONTEND_PUBLIC_DIR = BACKEND_ROOT.parent / "frontend" / "public"

for d in (RAW_DIR, OUTPUT_DIR, MODELS_DIR, FRONTEND_PUBLIC_DIR):
    d.mkdir(parents=True, exist_ok=True)

MODEL_PATH = MODELS_DIR / "xgb_points_model.pkl"
OUTPUT_JSON_PATH = OUTPUT_DIR / "optimized_team.json"
FRONTEND_JSON_PATH = FRONTEND_PUBLIC_DIR / "optimized_team.json"

# Injury/availability log — persists ACROSS runs (unlike RAW_DIR, which is
# a same-day cache). This file is intentionally NOT in .gitignore's
# data/raw or data/output patterns, so it should be committed to git —
# it's the accumulated history that makes "times flagged this season"
# meaningful instead of resetting to zero on every fresh clone.
INJURY_LOG_PATH = DATA_DIR / "injury_log.json"

# Your own captain/vice for a gameweek, overriding the model's (main.py).
OVERRIDES_PATH = BACKEND_ROOT / "overrides.json"

# ---------------------------------------------------------------------------
# Team-news reader (data_engine/team_news.py)
# ---------------------------------------------------------------------------
# An AI model with web search reads the latest team news for the clubs that
# matter to you: Gemini 2.5 Flash with Google Search (free; GEMINI_API_KEY, a
# GitHub Actions secret in the cloud). Off without it. "Out" and "doubtful" calls lower the projection like an FPL flag
# would (TEAM_NEWS_ADJUST), only when worse than FPL's own flag and sourced
# from the last few days; "expected to start" raises the start chance
# (TEAM_NEWS_RAISE); "rotation risk" is shown, never applied. Untestable
# on past seasons (no archived press conferences), so every call is logged to
# TEAM_NEWS_LOG_PATH and judged live against who actually played.
TEAM_NEWS_ENABLED = True
TEAM_NEWS_ADJUST = True
# "Expected to start" calls raise the projection the same narrow way: this
# gameweek only, sourced from the last few days, never over an FPL injury or
# suspension flag. The start chance reported, times how often a starter lasts
# 60 minutes (0.93 in 2024-25 and 2025-26), becomes the floor on his chance of
# playing 60+. Added 2026-11-08 after GW10's Mukiele: the news said he'd
# start, the model gave him 32%, and he scored 9 on our bench. All 7 such
# calls so far had started.
# Judged live like the rest (research/2026-10-team-news/PREREGISTRATION.md).
TEAM_NEWS_RAISE = True
TEAM_NEWS_FULL_IF_STARTS = 0.93
# Free-tier Gemini text models, tried in order. They read headlines we fetch
# (Google News, BBC Sport) — on the free tier only the 2.5 models can search,
# and those are closed to new projects. The key's project has no billing, so
# nothing here can cost money.
# Flash-Lite first: it barely "thinks" by default, so it answers in seconds;
# 3.8 Flash (asked to think little) is the fallback.
TEAM_NEWS_GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
TEAM_NEWS_WINDOW_HOURS = 48         # only read the news this close to a deadline
TEAM_NEWS_TTL_HOURS = 3             # reuse a result this fresh instead of paying again
# One last read this close to the deadline, after the day's press conferences,
# however fresh the one before it. final_refresh.py starts a refresh for it.
TEAM_NEWS_FINAL_READ_HOURS = 2
TEAM_NEWS_PATH = DATA_DIR / "team_news.json"
TEAM_NEWS_LOG_PATH = DATA_DIR / "team_news_log.json"
# The last call per player per gameweek, kept for the whole season (the log
# above keeps only recent reads): what team_news.judge() scores.
TEAM_NEWS_CALLS_PATH = DATA_DIR / "team_news_calls.json"
# The agent that checks what the reader flags (data_engine/news_agent.py).
# NEWS_AGENT_ACTS: whether it may make a call milder, or only have its findings
# saved. Its bar: research/2026-12-news-agent/PREREGISTRATION.md.
NEWS_AGENT = True
NEWS_AGENT_ACTS = False
NEWS_AGENT_PLAYBOOK_PATH = DATA_DIR / "news_agent_playbook.json"

# ---------------------------------------------------------------------------
# Deadline reminder (deadline_reminder.py)
# ---------------------------------------------------------------------------
# The plan, posted where GitHub will email it, this long before each deadline.
REMINDER_HOURS = 5
# A run this close before that waits for it. GitHub stops a job at 6 hours.
REMINDER_MAX_WAIT_HOURS = 5.5
REMINDER_ISSUE_TITLE = "FPL deadline reminders"
SITE_URL = "https://var-ified-xi.vercel.app"
# Your clock, for the time in the message. A fixed offset, not "America/Edmonton":
# Alberta stays on UTC-6 all year now, and a runner's time-zone data may predate that.
REMINDER_UTC_OFFSET = -6
# A deadline before REMINDER_EARLY_HOUR your time put both emails in the night
# (GW11 2026-27: a 5am deadline, so midnight and 3am). Then the first goes out
# at REMINDER_EVENING_HOUR the evening before instead, after a news read
# REMINDER_EVENING_READ_MINUTES earlier (final_refresh.py).
REMINDER_EARLY_HOUR = 9
REMINDER_EVENING_HOUR = 21
REMINDER_EVENING_READ_MINUTES = 30


def evening_before(deadline: datetime) -> datetime | None:
    """REMINDER_EVENING_HOUR the evening before a deadline that falls before
    REMINDER_EARLY_HOUR your time (in UTC), if that's earlier than the usual
    REMINDER_HOURS; otherwise None."""
    local = deadline.astimezone(timezone(timedelta(hours=REMINDER_UTC_OFFSET)))
    if local.hour >= REMINDER_EARLY_HOUR:
        return None
    evening = (local - timedelta(days=1)).replace(hour=REMINDER_EVENING_HOUR, minute=0, second=0,
                                                   microsecond=0).astimezone(timezone.utc)
    return evening if evening < deadline - timedelta(hours=REMINDER_HOURS) else None


def news_read_marks(deadline: datetime) -> list:
    """When the team news must be read again, however fresh the last read:
    before the evening reminder of an early deadline, and
    TEAM_NEWS_FINAL_READ_HOURS before every deadline. Earliest first."""
    marks = [deadline - timedelta(hours=TEAM_NEWS_FINAL_READ_HOURS)]
    evening = evening_before(deadline)
    if evening:
        marks.insert(0, evening - timedelta(minutes=REMINDER_EVENING_READ_MINUTES))
    return marks

# ---------------------------------------------------------------------------
# FPL public API (no auth required)
# ---------------------------------------------------------------------------
FPL_BASE_URL = "https://fantasy.premierleague.com/api"
BOOTSTRAP_URL = f"{FPL_BASE_URL}/bootstrap-static/"
FIXTURES_URL = f"{FPL_BASE_URL}/fixtures/"
ELEMENT_SUMMARY_URL = f"{FPL_BASE_URL}/element-summary/{{player_id}}/"

REQUEST_HEADERS = {
    "User-Agent": "Mozilla/5.0 (FPL-Optimizer-Local-Engine/1.0)"
}
REQUEST_TIMEOUT = 15  # seconds
REQUEST_DELAY = 0.15  # polite delay between per-player API calls (seconds)

# ---------------------------------------------------------------------------
# Squad rules (standard FPL classic rules, 2024/25+)
# ---------------------------------------------------------------------------
SQUAD_SIZE = 15
BUDGET = 1000  # FPL prices are in tenths of a million; 1000 = £100.0m

# element_type in bootstrap-static: 1=GK, 2=DEF, 3=MID, 4=FWD
POSITIONS = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

SQUAD_POSITION_LIMITS = {  # exact counts required in the 15-man squad
    1: 2,  # GK
    2: 5,  # DEF
    3: 5,  # MID
    4: 3,  # FWD
}

# Valid starting-XI position ranges (must sum to 11, GK fixed at 1)
STARTING_XI_LIMITS = {
    1: (1, 1),   # GK
    2: (3, 5),   # DEF
    3: (2, 5),   # MID
    4: (1, 3),   # FWD
}

MAX_PLAYERS_PER_CLUB = 3

# Transfer economy. One free transfer is earned per gameweek and unused ones
# bank up to FIVE at once (rule since 2024/25, confirmed for 2026/27 by the
# Premier League and by the live API: game_settings.max_extra_free_transfers
# is 4, i.e. one plus four banked). entry_data warns if the API ever disagrees.
#
# This was 2 for a while. The evidence for 2 was a real entry holding two
# free transfers at GW5 — but that entry was created at GW2, and a team's
# first gameweek is a free squad pick that banks nothing. With that accrual
# rule, a cap of 5 reproduces the observed counts too (GW5 = 2, GW6 = 1), so
# the observation never distinguished the caps; the official rules do.
MAX_FREE_TRANSFERS = 5
TRANSFER_HIT_COST = 4  # points deducted per extra transfer

# ---------------------------------------------------------------------------
# ML feature engineering
# ---------------------------------------------------------------------------
ROLLING_WINDOWS = [3, 5]        # gameweeks, for rolling form features
LONG_FORM_WINDOWS = [10, "season"]  # long-run form; "season" = every earlier gameweek of it
MIN_MINUTES_HISTORY = 1         # drop rows where player didn't play at all
# Depth of every tree in the minutes and points models. TESTED 6 instead
# (Nov 2026, research/2026-10-model-batch): −145 [−252, −39], worse — the
# extra depth fits noise. 3 instead (Dec 2026, research/2026-12-factor-weights):
# −19 [−95, +55], −26 and +6 by season. Stays 4.
TREE_MAX_DEPTH = 4

# Past seasons rescored under today's defensive-contribution rule
# (data_engine/defensive_points.py). FPL added those points in 2025-26, so
# the 2024-25 training rows undercount defenders and midfielders by today's
# rules. Names the seasons to rescore; () is off.
# TESTED (Dec 2026, research/2026-12-factor-weights): level in the 2025-26
# backtest (0 [−72, +74]), −38 [−68, −2] and behind on all five seeds over
# 2026-27 GW2-15. The mismatch is real; correcting it picked worse squads.
# Stays off.
RESCORE_DEFENSIVE_SEASONS = ()

# Direction rules for the points model: an input may only push a projection
# the way football says it can (more xG never lowers it, an easier fixture
# never lowers it). {input: +1 or -1}; None is off.
# TESTED (Dec 2026, research/2026-12-factor-weights): −29 [−172, +116],
# behind in both seasons. Stays off.
POINTS_DIRECTIONS = None
# The inputs whose direction isn't in doubt. Left out on purpose: minutes,
# starts, rest and age (no clear sign once he plays an hour), saves, goals
# conceded, xGC and the opponent's attack (a team under pressure concedes
# more but also earns saves and defensive-contribution points).
KNOWN_DIRECTIONS = {
    **{c: 1 for c in ["points_avg_3", "points_avg_5", "points_avg_10", "points_avg_season", "form",
                      "xgi_avg_3", "xgi_avg_10", "xgi_avg_season", "xg_avg_3", "xg_avg_5", "xa_avg_3",
                      "xa_avg_5", "threat_avg_3", "creativity_avg_3", "influence_avg_3",
                      "ict_index_avg_3", "bps_avg_3", "bps_avg_5", "bps_avg_10", "bps_avg_season",
                      "bonus_avg_5", "dc_avg_3", "dc_avg_5", "dc_avg_10", "dc_avg_season", "cs_avg_5",
                      "team_strength_attack", "team_strength_defence", "was_home", "now_cost",
                      "selected_by_percent"]},
    "opp_strength_defence": -1, "fixture_difficulty": -1,
}

# Share of the points-if-60+ projection that comes from a per-position linear
# (ridge) model on the same inputs, the rest from the trees. 0 is off.
# TESTED at 0.5 (Dec 2026, research/2026-12-factor-weights): +48 [−72, +164],
# +34 and +14, 7 of 10 runs. The closest of five, still no detectable effect.
# Stays off.
LINEAR_BLEND = 0.0

# Early-season shrinkage: blend rolling averages toward the positional norm
# in proportion to how few matches back them (n/(n+k) weight on the
# observation). Sounded obviously right; the backtest disagreed — with the
# harness extended to start at gameweek 2, the plain pipeline scored 4587
# simulated points across 2024-25 + 2025-26, against 4545 with a
# matches_played feature and 4481 with that feature plus k=3 shrinkage.
# Multi-season historical training already carries the model through the
# thin-history weeks, and a forced discount only blunts real early signal.
# OFF by default; to re-test, set this knob and re-run backtest.py (it acts
# at feature-build time, so it can't be an in-harness variant).
FORM_SHRINKAGE_GAMES = 0.0
TARGET_COL = "total_points"

# Points-by-part model (research/2026-11-components): stage 2 predicts goals,
# assists, clean sheets, bonus and the rest separately and adds them up with
# FPL's scoring, instead of one regressor on total points. Off until a
# pre-registered backtest says otherwise.
POINTS_BY_PART = False

# The model's input columns. Every one of these is produced identically for
# live FPL data and for the historical archive (see
# feature_engineering.ROLLING_FEATURE_SPEC), so the training and prediction
# distributions match. Anything only available live — injury-flag history,
# set-piece order — is deliberately NOT here; it is applied as a
# prediction-time adjustment instead. See REPEAT_FLAG_THRESHOLD below.
FEATURE_COLUMNS = [
    # Form
    "minutes_avg_3",
    "minutes_avg_5",
    "points_avg_3",
    "points_avg_5",
    "ict_index_avg_3",
    "influence_avg_3",
    "creativity_avg_3",
    "threat_avg_3",
    "form",
    # Underlying chance quality
    "xgi_avg_3",
    "xgc_avg_3",
    "xg_avg_3",
    "xg_avg_5",
    "xa_avg_3",
    "xa_avg_5",
    # Bonus-point potential
    "bps_avg_3",
    "bps_avg_5",
    "bonus_avg_5",
    # Rotation / starting risk
    "starts_avg_3",
    "starts_avg_5",
    # Defensive scoring (defensive contribution, clean sheets, saves)
    "dc_avg_3",
    "dc_avg_5",
    "saves_avg_3",
    "cs_avg_5",
    "gc_avg_3",
    # Fixture context
    "was_home",
    "team_strength_attack",
    "team_strength_defence",
    "opp_strength_attack",
    "opp_strength_defence",
    "fixture_difficulty",
    # Player context
    "now_cost",
    "selected_by_percent",
    "element_type",
    "days_since_last_match",
    "age",
    # NOT here, though it sounds like it should be: "matches_played" (how many
    # games back the form averages). Tested alongside the early-season
    # shrinkage idea after the GW1-form-chasing scare; with the backtest
    # extended to start at gameweek 2, the plain pipeline scored 4587
    # simulated points across 2024-25 + 2025-26, matches_played 4545, and
    # matches_played + shrinkage 4481. Multi-season training already covers
    # the thin-history regime. The column is still computed by
    # feature_engineering for future experiments — it is just not a model
    # input.
]

# Team quality from each team's own recent expected goals (team_form.py),
# replacing FPL's published strength ratings — set before the season, and not
# published at all for 2026-27.
#
# TESTED (Oct 2026, research/2026-10-team-form): backtest +34 in 2024-25 but
# -153 [-276, -24] in 2025-26; on the 2026-27 GW2-5 replay it scored 267 vs
# 292 for last season's FPL ratings, worse on every seed. A handful of
# matches of xG is noisier than a whole season's rating. Stays off; the live
# fallback (last season's ratings) stays.
TEAM_FORM = False

# What team form is built from: "xg" (each match's expected goals) or "odds"
# (the goals betting odds expected before each match, odds_data.py). Research
# only. TESTED (Oct 2026, research/2026-10-market-ratings): odds-based team
# form added to last season's ratings, +1 [-107, +111] — no detectable effect.
TEAM_FORM_SOURCE = "xg"

# Research only: when replaying a past season, rate its teams with the
# PREVIOUS season's published ratings — exactly what the live model has to do
# in 2026-27 — instead of that season's own (which the archive may have saved
# with hindsight). Never affects live runs.
LAGGED_TEAM_RATINGS = False
# Research only: lag the ratings for these seasons alone. The backtest's
# live_ratings variant sets it to the replayed season, so the model trains on
# earlier seasons' own ratings and plays the replayed one on last season's —
# exactly how the live model runs in 2026-27 (research/2026-10-stale-ratings).
LAGGED_TEAM_RATINGS_SEASONS = ()
# Research only: rate each past match with the ratings FPL was showing at its
# kickoff, from the archive's saved versions of teams.csv, instead of the
# season's final file. FPL revises ratings mid-season and the final file knows
# how the season went. TESTED (Oct 2026, research/2026-10-ratings-hindsight):
# vs last season's ratings, as live, −3 [−131, +122]. FPL's live ratings were
# no better than last season's, so the old "stale ratings cost ~100 a season"
# was hindsight. Never affects live runs.
POINT_IN_TIME_RATINGS = False

# Ownership (selected_by_percent) as a model input. It has been in
# FEATURE_COLUMNS all along but was 0 in every training row — the archive's
# ownership is kept under another name and this season's rows never carried
# it — so the trees never used it, while live rows held real percentages.
# With this on, training rows get the share of managers owning the player
# that gameweek (archive: selections / (total / 15); this season: the same
# from FPL's per-gameweek `selected`), in percent like the live value.
# SHIPPED (Oct 2026, research/2026-10-ownership): +122 [+26, +216] on the
# tuning seasons (+59, +63, 8 of 10 runs), then +65 and +14 on the held-back
# 2022-23 and 2023-24; MAE, rank correlation and the minutes Brier score
# improved in all four seasons — the crowd knows who's starting.
OWNERSHIP_FEATURE = True

# Transfer flow: the net transfers into a player before this deadline, as a
# percent of all that gameweek's transfers in (transfer_flow). Ownership is
# the crowd's settled view; this is what it changed its mind about this week —
# a leaked lineup, a new penalty taker, a knock — before the stats can show it.
# Step 1 (research/2026-10-transfer-flow): among players projected 2+, those
# being bought outscored quiet players with similar projections by +0.29
# [+0.05, +0.52] (2024-25) and +0.15 [-0.05, +0.33] (2025-26), mostly through
# minutes. Archive and history rows carry FPL's per-gameweek transfers (made
# before that deadline: GW1 is all zeros); live rows use transfers_in_event /
# transfers_out_event, whose pattern two days out already correlates 0.96
# with the final count, which is why it is a share rather than a raw count.
# TESTED (Oct 2026, backtest, 5 seeds): -47 [-127, +35], -25 and -22 by
# season, 3 of 10 runs ahead. The minutes Brier score improved in both
# seasons (0.0868 -> 0.0852, 0.0778 -> 0.0757) but the squads scored less.
# Not used; the column is still built so it can be re-run.
TRANSFER_FLOW_FEATURE = False

# Long-run form: points, minutes, xGI, BPS and defensive contributions averaged
# over the last ten gameweeks and the whole season so far (LONG_FORM_WINDOWS).
# Every other form input looks back three to five gameweeks, so a good player
# in a cold month read much like a poor one on a hot run.
# SHIPPED (Oct 2026, research/2026-10-long-form): +102 [+9, +187] on the
# tuning seasons (+33, +69, 8 of 10 runs), then +42 and +19 on the held-back
# 2022-23 and 2023-24. Both sides rated teams on last season's ratings, as
# live.
LONG_FORM_FEATURE = True
LONG_FORM_COLUMNS = [f"{p}_{w}" for p in ("points_avg", "minutes_avg", "xgi_avg", "bps_avg", "dc_avg")
                     for w in LONG_FORM_WINDOWS]

# TESTED (Nov 2026, research/2026-10-model-batch: pre-registered together, each
# against lagged_ratings, 5 seeds). None passed; all built, none model inputs.
# Breakout: the last three gameweeks minus the season level, so a run well
# above a player's norm is one split rather than two. −75 [−161, +11], behind
# in both seasons.
FORM_TREND_COLUMNS = ["xgi_trend", "minutes_trend", "points_trend"]
# Season so far per 90 minutes played, which an average per gameweek mixes
# with how often he played (zero below 450 minutes, five full matches).
# −61 [−130, +14], behind in both.
PER90_COLUMNS = ["points_per90_season", "xgi_per90_season", "bps_per90_season", "dc_per90_season"]
# The ten-gameweek and season windows for the stats long-run form left out.
# −66 [−157, +27], behind in both.
LONG_FORM_REST_COLUMNS = [f"{p}_{w}" for p in ("starts_avg", "xg_avg", "xa_avg", "cs_avg", "saves_avg",
                                                "xgc_avg") for w in LONG_FORM_WINDOWS]
# Research only: each player's previous Premier League season — minutes, and
# points, xGI and BPS per 90 (zero below 900 minutes) — from the archive's
# players_raw.csv, matched on FPL's lifetime player code. Fetched while rows
# are built, so it is a flag rather than a column list alone.
# −147 [−237, −56], worse — price and ownership already carry the prior.
LAST_SEASON_PRIOR = False
LAST_SEASON_COLUMNS = ["prev_minutes", "prev_points_per90", "prev_xgi_per90", "prev_bps_per90"]
# Research only: Understat's per-match shots, key passes, non-penalty xG,
# xGChain and xGBuildup (understat_data.py), averaged over five gameweeks and
# the season so far. TESTED (Nov 2026, research/2026-10-understat, 5 seeds):
# −111 [−198, −27], −14 and −97 by season — worse. FPL's own xG, xA, ICT and
# BPS already carry what it adds. Off; the packs and code stay.
UNDERSTAT = False
UNDERSTAT_COLUMNS = [f"{p}_{w}" for p in ("us_shots_avg", "us_key_passes_avg", "us_npxg_avg",
                                           "us_xgchain_avg", "us_xgbuildup_avg") for w in (5, "season")]
# Research only: yellow cards over the last ten gameweeks and the season, and
# red cards over the season. Card points (-1, -3) are in every score the
# model learns from, but nothing tells it which players get booked. Asked
# after GW10's Thiago red card. TESTED (Nov 2026, research/2026-11-bookings,
# 5 seeds): −31 [−116, +52], +4 and −35 by season — no detectable effect.
# Built, not a model input.
BOOKINGS_COLUMNS = ["yellow_avg_10", "yellow_avg_season", "red_avg_season"]

# How much each club has been rotating: the average number of starters changed
# from the previous match, over its last five (team_changes_avg5). The minutes
# model only ever saw each player's own record, never that his manager rotates
# (GW7 2026-27: City started 55% of the players the model gave 82%).
# TESTED (Oct 2026, research/2026-10-rotation-calibration): -19 [-80, +43],
# behind in 2025-26 — not used.
TEAM_ROTATION_FEATURE = False
TEAM_ROTATION_COLUMNS = ["team_changes_avg5"]

# Points-if-60+ mapped through what players projected at each level really
# scored (the smoothed distribution groups), per position, instead of taken at
# face value: the top end runs high (projected 7.95 if they played, scored
# 6.23). A dict {position: (centers, real means)}; None is off.
# TESTED (Oct 2026, research/2026-10-rotation-calibration): -29 [-123, +69],
# behind in 2025-26 — not used.
PTS_IF_60_CALIBRATION = None
TEAM_FORM_COLUMNS = ["team_xg_for", "team_xg_against", "opp_xg_for",
                     "opp_xg_against", "match_xg_for", "match_xg_against"]
TEAM_FORM_REPLACES = ["team_strength_attack", "team_strength_defence",
                      "opp_strength_attack", "opp_strength_defence", "fixture_difficulty"]


def team_form_features(base: list) -> list:
    """The feature list with FPL's strength ratings swapped for team form."""
    return [c for c in base if c not in TEAM_FORM_REPLACES] + list(TEAM_FORM_COLUMNS)


if TEAM_FORM:
    FEATURE_COLUMNS = team_form_features(FEATURE_COLUMNS)

# Used when a player's birth date isn't available (some new signings, and
# ALL historical-season rows, since that dataset doesn't include birth
# dates). A neutral fallback avoids biasing the model toward "age == 0",
# which would read as an implausible outlier rather than "unknown".
FALLBACK_AGE = 26.0

# Real ages are OFF: every player gets FALLBACK_AGE. Found Oct 2026 (GW7):
# the historical rows all carry 26.0, so only this season's rows had a real
# age, and the trees used it as a name tag — an age nobody else has picked
# out one player's own matches. Henderson (36, two starts, one 18-pointer)
# got +4.3 on his points-if-60+ from age alone (2.4 -> 5.1 projected), Groß
# +1.3. Every backtest replays archive seasons where age is always 26, so
# the tested model never used age; this makes live runs match it. Turn on
# only with birth dates for the historical seasons too, and a backtest.
PLAYER_AGE = False

# Rows/predictions with fewer rest days than this are flagged as short-rest
# in the output (informational — the model already sees days_since_last_match
# as a raw feature, this is just for the "why" surfaced to the frontend).
SHORT_REST_THRESHOLD_DAYS = 4

# ---------------------------------------------------------------------------
# Multi-season historical training data
# ---------------------------------------------------------------------------
# Past COMPLETED seasons pulled from the open-source vaastav/Fantasy-Premier-
# League archive to give the model far more (features -> points) examples
# than the current season alone can provide — especially valuable early in
# a season, or during the close season when the current season has no data
# yet. Never used for prediction, only concatenated into TRAINING data (see
# historical_data.py). Add/remove seasons here as more become available.
HISTORICAL_SEASONS = ["2023-24", "2024-25", "2025-26"]
HISTORICAL_DATA_BASE_URL = "https://raw.githubusercontent.com/vaastav/Fantasy-Premier-League/master/data"

# Which completed seasons the research harnesses may tune on, and which are
# held back. A change is chosen on TUNING_SEASONS; it is accepted only if its
# effect keeps the same sign when run ONCE on CONFIRMATION_SEASONS, which are
# never used to pick between variants. Looking at them while choosing turns
# them into tuning seasons, and then nothing is left to confirm against.
# Availability history (FPL-Core-Insights) starts in 2024-25, so experiments
# that depend on it have no back-season confirmation: their holdout is the
# live 2026-27 season.
#
# Uses so far: Oct 2026, backtest variant legacy_filtered (+56 on tuning,
# then +18 / -17 here) — unconfirmed, not shipped.
#                Oct 2026, seed averaging (bagged5): points not worse
#                (+23), steadier picks in both — confirmed, shipped.
#                Oct 2026, other_matches (cup/European/international load):
#                +87 [+13, +159] on tuning, then +43 / +11 here — confirmed,
#                shipped.
#                Oct 2026, ownership (selected_by_percent filled in for
#                training): +122 [+26, +216] on tuning, then +65 / +14 here
#                — confirmed, shipped.
#                Oct 2026, long-run form (ten-gameweek and season-so-far
#                averages): +102 [+9, +187] on tuning, then +42 / +19 here —
#                confirmed, shipped.
#                Nov 2026, upside_full (picks on the good-day projection),
#                a declared second look after failing tuning: huge seasons
#                0.3% / 0.2% (vs 1%), average -61 / -72 here — closed.
TUNING_SEASONS = ["2024-25", "2025-26"]
CONFIRMATION_SEASONS = ["2022-23", "2023-24"]

# XGBoost's random seed. Changing ONLY this moves a two-season backtest by up
# to ~175 points with accuracy unchanged, so the research harnesses run
# several seeds (--seeds) and report the spread; production keeps 42.
MODEL_SEED = 42

# Matches FPL doesn't show — Champions/Europa/Conference League, League Cup,
# FA Cup, and internationals — as model inputs (data_engine/other_matches.py):
# rest since the club's last other match, the next one coming, whether the
# player started it, and his international load.
#
# SHIPPED (Oct 2026, research/2026-10-other-matches): +87 [+13, +159] on the
# tuning seasons (+67, +20; 9 of 10 runs ahead), then +43 and +11 on the
# held-back 2022-23 and 2023-24 — positive in both, as pre-registered. Form in
# those games (goals, shots) was tested alongside: +81 [-4, +168], not better,
# so only the rest-and-load inputs are used.
# BUG, fixed 2026-11-15: live rows were measured from each player's LAST match
# (their kickoff_time), not the fixture being predicted, so from 15 Oct until
# then every one of these inputs described the week before. The backtest took
# them from each match's own row and was right; live now matches it
# (other_matches.match_kickoff). Found by comparing every input in training
# and live rows.
OTHER_MATCHES = True
OTHER_MATCH_COLUMNS = ["xm_days_before", "xm_days_after", "xm_count_14", "xm_started_before",
                       "xm_rested_before", "intl_apps_14", "intl_starts_14", "intl_far_14",
                       "intl_days_before"]

# Pull the points-if-60+ projection toward its position's average:
# mean + k * (projection - mean). None = off. {"k": 0.65} for one factor,
# {"k_by_pos": {1: .., 2: .., 3: .., 4: ..}} per position.
#
# TESTED (Oct 2026, research/2026-10-projection-shrink): -1 [-54, +53] on the
# tuning seasons (+20, -21), per position -21. Accuracy a little better, picks
# barely change, points don't move. Stays off.
CONDITIONAL_SHRINK = None

# Seed averaging: train this many copies of the model, each with a different
# seed (MODEL_SEED, then MODEL_SEED + 7919, ...), and average their
# projections. 1 is a single model.
#
# SHIPPED at 5 (Oct 2026, research/2026-10-seed-averaging). Pre-registered
# as "steadier picks at no cost": across 5 run seeds the starting XI two
# independently-trained versions share rose from 75-78% to 86-88% in all
# four seasons, captain agreement from 70-81% to 81-89%, accuracy improved
# slightly everywhere, and points were not worse — +25 [-37, +92] on the
# tuning seasons, +23 [-34, +82] on the held-back ones. Costs four extra
# model fits per run.
MODEL_BAG_SIZE = 5

# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
# Time-based holdout: hold out the most recent N gameweeks as validation
# instead of a random split. FPL data is a time series — random splits let
# the model "peek" at future gameweeks during training, which inflates the
# reported accuracy. This gives an honest, if slightly worse-looking, MAE.
VALIDATION_HOLDOUT_GAMEWEEKS = 5

# A position needs at least this many 60+-minute training rows before it gets
# its own stage-2 regressor; below it, the pooled regressor is used instead.
# Guards against a badly overfit model for a thin position early in a season.
MIN_ROWS_PER_POSITION = 400

# ---------------------------------------------------------------------------
# Injury/availability dampening
# ---------------------------------------------------------------------------
# A cut for players flagged as fitness-doubtful on this many days or more
# (injury_log.py), applied at prediction time only. OFF since January 2027: a
# factor of 1 changes nothing.
#
# It was 0.85 from July 2026 and was never in a backtest. It counted days, not
# injuries, so one knock that lasted three days cost a player 15% for the rest
# of the season: 205 of 483 available players by GW19. Checked on the live
# projections for GW10-18 (research/2027-01-repeat-flags): players with the cut
# were projected 2.69 and scored 3.29 (569 player-weeks). Without it they'd
# have been projected 3.17. Those with three or more separate injuries were
# under-projected too, so counting injuries properly is no reason to keep it.
REPEAT_FLAG_THRESHOLD = 3
REPEAT_FLAG_DAMPEN_FACTOR = 1.0

# Availability in the weeks AFTER next for injured and suspended players
# (data_engine/horizon_availability.py): FPL's return dates where the news
# gives one, measured return curves where it doesn't. Off means a hard flag
# keeps a player at a tenth of his projection for the whole horizon — which
# writes off a one-match suspension for six weeks.
#
# TESTED (Oct 2026, research/2026-10-horizon-availability): no detectable
# effect. Paired branch test +4.7 [-26, +33] (2024-25 +5, 2025-26 0); full
# season -8 [-69, +41]. It changes 49-61 players' projections a week but only
# 11 of 222 weekly decisions, each worth -13 to +25: an injured player you own
# scores nothing next week under either rule, so he's benched or sold either
# way. Failed its pre-registered bar, so it stays off. The rule is sound and
# harmless; it just almost never decides anything.
HORIZON_AVAILABILITY = False

# ---------------------------------------------------------------------------
# Planning horizon
# ---------------------------------------------------------------------------
# How many gameweeks ahead to predict and optimize over. Planning only one
# gameweek ahead is how you end up buying a player for one great fixture and
# then watching him face the top three defences in a row. Six weeks is the
# usual sweet spot: far enough to see a fixture swing, near enough that form
# and team news still mean something.
HORIZON_GWS = 6

# Future gameweeks are discounted in the objective — a point next week is
# worth more than a projected point five weeks out, because the projection is
# less certain and because you can always transfer again before then.
# TESTED (Oct 2026, research/2026-10-horizon-decay): 0.95 in the simulator's
# branch test, +60 [-109, +239], +110 and -49 by season. Stays 0.85.
HORIZON_DECAY = 0.85

# ---------------------------------------------------------------------------
# Optimizer weights
# ---------------------------------------------------------------------------
# Share of a bench player's projection the optimizers count. TESTED (Oct
# 2026, research/2026-10-bench-weight): 0.06 / 0.03 / 0.01 were each no
# detectable effect in the backtest (+15 to +25, CIs spanning zero), and 0.03
# did slightly worse in the transfer-constrained simulator (-36 [-85, +11]).
# Stays 0.12. The live team's expensive bench came from the squad builder's
# HORIZON_SQUAD_WEIGHT at team creation, not from this.
BENCH_WEIGHT = 0.12
# Plan the transfers and the chips together (planner.plan_around_chips) rather
# than transfers first, so a Bench Boost week's transfers are chosen with the
# bench counting in full. On since January 2027: +3 [-40, +44] on the tuning
# seasons and +35 [-26, +94] on the held-back ones, so no detectable effect on
# points. It's live because the old order planned transfers for a team the chip
# then changed (research/2027-01-chip-aware-plan).
PLAN_AROUND_CHIPS = True
# Play a chip only in a week worth at least this many times a normal one, or
# when it would otherwise expire (chip_planner.assign). None plays it in the
# best-looking week, however little that stands out. Tested at 1.5: -33
# [-90, +24], behind in both seasons, because waiting mostly meant playing the
# chip at its deadline (research/2027-01-chip-bar). Stays None.
CHIP_BAR = None
CAPTAIN_MULTIPLIER = 1.0  # extra points added on top of base (captain scores 2x total)

# How heavily squad membership is rewarded for its whole-horizon value on top
# of this gameweek's points. horizon_points is a decayed sum over HORIZON_GWS
# (roughly 4x a single gameweek), so 0.3 makes future fixtures matter about
# as much as the coming one without letting them dominate it.
HORIZON_SQUAD_WEIGHT = 0.3

# ---------------------------------------------------------------------------
# Transfer planner (multi-gameweek MILP)
# ---------------------------------------------------------------------------
# The full player pool across a six-gameweek horizon is a far bigger integer
# program than CBC wants to prove optimal. Restricting each position to its
# best candidates costs nothing real — a midfielder outside the top 60 by
# projected points over the horizon was never going to be transferred in —
# and turns a multi-hour solve into a few seconds. Players already in your
# squad are always included regardless of where they rank.
CANDIDATE_POOL_PER_POSITION = {
    1: 20,   # GK
    2: 55,   # DEF
    3: 60,   # MID
    4: 35,   # FWD
}

# Seconds before the solver returns its best plan so far instead of continuing
# to prove optimality. A near-optimal plan delivered before the deadline beats
# a perfect one delivered after it.
SOLVER_TIME_LIMIT = 120

# A points hit (-4) is only worth taking if the transfer gains clearly MORE
# than 4 — breaking even on paper isn't worth the certainty of losing 4,
# since the projection might be wrong. The planner treats a hit as costing
# TRANSFER_HIT_COST + HIT_MARGIN when deciding whether to take one, so a hit
# only shows up when the decay-weighted gain over the horizon clears ~8.
#
# Verdict (season_sim.py, transfer-constrained, GW2-38, both seasons):
#
#     margin  2025-26   2024-25   pooled      hits taken
#     2.0        base      base     base      57   (-228 pts)
#     4.0        +154      +145     +299      32   (-128 pts)   <- shipped
#     6.0         +48        -6      +42      13    (-52 pts)   split
#
# At 2.0 the planner spent 228 points on hits across two seasons and finished
# BEHIND a policy that took none at all: it was buying hits that didn't pay
# for themselves. At 6.0 it becomes too timid and loses 2024-25. 4.0 wins both
# seasons by a similar margin, which is the bar, and is worth about four
# points a gameweek — the largest single improvement measured in this project.
#
# RE-MEASURED (Oct 2026) — that table measured a different game: a bank of 2
# in seasons that allowed 5, a solver that planned and took hits in any week
# (production only advises one, this week), and future prices leaking into
# the horizon. With those fixed, running the shipping procedure (planner.py),
# 3 seeds per season, against 4.0:
#
#     margin  2024-25   2025-26   pooled [95% CI]        verdict
#     0.0       -82       +13      -69 [-186, +48]       no detectable effect
#     2.0       -43       +44       +1  [-97, +92]       no detectable effect
#     6.0       +54        -7      +47  [-64, +155]      no detectable effect
#     no hits   +62       -19      +44  [-95, +196]      no detectable effect
#
# Nothing beats 4.0 and nothing is distinguishable from it; the direction
# flips between seasons. It stays because nothing won, not because it's proven.
HIT_MARGIN = 4.0

# The same idea for transfers that cost no points. A free transfer looks free,
# so with no margin the solver makes one every single week: there is always
# SOME player projecting 0.1 higher, and nothing in the objective to say that
# 0.1 is indistinguishable from zero. Three real costs are invisible to it —
# the option value of banking toward two transfers, the ability to react to
# team news you don't have yet, and the fact that the projected gain carries
# an error bar of about 1.3 points per player per week.
#
# So a free transfer is charged this many expected points. season_sim.py is
# the harness that decides the value — the first thing in this project able to
# measure a transfer-planner setting at all.
#
# Verdict: 0.0. A margin of 1.5 looked like a clear +96 when both seasons were
# pooled, and turned out to be a SPLIT once they were reported separately
# (-10 in 2025-26, +106 in 2024-25) — exactly the case the every-season rule
# exists to catch. And once HIT_MARGIN was corrected to 4.0 the knob stopped
# binding at all: free transfers at 0.0 and at 1.5 produce identical seasons,
# because a planner that isn't buying bad hits wasn't making marginal free
# transfers either. The churn this was written to fix was a symptom of
# underpriced hits, not of underpriced free transfers.
#
# Kept, with the objective term wired up, because it costs nothing and the
# finding is worth being able to re-run. Raise it only with new evidence.
FREE_TRANSFER_MARGIN = 0.0

# The quantile of points-given-a-start that the ceiling regressor is fit to.
# 0.80 = "a good day, not a miracle". The theory: the armband doubles one
# player, so what you want is the biggest realistic haul, not the safest
# average.
#
# TESTED TWICE, REJECTED TWICE. The column is still produced, and both
# harnesses can still race it, but nothing uses it by default.
#
#   1. backtest.py (squad rebuilt from scratch each week): 4609 vs 4617
#      across two seasons. Within noise, so not really a verdict either way.
#
#   2. season_sim.py (transfer-constrained, the real test — and the first one
#      that actually EXERCISED it, since plan_transfers previously ignored
#      the captain column entirely):
#
#         2025-26   -10      captain pts 231 vs 222
#         2024-25   -65      captain pts 302 vs 312
#         pooled    -75
#
#      Lost both seasons, which is the bar. The 2025-26 line is the
#      interesting one: captaining on upside DID earn more captain points
#      there and still lost overall, because valuing the armband on ceiling
#      also pulls high-variance players into the squad and the squad lost
#      more than the armband gained.
#
# The one test not yet run is the decoupled version: choose the squad on the
# mean, then pick the captain from the finished XI on the ceiling. That would
# separate the two effects the run above conflates. 2024-25 argues against it
# (captain points fell there too), so it is not obviously worth the work.
CAPTAIN_QUANTILE = 0.80

# Older training seasons are down-weighted by this factor per season of
# age (current season = 1.0, newest past season = 0.7, the one before
# 0.49, ...). Every gameweek WITHIN a season keeps equal weight — this is
# season-level recency only, not within-season, on purpose. 1.0 disables
# it. backtest.py's `recency` variant is the A/B.
# Verdict (backtest, GW2-38, 2024-25 + 2025-26, --augment): season-level
# recency weighting scored 4559 vs 4617 for equal weighting — it lost
# both seasons. Kept as backtest.py's `recency` variant. 1.0 = disabled.
RECENCY_SEASON_DECAY = 1.0

# Set-piece duty features (setpiece_data.py): who takes the penalties, free
# kicks and corners, encoded as 1/order with 0 for everyone else. Penalty
# takers in this season's data average 5.28 pts/90 against 4.32 for
# non-takers, and the model has never been shown any of it.
#
# Left out originally because the vaastav training archive has no set-piece
# columns, which would have meant a feature that exists at prediction time
# and not at training time. olbauday/FPL-Core-Insights publishes the same
# fields per gameweek for 2024-25 and 2025-26, which removes that objection.
# 2023-24 is not covered and gets zeros.
#
# Verdict (backtest.py, GW2-38, both seasons, --augment): REJECTED.
#
#     variant     2024-25   2025-26   pooled      MAE          rank-r
#     production     2337      2280     4617   1.087/0.992   .653/.716
#     setpiece       2309      2246     4555   1.084/0.991   .654/.716
#
# Lost both seasons. The important column is MAE, not points: it is identical
# to three decimals, and so is rank correlation. The model is not using these
# features at all, so the -62 is tree-structure noise rather than active harm.
#
# Why the raw +22% didn't survive: it was confounded by quality. Penalty
# takers are good players, and the model already knows they are good — their
# penalty income is sitting in their own xG, threat, bps and points averages,
# which are already features. "He is the designated taker" adds almost no
# information once you have seen what he actually scores.
#
# The case this does NOT test is the one worth wanting: a player who has just
# INHERITED the job, whose history cannot show it yet. That is a handful of
# players a season, and isolating it needs a change-detection feature (duty
# this week that he did not have last week) rather than the duty itself.
# Worth trying if someone wants to; the data and the join are already here.
#
# Kept wired up and off, per the convention for rejected ideas in this file.
ATTACH_SETPIECE = False

# Tilt the transfer objective toward players the field doesn't own, by
# multiplying expected points by (1 + w * (1 - ownership)).
#
# The theory is sound and is NOT about expected points: your edge over a rival
# is your score minus theirs, so points you both scored cancel. A haul from a
# 70%-owned player keeps you level; the same haul from a 5%-owned player gains
# places. It buys rank variance, which is what you want when behind.
#
# Verdict (season_sim.py, both seasons): REJECTED at every weight tried.
#
#     weight   NET points   differential points
#     0.0            4183                  2951
#     0.2            4003 (-180)           2933 (-18)
#     0.5            3902 (-281)           3053 (+102)
#
# w=0.2 is strictly dominated: it loses 180 real points AND ends up with
# FEWER differential points than not tilting at all. w=0.5 does buy
# differential points, at an exchange rate of about 2.75 real points for each
# one — far too expensive to be worth taking.
#
# Those numbers were CONFOUNDED, and the confound turned out to be most of
# the effect. The tilt scales every value in the objective while the hit
# margin is a fixed quantity in those same units, so tilting quietly makes
# hits look cheaper: w=0.5 took 77 hits (-308 points) against baseline's 32
# (-128). Re-run with hits banned on both sides, which prices them equally:
#
#     policy              2025-26   2024-25   pooled   differential pts
#     no_hits                1927      2023     3950               2746
#     w=0.5, no hits         1858      2150     4008 (+58)         2917 (+171)
#
# So cleanly measured the tilt is roughly points-NEUTRAL — a split, losing
# 2025-26 by 69 and winning 2024-25 by 127 — while reliably buying 171
# differential points. Not the -281 disaster the first run showed; that was
# mostly the mispriced hits.
#
# Still 0.0 by default, because a split is a rejection by this project's
# standard and because points-neutral is not a reason to add complexity.
#
# But this is the one rejected idea here worth reconsidering BY SITUATION
# rather than for good. Roughly zero expected cost in exchange for rank
# variance is exactly the trade you want when you are behind and need to
# catch someone, and exactly the trade you do not want when you are ahead and
# protecting a lead. If it is ever turned on, it should also scale the hit
# margin by the same factor, or it will go hit-happy again.
DIFFERENTIAL_WEIGHT = 0.0

# Which mini-league the rival view analyses (rivals.py). None auto-picks the
# smallest classic league you're in, which is almost always the one you were
# actually invited to rather than the huge auto-joined ones (overall, your
# country, your club). Set an id to pin it.
RIVAL_LEAGUE_ID = None

# Betting-odds fixture features (odds_data.py) were joined onto training
# rows and tested: 4585 vs 4617, a split (helped 2025-26 +20, hurt
# 2024-25 -52). Rejected — the model's existing rolling xG/xGC and
# team-strength features already carry most of that signal, so the odds
# columns mostly added noise. The join is off unless this is set True
# (backtest.py's `odds` variant sets it); odds_data.py is otherwise unused.
#
# RE-TESTED 2026-09-23, after Variant.context was added so the join is live
# while rows are built. Suspicion at the time was that the original verdict
# had raced neutral constants. It reproduced EXACTLY — 4585 pooled, +20 and
# -52 by season — so the original verdict was sound and that suspicion was
# wrong. Recorded because a re-test that changes nothing is still evidence.
#
# Worth knowing for anyone tempted to try again: the model does use these
# columns when they are present (about 11% of stage-2 gain between them,
# odds_team_xg alone ranking alongside threat_avg_3). They are not ignored —
# they are used, and the squad still scores slightly worse. That is the
# stronger form of the rejection: bookmaker odds genuinely are informative
# about matches, and this model already extracts that information from
# rolling xG, xGC and team strength.
#
# RE-MEASURED (Oct 2026), 5 seeds per season on the corrected harness: +15
# pooled, 95% CI [-82, +107] (-15 in 2024-25, +31 in 2025-26). No detectable
# effect — so "rejected" was always stronger than one seed could support. It
# stays off: it adds a data dependency and shows no gain.
ATTACH_ODDS = False


# The shipped other-matches inputs join the model's inputs (defined above,
# after FEATURE_COLUMNS, so this has to come last).
if OTHER_MATCHES:
    FEATURE_COLUMNS = FEATURE_COLUMNS + [c for c in OTHER_MATCH_COLUMNS if c not in FEATURE_COLUMNS]
if TRANSFER_FLOW_FEATURE and "transfer_flow" not in FEATURE_COLUMNS:
    FEATURE_COLUMNS = FEATURE_COLUMNS + ["transfer_flow"]
if LONG_FORM_FEATURE:
    FEATURE_COLUMNS = FEATURE_COLUMNS + [c for c in LONG_FORM_COLUMNS if c not in FEATURE_COLUMNS]
