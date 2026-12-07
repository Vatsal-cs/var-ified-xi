"""Odds shadow (research/2026-12-odds-shadow): odds re-share a team's
expected goals between its players without changing the team's total, and
odds lines find the right FPL player."""
import math
import unittest

from data_engine import odds_shadow as osh

TEAMS = [{"id": 1, "name": "Man City"}, {"id": 2, "name": "Brentford"},
         {"id": 3, "name": "Nott'm Forest"}, {"id": 4, "name": "Brighton"},
         {"id": 5, "name": "Spurs"}, {"id": 6, "name": "Coventry City"},
         {"id": 7, "name": "Hull City"}]

ARSENAL = [
    {"id": 10, "first_name": "Gabriel dos Santos", "second_name": "Magalhães", "web_name": "Gabriel"},
    {"id": 11, "first_name": "Gabriel Fernando", "second_name": "de Jesus", "web_name": "G.Jesus"},
    {"id": 12, "first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka"},
    {"id": 13, "first_name": "Bruno", "second_name": "Guimarães Rodriguez Moura", "web_name": "Bruno G."},
    {"id": 14, "first_name": "João Pedro", "second_name": "Junqueira de Jesus", "web_name": "João Pedro"},
]


class TeamNames(unittest.TestCase):
    def test_aliases_and_plain_names(self):
        self.assertEqual(osh.team_id("Manchester City", TEAMS), 1)
        self.assertEqual(osh.team_id("Brentford", TEAMS), 2)
        self.assertEqual(osh.team_id("Nottingham Forest", TEAMS), 3)
        self.assertEqual(osh.team_id("Brighton and Hove Albion", TEAMS), 4)
        self.assertEqual(osh.team_id("Tottenham Hotspur", TEAMS), 5)
        self.assertEqual(osh.team_id("Coventry City", TEAMS), 6)   # FPL keeps "City" here
        self.assertEqual(osh.team_id("Hull City", TEAMS), 7)
        self.assertIsNone(osh.team_id("Real Madrid", TEAMS))


class PlayerNames(unittest.TestCase):
    def test_matches(self):
        self.assertEqual(osh.match_player("Gabriel Magalhaes", ARSENAL), 10)
        self.assertEqual(osh.match_player("Gabriel Jesus", ARSENAL), 11)
        self.assertEqual(osh.match_player("Bukayo Saka", ARSENAL), 12)
        self.assertEqual(osh.match_player("Bruno Guimaraes", ARSENAL), 13)
        self.assertEqual(osh.match_player("Joao Pedro", ARSENAL), 14)
        others = [{"id": 30, "first_name": "Carlos", "second_name": "Baleba", "web_name": "Baleba"},
                  {"id": 31, "first_name": "Ben", "second_name": "Gannon-Doak", "web_name": "Gannon-Doak"},
                  {"id": 32, "first_name": "Frank", "second_name": "Onyeka", "web_name": "Onyeka"}]
        self.assertEqual(osh.match_player("Carlos Baleba Noom Quomah", others), 30)
        self.assertEqual(osh.match_player("Ben Gannondoak", others), 31)
        self.assertEqual(osh.match_player("Ogochukwu Onyeka Frank", others), 32)

    def test_ambiguous_or_missing_is_none(self):
        self.assertEqual(osh.match_player("Gabriel", ARSENAL), 10)   # FPL's web name
        self.assertIsNone(osh.match_player("Gabriel", ARSENAL[1:2] + [
            {"id": 99, "first_name": "Gabriel", "second_name": "Martinelli", "web_name": "Martinelli"}]))
        self.assertIsNone(osh.match_player("Erling Haaland", ARSENAL))


class Odds(unittest.TestCase):
    def test_lambda(self):
        self.assertAlmostEqual(osh.to_lambda(0.5), math.log(2))
        self.assertAlmostEqual(osh.to_lambda(0.999), -math.log(1 - osh.MAX_PROB))

    def test_event_probabilities(self):
        event = {"bookmakers": [
            {"markets": [{"key": osh.GOAL_MARKET, "outcomes": [
                {"description": "Bukayo Saka", "name": "Yes", "price": 2.5},
                {"description": "Bukayo Saka", "name": "No", "price": 1.4}]},
                {"key": osh.ASSIST_MARKET, "outcomes": [
                    {"description": "Bukayo Saka", "name": "Over", "point": 0.5, "price": 4.0},
                    {"description": "Bukayo Saka", "name": "Over", "point": 1.5, "price": 20.0}]}]},
            {"markets": [{"key": osh.GOAL_MARKET, "outcomes": [
                {"description": "Bukayo Saka", "name": "Yes", "price": 2.0}]}]}]}
        p = osh.event_probabilities(event)["Bukayo Saka"]
        self.assertEqual(sorted(p["goal"]), [0.4, 0.5])
        self.assertEqual(p["assist"], [0.25])


def _row(pid, s, lam, rate, minutes=900):
    return {"id": pid, "s": s, "lam_goal": lam, "xg90": rate, "minutes": minutes}


class TeamShift(unittest.TestCase):
    def test_total_kept_and_share_moves(self):
        rows = [_row(1, 0.9, 0.6, 0.3), _row(2, 0.9, 0.2, 0.3), _row(3, 0.8, 0.1, 0.1)]
        shift = osh.team_shift(rows, "lam_goal", "xg90")
        self.assertAlmostEqual(sum(shift.values()), 0.0)
        self.assertGreater(shift[1], 0)
        self.assertLess(shift[2], 0)

    def test_margin_cancels(self):
        rows = [_row(1, 0.9, 0.6, 0.3), _row(2, 0.9, 0.2, 0.3), _row(3, 0.8, 0.1, 0.1)]
        padded = [dict(r, lam_goal=r["lam_goal"] * 1.25) for r in rows]
        a = osh.team_shift(rows, "lam_goal", "xg90")
        b = osh.team_shift(padded, "lam_goal", "xg90")
        for pid in a:
            self.assertAlmostEqual(a[pid], b[pid])

    def test_small_pool_or_low_minutes_left_alone(self):
        rows = [_row(1, 0.9, 0.6, 0.3), _row(2, 0.9, 0.2, 0.3), _row(3, 0.8, 0.1, 0.1, minutes=100)]
        self.assertEqual(osh.team_shift(rows, "lam_goal", "xg90"), {})
        rows = [_row(1, 0.9, 0.6, 0.3), _row(2, 0.9, None, 0.3), _row(3, 0.8, 0.1, 0.1),
                _row(4, 0.9, 0.3, 0.2)]
        self.assertNotIn(2, osh.team_shift(rows, "lam_goal", "xg90"))


class SeasonRates(unittest.TestCase):
    def test_only_earlier_gameweeks(self):
        live = {1: {"elements": [{"id": 7, "stats": {"minutes": 90, "expected_goals": "0.50",
                                                     "expected_assists": "0.10"}}]},
                2: {"elements": [{"id": 7, "stats": {"minutes": 90, "expected_goals": "0.30",
                                                     "expected_assists": "0.30"}}]},
                3: {"elements": [{"id": 7, "stats": {"minutes": 90, "expected_goals": "5.0",
                                                     "expected_assists": "5.0"}}]}}
        r = osh.season_rates(live, before_gw=3)[7]
        self.assertEqual(r["minutes"], 180)
        self.assertAlmostEqual(r["xg90"], 0.4)
        self.assertAlmostEqual(r["xa90"], 0.2)


class BuildShadow(unittest.TestCase):
    def test_end_to_end(self):
        teams = [{"id": 1, "name": "Arsenal"}, {"id": 2, "name": "Brentford"}]
        names = {10: {"first_name": "Bukayo", "second_name": "Saka", "web_name": "Saka"},
                 11: {"first_name": "Kai", "second_name": "Havertz", "web_name": "Havertz"},
                 12: {"first_name": "Martin", "second_name": "Ødegaard", "web_name": "Ødegaard"},
                 13: {"first_name": "David", "second_name": "Raya Martín", "web_name": "Raya"},
                 20: {"first_name": "Igor", "second_name": "Thiago", "web_name": "Thiago"}}
        fpl_view = {"teams": teams, "players": [{"id": i, "team": 1} for i in (10, 11, 12, 13)]
                    + [{"id": 20, "team": 2}]}
        team = {"gameweek": 9, "projections": [
            {"player_id": 10, "name": "Saka", "position": "MID", "team": "Arsenal", "cost_m": 10.0,
             "next": 6.0, "start_probability": 0.9},
            {"player_id": 11, "name": "Havertz", "position": "FWD", "team": "Arsenal", "cost_m": 8.0,
             "next": 5.0, "start_probability": 0.9},
            {"player_id": 12, "name": "Ødegaard", "position": "MID", "team": "Arsenal", "cost_m": 8.5,
             "next": 4.5, "start_probability": 0.8},
            {"player_id": 13, "name": "Raya", "position": "GK", "team": "Arsenal", "cost_m": 6.0,
             "next": 4.0, "start_probability": 0.95},
            {"player_id": 20, "name": "Thiago", "position": "FWD", "team": "Brentford", "cost_m": 7.5,
             "next": 5.5, "start_probability": 0.9}]}

        def yes(name, price):
            return {"description": name, "name": "Yes", "price": price}
        odds = {"events": [{"home_team": "Arsenal", "away_team": "Brentford", "bookmakers": [
            {"markets": [{"key": osh.GOAL_MARKET, "outcomes": [
                yes("Kai Havertz", 2.0), yes("Bukayo Saka", 3.0), yes("Martin Odegaard", 4.0),
                yes("Igor Thiago", 2.5), yes("Someone Else", 9.0)]}]}]}]}
        rates = {10: {"minutes": 900, "xg90": 0.4, "xa90": 0.3},
                 11: {"minutes": 900, "xg90": 0.3, "xa90": 0.1},
                 12: {"minutes": 900, "xg90": 0.2, "xa90": 0.3},
                 20: {"minutes": 900, "xg90": 0.6, "xa90": 0.1}}
        out = osh.build_shadow(9, team, odds, fpl_view, names, rates)
        by = {p["player_id"]: p for p in out["players"]}
        self.assertEqual(out["odds_lines_unmatched"], ["Someone Else"])
        self.assertGreater(by[11]["shadow"], by[11]["model"])   # odds like Havertz more than his rate
        self.assertLess(by[10]["shadow"], by[10]["model"])
        self.assertAlmostEqual(sum(by[i]["goal_shift"] for i in (10, 11, 12)), 0.0, places=3)
        self.assertEqual(by[13]["shadow"], by[13]["model"])     # no odds line: unchanged
        self.assertEqual(by[20]["shadow"], by[20]["model"])     # pool of one: unchanged
        self.assertEqual(by[11]["now_cost"], 80)
        self.assertEqual(by[11]["element_type"], 4)


if __name__ == "__main__":
    unittest.main()
