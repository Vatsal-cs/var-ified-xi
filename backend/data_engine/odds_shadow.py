"""
File: odds_shadow.py
Path: var-ified-xi/backend/data_engine/odds_shadow.py

A second projection for the coming gameweek, run in shadow this season
(research/2026-12-odds-shadow/PREREGISTRATION.md). It starts from the model's
projection and re-shares each team's expected goals and assists between its
players using bookmakers' player odds: who scores, not how many. The team's
total stays where the players' own season rates put it, because team-level
odds have twice failed to beat the model's team ratings.

Per match, for each team:
    goal odds   lambda = -ln(1 - p), p = median over bookmakers of 1/price
    odds side   u = s * lambda        (s = the model's chance of 60+ minutes)
    rate side   r = s * xG per 90     (season to date, before this gameweek)
    pool        players with odds, a projection and 270+ season minutes
    shift       u scaled so the pool sums to sum(r), minus r
Same for assists. Points shift = goal points x goal shift + 3 x assist shift.

Nothing here changes a pick. Saved to data/deadline/<season>/gwNN_shadow.json.gz.

    python -m data_engine.odds_shadow                     # coming gameweek, after main.py
    python -m data_engine.odds_shadow --backfill 12 13 14 # rebuilt from saved files and commits
"""

import argparse
import gzip
import json
import logging
import math
import re
import statistics
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import FPL_BASE_URL  # noqa: E402
from data_engine import deadline_snapshot, fetch_data  # noqa: E402

logger = logging.getLogger(__name__)

REPO = Path(__file__).resolve().parents[2]
TEAM_FILE = "frontend/public/optimized_team.json"

GOAL_POINTS = {1: 6, 2: 6, 3: 5, 4: 4}
ASSIST_POINTS = 3
POSITIONS = {"GK": 1, "DEF": 2, "MID": 3, "FWD": 4}
MAX_PROB = 0.95
MIN_MINUTES = 270
MIN_POOL = 3
GOAL_MARKET = "player_goal_scorer_anytime"
ASSIST_MARKET = "player_assists"

# The Odds API's club names -> FPL's, after normalise().
TEAM_ALIASES = {
    "afc bournemouth": "bournemouth",
    "brighton and hove albion": "brighton",
    "brighton hove albion": "brighton",
    "manchester city": "man city",
    "manchester united": "man utd",
    "newcastle united": "newcastle",
    "nottingham forest": "nottm forest",
    "tottenham hotspur": "spurs",
    "tottenham": "spurs",
    "wolverhampton wanderers": "wolves",
    "west ham united": "west ham",
    "leeds united": "leeds",
    "ipswich town": "ipswich",
    "coventry city": "coventry",
    "hull city": "hull",
    "leicester city": "leicester",
    "sheffield united": "sheffield utd",
    "luton town": "luton",
    "norwich city": "norwich",
    "west bromwich albion": "west brom",
    "stoke city": "stoke",
    "swansea city": "swansea",
    "cardiff city": "cardiff",
    "birmingham city": "birmingham",
    "derby county": "derby",
    "queens park rangers": "qpr",
}


# Letters that Unicode doesn't split into a base letter plus an accent.
_LETTERS = str.maketrans({"ø": "o", "Ø": "O", "æ": "ae", "Æ": "Ae", "ß": "ss", "đ": "d",
                          "Đ": "D", "ł": "l", "Ł": "L", "ı": "i", "œ": "oe", "Œ": "Oe",
                          "þ": "th", "ð": "d"})


def normalise(text: str) -> str:
    """Lower case, accents dropped, punctuation removed, single spaces."""
    text = unicodedata.normalize("NFKD", (text or "").translate(_LETTERS))
    text = "".join(c for c in text if not unicodedata.combining(c)).lower()
    text = text.replace("-", " ").replace(".", " ").replace("'", "").replace("’", "")
    text = re.sub(r"[^a-z ]", "", text)
    return " ".join(text.split())


def team_id(odds_name: str, teams: list):
    """FPL team id for an Odds API club name, or None."""
    def canon(name):
        name = normalise(name)
        return TEAM_ALIASES.get(name, name)

    key = canon(odds_name)
    by_name = {canon(t["name"]): t["id"] for t in teams}
    if key in by_name:
        return by_name[key]
    starts = [tid for name, tid in by_name.items() if key.startswith(name + " ")]
    return starts[0] if len(starts) == 1 else None


def match_player(description: str, candidates: list):
    """FPL id of the player an odds line names, among one match's players.

    candidates: dicts with id, first_name, second_name, web_name. Tries the
    full name, then the web name, then the odds name's words all inside his
    full name with the surname matching, then a unique surname. None when
    no rule gives exactly one player."""
    want = normalise(description)
    words = set(want.split())
    last = want.split()[-1] if want else ""
    people = []
    for c in candidates:
        full = normalise(f"{c.get('first_name', '')} {c.get('second_name', '')}")
        people.append((c["id"], full, set(full.split()), normalise(c.get("web_name", ""))))
    rules = (
        lambda full, fw, web: full == want,
        lambda full, fw, web: web == want,
        lambda full, fw, web: words <= fw and full.split()[-1:] == [last],
        lambda full, fw, web: words <= fw and len(words) > 1,
        lambda full, fw, web: full.split()[-1:] == [last] and len(words) > 1,
        lambda full, fw, web: web and web.split()[-1] == last,
        # The bookmaker uses a longer legal name ("Carlos Baleba Noom Quomah").
        lambda full, fw, web: len(fw) > 1 and fw <= words,
        # Spacing differs ("Gannondoak" / "Gannon-Doak").
        lambda full, fw, web: want.replace(" ", "") in (full.replace(" ", ""), web.replace(" ", "")),
    )
    for rule in rules:
        hits = {pid for pid, full, fw, web in people if rule(full, fw, web)}
        if len(hits) == 1:
            return hits.pop()
        if len(hits) > 1:
            return None
    return None


def to_lambda(p: float) -> float:
    """Expected count from the chance of at least one (Poisson)."""
    return -math.log(1 - min(max(p, 0.0), MAX_PROB))


def event_probabilities(event: dict) -> dict:
    """{description: {"goal": [p per bookmaker], "assist": [p]}} for one match."""
    out = {}
    for book in event.get("bookmakers", []):
        for market in book.get("markets", []):
            for o in market.get("outcomes", []):
                name, price = o.get("description"), o.get("price")
                if not name or not price or price <= 1:
                    continue
                if market["key"] == GOAL_MARKET and o.get("name") == "Yes":
                    out.setdefault(name, {}).setdefault("goal", []).append(1 / price)
                elif (market["key"] == ASSIST_MARKET and o.get("name") == "Over"
                      and float(o.get("point", 0.5)) == 0.5):
                    out.setdefault(name, {}).setdefault("assist", []).append(1 / price)
    return out


def team_shift(players: list, lam_key: str, rate_key: str) -> dict:
    """{player id: expected-count shift} for one team in one match.

    players: dicts with id, s, minutes, rate_key and (if priced) lam_key.
    The pool's total is kept; only its share between players moves."""
    pool = [p for p in players
            if p.get(lam_key) is not None and p.get("minutes", 0) >= MIN_MINUTES]
    if len(pool) < MIN_POOL:
        return {}
    u = {p["id"]: p["s"] * p[lam_key] for p in pool}
    r = {p["id"]: p["s"] * p[rate_key] for p in pool}
    total_u, total_r = sum(u.values()), sum(r.values())
    if total_u <= 0 or total_r <= 0:
        return {}
    return {pid: u[pid] * total_r / total_u - r[pid] for pid in u}


def season_rates(live_by_gw: dict, before_gw: int) -> dict:
    """{player id: {"minutes", "xg90", "xa90"}} from every gameweek before before_gw."""
    tot = {}
    for gw, live in live_by_gw.items():
        if gw >= before_gw:
            continue
        for el in live.get("elements", []):
            st = el.get("stats", {})
            t = tot.setdefault(el["id"], [0.0, 0.0, 0.0])
            t[0] += float(st.get("minutes") or 0)
            t[1] += float(st.get("expected_goals") or 0)
            t[2] += float(st.get("expected_assists") or 0)
    return {pid: {"minutes": m, "xg90": g * 90 / m if m else 0.0, "xa90": a * 90 / m if m else 0.0}
            for pid, (m, g, a) in tot.items()}


def build_shadow(gameweek: int, team: dict, odds: dict, fpl_view: dict,
                 names: dict, rates: dict) -> dict:
    """The shadow projection for one gameweek.

    team: optimized_team.json as committed before the deadline (projections).
    odds: the gwNN_odds file. fpl_view: the gwNN_fpl file (each player's club
    at the deadline). names: {id: {first_name, second_name, web_name}}.
    rates: season_rates() before this gameweek."""
    club = {p["id"]: p["team"] for p in fpl_view["players"]}
    projections = {p["player_id"]: p for p in team["projections"]}
    by_team = {}
    for pid in projections:
        if pid in club:
            by_team.setdefault(club[pid], []).append(pid)

    goal_shift, assist_shift = {}, {}
    unmatched, matched, priced_matches = [], 0, 0
    for event in odds.get("events", []):
        sides = [team_id(event.get("home_team", ""), fpl_view["teams"]),
                 team_id(event.get("away_team", ""), fpl_view["teams"])]
        if None in sides:
            logger.warning("Unknown club in %s v %s; match skipped.",
                           event.get("home_team"), event.get("away_team"))
            continue
        priced_matches += 1
        candidates = [{"id": p["id"], **names.get(p["id"], {})}
                      for p in fpl_view["players"] if p["team"] in sides]
        probs = {}
        for desc, markets in event_probabilities(event).items():
            pid = match_player(desc, candidates)
            if pid is None:
                unmatched.append(desc)
                continue
            matched += 1
            for k, ps in markets.items():
                probs.setdefault(pid, {}).setdefault(k, []).extend(ps)
        for side in sides:
            rows = []
            for pid in by_team.get(side, []):
                rate = rates.get(pid, {"minutes": 0, "xg90": 0.0, "xa90": 0.0})
                row = {"id": pid, "s": float(projections[pid].get("start_probability") or 0),
                       **rate}
                for k in ("goal", "assist"):
                    if probs.get(pid, {}).get(k):
                        row[f"lam_{k}"] = to_lambda(statistics.median(probs[pid][k]))
                rows.append(row)
            for pid, v in team_shift(rows, "lam_goal", "xg90").items():
                goal_shift[pid] = goal_shift.get(pid, 0.0) + v
            for pid, v in team_shift(rows, "lam_assist", "xa90").items():
                assist_shift[pid] = assist_shift.get(pid, 0.0) + v

    players = []
    for pid, p in projections.items():
        et = POSITIONS.get(p.get("position"), 3)
        g, a = goal_shift.get(pid, 0.0), assist_shift.get(pid, 0.0)
        shift = GOAL_POINTS[et] * g + ASSIST_POINTS * a
        model = float(p.get("next") or 0)
        players.append({
            "player_id": pid, "name": p.get("name"), "element_type": et,
            "team": p.get("team"), "now_cost": round(float(p.get("cost_m") or 0) * 10),
            "model": round(model, 3), "shadow": round(max(0.0, model + shift), 3),
            "goal_shift": round(g, 4), "assist_shift": round(a, 4),
        })
    return {
        "gameweek": gameweek,
        "projections_generated_at": team.get("generated_at"),
        "odds_saved_at": odds.get("saved_at"),
        "matches_priced": priced_matches,
        "odds_lines_matched": matched,
        "odds_lines_unmatched": sorted(set(unmatched)),
        "players": sorted(players, key=lambda p: -p["shadow"]),
    }


def _read_gz(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def _live(gw: int) -> dict:
    return fetch_data._get(f"{FPL_BASE_URL}/event/{gw}/live/")


def _names(bootstrap: dict) -> dict:
    return {e["id"]: {"first_name": e.get("first_name", ""), "second_name": e.get("second_name", ""),
                      "web_name": e.get("web_name", "")} for e in bootstrap["elements"]}


def _team_before(deadline: datetime) -> tuple:
    """(commit, optimized_team.json) from the last refresh committed before the deadline."""
    sha = subprocess.run(
        ["git", "log", "-1", f"--before={deadline.isoformat()}", "--format=%H", "--", TEAM_FILE],
        cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()
    if not sha:
        return None, None
    text = subprocess.run(["git", "show", f"{sha}:{TEAM_FILE}"], cwd=REPO,
                          capture_output=True, text=True, check=True).stdout
    return sha, json.loads(text)


def run(gameweek: int, team: dict, folder: Path, bootstrap: dict, now: datetime,
        live_cache: dict, extra: dict = None) -> bool:
    odds_path = folder / f"gw{gameweek:02d}_odds.json.gz"
    fpl_path = folder / f"gw{gameweek:02d}_fpl.json.gz"
    if team is None or team.get("gameweek") != gameweek:
        logger.info("No GW%d projections; shadow not built.", gameweek)
        return False
    if not odds_path.exists():
        logger.info("No GW%d odds saved; shadow not built.", gameweek)
        return False
    fpl_view = _read_gz(fpl_path) if fpl_path.exists() else {
        "players": bootstrap["elements"], "teams": bootstrap["teams"]}
    for gw in range(1, gameweek):
        if gw not in live_cache:
            live_cache[gw] = _live(gw)
    shadow = build_shadow(gameweek, team, _read_gz(odds_path), fpl_view,
                          _names(bootstrap), season_rates(live_cache, gameweek))
    shadow.update({"saved_at": now.isoformat(), **(extra or {})})
    deadline_snapshot._write(folder / f"gw{gameweek:02d}_shadow.json.gz", shadow)
    moved = sum(1 for p in shadow["players"] if p["shadow"] != p["model"])
    logger.info("Saved the GW%d odds shadow: %d matches, %d odds lines matched, %d unmatched, "
                "%d projections moved.", gameweek, shadow["matches_priced"],
                shadow["odds_lines_matched"], len(shadow["odds_lines_unmatched"]), moved)
    return True


def main(argv=None, now: datetime = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--backfill", type=int, nargs="+", metavar="GW",
                        help="rebuild these gameweeks from saved odds and committed projections")
    args = parser.parse_args(argv)
    now = now or datetime.now(timezone.utc)
    bootstrap = fetch_data.fetch_bootstrap_static(use_cache=False)
    folder = deadline_snapshot.OUT_DIR / deadline_snapshot.season_label(bootstrap)
    live_cache = {}

    if args.backfill:
        deadlines = {e["id"]: deadline_snapshot._parse(e["deadline_time"])
                     for e in bootstrap["events"] if e.get("deadline_time")}
        for gw in args.backfill:
            if deadlines.get(gw) is None or deadlines[gw] > now:
                logger.info("GW%d's deadline hasn't passed; use the normal run.", gw)
                continue
            sha, team = _team_before(deadlines[gw])
            made = team and deadline_snapshot._parse(team.get("generated_at", "9999-01-01T00:00:00+00:00"))
            if not made or made > deadlines[gw]:
                logger.info("No GW%d projections made before its deadline; skipped.", gw)
                continue
            run(gw, team, folder, bootstrap, now, live_cache,
                extra={"backfilled": True, "projections_commit": sha})
        return 0

    nd = deadline_snapshot.next_deadline(bootstrap, now)
    if nd is None:
        logger.info("No deadlines left this season.")
        return 0
    gameweek = nd[0]
    team = json.loads((REPO / TEAM_FILE).read_text())
    run(gameweek, team, folder, bootstrap, now, live_cache)
    return 0


if __name__ == "__main__":
    sys.exit(main())
