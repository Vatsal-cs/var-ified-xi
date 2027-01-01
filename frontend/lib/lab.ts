// File: lab.ts
// Path: var-ified-xi/frontend/lib/lab.ts
//
// Every study in backend/research, as the lab page shows it (app/lab). The
// numbers are copied from each study's README; the commits are when its plan
// (PREREGISTRATION.md) and its result (README.md) first entered the repo, so
// the page can show which came first. Add a study here when its folder lands.

export type Verdict = "shipped" | "worse" | "none";

/** A commit: short hash and author time. */
export type Commit = { hash: string; at: string };

/** When the plan and the result were committed. The same hash for both means
 *  they went in together, so the order can't be shown from the history. */
export type Proof = { plan?: Commit; result?: Commit };

/** One tested change, measured in points against the model at the time. */
export type LabTest = {
  /** The precise name, as the study uses it. */
  label: string;
  /** The idea as you'd say it to a friend, and what happened in a sentence. */
  short: string;
  plain: string;
  /** Small print beside the label when it isn't the usual two-season backtest. */
  note?: string;
  est: number;
  lo: number;
  hi: number;
  /** 2024-25 and 2025-26, the tuning seasons. */
  seasons?: [number, number];
  /** 2022-23 and 2023-24, run once, only for a change that came out better. */
  heldBack?: [number, number];
  verdict: Verdict;
  question: string;
  finding: string;
  harness: string;
  proof: Proof;
};

/** A question answered with something other than a points total. */
export type LabCheck = {
  title: string;
  outcome: string;
  result: string;
  proof: Proof;
};

const BACKTEST = "Backtest: the squad rebuilt each week from that week's projections, 5 seeds a season.";
const SIMULATOR = "Season simulator: one squad carried all season under that season's real rules, 3 seeds a season.";
const BRANCH =
  "Paired branch test in the simulator: each week both versions decide from the same position and are scored on the next six weeks, 3 seeds a season.";

const c = (hash: string, at: string): Commit => ({ hash, at });
const both = (hash: string, at: string): Proof => ({ plan: c(hash, at), result: c(hash, at) });

const P = {
  ownership: { plan: c("e38a0bf", "2026-10-20T14:38:30-06:00"), result: c("2c238ee", "2026-10-20T16:00:54-06:00") },
  longForm: { plan: c("68c8331", "2026-10-31T16:28:52-06:00"), result: c("a86b796", "2026-10-31T17:16:39-06:00") },
  otherMatches: { plan: c("e3d27e6", "2026-10-15T05:06:27-06:00"), result: c("e6736f3", "2026-10-15T07:12:22-06:00") },
  seedAveraging: both("53b4074", "2026-10-08T23:38:45-06:00"),
  modelBatch: { plan: c("46669ab", "2026-10-31T18:42:53-06:00"), result: c("afa225a", "2026-11-01T06:11:32-06:00") },
  understat: { plan: c("6eb6a40", "2026-10-31T19:22:07-06:00"), result: c("afa225a", "2026-11-01T06:11:32-06:00") },
  lineup: { plan: c("a03050c", "2026-10-26T16:18:59-06:00"), result: c("4c680fe", "2026-10-26T16:48:04-06:00") },
  horizonDecay: { plan: c("ec79f7a", "2026-10-26T16:21:08-06:00"), result: c("5417906", "2026-10-26T17:32:00-06:00") },
  benchWeight: both("4d0fada", "2026-10-10T11:56:35-06:00"),
  opponentForm: { plan: c("d02d0f8", "2026-10-15T07:45:23-06:00"), result: c("44eddcd", "2026-10-15T09:23:36-06:00") },
  captainCrowd: { plan: c("f5a7d6e", "2026-11-01T11:49:29-06:00"), result: c("8af26ce", "2026-11-01T12:07:53-06:00") },
  laggedTeamForm: { plan: c("5176649", "2026-10-15T15:43:19-06:00"), result: c("bc03988", "2026-10-15T16:47:31-06:00") },
  horizonAvailability: both("f573e2f", "2026-10-08T21:04:24-06:00"),
  marketRatings: { plan: c("55d67c0", "2026-10-15T16:57:15-06:00"), result: c("204fed9", "2026-10-15T17:53:01-06:00") },
  teamFormAdd: { plan: c("d0cfc7a", "2026-10-15T12:50:59-06:00"), result: c("c9119d2", "2026-10-15T13:33:52-06:00") },
  projectionShrink: { plan: c("89892ac", "2026-10-14T21:06:43-06:00"), result: c("7796dff", "2026-10-14T22:11:58-06:00") },
  ratingsHindsight: { plan: c("7f62e4e", "2026-10-31T11:42:33-06:00"), result: c("6a1c527", "2026-10-31T12:47:39-06:00") },
  seasonStage: { plan: c("f2ce959", "2026-10-26T16:22:27-06:00"), result: c("5417906", "2026-10-26T17:32:00-06:00") },
  staleRatings: { plan: c("cdedaab", "2026-10-17T12:11:53-06:00"), result: c("8054ede", "2026-10-17T12:34:54-06:00") },
  formTilt: { plan: c("a16906c", "2026-10-17T13:13:45-06:00"), result: c("cb02ee7", "2026-10-17T13:55:47-06:00") },
  rotationCalibration: { plan: c("773db89", "2026-10-20T14:50:19-06:00"), result: c("c7f77ee", "2026-10-21T06:47:47-06:00") },
  marketReplace: { plan: c("773db89", "2026-10-20T14:50:19-06:00"), result: c("c7f77ee", "2026-10-21T06:47:47-06:00") },
  bookings: { plan: c("ac5d390", "2026-11-08T14:02:56-06:00"), result: c("4f2e6ed", "2026-11-08T14:19:40-06:00") },
  transferFlow: { plan: c("e571380", "2026-10-26T15:15:51-06:00"), result: c("2a74d6f", "2026-10-26T16:05:37-06:00") },
  residualModel: { plan: c("8e8ad7d", "2026-10-15T10:46:27-06:00"), result: c("cada453", "2026-10-15T11:00:02-06:00") },
  priceFeature: { plan: c("23d2b00", "2026-10-14T20:16:48-06:00"), result: c("71efa3a", "2026-10-14T21:29:54-06:00") },
  teamForm: both("dc01545", "2026-10-11T09:02:34-06:00"),
  projectionBias: { plan: c("6c7b16a", "2026-10-12T19:15:47-06:00"), result: c("b55fa79", "2026-10-12T19:34:18-06:00") },
  europeBias: both("44eddcd", "2026-10-15T09:23:36-06:00"),
  europeForm: { plan: c("8354e27", "2026-10-21T07:49:59-06:00"), result: c("2c3d5cb", "2026-10-21T07:51:03-06:00") },
  distributions: both("0774190", "2026-10-14T19:15:53-06:00"),
  historyCheck: { plan: c("52d61cb", "2026-10-17T12:51:30-06:00"), result: c("b4e838f", "2026-10-17T13:06:14-06:00") },
  upside: { plan: c("b53f571", "2026-11-01T12:16:03-06:00"), result: c("59f336d", "2026-11-01T13:11:22-06:00") },
  earlyHits: { plan: c("652ddfe", "2026-10-26T15:30:13-06:00"), result: c("2a74d6f", "2026-10-26T16:05:37-06:00") },
  teamNews: { plan: c("0774190", "2026-10-14T19:15:53-06:00") },
  newsAgent: { plan: c("545e499", "2026-12-30T21:49:06-06:00"), result: c("19b5af0", "2026-12-30T22:50:12-06:00") },
  chipTiming: { plan: c("a1211d4", "2026-11-15T08:49:49-06:00"), result: c("c525f8a", "2026-11-15T19:17:20-06:00") },
  freeHitBlank: { plan: c("09ad754", "2026-11-15T19:21:38-06:00"), result: c("e3600bc", "2026-11-15T20:56:44-06:00") },
  pointsByPart: { plan: c("57e84ca", "2026-11-21T14:35:31-06:00"), result: c("55ac535", "2026-11-21T15:20:38-06:00") },
  haulDampen: { plan: c("2fc51ea", "2026-11-21T14:48:45-06:00"), result: c("55ac535", "2026-11-21T15:20:38-06:00") },
  factorWeights: { plan: c("541bc6e", "2026-12-20T12:19:46-06:00"), result: c("9b4daa3", "2026-12-20T13:42:47-06:00") },
  chipAwarePlan: { plan: c("5258baa", "2027-01-01T09:13:40-06:00"), result: c("e6a3e5b", "2027-01-01T11:03:35-06:00") },
  chipBar: { plan: c("a24135a", "2027-01-01T10:15:03-06:00"), result: c("35499fb", "2027-01-01T13:29:24-06:00") },
  newsAgentRebuilt: { plan: c("1b9f910", "2026-12-30T23:15:14-06:00"), result: c("8b093f2", "2027-01-01T13:28:44-06:00") },
  repeatFlags: both("2d49188", "2027-01-01T08:56:44-06:00"),
} satisfies Record<string, Proof>;

export const LAB_TESTS: LabTest[] = [
  // ---- Shipped ----
  {
    label: "Ownership as an input",
    short: "Count how many managers own a player",
    plain: "It was meant to be in the model all along, but the training data had it as zero. Fixing that was the biggest win.",
    est: 122, lo: 26, hi: 216, seasons: [59, 63], heldBack: [65, 14],
    verdict: "shipped",
    question: "Does the share of managers who own a player help predict his points?",
    finding:
      "It was already listed as an input, but it was 0 on every training row while live rows held real percentages, so the model never learned from it. Filled in properly, it won both tuning seasons and both held-back ones.",
    harness: BACKTEST, proof: P.ownership,
  },
  {
    label: "Ten-game and season-long form",
    short: "Look back over the whole season, not just the last few games",
    plain: "On recent games alone, a good player in a cold month looks like a poor one on a hot run.",
    est: 102, lo: 9, hi: 187, seasons: [33, 69], heldBack: [42, 19],
    verdict: "shipped",
    question: "Should form look further back than the last three to five games?",
    finding:
      "Every other form input looked back three to five games, so a good player in a cold month read much like a poor one on a hot run. Accuracy barely moved (MAE within ±0.003): the gain is in which players get picked, not in the size of the projections.",
    harness: BACKTEST, proof: P.longForm,
  },
  {
    label: "Cup, European and international matches",
    short: "Track midweek cup and European games",
    plain: "Who played midweek, and for how long, helps show who gets rested.",
    est: 87, lo: 13, hi: 159, seasons: [67, 20], heldBack: [43, 11],
    verdict: "shipped",
    question: "Do rest and load from games FPL doesn't show say who will be rotated?",
    finding:
      "Every cup, European and international match of every Premier League club, from ESPN's public feed, linked to 97–98% of regular players. Who played midweek, and for how long, is what moved points. Adding their goals and shots in those games didn't (further down).",
    harness: BACKTEST, proof: P.otherMatches,
  },
  {
    label: "Average five models trained on different seeds",
    short: "Average five copies of the model",
    plain: "Kept for steadier picks, not for points. Separately trained versions now agree on 86–88% of the team, up from 75–78%.",
    est: 25, lo: -37, hi: 92, seasons: [11, 14], heldBack: [36, -12],
    verdict: "shipped",
    question: "Do five averaged models make steadier picks, at no cost in points?",
    finding:
      "Shipped on its own test, written down first: steadier picks at no cost. The starting XIs of independently trained versions agreed 86–88% of the time, up from 75–78%, in all four seasons, and points weren't worse (held back: +23 [−34, +82]).",
    harness: BACKTEST, proof: P.seedAveraging,
  },
  {
    label: "Plan transfers and chips together",
    short: "Plan transfers and chips together",
    plain: "Kept because the old way contradicted itself, not for points: it picked transfers first, then played a chip that changed the team.",
    note: "simulator",
    est: 3, lo: -40, hi: 44, seasons: [0, 3], heldBack: [5, 30],
    verdict: "shipped",
    question:
      "A Bench Boost counts all 15 players, but the planner chose that week's transfers as if the bench barely mattered. Should the transfers be planned around the chips?",
    finding:
      "No detectable effect on points: +3 on the tuning seasons, +35 [−26, +94] on the held-back ones, 14 of 20 runs ahead. The rule written first was to ship it unless it fell behind, because it removes a contradiction.",
    harness:
      "Season simulator with chips: each version plays its own transfers and chips all season, 5 seeds a season.",
    proof: P.chipAwarePlan,
  },

  // ---- Worse ----
  {
    label: "Last season's minutes and per-90 record",
    short: "Add last season's stats",
    plain: "Price and ownership already say who was good last year, so this mostly repeated them.",
    est: -147, lo: -237, hi: -56, seasons: [-80, -67],
    verdict: "worse",
    question: "Does a player's previous season add anything to this season's form?",
    finding:
      "Worse in both seasons. Last season's record overlaps with price and ownership, which the model already has, and accuracy barely moved: the loss is in which players it picked.",
    harness: BACKTEST, proof: P.modelBatch,
  },
  {
    label: "Deeper trees (depth 6, not 4)",
    short: "Make the model more complex",
    plain: "It learned patterns that were only noise, and picked worse teams in both seasons.",
    est: -145, lo: -252, hi: -39, seasons: [-34, -111],
    verdict: "worse",
    question: "Does a more flexible model pick better players?",
    finding: "Deeper trees fit more noise. Worse in both seasons, by 111 points in 2025-26.",
    harness: BACKTEST, proof: P.modelBatch,
  },
  {
    label: "Understat shot data",
    short: "Add detailed shot data from a second source",
    plain: "Ten more inputs that mostly repeated what the model already knew.",
    est: -111, lo: -198, hi: -27, seasons: [-14, -97],
    verdict: "worse",
    question: "Do shots, key passes, non-penalty xG, xGChain and xGBuildup help?",
    finding:
      "Linked to 99–100% of played rows, and accuracy didn't move. FPL's own per-match xG, xA and bonus data already describe shot volume and build-up; ten inputs that say nearly the same thing just give the trees more ways to split on noise.",
    harness: BACKTEST, proof: P.understat,
  },
  {
    label: "Pick the XI on points after autosubs",
    short: "Pick the starting team with substitutes in mind",
    plain: "It favoured players less sure to start. Most of them played anyway, and scored less.",
    note: "simulator",
    est: -37, lo: -75, hi: -4, seasons: [-13, -24],
    verdict: "worse",
    question: "Should the starting XI be the one with the most expected points after autosubs?",
    finding:
      "Right in principle, worse in practice: 0 of 6 runs ahead. The less certain starters it promotes almost always played and scored less. Expected points already prices rotation risk about right.",
    harness: SIMULATOR, proof: P.lineup,
  },

  // ---- No detectable effect ----
  {
    label: "Goals and shots in cup and European games",
    short: "Count goals and shots in cup and European games",
    plain: "Ahead in 9 of 10 runs, but it could still have been luck. So only rest and minutes made it in.",
    est: 81, lo: -4, hi: 168, seasons: [69, 12],
    verdict: "none",
    question: "On top of rest and load, does what players did in those games help?",
    finding:
      "Ahead in 9 of 10 runs, but the interval crosses zero, so only rest and load shipped. Weighted by the opponent's strength, it did no better (−17).",
    harness: BACKTEST, proof: P.otherMatches,
  },
  {
    label: "Value later weeks more (0.95 a week, not 0.85)",
    short: "Give later weeks more weight when planning",
    plain: "It helped one season (+110) and hurt the next (−49).",
    note: "branch test",
    est: 60, lo: -109, hi: 239, seasons: [110, -49],
    verdict: "none",
    question: "Should the six-week planner discount later weeks less?",
    finding: "Helped in 2024-25 and hurt in 2025-26. The 0.85 stays, now as a tested setting rather than an argued one.",
    harness: BRANCH, proof: P.horizonDecay,
  },
  {
    label: "Save chips for blank and double gameweeks",
    short: "Save chips for blank and double gameweeks",
    plain: "Ahead in 9 of 10 runs, but by too little to rule out luck.",
    note: "simulator",
    est: 26, lo: -44, hi: 103, seasons: [18, 8],
    verdict: "none",
    question:
      "Should Free Hit, Bench Boost and Triple Captain follow the fixture calendar (Free Hit in the biggest blank, Bench Boost in the biggest double) instead of the chip planner's projections?",
    finding:
      "Ahead in 9 of 10 runs, by less than the test can tell from noise, so the planner stays. Nearly all of the gap is the second-half Free Hit: +24 in the biggest blank, +11 where the planner put it, mostly a double. A first-half Free Hit was worth about nothing either way. Perfect hindsight would add about 150 a season.",
    harness:
      "Season simulator with chips: each chip's realised gain scored in every week of the model's own season, 5 seeds a season.",
    proof: P.chipTiming,
  },
  {
    label: "Count the bench at 3%, not 12%",
    short: "Care less about the bench",
    plain: "No version was clearly better, so the bench counts as much as it did before.",
    est: 25, lo: -10, hi: 62,
    verdict: "none",
    question: "Does valuing bench players less move money into the starting XI and score more?",
    finding:
      "No weight (6%, 3% or 1%) came out better in the backtest. In the simulator, 3% changed 32 of 216 weekly decisions and did slightly worse on them (−36 [−85, +11]). The expensive bench came from the squad builder, not this weight.",
    harness: BACKTEST, proof: P.benchWeight,
  },
  {
    label: "Strength of recent opponents",
    short: "Check who a player's good games came against",
    plain: "The model already sees how strong the next opponent is and how good a player's chances are. This added nothing.",
    est: 18, lo: -65, hi: 99, seasons: [8, 10],
    verdict: "none",
    question: "Does it matter who a player's recent form came against?",
    finding:
      "The model already sees each upcoming opponent's strength and each player's underlying chances (xG, xA); adjusting past form for the opponents faced adds nothing it can turn into points.",
    harness: BACKTEST, proof: P.opponentForm,
  },
  {
    label: "Form scaled by opponent strength",
    short: "Adjust form for how strong each opponent was",
    plain: "Ahead in only 3 of 10 runs. Opponent strength is already in the model.",
    est: 11, lo: -45, hi: 66, seasons: [16, -5],
    verdict: "none",
    question: "Should xG, xGI and points be scaled by how strong each opponent was?",
    finding: "Ahead in 3 of 10 runs. Same reason as above: the opponent is already in the model.",
    harness: BACKTEST, proof: P.opponentForm,
  },
  {
    label: "The crowd's captain",
    short: "Captain the player most managers own when it's close",
    plain: "It changed the captain in about one week in four, and the points came out even.",
    est: 11, lo: -23, hi: 44, seasons: [20, -10],
    verdict: "none",
    question: "Should the armband go to the most-owned player within a point of the best projection?",
    finding:
      "The armband changed hands in 24% of gameweeks and the points came out even. Ownership is already an input, so the crowd's pick carries nothing the projection lacks.",
    harness: BACKTEST, proof: P.captainCrowd,
  },
  {
    label: "This season's team form, with last season's ratings",
    short: "Add how each team is playing this season",
    plain: "+13 one season, −7 the other. No real difference.",
    est: 6, lo: -118, hi: 123, seasons: [13, -7],
    verdict: "none",
    question: "Run exactly as live works, does this season's team form help?",
    finding: "Both sides rated teams on last season's ratings, as the live model must. No detectable effect, so team form stays off.",
    harness: BACKTEST, proof: P.laggedTeamForm,
  },
  {
    label: "Injured players' later weeks, by return dates",
    short: "Use return dates for injured players",
    plain: "It changed 11 of 222 weekly decisions, and won nothing I could measure.",
    note: "branch test",
    est: 5, lo: -26, hi: 33, seasons: [5, 0],
    verdict: "none",
    question: "Should an injured player's later weeks count by his expected return, not a flat tenth?",
    finding: "It changed 11 of 222 weekly decisions, all in 2024-25, and none in 2025-26. Nothing measurable won.",
    harness: BRANCH, proof: P.horizonAvailability,
  },
  {
    label: "Team form from betting odds",
    short: "Work out team form from betting odds",
    plain: "+4 one season, −3 the other. No real difference.",
    est: 1, lo: -107, hi: 111, seasons: [4, -3],
    verdict: "none",
    question: "Does team form built from the goals the odds expected improve on last season's ratings?",
    finding: "No detectable effect: +4 and −3.",
    harness: BACKTEST, proof: P.marketRatings,
  },
  {
    label: "Recent-xG team form added to the ratings",
    short: "Add the chances each team has made and allowed lately",
    plain: "It helped one season by 41 points and hurt the other by 41.",
    est: 0, lo: -110, hi: 112, seasons: [41, -41],
    verdict: "none",
    question: "Does recent xG for and against add to the published team ratings?",
    finding: "Helped one season and hurt the other by the same amount.",
    harness: BACKTEST, proof: P.teamFormAdd,
  },
  {
    label: "Pull the top projections toward the average",
    short: "Tone down the highest predictions",
    plain: "The predictions got a little more accurate, but the order of players barely changed, so the points didn't either.",
    est: -1, lo: -54, hi: 53, seasons: [20, -21],
    verdict: "none",
    question: "The top projections run high out of sample. Does shrinking them win points?",
    finding:
      "Shrinking fixes the spread, but squads are picked on the order of projections, which it barely changes. Accuracy a little better, points the same.",
    harness: BACKTEST, proof: P.projectionShrink,
  },
  {
    label: "FPL's team ratings as shown at each kickoff",
    short: "Use team ratings exactly as they stood on the day",
    plain: "Newer ratings had looked worth about 100 points a season. That was hindsight leaking in. Tested fairly, the gain vanished.",
    est: -3, lo: -131, hi: 122, seasons: [-73, 70],
    verdict: "none",
    question: "Is the model losing points by rating teams on last season's ratings?",
    finding:
      "The archive keeps only FPL's end-of-season ratings, which made fresh ratings look worth about 100 points a season. Rated with the versions published before each kickoff, the gap vanished: it was hindsight (+202 [+42, +367]). Team-ratings work stopped here.",
    harness: BACKTEST, proof: P.ratingsHindsight,
  },
  {
    label: "Chips only in a week worth 1.5 normal ones",
    short: "Only play a chip when the week clearly stands out",
    plain: "Few weeks stand out that much, so the chips sat unused and were played at the deadline instead.",
    note: "simulator",
    est: -33, lo: -90, hi: 24, seasons: [-5, -28],
    verdict: "none",
    question:
      "The planner plays a chip in its best-looking week, even if that week is barely better than the rest. Should it wait for one that clearly beats a normal week?",
    finding:
      "Behind in both seasons. Every second-half Bench Boost waited until gameweek 38 and scored 9.5 a play instead of 12.8. It also didn't stop the early Free Hit it was partly meant for: the model rated those weeks highly, so they cleared the bar and still lost 11 points.",
    harness:
      "Season simulator with chips, where later double and blank gameweeks stay hidden until four weeks before, 5 seeds a season.",
    proof: P.chipBar,
  },
  {
    label: "Free Hit saved for the biggest blank",
    short: "Save the Free Hit chip for the biggest blank week",
    plain: "It looked good on the two seasons it came from (+29), then failed on two new ones (−3).",
    note: "simulator, held back",
    est: -3, lo: -98, hi: 75, heldBack: [21, -24],
    verdict: "none",
    question:
      "The chip timing test found the second-half Free Hit doing better in the biggest blank gameweek. Should it always go there, with the planner timing the other chips?",
    finding:
      "The idea came from 2024-25 and 2025-26 (+29 there), so it was decided on the two held-back seasons, run once. The pattern reversed: the planner's late double gameweeks beat the blank by 15 a play, and 2023-24's 12-club blank was worth only +11 to a Free Hit. The planner stays.",
    harness:
      "Season simulator with chips: each chip's realised gain scored in every week of the model's own season, 5 seeds a season, decided on 2022-23 and 2023-24.",
    proof: P.freeHitBlank,
  },
  {
    label: "Predict goals, assists, clean sheets and bonus separately",
    short: "Predict goals, assists and clean sheets separately",
    plain: "A little more accurate in one season, but it didn't pick better teams.",
    est: -22, lo: -149, hi: 103, seasons: [10, -32],
    verdict: "none",
    question:
      "The model predicts a player's total points in one go, but a goal is worth 6, 5 or 4 depending on position. Most published forecasters predict each part and add them up with FPL's scoring. Is that better?",
    finding:
      "Accuracy improved a little in one season and was level in the other, and points didn't move. The total-points model already learns the scoring from position and form, so splitting it mostly changes which close call comes out on top.",
    harness: BACKTEST, proof: P.pointsByPart,
  },
  {
    label: "Mark down a player straight after a big game, early in the season",
    short: "Mark a player down after a huge game",
    plain: "Early in a season they do score about a point less than predicted, but correcting it didn't win points.",
    est: -7, lo: -36, hi: 19, seasons: [-21, 14],
    verdict: "none",
    question:
      "Early in a season, a player coming off a 10+ point game scores about a point less than projected, in all four seasons replayed. Does taking that point off win points?",
    finding:
      "The miss is real, but correcting it split the seasons: −21 and +14. Each season's correction was measured on the other season, so this is a fair test. The players it marks down are mostly close calls either way.",
    harness: BACKTEST, proof: P.haulDampen,
  },
  {
    label: "Turn down the inputs that push too hard",
    short: "Turn down the inputs that push too hard",
    plain: "More accurate, but no better at picking: +40 one season, −31 the next.",
    est: 9, lo: -81, hi: 99, seasons: [40, -31],
    verdict: "none",
    question:
      "Five of the model's seven input groups move projections more than results support. Does scaling each back by the measured amount pick better squads?",
    finding:
      "More accurate, no better at picking: +40 one season, −31 the next. The same players mostly stay on top, and the swaps it causes are close calls. Each season's correction was measured on other seasons.",
    harness: BACKTEST, proof: P.factorWeights,
  },
  {
    label: "Half the model, half a straight line",
    short: "Mix in a much simpler model",
    plain: "Ahead in both seasons, but by too little to rule out luck.",
    est: 48, lo: -72, hi: 164, seasons: [34, 14],
    verdict: "none",
    question: "The trees chase noise in the form inputs. Does averaging them with a plain linear model pick better?",
    finding:
      "The best of five tried together: ahead in both seasons and 7 of 10 runs, and slightly more accurate. But the interval crosses zero by a long way, so by the rule it isn't used.",
    harness: BACKTEST, proof: P.factorWeights,
  },
  {
    label: "Simpler trees (depth 3, not 4)",
    short: "Make the model simpler",
    plain: "A little more accurate, but no better at picking teams.",
    est: -19, lo: -95, hi: 55, seasons: [-26, 6],
    verdict: "none",
    question: "Deeper trees fit noise and lost points. Would shallower ones gain some?",
    finding: "A little more accurate, no better at picking: −26 and +6. Four levels stays.",
    harness: BACKTEST, proof: P.factorWeights,
  },
  {
    label: "Inputs may only push the sensible way",
    short: "Never let better form lower a prediction",
    plain: "Sometimes it does, which looks odd. But stopping it didn't win any points.",
    est: -29, lo: -172, hi: 116, seasons: [-18, -11],
    verdict: "none",
    question:
      "Raise a player's last-three-match xGI, hold everything else, and the projection falls for 42% of likely starters. Does forbidding that win points?",
    finding:
      "No. The overlapping form inputs trade off against each other, so one of them pointing the wrong way looks odd but does no measurable harm to the picks.",
    harness: BACKTEST, proof: P.factorWeights,
  },
  {
    label: "Past seasons rescored under today's rules",
    short: "Rescore old seasons under today's rules",
    plain: "FPL now gives points for defending, so old seasons were scored differently. Converting them picked worse teams this season.",
    note: "2026-27 replay",
    est: -38, lo: -68, hi: -2,
    verdict: "none",
    question:
      "FPL added defensive-contribution points in 2025-26, so older training seasons are scored under old rules. Does rebuilding 2024-25 under today's rules help?",
    finding:
      "The mismatch is real and the rebuild matches FPL's own points in 99.8% of appearances, but it picked worse squads: level in the 2025-26 backtest, behind on all five seeds this season. Not used.",
    harness: "2026-27 replayed week by week (gameweeks 2–15) with the live model's training data, 5 seeds.",
    proof: P.factorWeights,
  },
  {
    label: "Season stage (matches played)",
    short: "Tell the model how far into the season it is",
    plain: "+34 one season, −47 the other.",
    est: -13, lo: -70, hi: 44, seasons: [34, -47],
    verdict: "none",
    question: "Does telling the model how far into the season it is fix early over-projection?",
    finding: "Split: +34 in one season, −47 in the other.",
    harness: BACKTEST, proof: P.seasonStage,
  },
  {
    label: "Train on stale team ratings, as live plays on them",
    short: "Train on last season's team ratings",
    plain: "The live model has to use last season's ratings. Training it on them too didn't help.",
    note: "2025-26 only",
    est: -14, lo: -85, hi: 58,
    verdict: "none",
    question: "Does the model trust last season's ratings too much because it learned on fresh ones?",
    finding: "Teaching it on stale ratings didn't win points, so that trust isn't what costs them.",
    harness: BACKTEST, proof: P.staleRatings,
  },
  {
    label: "Early-season tilt toward points per match",
    short: "Lean on recent points early in the season",
    plain: "Teams picked this way scored less in both seasons.",
    est: -18, lo: -45, hi: 9, seasons: [-11, -7],
    verdict: "none",
    question: "Should recent points per match count for more in gameweeks 1–10?",
    finding:
      "The error fit said recent points deserved a little more weight early on. Squads picked on it lost points in both seasons.",
    harness: BACKTEST, proof: P.formTilt,
  },
  {
    label: "Club rotation rate",
    short: "Track how often each club rotates",
    plain: "It made the model jumpy about every player at a club that rotates.",
    est: -19, lo: -80, hi: 43, seasons: [12, -31],
    verdict: "none",
    question: "Does how often a club changes its starters help predict minutes?",
    finding: "It made the minutes model jumpier about every player at a club that rotates.",
    harness: BACKTEST, proof: P.rotationCalibration,
  },
  {
    label: "Odds-based ratings replacing last season's",
    short: "Swap team ratings for betting odds",
    plain: "No clear difference. Every free replacement I tried failed to beat last season's ratings.",
    est: -28, lo: -128, hi: 75, seasons: [14, -42],
    verdict: "none",
    question: "Can a free, current rating replace last season's FPL ratings?",
    finding: "No detectable effect, behind in 2025-26. Every free replacement tried failed to beat last season's ratings.",
    harness: BACKTEST, proof: P.marketReplace,
  },
  {
    label: "Points-if-60+ calibrated to real averages",
    short: "Correct predictions that run too high",
    plain: "It pulled the star players down, and the teams it picked scored less.",
    est: -29, lo: -123, hi: 69, seasons: [6, -35],
    verdict: "none",
    question: "Does correcting the top-end over-projection pick better squads?",
    finding: "It pulled the premium players down, and squads built on it scored less.",
    harness: BACKTEST, proof: P.rotationCalibration,
  },
  {
    label: "Yellow and red cards",
    short: "Count yellow and red cards",
    plain: "Who gets booked is too small a difference to change who gets picked.",
    est: -31, lo: -116, hi: 52, seasons: [4, -35],
    verdict: "none",
    question: "Does knowing who gets booked change who's worth picking?",
    finding:
      "A yellow costs 1 point and the model already learns the average card cost from the scores it trains on. Who gets booked is too small a difference to change its picks.",
    harness: BACKTEST, proof: P.bookings,
  },
  {
    label: "Net transfers in before the deadline",
    short: "Follow who managers are buying",
    plain: "It got a little better at saying who plays, yet the teams scored less in both seasons.",
    est: -47, lo: -127, hi: 35, seasons: [-25, -22],
    verdict: "none",
    question: "Does where the crowd is moving predict points?",
    finding: "The minutes model got a little better at saying who plays 60+ in both seasons, yet the squads scored less in both.",
    harness: BACKTEST, proof: P.transferFlow,
  },
  {
    label: "A second model that learns the first one's mistakes",
    short: "Add a second model to fix the first one's mistakes",
    plain: "Behind in 3 of 4 runs, so I stopped early. One season's mistakes don't carry over to the next.",
    note: "2024-25 only, stopped",
    est: -51, lo: -166, hi: 53,
    verdict: "none",
    question: "Can a correction model fix the patterns in the main model's misses?",
    finding:
      "Behind in 3 of 4 seeds, so it could no longer pass and the rest was stopped. It also predicted slightly worse on the season it wasn't fitted on: one season's misses don't carry to the next.",
    harness: BACKTEST, proof: P.residualModel,
  },
  {
    label: "Season rates per 90 minutes",
    short: "Use rates per 90 minutes, not per match",
    plain: "Behind in both seasons. They were near-copies of what the model already had.",
    est: -61, lo: -130, hi: 14, seasons: [-36, -25],
    verdict: "none",
    question: "Are per-90 rates better than per-match averages?",
    finding: "Behind in both seasons. Long-run form already gives the model a player's level; per-90 versions are near-duplicates.",
    harness: BACKTEST, proof: P.modelBatch,
  },
  {
    label: "Long windows for starts, xG, xA and clean sheets",
    short: "Take the long view on every stat",
    plain: "It worked for points. For everything else, it mostly repeated the same thing.",
    est: -66, lo: -157, hi: 27, seasons: [-7, -58],
    verdict: "none",
    question: "Long-run form worked for points. Does it work for every other input too?",
    finding: "Behind in both seasons: more near-duplicate inputs.",
    harness: BACKTEST, proof: P.modelBatch,
  },
  {
    label: "Form trend: last three games against the season",
    short: "Spot players heating up or cooling down",
    plain: "Behind in both seasons, though not by enough to be sure.",
    est: -75, lo: -161, hi: 11, seasons: [-44, -30],
    verdict: "none",
    question: "Does a player heating up or cooling down tell the model more than his level?",
    finding: "Behind in both seasons.",
    harness: BACKTEST, proof: P.modelBatch,
  },
  {
    label: "Drop price and ownership",
    short: "Ignore price and popularity",
    plain: "Behind in 8 of 10 runs, so both stay in.",
    est: -99, lo: -249, hi: 46, seasons: [-22, -77],
    verdict: "none",
    question: "Would the model be better without both market inputs?",
    finding: "Behind in both seasons, 8 of 10 runs.",
    harness: BACKTEST, proof: P.priceFeature,
  },
  {
    label: "Team strength from recent xG, replacing FPL's ratings",
    short: "Rate teams only on their recent chances",
    plain: "A few matches say less about a team than a whole season does. One season was far worse (−153).",
    est: -119, lo: -292, hi: 51, seasons: [34, -153],
    verdict: "none",
    question: "Does each team's recent xG rate it better than FPL's published ratings?",
    finding:
      "2025-26 alone was clearly worse (−153 [−276, −24]), and a replay of 2026-27 was worse on every seed. A few matches of xG are noisier than a rating built on a whole season of squad quality.",
    harness: BACKTEST, proof: P.teamForm,
  },
  {
    label: "Drop price as an input",
    short: "Ignore price",
    plain: "It lost points in all 10 runs. Price says something about quality that form doesn't.",
    est: -128, lo: -287, hi: 30, seasons: [-61, -67],
    verdict: "none",
    question: "Is price a stale reputation signal the model would be better without?",
    finding:
      "Asked after the model started an expensive, out-of-form forward. Taking price out lost points in all 10 runs: it carries a judgement of quality the form inputs don't.",
    harness: BACKTEST, proof: P.priceFeature,
  },
];

export const LAB_CHECKS: LabCheck[] = [
  {
    title: "Are some player types projected too low as a rule?",
    outcome: "No bias found",
    result:
      "Attackers against steady defenders: +0.02 points a match [−0.43, +0.41]. Players back from one missed match and one-big-game scorers: no bias either.",
    proof: P.projectionBias,
  },
  {
    title: "Are players who just played in Europe projected wrong?",
    outcome: "No bias found",
    result: "Midweek starters scored −0.08 points [−0.32, +0.14] against players with no midweek game.",
    proof: P.europeBias,
  },
  {
    title: "Does form in European, cup and international games predict the model's misses?",
    outcome: "Stopped at step 1",
    result: "+0.04 points [−0.21, +0.29]: no signal, so steps 2 and 3 were never built.",
    proof: P.europeForm,
  },
  {
    title: "Do the probabilities come true as often as they say?",
    outcome: "Two passed, one fixed",
    result:
      "Ranges and chances of 10+ points held up on seasons they weren't fitted on, within 2 points in every bin. Head-to-heads failed: a \"70%\" favourite won 65–68%. Scaling their log-odds fixed it, stated as a correction made after seeing the result.",
    proof: P.distributions,
  },
  {
    title: "Does each thing the model looks at count for the right amount?",
    outcome: "Five of seven push too hard",
    result:
      "Three past seasons replayed, keeping how far each input moved every projection. Price and ownership is weighted right (+0%). Fixtures push 24% too hard, recent form 40%, season form 41%, and defending and minutes more. Nothing is weighted too softly.",
    proof: P.factorWeights,
  },
  {
    title: "How much past data should the model train on?",
    outcome: "Unchanged",
    result:
      "Judged on 2026-27 itself. No alternative cleared the bar set beforehand (ahead on 4 of 5 seeds and by 10+ points). Training on this season alone was 66 points worse.",
    proof: P.historyCheck,
  },
  {
    title: "Does picking on a player's good day buy more huge seasons?",
    outcome: "Closed",
    result:
      "One version came close on the tuning seasons. On the held-back seasons it gave fewer huge seasons, 0.3% and 0.2% against 1%, and cost points.",
    proof: P.upside,
  },
  {
    title: "Should the planner avoid −4 hits before gameweek 9?",
    outcome: "No detectable effect",
    result: "+41 in 2024-25, all from one hit. In 2025-26 no early hits were advised, so nothing changed.",
    proof: P.earlyHits,
  },
  {
    title: "Does the AI team-news reader make good calls?",
    outcome: "Judged live",
    result:
      "There are no archived press conferences, so it can't be backtested. \"Out\" calls must be right 85% of the time to stay on, and rotation calls must be right 60% of the time over 30 checks before they change anything. Verdict at the gameweek 19 deadline.",
    proof: P.teamNews,
  },
  {
    title: "Does an AI agent that checks the news reader's doubtful calls get more of them right?",
    outcome: "Failed twice, watch-only",
    result:
      "It searches again, opens stories and gives its own chance that a player starts. On 53 past calls it was more accurate than the reader (Brier score 0.147 against 0.174; lower is better) but missed one part of its pass mark. On 30 calls it hadn't seen, it was no better (0.176 against 0.161). So it was rebuilt, and the new version has its own test below.",
    proof: P.newsAgent,
  },
  {
    title: "Does the rebuilt AI agent judge doubtful players better than the news reader?",
    outcome: "Passed, still watch-only",
    result:
      "On 58 calls from last season that it had never seen, its Brier score was 0.190 against the reader's 0.296 (−0.107 [−0.174, −0.039]; lower is better). That met the bar, but it isn't shown to beat FPL's own percentage (0.237), and with every news story taken away it still scored 0.209, so the searching may add little. It can't touch the picks until it beats the reader and FPL's flag together on 30 live calls.",
    proof: P.newsAgentRebuilt,
  },
  {
    title: "Should a player with a history of injury flags be marked down once they're fit?",
    outcome: "Bug fixed",
    result:
      "A 15% cut, in the live model but never in a backtest, hit 205 of 483 available players by gameweek 19. It counted days flagged, not injuries, so one three-day knock cost a player all season. Players with the cut were projected 2.69 points and scored 3.29. Without it they'd have been projected 3.17, so it's gone.",
    proof: P.repeatFlags,
  },
];

/** The fixes to the test bench, each checked against the direction it should
 *  move the totals (research/2026-10-harness-v2). */
export const BENCH_FIXES: { fix: string; expected: string; measured: string }[] = [
  {
    fix: "Score a double-gameweek player per match, not once",
    expected: "More points, all of it in double weeks",
    measured: "+137 [+34, +273], every point in the 7 double weeks",
  },
  {
    fix: "Freeze prices at the deadline in six-week projections",
    expected: "Lower simulator totals: the leak flattered them",
    measured: "Totals were higher with the leak in 7 of 8 runs",
  },
  {
    fix: "Use injury flags as FPL published them before each deadline",
    expected: "Better accuracy",
    measured: "MAE 1.086 → 0.996 and 0.991 → 0.911",
  },
  {
    fix: "Each season's own transfer rules (banking up to 5, not 2)",
    expected: "Correct transfer counts",
    measured: "Unit tests; first-week banking matches a real team",
  },
];

/** "48 min", "1 h 22 min", "16 h": how long after the plan the result went in. */
export function gap(proof: Proof): string | null {
  if (!proof.plan || !proof.result || proof.plan.hash === proof.result.hash) return null;
  const mins = Math.round((Date.parse(proof.result.at) - Date.parse(proof.plan.at)) / 60000);
  if (mins < 60) return `${mins} min`;
  const h = Math.floor(mins / 60);
  const m = mins % 60;
  return h >= 6 || m === 0 ? `${h} h` : `${h} h ${m} min`;
}

/** "31 Oct 2026", in the timezone the commits were made in. */
export function commitDate(at: string): string {
  return new Date(at).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "America/Regina" });
}

/** Every study counted once (several tests can share one study's Proof), and
 *  how many of them have the plan in the history before the result. */
export function studyCount(): { studies: number; planFirst: number } {
  const proofs = new Set<Proof>([...LAB_TESTS.map((t) => t.proof), ...LAB_CHECKS.map((x) => x.proof)]);
  const planFirst = [...proofs].filter((p) => p.plan && (!p.result || p.plan.hash !== p.result.hash)).length;
  return { studies: proofs.size, planFirst };
}
