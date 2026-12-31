"""
Replays the news agent on past gameweeks (PREREGISTRATION.md): what the reader
flagged on the eve of each deadline, and what the agent made of it.

    python research/2026-12-news-agent/replay.py run <shard> <shards> <out.json> [<first gw> <last gw>]
    python research/2026-12-news-agent/replay.py score <out.json> [...]

Needs GEMINI_API_KEY, so it runs in GitHub Actions (news-check.yml, mode replay).
The agent has been rebuilt since: check out 3c554d0 to repeat these.
"""

import json
import logging
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from data_engine import news_agent, team_news          # noqa: E402

GAMEWEEKS = range(9, 18)        # the first test; the second is 5 8
CASES = 60
SEED = 20261230
STOP_AFTER = 100 * 60           # seconds; a stuck free tier shouldn't hold the job
FPL = "https://fantasy.premierleague.com/api/"


def _get(path):
    r = requests.get(FPL + path, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    return r.json()


def _utc(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00"))


def _cutoff(deadline):
    """Old Google News stories carry only a day, stamped 08:00 UTC, so one from
    after kickoff looks like the morning's. Nothing from deadline day is used."""
    return deadline.replace(hour=0, minute=0, second=0, microsecond=0)


def load():
    boot = _get("bootstrap-static/")
    live = {w: {x["id"]: x["stats"] for x in _get(f"event/{w}/live/")["elements"]} if w > 0 else {}
            for w in range(GAMEWEEKS[0] - 5, GAMEWEEKS[-1] + 1)}
    teams, kick, match = {t["id"]: t["name"] for t in boot["teams"]}, {}, {}
    for f in _get("fixtures/"):
        if f["event"] and f["kickoff_time"]:
            for team, words in ((f["team_h"], f"home vs {teams[f['team_a']]}"), (f["team_a"], f"away at {teams[f['team_h']]}")):
                kick.setdefault((team, f["event"]), []).append(_utc(f["kickoff_time"]))
                match[(team, f["event"])] = f"{words}, {f['kickoff_time'][:16].replace('T', ' ')} UTC"
    return boot, live, kick, match


def flagged_in(gw, boot, live, kick, match):
    """The reader's flagged calls on that gameweek's regular starters."""
    deadline = _utc(next(e["deadline_time"] for e in boot["events"] if e["id"] == gw))
    team_news._as_of[0] = _cutoff(deadline)
    teams = {t["id"]: t["name"] for t in boot["teams"]}
    clubs = {}
    for e in boot["elements"]:
        last = [w for w in range(gw - 4, gw)]
        starts = sum(live[w].get(e["id"], {}).get("starts", 0) for w in last)
        if starts < 3 or (e["team"], gw) not in kick:
            continue
        seen = [k for w in range(gw - 5, gw) if live[w].get(e["id"], {}).get("minutes", 0)
                for k in kick.get((e["team"], w), []) if k < team_news._now()]
        clubs.setdefault(e["team"], {"club": teams[e["team"]], "fixture": match[(e["team"], gw)], "players": []})["players"].append({
            "player_id": e["id"], "name": f"{e['first_name']} {e['second_name']}", "known_as": e["web_name"],
            "position": "", "last_played": max(seen) if seen else None,
            "minutes": [live[w].get(e["id"], {}).get("minutes", 0) for w in range(gw - 5, gw)], "fpl": "unknown"})
    clubs = sorted(clubs.values(), key=lambda c: c["club"])
    players = {p["player_id"]: p for c in clubs for p in c["players"]}
    # Club searches only: a search per player for every regular would be ~1,500.
    for_reader = team_news.headlines
    team_news.headlines = lambda club, players=(): for_reader(club)
    try:
        news = team_news.fetch(clubs, gw, deadline.isoformat())
    finally:
        team_news.headlines = for_reader
    out = []
    for i in news["items"]:
        if i["status"] in team_news.CHECKED and i.get("source_url") and i["player_id"] in players:
            s = live[gw].get(i["player_id"], {})
            out.append({"gw": gw, "item": i, "player": players[i["player_id"]], "deadline": deadline,
                        "fixture": next(c["fixture"] for c in clubs if players[i["player_id"]] in c["players"]),
                        "started": int(s.get("starts", 0) > 0), "minutes": s.get("minutes", 0)})
    print(f"GW{gw}: {len(players)} regulars, {len(out)} flagged, failed: {news['failed_clubs']}", flush=True)
    return out


def reader_chance(item):
    if item["status"] == "out":
        return 0.02
    return (50 if item.get("start_chance") is None else item["start_chance"]) / 100


def run(shard, shards, path):
    began = time.monotonic()
    boot, live, kick, match = load()
    cases = []
    for gw in list(GAMEWEEKS)[shard::shards]:
        cases += flagged_in(gw, boot, live, kick, match)
    random.Random(SEED).shuffle(cases)
    lessons, rows = news_agent.lessons_of(news_agent.playbook()), []
    for c in cases[:CASES // shards]:
        if time.monotonic() - began > STOP_AFTER:
            print("out of time", flush=True)
            break
        team_news._as_of[0] = _cutoff(c["deadline"])
        row = {"gw": c["gw"], "name": c["player"]["known_as"], "club": c["item"]["club"], "read": c["item"]["status"],
               "headline": c["item"]["source_title"], "reader": reader_chance(c["item"]),
               "started": c["started"], "minutes": c["minutes"]}
        try:
            check = news_agent.investigate(news_agent.Case(c["item"], c["player"], c["fixture"], c["deadline"]), lessons)
            stands = check["verdict"] == "unresolved"
            row.update({k: check[k] for k in ("verdict", "status", "belief", "trail", "evidence")},
                       own=check["start_chance"] / 100, agent=row["reader"] if stands else check["start_chance"] / 100)
        except Exception as e:
            row["error"] = str(e)[:200]
        rows.append(row)
        print(f"  GW{row['gw']} {row['name']}: {row['read']} {row['reader']:.2f} -> {row.get('status')} "
              f"{row.get('agent', -1):.2f} ({row.get('verdict') or row.get('error')}), started {row['started']}", flush=True)
        Path(path).write_text(json.dumps(rows, indent=1, ensure_ascii=False))
        time.sleep(news_agent.PAUSE)


def score(paths):
    rows = [r for p in paths for r in json.loads(Path(p).read_text())]
    done = [r for r in rows if "error" not in r]
    print(f"{len(rows)} cases, {len(rows) - len(done)} failed; {sum(r['started'] for r in done)} of {len(done)} started")
    brier = lambda k, rs=done: sum((r[k] - r["started"]) ** 2 for r in rs) / len(rs)
    print(f"Brier: reader {brier('reader'):.3f}, agent {brier('agent'):.3f}; agent's own chance, rules off {brier('own'):.3f}")
    rng, diffs = random.Random(SEED), []
    for _ in range(5000):
        rs = [rng.choice(done) for _ in done]
        diffs.append(brier("agent", rs) - brier("reader", rs))
    diffs.sort()
    print(f"agent - reader: {brier('agent') - brier('reader'):+.3f} [{diffs[125]:+.3f}, {diffs[4875]:+.3f}]")
    for v in ("milder", "confirmed", "harsher", "unresolved"):
        rs = [r for r in done if r["verdict"] == v]
        print(f"  {v}: {len(rs)}, started {sum(r['started'] for r in rs)}")
    for s in team_news.CHECKED:
        rs = [r for r in done if r["read"] == s]
        if rs:
            print(f"  reader said {s}: {len(rs)}, started {sum(r['started'] for r in rs)}, "
                  f"Brier reader {brier('reader', rs):.3f}, agent {brier('agent', rs):.3f}")
    milder = [r for r in done if r["verdict"] == "milder"]
    if min(r["gw"] for r in rows) >= 9:
        ok = (len(done) >= 30, brier("agent") < brier("reader"),
              len(milder) >= 8 and sum(r["started"] for r in milder) >= 0.6 * len(milder))
        print("first bar:", ok, "PASS" if all(ok) else "FAIL")
    moved = [r for r in done if abs(r["agent"] - r["reader"]) >= 0.145]
    nearer = sum(abs(r["agent"] - r["started"]) < abs(r["reader"] - r["started"]) for r in moved)
    ok = (len(done) >= 20, brier("agent") < brier("reader"), nearer > len(moved) - nearer)
    print(f"moved 15+ points: {len(moved)}, {nearer} toward what happened\nsecond bar:", ok, "PASS" if all(ok) else "FAIL")


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    if sys.argv[1] == "run":
        if len(sys.argv) > 5 and sys.argv[5]:
            GAMEWEEKS = range(int(sys.argv[5]), int(sys.argv[6]) + 1)
            CASES = 60 if GAMEWEEKS[0] == 9 else 200     # the second test takes every flagged case
        run(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
    else:
        score(sys.argv[2:])
