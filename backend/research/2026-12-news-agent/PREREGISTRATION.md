# A news agent that checks doubtful calls (written 2026-12-30, before any replay)

## Why
The team-news reader (research/2026-10-team-news) reads headlines once. Over
GW7-18 its "out" calls were right 5 times in 5 and "expected to start" 8 in 8,
but "doubtful" was right 2 in 5 and "rotation risk" 1 in 3. After GW18 it
called Hill "out" from "covered in blood after horror collision", and the GW19
plan sold him. His manager had said it wasn't even a concussion.

## What it is
One agent, not several (`data_engine/news_agent.py`). It gets only the calls
the reader flagged: out, doubtful or rotation risk. At each step it states the
chance he starts, why, and what it's still unsure about, then picks one move:
search the news again in its own words, open a story, or decide. At most six
steps, with at least one search before it decides. It is also given lessons
from past mistakes.

Code, not the model, decides what counts:
- it can only cite stories it was shown this time, and they must name him;
- it can only make a call milder, never harsher, and never raise a player;
- to make a call milder it needs a story at least as new as the one behind it;
- a "rotation risk" it gives 60% or more to start counts as expected to start;
- anything else, or any error, leaves the reader's call standing.

## The test
Replay of GW9-17, 2026-27, as things stood at midnight before each deadline day.
(Changed before the first run, from two hours before the deadline: Google News
gives old stories a day but no time, so one published after kickoff would have
passed for that morning's. Both sides lose the last morning's news.)
- Players: those who started at least three of their club's last four
  gameweeks. The reader reads each club's headlines from the six days before,
  published before that moment. Every call it flags is a case, in a random
  order with a fixed seed, up to 60.
- The agent then works each case with searches limited to the same moment.
- Outcome: did he start?
- The reader's chance: 2% for out; its own figure, or 50% without one, for
  doubtful and rotation risk. The agent's: the chance it decided on, or the
  reader's when the reader's call stands.

GW18 is left out because the starting lessons come from it and GW19.

## The bar
The agent may change live calls only if all three hold:
1. at least 30 cases;
2. a lower Brier score than the reader's on the same cases;
3. at least 60% of the players whose call it made milder did start, over at
   least 8 such calls.
Otherwise it runs in shadow: its findings are saved and graded, and change
nothing.

## Known limits
- Old articles can't be read as they stood, so the replay tests searching
  headlines, not opening stories.
- A headline can be edited after publication, which would leak the outcome.
- Perfect line-up news was worth about 14 points over GW2-17. This is about
  fewer bad calls, not a points gain, and no points claim will be made from it.

## Changed at the same time, without a test
Two fixes to the reader's own rules, from GW19's first read:
- "Out" needs a headline that says he's out, banned or missing. Otherwise it
  is a doubt at 75%, FPL's own level for a slight one.
- "Expected to start" must be newer than his last match: the line-up for the
  match just played came back as news about the next one.
