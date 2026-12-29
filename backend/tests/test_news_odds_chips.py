"""
Tests for the points distributions, the chip planner and the team-news
reader's parsing and rules. Run from backend/:

    python -m unittest discover -s tests -v
"""
import json
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

import config
from data_engine import chip_planner, distributions as D, team_news


def _tables():
    """Tiny tables: a 60+ match scores 2 or 8 (centre 5), or 3 or 9 (centre 6)."""
    def pmf(scores):
        p = np.zeros(D.SIZE)
        for s in scores:
            p[s - D.SUPPORT_MIN] += 1 / len(scores)
        return p
    full = {"centers": np.array([5.0, 6.0]), "pmf": np.array([pmf([2, 8]), pmf([3, 9])])}
    return {"full": {str(e): full for e in (1, 2, 3, 4)},
            "cameo": {str(e): pmf([1]) for e in (1, 2, 3, 4)}}


def _mean(p):
    return float((p * np.arange(D.SUPPORT_MIN, D.SUPPORT_MAX + 1)).sum())


class Distributions(unittest.TestCase):
    def test_match_mixes_minutes(self):
        p = D.match_pmf(_tables(), 3, p_full=0.5, p_cameo=0.25, pts_if_60=5.0)
        self.assertAlmostEqual(p.sum(), 1.0)
        self.assertAlmostEqual(p[0 - D.SUPPORT_MIN], 0.25)        # no minutes
        self.assertAlmostEqual(p[1 - D.SUPPORT_MIN], 0.25)        # cameo
        self.assertAlmostEqual(_mean(p), 0.25 * 1 + 0.5 * 5)

    def test_between_groups_blends(self):
        p = D.full_pmf(_tables(), 3, 5.5)
        self.assertAlmostEqual(_mean(p), 5.5)
        self.assertTrue(all(p[s - D.SUPPORT_MIN] > 0 for s in (2, 3, 8, 9)))

    def test_beyond_last_group_moves_up(self):
        p = D.full_pmf(_tables(), 4, 7.5)                       # 1.5 past the last centre
        self.assertAlmostEqual(_mean(p), 7.5)
        self.assertAlmostEqual(p.sum(), 1.0)

    def test_double_gameweek_adds_matches(self):
        one = D.match_pmf(_tables(), 3, 1.0, 0.0, 5.0)
        two = D.combine([one, one])
        self.assertAlmostEqual(_mean(two), 10.0)
        self.assertAlmostEqual(two[16 - D.SUPPORT_MIN], 0.25)    # 8 + 8

    def test_beats_and_ties(self):
        a = D.match_pmf(_tables(), 3, 1.0, 0.0, 6.0)             # 3 or 9
        b = D.match_pmf(_tables(), 3, 1.0, 0.0, 5.0)             # 2 or 8
        win, tie = D.beats(a, b)
        self.assertAlmostEqual(win, 0.75)                        # loses only 3 v 8
        self.assertAlmostEqual(tie, 0.0)

    def test_head_to_head_is_pulled_toward_even(self):
        a = D.match_pmf(_tables(), 3, 1.0, 0.0, 6.0)             # beats b 75% raw
        b = D.match_pmf(_tables(), 3, 1.0, 0.0, 5.0)
        p = D.head_to_head(a, b)
        self.assertTrue(0.5 < p < 0.75)
        self.assertAlmostEqual(p + D.head_to_head(b, a), 1.0)
        self.assertAlmostEqual(D.head_to_head(a, b, scale=1.0), 0.75)

    def test_payload_folds_negatives_into_zero(self):
        p = np.zeros(D.SIZE)
        p[-2 - D.SUPPORT_MIN] = 0.5
        p[6 - D.SUPPORT_MIN] = 0.5
        out = D.payload(p)
        self.assertAlmostEqual(out["pmf"][0], 0.5)
        self.assertAlmostEqual(sum(out["pmf"]), 1.0, places=3)
        self.assertEqual(out["p_return"], 0.5)


class ProjectionShrink(unittest.TestCase):
    def test_pulls_toward_position_mean_only_when_on(self):
        from data_engine import train_model
        bundle = {"full_means": {3: 4.0, 4: 5.0}}
        raw = np.array([8.0, 2.0, 7.0])
        types = [3, 3, 4]
        with mock.patch.object(config, "CONDITIONAL_SHRINK", None):
            np.testing.assert_allclose(train_model._shrink(bundle, raw, types), raw)
        with mock.patch.object(config, "CONDITIONAL_SHRINK", {"k": 0.5}):
            np.testing.assert_allclose(train_model._shrink(bundle, raw, types), [6.0, 3.0, 6.0])
        with mock.patch.object(config, "CONDITIONAL_SHRINK", {"k_by_pos": {3: 1.0, 4: 0.0}}):
            np.testing.assert_allclose(train_model._shrink(bundle, raw, types), [8.0, 2.0, 5.0])


class OtherMatches(unittest.TestCase):
    def _run(self):
        from data_engine import other_matches as om
        t = pd.Timestamp
        rows = pd.DataFrame({"player_id": [1, 2, 1], "club": ["Arsenal", "Arsenal", "Arsenal"],
                             "kickoff_time": [t("2025-10-04 14:00"), t("2025-10-04 14:00"), t("2025-10-25 14:00")]})
        club = pd.DataFrame({"club": ["Arsenal", "Arsenal", "Arsenal"], "league": ["uefa.champions"] * 3,
                             "date": [t("2025-10-01 19:00"), t("2025-10-21 19:00"), t("2025-10-29 19:00")],
                             "finished": [True, True, False], "event_id": ["a", "b", "c"]})
        apps = pd.DataFrame({"athlete_id": ["A1", "A1", "A1"], "kind": ["club", "intl", "intl"],
                             "role": ["start", "start", "sub"], "far": [False, True, False],
                             "league": ["uefa.champions", "fifa.worldq.conmebol", "fifa.friendly"],
                             "date": [t("2025-10-01 19:00"), t("2025-10-12 23:00"), t("2025-10-14 19:00")],
                             "goals": [1.0, 0.0, 0.0], "assists": [0.0, 1.0, 0.0],
                             "shots": [3.0, 1.0, 0.0], "sot": [2.0, 1.0, 0.0],
                             "opp_factor": [1.2, 0.25, 1.0]})
        return om.features(rows, club, apps, {1: "A1", 2: "A2"})

    def test_club_rest_and_rotation(self):
        f = self._run()
        self.assertAlmostEqual(f.loc[0, "xm_days_before"], 2.79, places=2)        # Wed 19:00 -> Sat 14:00
        self.assertEqual(f.loc[0, "xm_count_14"], 1)
        self.assertEqual((f.loc[0, "xm_started_before"], f.loc[0, "xm_rested_before"]), (1.0, 0.0))
        self.assertEqual((f.loc[1, "xm_started_before"], f.loc[1, "xm_rested_before"]), (0.0, 1.0))
        self.assertAlmostEqual(f.loc[2, "xm_days_after"], 4.21, places=2)         # next game ahead

    def test_international_load_only_from_the_past(self):
        f = self._run()
        self.assertEqual(f.loc[0, "intl_apps_14"], 0)                              # all after kick-off
        self.assertEqual(f.loc[2, "intl_apps_14"], 2)
        self.assertEqual(f.loc[2, "intl_starts_14"], 1)
        self.assertEqual(f.loc[2, "intl_far_14"], 1)
        self.assertEqual(f.loc[2, "xm_ga_30"], 2)              # CL goal 24 days back + the assist
        self.assertEqual(f.loc[2, "xm_apps_30"], 3)
        self.assertAlmostEqual(f.loc[2, "xm_ga_adj_30"], 1.2 + 0.25)   # goal v strong side, assist v weak
        self.assertAlmostEqual(f.loc[2, "xm_opp_30"], (1.2 + 0.25 + 1.0) / 3)

    def test_live_rows_are_measured_from_the_fixture_ahead(self):
        # A live row keeps its last match's kickoff_time; the inputs must
        # describe the fixture in fixture_kickoff, as a training row's do.
        from data_engine import other_matches as om
        t = pd.Timestamp
        rows = pd.DataFrame({"kickoff_time": ["2025-10-04T14:00:00Z", "2025-10-04T14:00:00Z"],
                             "fixture_kickoff": [t("2025-10-25 14:00"), pd.NaT]})
        self.assertEqual(list(om.match_kickoff(rows)), [t("2025-10-25 14:00"), t("2025-10-04 14:00")])
        trained = pd.DataFrame({"kickoff_time": ["2025-10-04T14:00:00Z"]})
        self.assertEqual(list(om.match_kickoff(trained)), [t("2025-10-04 14:00")])


class ChipPlanner(unittest.TestCase):
    def _players(self):
        # 2 GK, 5 DEF, 5 MID, 3 FWD; ids 1-15
        types = [1, 1] + [2] * 5 + [3] * 5 + [4] * 3
        return pd.DataFrame({"player_id": range(1, 16), "element_type": types,
                             "web_name": [f"p{i}" for i in range(1, 16)],
                             "team": range(1, 16), "now_cost": [50] * 15})

    def test_best_xi_respects_formation(self):
        p = self._players()
        pos = p.set_index("player_id")["element_type"].to_dict()
        xp = {i: float(i) for i in range(1, 16)}
        xi, bench = chip_planner.best_xi(list(range(1, 16)), xp, pos)
        self.assertEqual(len(xi), 11)
        self.assertEqual(sum(pos[i] == 1 for i in xi), 1)
        self.assertGreaterEqual(sum(pos[i] == 2 for i in xi), 3)
        self.assertEqual(len(bench), 4)

    def test_assign_puts_each_chip_in_a_different_best_week(self):
        weeks = [{"gameweek": 7, "3xc": 8.0, "bboost": 10.0, "freehit": 5.0},
                 {"gameweek": 8, "3xc": 9.0, "bboost": 14.0, "freehit": 4.0},
                 {"gameweek": 9, "3xc": 12.0, "bboost": 9.0, "freehit": 6.0}]
        placed = {p["chip"]: p["gameweek"] for p in chip_planner.assign(weeks, ["3xc", "bboost", "freehit"])}
        self.assertEqual(placed, {"3xc": 9, "bboost": 8, "freehit": 7})
        self.assertEqual(len(set(placed.values())), 3)

    def test_the_free_hit_team_comes_back_with_its_value(self):
        # A market of 30, the 15 you own among them: the Free Hit buys better.
        types = ([1] * 4 + [2] * 10 + [3] * 10 + [4] * 6)
        p = pd.DataFrame({"player_id": range(1, 31), "element_type": types,
                          "web_name": [f"p{i}" for i in range(1, 31)],
                          "team": range(1, 31), "now_cost": [50] * 30})
        xp = {i: {7: float(i % 7 + 1), 8: 1.0} for i in range(1, 31)}
        squad = [1, 2, 5, 6, 7, 8, 9, 15, 16, 17, 18, 19, 25, 26, 27]
        out = chip_planner.plan(p, xp, [7, 8], ["freehit"], {"free": {"label": "x", "weeks": [
            {"gameweek": 7, "squad_ids": squad}]}}, budget=1000)
        fh = out["free_hit"]
        self.assertEqual(fh["gameweek"], 7)
        self.assertEqual(len(fh["starting_ids"]) + len(fh["bench_ids"]), 15)
        self.assertIn(fh["captain_id"], fh["starting_ids"])
        week = out["scenarios"][0]["weeks"][0]
        self.assertAlmostEqual(week["freehit"], round(fh["points"] - week["xi_points"], 1))

    def test_wildcard_week_is_blocked(self):
        weeks = [{"gameweek": 7, "3xc": 20.0, "bboost": 1.0},
                 {"gameweek": 8, "3xc": 5.0, "bboost": 1.0}]
        placed = chip_planner.assign(weeks, ["3xc"], blocked={7})
        self.assertEqual(placed[0]["gameweek"], 8)


class TeamNews(unittest.TestCase):
    REPLY = """Here's what I found.
```json
{"players": [
 {"player_id": 380, "name": "Szoboszlai", "club": "Liverpool", "status": "out",
  "start_chance": 0, "reason": "Hamstring, Slot: out for two weeks",
  "source_url": "https://www.bbc.co.uk/sport/x", "source_date": "%s"},
 {"player_id": 999, "name": "Someone", "club": "Liverpool", "status": "Doubtful",
  "start_chance": 140, "reason": "knock", "source_url": "not a url", "source_date": "%s"},
 {"player_id": 411, "name": "Haaland", "club": "Man City", "status": "rested?",
  "start_chance": 50, "reason": "", "source_url": "https://x.com", "source_date": "%s"}
]}
```"""

    def _reply(self, days_ago=0):
        d = (datetime.now(timezone.utc) - timedelta(days=days_ago)).date().isoformat()
        return self.REPLY % (d, d, d)

    def test_parse_cleans_the_reply(self):
        items = team_news.parse(self._reply(), known_ids={380, 411})
        self.assertEqual([i["status"] for i in items], ["out", "doubtful"])   # unknown status dropped
        self.assertIsNone(items[1]["player_id"])                              # not on the list
        self.assertEqual(items[1]["start_chance"], 100)                       # clamped
        self.assertIsNone(items[1]["source_url"])

    def _rows(self, chance=None):
        return pd.DataFrame({"player_id": [380, 380, 411], "gw": [7, 8, 7],
                             "chance_of_playing": [chance, None, None]})

    def test_out_counts_for_the_whole_plan_like_an_fpl_flag(self):
        rows = self._rows().assign(status=["a", "a", "a"])
        news = {"items": team_news.parse(self._reply(), known_ids={380, 411})}
        applied = team_news.apply(rows, news, 7)
        self.assertEqual(applied[0]["chance"], 0)
        self.assertEqual(rows.loc[0, "chance_of_playing"], 0)
        self.assertTrue(pd.isna(rows.loc[1, "chance_of_playing"]))           # the doubt % is this week's
        self.assertEqual(list(rows["status"]), ["i", "i", "a"])              # injured all plan, him only

    def test_not_applied_when_fpl_already_worse_or_news_stale(self):
        rows = self._rows(chance=0)
        news = {"items": team_news.parse(self._reply(), known_ids={380})}
        self.assertEqual(team_news.apply(rows, news, 7), [])
        rows = self._rows()
        news = {"items": team_news.parse(self._reply(days_ago=9), known_ids={380})}
        self.assertEqual(team_news.apply(rows, news, 7), [])

    def _starts(self, chance=100, days_ago=0):
        d = (datetime.now(timezone.utc) - timedelta(days=days_ago)).date().isoformat()
        return {"items": [{"player_id": 533, "name": "Nordi Mukiele", "club": "Sunderland",
                           "status": "expected_to_start", "start_chance": chance,
                           "source_url": "https://x/y", "source_date": d,
                           "source_title": "Sunderland predicted lineup: Nordi Mukiele returns"}]}

    def _mukiele(self, status="d", chance=75.0):
        return pd.DataFrame({"player_id": [533, 533], "gw": [10, 11], "status": [status, status],
                             "chance_of_playing": [chance, None]})

    def test_starts_call_raises_this_week_only(self):
        rows = self._mukiele()
        applied = team_news.apply(rows, self._starts(), 10, full={533: 0.32})
        self.assertEqual(applied, [{"player_id": 533, "status": "expected_to_start", "chance": 100,
                                    "fpl_chance": 75, "start": 93}])
        self.assertEqual(rows.loc[0, "chance_of_playing"], 100)
        self.assertAlmostEqual(rows.loc[0, "start_floor"], config.TEAM_NEWS_FULL_IF_STARTS)
        self.assertTrue(pd.isna(rows.loc[1, "start_floor"]))                # next week untouched

    def test_starts_call_never_lowers_or_beats_an_fpl_flag(self):
        rows = self._mukiele(status="a", chance=None)
        self.assertEqual(team_news.apply(rows, self._starts(), 10, full={533: 0.95}), [])
        rows = self._mukiele(status="s", chance=0.0)                       # suspended: FPL knows
        self.assertEqual(team_news.apply(rows, self._starts(), 10, full={533: 0.0}), [])
        self.assertEqual(rows.loc[0, "chance_of_playing"], 0)
        rows = self._mukiele()
        self.assertEqual(team_news.apply(rows, self._starts(days_ago=9), 10), [])   # stale
        with mock.patch.object(config, "TEAM_NEWS_RAISE", False):
            self.assertEqual(team_news.apply(self._mukiele(), self._starts(), 10), [])

    def test_switch_turns_adjustments_off(self):
        rows = self._rows()
        news = {"items": team_news.parse(self._reply(), known_ids={380})}
        with mock.patch.object(config, "TEAM_NEWS_ADJUST", False):
            self.assertEqual(team_news.apply(rows, news, 7), [])

    def test_gemini_is_preferred_and_free(self):
        team_news._gemini_model[0] = None
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "g"}, clear=True):
            self.assertEqual(team_news.provider(), "gemini")
            self.assertEqual(team_news.model_name(), config.TEAM_NEWS_GEMINI_MODELS[0])
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertIsNone(team_news.provider())

    def _ok(self, text):
        r = mock.Mock(status_code=200)
        r.raise_for_status = lambda: None
        r.json = lambda: {"candidates": [{"content": {"parts": [{"text": text}]}}]}
        return r

    def test_gemini_call_uses_no_paid_tools_and_falls_back(self):
        team_news._gemini_model[0] = None
        missing = mock.Mock(status_code=404, text="not found for API version v1beta")
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "g"}, clear=True), \
             mock.patch.object(team_news.requests, "post", side_effect=[missing, self._ok('{"players": []}')]) as post:
            out = team_news._call_gemini("prompt")
            self.assertEqual(team_news.model_name(), config.TEAM_NEWS_GEMINI_MODELS[1])
        self.assertEqual(out, '{"players": []}')
        body = post.call_args.kwargs["json"]
        self.assertNotIn("tools", body)                                  # no search tool: free tier
        first = post.call_args_list[0].kwargs["json"]["generationConfig"]
        self.assertNotIn("thinkingConfig", first)                        # Flash-Lite: its own default
        self.assertEqual(body["generationConfig"]["thinkingConfig"], {"thinkingLevel": "low"})
        self.assertIn(config.TEAM_NEWS_GEMINI_MODELS[0], post.call_args_list[0].args[0])
        team_news._gemini_model[0] = None

    def test_calls_must_cite_a_headline_we_gave(self):
        h = {"title": "Szoboszlai out for three weeks", "link": "https://bbc.co.uk/x", "source": "BBC",
             "when": datetime.now(timezone.utc)}
        raw = ('{"players": [{"player_id": 380, "name": "Szoboszlai", "club": "Liverpool", "status": "out",'
               ' "start_chance": 0, "reason": "hamstring", "source_id": "A1"},'
               ' {"player_id": 411, "name": "Haaland", "club": "Man City", "status": "doubtful",'
               ' "start_chance": 50, "reason": "knock", "source_id": "Z9"}]}')
        items = team_news._cite(team_news.parse(raw, {380, 411}), raw, {"A1": h})
        self.assertEqual(items[0]["source_url"], "https://bbc.co.uk/x")
        self.assertIsNone(items[1]["source_url"])                       # cites nothing we gave it
        rows = pd.DataFrame({"player_id": [380, 411], "gw": [7, 7], "chance_of_playing": [None, None]})
        applied = team_news.apply(rows, {"items": items}, 7)
        self.assertEqual([a["player_id"] for a in applied], [380])

    def test_a_headline_about_someone_else_cannot_rule_him_out(self):
        h = {"title": "Régis Le Bris confirms Meunier out as Sunderland assess Isidor",
             "link": "https://x/y", "source": "OneFootball", "when": datetime.now(timezone.utc)}
        raw = ('{"players": [{"player_id": 533, "name": "Nordi Mukiele", "club": "Sunderland",'
               ' "status": "out", "start_chance": 0, "reason": "out", "source_id": "S1"},'
               ' {"player_id": 403, "name": "Sávio Moreira de Oliveira", "club": "Spurs",'
               ' "status": "doubtful", "start_chance": 50, "reason": "knock", "source_id": "S2"}]}')
        h2 = {"title": "Savio a doubt for Coventry clash", "link": "https://x/z", "source": "BBC",
              "when": datetime.now(timezone.utc)}
        items = team_news._cite(team_news.parse(raw, {533, 403}), raw, {"S1": h, "S2": h2})
        self.assertEqual(items[0]["status"], "no_news")
        self.assertIsNone(items[0]["source_url"])
        self.assertEqual(items[1]["source_url"], "https://x/z")         # accents don't matter
        rows = pd.DataFrame({"player_id": [533, 403], "gw": [7, 7], "chance_of_playing": [None, None]})
        self.assertEqual([a["player_id"] for a in team_news.apply(rows, {"items": items}, 7)], [403])

    def test_record_scores_each_call_against_who_played(self):
        calls = {"7": {"399": {"name": "Cherki", "club": "Man City", "status": "rotation_risk", "chance": 50, "at": "t"},
                       "533": {"name": "Mukiele", "club": "Sunderland", "status": "out", "chance": 0, "at": "t"},
                       "411": {"name": "Haaland", "club": "Man City", "status": "no_news", "chance": None, "at": "t"}},
                 "8": {"399": {"name": "Cherki", "club": "Man City", "status": "rotation_risk", "chance": 50, "at": "t"}}}
        played = pd.DataFrame({"player_id": [399, 533, 411, 399], "round": [7, 7, 7, 8],
                               "minutes": [0, 90, 90, 0], "starts": [0, 1, 1, 0]})
        r = team_news.judge(calls, played, finished_gws={7})        # GW8 still being played
        self.assertEqual(r["gameweeks"], [7])
        self.assertEqual(r["by_status"]["rotation_risk"], {"calls": 1, "correct": 1})
        self.assertEqual(r["by_status"]["out"], {"calls": 1, "correct": 0})       # he played 90
        self.assertEqual(r["by_status"]["no_news"], {"calls": 1, "correct": 1})
        self.assertEqual([c["name"] for c in r["recent"]], ["Cherki", "Mukiele"])

    def test_the_newest_read_is_the_one_scored(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(config, "TEAM_NEWS_CALLS_PATH", Path(tmp) / "calls.json"):
                item = lambda pid, st: {"player_id": pid, "name": f"P{pid}", "club": "C", "status": st, "start_chance": None}
                team_news._keep_calls({"gameweek": 7, "fetched_at": "a", "items": [item(1, "out"), item(2, "no_news")]})
                team_news._keep_calls({"gameweek": 7, "fetched_at": "b", "items": [item(2, "doubtful")]})
                calls = json.loads((Path(tmp) / "calls.json").read_text())
        self.assertEqual(list(calls["7"]), ["2"])
        self.assertEqual(calls["7"]["2"]["status"], "doubtful")

    def test_headlines_keep_recent_unique_stories(self):
        now = datetime.now(timezone.utc)
        feed = [{"title": "Saka fit", "link": "l1", "source": "BBC", "when": now},
                {"title": "Saka fit", "link": "l2", "source": "Sky", "when": now - timedelta(hours=2)},
                {"title": "Old story", "link": "l3", "source": "BBC", "when": now - timedelta(days=9)}]
        with mock.patch.object(team_news, "_rss", side_effect=[feed, []]):
            hs = team_news.headlines("Arsenal")
        self.assertEqual([h["link"] for h in hs], ["l1"])

    def test_players_are_searched_by_the_name_they_go_by(self):
        now = datetime.now(timezone.utc)
        story = lambda title, link: {"title": title, "link": link, "source": "x", "when": now}
        club = [story(f"City preview {i}", f"c{i}") for i in range(40)]
        his = [story("Haaland may be rested, says Maresca", "h1"), story("Doku wins it for City", "h2"),
               story("City preview 0", "h3")]
        with mock.patch.object(team_news, "_rss", side_effect=[club, [], his, []]) as rss:
            hs = team_news.headlines("Man City", [{"player_id": 411, "known_as": "Haaland"},
                                                  {"player_id": 426, "known_as": "B.Fernandes"}, {"player_id": 1}])
        links = [h["link"] for h in hs]
        self.assertEqual(len(links), team_news.HEADLINES_PER_CLUB + 1)     # the club's own, plus his
        self.assertIn("h1", links)
        self.assertNotIn("h2", links)                                      # doesn't name him
        self.assertIn("rested", rss.call_args_list[2].args[0])
        self.assertIn("%22Fernandes%22", rss.call_args_list[3].args[0])    # no initial
        self.assertEqual(rss.call_count, 4)                                # no name, no search

    def test_the_name_he_goes_by_counts_as_naming_him(self):
        h = {"title": "Silva ruled out for Bournemouth", "link": "https://x/y", "source": "BBC",
             "when": datetime.now(timezone.utc)}
        full = "António João Pereira de Albuquerque Tavares da Silva"
        raw = json.dumps({"players": [{"player_id": 566, "name": full, "club": "Bournemouth", "status": "out",
                                       "start_chance": 0, "reason": "out", "source_id": "A1"}]})
        read = lambda players: team_news._cite(team_news.parse(raw, {566}), raw, {"A1": h}, players)
        self.assertEqual(read({})[0]["status"], "no_news")                 # his name is cut before "Silva"
        items = read({566: {"known_as": "Silva"}})
        self.assertEqual(items[0]["status"], "out")
        rows = pd.DataFrame({"player_id": [566], "gw": [18], "chance_of_playing": [None]})
        self.assertEqual([a["player_id"] for a in team_news.apply(rows, {"items": items}, 18)], [566])
        self.assertTrue(team_news._names_him("Gross a doubt for Spurs trip", "Groß"))

    def _one(self, status, title, when, last_played=None):
        raw = json.dumps({"players": [{"player_id": 4, "name": "Gabriel Magalhães", "club": "Arsenal",
                                       "status": status, "reason": "r", "source_id": "A1"}]})
        h = {"title": title, "link": "https://x/y", "source": "s", "when": when}
        return team_news._cite(team_news.parse(raw, {4}), raw, {"A1": h},
                               {4: {"known_as": "Gabriel", "last_played": last_played}})[0]

    def test_an_injury_story_from_before_his_last_match_is_dropped(self):
        # April 2025's story, republished on 26 December 2026; he played 90 that weekend.
        title = "Arsenal defender Gabriel out for rest of the season"
        kickoff = datetime(2026, 12, 26, 15, tzinfo=timezone.utc)
        before, after = kickoff - timedelta(hours=12), kickoff + timedelta(hours=12)
        self.assertEqual(self._one("out", title, before, kickoff)["status"], "no_news")
        self.assertIsNone(self._one("out", title, before, kickoff)["source_url"])
        self.assertEqual(self._one("out", title, after, kickoff)["status"], "out")
        self.assertEqual(self._one("out", title, before)["status"], "out")          # hasn't played yet
        self.assertEqual(self._one("rotation_risk", "Gabriel may be rested", before, kickoff)["status"],
                         "rotation_risk")

    def test_doubtful_needs_a_fitness_problem(self):
        now = datetime.now(timezone.utc)
        read = lambda title: self._one("doubtful", title, now)
        rest = read("City dealt Gabriel concern ahead of Everton clash")
        self.assertEqual((rest["status"], rest["source_url"]), ("rotation_risk", "https://x/y"))
        for title in ("Gabriel a doubt for Fulham", "Arsenal injury update: Gabriel latest",
                      "Arteta on whether Gabriel will be fit"):
            self.assertEqual(read(title)["status"], "doubtful", title)

    def test_a_failed_group_gets_one_more_try(self):
        clubs = [{"club": c, "fixture": "f", "players": []} for c in ("A", "B", "C", "D")]
        with mock.patch.object(team_news, "headlines", return_value=[]), \
             mock.patch.object(team_news.time, "sleep"), \
             mock.patch.object(team_news, "_call_gemini",
                               side_effect=[RuntimeError("503"), '{"players": []}', '{"players": []}']) as call:
            news = team_news.fetch(clubs, 18, "d")
        self.assertEqual((news["errors"], news["failed_clubs"], call.call_count), ([], [], 3))
        with mock.patch.object(team_news, "headlines", return_value=[]), \
             mock.patch.object(team_news.time, "sleep"), \
             mock.patch.object(team_news, "_call_gemini", side_effect=RuntimeError("503")) as call:
            news = team_news.fetch(clubs, 18, "d")
        self.assertEqual((len(news["errors"]), news["failed_clubs"], call.call_count), (2, ["A", "B", "C", "D"], 4))

    def test_expected_to_start_needs_a_headline_that_says_so(self):
        now = datetime.now(timezone.utc)
        read = lambda title: self._one("expected_to_start", title, now)["status"]
        self.assertEqual(read("Gabriel feels the league is harder this year"), "no_news")
        for title in ("Predicted line-up: Gabriel leads the defence", "Gabriel to return at Fulham",
                      "Arteta says Gabriel is 100% available"):
            self.assertEqual(read(title), "expected_to_start", title)

    def test_no_key_means_no_call(self):
        with mock.patch.dict("os.environ", {}, clear=True), \
             mock.patch.object(team_news, "fetch") as fetch, \
             mock.patch.object(team_news, "load_cached", return_value=None):
            out = team_news.get([], 7, datetime.now(timezone.utc) + timedelta(hours=5))
        fetch.assert_not_called()
        self.assertIsNone(out)


if __name__ == "__main__":
    unittest.main()
