"""The saved record of calls (data_engine/record.py): calls are only taken
from before a deadline, points only once a gameweek is final."""
import unittest

from data_engine import record as rec


def refresh(gw=12, made="2026-11-27T10:00:00+00:00", first=5.0):
    return {
        "gameweek": gw, "generated_at": made, "deadline": "2026-11-27T18:00:00Z",
        "projections": [
            {"player_id": 1, "name": "Raya", "position": "GK", "team": "Arsenal", "next": first},
            {"player_id": 2, "name": "Haaland", "position": "FWD", "team": "Man City", "next": 7.123},
        ],
        "starting_xi": [{"player_id": 1, "is_captain": False}, {"player_id": 2, "is_captain": True}],
    }


BOOTSTRAP = {"events": [
    {"id": 11, "finished": True, "data_checked": True, "average_entry_score": 46},
    {"id": 12, "finished": True, "data_checked": False, "average_entry_score": 50},
]}


class Calls(unittest.TestCase):
    def test_later_refresh_replaces_the_week(self):
        r = rec.empty("2026-27")
        self.assertTrue(rec.add_calls(r, refresh()))
        self.assertTrue(rec.add_calls(r, refresh(first=4.0)))
        self.assertEqual(len(r["weeks"]), 1)
        self.assertEqual(r["weeks"][0]["calls"], [[1, 4.0, None, None], [2, 7.12, None, None]])
        self.assertEqual(r["weeks"][0]["xi"], [[1, 0], [2, 1]])
        self.assertEqual(r["players"]["2"], ["Haaland", "FWD", "Man City"])

    def test_nothing_made_after_the_deadline_gets_in(self):
        r = rec.empty("2026-27")
        rec.add_calls(r, refresh())
        self.assertFalse(rec.add_calls(r, refresh(made="2026-11-27T18:00:00+00:00", first=9.0)))
        self.assertEqual(r["weeks"][0]["calls"][0][1], 5.0)

    def test_a_week_with_only_the_squad_saved(self):
        old = refresh(gw=9)
        old["bench"] = [{"player_id": 3, "name": "Verbruggen", "position": "GK", "team": "Brighton",
                         "predicted_points": 2.0}]
        for p, q in zip(old["starting_xi"], old.pop("projections")):
            p.update(name=q["name"], position=q["position"], team="Old club", predicted_points=q["next"])
        r = rec.empty("2026-27")
        rec.add_calls(r, refresh(gw=10))
        self.assertFalse(rec.add_calls(r, old))  # never from a normal run
        self.assertTrue(rec.add_calls(r, old, squad_only=True))
        self.assertEqual([w.get("squad_only") for w in r["weeks"]], [True, None])
        self.assertEqual([c[:2] for c in r["weeks"][0]["calls"]], [[1, 5.0], [2, 7.12], [3, 2.0]])
        self.assertEqual(r["players"]["2"], ["Haaland", "FWD", "Man City"])
        late = {**old, "generated_at": "2026-11-27T18:00:00+00:00"}
        self.assertFalse(rec.add_calls(r, late, squad_only=True))

    def test_weeks_stay_in_order(self):
        r = rec.empty("2026-27")
        rec.add_calls(r, refresh(gw=13))
        rec.add_calls(r, refresh(gw=12))
        self.assertEqual([w["gw"] for w in r["weeks"]], [12, 13])


class Results(unittest.TestCase):
    def test_only_final_gameweeks_are_scored(self):
        r = rec.empty("2026-27")
        rec.add_calls(r, refresh(gw=11))
        rec.add_calls(r, refresh(gw=12))
        final = rec.final_gameweeks(BOOTSTRAP)
        self.assertEqual(rec.unscored(r, final), [11])
        rec.add_results(r, 11, {"elements": [{"id": 2, "stats": {"total_points": 13, "minutes": 90}}]})
        self.assertEqual(r["weeks"][0]["calls"], [[1, 5.0, 0, 0], [2, 7.12, 13, 90]])
        self.assertEqual(r["weeks"][1]["calls"][0][2], None)
        self.assertEqual(rec.unscored(r, final), [])

    def test_season_points_take_off_hits(self):
        history = {"current": [{"event": 11, "points": 40, "event_transfers_cost": 4},
                               {"event": 12, "points": 60, "event_transfers_cost": 0}]}
        self.assertEqual(rec.season_points(history, BOOTSTRAP, rec.final_gameweeks(BOOTSTRAP)), [[11, 36, 46]])


if __name__ == "__main__":
    unittest.main()
