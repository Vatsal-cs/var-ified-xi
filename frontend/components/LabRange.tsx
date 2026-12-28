// File: LabRange.tsx
// Path: var-ified-xi/frontend/components/LabRange.tsx
//
// One idea's result as a picture: a dot for the best estimate and a line for
// the range the real effect could be, either side of zero. Shared by the
// guessing game and the map on the lab page. The line draws itself outwards
// from the dot when it appears.

import { Marker, signed, COLOUR } from "./LabChart";
import type { LabTest } from "@/lib/lab";

// The same scale as the full list, wide enough for every range.
const MIN = -300;
const MAX = 300;
const x = (v: number) => ((v - MIN) / (MAX - MIN)) * 100;

export default function LabRange({ t }: { t: LabTest }) {
  const at = x(t.est);
  const from = x(t.lo);
  const width = x(t.hi) - from;
  return (
    <div>
      <div aria-hidden className="relative h-11">
        <span className="absolute inset-x-0 top-1/2 h-px bg-[var(--c-line)]" />
        <span className="absolute inset-y-0 w-px bg-ink-300" style={{ left: `${x(0)}%` }} />
        <span
          className="absolute top-1/2 -mt-[2px] h-[4px] animate-grow rounded-full"
          style={{
            left: `${from}%`,
            width: `${width}%`,
            background: COLOUR[t.verdict],
            transformOrigin: `${((at - from) / width) * 100}% 50%`,
          }}
        />
        <span className="absolute top-1/2 -translate-x-1/2 -translate-y-1/2" style={{ left: `${at}%` }}>
          <Marker verdict={t.verdict} className="scale-150" />
        </span>
      </div>
      <div aria-hidden className="mt-1 grid grid-cols-3 text-[12.5px] text-ink-400">
        <span>Lost points</span>
        <span className="text-center tabular-nums">0</span>
        <span className="text-right">Gained points</span>
      </div>
      <p className="mt-3 text-[14.5px] text-ink-300">
        The real effect is probably between{" "}
        <b className="whitespace-nowrap font-semibold text-ink-100">{signed(t.lo)}</b> and{" "}
        <b className="whitespace-nowrap font-semibold text-ink-100">{signed(t.hi)}</b>.
      </p>
    </div>
  );
}
