"""
File: team_news.py
Path: var-ified-xi/backend/data_engine/team_news.py

Reads the latest team news before FPL does.

FPL's injury flags are the model's only view of who's fit, and they lag:
they're updated by hand, often hours after a manager's press conference, and
they never say "fit but likely to be benched". This asks an AI model with web
search — Google's Gemini 2.5 Flash with Google Search, free — to read the
news for the clubs that matter to you — your squad, the players the plan
wants to buy, the Wildcard squad — and report each player as out, doubtful,
rotation risk or expected to start, with a source.

What it changes, deliberately narrow:
  * "out" and "doubtful" feed the projection the same way an FPL flag would
    (chance of playing 0, or the reported chance), but only when they're
    WORSE than FPL's own flag and come with a source from the last few days.
    That's the information FPL itself would publish a few hours later.
  * "expected to start" raises his chance of starting to the one reported,
    never lowers it, for this gameweek only, on the same sourcing rules and
    never over an FPL injury or suspension flag. Added after GW10, when the
    news said Mukiele would start and he sat on the bench at 32%; all seven
    such calls up to then had started (TEAM_NEWS_RAISE).
  * "rotation risk" is shown, never applied. Predicted line-ups are guesses,
    and nothing here has been tested against what happened.
There are no archived press conferences to backtest on, so the reader is
judged live: every call it makes is saved with the source, for checking
against who actually played (research/2026-10-team-news).

Needs GEMINI_API_KEY (free from aistudio.google.com: Gemini 2.5 Flash with
Google Search grounding is free up to 500 requests a day; a run uses ~4).
Without it, nothing runs and the dashboard says so. Runs only when a deadline
is close (TEAM_NEWS_WINDOW_HOURS) and reuses a fresh result for
TEAM_NEWS_TTL_HOURS.
"""

import json
import logging
import os
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus, urlparse
import xml.etree.ElementTree as ET

import requests

import config

logger = logging.getLogger(__name__)

STATUSES = ("out", "doubtful", "rotation_risk", "expected_to_start", "no_news")
APPLIED = ("out", "doubtful")
RAISES = ("expected_to_start",)
CHECKED = ("out", "doubtful", "rotation_risk")      # what the agent looks into (news_agent.py)
CLUBS_PER_CALL = 3


_as_of = [None]                 # a replay's "now" (research/2026-12-news-agent)


def _now():
    return _as_of[0] or datetime.now(timezone.utc)


def _within(days: int) -> str:
    """Google News's date limit: the last `days` days, or those before a replay's "now"."""
    if _as_of[0]:
        return f"after:{(_now() - timedelta(days=days)).date()} before:{(_now() + timedelta(days=1)).date()}"
    return f"when:{days}d"


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
GEMINI_BUSY = (500, 502, 503, 504)


def provider() -> str | None:
    """Which model reads the news: Gemini when its (free) key is set, else none."""
    return "gemini" if os.environ.get("GEMINI_API_KEY") else None


_gemini_model = [None]          # the free model that answered this run


def model_name() -> str | None:
    if provider() == "gemini":
        return _gemini_model[0] or config.TEAM_NEWS_GEMINI_MODELS[0]
    return None


def enabled() -> bool:
    return provider() is not None and config.TEAM_NEWS_ENABLED


def _host(url: str) -> str:
    try:
        return urlparse(url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


# ---------------------------------------------------------------------------
# Free path: our own headlines, read by free Gemini (no search tool needed)
# ---------------------------------------------------------------------------
# On Gemini's free tier only the 2.5 models can search Google, and those are
# closed to new projects; the 3.x models are free but can't search. So the
# news is fetched here from free feeds — Google News headlines and BBC Sport's
# club feed — and the model only reads them. Every call it makes has to cite
# one of these headlines, which is what makes it checkable.
NEWS_DAYS = 6
HEADLINES_PER_CLUB = 25
HEADLINES_PER_PLAYER = 10
FEED_PAUSE = 1                  # seconds between Google News searches
FEED_WAIT = 30                  # and after it says to slow down
RETRY_WAIT = 60                 # seconds before a failed club group's second try
RETRY_WITHIN = 600              # no second tries once a read has taken this long
QUERY = '"{club}" (injury OR injured OR "team news" OR fitness OR doubt OR "ruled out" OR suspended OR "press conference") {within}'
# Each player that matters is searched for by name too. Before GW18 2026-27
# City's 25 newest headlines were previews and TV guides, so a week of "Haaland
# may be rested" stories was never read; nor was "rested" a word looked for.
PLAYER_QUERY = ('"{player}" ("{club}" OR "{short}") (injury OR injured OR fitness OR doubt OR "ruled out" '
                'OR suspended OR ill OR training OR rest OR rested OR rotation OR benched OR dropped) {within}')
FULL_NAME = {"Man City": "Manchester City", "Man Utd": "Manchester United", "Spurs": "Tottenham Hotspur",
             "Nott'm Forest": "Nottingham Forest", "Wolves": "Wolverhampton Wanderers",
             "Brighton": "Brighton & Hove Albion", "Bournemouth": "AFC Bournemouth",
             "Newcastle": "Newcastle United", "West Ham": "West Ham United",
             "Leicester": "Leicester City", "Leeds": "Leeds United", "Ipswich": "Ipswich Town",
             "Coventry": "Coventry City", "Hull": "Hull City", "Sheffield Utd": "Sheffield United"}
_feeds = requests.Session()
_feeds.headers["User-Agent"] = "Mozilla/5.0 (var-ified-xi team news; a few requests a week)"


def _rss(url: str) -> list:
    try:
        r = _feeds.get(url, timeout=30)
        if r.status_code == 429:                       # asked too fast: Barry's search was lost to this
            time.sleep(FEED_WAIT)
            r = _feeds.get(url, timeout=30)
        r.raise_for_status()
        root = ET.fromstring(r.content)
    except Exception as e:
        logger.info("News feed unavailable (%s): %s", url[:80], e)
        return []
    out = []
    for it in root.iter("item"):
        try:
            when = parsedate_to_datetime(it.findtext("pubDate") or "")
        except (TypeError, ValueError):
            continue
        out.append({"title": (it.findtext("title") or "").strip(), "link": it.findtext("link"),
                    "source": (it.findtext("source") or "BBC Sport").strip(), "when": when})
    return out


def search(query: str) -> list:
    """Google News's stories for a query, unsorted."""
    time.sleep(FEED_PAUSE)
    return _rss("https://news.google.com/rss/search?q=" + quote_plus(query) + "&hl=en-GB&gl=GB&ceid=GB:en")


def _recent(items: list, limit: int, seen: set) -> list:
    """The newest `limit` stories from the last NEWS_DAYS days, each once.
    seen: the ones already taken, added to in place."""
    cutoff = _now() - timedelta(days=NEWS_DAYS)
    out = []
    for it in sorted(items, key=lambda i: i["when"], reverse=True):
        key = it["title"].lower()[:80]
        if len(out) < limit and cutoff <= it["when"] <= _now() and it["link"] and key not in seen:
            seen.add(key)
            out.append(it)
    return out


def headlines(club: str, players: list = ()) -> list:
    """This club's news from the last NEWS_DAYS days, newest first: Google
    News search for injury/team-news stories, plus BBC Sport's club feed, plus
    a search for each player by the name he goes by, kept only where the
    headline names him."""
    name = FULL_NAME.get(club, club)
    slug = re.sub(r"[^a-z]+", "-", name.lower().replace("&", "and")).strip("-")
    items = search(QUERY.format(club=name, within=_within(NEWS_DAYS)))
    items += [] if _as_of[0] else _rss(f"https://feeds.bbci.co.uk/sport/football/teams/{slug}/rss.xml")
    seen = set()
    out = _recent(items, HEADLINES_PER_CLUB, seen)
    for p in players:
        known_as = re.sub(r"^\w\.\s*", "", p.get("known_as") or "")      # "B.Fernandes"
        if not known_as:
            continue
        found = search(PLAYER_QUERY.format(player=known_as, club=name, short=club, within=_within(NEWS_DAYS)))
        out += _recent([i for i in found if _names_him(i["title"], known_as)], HEADLINES_PER_PLAYER, seen)
    return sorted(out, key=lambda i: i["when"], reverse=True)


def _prompt_headlines(clubs: list, gameweek: int, deadline: str, numbered: dict) -> str:
    lines = [f"Today is {_now():%A %d %B %Y} UTC. Gameweek {gameweek} deadline: {deadline}.",
             "Below are recent news headlines for each club, then the players to report on.",
             "Use ONLY these headlines — no outside knowledge. Ignore women's, academy and",
             "under-21 teams. Report every listed player; add any other player at these clubs",
             "whom a headline says is ruled out. Each call that isn't no_news must cite the",
             "headline id it comes from, and that headline must name the player himself.",
             "A question headline (\"Will X start?\") or a past injury scare he has since played",
             "through is not an injury doubt. But a headline predicting he may be dropped,",
             "benched or rested (\"X could drop out\", \"set to rotate\") IS rotation_risk, and so",
             "is his manager hinting at resting him, or him missing from training with no injury",
             "or illness given. Those are never doubtful: doubtful needs a fitness problem.",
             "expected_to_start needs a headline saying he will start, is back or is available;",
             "an interview or any other story that only mentions him is no_news.",
             "The manager's latest press conference outranks earlier reports.", ""]
    for c in clubs:
        lines.append(f"{c['club']} ({c['fixture']}):")
        for hid, h in numbered.get(c["club"], []):
            lines.append(f"  [{hid}] {h['when']:%d %b} | {h['source']} | {h['title']}")
        if not numbered.get(c["club"]):
            lines.append("  (no recent headlines)")
        lines.append("  Players: " + "; ".join(
            f"{p['name']} (known as {p.get('known_as') or p['name']}, id {p['player_id']}, {p['position']})"
            for p in c["players"]))
        lines.append("")
    lines += ["Statuses: out = ruled out of this match; doubtful = a genuine doubt;",
              "rotation_risk = fit but reported likely to be benched or rested;",
              "expected_to_start = fit and expected to start; no_news = nothing in the headlines.",
              "Return JSON:",
              '{"players": [{"player_id": <id from the list, or null>, "name": "...", "club": "...",',
              '  "status": "...", "start_chance": <0-100>, "reason": "<= 120 chars", "source_id": "<headline id or null>"}]}']
    return "\n".join(lines)


READER = ("You extract Premier League team news from the headlines you are given, for FPL managers. "
          "Never guess beyond them.")


def _call_gemini(prompt: str, system: str = READER, temperature: float = 0.1) -> str:
    """One call to a free Gemini model (no tools). Tries the models in
    config.TEAM_NEWS_GEMINI_MODELS in order — all free-tier text models."""
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": 8192,
                                 "responseMimeType": "application/json"}}
    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "content-type": "application/json"}
    # The model that last answered goes first, the others stay as a fallback:
    # GW10's 9:55 read lost six clubs to the first model's 503s with no second try.
    pinned = _gemini_model[0]
    models = [m for m in [pinned, *config.TEAM_NEWS_GEMINI_MODELS] if m]
    models = list(dict.fromkeys(models))
    last = None
    for model in models:
        # Reading headlines needs little reasoning; long "thinking" only makes
        # the free model slow (3.8 Flash thinks at medium unless told).
        think = {**body, "generationConfig": {**body["generationConfig"],
                                              "thinkingConfig": {"thinkingLevel": "low"}}}
        payload = think if "flash-lite" not in model else body
        for attempt in range(3):
            try:
                r = requests.post(GEMINI_URL.format(model=model), headers=headers, json=payload, timeout=300)
            except requests.Timeout:
                last = f"{model}: timed out"
                r = None
                break
            if r.status_code == 429:                   # free tier: a few requests a minute
                time.sleep(30 * (attempt + 1))
                continue
            if r.status_code == 400 and payload is think and "thinking" in r.text.lower():
                payload = body                         # this model won't take the setting
                continue
            if r.status_code in GEMINI_BUSY and attempt < 2:
                time.sleep(20 * (attempt + 1))
                continue
            break
        if r is None:
            continue
        if r.status_code in GEMINI_BUSY:
            last = f"{model}: {r.status_code}"
            logger.info("Team news: %s is busy, trying the next", model)
            continue
        if r.status_code in (400, 403, 404):
            last = f"{model}: {r.status_code} {r.text[:160]}"
            logger.info("Team news: %s not available to this key, trying the next", model)
            continue
        r.raise_for_status()
        _gemini_model[0] = model
        cand = (r.json().get("candidates") or [{}])[0]
        return "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
    raise RuntimeError(f"team news: no free Gemini model answered ({last})")


# Bumped whenever the reading instructions change, so a cached read from the
# old ones isn't reused. 2: headlines must name the player; question
# headlines and past scares aren't doubts (Oct 2026). 3: ...but a predicted
# benching is still rotation_risk — version 2 turned GW7's correct "Cherki
# could drop out" into no_news. 4: players searched for by name, and rest or
# missed training without an injury is rotation_risk, never doubtful. 5: the
# agent checks what the reader flags, and "out" must say so.
PROMPT_VERSION = 5
SAYS_HES_OUT = re.compile(r"\b(out|miss\w*|without|absen\w*|ban|banned|suspen\w*|sidelined|surgery|blows?|"
                          r"sent off|red card|return dates?|season-ending|unavailable|ineligible)\b")
SAYS_HE_STARTS = re.compile(r"\b(start\w*|return\w*|(?<!hit )(?<!fight )(?<!fought )back|available|fit|line-?ups?|xi|leads|cleared|ready|"
                            r"recover\w*|better)\b")
A_FITNESS_PROBLEM = re.compile(r"\b(injur\w*|doubt\w*|fit|fitness|knock\w*|ill|illness|unwell|sick\w*|virus|hamstring|"
                               r"muscle|muscular|ankle|knee|groin|calf|thigh|foot|shoulder|concussion|strain\w*|"
                               r"scan\w*|limp\w*|pain|surgery|hurt|issue)\b")
_LETTERS = str.maketrans({"ß": "ss", "ø": "o", "æ": "ae", "đ": "d", "ð": "d", "ł": "l"})


def _fold(text: str) -> str:
    """Lower case, accents off: "Sávio" and "Savio" read the same."""
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower().translate(_LETTERS))
                   if not unicodedata.combining(c))


def _names_him(title: str, name: str) -> bool:
    """Does the headline name this player? Any part of his name of four
    letters or more ("Mukiele" in "Nordi Mukiele") is enough."""
    words = set(re.findall(r"[a-z]+", _fold(title)))
    return any(len(w) >= 4 and w in words for w in re.findall(r"[a-z]+", _fold(name)))


def _cite(items: list, raw: str, index: dict, players: dict | None = None) -> list:
    """Replace each call's source with the headline it cites; a call citing
    nothing we gave it gets no source, so it can't change a projection.

    The cited headline must also name the player. Oct 2026, GW7: a headline
    about Sunderland's Meunier came back as "Mukiele out", and would have
    zeroed a fit player's projection. A call whose headline is about someone
    else is dropped to no_news.

    players: {player_id: the player as fetch() was given him}. The name he goes
    by counts as naming him: his full name may not contain it (Bournemouth's
    Silva). Two more checks, from the first read by player name (GW18):
      * "out" or "doubtful" from before his last match is dropped. "Gabriel out
        for rest of the season" came with a December 2026 date and was a story
        from April 2025, republished; he had played 90 minutes the next day.
      * "expected to start" needs a headline that says so (SAYS_HE_STARTS), not
        any mention of him: an interview came back as one.
      * "out" needs a headline that says he's out, banned or missing
        (SAYS_HES_OUT). "Hill covered in blood after horror collision" came back
        as out, and GW19's plan sold him; it's now a doubt at 75%.
    And "doubtful" with no fitness problem in the headline is rotation_risk,
    which is shown and changes nothing: "City dealt Haaland concern" was him
    missing from a training video, and came back as either on different runs."""
    cited = {}
    try:
        for p in _json_from(raw).get("players", []):
            cited[(str(p.get("name", ""))[:40], str(p.get("club", ""))[:30])] = str(p.get("source_id") or "")
    except (ValueError, AttributeError):
        pass
    for it in items:
        h = index.get(cited.get((it["name"], it["club"]), ""))
        player = (players or {}).get(it["player_id"]) or {}
        it["known_as"] = player.get("known_as")
        why = None
        if h and it["status"] != "no_news":
            if not _names_him(h["title"], f"{it['name']} {it['known_as'] or ''}"):
                why = "Cited a headline about someone else"
            elif it["status"] in APPLIED + RAISES and player.get("last_played") and h["when"] < player["last_played"]:
                why = "Older than his last match"
            elif it["status"] in RAISES and not SAYS_HE_STARTS.search(_fold(h["title"])):
                why = "The headline doesn't say he'll start"
        if why:
            logger.warning("Team news: %s dropped for %s. %s: %r", it["status"], it["name"], why, h["title"][:80])
            it.update(status="no_news", start_chance=None, reason=f"{why}: {h['title'][:90]}")
            h = None
        elif h and it["status"] == "out" and not SAYS_HES_OUT.search(_fold(h["title"])):
            it.update(status="doubtful", start_chance=75)
        elif h and it["status"] == "doubtful" and not A_FITNESS_PROBLEM.search(_fold(h["title"])):
            it["status"] = "rotation_risk"
        it["source_url"] = h["link"] if h else None
        it["source_date"] = h["when"].date().isoformat() if h else None
        it["source_title"] = h["title"][:140] if h else None
    return items


def _json_from(text: str) -> dict:
    """The first complete JSON value in a reply (fenced or not); a bare list
    is read as the players."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    body = m.group(1) if m else text
    starts = [k for k in (body.find("{"), body.find("[")) if k >= 0]
    if not starts:
        raise ValueError("no JSON in the reply")
    obj, _ = json.JSONDecoder().raw_decode(body[min(starts):])
    return {"players": obj} if isinstance(obj, list) else obj


def parse(text: str, known_ids: set) -> list:
    """The reply's JSON, cleaned: known statuses only, chances clamped, ids
    checked against the players asked about (None if he wasn't on the list)."""
    items = []
    for p in _json_from(text).get("players", []):
        status = str(p.get("status", "")).strip().lower()
        if status not in STATUSES:
            continue
        pid = p.get("player_id")
        try:
            pid = int(pid) if pid is not None else None
        except (TypeError, ValueError):
            pid = None
        try:
            chance = max(0, min(100, int(p.get("start_chance"))))
        except (TypeError, ValueError):
            chance = None
        url = str(p.get("source_url") or "")
        items.append({
            "player_id": pid if pid in known_ids else None,
            "name": str(p.get("name", ""))[:40],
            "club": str(p.get("club", ""))[:30],
            "status": status,
            "start_chance": chance,
            "reason": str(p.get("reason", ""))[:160],
            "source_url": url if url.startswith("http") else None,
            "source_date": str(p.get("source_date") or "")[:10] or None,
        })
    return items


def fetch(clubs: list, gameweek: int, deadline: str) -> dict:
    """clubs: [{"club", "fixture", "players": [{player_id, name, known_as, position,
    last_played: the kickoff of the last match he appeared in}]}]."""
    known = {p["player_id"]: p for c in clubs for p in c["players"]}
    chunks = [clubs[i:i + CLUBS_PER_CALL] for i in range(0, len(clubs), CLUBS_PER_CALL)]
    started = time.monotonic()
    items, failed = [], {}                               # failed: {chunk number: what went wrong}
    # A group that fails is tried once more at the end: the free models are
    # often busy for a minute, and the last read before a deadline has no next run.
    for attempt in (1, 2):
        for n, chunk in enumerate(chunks):
            if attempt == 2 and (n not in failed or time.monotonic() - started > RETRY_WITHIN):
                continue
            if attempt == 2:
                time.sleep(RETRY_WAIT)
            try:
                numbered, index = {}, {}
                for ci, c in enumerate(chunk):
                    hs = headlines(c["club"], c["players"])
                    numbered[c["club"]] = [(f"{chr(65 + ci)}{k + 1}", h) for k, h in enumerate(hs)]
                    index.update(dict(numbered[c["club"]]))
                raw = _call_gemini(_prompt_headlines(chunk, gameweek, deadline, numbered))
                try:
                    items += _cite(parse(raw, set(known)), raw, index, known)
                except ValueError:
                    logger.warning("Team news reply not readable; it began: %r", raw[:300])
                    raise
                failed.pop(n, None)
                time.sleep(5)                            # stay inside the free per-minute limit
            except Exception as e:                       # one club group failing isn't fatal
                failed[n] = e
                logger.warning("Team news for %s failed: %s", [c["club"] for c in chunk], e)
    return {"gameweek": gameweek, "fetched_at": _now().isoformat(), "model": model_name(),
            "prompt_version": PROMPT_VERSION, "clubs": [c["club"] for c in clubs], "items": items,
            "errors": [f"{', '.join(c['club'] for c in chunks[n])}: {e}" for n, e in failed.items()],
            "failed_clubs": [c["club"] for n in failed for c in chunks[n]]}


def load_cached(gameweek: int) -> dict | None:
    path = config.TEAM_NEWS_PATH
    if not path.exists():
        return None
    try:
        news = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError):
        return None
    return news if news.get("gameweek") == gameweek else None


def get(clubs: list, gameweek: int, deadline: datetime, force: bool = False) -> dict | None:
    """This gameweek's news: fetched if a deadline is close and the cache is
    stale, else whatever was cached for this gameweek (or None)."""
    cached = load_cached(gameweek)
    if not enabled():
        return cached
    # A result with failed club groups is never reused: the next run retries.
    # Nor is one read under an older prompt: a prompt fix should act at once.
    fresh = cached and not cached.get("errors") and cached.get("prompt_version") == PROMPT_VERSION and \
        _now() - datetime.fromisoformat(cached["fetched_at"]) < timedelta(hours=config.TEAM_NEWS_TTL_HOURS)
    # Nor one from before the last read mark passed (config.news_read_marks).
    passed = [m for m in config.news_read_marks(deadline) if m <= _now()]
    if fresh and passed and datetime.fromisoformat(cached["fetched_at"]) < passed[-1]:
        fresh = False
    near = deadline - _now() < timedelta(hours=config.TEAM_NEWS_WINDOW_HOURS)
    if fresh or not (near or force):
        return cached
    logger.info("Reading team news for %d clubs...", len(clubs))
    news = fetch(clubs, gameweek, deadline.isoformat())
    _keep_earlier_calls(news, cached)
    if config.NEWS_AGENT:
        from data_engine import news_agent               # it uses this module's feeds and model
        news_agent.review(news, clubs, deadline)
    config.TEAM_NEWS_PATH.write_text(json.dumps(news, indent=1))
    _log_calls(news)
    _keep_calls(news)
    return news


def _keep_earlier_calls(news: dict, cached: dict | None) -> None:
    """A club whose read failed keeps its last calls. GW10's 9:55 read lost
    Arsenal to a Gemini 503, which forgot that Konsa was doubtful and put his
    projection back up. apply() still drops a call once its source is too old."""
    failed = set(news.get("failed_clubs", []))
    if cached and failed:
        news["items"] += [i for i in cached.get("items", []) if i.get("club") in failed]


def _keep_calls(news: dict) -> None:
    """This gameweek's latest read, in a file that keeps every gameweek: what
    judge() scores once the gameweek is played."""
    path = config.TEAM_NEWS_CALLS_PATH
    try:
        calls = json.loads(path.read_text()) if path.exists() else {}
    except (OSError, json.JSONDecodeError):
        calls = {}
    # The newest read replaces the gameweek's calls: the one in force at the
    # deadline is what gets scored.
    week = calls[str(news["gameweek"])] = {}
    for it in news.get("items", []):
        if it.get("player_id") is not None:
            week[str(it["player_id"])] = {"name": it["name"], "club": it["club"], "status": it["status"],
                                          "chance": it.get("start_chance"), "at": news["fetched_at"]}
            if it.get("check"):                          # the agent's, scored apart from the reader's
                week[str(it["player_id"])].update(read=it["check"]["read"], agent={
                    k: it["check"][k] for k in ("verdict", "status", "start_chance", "belief")})
    path.write_text(json.dumps(calls, indent=1, ensure_ascii=False))


# How each call is scored against the gameweek's real minutes
# (research/2026-10-team-news/PREREGISTRATION.md).
CORRECT_IF = {
    "out": lambda minutes, starts: minutes == 0,
    "doubtful": lambda minutes, starts: minutes < 60,
    "rotation_risk": lambda minutes, starts: starts == 0,
    "expected_to_start": lambda minutes, starts: starts > 0,
    "no_news": lambda minutes, starts: starts > 0,
}
ROTATION_BAR = {"calls": 30, "rate": 0.60}      # before rotation calls may move a projection


def judge(calls: dict, played, finished_gws: set) -> dict:
    """The reader's record: for every finished gameweek, each player's last
    call against what happened. played: rows with player_id, round, minutes,
    starts (a double gameweek's matches are summed). Only gameweeks FPL marks
    finished count, since a gameweek in progress has zero rows for matches not
    yet played."""
    by_status = {s: {"calls": 0, "correct": 0} for s in STATUSES}
    recent = []
    if played is None or played.empty:
        return {"gameweeks": [], "by_status": by_status, "recent": [], "rotation_bar": ROTATION_BAR}
    real = played.groupby(["player_id", "round"])[["minutes", "starts"]].sum()
    judged = sorted(int(g) for g in calls if int(g) in finished_gws)
    for gw in judged:
        for pid, c in calls[str(gw)].items():
            key = (int(pid), gw)
            status = c.get("read") or c["status"]        # the reader's own call, not the agent's
            if status not in CORRECT_IF or key not in real.index:
                continue
            minutes, starts = (float(v) for v in real.loc[key])
            ok = bool(CORRECT_IF[status](minutes, starts))
            by_status[status]["calls"] += 1
            by_status[status]["correct"] += int(ok)
            if status != "no_news":
                recent.append({"gameweek": gw, "name": c["name"], "status": status,
                               "minutes": int(minutes), "started": starts > 0, "correct": ok})
    return {"gameweeks": judged, "by_status": by_status, "recent": recent[-12:],
            "rotation_bar": ROTATION_BAR}


def _log_calls(news: dict) -> None:
    """Every call, kept for the live check against who actually played."""
    path = config.TEAM_NEWS_LOG_PATH
    try:
        log = json.loads(path.read_text()) if path.exists() else []
    except (OSError, json.JSONDecodeError):
        log = []
    log.append({k: news[k] for k in ("gameweek", "fetched_at", "model", "items")})
    path.write_text(json.dumps(log[-60:], indent=1))


def _raise(predict_df, mask, item, fpl_chance: float, full: dict | None) -> dict | None:
    """An "expected to start" call: the start chance it reports (times how
    often a starter lasts 60 minutes) becomes the floor on P(60+) for this
    gameweek's rows, and FPL's chance of playing goes up to it. Never over an
    injury or suspension flag, and None when it would change nothing."""
    if "status" in predict_df.columns and predict_df.loc[mask, "status"].iloc[0] not in ("a", "d"):
        return None
    reported = item.get("start_chance")
    reported = 100 if reported is None else reported
    floor = reported / 100 * config.TEAM_NEWS_FULL_IF_STARTS
    chance = max(fpl_chance, reported)
    if chance == fpl_chance and full is not None and full.get(item["player_id"], 0) >= floor:
        return None                                   # the model already has him starting
    predict_df.loc[mask, "chance_of_playing"] = chance
    predict_df.loc[mask, "start_floor"] = floor
    return {"player_id": item["player_id"], "status": item["status"], "chance": int(chance),
            "fpl_chance": int(fpl_chance), "start": round(floor * 100)}


def apply(predict_df, news: dict | None, gameweek: int, max_age_days: int = 4,
          full: dict | None = None) -> list:
    """Out / doubtful calls lower FPL's chance of playing for this gameweek's
    rows, in place, when they're worse than FPL's own flag and recent; "out"
    also marks him injured for the rest of the plan, as an FPL flag would.
    "Expected to start" calls raise his start chance (_raise) when
    TEAM_NEWS_RAISE is on. full: {player_id: the model's own P(60+) this
    gameweek}, so a call that agrees with the model isn't listed. Returns
    what was applied, for the dashboard."""
    if not news or not config.TEAM_NEWS_ADJUST or predict_df is None or predict_df.empty:
        return []
    applied = []
    today = _now().date()
    rows_gw = predict_df["gw"] == gameweek if "gw" in predict_df.columns else True
    acted = APPLIED + (RAISES if config.TEAM_NEWS_RAISE else ())
    for item in news.get("items", []):
        pid, status = item.get("player_id"), item.get("status")
        if pid is None or status not in acted or not item.get("source_url"):
            continue
        # Checked again here so a cached read from before the rule can't act.
        if item.get("source_title") and not _names_him(
                item["source_title"], f"{item.get('name', '')} {item.get('known_as') or ''}"):
            continue
        try:
            age = (today - datetime.fromisoformat(item["source_date"]).date()).days
        except (TypeError, ValueError):
            continue
        if age > max_age_days:
            continue
        mask = (predict_df["player_id"] == pid) & rows_gw
        if not mask.any():
            continue
        fpl = predict_df.loc[mask, "chance_of_playing"].iloc[0]
        fpl_chance = 100 if fpl is None or fpl != fpl else float(fpl)      # NaN -> fit
        if status in RAISES:
            raised = _raise(predict_df, mask, item, fpl_chance, full)
            if raised:
                applied.append(raised)
            continue
        chance = 0 if status == "out" else max(25, min(75, item.get("start_chance") or 50))
        if chance >= fpl_chance:
            continue
        predict_df.loc[mask, "chance_of_playing"] = chance
        if status == "out" and "status" in predict_df.columns:
            # As FPL's own injury flag does: "out" counts for every week of the
            # plan, not just this one, until a return date says otherwise —
            # otherwise the plan could buy a player who is out for weeks.
            mine = predict_df["player_id"] == pid
            predict_df.loc[mine & predict_df["status"].isin(["a", "d"]), "status"] = "i"
        applied.append({"player_id": pid, "status": status, "chance": chance,
                        "fpl_chance": int(fpl_chance)})
    return applied


def squad_clubs() -> tuple:
    """(clubs, gameweek, deadline) for the players in the last refresh's news:
    fetch()'s input without running the whole refresh. For checks by hand."""
    from data_engine.fetch_data import fetch_bootstrap_static, fetch_element_summary
    plan = json.loads(config.FRONTEND_JSON_PATH.read_text())
    boot = fetch_bootstrap_static()
    teams = {t["id"]: t["name"] for t in boot["teams"]}
    els = {e["id"]: e for e in boot["elements"]}
    by_club = {}
    for it in json.loads(config.TEAM_NEWS_PATH.read_text())["items"]:
        e = els.get(it.get("player_id"))
        if not e:
            continue
        history = fetch_element_summary(it["player_id"])["history"]
        played = [m["kickoff_time"] for m in history if m["minutes"]]
        by_club.setdefault(teams[e["team"]], []).append({
            "player_id": it["player_id"], "name": it["name"], "known_as": e["web_name"],
            "position": config.POSITIONS.get(e["element_type"]),
            "last_played": datetime.fromisoformat(max(played).replace("Z", "+00:00")) if played else None,
            "minutes": [m["minutes"] for m in history[-5:]], "fpl": e.get("news") or "no injury flag"})
    clubs = [{"club": c, "fixture": "next match", "players": ps} for c, ps in sorted(by_club.items())]
    return clubs, plan["gameweek"], plan["deadline"]


if __name__ == "__main__":
    # python -m data_engine.team_news Arsenal Chelsea — reads those clubs now
    # and prints the calls (never the key); "squad" reads the players in the
    # last refresh's news instead. Used by .github/workflows/news-check.yml.
    import sys
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    clubs = [{"club": c, "fixture": "next match", "players": []} for c in (sys.argv[1:] or ["Arsenal"])]
    gw, deadline = 0, "next deadline"
    if sys.argv[1:] == ["squad"]:
        clubs, gw, deadline = squad_clubs()
    for c in clubs:
        print(f"{c['club']}: {len(headlines(c['club'], c['players']))} headlines in the last {NEWS_DAYS} days")
    if provider():
        news = fetch(clubs, gw, deadline)
        print("model:", news["model"], "| errors:", news["errors"])
        for it in news["items"]:
            print(f"  {it['status']:<18} {it['name']:<22} {it['club']:<16} {it['reason'][:70]}"
                  f"  [{it.get('source_title') or 'no source'}]")
