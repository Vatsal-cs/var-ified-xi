"""
File: record.py
Path: var-ified-xi/backend/data_engine/record.py

Every call the model made this season and what happened: the projections and
the eleven as they stood at each deadline, then the real points once the
gameweek is final. The lab page's screens read it (frontend/lib/record.ts).

Nothing here changes a pick. Written to frontend/public/record.json:

    players  {id: [name, position, club]}
    weeks    [{gw, deadline, saved_at, calls: [[id, expected, points, minutes]],
               xi: [[id, 1 if captain]],    points and minutes null until final
               squad_only: true}]           only on GW2-9: see below
    season_points   [[gw, points after hits, average manager]]

A week's calls are replaced by each refresh until its deadline and never after.
Before GW10 a refresh saved the fifteen picked and no one else, so those weeks
hold the squad's calls alone and stay out of the chart of every call.

    python -m data_engine.record                       # after main.py
    python -m data_engine.record --backfill 2 3 10     # rebuilt from commits
"""

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import FPL_BASE_URL, FRONTEND_PUBLIC_DIR  # noqa: E402
from data_engine import deadline_snapshot, entry_data, fetch_data, odds_shadow  # noqa: E402

logger = logging.getLogger(__name__)

RECORD_PATH = FRONTEND_PUBLIC_DIR / "record.json"


def empty(season: str) -> dict:
    return {"season": season, "players": {}, "weeks": [], "season_points": []}


def add_calls(record: dict, team: dict, squad_only: bool = False) -> bool:
    """Put one refresh's projections and eleven in the record, replacing that
    week's earlier ones. Refused unless they were made before the deadline.
    squad_only takes a refresh from before every projection was saved."""
    if squad_only and not team.get("projections"):
        team = {**team, "projections": [{**p, "next": p["predicted_points"]}
                                        for p in team["starting_xi"] + team["bench"]]}
    else:
        squad_only = False
    if not team.get("projections") or not team.get("generated_at") or not team.get("deadline"):
        return False
    if deadline_snapshot._parse(team["generated_at"]) >= deadline_snapshot._parse(team["deadline"]):
        return False
    known = {p["player_id"] for p in team["projections"]}
    if any(p["player_id"] not in known for p in team["starting_xi"]):
        return False
    for p in team["projections"]:
        details = [p["name"], p["position"], p["team"]]
        if squad_only:
            record["players"].setdefault(str(p["player_id"]), details)  # a later week's are newer
        else:
            record["players"][str(p["player_id"])] = details
    week = {
        "gw": team["gameweek"],
        "deadline": team["deadline"],
        "saved_at": team["generated_at"],
        "calls": [[p["player_id"], round(float(p.get("next") or 0), 2), None, None]
                  for p in team["projections"]],
        "xi": [[p["player_id"], 1 if p.get("is_captain") else 0] for p in team["starting_xi"]],
    }
    if squad_only:
        week["squad_only"] = True
    weeks = {w["gw"]: w for w in record["weeks"]}
    weeks[week["gw"]] = week
    record["weeks"] = [weeks[gw] for gw in sorted(weeks)]
    return True


def final_gameweeks(bootstrap: dict) -> set:
    """Gameweeks whose points can't change any more, bonus included."""
    return {e["id"] for e in bootstrap["events"] if e.get("finished") and e.get("data_checked")}


def unscored(record: dict, final: set) -> list:
    return [w["gw"] for w in record["weeks"]
            if w["gw"] in final and any(c[2] is None for c in w["calls"])]


def add_results(record: dict, gameweek: int, live: dict) -> None:
    """Fill in the real points and minutes. A player FPL no longer lists got 0."""
    stats = {e["id"]: e["stats"] for e in live["elements"]}
    for week in record["weeks"]:
        if week["gw"] == gameweek:
            for call in week["calls"]:
                s = stats.get(call[0], {})
                call[2], call[3] = int(s.get("total_points") or 0), int(s.get("minutes") or 0)


def season_points(history: dict, bootstrap: dict, final: set) -> list:
    average = {e["id"]: e.get("average_entry_score") or 0 for e in bootstrap["events"]}
    return [[w["event"], w["points"] - (w.get("event_transfers_cost") or 0), average[w["event"]]]
            for w in history.get("current", []) if w["event"] in final]


def _load(season: str) -> dict:
    if RECORD_PATH.exists():
        record = json.loads(RECORD_PATH.read_text())
        if record.get("season") == season:
            return record
    return empty(season)


def _save(record: dict) -> None:
    # One line a week, so a refresh shows up as a small diff.
    dump = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    weeks = ",\n".join(dump(w) for w in record["weeks"])
    RECORD_PATH.write_text(
        f'{{"season":{dump(record["season"])},\n"players":{dump(record["players"])},\n'
        f'"season_points":{dump(record["season_points"])},\n"weeks":[\n{weeks}\n]}}\n')


def main(argv=None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--backfill", type=int, nargs="+", metavar="GW",
                        help="rebuild these gameweeks from the last refresh committed before each deadline")
    args = parser.parse_args(argv)
    now = datetime.now(timezone.utc)
    bootstrap = fetch_data.fetch_bootstrap_static(use_cache=False)
    record = _load(deadline_snapshot.season_label(bootstrap))
    team = json.loads((odds_shadow.REPO / odds_shadow.TEAM_FILE).read_text())

    deadlines = {e["id"]: deadline_snapshot._parse(e["deadline_time"]) for e in bootstrap["events"]}
    for gw in args.backfill or []:
        if deadlines[gw] > now:
            logger.info("GW%d's deadline hasn't passed; use the normal run.", gw)
            continue
        _, then = odds_shadow._team_before(deadlines[gw])
        if then and not then.get("deadline"):  # not saved before GW8
            then["deadline"] = deadlines[gw].isoformat().replace("+00:00", "Z")
        if not then or then.get("gameweek") != gw or not add_calls(record, then, squad_only=True):
            logger.info("No GW%d projections made before its deadline; skipped.", gw)

    # A file from a run that failed part-way is last week's: leave it alone.
    if deadlines.get(team.get("gameweek"), now) > now:
        add_calls(record, team)

    final = final_gameweeks(bootstrap)
    for gw in unscored(record, final):
        add_results(record, gw, fetch_data._get(f"{FPL_BASE_URL}/event/{gw}/live/"))
        logger.info("GW%d's points are in.", gw)

    entry = (team.get("team") or {}).get("entry_id")
    if entry:
        record["season_points"] = season_points(entry_data.fetch_entry_history(entry), bootstrap, final)

    _save(record)
    logger.info("Record: %d gameweeks, %d calls.", len(record["weeks"]),
                sum(len(w["calls"]) for w in record["weeks"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
