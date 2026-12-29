// File: screens.ts
// Path: var-ified-xi/frontend/lib/room/screens.ts
//
// What's on each screen of the lab's review room, drawn on a 2D canvas. The
// 3D room puts the canvases on its monitors (scene.ts); a browser without 3D
// shows the same canvases flat (components/VarRoom.tsx). Each painter returns
// where its players, dots or bars are, so a tap can be matched to one.

import { LAB_TESTS } from "../lab";
import type { LabRecord } from "../record";
import { goalkeeperKit, kitFor, type Kit } from "../teams";

export type ScreenKey = "picks" | "calls" | "ideas" | "season" | "clock";

/** What the visitor has picked out on the screens. */
export type View = {
  gw: number;
  /** A player tapped on the pitch. */
  tapped: number | null;
  /** A player picked out on the chart of every call. */
  who: number | null;
  idea: number | null;
  week: number | null;
};

export type NextCall = { gw: number; deadline: string; captain: string; out: string[]; in: string[] };
export type RoomData = { record: LabRecord; next: NextCall };

/** Something on a screen that can be tapped: its middle, reach and id. */
export type Hit = { x: number; y: number; r: number; id: number };

type Ctx = CanvasRenderingContext2D;
type Painter = (g: Ctx, w: number, h: number, data: RoomData, view: View) => Hit[];

const INK = "#17120f";
export const IDEAS = [...LAB_TESTS].sort((a, b) => b.est - a.est);

let family = "Arial, sans-serif";
/** The site's own reading face, loaded before the first screen is drawn. */
export async function loadFace() {
  const f = getComputedStyle(document.documentElement).getPropertyValue("--font-sans").trim();
  if (f) family = `${f}, Arial, sans-serif`;
  await Promise.all([500, 700, 800].map((w) => document.fonts?.load(`${w} 40px ${family}`))).catch(() => undefined);
}

const font = (weight: number, px: number) => `${weight} ${px}px ${family}`;

function text(g: Ctx, s: string, x: number, y: number, weight: number, px: number, colour: string, align: CanvasTextAlign = "left") {
  g.font = font(weight, px);
  g.fillStyle = colour;
  g.textAlign = align;
  g.textBaseline = "alphabetic";
  g.fillText(s, x, y);
}

/** The largest size, up to px, at which the text fits the width. */
function fit(g: Ctx, s: string, weight: number, px: number, width: number) {
  g.font = font(weight, px);
  return Math.min(px, (px * width) / Math.max(1, g.measureText(s).width));
}

function disc(g: Ctx, x: number, y: number, r: number, fill: string) {
  g.beginPath();
  g.arc(x, y, r, 0, Math.PI * 2);
  g.fillStyle = fill;
  g.fill();
}

function shirt(g: Ctx, x: number, y: number, s: number, kit: Kit) {
  g.save();
  g.translate(x, y);
  g.scale(s, s);
  g.beginPath();
  g.moveTo(-16, -24);
  g.quadraticCurveTo(0, -14, 16, -24);
  g.lineTo(38, -10);
  g.lineTo(29, 9);
  g.lineTo(20, 4);
  g.lineTo(20, 32);
  g.lineTo(-20, 32);
  g.lineTo(-20, 4);
  g.lineTo(-29, 9);
  g.lineTo(-38, -10);
  g.closePath();
  g.fillStyle = kit.shirt;
  g.fill();
  g.save();
  g.clip();
  if (kit.stripe) {
    g.fillStyle = kit.stripe;
    for (const sx of [-16, -3.5, 9]) g.fillRect(sx, -30, 7, 70);
  }
  if (kit.sleeve) {
    g.fillStyle = kit.sleeve;
    g.fillRect(-40, -30, 19, 45);
    g.fillRect(21, -30, 19, 45);
  }
  g.fillStyle = "rgba(0,0,0,.12)";
  g.fillRect(6, -30, 40, 70);
  g.restore();
  g.strokeStyle = "rgba(0,0,0,.4)";
  g.lineWidth = 1.5;
  g.stroke();
  g.restore();
}

/** The eleven for one gameweek on a pitch, each with what they scored; for
 *  the coming one, what they're expected to. */
const picks: Painter = (g, w, h, { record }, view) => {
  const week = record.weeks.find((x) => x.gw === view.gw) ?? record.weeks[record.weeks.length - 1];
  const tall = h > w * 0.7;
  const top = tall ? 112 : 92;
  g.fillStyle = "#101820";
  g.fillRect(0, 0, w, h);
  const bands = 9;
  for (let i = 0; i < bands; i++) {
    g.fillStyle = i % 2 ? "#2f7a3c" : "#35863f";
    if (tall) g.fillRect(0, top + ((h - top) * i) / bands, w, (h - top) / bands + 1);
    else g.fillRect((w * i) / bands, top, w / bands + 1, h - top);
  }
  g.strokeStyle = "rgba(255,255,255,.55)";
  g.lineWidth = 3;
  g.strokeRect(20, top + 18, w - 40, h - top - 36);
  g.beginPath();
  if (tall) {
    g.moveTo(20, (h + top) / 2);
    g.lineTo(w - 20, (h + top) / 2);
  } else {
    g.moveTo(w / 2, top + 18);
    g.lineTo(w / 2, h - 18);
  }
  g.stroke();
  g.beginPath();
  g.arc(w / 2, (h + top) / 2, 80, 0, Math.PI * 2);
  g.stroke();

  const size = tall ? 58 : 46;
  text(g, `Gameweek ${week.gw}`, 30, top - (tall ? 36 : 30), 800, size, "#fff");
  text(g, week.played ? `${week.got} points` : `${week.said.toFixed(0)} expected`, w - 30, top - (tall ? 36 : 30), 800, size, "#ffd54a", "right");

  const hits: Hit[] = [];
  ["GK", "DEF", "MID", "FWD"].forEach((pos, row) => {
    const line = week.xi.filter((p) => p.pos === pos);
    line.forEach((p, i) => {
      const along = (i + 0.5) / line.length;
      const down = (row + 0.5) / 4;
      const x = tall ? w * along : w * (0.03 + 0.94 * down);
      const y = tall ? top + (h - top) * down - 20 : top + 12 + (h - top - 20) * along - 16;
      shirt(g, x, y, tall ? 1.42 : 1.02, pos === "GK" ? goalkeeperKit(p.club) : kitFor(p.club));

      const room = (tall ? w / line.length : w / 4) - 16;
      const fs = fit(g, p.name, 700, tall ? 34 : 27, room - 18);
      g.font = font(700, fs);
      const plate = Math.max(g.measureText(p.name).width + 18, tall ? 104 : 86);
      const py = y + (tall ? 48 : 36);
      const ph = (tall ? 34 : 27) * 1.3;
      g.fillStyle = view.tapped === p.id ? "#ffd54a" : "#fff";
      g.fillRect(x - plate / 2, py, plate, ph);
      text(g, p.name, x, py + ph / 2 + fs * 0.35, 700, fs, "#111", "center");

      const by = y - (tall ? 25 : 18);
      const r = tall ? 33 : 25;
      const value = (p.got ?? p.said) * (p.captain ? 2 : 1);
      const gold = p.got !== null && p.got >= 8;
      disc(g, x + (tall ? 52 : 40), by, r, gold ? "#ffd54a" : "#101820");
      const label = p.got === null ? value.toFixed(1) : String(value);
      const ls = fit(g, label, 800, tall ? 38 : 28, r * 1.55);
      text(g, label, x + (tall ? 52 : 40), by + ls * 0.35, 800, ls, gold ? "#111" : "#fff", "center");
      if (p.captain) {
        const cx = x - (tall ? 56 : 42);
        disc(g, cx, by, tall ? 24 : 18, "#fff");
        text(g, "C", cx, by + (tall ? 11 : 9), 800, tall ? 32 : 24, "#111", "center");
      }
      hits.push({ x, y: y + 12, r: tall ? 100 : 74, id: p.id });
    });
  });
  return hits;
};

/** Spreads dots that share a whole number of points, the same way each time. */
const jitter = (i: number) => (((i * 7919) % 997) / 997 - 0.5) * 0.72;

const PINK = "#ffd9cf";
const BLUE = "#0b4fb3";
const RED = "#c8102e";

/** Every finished call: expected points across, real points up. */
const calls: Painter = (g, w, h, { record }, view) => {
  const all = record.calls;
  g.fillStyle = PINK;
  g.fillRect(0, 0, w, h);
  const tall = h > w * 0.7;
  const L = 74;
  const R = 26;
  const T = tall ? 150 : 128;
  const B = 92;
  const maxX = Math.max(8.2, ...all.map((c) => c.said + 0.3));
  const maxY = Math.max(21, ...all.map((c) => c.got + 1));
  const X = (v: number) => L + (v / maxX) * (w - L - R);
  const Y = (v: number) => T + ((maxY - v) / (maxY + 4)) * (h - T - B);

  text(g, "Every call", 40, tall ? 86 : 78, 800, tall ? 74 : 66, INK);
  text(g, `${all.length.toLocaleString("en-GB")} since GW${all[0]?.gw ?? ""}`, w - 36, tall ? 84 : 76, 500, 42, INK, "right");

  g.strokeStyle = "rgba(23,18,15,.2)";
  g.lineWidth = 2;
  for (let v = 0; v <= maxY; v += 5) {
    g.beginPath();
    g.moveTo(L, Y(v));
    g.lineTo(w - R, Y(v));
    g.stroke();
    text(g, String(v), L - 14, Y(v) + 11, 500, 32, INK, "right");
  }
  for (let v = 0; v <= maxX; v += 2) text(g, String(v), X(v), h - B + 38, 500, 32, INK, "center");
  text(g, "Points expected", w - R, h - 14, 500, 34, INK, "right");
  text(g, "Points scored", L + 6, T - 6, 500, 34, INK);

  const chosen = view.who;
  g.fillStyle = INK;
  g.globalAlpha = chosen === null ? 0.4 : 0.14;
  all.forEach((c, i) => {
    if (c.id === chosen) return;
    g.beginPath();
    g.arc(X(c.said), Y(c.got + jitter(i)), 4.6, 0, Math.PI * 2);
    g.fill();
  });
  g.globalAlpha = 1;

  // Marks go down first, then each one's name beside or above it, clear of the
  // other marks and names; no name at all beats one that can't be read.
  type Mark = { x: number; y: number; s: string; colour: string; side: "l" | "r" };
  const taken: { l: number; r: number; t: number; b: number }[] = [];
  const write = ({ x, y, s, colour, side }: Mark, gapX = 20) => {
    g.font = font(700, 35);
    const tw = g.measureText(s).width;
    for (const at of [side, side === "l" ? "r" : "l", "above"]) {
      const l = at === "above" ? Math.min(x - tw / 2, w - 8 - tw) : at === "l" ? x - gapX - tw : x + gapX;
      const middle = at === "above" ? y - 38 : y;
      const box = { l, r: l + tw, t: middle - 18, b: middle + 18 };
      if (box.l < L || box.r > w - 6) continue;
      if (taken.some((o) => box.l < o.r && box.r > o.l && box.t < o.b && box.b > o.t)) continue;
      taken.push(box);
      g.textAlign = "left";
      g.textBaseline = "alphabetic";
      g.lineWidth = 9;
      g.lineJoin = "round";
      g.strokeStyle = PINK;
      g.strokeText(s, l, middle + 12);
      g.fillStyle = colour;
      g.fillText(s, l, middle + 12);
      return;
    }
  };
  const place = (marks: Mark[]) => {
    for (const m of marks) {
      disc(g, m.x, m.y, 17, PINK);
      disc(g, m.x, m.y, 13, m.colour);
      taken.push({ l: m.x - 15, r: m.x + 15, t: m.y - 15, b: m.y + 15 });
    }
    marks.forEach((m) => write(m));
  };

  if (chosen === null) {
    // What it got on average, for each point it expected
    g.strokeStyle = BLUE;
    g.lineWidth = 8;
    g.lineJoin = "round";
    g.beginPath();
    let end: [number, number] = [0, 0];
    for (let b = 0; b < 6; b++) {
      const inBin = all.filter((c) => c.said >= b && (b === 5 || c.said < b + 1));
      if (!inBin.length) continue;
      const x = X(inBin.reduce((s, c) => s + c.said, 0) / inBin.length);
      const y = Y(inBin.reduce((s, c) => s + c.got, 0) / inBin.length);
      if (b) g.lineTo(x, y);
      else g.moveTo(x, y);
      end = [x, y];
    }
    g.stroke();
    // The best and worst of it, by name
    const once = (rows: typeof all, n: number) => rows.filter((c, i) => rows.findIndex((o) => o.id === c.id) === i).slice(0, n);
    const marks = (rows: typeof all, colour: string, side: "l" | "r"): Mark[] =>
      rows.map((c) => ({ x: X(c.said), y: Y(c.got), s: record.players.get(c.id)?.name ?? "", colour, side }));
    place([
      ...marks(once(all.filter((c) => c.said >= 5).sort((a, b) => b.got - a.got || b.said - a.said), 2), BLUE, "r"),
      ...marks(once(all.filter((c) => c.said < 4).sort((a, b) => b.got - a.got || a.said - b.said), 2), RED, "r"),
      ...marks(once(all.filter((c) => c.said >= 6 && c.got <= 1).sort((a, b) => b.said - a.said), 1), RED, "r"),
    ]);
    write({ x: end[0], y: end[1] - 34, s: "Average", colour: BLUE, side: "r" }, -26);
  } else {
    place(
      all
        .filter((c) => c.id === chosen)
        .sort((a, b) => b.gw - a.gw)
        .map((c) => ({ x: X(c.said), y: Y(c.got), s: `GW${c.gw}`, colour: c.got >= c.said ? BLUE : RED, side: "r" as const }))
    );
  }
  return all.map((c, i) => ({ x: X(c.said), y: Y(c.got + (c.id === chosen ? 0 : jitter(i))), r: 46, id: c.id }));
};

/** Every idea tested, left for points lost and right for points won. */
const ideas: Painter = (g, w, h, _data, view) => {
  const PAPER = "#e9e4d8";
  g.fillStyle = PAPER;
  g.fillRect(0, 0, w, h);
  const tall = h > w * 0.7;
  const kept = IDEAS.filter((t) => t.verdict === "shipped").length;
  text(g, `${IDEAS.length} ideas tried`, 40, tall ? 90 : 82, 800, tall ? 74 : 68, INK);
  text(g, `${kept} made it in`, 40, tall ? 148 : 136, 500, 42, "#4b443c");
  const reach = Math.max(...IDEAS.map((t) => Math.abs(t.est)));
  const X = (v: number) => w / 2 + (v / reach) * (w / 2 - 74);
  const mid = tall ? h * 0.54 : h * 0.57;
  const gap = tall ? 52 : 41;
  g.fillStyle = INK;
  g.fillRect(X(0) - 2, tall ? 190 : 172, 4, h - (tall ? 290 : 240));
  const placed: Hit[] = [];
  IDEAS.map((t, id) => ({ t, id }))
    .sort((a, b) => Number(a.t.verdict === "none") - Number(b.t.verdict === "none"))
    .forEach(({ t, id }) => {
      const x = X(t.est);
      let y = mid;
      for (let k = 0; k < 40; k++) {
        y = mid + (k % 2 ? 1 : -1) * Math.ceil(k / 2) * (gap / 2);
        if (placed.every((p) => Math.hypot(p.x - x, p.y - y) >= gap)) break;
      }
      placed.push({ x, y, r: 90, id });
    });
  const r = tall ? 21 : 17;
  for (const p of placed) {
    const v = IDEAS[p.id].verdict;
    if (view.idea === p.id) {
      disc(g, p.x, p.y, r + 13, INK);
      disc(g, p.x, p.y, r + 7, PAPER);
    }
    if (v === "worse") {
      // A diamond, so red and green aren't told apart by colour alone
      g.save();
      g.translate(p.x, p.y);
      g.rotate(Math.PI / 4);
      g.fillStyle = "#c8202b";
      g.fillRect(-r * 0.9, -r * 0.9, r * 1.8, r * 1.8);
      g.restore();
    } else disc(g, p.x, p.y, v === "shipped" ? r + 4 : r - 3, v === "shipped" ? "#0a7a3d" : "#7d766c");
  }
  text(g, "Lost points", 40, h - 28, 700, 42, INK);
  text(g, "Won points", w - 40, h - 28, 700, 42, INK, "right");
  return placed;
};

/** My season, a bar a week, against the average manager. */
const season: Painter = (g, w, h, { record }, view) => {
  g.fillStyle = "#0f2747";
  g.fillRect(0, 0, w, h);
  const weeks = record.season;
  const tall = h > w * 0.7;
  const total = (k: "me" | "average") => weeks.reduce((s, x) => s + x[k], 0);
  text(g, `${total("me").toLocaleString("en-GB")} points`, 40, tall ? 90 : 82, 800, tall ? 74 : 68, "#fff");
  text(g, `Average manager ${total("average").toLocaleString("en-GB")}`, 40, tall ? 148 : 136, 500, 42, "#c9d7ea");
  const each = (w - 80) / Math.max(1, weeks.length);
  const base = h - 66;
  const scale = (base - (tall ? 205 : 180)) / Math.max(1, ...weeks.map((x) => Math.max(x.me, x.average)));
  const step = weeks.length > 24 ? 5 : 3;
  return weeks.map((x, i) => {
    const left = 40 + i * each;
    g.globalAlpha = view.week === null || view.week === x.gw ? 1 : 0.45;
    g.fillStyle = x.me >= x.average ? "#ffd54a" : "#e4574c";
    g.fillRect(left + each * 0.08, base - x.me * scale, each * 0.84, x.me * scale);
    g.fillStyle = "#fff";
    g.fillRect(left - 1, base - x.average * scale - 3, each + 2, 6);
    g.globalAlpha = 1;
    if (view.week === null ? i % step === 0 : view.week === x.gw) text(g, String(x.gw), left + each / 2, h - 18, 500, 38, "#c9d7ea", "center");
    return { x: left + each / 2, y: base - (x.me * scale) / 2, r: 0, id: x.gw };
  });
};

/** Time left to the next deadline, and what the model would do about it. */
const clock: Painter = (g, w, h, { next }) => {
  g.fillStyle = "#0e0f10";
  g.fillRect(0, 0, w, h);
  const left = Math.max(0, Math.floor((Date.parse(next.deadline) - Date.now()) / 1000));
  const two = (n: number) => String(n).padStart(2, "0");
  const days = Math.floor(left / 86400);
  const hours = Math.floor(left / 3600);
  const time = days >= 4 ? `${days} days` : `${two(hours)}:${two(Math.floor(left / 60) % 60)}:${two(left % 60)}`;
  const mid = h * 0.52;
  text(g, `Gameweek ${next.gw} deadline`, w / 2, mid - 150, 700, 54, "#fff", "center");
  const shown = left ? time : "Passed";
  g.save();
  // Every digit the same width, so the clock doesn't shuffle as it counts
  g.fontKerning = "none";
  const px = fit(g, shown.replace(/\d/g, "0"), 800, 190, w - 90);
  text(g, shown, w / 2, mid + 50, 800, px, "#ff5a47", "center");
  g.restore();
  const move = next.in.length ? `Buy ${next.in.join(", ")}` : "No transfer";
  text(g, `Captain ${next.captain}`, w / 2, mid + 150, 700, 54, "#fff", "center");
  text(g, move, w / 2, mid + 218, 700, fit(g, move, 700, 54, w - 80), "#fff", "center");
  return [];
};

export const SCREENS: { key: ScreenKey; name: string; paint: Painter }[] = [
  { key: "picks", name: "The team it picked", paint: picks },
  { key: "calls", name: "Every call", paint: calls },
  { key: "ideas", name: "Every idea", paint: ideas },
  { key: "season", name: "My season", paint: season },
  { key: "clock", name: "The next deadline", paint: clock },
];

/** What was tapped, if anything was close enough. The season's bars are
 *  matched by column, the rest by the nearest middle. */
export function hitAt(key: ScreenKey, hits: Hit[], x: number, y: number): number | null {
  const far = (p: Hit) => (key === "season" ? Math.abs(p.x - x) : Math.hypot(p.x - x, p.y - y));
  let best: Hit | null = null;
  for (const p of hits) if (!best || far(p) < far(best)) best = p;
  if (!best) return null;
  return key === "season" || far(best) <= best.r ? best.id : null;
}
