"""Odds shadow test: the one pre-registered look, after GW25 (PREREGISTRATION.md).

Each week GW12-25, each projection set (model, shadow) picks its best 15
within £100.0m; the score is the real points of its starting XI with the
captain doubled (the vice if the captain didn't play). Pass: total gain above
zero and the 95% interval's lower end above zero.

    cd backend && venv/bin/python research/2026-12-odds-shadow/evaluate.py
"""

import gzip
import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from config import FPL_BASE_URL  # noqa: E402
from data_engine import deadline_snapshot, evaluation, fetch_data, optimizer  # noqa: E402

FIRST, LAST = 12, 25
BLOCK, SEED = 2, 0
TOP = 20
OUT = Path(__file__).resolve().parent / "results.json"


def pick(players: list, col: str) -> dict:
    df = pd.DataFrame(players).rename(columns={"name": "web_name"})
    df["predicted_points"] = df[col]
    return optimizer.optimize_squad(df)


def score(sel: dict, live: dict) -> float:
    """Real points of the XI, captain doubled (vice if the captain didn't play)."""
    pts = sum(live.get(i, (0, 0))[0] for i in sel["starting_ids"])
    cap = sel["captain_id"]
    if live.get(cap, (0, 0))[1] == 0 and sel.get("vice_captain_id") is not None:
        cap = sel["vice_captain_id"]
    return pts + live.get(cap, (0, 0))[0]


def top_points(players: list, col: str, live: dict, k: int) -> float:
    top = sorted(players, key=lambda p: -p[col])[:k]
    return float(np.mean([live.get(p["player_id"], (0, 0))[0] for p in top]))


def week(gw: int, folder: Path):
    path = folder / f"gw{gw:02d}_shadow.json.gz"
    if not path.exists():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as f:
        players = json.load(f)["players"]
    raw = fetch_data._get(f"{FPL_BASE_URL}/event/{gw}/live/")
    live = {e["id"]: (e["stats"]["total_points"], e["stats"]["minutes"]) for e in raw["elements"]}
    m, s = pick(players, "model"), pick(players, "shadow")
    return {
        "gameweek": gw,
        "model": score(m, live), "shadow": score(s, live),
        "xi_differs": set(m["starting_ids"]) != set(s["starting_ids"]),
        "captain_model": top_points(players, "model", live, 1),
        "captain_shadow": top_points(players, "shadow", live, 1),
        "top20_model": top_points(players, "model", live, TOP),
        "top20_shadow": top_points(players, "shadow", live, TOP),
    }


def main() -> int:
    bootstrap = fetch_data.fetch_bootstrap_static(use_cache=False)
    events = {e["id"]: e for e in bootstrap["events"]}
    if not (events.get(LAST, {}).get("finished") and events[LAST].get("data_checked")):
        print(f"GW{LAST} isn't finished and checked yet; the pre-registered look waits for it.")
        return 1
    folder = deadline_snapshot.OUT_DIR / deadline_snapshot.season_label(bootstrap)
    weeks, dropped = [], []
    for gw in range(FIRST, LAST + 1):
        w = week(gw, folder)
        (weeks if w else dropped).append(w or gw)
    diffs = np.array([w["shadow"] - w["model"] for w in weeks], dtype=float)
    draws = evaluation.block_bootstrap_totals(diffs, BLOCK, np.random.default_rng(SEED))
    lo, hi = (float(x) for x in np.percentile(draws, [2.5, 97.5]))
    total = float(diffs.sum())
    result = {
        "weeks": weeks, "dropped": dropped,
        "total_gain": total, "per_week": total / len(diffs) if len(diffs) else 0.0,
        "ci95": [lo, hi], "passed": bool(total > 0 and lo > 0),
        "weeks_xi_differs": sum(w["xi_differs"] for w in weeks),
    }
    OUT.write_text(json.dumps(result, indent=2))
    print(f"Weeks used: {len(weeks)} (dropped: {dropped or 'none'})")
    for w in weeks:
        print(f"  GW{w['gameweek']:>2}  model {w['model']:>5.0f}  shadow {w['shadow']:>5.0f}"
              f"  {'XI differs' if w['xi_differs'] else ''}")
    print(f"Total gain {total:+.0f} ({result['per_week']:+.1f} a week), 95% interval "
          f"[{lo:+.0f}, {hi:+.0f}] -> {'PASS' if result['passed'] else 'not used this season'}")
    print(f"Reported only: captain pick {np.mean([w['captain_shadow'] - w['captain_model'] for w in weeks]):+.2f}"
          f" a week; top-{TOP} {np.mean([w['top20_shadow'] - w['top20_model'] for w in weeks]):+.2f}"
          " a player")
    return 0


if __name__ == "__main__":
    sys.exit(main())
