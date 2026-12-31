"""
File: test_news_agent.py
Path: var-ified-xi/backend/tests/test_news_agent.py

The agent that checks doubtful team-news calls: what it may and may not change.
"""

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config                                             # noqa: E402
from data_engine import news_agent, team_news             # noqa: E402

NOW = datetime.now(timezone.utc)
HILL = {"player_id": 60, "name": "James Hill", "known_as": "Hill", "minutes": [90, 90, 44], "fpl": "Head injury - 75%",
        "last_played": NOW - timedelta(hours=20)}


def item(status="out", title="James Hill covered in blood after collision", days=1):
    return {"player_id": 60, "name": "James Hill", "club": "Bournemouth", "status": status, "start_chance": 0,
            "reason": "r", "source_url": "https://x/flag", "source_title": title,
            "source_date": (NOW - timedelta(days=days)).date().isoformat()}


def story(title, hours=5, link=None, **more):
    return {"title": title, "link": link or f"https://x/{abs(hash(title))}", "source": "s",
            "when": NOW - timedelta(hours=hours), **more}


def reply(move="decide", chance=80, status="expected_to_start", evidence=("S2",), **more):
    return json.dumps({"start_chance": chance, "belief": "Rose: nothing to worry about", "unsure": "", "move": move,
                       "status": status, "evidence": list(evidence), **more})


def work(replies, it=None, found=()):
    case = news_agent.Case(it or item(), HILL, "home vs Aston Villa", NOW + timedelta(days=1))
    with mock.patch.object(team_news, "_call_gemini", side_effect=replies) as call, \
         mock.patch.object(team_news, "search", return_value=list(found)) as search, \
         mock.patch.object(news_agent, "_feed", return_value=[]), mock.patch.object(news_agent.time, "sleep"):
        return news_agent.investigate(case, ["a lesson"]), call, search


ROSE = story("Rose delivers James Hill injury update")


class Investigate(unittest.TestCase):
    def test_searches_then_makes_the_call_milder_on_a_newer_story(self):
        check, call, search = work([reply("search", 40, query="Hill Rose concussion"), reply()], found=[ROSE])
        self.assertEqual((check["read"], check["status"], check["verdict"], check["start_chance"]),
                         ("out", "expected_to_start", "milder", 80))
        self.assertEqual(check["evidence"][0]["title"], ROSE["title"])
        self.assertIn("Hill Rose concussion", search.call_args[0][0])
        second = call.call_args_list[1][0][0]             # the next step sees the belief, story and lesson
        for text in ("40% to start", ROSE["title"], "a lesson"):
            self.assertIn(text, second)

    def test_milder_needs_a_story_that_names_him_and_is_no_older(self):
        for found in ([story("Bournemouth beat Palace")], [story("Hill fit and firing", hours=24 * 4)], []):
            check, *_ = work([reply("search", query="q"), reply()], found=found)
            self.assertEqual(check["verdict"], "unresolved", found)
        for cited in ("S1", "S9"):                         # the flagged story alone, or one it was never shown
            check, *_ = work([reply("search", query="q"), reply(evidence=[cited])], found=[ROSE])
            self.assertEqual(check["verdict"], "unresolved", cited)

    def test_it_has_to_search_before_it_decides(self):
        check, call, search = work([reply("decide"), reply("decide")], found=[ROSE])
        self.assertEqual(([t["move"] for t in check["trail"]], check["verdict"]), (["search", "decide"], "milder"))
        self.assertIn("James Hill", search.call_args[0][0])
        self.assertNotIn("read,", call.call_args_list[0][0][0].split("Choose one of:")[1][:30])

    def test_ruling_him_out_needs_a_new_headline_that_says_so(self):
        for found, verdict in ((ROSE, "unresolved"), (story("Hill ruled out for three weeks"), "harsher"),
                               (story("Hill ruled out for three weeks", hours=30), "unresolved")):  # he has played since
            check, *_ = work([reply("search", query="q"), reply(status="out", chance=0)], it=item("doubtful", days=2),
                             found=[found])
            self.assertEqual(check["verdict"], verdict, found["title"])

    def test_a_likely_starter_is_not_a_rotation_risk(self):
        for chance, status in ((75, "expected_to_start"), (40, "rotation_risk")):
            check, *_ = work([reply("search", query="q"), reply(status="rotation_risk", chance=chance)], found=[ROSE])
            self.assertEqual((check["status"], check["verdict"]), (status, "milder"))

    def test_it_must_decide_on_its_last_move(self):
        check, call, _ = work([reply("search", query=f"q{n}") for n in range(news_agent.MAX_STEPS)], found=[ROSE])
        self.assertEqual(call.call_count, news_agent.MAX_STEPS)
        self.assertEqual(check["trail"][-1]["move"], "decide")

    def test_first_names_do_not_count_as_naming_him(self):
        named = lambda t: news_agent._names(t, "James Hill", "Hill")
        self.assertFalse(named("Reece James out of Chelsea trip"))
        self.assertTrue(named("Rose calls Hill a warrior"))
        self.assertTrue(news_agent._names("Van Dijk a doubt", "Virgil van Dijk", "Virgil"))

    def test_opens_only_what_a_site_allows(self):
        case = news_agent.Case(item(), HILL, "f", NOW)
        case.add(story("Hill update", link="https://site/a", opens=True))
        page = mock.Mock(text="<p>Something else about the match, at quite some length here.</p>"
                              "<p>Hill has a cut on the head and it is nothing to worry about.</p>")
        with mock.patch.object(news_agent, "_allowed", return_value=False) as ok, \
             mock.patch.object(team_news._feeds, "get", return_value=page) as get:
            case.read("S2")
            get.assert_not_called()
            ok.return_value = True
            self.assertEqual(case.read("S1"), "opened S2")    # S1 can't be, S2 can
            self.assertTrue(case.stories[1]["text"].startswith("Hill has a cut"))
            self.assertEqual(case.read("S2"), "that story can't be opened")    # already read


class Review(unittest.TestCase):
    def _review(self, check, acts, it=None):
        news = {"items": [it or item(), {**item(), "player_id": 1, "status": "no_news"}]}
        clubs = [{"club": "Bournemouth", "fixture": "f", "players": [HILL]}]
        with mock.patch.object(news_agent, "investigate", side_effect=check) as run, \
             mock.patch.object(config, "NEWS_AGENT_ACTS", acts), mock.patch.object(news_agent.time, "sleep"):
            news_agent.review(news, clubs, NOW)
        self.assertEqual(run.call_count, 1)                # only what was flagged
        return news["items"][0]

    MILD = {"read": "out", "verdict": "milder", "status": "expected_to_start", "start_chance": 85, "belief": "fine",
            "evidence": [{"title": "t", "url": "https://x/new", "source": "s", "date": NOW.date().isoformat()}], "trail": []}

    def test_shadow_saves_the_finding_and_changes_nothing(self):
        it = self._review([self.MILD], acts=False)
        self.assertEqual((it["status"], it["check"]["status"]), ("out", "expected_to_start"))

    def test_acting_clears_the_call_without_raising_him(self):
        it = self._review([self.MILD], acts=True)
        self.assertEqual((it["status"], it["source_url"]), ("no_news", "https://x/new"))

    def test_acting_rules_him_out_or_sets_the_chance(self):
        it = self._review([{**self.MILD, "read": "doubtful", "verdict": "harsher", "status": "out", "start_chance": 0}],
                          True, item("doubtful"))
        self.assertEqual((it["status"], it["source_url"]), ("out", "https://x/new"))
        it = self._review([{**self.MILD, "verdict": "confirmed", "status": "doubtful", "start_chance": 30}], True,
                          item("doubtful"))
        self.assertEqual((it["status"], it["start_chance"], it["source_url"]), ("doubtful", 30, "https://x/flag"))

    def test_unresolved_or_failed_leaves_the_reader_alone(self):
        self.assertEqual(self._review([{**self.MILD, "verdict": "unresolved"}], True)["status"], "out")
        it = self._review([RuntimeError("503")], acts=True)
        self.assertEqual((it["status"], "check" in it), ("out", False))


class Playbook(unittest.TestCase):
    def test_learns_only_from_being_sure_and_wrong_and_only_once(self):
        agent = lambda chance: {"verdict": "milder", "status": "no_news", "start_chance": chance, "belief": "b"}
        week = {str(p): {"name": f"P{p}", "club": "C", "status": "out", "read": "out", "agent": agent(c)}
                for p, c in ((1, 90), (2, 55), (3, 90))}
        week["4"] = {"name": "P4", "club": "C", "status": "no_news"}
        played = {(1, 18): (0, 0), (2, 18): (0, 0), (3, 18): (90, 1), (4, 18): (90, 1)}
        with tempfile.TemporaryDirectory() as d, \
             mock.patch.object(config, "NEWS_AGENT_PLAYBOOK_PATH", Path(d) / "p.json"), \
             mock.patch.object(team_news, "provider", return_value="gemini"), \
             mock.patch.object(team_news, "_call_gemini", return_value='{"lesson": "Check the date."}') as call:
            self.assertEqual(news_agent.learn({"18": week, "19": week}, played, {18}), ["Check the date."])
            self.assertEqual(news_agent.learn({"18": week}, played, {18}), [])
            self.assertEqual(call.call_count, 1)
            self.assertEqual(set(news_agent.playbook()["graded"]), {"18:1", "18:2", "18:3"})


class ReaderRules(unittest.TestCase):
    def _one(self, status, title, when=NOW, last_played=None):
        raw = json.dumps({"players": [{"player_id": 60, "name": "James Hill", "club": "Bournemouth", "status": status,
                                       "start_chance": 0, "reason": "r", "source_id": "A1"}]})
        return team_news._cite(team_news.parse(raw, {60}), raw, {"A1": story(title) | {"when": when}},
                               {60: {"known_as": "Hill", "last_played": last_played}})[0]

    def test_out_needs_a_headline_that_says_so(self):
        it = self._one("out", "James Hill covered in blood after horror collision during Palace vs Bournemouth")
        self.assertEqual((it["status"], it["start_chance"]), ("doubtful", 75))
        for title in ("Hill ruled out of Villa game", "Bournemouth without Hill", "Hill banned after fifth yellow",
                      "Hill to miss Christmas period", "Injury update: Hill latest return dates"):
            self.assertEqual(self._one("out", title)["status"], "out", title)

    def test_last_matchs_line_up_is_not_news_about_the_next(self):
        kickoff = NOW - timedelta(hours=20)
        self.assertEqual(self._one("expected_to_start", "Hill starts at Palace", kickoff - timedelta(hours=1),
                                   kickoff)["status"], "no_news")
        self.assertEqual(self._one("expected_to_start", "Hill returns for Villa", NOW, kickoff)["status"],
                         "expected_to_start")

    def test_a_replay_sees_only_what_was_out_by_then(self):
        then = NOW - timedelta(days=30)
        with mock.patch.object(team_news, "_as_of", [then]):
            self.assertIn("before:", team_news._within(6))
            kept = team_news._recent([story("old", 24 * 31), story("later", 24 * 29)], 9, set())
        self.assertEqual([s["title"] for s in kept], ["old"])
        self.assertEqual(team_news._within(6), "when:6d")


if __name__ == "__main__":
    unittest.main()
