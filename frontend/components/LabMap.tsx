// File: LabMap.tsx
// Path: var-ified-xi/frontend/components/LabMap.tsx
//
// Every tested idea on one line: a mark each, placed by the points it gained
// or lost and stacked where they crowd. Pick one to read about it underneath,
// so the page only ever explains one idea at a time. The key doubles as the
// filter. Colour and shape both carry the verdict (LabChart's Marker); the
// full list under the map is the same data as a table.

"use client";

import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import LabRange from "./LabRange";
import { GROUPS, Marker, ProofLine, signed } from "./LabChart";
import { LAB_TESTS, type LabTest, type Verdict } from "@/lib/lab";

const MIN = -172;
const MAX = 150;
const px = (v: number) => (v - MIN) / (MAX - MIN);
const TICKS = [-150, -100, -50, 0, 50, 100];

const TESTS: LabTest[] = [...LAB_TESTS].sort((a, b) => b.est - a.est);

/** Each mark's distance from the centre line: as near to it as fits without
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

export default function LabMap() {
  const plot = useRef<HTMLDivElement>(null);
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

  const ys = useMemo(() => stack(width, width < 560 ? 19 : 23), [width]);
  const shown = TESTS.map((_, i) => i).filter((i) => filter === "all" || TESTS[i].verdict === filter);
  const place = shown.indexOf(picked);
  const t = TESTS[picked];
  const group = GROUPS.find((g) => g.verdict === t.verdict)!;

  const choose = (v: Verdict | "all") => {
    setFilter(v);
    if (v !== "all" && TESTS[picked].verdict !== v) setPicked(TESTS.findIndex((x) => x.verdict === v));
  };
  const step = (by: number) => setPicked(shown[(place + by + shown.length) % shown.length]);

  // Marks run from most gained to most lost, so left on the map is a step on.
  const onKey = (e: KeyboardEvent) => {
    const by = e.key === "ArrowLeft" || e.key === "ArrowDown" ? 1 : e.key === "ArrowRight" || e.key === "ArrowUp" ? -1 : 0;
    if (!by) return;
    e.preventDefault();
    const next = shown[(place + by + shown.length) % shown.length];
    setPicked(next);
    plot.current?.querySelector<HTMLButtonElement>(`[data-i="${next}"]`)?.focus();
  };

  // A tap that lands between marks picks the nearest one.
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
    if (best >= 0) setPicked(best);
  };

  const chip = (on: boolean) =>
    `inline-flex min-h-[40px] items-center gap-2 border-b-2 text-[15px] transition-colors ${
      on ? "border-ink-100 font-semibold text-ink-100" : "border-transparent text-ink-300 hover:text-ink-100"
    }`;
  const arrow =
    "grid h-11 w-11 place-items-center rounded-md border border-line-strong text-[18px] text-ink-100 transition-colors hover:border-ink-100";

  return (
    <div>
      <div role="group" aria-label="Show" className="flex flex-wrap gap-x-6 gap-y-1">
        <button type="button" aria-pressed={filter === "all"} className={chip(filter === "all")} onClick={() => choose("all")}>
          All {TESTS.length}
        </button>
        {GROUPS.map((g) => (
          <button
            key={g.verdict}
            type="button"
            aria-pressed={filter === g.verdict}
            className={chip(filter === g.verdict)}
            onClick={() => choose(g.verdict)}
          >
            <Marker verdict={g.verdict} />
            {g.name} {TESTS.filter((x) => x.verdict === g.verdict).length}
          </button>
        ))}
      </div>

      <div className="relative mt-4 border-t border-line-strong">
        <div
          ref={plot}
          role="radiogroup"
          aria-label="Every idea, from most points lost to most points gained"
          onKeyDown={onKey}
          onClick={near}
          className="relative h-[230px] sm:h-[190px]"
        >
          {TICKS.map((v) => (
            <span
              key={v}
              aria-hidden
              className={`absolute inset-y-0 w-px ${v === 0 ? "bg-ink-300" : "bg-[var(--c-line)]"} ${
                v % 100 ? "hidden sm:block" : ""
              }`}
              style={{ left: `${px(v) * 100}%` }}
            />
          ))}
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
                aria-label={`${x.label}: ${signed(x.est)} points`}
                tabIndex={on ? 0 : -1}
                disabled={off}
                onClick={() => setPicked(i)}
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
                className={`absolute grid h-[19px] w-[19px] -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full transition-opacity duration-300 sm:h-[23px] sm:w-[23px] ${
                  off ? "opacity-15" : ""
                } ${on ? "z-10 ring-2 ring-ink-100" : "hover:ring-1 hover:ring-ink-300"}`}
                style={{ left: `${px(x.est) * 100}%`, top: `calc(50% + ${ys[i]}px)` }}
              >
                <Marker verdict={x.verdict} className="scale-110 sm:scale-[1.35]" />
              </button>
            );
          })}
          {hover !== null && hover !== picked && (
            <span
              aria-hidden
              className="pointer-events-none absolute z-20 hidden w-max max-w-[17rem] rounded bg-ink-100 px-2.5 py-1.5 text-[13px] leading-snug text-[rgb(var(--c-base))] sm:block"
              style={{
                left: `${px(TESTS[hover].est) * 100}%`,
                top: `calc(50% + ${ys[hover] - 18}px)`,
                transform: `translate(${px(TESTS[hover].est) < 0.2 ? "-10%" : px(TESTS[hover].est) > 0.8 ? "-90%" : "-50%"}, -100%)`,
              }}
            >
              {TESTS[hover].label} <b className="whitespace-nowrap font-semibold">{signed(TESTS[hover].est)}</b>
            </span>
          )}
        </div>
        <div aria-hidden className="relative h-7 border-t border-line text-[12.5px] tabular-nums text-ink-400">
          {TICKS.map((v) => (
            <span
              key={v}
              className={`absolute top-1.5 -translate-x-1/2 ${v % 100 ? "hidden sm:block" : ""}`}
              style={{ left: `${px(v) * 100}%` }}
            >
              {signed(v)}
            </span>
          ))}
        </div>
        <p aria-hidden className="flex justify-between text-[13px] text-ink-300">
          <span>← Lost points</span>
          <span>Gained points →</span>
        </p>
      </div>

      <div className="mt-7 grid gap-x-14 gap-y-7 md:min-h-[19rem] md:grid-cols-2">
        <div aria-live="polite">
          <div className="flex items-center gap-2.5">
            <button type="button" aria-label="Next idea to the left" className={arrow} onClick={() => step(1)}>
              ←
            </button>
            <button type="button" aria-label="Next idea to the right" className={arrow} onClick={() => step(-1)}>
              →
            </button>
            <p className="ml-3 flex items-center gap-2.5 text-[15px] font-semibold text-ink-300">
              <Marker verdict={t.verdict} />
              {group.name}
            </p>
          </div>
          <h3 className="mt-5 max-w-[28ch] font-headline text-[26px] font-extrabold leading-[1.1] tracking-[-0.015em] text-ink-100 sm:text-[31px]">
            {t.label}
          </h3>
          <p className="mt-3 max-w-[56ch] text-[15.5px] leading-relaxed text-ink-200">{t.finding}</p>
        </div>
        <div>
          <p className="font-display text-[46px] font-extrabold leading-none tabular-nums text-ink-100">
            {signed(t.est)}{" "}
            <span className="font-body text-[14px] font-medium tracking-normal text-ink-400">
              points{t.note ? `, ${t.note}` : " over two seasons"}
            </span>
          </p>
          <div className="mt-3">
            <LabRange key={t.label} t={t} />
          </div>
          <details key={`${t.label}-proof`} className="group mt-4">
            <summary className="inline-flex min-h-[32px] cursor-pointer list-none items-center gap-2 text-[14.5px] font-semibold text-ink-100 marker:content-none [&::-webkit-details-marker]:hidden">
              <span aria-hidden className="text-ink-400 transition-transform group-open:rotate-45">
                +
              </span>
              Show the evidence
            </summary>
            <div className="mt-2 max-w-[60ch] space-y-1.5 text-[13.5px] leading-relaxed text-ink-300">
              {t.seasons && (
                <p>
                  {signed(t.seasons[0])} in 2024-25, {signed(t.seasons[1])} in 2025-26.
                </p>
              )}
              {t.heldBack && (
                <p>
                  On seasons it had never seen: {signed(t.heldBack[0])} in 2022-23, {signed(t.heldBack[1])} in 2023-24.
                </p>
              )}
              <p>{t.harness}</p>
              <p>
                <ProofLine proof={t.proof} />
              </p>
            </div>
          </details>
        </div>
      </div>
    </div>
  );
}
