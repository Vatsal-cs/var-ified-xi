// File: VarRoom.tsx
// Path: var-ified-xi/frontend/components/VarRoom.tsx
//
// The top of the lab page: a video review room you walk round. Each monitor
// is one part of the record, and tapping one walks up to it (lib/room). This
// holds what's picked out, the caption and its controls; the caption also
// says in words what the picture shows, so nothing needs the 3D to be read.
// Without 3D the same pictures are shown flat, one at a time.

"use client";

import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import Link from "next/link";
import { headline, plainName, readRecord, type RecordFile } from "@/lib/record";
import type { Room } from "@/lib/room/scene";
import { hitAt, IDEAS, loadFace, SCREENS, type Hit, type NextCall, type RoomData, type ScreenKey, type View } from "@/lib/room/screens";
import { signed } from "./LabChart";

const at = (key: ScreenKey) => SCREENS.findIndex((s) => s.key === key);
const BUTTON =
  "min-h-[46px] rounded-[3px] bg-[#e9ecee] px-4 text-[15.5px] font-bold text-[#111] hover:bg-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#ffd54a]";

/** The tapped place on a canvas, in the canvas's own pixels. */
function place(e: React.MouseEvent<HTMLCanvasElement>) {
  const c = e.currentTarget;
  const r = c.getBoundingClientRect();
  return [((e.clientX - r.left) / r.width) * c.width, ((e.clientY - r.top) / r.height) * c.height] as const;
}

export default function VarRoom({ next }: { next: NextCall }) {
  const section = useRef<HTMLElement>(null);
  const stage = useRef<HTMLCanvasElement>(null);
  const flat = useRef<HTMLCanvasElement>(null);
  const caption = useRef<HTMLDivElement>(null);
  const room = useRef<Room | null>(null);
  const hits = useRef<Hit[][]>([]);

  const [mode, setMode] = useState<"loading" | "room" | "flat" | "failed">("loading");
  const [data, setData] = useState<RoomData | null>(null);
  const [on, setOn] = useState(-1);
  const [view, setView] = useState<View>({ gw: 0, tapped: null, who: null, idea: null, week: null });
  const [typed, setTyped] = useState("");
  // The room calls back from outside React, so it reads the latest from here
  const now = useRef({ data, on, view });
  now.current = { data, on, view };

  const paint = useCallback((i: number, canvas: HTMLCanvasElement) => {
    const { data: d, view: v } = now.current;
    const g = canvas.getContext("2d");
    if (d && g) hits.current[i] = SCREENS[i].paint(g, canvas.width, canvas.height, d, v);
  }, []);

  const change = useCallback((v: Partial<View>) => setView((was) => ({ ...was, ...v })), []);

  const open = useCallback((i: number) => {
    setOn(i);
    history.replaceState(null, "", i < 0 ? location.pathname : `#${SCREENS[i].key}`);
    const el = section.current;
    if (i >= 0 && el && room.current && Math.abs(el.getBoundingClientRect().top - parseFloat(getComputedStyle(el).scrollMarginTop)) > 8) el.scrollIntoView({ block: "start" });
  }, []);

  /** Pick out whatever was tapped on the screen in front. */
  const touch = useCallback(
    (i: number, x: number, y: number) => {
      const key = SCREENS[i].key;
      const id = hitAt(key, hits.current[i] ?? [], x, y);
      if (key === "picks") change({ tapped: id });
      if (key === "calls") {
        change({ who: id });
        setTyped(id === null ? "" : (now.current.data?.record.players.get(id)?.name ?? ""));
      }
      if (key === "ideas") change({ idea: id });
      if (key === "season") change({ week: id });
    },
    [change]
  );

  // The record, the face and the 3D arrive together; then the room is built.
  useEffect(() => {
    let live = true;
    Promise.all([fetch("/record.json").then((r) => (r.ok ? (r.json() as Promise<RecordFile>) : Promise.reject(new Error(String(r.status))))), loadFace()])
      .then(async ([file]) => {
        const record = readRecord(file);
        const played = record.weeks.filter((w) => w.played);
        const d = { record, next };
        const v = { ...now.current.view, gw: (played[played.length - 1] ?? record.weeks[record.weeks.length - 1]).gw };
        const { createRoom } = await import("@/lib/room/scene").catch(() => ({ createRoom: null }));
        if (!live) return;
        now.current = { ...now.current, data: d, view: v };
        setData(d);
        setView(v);
        const start = SCREENS.findIndex((s) => `#${s.key}` === location.hash);
        try {
          room.current = createRoom!({
            canvas: stage.current!,
            count: SCREENS.length,
            paint,
            still: matchMedia("(prefers-reduced-motion: reduce)").matches,
            onTap: (i, x, y) => (i >= 0 && i === now.current.on ? touch(i, x, y) : i !== now.current.on && open(i)),
          });
          setMode("room");
          setOn(start);
        } catch {
          setMode("flat");
          setOn(Math.max(0, start));
        }
      })
      .catch(() => live && setMode("failed"));
    return () => {
      live = false;
      room.current?.dispose();
      room.current = null;
    };
    // Built once: `next` only changes with a new deployment.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (mode === "room") room.current?.go(on);
  }, [mode, on]);

  // Redraw only the pictures a change shows up in
  const redraw = useCallback(
    (key: ScreenKey) => {
      room.current?.repaint(at(key));
      if (flat.current && now.current.on === at(key)) paint(at(key), flat.current);
    },
    [paint]
  );
  useEffect(() => redraw("picks"), [redraw, mode, on, view.gw, view.tapped]);
  useEffect(() => redraw("calls"), [redraw, mode, on, view.who]);
  useEffect(() => redraw("ideas"), [redraw, mode, on, view.idea]);
  useEffect(() => redraw("season"), [redraw, mode, on, view.week]);

  // The clock ticks while it can be seen
  useEffect(() => {
    const el = section.current;
    if (!el || (mode !== "room" && mode !== "flat")) return;
    let seen = true;
    const io = new IntersectionObserver(([e]) => (seen = e.isIntersecting));
    io.observe(el);
    redraw("clock");
    const t = setInterval(() => seen && !document.hidden && redraw("clock"), 1000);
    return () => {
      io.disconnect();
      clearInterval(t);
    };
  }, [redraw, mode, on]);

  // The room fits the screen into what the caption leaves
  useEffect(() => {
    const fit = new ResizeObserver(() => {
      if (caption.current) room.current?.inset(caption.current.offsetHeight);
    });
    const size = new ResizeObserver(() => room.current?.resize());
    if (caption.current) fit.observe(caption.current);
    if (stage.current) size.observe(stage.current);
    return () => {
      fit.disconnect();
      size.disconnect();
    };
  }, [mode]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape" && now.current.on >= 0 && room.current) open(-1);
    };
    const hash = () => setOn(SCREENS.findIndex((s) => `#${s.key}` === location.hash));
    addEventListener("keydown", key);
    addEventListener("hashchange", hash);
    return () => {
      removeEventListener("keydown", key);
      removeEventListener("hashchange", hash);
    };
  }, [open]);

  const words = data && on >= 0 ? describe(SCREENS[on].key, data, view) : null;

  // Which players to offer beside the search box
  const names = useMemo(() => {
    if (!data) return [];
    const q = plainName(typed.trim());
    const called = new Set(data.record.calls.map((c) => c.id));
    const all = [...data.record.players.values()];
    const chosen = view.who === null ? null : data.record.players.get(view.who);
    if (q && plainName(chosen?.name ?? "") !== q)
      return all.filter((p) => called.has(p.id) && plainName(p.name).includes(q)).slice(0, 4);
    const times = new Map<number, number>();
    for (const w of data.record.weeks) for (const p of w.xi) if (called.has(p.id)) times.set(p.id, (times.get(p.id) ?? 0) + 1);
    return [...times].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([id]) => data.record.players.get(id)!);
  }, [data, typed, view.who]);
  const choose = (id: number | null) => {
    change({ who: id });
    setTyped(id === null ? "" : (data?.record.players.get(id)?.name ?? ""));
  };

  const step = (by: number) => {
    if (!data || on < 0) return;
    const round = (list: number[], from: number | null) =>
      from === null ? list[by > 0 ? 0 : list.length - 1] : list[(list.indexOf(from) + by + list.length) % list.length];
    const key = SCREENS[on].key;
    if (key === "picks") change({ gw: round(data.record.weeks.map((w) => w.gw), view.gw), tapped: null });
    if (key === "ideas") change({ idea: round(IDEAS.map((_, i) => i), view.idea) });
    if (key === "season") change({ week: round(data.record.season.map((w) => w.gw), view.week) });
  };
  const steps: Partial<Record<ScreenKey, [string, string]>> = {
    picks: ["Week before", "Week after"],
    ideas: ["Previous", "Next idea"],
    season: ["Week before", "Week after"],
  };

  const list = (
    <ul className="flex flex-wrap gap-x-5 gap-y-1">
      {SCREENS.map((s, i) => (
        <li key={s.key}>
          <button
            type="button"
            aria-current={i === on || undefined}
            onClick={() => {
              open(i);
              requestAnimationFrame(() => caption.current?.focus({ preventScroll: true }));
            }}
            className="min-h-[44px] border-b-2 border-transparent text-[15.5px] font-bold text-white aria-[current]:border-[#ffd54a]"
          >
            {s.name}
          </button>
        </li>
      ))}
    </ul>
  );

  return (
    <section
      ref={section}
      aria-label="The review room"
      className={`relative isolate scroll-mt-[var(--header-h)] overflow-hidden bg-[#0c0e10] text-white ${
        mode === "flat" ? "" : "h-[calc(100svh-var(--header-h,104px))] min-h-[440px]"
      }`}
    >
      {mode !== "flat" && (
        <>
          <canvas ref={stage} aria-hidden className={`absolute inset-0 h-full w-full touch-pan-y select-none ${mode === "room" ? "cursor-pointer" : "invisible"}`} />
          {mode === "room" && (
            <nav aria-label="Screens" className="sr-only focus-within:not-sr-only focus-within:absolute focus-within:inset-x-0 focus-within:top-0 focus-within:z-10 focus-within:bg-[#101315] focus-within:px-4">
              {list}
            </nav>
          )}
        </>
      )}
      {mode === "loading" && <p className="absolute inset-0 grid place-content-center text-[17px]">Setting up the room</p>}
      {mode === "failed" && (
        <p className="absolute inset-0 grid place-content-center px-8 text-center text-[17px]">The screens didn&rsquo;t load. Refresh to try again, or read on below.</p>
      )}

      {mode === "flat" && on >= 0 && (
        <div className="mx-auto max-w-[900px] pt-2">
          <div className="px-4">{list}</div>
          <canvas
            ref={flat}
            aria-hidden
            width={1040}
            height={840}
            className="mt-1 block w-full cursor-pointer"
            onClick={(e) => touch(on, ...place(e))}
          />
        </div>
      )}

      {(mode === "room" || mode === "flat") && (
        <div
          ref={caption}
          tabIndex={-1}
          className={
            on < 0
              ? "pointer-events-none absolute inset-x-0 bottom-0 pb-3 text-center outline-none focus-visible:outline-none"
              : `mx-auto max-w-[600px] bg-[#101315] px-4 pb-4 pt-3.5 outline-none focus-visible:outline-none ${mode === "room" ? "absolute inset-x-0 bottom-0" : ""}`
          }
        >
          {on < 0 ? (
            <p className="inline-block bg-[#101315] px-4 py-2.5 text-[16px] font-bold leading-snug">Tap a screen to walk up to it</p>
          ) : (
            words && (
              <>
                <div aria-live="polite">
                  <h2 className="text-[21px] font-extrabold leading-tight">{words.title}</h2>
                  <p className="mt-1 text-[16px] leading-snug text-[#dfe3e6]">{words.body}</p>
                </div>
                {SCREENS[on].key === "calls" && (
                  <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1">
                    <input
                      type="search"
                      value={typed}
                      onChange={(e) => {
                        setTyped(e.target.value);
                        if (!e.target.value) change({ who: null });
                      }}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && names[0]) {
                          choose(names[0].id);
                          e.currentTarget.blur();
                        }
                        if (e.key === "Escape") e.stopPropagation();
                      }}
                      placeholder="Find a player"
                      aria-label="Find a player"
                      autoComplete="off"
                      className="h-[46px] min-w-0 flex-[1_1_9rem] rounded-[3px] border-0 bg-white px-3 text-[16px] text-[#111] placeholder:text-[#5b6066]"
                    />
                    <button type="button" className={BUTTON} onClick={() => (room.current ? open(-1) : choose(null))}>
                      {mode === "room" ? "Step back" : "Show all"}
                    </button>
                    <p className="flex w-full flex-wrap gap-x-5">
                      {names.map((p) => (
                        <button
                          key={p.id}
                          type="button"
                          onClick={() => choose(p.id)}
                          className={`min-h-[40px] text-[15.5px] font-bold underline decoration-2 underline-offset-4 ${p.id === view.who ? "text-[#ffd54a]" : "text-white"}`}
                        >
                          {p.name}
                        </button>
                      ))}
                      {names.length === 0 && <span className="py-2 text-[15.5px]">No one by that name</span>}
                      {view.who !== null && (
                        <button type="button" onClick={() => choose(null)} className="min-h-[40px] text-[15.5px] font-bold underline decoration-2 underline-offset-4">
                          Show everyone
                        </button>
                      )}
                    </p>
                  </div>
                )}
                {SCREENS[on].key !== "calls" && (
                  <div className="mt-3 flex gap-2">
                    {steps[SCREENS[on].key]?.map((label, k) => (
                      <button key={label} type="button" className={`${BUTTON} flex-1 whitespace-nowrap !px-1`} onClick={() => step(k ? 1 : -1)}>
                        {label}
                      </button>
                    ))}
                    {SCREENS[on].key === "clock" && (
                      <Link href="/" className={`${BUTTON} grid flex-1 place-content-center`}>
                        See the team
                      </Link>
                    )}
                    {mode === "room" && (
                      <button type="button" className={`${BUTTON} flex-1 whitespace-nowrap !px-1`} onClick={() => open(-1)}>
                        Step back
                      </button>
                    )}
                  </div>
                )}
              </>
            )
          )}
        </div>
      )}
    </section>
  );
}

/** What the screen shows, in words. */
function describe(key: ScreenKey, { record, next }: RoomData, view: View): { title: string; body: ReactNode } {
  if (key === "picks") {
    const w = record.weeks.find((x) => x.gw === view.gw)!;
    const p = w.xi.find((x) => x.id === view.tapped);
    const title = `The team it picked for GW${w.gw}`;
    if (p)
      return {
        title,
        body: `${p.name}, ${p.club}: expected ${p.said.toFixed(1)}${p.got === null ? "" : `, got ${p.got}`}${p.captain ? ". Points count double for the captain" : ""}.`,
      };
    return {
      title,
      body: w.played
        ? `It expected ${w.said.toFixed(0)} points from these eleven. They got ${w.got}, with the captain doubled and before any subs.`
        : `It expects ${w.said.toFixed(0)} points from these eleven, with the captain doubled. The real ones go in when the gameweek ends.`,
    };
  }
  if (key === "calls") {
    const his = record.calls.filter((c) => c.id === view.who);
    const p = view.who === null ? null : record.players.get(view.who);
    if (p) {
      const said = his.reduce((s, c) => s + c.said, 0);
      const got = his.reduce((s, c) => s + c.got, 0);
      return {
        title: `${p.name}: expected ${said.toFixed(0)}, got ${got}`,
        body: `Over ${his.length} ${his.length === 1 ? "week" : "weeks"} since GW${record.calls[0].gw}. Blue ones beat the forecast, red ones fell short.`,
      };
    }
    const { high, low } = headline(record.calls);
    return {
      title: "Every call, and what happened",
      body: `One dot is one player in one week, from GW${record.calls[0]?.gw}, when I began saving a forecast for everyone. Those it gave 5 or more averaged ${high.toFixed(1)}. Those under 1 averaged ${low.toFixed(1)}.`,
    };
  }
  if (key === "ideas") {
    const t = view.idea === null ? null : IDEAS[view.idea];
    if (t) return { title: t.short, body: `${signed(t.est)} points${t.note ? "" : " over two seasons"}. ${t.plain}` };
    return {
      title: "Every idea I’ve tested",
      body: "Each was tested by replaying real gameweeks. Green went into the model, red lost points, grey was too close to call. Tap one.",
    };
  }
  if (key === "season") {
    const w = record.season.find((x) => x.gw === view.week);
    if (w) return { title: `GW${w.gw}: ${w.me} points`, body: `The average manager got ${w.average}.` };
    const beat = record.season.filter((x) => x.me >= x.average).length;
    return {
      title: "My own team this season",
      body: `Yellow weeks matched or beat the average manager: ${beat} of ${record.season.length}. The white line is the average.${record.season[0]?.gw > 1 ? ` I joined in GW${record.season[0].gw}.` : ""}`,
    };
  }
  return {
    title: `What it would do for GW${next.gw}`,
    body: `${next.out.length ? `Sell ${next.out.join(", ")}, buy ${next.in.join(", ")}` : "No transfer"}, captain ${next.captain}. It can still change until the deadline.`,
  };
}
