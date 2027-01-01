"""Did the cut for often-flagged players make the live projections worse?

    cd backend && venv/bin/python research/2027-01-repeat-flags/check.py [last gameweek]

Takes the last plan saved before each deadline (from git), splits its
projections by whether the 15% cut applied, and compares them with the points
scored. Players flagged at the time are left out: FPL's own chance of playing
covers them. Only projections of 2 or more count, so squad fillers don't.
"""
import json
import random
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import config                                                       # noqa: E402
from data_engine import fetch_data                                  # noqa: E402

ROOT = config.BACKEND_ROOT.parent
PLAN = "frontend/public/optimized_team.json"
DAYS, CUT, SEASON, SAME_INJURY = 3, 0.85, "2026-08-01", 7


def git(*args):
    return subprocess.check_output(["git", *args], text=True, cwd=ROOT)


def injuries(entries):
    """Separate injuries this season: flagged days over a week apart."""
    days = [date.fromisoformat(e["date"]) for e in entries if e["date"] >= SEASON]
    return sum(1 for i, d in enumerate(days) if i == 0 or (d - days[i - 1]).days > SAME_INJURY)


def main(last_gw=18):
    boot = fetch_data.fetch_bootstrap_static()
    deadline = {e["id"]: e["deadline_time"][:19] for e in boot["events"]}
    log = json.loads(config.INJURY_LOG_PATH.read_text())
    points = defaultdict(int)
    for pid, h in fetch_data.fetch_all_player_histories([p["id"] for p in boot["elements"]]).items():
        for r in h["history"] if isinstance(h, dict) else h:
            points[int(pid), r["round"]] += r["total_points"]

    plans = {}
    for commit in git("log", "--format=%h", "--", PLAN).split():
        try:
            d = json.loads(git("show", f"{commit}:{PLAN}"))
        except (json.JSONDecodeError, subprocess.CalledProcessError):
            continue
        gw = d.get("gameweek")
        if gw and gw <= last_gw and gw not in plans and isinstance(d.get("projections"), list) \
                and d["generated_at"][:19] < deadline[gw]:
            plans[gw] = d

    groups = defaultdict(lambda: defaultdict(list))
    for gw, d in plans.items():
        day = d["generated_at"][:10]
        for p in d["projections"]:
            seen = [e for e in log.get(str(p["player_id"]), []) if e["date"] <= day]
            if p["next"] < 2 or (seen and seen[-1]["date"] == day):
                continue
            pair = (p["next"], points[p["player_id"], gw])
            if len(seen) < DAYS:
                groups["no cut"][gw].append(pair)
                continue
            groups["cut"][gw].append(pair)
            groups["cut, 3+ injuries" if injuries(seen) >= 3 else "cut, 1-2 injuries"][gw].append(pair)

    print("gameweeks", sorted(plans))
    random.seed(1)
    for name, weeks in sorted(groups.items()):
        rows = [x for w in weeks.values() for x in w]
        said, got = (sum(x[i] for x in rows) / len(rows) for i in (0, 1))
        boots = []
        for _ in range(4000):
            pick = [x for w in random.choices(list(weeks.values()), k=len(weeks)) for x in w]
            boots.append(sum(b - a for a, b in pick) / len(pick))
        boots.sort()
        extra = f"  without the cut {said / CUT:.2f}" if name != "no cut" else ""
        print(f"{name:18} {len(rows):5}  projected {said:.2f}  scored {got:.2f}  "
              f"miss {got - said:+.2f} [{boots[100]:+.2f}, {boots[3899]:+.2f}]{extra}")


if __name__ == "__main__":
    main(*(int(a) for a in sys.argv[1:]))
