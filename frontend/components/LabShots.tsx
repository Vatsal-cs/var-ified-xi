// File: LabShots.tsx
// Path: var-ified-xi/frontend/components/LabShots.tsx
//
// The top of the lab: one big scene, one thing to do. Each idea tried on the
// model is a shot at goal. The visitor calls five of them (goal, miss or own
// goal), the ball is struck (lib/goalScene.ts) and the real result comes up.
// Words and numbers come from lib/lab.ts, so they can't drift from it.

"use client";

import { useEffect, useRef, useState } from "react";
import { GoalScene, type Shot } from "@/lib/goalScene";
import { LAB_TESTS, type LabTest, type Verdict } from "@/lib/lab";
import { signed } from "./LabChart";

const GAME: LabTest[] = [
  "Cup, European and international matches",
  "Deeper trees (depth 6, not 4)",
  "The crowd's captain",
  "Understat shot data",
  "Ten-game and season-long form",
].map((label) => {
  const t = LAB_TESTS.find((x) => x.label === label);
  if (!t) throw new Error(`Lab game: no test called "${label}" in lib/lab.ts`);
  return t;
});

const CALLS: { verdict: Verdict; name: string; means: string; look: string }[] = [
  { verdict: "shipped", name: "Goal", means: "won points", look: "bg-[#ffc53d] text-[#17191d]" },
  { verdict: "none", name: "Miss", means: "could be luck", look: "bg-white text-[#17191d]" },
  { verdict: "worse", name: "Own goal", means: "lost points", look: "bg-[#c8341f] text-white" },
];
const SHOT: Record<Verdict, Shot> = { shipped: "goal", none: "post", worse: "own" };
const SHOUT: Record<Verdict, string> = { shipped: "Goal!", none: "Off the post", worse: "Own goal" };

const total = LAB_TESTS.length;
const goals = LAB_TESTS.filter((t) => t.verdict === "shipped").length;

type Stage = "intro" | "call" | "flying" | "result" | "end";

const BIG =
  "inline-flex min-h-[58px] items-center justify-center rounded-lg px-8 text-[19px] font-bold transition-transform duration-150 hover:-translate-y-0.5 active:translate-y-0 focus-visible:outline-white";

export default function LabShots() {
  const canvas = useRef<HTMLCanvasElement>(null);
  const box = useRef<HTMLElement>(null);
  const head = useRef<HTMLHeadingElement>(null);
  const scene = useRef<GoalScene | null>(null);
  const [stage, setStage] = useState<Stage>("intro");
  const [calls, setCalls] = useState<Verdict[]>([]);
  const [round, setRound] = useState(0);
  // The plain wall between the crowd and the crossbar, where the words go.
  const [wall, setWall] = useState({ top: 66, height: 250 });

  useEffect(() => {
    const c = canvas.current!;
    const el = box.current!;
    const s = new GoalScene(c, window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    scene.current = s;
    // Room for the tallest buttons and words, so the goal never shifts.
    const fit = () => {
      const phone = el.clientWidth < 640;
      setWall(s.resize(el.clientWidth, el.clientHeight, phone ? 138 : 150, phone ? 290 : 225));
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(el);
    return () => {
      ro.disconnect();
      s.stop();
    };
  }, []);

  // Buttons replace each other, so keep keyboard focus in the scene.
  useEffect(() => {
    if (stage !== "intro" && stage !== "flying") head.current?.focus({ preventScroll: true });
  }, [stage, round]);

  const t = GAME[round];
  const right = calls.filter((c, i) => c === GAME[i].verdict).length;

  const shoot = (v: Verdict) => {
    setCalls([...calls, v]);
    setStage("flying");
    scene.current?.take(SHOT[t.verdict], round % 2 ? -1 : 1, () => setStage("result"));
  };
  const next = () => {
    scene.current?.reset();
    if (round + 1 < GAME.length) {
      setRound(round + 1);
      setStage("call");
    } else setStage("end");
  };
  const begin = () => {
    scene.current?.reset();
    setCalls([]);
    setRound(0);
    setStage("call");
  };

  const title = "font-headline font-extrabold leading-[0.98] tracking-[-0.02em] text-white outline-none";

  return (
    <section
      ref={box}
      aria-label="Call the shot"
      className="lab-sky relative h-[calc(100svh-var(--header-h))] max-h-[900px] min-h-[640px] overflow-hidden"
    >
      <canvas ref={canvas} aria-hidden className="absolute inset-0 h-full w-full font-headline" />

      <div
        className="absolute inset-x-0 mx-auto flex max-w-5xl flex-col justify-center px-5 text-center"
        style={{ top: wall.top, height: wall.height }}
        aria-live="polite"
      >
        {stage === "intro" && (
          <>
            <h1 className={`${title} text-[56px] sm:text-[88px]`}>
              {total} shots. {goals} goals.
            </h1>
            <p className="mx-auto mt-3 max-w-[44ch] text-[18px] font-medium leading-snug text-white sm:text-[21px]">
              I built a model that picks Fantasy Premier League teams. Each shot is an idea to make it better.
            </p>
          </>
        )}
        {(stage === "call" || stage === "flying") && (
          <>
            <p className="text-[17px] font-bold text-[#ffd875]">
              Shot {round + 1} of {GAME.length}
            </p>
            <h2 ref={head} tabIndex={-1} className={`${title} mx-auto mt-2 max-w-[19ch] text-[40px] sm:max-w-none sm:text-[54px]`}>
              {t.short}
            </h2>
            <p className="mt-3 text-[18px] font-medium text-white sm:text-[20px]">Did it make the model better?</p>
          </>
        )}
        {stage === "result" && (
          <>
            <h2 ref={head} tabIndex={-1} className={`${title} text-[50px] sm:text-[76px]`}>
              <span className={`inline-block animate-pop ${t.verdict === "shipped" ? "text-[#ffc53d]" : ""}`}>{SHOUT[t.verdict]}</span>{" "}
              <span className="ml-[0.12em] inline-block whitespace-nowrap font-display text-[0.62em] tabular-nums tracking-normal">{signed(t.est)} points</span>
            </h2>
            <p className="mx-auto mt-3 max-w-[50ch] text-[18px] font-medium leading-snug text-white sm:text-[20px]">
              <b className="font-bold text-[#ffd875]">
                {calls[round] === t.verdict
                  ? "You called it."
                  : `You said ${CALLS.find((c) => c.verdict === calls[round])!.name.toLowerCase()}.`}
              </b>{" "}
              {t.plain}
            </p>
          </>
        )}
        {stage === "end" && (
          <>
            <h2 ref={head} tabIndex={-1} className={`${title} text-[50px] sm:text-[80px]`}>
              You called {right} of {GAME.length}
            </h2>
            <p className="mx-auto mt-3 max-w-[44ch] text-[18px] font-medium leading-snug text-white sm:text-[21px]">
              Most ideas that sound good turn out no better than luck. Only {goals} of my {total} went in.
            </p>
          </>
        )}
      </div>

      <div className="absolute inset-x-0 bottom-0 px-4 pb-6 sm:pb-8">
        {stage === "call" && (
          <div className="mx-auto grid max-w-2xl grid-cols-3 gap-2.5 sm:gap-4">
            {CALLS.map((c) => (
              <button
                key={c.verdict}
                type="button"
                onClick={() => shoot(c.verdict)}
                className={`min-h-[70px] rounded-lg px-2 leading-tight transition-transform duration-150 hover:-translate-y-1 active:translate-y-0 focus-visible:outline-white ${c.look}`}
              >
                <span className="block text-[19px] font-extrabold sm:text-[22px]">{c.name}</span>
                <span className="mt-0.5 block text-[14px] font-medium sm:text-[15.5px]">{c.means}</span>
              </button>
            ))}
          </div>
        )}
        {stage === "intro" && (
          <div className="flex flex-wrap items-center justify-center gap-3">
            <button type="button" onClick={begin} className={`${BIG} bg-[#ffc53d] text-[#17191d]`}>
              Guess what went in
            </button>
          </div>
        )}
        {stage === "result" && (
          <div className="flex justify-center">
            <button type="button" onClick={next} className={`${BIG} bg-white text-[#17191d]`}>
              {round + 1 < GAME.length ? "Next shot" : "See my score"}
            </button>
          </div>
        )}
        {stage === "end" && (
          <div className="flex flex-wrap items-center justify-center gap-3">
            <a href="#goals" className={`${BIG} bg-[#ffc53d] text-[#17191d]`}>
              Show me the {goals} goals
            </a>
            <button type="button" onClick={begin} className={`${BIG} bg-white text-[#17191d]`}>
              Play again
            </button>
          </div>
        )}
      </div>
    </section>
  );
}
