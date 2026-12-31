// File: ChipCall.tsx
// Path: var-ified-xi/frontend/components/ChipCall.tsx
//
// Play a chip this week, or don't: said on the home page, above the team it's
// played with, so nobody has to open Plan & chips to find out. <ChipLine> is
// the same call in one line, under the headline.

import Link from "next/link";
import type { OptimizedTeam } from "@/lib/types";
import { chipCall } from "@/lib/chipCall";
import { ChipToken, chipName } from "./ui";

const and = (names: string[]) =>
  names.length <= 1 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;

/** The call in one line, linking down to the section. Only when there's one to play. */
export function ChipLine({ team }: { team: OptimizedTeam }) {
  const call = chipCall(team);
  if (call?.kind !== "play") return null;
  return (
    <a
      href="#chip"
      className="group mt-5 flex w-fit animate-rise items-center gap-3 text-[19px] font-semibold leading-snug text-ink-100"
      style={{ animationDelay: "0.15s" }}
    >
      <ChipToken chip={call.chip} size={38} />
      <span className="underline decoration-line-strong decoration-2 underline-offset-4 group-hover:decoration-current">
        And play your {chipName(call.chip)}
      </span>
    </a>
  );
}

function Gain({ points, className }: { points: number; className: string }) {
  return (
    <p className={`font-display font-extrabold leading-none tabular-nums text-pts ${className}`}>
      +{points.toFixed(1)}
      <small className="ml-1.5 font-body text-[15px] font-medium text-ink-400">pts</small>
    </p>
  );
}

export default function ChipCall({ team }: { team: OptimizedTeam }) {
  const call = chipCall(team);
  if (!call) return null;

  let title: string;
  let why: string;
  let gain: number | null = null;

  if (call.kind === "active") {
    title = `${chipName(call.chip)} played.`;
    why = "You can only play one chip a week, so there's nothing else to decide.";
  } else if (call.kind === "play") {
    gain = call.gain;
    title = `Play your ${chipName(call.chip)}.`;
    if (call.chip === "bboost") {
      const total = team.predicted_total_points + (call.gain ?? 0);
      why = `${and(team.bench.map((p) => p.name))} score too, which takes this team from ${team.predicted_total_points.toFixed(1)} to ${total.toFixed(1)} projected points.`;
    } else if (call.chip === "3xc") {
      why = `${call.player ?? "Your captain"}'s points count three times this week, not twice.`;
    } else {
      why = "The team below is for this week only. Your own squad comes back next week.";
    }
    if (call.lastWeek) why += " Last chance: after this deadline it's gone.";
  } else {
    title = "No chip this week.";
    const { next, left, deadlineGw } = call;
    if (next) {
      why = `Next is your ${chipName(next.chip)}${next.player ? ` on ${next.player}` : ""}, planned for Gameweek ${next.gameweek}.`;
    } else if (left.length > 0) {
      why = `You're holding your ${and(left.map(chipName))}, with no week picked yet.`;
    } else {
      why = "You have none left to play right now.";
    }
    if (left.length > 0 && deadlineGw != null) {
      why += ` ${left.length === 1 ? "It has" : `All ${left.length} have`} to be played by Gameweek ${deadlineGw}.`;
    }
  }

  const left = call.kind === "hold" ? call.left : [];

  return (
    <section
      id="chip"
      aria-label="This week's chip"
      className={`mb-10 scroll-mt-32 border-y border-line-strong py-6 ${
        call.kind === "hold" ? "" : "grid grid-cols-[auto_1fr] items-center gap-x-5 sm:grid-cols-[auto_minmax(0,auto)_1fr] sm:gap-x-7"
      }`}
    >
      {call.kind !== "hold" && <ChipToken chip={call.chip} size={64} className="animate-pop self-start sm:self-center" />}
      <div className="min-w-0">
        <h3 className="headline text-[30px] sm:text-[38px]">{title}</h3>
        {gain != null && <Gain points={gain} className="mt-2 text-[40px] sm:hidden" />}
        <p className="mt-2 max-w-[58ch] text-[15px] leading-relaxed text-ink-300">{why}</p>
        {left.length > 0 && (
          <p className="mt-3 flex items-center gap-2 text-[14px] text-ink-400">
            Still to play
            {left.map((c) => (
              <ChipToken key={c} chip={c} size={30} />
            ))}
          </p>
        )}
        <Link href="/plan#chips" className="mt-3 inline-block text-[14px] font-medium text-ink-100 underline decoration-line-strong underline-offset-4 hover:decoration-current">
          See the chip plan
        </Link>
      </div>
      {gain != null && <Gain points={gain} className="hidden whitespace-nowrap pl-4 text-[60px] sm:block" />}
    </section>
  );
}
