// File: page.tsx
// Path: var-ified-xi/frontend/app/lab/page.tsx
//
// The lab: every idea tried on the model, the ones that failed included. It
// opens with a guessing game, then what made it into the model, then all of
// them on one interactive line. The method in full, the dates and the bugs
// found in the test itself are folded away at the end (lib/lab.ts has the
// numbers).

import type { Metadata } from "next";
import type { ReactNode } from "react";
import { getTeamData } from "@/lib/getTeamData";
import PageShell, { NoData } from "@/components/PageShell";
import LabChart, { ProofLine, signed } from "@/components/LabChart";
import LabGame from "@/components/LabGame";
import LabMap from "@/components/LabMap";
import { PageIntro, Section } from "@/components/ui";
import { BENCH_FIXES, LAB_CHECKS, LAB_TESTS, studyCount } from "@/lib/lab";

export const metadata: Metadata = {
  title: "The lab — VAR-ified XI",
  description: `${LAB_TESTS.length} ideas for a better FPL model, each replayed on real seasons. ${
    LAB_TESTS.filter((t) => t.verdict === "shipped").length
  } made it in. Guess which, then see them all, the failures included.`,
};

/** The three that won points, in plain words. Numbers from lib/lab.ts. */
const KEPT: { figure: number; title: string; body: string }[] = [
  {
    figure: 122,
    title: "Fixing a dead input",
    body: "How many managers own a player was meant to be an input, but it was zero in all the training data.",
  },
  {
    figure: 102,
    title: "A longer memory",
    body: "Looking back ten games and the whole season, not only the last few. Recent form is overrated.",
  },
  {
    figure: 87,
    title: "Watching midweek",
    body: "Cup, European and international games, and the rest a player gets after them, are worth real points.",
  },
];

const STEPS: { title: string; body: string }[] = [
  { title: "Set the bar", body: "Write down what counts as a win before seeing any result." },
  { title: "Replay two seasons", body: "Pick a team every week using only what was known at the time." },
  { title: "Rule out luck", body: "Run it several times. The gain has to be bigger than chance." },
  { title: "Try unseen seasons", body: "A winner has to win again on two seasons it was never tuned on." },
];

/** One line of the small print, folded until asked for. */
function Fold({ title, children }: { title: string; children: ReactNode }) {
  return (
    <details className="group">
      <summary className="flex min-h-[60px] cursor-pointer list-none items-center justify-between gap-6 py-3 text-[18px] font-semibold leading-snug text-ink-100 marker:content-none [&::-webkit-details-marker]:hidden">
        {title}
        <span aria-hidden className="flex-none text-[22px] font-normal leading-none text-ink-400 transition-transform group-open:rotate-45">
          +
        </span>
      </summary>
      <div className="pb-8 pt-1 text-[15px] leading-relaxed text-ink-300">{children}</div>
    </details>
  );
}

export default function LabPage() {
  const team = getTeamData();
  if (!team) return <NoData />;
  const { studies, planFirst } = studyCount();
  const count = (v: string) => LAB_TESTS.filter((t) => t.verdict === v).length;

  return (
    <PageShell team={team} chalk={false}>
      <PageIntro
        kicker="Research lab"
        title="The lab"
        sub={`I tried ${LAB_TESTS.length} ideas to make the model better, and replayed real seasons to see if each one scored more FPL points. Most didn’t.`}
        figures={[
          { label: "Ideas tried", value: LAB_TESTS.length },
          { label: "Kept", value: count("shipped") },
          { label: "Made it worse", value: count("worse") },
          { label: "Too close to call", value: count("none") },
        ]}
      />

      <Section id="call" eyebrow="Your turn" title="You make the call">
        <LabGame />
      </Section>

      <Section id="findings" eyebrow="What worked" title="What made the model better">
        <ol className="grid gap-x-10 gap-y-8 border-t border-line pt-7 md:grid-cols-3">
          {KEPT.map((f) => (
            <li key={f.title}>
              <p className="font-display text-[64px] font-extrabold leading-none tabular-nums text-pts">{signed(f.figure)}</p>
              <p className="mt-3 text-[20px] font-semibold leading-snug text-ink-100">{f.title}</p>
              <p className="mt-1.5 max-w-[42ch] text-[15.5px] leading-relaxed text-ink-200">{f.body}</p>
            </li>
          ))}
        </ol>
        <p className="mt-7 text-[14px] text-ink-400">
          Points gained over two replayed seasons. The fourth one kept averages five copies of the model, for steadier picks.
        </p>
      </Section>

      <Section id="tests" eyebrow="Every idea" title={`All ${LAB_TESTS.length}, failures included`} lede="Each mark is one idea. Tap one to see what happened.">
        <LabMap />
        <div className="mt-10 border-y border-line">
          <Fold title={`See all ${LAB_TESTS.length} as a list`}>
            <LabChart />
          </Fold>
        </div>
      </Section>

      <Section id="rules" eyebrow="The method" title="How an idea gets in">
        <ol className="grid gap-x-10 gap-y-7 border-t border-line pt-7 sm:grid-cols-2 lg:grid-cols-4">
          {STEPS.map((s, i) => (
            <li key={s.title}>
              <span className="font-display text-[34px] font-extrabold leading-none text-gold">{i + 1}</span>
              <p className="mt-2 text-[18px] font-semibold text-ink-100">{s.title}</p>
              <p className="mt-1 max-w-[34ch] text-[15.5px] leading-relaxed text-ink-300">{s.body}</p>
            </li>
          ))}
        </ol>
      </Section>

      <Section id="detail" eyebrow="For the curious" title="The detail">
        <div className="divide-y divide-line border-y border-line">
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
      </Section>
    </PageShell>
  );
}
