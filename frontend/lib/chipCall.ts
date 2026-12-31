// File: chipCall.ts
// Path: var-ified-xi/frontend/lib/chipCall.ts
//
// This week's chip, yes or no, for the home page. It reads the same plan as
// the Plan & chips page and the deadline email (scenarios[0]), so the three
// can't disagree.

import { freeHitNow } from "./freeHit";
import type { ChipPlacement, ChipSuggestion, OptimizedTeam } from "./types";

type Chip = ChipSuggestion["chip"];

export type ChipCall =
  /** Already played: one chip a week, so nothing else to decide. */
  | { kind: "active"; chip: Chip }
  | { kind: "play"; chip: Chip; gain: number | null; player: string | null; lastWeek: boolean }
  /** Not this week. `next` is the soonest one the plan has placed. */
  | { kind: "hold"; next: ChipPlacement | null; left: Chip[]; deadlineGw: number | null };

export function chipCall(team: OptimizedTeam): ChipCall | null {
  if (team.active_chip && team.active_chip.gameweek === team.gameweek) {
    return { kind: "active", chip: team.active_chip.chip };
  }
  if (team.mode !== "transfer_plan") return null;

  const deadlineGw = team.chip_plan?.deadline_gw ?? team.chip_expiry?.deadline_gw ?? null;
  const lastWeek = deadlineGw != null && deadlineGw === team.gameweek;
  const fh = freeHitNow(team);
  if (fh) return { kind: "play", chip: "freehit", gain: fh.gain, player: null, lastWeek };

  const placed = team.chip_plan?.scenarios[0]?.plan ?? [];
  // A Free Hit without its team is an order nobody could follow, so the email
  // doesn't give it and neither does this.
  const now = placed.find((p) => p.now && p.gameweek === team.gameweek && p.chip !== "freehit");
  if (now) return { kind: "play", chip: now.chip, gain: now.value, player: now.player, lastWeek };

  const next = placed
    .filter((p) => team.gameweek != null && p.gameweek > team.gameweek)
    .sort((a, b) => a.gameweek - b.gameweek)[0];
  return { kind: "hold", next: next ?? null, left: team.chip_expiry?.chips_left ?? [], deadlineGw };
}
