"""
Transfers planned around the chips. Run from backend/:

    python -m unittest discover -s tests -v
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd

import main
from data_engine import chip_planner, chip_sim, entry_data, planner, transfer_optimizer

GWS = [19, 20]
STARTER, SPARE = 90, 91             # two signings: only one free transfer


def _pool():
    """Fifteen owned players: an XI worth 5 each (3-5-2) and a bench worth
    nothing. STARTER can only replace a starter, and improves him by 1; SPARE
    turns a bench zero into a 4."""
    rows, pid = [], 1
    for etype, n in {1: 2, 2: 5, 3: 5, 4: 3}.items():
        starts = {1: 1, 2: 3, 3: 5, 4: 2}[etype]
        for k in range(n):
            rows.append((pid, etype, 5.0 if k < starts else 0.0))
            pid += 1
    rows += [(STARTER, 3, 6.0), (SPARE, 2, 4.0)]
    df = pd.DataFrame(rows, columns=["player_id", "element_type", "predicted_points"])
    return df.assign(team=df["player_id"], now_cost=50, horizon_points=df["predicted_points"],
                     web_name=[f"P{p}" for p in df["player_id"]])


def _team(free=1):
    owned = list(range(1, 16))
    return entry_data.TeamState(entry_id=0, name="t", gameweek=GWS[0], squad=owned, bank=0,
                                squad_value=750, free_transfers=free,
                                sell_prices={p: 50 for p in owned})


def _xp(df, gws=GWS):
    return {int(r.player_id): {g: r.predicted_points for g in gws} for r in df.itertuples()}


def _plan(chips=None, free=1, gws=GWS, xp=None):
    df = _pool()
    return transfer_optimizer.plan_transfers(df, _team(free), xp or _xp(df, gws), gws,
                                             max_total_hits=0, chips=chips)


def _bought(week):
    return [p["player_id"] for p in week["transfers_in"]]


class ChipsInsideTheSolver(unittest.TestCase):
    def test_a_bench_boost_week_buys_for_the_bench(self):
        self.assertEqual(_bought(_plan()["weeks"][0]), [STARTER])
        self.assertEqual(_bought(_plan({19: "bboost"})["weeks"][0]), [SPARE])

    def test_a_bench_boost_week_still_fields_the_best_eleven(self):
        week = _plan({19: "bboost"})["weeks"][0]
        self.assertEqual(week["predicted_points"], 60.0)          # eleven 5s and the armband
        self.assertEqual(week["score"], 64.0)                     # and the new 4 on the bench

    def test_a_free_hit_week_makes_no_transfers_and_keeps_them(self):
        weeks = _plan({19: "freehit"}, free=2)["weeks"]
        self.assertEqual(weeks[0]["transfer_count"], 0)
        self.assertEqual(weeks[1]["free_transfers"], 2)
        self.assertEqual(weeks[0]["score"], 0)
        self.assertEqual(len(weeks[0]["starting_ids"]), 11)
        self.assertEqual(weeks[0]["predicted_points"], 60.0)      # the lineup is still sensible

    def test_a_triple_captain_counts_him_once_more(self):
        plain, tripled = _plan()["weeks"][1], _plan({20: "3xc"})["weeks"][1]
        self.assertEqual(tripled["predicted_points"], plain["predicted_points"])
        self.assertEqual(tripled["score"], plain["predicted_points"] + 6.0)

    def test_no_chips_is_the_old_plan(self):
        for a, b in zip(_plan()["weeks"], _plan({})["weeks"]):
            self.assertEqual(a["squad_ids"], b["squad_ids"])
            self.assertEqual(a["score"], a["predicted_points"])


class FourFromOneClub(unittest.TestCase):
    """A real-life transfer can leave you with four players from one club. FPL
    lets you keep them until your next transfer."""

    def _plan(self, **kw):
        df = _pool()
        df.loc[df["player_id"].isin([3, 8, 9, 13]), "team"] = 3
        weeks = transfer_optimizer.plan_transfers(df, _team(), _xp(df), GWS, max_total_hits=0, **kw)["weeks"]
        club = df.set_index("player_id")["team"]
        return weeks, [sum(club[p] == 3 for p in w["squad_ids"]) for w in weeks]

    def test_a_free_hit_week_can_keep_them(self):
        weeks, from_club = self._plan(chips={19: "freehit"})
        self.assertEqual(weeks[0]["transfer_count"], 0)
        self.assertEqual(from_club, [4, 3])                       # sorted out by the next transfer

    def test_so_can_a_squad_already_set_by_a_wildcard(self):
        self.assertEqual(self._plan(locked_first_week=True)[1], [4, 3])

    def test_a_normal_week_goes_back_to_three(self):
        self.assertEqual(self._plan()[1], [3, 3])


class PlanningAround(unittest.TestCase):
    def _run(self, held, gameweeks=GWS, xp=None):
        df = _pool()
        solved = []

        def solve(chips):
            solved.append(dict(chips))
            return {"plan": _plan(chips, xp=xp)}
        place = chip_planner.placer(df, xp or _xp(df, gameweeks), gameweeks, held, 750, free_hits={})
        return planner.plan_around_chips(solve, place), solved

    def test_the_chip_changes_the_transfer(self):
        out, solved = self._run(["bboost"], gameweeks=[19])
        self.assertEqual(_bought(out["plan"]["weeks"][0]), [SPARE])
        self.assertEqual([(p["chip"], p["gameweek"]) for p in out["placed"]], [("bboost", 19)])
        self.assertEqual(solved, [{}, {19: "bboost"}])            # settled after one replan

    def test_no_chips_held_is_one_solve(self):
        out, solved = self._run([])
        self.assertEqual(_bought(out["plan"]["weeks"][0]), [STARTER])
        self.assertEqual(solved, [{}])

    def test_a_chip_past_the_plan_changes_nothing(self):
        df = _pool()
        xp = {p: {19: v[19], 20: v[20], 30: 10 * v[19]} for p, v in _xp(df).items()}
        out, solved = self._run(["3xc"], gameweeks=[19, 20, 30], xp=xp)
        self.assertEqual(out["placed"][0]["gameweek"], 30)
        self.assertEqual(solved, [{}])

    def test_never_worse_than_ignoring_the_chips(self):
        def week(points):
            return {"gameweek": 19, "predicted_points": points}
        # Replanning makes things worse here, so the first plan stands.
        out = planner.plan_around_chips(
            lambda chips: {"plan": {"weeks": [week(40.0 if chips else 50.0)]}},
            lambda weeks: [{"chip": "bboost", "gameweek": 19, "value": 5.0}])
        self.assertEqual(out["plan"]["weeks"][0]["predicted_points"], 50.0)

    def test_it_stops_when_the_placement_never_settles(self):
        calls = []

        def solve(chips):
            calls.append(chips)
            return {"plan": {"weeks": [{"gameweek": g, "predicted_points": 1.0} for g in range(1, 9)]}}
        planner.plan_around_chips(
            solve, lambda weeks: [{"chip": "3xc", "gameweek": len(calls), "value": 1.0}])
        self.assertEqual(len(calls), 1 + planner.CHIP_REPLANS)


class TheChipSection(unittest.TestCase):
    """main._chip_plan: what the dashboard and the reminder email show. It's
    skipped rather than fatal when it breaks, so only a test would notice."""

    def test_it_is_built_from_the_plan(self):
        df = _pool()
        d = {"chips": {"players": df, "xp": _xp(df), "gameweeks": GWS, "held": ["bboost"], "budget": 750,
                       "free_hits": {}, "deadline": 20},
             "plan": _plan({19: "bboost"}), "wildcard_plan": None}
        fixtures = [{"event": g, "team_h": h, "team_a": h + 1} for g in GWS for h in range(1, 20, 2)]
        out = main._chip_plan({"teams": [{"id": k} for k in range(1, 21)]}, fixtures, 19, d)
        self.assertEqual([(p["chip"], p["gameweek"]) for p in out["scenarios"][0]["plan"]], [("bboost", 19)])
        self.assertEqual(out["deadline_gw"], 20)


class AChipMustStandOut(unittest.TestCase):
    """chip_planner.assign's bar: clearly above a normal week, or expiring."""

    def _weeks(self, values, chip="bboost"):
        return [{"gameweek": 20 + k, chip: v} for k, v in enumerate(values)]

    def _played(self, values, bar=1.5):
        return chip_planner.assign(self._weeks(values), ["bboost"], bar=bar)[0]["gameweek"]

    def test_a_slightly_better_week_is_not_enough(self):
        values = [12, 10, 10, 10, 9]
        self.assertEqual(self._played(values, bar=None), 20)
        self.assertEqual(self._played(values), 24)                # saved to its last week

    def test_a_clearly_better_week_is(self):
        self.assertEqual(self._played([10, 10, 16, 10, 9]), 22)

    def test_the_last_week_is_use_it_or_lose_it(self):
        self.assertEqual(self._played([10]), 20)

    def test_every_chip_still_gets_a_week(self):
        weeks = [{"gameweek": g, "3xc": 7.0, "bboost": 10.0, "freehit": 5.0} for g in range(20, 30)]
        placed = chip_planner.assign(weeks, ["3xc", "bboost", "freehit"], bar=1.5)
        self.assertEqual(sorted(p["gameweek"] for p in placed), [27, 28, 29])


class TheCalendarIsHidden(unittest.TestCase):
    def test_only_later_doubles_and_blanks_go(self):
        players = pd.DataFrame({"player_id": [1, 2], "team": [7, 8]})
        #            club 7 doubles in 21 and 29 and blanks in 30; club 8 plays once a week
        matches = {(c, g): 1 for c in (7, 8) for g in range(20, 31)}
        matches[7, 21] = matches[7, 29] = 2
        del matches[7, 30]
        xp = {1: {g: 4.0 * matches.get((7, g), 0) for g in range(20, 30)},
              2: {g: 3.0 for g in range(20, 31)}}
        seen = chip_sim.hide_calendar(xp, players, matches, 20, 30, visible=4)
        self.assertEqual(seen[1][21], 8.0)                        # near enough to be known
        self.assertEqual((seen[1][29], seen[1][30]), (4.0, 4.0))
        self.assertEqual(seen[2], xp[2])


if __name__ == "__main__":
    unittest.main()
