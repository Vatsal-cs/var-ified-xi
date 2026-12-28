// File: page.tsx
// Path: var-ified-xi/frontend/app/lab/page.tsx
//
// The lab: every idea tried on the model, the failures included, told as
// shots at goal. Bands of flat colour, one thing in each: a game in front of
// the goal, the four that went in, all of them on a pitch, and what counts as
// a goal. The statistics, the fixes to the replay and the dates are folded
// away at the end (lib/lab.ts has the numbers).

import type { Metadata } from "next";
import type { ReactNode } from "react";
import { getTeamData } from "@/lib/getTeamData";
import PageShell, { NoData } from "@/components/PageShell";
import LabChart, { ProofLine, signed } from "@/components/LabChart";
import LabMap from "@/components/LabMap";
import LabShots from "@/components/LabShots";
import { BENCH_FIXES, LAB_CHECKS, LAB_TESTS, studyCount } from "@/lib/lab";

export const metadata: Metadata = {
  title: "The lab — VAR-ified XI",
  description: `${LAB_TESTS.length} ideas for a better FPL model, each replayed on real seasons. ${
    LAB_TESTS.filter((t) => t.verdict === "shipped").length
  } made it in. Call the shots yourself, then see them all, the failures included.`,
};

/** The ones that went in, biggest gain first, in a few words each. */
const GOALS: { label: string; title: string; body: string }[] = [
  {
    label: "Ownership as an input",
    title: "Fixed a dead input",
    body: "The model was meant to know how many managers own each player. In training, it was always zero.",
  },
  {
    label: "Ten-game and season-long form",
    title: "Gave it a longer memory",
    body: "It now looks at the whole season, not just the last few games. Recent form is overrated.",
  },
  {
    label: "Cup, European and international matches",
    title: "Made it watch midweek",
    body: "Players with tired legs get rested. Cup and European games show who.",
  },
  {
    label: "Average five models trained on different seeds",
    title: "Asked five copies, not one",
    body: "Kept because its picks are steadier. The points gain alone could be luck.",
  },
];

const CHECKS: { ask: string; how: string }[] = [
  { ask: "Did it score more?", how: "The model replays two past seasons, picking a team each week with only what it knew then." },
  { ask: "By more than luck?", how: "It runs several times. If luck could explain the gain, it’s a miss." },
  { ask: "Does it work again?", how: "It has to win on two more seasons it has never seen." },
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
  const count = (v: string) => LAB_TESTS.filter((t) => t.verdict === v).length;

  const wrap = "mx-auto max-w-6xl px-4 sm:px-6";
  const title = "font-headline text-[46px] font-extrabold leading-[0.95] tracking-[-0.02em] text-ink-100 sm:text-[72px]";

  return (
    <PageShell team={team} chalk={false} bleed>
      <LabShots />

      <section id="goals" aria-labelledby="goals-h" className="lab-gold scroll-mt-[var(--header-h)] py-14 sm:py-20">
        <div className={wrap}>
          <h2 id="goals-h" className={title}>
            The {count("shipped")} goals
          </h2>
          <ol className="mt-9 grid gap-x-10 gap-y-10 sm:mt-12 sm:grid-cols-2">
            {GOALS.map((g) => (
              <li key={g.label} className="grid grid-cols-[7.2rem_minmax(0,1fr)] items-start gap-x-5 sm:grid-cols-[11rem_minmax(0,1fr)]">
                <p className="font-display text-[68px] font-extrabold leading-[0.82] tabular-nums text-ink-100 sm:text-[88px]">
                  {signed(LAB_TESTS.find((t) => t.label === g.label)!.est)}
                </p>
                <div>
                  <h3 className="text-[23px] font-extrabold leading-tight text-ink-100 sm:text-[26px]">{g.title}</h3>
                  <p className="mt-2 max-w-[34ch] text-[18px] font-medium leading-snug text-ink-100">{g.body}</p>
                </div>
              </li>
            ))}
          </ol>
          <p className="mt-10 text-[17px] font-medium text-ink-100">Extra points over two replayed seasons.</p>
        </div>
      </section>

      <section id="tests" aria-labelledby="tests-h" className="lab-green scroll-mt-[var(--header-h)] py-10 sm:py-12">
        <div className={wrap}>
          <h2 id="tests-h" className={title.replace("sm:text-[72px]", "sm:text-[60px]")}>
            All {LAB_TESTS.length} shots
          </h2>
          <p className="mb-5 mt-3 text-[18px] font-medium leading-snug text-ink-100 sm:text-[20px]">
            The further right a ball is, the more points the idea won. Tap one to see what it was.
          </p>
          <LabMap />
        </div>
      </section>

      <section id="rules" aria-labelledby="rules-h" className="lab-paper scroll-mt-[var(--header-h)] py-14 sm:py-20">
        <div className={wrap}>
          <h2 id="rules-h" className={title}>
            What counts as a goal?
          </h2>
          <ol className="mt-9 grid gap-x-12 gap-y-9 sm:mt-12 md:grid-cols-3">
            {CHECKS.map((c, i) => (
              <li key={c.ask}>
                <p className="font-display text-[84px] font-extrabold leading-[0.8] text-[#c8341f]">{i + 1}</p>
                <h3 className="mt-5 text-[27px] font-extrabold leading-tight text-ink-100">{c.ask}</h3>
                <p className="mt-2 max-w-[32ch] text-[18px] font-medium leading-snug text-ink-100">{c.how}</p>
              </li>
            ))}
          </ol>
          <p className="mt-11 max-w-[46ch] text-[21px] font-bold leading-snug text-ink-100">
            I set the bar before I see any result, so I can&rsquo;t move the goalposts.
          </p>
        </div>
      </section>

      <section id="detail" aria-labelledby="detail-h" className={`${wrap} scroll-mt-32 py-14 sm:py-20`}>
        <h2 id="detail-h" className="font-headline text-[36px] font-extrabold leading-none tracking-[-0.02em] text-ink-100 sm:text-[48px]">
          For the stats people
        </h2>
        <div className="mt-8 divide-y divide-line border-y border-line">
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
