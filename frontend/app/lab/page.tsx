// File: page.tsx
// Path: var-ified-xi/frontend/app/lab/page.tsx
//
// The lab. On top, a review room you can walk round, its monitors showing
// what the model picked, what every call scored, every idea tried on it, the
// season so far and the next deadline (components/VarRoom.tsx). Below, the
// same story in a few lines of plain reading, with the statistics, the fixes
// to the replay and the dates folded away (lib/lab.ts has the numbers).

import type { Metadata } from "next";
import type { ReactNode } from "react";
import { getTeamData } from "@/lib/getTeamData";
import PageShell, { NoData } from "@/components/PageShell";
import LabChart, { ProofLine, signed } from "@/components/LabChart";
import VarRoom from "@/components/VarRoom";
import { BENCH_FIXES, LAB_CHECKS, LAB_TESTS, studyCount } from "@/lib/lab";
import type { NextCall } from "@/lib/room/screens";

const KEPT = LAB_TESTS.filter((t) => t.verdict === "shipped").length;

export const metadata: Metadata = {
  title: "The lab — VAR-ified XI",
  description: `Step into the review room: every team the model picked, every call it made against what happened, and the ${LAB_TESTS.length} ideas tested on it, ${KEPT} of which made it in.`,
};

/** The ones that made it in, biggest gain first, in a few words each. */
const IN_USE: { label: string; title: string; body: string }[] = [
  {
    label: "Ownership as an input",
    title: "Fixed a dead input",
    body: "The model was meant to know how many managers own each player. In training, it was always zero.",
  },
  {
    label: "Ten-game and season-long form",
    title: "Gave it a longer memory",
    body: "It now looks at the whole season, not just the last few games.",
  },
  {
    label: "Cup, European and international matches",
    title: "Made it watch midweek games",
    body: "Players with tired legs get rested. Cup and European games show who.",
  },
  {
    label: "Average five models trained on different seeds",
    title: "Averaged five copies of it",
    body: "Kept because its picks are steadier. The points gain alone could be luck.",
  },
  {
    label: "Plan transfers and chips together",
    title: "Planned transfers and chips together",
    body: "Kept because the old way contradicted itself. The points gain could be luck.",
  },
];

/** One line of the small print, folded until asked for. */
function Fold({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="group">
      <summary className="flex min-h-[60px] cursor-pointer list-none items-center justify-between gap-6 py-3 text-[20px] font-bold leading-snug text-ink-100 marker:content-none [&::-webkit-details-marker]:hidden">
        {title}
        <span aria-hidden className="flex-none text-[22px] font-normal leading-none text-ink-400 transition-transform group-open:rotate-45">
          +
        </span>
      </summary>
      <div className="pb-8 pt-1 text-[16.5px] leading-relaxed text-ink-200">{children}</div>
    </details>
  );
}

export default function LabPage() {
  const team = getTeamData();
  if (!team) return <NoData />;
  const { studies, planFirst } = studyCount();
  const week = team.transfer_plan?.weeks[0];
  const next: NextCall = {
    gw: team.gameweek ?? 0,
    deadline: team.deadline ?? "",
    captain: team.starting_xi.find((p) => p.is_captain)?.name ?? "",
    out: week?.transfers_out.map((p) => p.name) ?? [],
    in: week?.transfers_in.map((p) => p.name) ?? [],
  };

  return (
    <PageShell team={team} chalk={false} bleed>
      <h1 className="sr-only">The lab: what the model picked, what it got and what I&rsquo;ve tried</h1>
      <VarRoom next={next} />

      <div className="mx-auto max-w-3xl px-4 pb-16 pt-12 sm:px-6 sm:pb-24 sm:pt-16">
        <h2 className="text-[30px] font-extrabold leading-tight text-ink-100 sm:text-[38px]">
          {LAB_TESTS.length} ideas tested, {KEPT} kept
        </h2>
        <p className="mt-4 text-[18px] leading-relaxed text-ink-200">
          To get in, an idea has to win more points when the model replays past seasons, by more than luck could explain, and then
          do it again on two seasons it has never seen. I write down that bar before I see any result.
        </p>
        <table className="mt-8 w-full border-t border-line-strong text-left">
          <caption className="sr-only">The ideas in use and the points each won over two replayed seasons</caption>
          <tbody>
            {IN_USE.map((g) => (
              <tr key={g.label} className="border-b border-line align-baseline">
                <th scope="row" className="py-4 pr-5 font-normal">
                  <span className="block text-[18px] font-bold leading-snug text-ink-100">{g.title}</span>
                  <span className="mt-1 block text-[16.5px] leading-snug text-ink-200">{g.body}</span>
                </th>
                <td className="whitespace-nowrap py-4 text-right text-[26px] font-extrabold tabular-nums text-ink-100">
                  {signed(LAB_TESTS.find((t) => t.label === g.label)!.est)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-3 text-[15.5px] text-ink-300">Extra points over two replayed seasons.</p>
      </div>

      <section id="detail" aria-labelledby="detail-h" className="mx-auto max-w-6xl scroll-mt-32 px-4 pb-16 sm:px-6 sm:pb-24">
        <h2 id="detail-h" className="text-[26px] font-extrabold leading-tight text-ink-100 sm:text-[32px]">
          The full working
        </h2>
        <div className="mt-6 divide-y divide-line border-y border-line">
          <Fold title={`All ${LAB_TESTS.length} as a list, with ranges`}>
            <LabChart />
          </Fold>

          <Fold title="My best result was wrong, so I took it back">
            <p className="max-w-[68ch]">
              The project&rsquo;s old headline was +299 points, from a stricter rule on &minus;4 hits. It was measured on a
              replay that had bugs in it. On the fixed one it came to &minus;1 [&minus;92, +97]: no detectable effect.
            </p>
            <p className="mt-3 max-w-[68ch]">
              I also dropped a benchmark. FPL&rsquo;s own archived expected points built squads scoring about 99 a week, two
              thirds of perfect hindsight, which no forecast made before a deadline can do. They&rsquo;re recorded after
              lineups are known.
            </p>
          </Fold>

          <Fold title={`${BENCH_FIXES.length} fixes to the replay itself`}>
            <p className="max-w-[68ch]">
              An audit found the replay wasn&rsquo;t playing the real game. For each fix I wrote down which way it should move
              the totals, so one that moved them the wrong way would point at a bug in the fix.
            </p>
            <ul className="mt-4 divide-y divide-line border-y border-line">
              {BENCH_FIXES.map((f) => (
                <li key={f.fix} className="grid gap-x-6 gap-y-1 py-3.5 text-[14.5px] md:grid-cols-3">
                  <span className="font-semibold text-ink-100">{f.fix}</span>
                  <span>Expected: {f.expected}</span>
                  <span className="text-ink-200">Measured: {f.measured}</span>
                </li>
              ))}
            </ul>
          </Fold>

          <Fold title="How the statistics work">
            <div className="max-w-[68ch] space-y-3">
              <p>
                Each week the model trains only on what was known before that deadline, picks a team and is scored on what
                actually happened, autosubs and captain fallback included. It&rsquo;s judged on points, not accuracy: you field
                15 of ~600 players, so a lower average error can still pick a worse team.
              </p>
              <p>
                Changing nothing but the random seed moved a two-season replay from 4,443 to 4,618 points, with accuracy
                identical to three decimals. So every comparison runs on several seeds, usually five, week against week, with a 95%
                interval from a block bootstrap.
              </p>
              <p>
                Better means the interval is above zero and both seasons are ahead. Worse means below zero and both behind.
                Anything else is too close to call: the test can&rsquo;t tell, which isn&rsquo;t the same as the idea being
                wrong. A change that comes out better then runs once on 2022-23 and 2023-24, held back from all tuning, and ships
                only if it stays ahead in both.
              </p>
            </div>
          </Fold>

          <Fold title={`${LAB_CHECKS.length} questions that weren’t about points`}>
            <p className="max-w-[68ch]">
              Some questions are about whether the numbers are honest, not whether a change wins points. Same rule: the bar was
              set before the result.
            </p>
            <ul className="mt-4 divide-y divide-line border-y border-line">
              {LAB_CHECKS.map((q) => (
                <li key={q.title} className="grid gap-x-8 gap-y-1.5 py-4 md:grid-cols-[17rem_minmax(0,1fr)]">
                  <div>
                    <p className="font-semibold leading-snug text-ink-100">{q.title}</p>
                    <p className="mt-1 text-[13px] font-medium text-ink-400">{q.outcome}</p>
                  </div>
                  <div className="max-w-[68ch] text-[14.5px]">
                    <p>{q.result}</p>
                    <p className="mt-1.5 text-[13px] text-ink-400">
                      <ProofLine proof={q.proof} />
                    </p>
                  </div>
                </li>
              ))}
            </ul>
          </Fold>

          <Fold title="Check the dates yourself">
            <p className="max-w-[68ch]">
              The ideas and questions here come from {studies} studies. Each study&rsquo;s plan and result are separate files, and
              the history shows when each went in: every commit on this page opens on GitHub. For {planFirst} of {studies} studies
              the plan is there first. For the other {studies - planFirst} they went in together, so for those the order rests on
              my word.
            </p>
          </Fold>
        </div>
      </section>
    </PageShell>
  );
}
