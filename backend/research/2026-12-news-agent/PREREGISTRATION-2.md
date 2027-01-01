# The rebuilt news agent, on last season

Written 2026-12-30, before any of 2025-26 was read. The first agent failed both
its tests (PREREGISTRATION.md). This is a different agent and a bigger test.

## What its 83 graded calls showed (GW5-17 of 2026-27)
All after the fact, so these are reasons for the changes and not results.
- "Out" calls need no checking: the reader was right on 36 of 37, and the agent
  made them slightly worse.
- On the 46 others it said exactly 50% 20 times. A quarter of its searches found
  nothing: it typed long sentences, often with a past manager's name in them.
- The rules overruled its best calls. All 8 times it gave him no chance, he
  didn't start; 7 of those were thrown away or left at the reader's figure.
- On those 46: reader 0.284, agent 0.256, its own chance with no rules 0.186.

## What changed
1. It checks only "doubtful" and "rotation risk".
2. Code gathers everything recent that names him before its first move, and
   builds its searches: it picks up to four words, code adds his name and club.
3. The decision is judged twice more from scratch and the three are averaged in
   log-odds.
4. Its number counts, and the status follows from it: 10% or less is out, 80% or
   more clears a doubt (60% for a rotation risk). With no story about him behind
   it, the reader's call stands.
5. It's told how often such players started in GW5-17, and which stories are
   from before his last match.
6. Live only: 11 sites whose stories it may open, up from 2.

## Data
2025-26, read as things stood at midnight before each deadline day, with FPL's
own flags from before each deadline. Players who started 3 or more of their
club's last 4 league matches. Every call the reader made "doubtful" or
"rotation risk". The outcome is whether he started the next league match.
- GW18-20: to look at and fix things with. Not reported as a result.
- GW21-37: the test, run once with the agent frozen.

## The bar, all three
1. at least 40 cases;
2. a lower Brier score than the reader's;
3. the whole 95% interval of that difference below zero (10,000 resamples of
   the cases).

Pass: it replaces the first agent. Fail: it isn't an improvement, and that's
what gets reported. **Either way it stays in shadow.** What lets it act is still
its live calls from GW19 on, once there are 30.

## Also reported, deciding nothing
- FPL's own chance of playing, on the same cases.
- The first agent on the same cases, if the free quota lasts.
- The agent with every story taken away. If that does as well, it's remembering
  last season, or the minutes and FPL's flag were enough, and the searching adds
  nothing.

## Known limits
- The model may have read about 2025-26 in training. The no-news arm shows how
  much that could be worth.
- Old stories carry a day and no time, so deadline day's news is dropped, and
  old stories can't be opened. Live it sees more.
- FPL's flags are from a snapshot between gameweeks, not the last hour.
- Fewer bad calls, not a points gain. No points claim will be made from it.

## Addendum, 2026-12-30, after the practice weeks and before the test
GW18-20 gave 13 calls and the agent reached 9 of them before the day's free
quota ran out. Reader 0.188, agent 0.181 on those 9: too few to mean anything,
and not a result. What they changed:
- A search with no words in it (it was sent back to look, and hadn't said for
  what) now asks about injury, fitness, training or an update. Nothing else in
  the agent changed, and it is frozen from this commit.
- About 500 calls a day are free, and GW19's own news comes first. So the test
  runs in two parts, GW21-29 on 31 December and GW30-37 after the GW19 deadline
  on 1 January. Both run whatever the first one shows, and it's scored once,
  on the two together.
- There's no room for the first agent on the same cases, so that comparison is
  dropped. The no-news arm stays.
- A call the agent never reached because the quota ran out is left out for
  everyone.
- The rebuilt agent takes over in shadow from GW19, before this result: the
  first one had failed twice, and a shadow changes nothing. Its 30 live calls
  are its own and start there.

## Result, 2027-01-01: PASS as written, and weaker than it looks
Both parts ran to the end (Actions runs 52909083332 and 53185424741, agent
frozen at bcf440f) and were scored once, together. 58 calls, 28 started, none
left out.

| | Brier | Agent minus this |
|---|---:|---:|
| The agent | **0.190** | |
| The reader | 0.296 | **−0.107 [−0.174, −0.039]** |
| The agent with no news | 0.209 | −0.019 [−0.076, +0.039] |
| FPL's own chance of playing | 0.237 | −0.047 [−0.112, +0.013] |
| Always 40% | 0.257 | |

All three parts of the bar are met: 58 cases, a lower Brier, the whole interval
below zero. It replaces the first agent, in shadow, as planned.

What keeps this from being a bigger claim:
- **The searching isn't shown to matter.** With every story taken away it did
  nearly as well. Minutes, FPL's flag and the base rate do most of the work, or
  it remembers last season. This test can't tell which.
- **The reader was a weak opponent.** It did worse than always saying 40%.

Looked at afterwards, so it explains the result and decides nothing:
- On 7 of the 58, FPL already gave him 0%, and the reader said 75% for all of them. The
  agent is almost perfect there and so is FPL. On the other 51: agent 0.215,
  reader 0.260, a difference of −0.045 [−0.100, +0.014].
- Live, a reader's call only counts when it's below FPL's flag. Against the lower
  of the two, which is what the picks really use, the agent is −0.027
  [−0.078, +0.025]. The bar should have been set against that.

### The live test, tightened before its first result
Written 2027-01-01 at 19:30 UTC, before GW19's first kick-off. The 30 live
calls from GW19 on are judged against **the lower of the reader's chance and
FPL's flag** at the deadline, not the reader alone. The rest of that bar stands.
Until it's met, NEWS_AGENT_ACTS stays off.
