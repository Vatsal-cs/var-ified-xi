// File: LabMap.tsx
// Path: var-ified-xi/frontend/components/LabMap.tsx
//
// Every idea as a ball on a pitch seen from above. The halfway line is zero:
// further right won more points, further left lost more. Pick a ball to read
// about it underneath, in plain words, one idea at a time; the exact figures
// and commits are a tap further in. Shape and size tell the outcomes apart as
// well as colour, and the full list lower down has the same data as rows.

"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import { ProofLine, signed } from "./LabChart";
import { LAB_TESTS, type LabTest, type Verdict } from "@/lib/lab";

// Even on both sides, so zero is the halfway line.
const SPAN = 172;
const px = (v: number) => (v + SPAN) / (2 * SPAN);

const TESTS: LabTest[] = [...LAB_TESTS].sort((a, b) => b.est - a.est);
const count = (v: Verdict) => TESTS.filter((t) => t.verdict === v).length;

const KINDS: { verdict: Verdict; one: string; many: string; means: string }[] = [
  { verdict: "shipped", one: "Goal", many: "goals", means: "In the model" },
  { verdict: "none", one: "Miss", many: "misses", means: "Could be luck, so not used" },
  { verdict: "worse", one: "Own goal", many: "own goals", means: "Lost points, so not used" },
];

/** A goal is a big gold ball, an own goal a red diamond, a miss a small
 *  white ball; all outlined so they hold up on the grass. */
function Ball({ verdict }: { verdict: Verdict }) {
  if (verdict === "shipped")
    return <span aria-hidden className="block h-[20px] w-[20px] rounded-full border-2 border-[#17191d] bg-[#ffc53d] sm:h-[24px] sm:w-[24px]" />;
  if (verdict === "worse")
    return <span aria-hidden className="block h-[14px] w-[14px] rotate-45 border-2 border-white bg-[#c8341f] sm:h-[17px] sm:w-[17px]" />;
  return <span aria-hidden className="block h-[12px] w-[12px] rounded-full bg-white sm:h-[15px] sm:w-[15px]" />;
}

/** Each ball's distance from the middle of the pitch: as near as fits without
 *  touching one already placed. */
function stack(width: number, gap: number): number[] {
  const placed: { x: number; y: number }[] = [];
  return TESTS.map((t) => {
    const x = px(t.est) * width;
    for (let d = 0; ; d++) {
      const y = d % 2 ? -Math.ceil(d / 2) : d / 2;
      if (placed.every((p) => (p.x - x) ** 2 + (p.y - y) ** 2 >= gap * gap)) {
        placed.push({ x, y });
        return y;
      }
    }
  });
}

/** The markings, in the pitch's own proportions. */
function Lines() {
  const line = "absolute border-white/70";
  return (
    <div aria-hidden className="absolute inset-0 border-2 border-white/70">
      <span className={`${line} inset-y-0 left-1/2 -ml-px border-l-2`} />
      <span className={`${line} left-1/2 top-1/2 aspect-square h-[36%] -translate-x-1/2 -translate-y-1/2 rounded-full border-2`} />
      {(["left-0 border-l-0", "right-0 border-r-0"] as const).map((side) => (
        <span key={side}>
          <span className={`${line} top-1/2 h-[62%] w-[11%] -translate-y-1/2 border-2 ${side}`} />
          <span className={`${line} top-1/2 h-[30%] w-[4%] -translate-y-1/2 border-2 ${side}`} />
        </span>
      ))}
    </div>
  );
}

export default function LabMap() {
  const plot = useRef<HTMLDivElement>(null);
  const story = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(1100);
  const [filter, setFilter] = useState<Verdict | "all">("all");
  const [picked, setPicked] = useState(0);
  const [hover, setHover] = useState<number | null>(null);

  useEffect(() => {
    const el = plot.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setWidth(el.clientWidth));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const ys = useMemo(() => stack(width, width < 560 ? 19 : 25), [width]);
  const shown = TESTS.map((_, i) => i).filter((i) => filter === "all" || TESTS[i].verdict === filter);
  const place = shown.indexOf(picked);
  const t = TESTS[picked];
  const kind = KINDS.find((k) => k.verdict === t.verdict)!;

  // Picking a ball brings its story into view if it's below the fold.
  const pick = (i: number) => {
    setPicked(i);
    requestAnimationFrame(() => story.current?.scrollIntoView({ block: "nearest" }));
  };
  const choose = (v: Verdict | "all") => {
    setFilter(v);
    if (v !== "all" && TESTS[picked].verdict !== v) setPicked(TESTS.findIndex((x) => x.verdict === v));
  };
  const step = (by: number) => setPicked(shown[(place + by + shown.length) % shown.length]);

  // Balls run from most gained to most lost, so left on the pitch is a step on.
  const onKey = (e: KeyboardEvent) => {
    const by = e.key === "ArrowLeft" || e.key === "ArrowDown" ? 1 : e.key === "ArrowRight" || e.key === "ArrowUp" ? -1 : 0;
    if (!by) return;
    e.preventDefault();
    const next = shown[(place + by + shown.length) % shown.length];
    setPicked(next);
    plot.current?.querySelector<HTMLButtonElement>(`[data-i="${next}"]`)?.focus();
  };

  // A tap that lands between balls picks the nearest one.
  const near = (e: MouseEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).closest("button")) return;
    const r = e.currentTarget.getBoundingClientRect();
    const mx = e.clientX - r.left;
    const my = e.clientY - r.top - r.height / 2;
    let best = -1;
    let dist = 34;
    for (const i of shown) {
      const d = Math.hypot(px(TESTS[i].est) * r.width - mx, ys[i] - my);
      if (d < dist) [best, dist] = [i, d];
    }
    if (best >= 0) pick(best);
  };

  const chip = (on: boolean) =>
    `inline-flex min-h-[46px] items-center gap-2.5 rounded-lg px-4 text-[17px] font-bold transition-colors ${
      on ? "bg-white text-[#17191d]" : "bg-[#145c31] text-white hover:bg-[#0f4d28]"
    }`;
  const arrow =
    "inline-flex min-h-[52px] items-center rounded-lg bg-[#145c31] px-5 text-[17px] font-bold text-white transition-colors hover:bg-[#0f4d28]";

  return (
    <div>
      <div role="group" aria-label="Show" className="flex flex-wrap gap-2.5">
        <button type="button" aria-pressed={filter === "all"} className={chip(filter === "all")} onClick={() => choose("all")}>
          All {TESTS.length}
        </button>
        {KINDS.map((k) => (
          <button
            key={k.verdict}
            type="button"
            aria-pressed={filter === k.verdict}
            className={chip(filter === k.verdict)}
            onClick={() => choose(k.verdict)}
          >
            <span className="grid w-6 place-items-center">
              <Ball verdict={k.verdict} />
            </span>
            {count(k.verdict)} {k.many}
          </button>
        ))}
      </div>

      <div
        ref={plot}
        role="radiogroup"
        aria-label="Every idea, from most points lost to most points gained"
        onKeyDown={onKey}
        onClick={near}
        className="relative mt-5 h-[250px] bg-[repeating-linear-gradient(90deg,#2c8a4a_0_10%,#35995a_10%_20%)] sm:h-[265px]"
      >
        <Lines />
        {TESTS.map((x, i) => {
          const off = filter !== "all" && x.verdict !== filter;
          const on = i === picked;
          return (
            <button
              key={x.label}
              type="button"
              role="radio"
              data-i={i}
              aria-checked={on}
              aria-label={`${x.short}: ${signed(x.est)} points`}
              tabIndex={on ? 0 : -1}
              disabled={off}
              onClick={() => pick(i)}
              onMouseEnter={() => setHover(i)}
              onMouseLeave={() => setHover(null)}
              className={`absolute grid h-[19px] w-[19px] -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full transition-[opacity,transform] duration-200 sm:h-[25px] sm:w-[25px] ${
                off ? "opacity-20" : ""
              } ${on ? "z-10 scale-[1.35]" : "hover:scale-125"}`}
              style={{ left: `${px(x.est) * 100}%`, top: `calc(50% + ${ys[i]}px)` }}
            >
              {on && <span aria-hidden className="absolute -inset-[5px] rounded-full border-[3px] border-[#17191d]" />}
              <Ball verdict={x.verdict} />
            </button>
          );
        })}
        {hover !== null && hover !== picked && (
          <span
            aria-hidden
            className="pointer-events-none absolute z-20 hidden w-max max-w-[19rem] rounded-md bg-[#17191d] px-3 py-2 text-[15px] font-medium leading-snug text-white sm:block"
            style={{
              left: `${px(TESTS[hover].est) * 100}%`,
              top: `calc(50% + ${ys[hover] - 20}px)`,
              transform: `translate(${px(TESTS[hover].est) < 0.2 ? "-10%" : px(TESTS[hover].est) > 0.8 ? "-90%" : "-50%"}, -100%)`,
            }}
          >
            {TESTS[hover].short}
          </span>
        )}
      </div>
      <div aria-hidden className="mt-2.5 grid grid-cols-3 text-[15px] font-bold text-white sm:text-[17px]">
        <span>← Lost points</span>
        <span className="text-center">0</span>
        <span className="text-right">Won points →</span>
      </div>

      <div ref={story} className="mt-7 grid scroll-mb-6 gap-x-12 gap-y-6 md:min-h-[17rem] md:grid-cols-[15rem_minmax(0,1fr)]">
        <div className="flex items-end justify-between gap-6 md:block" aria-live="polite">
          <p className={`font-display text-[84px] font-extrabold leading-[0.8] tabular-nums sm:text-[104px] ${t.verdict === "shipped" ? "text-[#ffc53d]" : "text-white"}`}>
            {signed(t.est)}
          </p>
          <p className="text-[18px] font-bold leading-snug text-white md:mt-5">
            {kind.one}
            <span className="block text-[16px] font-medium text-[#d5ecdc]">{kind.means}</span>
          </p>
        </div>
        <div>
          <div aria-live="polite">
            <h3 className="max-w-[26ch] font-headline text-[31px] font-extrabold leading-[1.05] tracking-[-0.015em] text-white sm:text-[42px]">{t.short}</h3>
            <p className="mt-3 max-w-[52ch] text-[19px] font-medium leading-relaxed text-white">{t.plain}</p>
          </div>
          <div className="mt-6 flex flex-wrap items-center gap-2.5">
            <button type="button" className={arrow} onClick={() => step(1)}>
              ← <span className="sr-only">Idea to the left</span>
            </button>
            <button type="button" className={arrow} onClick={() => step(-1)}>
              → <span className="sr-only">Idea to the right</span>
            </button>
          </div>
          <details key={t.label} className="group mt-5">
            <summary className="inline-flex min-h-[40px] cursor-pointer list-none items-center gap-2 text-[17px] font-bold text-white underline decoration-white/50 underline-offset-4 marker:content-none hover:decoration-white [&::-webkit-details-marker]:hidden">
              The exact numbers
            </summary>
            <div className="mt-2 max-w-[64ch] space-y-2 text-[16px] leading-relaxed text-white">
              <p>
                <b className="font-bold">{t.label}.</b> {signed(t.est)} points, 95% range {signed(t.lo)} to {signed(t.hi)}
                {t.note ? ` (${t.note})` : ""}.
                {t.seasons && ` ${signed(t.seasons[0])} in 2024-25, ${signed(t.seasons[1])} in 2025-26.`}
                {t.heldBack && ` On seasons held back: ${signed(t.heldBack[0])} in 2022-23, ${signed(t.heldBack[1])} in 2023-24.`}
              </p>
              <p>{t.finding}</p>
              <p>
                {t.harness} <ProofLine proof={t.proof} />
              </p>
            </div>
          </details>
        </div>
      </div>
    </div>
  );
}
