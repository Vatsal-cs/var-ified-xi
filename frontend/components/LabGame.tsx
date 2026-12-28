// File: LabGame.tsx
// Path: var-ified-xi/frontend/components/LabGame.tsx
//
// "You make the call": five of the tested ideas, one at a time. The visitor
// says whether each one helped, hurt or was too close to call, then sees what
// the replay found. It teaches how to read a result (LabRange) before the map
// of all of them. Numbers come from lib/lab.ts, so they can't drift from it.

"use client";

import { useEffect, useRef, useState } from "react";
import LabRange from "./LabRange";
import { Marker, signed } from "./LabChart";
import { LAB_TESTS, type LabTest, type Verdict } from "@/lib/lab";

const CALLS: { verdict: Verdict; label: string }[] = [
  { verdict: "shipped", label: "It helped" },
  { verdict: "worse", label: "It hurt" },
  { verdict: "none", label: "Too close to call" },
];

const ANSWER: Record<Verdict, string> = {
  shipped: "It helped",
  worse: "It hurt",
  none: "Too close to call",
};

/** The idea in plain words, and why it went the way it did. */
const ROUNDS: { label: string; idea: string; why: string }[] = [
  {
    label: "Cup, European and international matches",
    idea: "Tell the model who played in midweek cup and European games.",
    why: "Who played midweek, and for how long, helps show who will be rested. FPL’s own data leaves those games out.",
  },
  {
    label: "Deeper trees (depth 6, not 4)",
    idea: "Make the model more complex, so it can learn finer patterns.",
    why: "The finer patterns were mostly noise. It picked worse teams in both seasons.",
  },
  {
    label: "The crowd's captain",
    idea: "When the captain is a close call, go with the player most managers own.",
    why: "It changed the captain in about one week in four, and the points came out even.",
  },
  {
    label: "Understat shot data",
    idea: "Add detailed shot data from a second source.",
    why: "Ten more inputs that mostly repeated what the model already knew. They gave it more noise to chase.",
  },
  {
    label: "Ten-game and season-long form",
    idea: "Judge players on their last ten games and whole season, not just the last few.",
    why: "On recent games alone, a good player in a cold month looks like a poor one on a hot run. The longer view tells them apart.",
  },
];

function find(label: string): LabTest {
  const t = LAB_TESTS.find((x) => x.label === label);
  if (!t) throw new Error(`Lab game: no test called "${label}" in lib/lab.ts`);
  return t;
}
const GAME = ROUNDS.map((r) => ({ ...r, t: find(r.label) }));

const BUTTON =
  "inline-flex min-h-[48px] items-center justify-center rounded-md border border-line-strong px-5 text-[16px] font-semibold text-ink-100 transition-colors hover:border-ink-100 hover:bg-ink-100 hover:text-[rgb(var(--c-base))]";
const PRIMARY =
  "inline-flex min-h-[48px] items-center justify-center rounded-md bg-ink-100 px-6 text-[16px] font-semibold text-[rgb(var(--c-base))] transition-opacity hover:opacity-85";

export default function LabGame() {
  const [calls, setCalls] = useState<Verdict[]>([]);
  const [round, setRound] = useState(0);
  const head = useRef<HTMLHeadingElement>(null);
  const moved = useRef(false);

  // After a button that replaces itself, keep keyboard focus in the game.
  useEffect(() => {
    if (moved.current) head.current?.focus({ preventScroll: true });
  }, [round, calls.length]);

  const right = calls.filter((c, i) => c === GAME[i].t.verdict).length;
  const total = GAME.length;
  const inNone = LAB_TESTS.filter((t) => t.verdict === "none").length;
  const go = (f: () => void) => {
    moved.current = true;
    f();
  };

  const marks = (
    <ol className="flex items-center gap-2" aria-label="Your calls so far">
      {GAME.map((g, i) => {
        const made = calls[i];
        const ok = made === g.t.verdict;
        return (
          <li
            key={g.label}
            aria-label={made ? `Idea ${i + 1}: ${ok ? "right" : "wrong"}` : `Idea ${i + 1}: not called yet`}
            className={`grid h-7 w-7 place-items-center rounded-full border text-[13px] font-bold tabular-nums ${
              made
                ? ok
                  ? "border-pts bg-pts text-[rgb(var(--c-base))]"
                  : "border-ink-400 text-ink-400"
                : i === round
                  ? "border-ink-100 text-ink-100"
                  : "border-line-strong text-ink-400"
            }`}
          >
            {made ? (ok ? "✓" : "✕") : i + 1}
          </li>
        );
      })}
    </ol>
  );

  if (round >= total)
    return (
      <div className="border-y border-line-strong py-8 sm:min-h-[28rem] sm:py-10">
        {marks}
        <h3 ref={head} tabIndex={-1} className="headline mt-7 text-[40px] outline-none sm:text-[56px]">
          You called {right} of {total}
        </h3>
        <p className="mt-4 max-w-[54ch] text-[17px] leading-relaxed text-ink-200">
          {right === total ? "A perfect score. " : "Good ideas are hard to spot, which is why each one gets tested. "}
          Most aren&rsquo;t even this clear: {inNone} of all {LAB_TESTS.length} were too close to call.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <a href="#tests" className={PRIMARY}>
            See all {LAB_TESTS.length}
          </a>
          <button
            type="button"
            className={BUTTON}
            onClick={() =>
              go(() => {
                setCalls([]);
                setRound(0);
              })
            }
          >
            Play again
          </button>
        </div>
      </div>
    );

  const { t, idea, why } = GAME[round];
  const call = calls[round];

  return (
    <div className="border-y border-line-strong py-8 sm:min-h-[28rem] sm:py-10">
      {marks}
      <h3
        ref={head}
        tabIndex={-1}
        className="mt-7 max-w-[34ch] font-headline text-[29px] font-extrabold leading-[1.08] tracking-[-0.015em] text-ink-100 outline-none sm:text-[40px]"
      >
        {idea}
      </h3>

      {!call ? (
        <>
          <p className="mt-5 text-[16px] text-ink-300">Did it score more points when I replayed two real seasons?</p>
          <div className="mt-5 flex flex-col gap-3 sm:flex-row">
            {CALLS.map((c) => (
              <button
                key={c.verdict}
                type="button"
                className={BUTTON}
                onClick={() => go(() => setCalls([...calls, c.verdict]))}
              >
                {c.label}
              </button>
            ))}
          </div>
        </>
      ) : (
        <div className="mt-6 grid gap-x-14 gap-y-7 md:grid-cols-2">
          <div role="status">
            <p className="flex items-center gap-3 font-display text-[34px] font-extrabold leading-none text-ink-100">
              <Marker verdict={t.verdict} className="scale-125" />
              {ANSWER[t.verdict]}{" "}
              <span className="tabular-nums">
                {signed(t.est)}{" "}
                <span className=" font-body text-[14px] font-medium text-ink-400">points</span>
              </span>
            </p>
            <p className="mt-3 max-w-[46ch] text-[16px] leading-relaxed text-ink-200">
              <b className="font-semibold text-ink-100">{call === t.verdict ? "Good call." : "Not this time."}</b> {why}
            </p>
            <button type="button" className={`${PRIMARY} mt-6 max-sm:hidden`} onClick={() => go(() => setRound(round + 1))}>
              {round + 1 < total ? "Next idea" : "See my score"}
            </button>
          </div>
          <LabRange key={t.label} t={t} />
          <button type="button" className={`${PRIMARY} sm:hidden`} onClick={() => go(() => setRound(round + 1))}>
            {round + 1 < total ? "Next idea" : "See my score"}
          </button>
        </div>
      )}
    </div>
  );
}
