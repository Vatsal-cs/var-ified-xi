// File: record.ts
// Path: var-ified-xi/frontend/lib/record.ts
//
// The model's saved calls and what each one scored (public/record.json,
// written by backend/data_engine/record.py), in the shape the lab's screens
// use. The page's server side reads the file (lib/getTeamData.ts); the room
// fetches it, so the 3,000-odd calls aren't in the page's HTML.

export type RecordFile = {
  season: string;
  /** id: [name, position, club] */
  players: Record<string, [string, string, string]>;
  /** [gameweek, points after hits, average manager] */
  season_points: [number, number, number][];
  weeks: {
    gw: number;
    deadline: string;
    saved_at: string;
    /** [player id, expected, points, minutes]; the last two null until final */
    calls: [number, number, number | null, number | null][];
    /** [player id, 1 if captain] */
    xi: [number, number][];
    /** Before GW10 only the fifteen picked were saved, not every player. */
    squad_only?: boolean;
  }[];
};

export type Player = { id: number; name: string; pos: string; club: string };
/** One player in one finished gameweek. */
export type Call = { gw: number; id: number; said: number; got: number; minutes: number };
export type Pick = Player & { captain: boolean; said: number; got: number | null };
export type Week = { gw: number; played: boolean; xi: Pick[]; said: number; got: number };
export type SeasonWeek = { gw: number; me: number; average: number };

export type LabRecord = {
  players: Map<number, Player>;
  /** Only from weeks when every player's forecast was saved: the picks alone
   *  would tilt the chart towards the ones it liked. */
  calls: Call[];
  weeks: Week[];
  season: SeasonWeek[];
};

export function readRecord(file: RecordFile): LabRecord {
  const players = new Map<number, Player>(
    Object.entries(file.players).map(([id, [name, pos, club]]) => [Number(id), { id: Number(id), name, pos, club }])
  );
  const calls: Call[] = [];
  const weeks: Week[] = file.weeks.map((w) => {
    const by = new Map(w.calls.map((c) => [c[0], c]));
    const played = w.calls.every((c) => c[2] !== null);
    if (played && !w.squad_only) for (const [id, said, got, minutes] of w.calls) calls.push({ gw: w.gw, id, said, got: got ?? 0, minutes: minutes ?? 0 });
    const xi = w.xi.map(([id, c]) => {
      const call = by.get(id);
      return { ...players.get(id)!, captain: c === 1, said: call?.[1] ?? 0, got: played ? (call?.[2] ?? 0) : null };
    });
    const sum = (f: (p: Pick) => number) => xi.reduce((s, p) => s + f(p) * (p.captain ? 2 : 1), 0);
    return { gw: w.gw, played, xi, said: sum((p) => p.said), got: sum((p) => p.got ?? 0) };
  });
  return {
    players,
    calls,
    weeks,
    season: file.season_points.map(([gw, me, average]) => ({ gw, me, average })),
  };
}

export const mean = (xs: number[]) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : 0);

/** How the big and the small forecasts turned out, on average. */
export function headline(calls: Call[]) {
  return {
    high: mean(calls.filter((c) => c.said >= 5).map((c) => c.got)),
    low: mean(calls.filter((c) => c.said < 1).map((c) => c.got)),
  };
}

/** For matching a typed name: lower case, accents dropped. */
export const plainName = (s: string) =>
  s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/ø/g, "o").replace(/ß/g, "ss");
