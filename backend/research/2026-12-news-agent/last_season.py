"""
The rebuilt news agent on 2025-26 (PREREGISTRATION-2.md): the calls the reader
flagged as doubtful or a rotation risk on the eve of each deadline, judged by
the agent, the first agent, and the agent with no news at all.

    python research/2026-12-news-agent/last_season.py run <shard> <shards> <out.json> <first gw> <last gw>
    python research/2026-12-news-agent/last_season.py score <out.json> [...]

Needs GEMINI_API_KEY, so it runs in GitHub Actions (news-check.yml, mode last-season).
"""

import json
import logging
import random
import sys
import time
from datetime import timedelta
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE)]
import agent_v1                                             # noqa: E402
import config                                               # noqa: E402
from data_engine import availability_data, historical_data, news_agent, team_news      # noqa: E402

SEASON = "2025-26"
SEED = 20261231
STOP_AFTER = 110 * 60           # seconds; the job has 130 minutes


def load() -> dict:
    """Every player's every league match, with names, opponents and FPL's flags."""
    def table(name):
        return pd.read_csv(StringIO(historical_data._fetch_csv_text(
            f"{config.HISTORICAL_DATA_BASE_URL}/{SEASON}/{'gws/' if name == 'merged_gw' else ''}{name}.csv",
            historical_data._season_cache_path(SEASON, name))), low_memory=False)
    rows = table("merged_gw").drop_duplicates(["element", "fixture"])
    rows["kickoff"] = pd.to_datetime(rows["kickoff_time"], utc=True)
    rows["opponent"] = rows["opponent_team"].map(table("teams").set_index("id")["name"])
    flags = availability_data.fetch_season_availability(SEASON)
    return {"rows": rows, "known_as": table("players_raw").set_index("id")["web_name"].to_dict(),
            "flags": flags.set_index(["element", "round"]).to_dict("index")}


def fpl_flag(data: dict, element: int, gw: int) -> tuple:
    """FPL's own words and chance for him before this deadline."""
    f = data["flags"].get((element, gw)) or {}
    if f.get("status", "a") == "a":
        return "no injury flag", 100
    chance = f["chance_of_playing"]
    return str(f.get("news") or "flagged"), 0 if pd.isna(chance) else int(chance)


def regulars(data: dict, gw: int) -> tuple:
    """(clubs for the reader, {player_id: what happened}, the deadline) for
    players who started 3 or more of their club's last 4 league matches."""
    rows = data["rows"]
    now = rows[rows["round"] == gw]
    deadline = (now["kickoff"].min() - timedelta(minutes=90)).to_pydatetime()
    clubs, truth = [], {}
    for club, his in now.groupby("team"):
        first = his.loc[his["kickoff"].idxmin()]             # a double gameweek's first match
        before = rows[(rows["team"] == club) & (rows["kickoff"] < deadline)]
        last = before.drop_duplicates("fixture").sort_values("kickoff")["fixture"].tolist()[-5:]
        players = []
        for element, r in before[before["fixture"].isin(last)].groupby("element"):
            by = r.set_index("fixture")
            real = his[(his["element"] == element) & (his["fixture"] == first["fixture"])]
            if by["starts"].reindex(last[-4:]).fillna(0).sum() < 3 or real.empty:
                continue
            seen = r[r["minutes"] > 0]["kickoff"].max()
            words, chance = fpl_flag(data, element, gw)
            players.append({"player_id": int(element), "name": r["name"].iloc[0], "position": r["position"].iloc[0],
                            "known_as": data["known_as"].get(element, r["name"].iloc[0]), "fpl": words,
                            "last_played": seen.to_pydatetime(),
                            "minutes": [int(m) for m in by["minutes"].reindex(last).fillna(0)]})
            truth[int(element)] = {"started": int(real["starts"].iloc[0] > 0), "minutes": int(real["minutes"].iloc[0]),
                                   "fpl": chance / 100}
        where = "home vs" if first["was_home"] else "away at"
        clubs.append({"club": club, "players": players,
                      "fixture": f"{where} {first['opponent']}, {first['kickoff']:%Y-%m-%d %H:%M} UTC"})
    return clubs, truth, deadline


def flagged_in(data: dict, gw: int) -> list:
    clubs, truth, deadline = regulars(data, gw)
    # Old Google News stories carry a day and no time, so nothing from deadline day.
    team_news._as_of[0] = deadline.replace(hour=0, minute=0, second=0, microsecond=0)
    everything = team_news.headlines
    team_news.headlines = lambda club, players=(): everything(club)      # by club only, or it's ~3,500 searches
    try:
        news = team_news.fetch(clubs, gw, deadline.isoformat())
    finally:
        team_news.headlines = everything
    found = {p["player_id"]: (p, c["fixture"]) for c in clubs for p in c["players"]}
    calls = [i for i in news["items"] if i.get("source_url") and i["player_id"] in found]
    print(f"GW{gw}: {len(found)} regulars, out {sum(i['status'] == 'out' for i in calls)}, "
          f"to check {sum(i['status'] in news_agent.CHECKS for i in calls)}, failed {news['failed_clubs']}", flush=True)
    return [{"gw": gw, "item": i, "player": found[i["player_id"]][0], "fixture": found[i["player_id"]][1],
             "deadline": deadline, "as_of": team_news._as_of[0], **truth[i["player_id"]]}
            for i in calls if i["status"] in news_agent.CHECKS]


def agent(c: dict, lessons: list) -> dict:
    check = news_agent.investigate(news_agent.Case(c["item"], c["player"], c["fixture"], c["deadline"]), lessons)
    return {**check, "p": None if check["verdict"] == "unresolved" else check["start_chance"] / 100}


def no_news(c: dict, lessons: list) -> dict:
    """One judgement with every story taken away: what it knows without looking."""
    case = news_agent.Case(c["item"], c["player"], c["fixture"], c["deadline"])
    case.stories = []
    reply = team_news._json_from(team_news._call_gemini(case.judge_prompt(lessons), news_agent.SYSTEM))
    return {"p": news_agent._chance(reply) / 100}


def first_agent(c: dict, lessons: list) -> dict:
    check = agent_v1.investigate(agent_v1.Case(c["item"], c["player"], c["fixture"], c["deadline"]), lessons)
    return {"verdict": check["verdict"], "p": None if check["verdict"] == "unresolved" else check["start_chance"] / 100}


ARMS = {"agent": agent, "no_news": no_news, "first_agent": first_agent}


def run(shard: int, shards: int, path: str, first: int, last: int) -> None:
    began, data, cases = time.monotonic(), load(), []
    for gw in list(range(first, last + 1))[shard::shards]:
        cases += flagged_in(data, gw)
    lessons = news_agent.lessons_of(news_agent.playbook())
    rows = [{"gw": c["gw"], "name": c["player"]["known_as"], "club": c["item"]["club"], "read": c["item"]["status"],
             "headline": c["item"]["source_title"], "started": c["started"], "minutes": c["minutes"], "fpl": c["fpl"],
             "reader": (50 if c["item"].get("start_chance") is None else c["item"]["start_chance"]) / 100}
            for c in cases]
    for arm, judge in ARMS.items():                         # the agent first: the free quota may run out
        for c, row in zip(cases, rows):
            if time.monotonic() - began > STOP_AFTER:
                print("out of time", flush=True)
                return
            team_news._as_of[0] = c["as_of"]
            try:
                found = judge(c, lessons)
                row[arm] = row["reader"] if found["p"] is None else found["p"]
                row[f"{arm}_found"] = {k: v for k, v in found.items() if k not in ("p", "read")}
            except requests.HTTPError as e:
                print(f"stopped: {e}"[:160], flush=True)
                if e.response is not None and e.response.status_code == 429:
                    return
            except Exception as e:
                row[f"{arm}_error"] = str(e)[:200]
            print(f"  {arm} GW{row['gw']} {row['name']}: {row['read']} {row['reader']:.2f} -> {row.get(arm, -1):.2f}, "
                  f"FPL {row['fpl']:.2f}, started {row['started']}", flush=True)
            Path(path).write_text(json.dumps(rows, indent=1, ensure_ascii=False, default=str))
            time.sleep(news_agent.PAUSE)


def brier(rows: list, who) -> float:
    return sum(((who(r) if callable(who) else r[who]) - r["started"]) ** 2 for r in rows) / len(rows)


def gap(rows: list, a, b) -> tuple:
    rng = random.Random(SEED)
    diffs = sorted(brier(s, a) - brier(s, b) for s in ([rng.choice(rows) for _ in rows] for _ in range(10000)))
    return f"{brier(rows, a) - brier(rows, b):+.3f} [{diffs[250]:+.3f}, {diffs[9750]:+.3f}]", diffs[9750]


def score(paths: list) -> None:
    every = [r for p in paths for r in json.loads(Path(p).read_text())]
    rows = [r for r in every if "agent" in r]
    print(f"{len(every)} cases, {len(rows)} judged, {sum(r['started'] for r in rows)} started")
    for who in ("reader", "agent", "fpl", "no_news", "first_agent"):
        has = [r for r in rows if who in r]
        if has:
            print(f"  {who}: Brier {brier(has, who):.3f} on {len(has)}"
                  + ("" if who == "agent" else f"; agent minus this {gap(has, 'agent', who)[0]}"))
    print(f"  always 40%: Brier {brier(rows, lambda r: 0.4):.3f}")
    for read in news_agent.CHECKS:
        rs = [r for r in rows if r["read"] == read]
        if rs:
            print(f"  {read}: {len(rs)}, started {sum(r['started'] for r in rs)}, reader {brier(rs, 'reader'):.3f}, "
                  f"agent {brier(rs, 'agent'):.3f}")
    for lo, hi in ((0, .1), (.1, .4), (.4, .6), (.6, .8), (.8, 1.01)):
        rs = [r for r in rows if lo <= r["agent"] < hi]
        print(f"  agent said {lo:.0%}-{min(hi, 1):.0%}: {len(rs)}, started {sum(r['started'] for r in rs)}")
    words, top = gap(rows, "agent", "reader")
    ok = (len(rows) >= 40, brier(rows, "agent") < brier(rows, "reader"), top < 0)
    print(f"agent minus reader {words}\nbar: 40 cases, lower Brier, whole interval below zero:", ok,
          "PASS" if all(ok) else "FAIL")


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    if sys.argv[1] == "run":
        run(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], int(sys.argv[5]), int(sys.argv[6]))
    else:
        score(sys.argv[2:])
