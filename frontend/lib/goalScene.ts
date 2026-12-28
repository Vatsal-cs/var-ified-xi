// File: goalScene.ts
// Path: var-ified-xi/frontend/lib/goalScene.ts
//
// The goal at the top of the lab, drawn on a canvas: a crowd, a goal with a
// net that gives when it's hit, and a ball that can score, hit the post or go
// the wrong way. Everything is placed in metres and projected from a camera
// behind the penalty spot, so the ball shrinks as it flies and the net has
// depth. Flat colours only. It draws frames only while something is moving.

export type Shot = "goal" | "post" | "own";

type V3 = [number, number, number];

const GOAL_W = 7.32;
const GOAL_H = 2.44;
const HALF = GOAL_W / 2;
const CAM_H = 1.75;
const CAM_D = 17; // camera to goal line
const SPOT_Z = -8.2;
const WALL_Z = 7;
const R = 0.17; // a touch bigger than life, so it reads on a phone
const G = -9.8;

const C = {
  stand: "#1f5fa8",
  wall: "#123a6b",
  grassA: "#2c8a4a",
  grassB: "#35995a",
  line: "#eaf5ea",
  post: "#ffffff",
  postShade: "#c9d6e4",
  net: "rgba(255,255,255,0.62)",
  netFar: "rgba(255,255,255,0.42)",
  ball: "#fdfcf7",
  ink: "#17191d",
};
const SHIRTS = ["#ffc53d", "#e2482d", "#fdfcf7", "#7db7e8", "#35995a", "#f08a5d"];
const SKIN = ["#f2c9a1", "#d99e6c", "#a86d42", "#6f4527"];

// Net over the back of the goal: a grid that swings on springs.
const NX = 30;
const NY = 11;
const backZ = (y: number) => 2.1 - (y / GOAL_H) * 1.15;

/** The ball's panels: a truncated icosahedron, twelve black pentagons and the
 *  seams between them, as points on a unit sphere. */
const PANELS = (() => {
  const p = (1 + Math.sqrt(5)) / 2;
  const n = Math.hypot(1, p);
  const verts: V3[] = [];
  for (const a of [-1, 1])
    for (const b of [-p, p]) verts.push([0, a / n, b / n], [a / n, b / n, 0], [b / n, 0, a / n]);
  const dot = (a: V3, b: V3) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const unit = (a: V3): V3 => {
    const l = Math.hypot(...a);
    return [a[0] / l, a[1] / l, a[2] / l];
  };
  const corner = (i: number, j: number) =>
    unit([0, 1, 2].map((k) => verts[i][k] * 2 + verts[j][k]) as unknown as V3);
  const near = verts.map((v, i) => verts.map((_, j) => j).filter((j) => j !== i && dot(v, verts[j]) > 0.4));
  const pentagons = verts.map((v, i) => {
    // Neighbours in order round the vertex, so the corners join up.
    const u = unit([0, 1, 2].map((k) => verts[near[i][0]][k] - v[k] * dot(v, verts[near[i][0]])) as unknown as V3);
    const w: V3 = [v[1] * u[2] - v[2] * u[1], v[2] * u[0] - v[0] * u[2], v[0] * u[1] - v[1] * u[0]];
    const order = [...near[i]].sort(
      (a, b) => Math.atan2(dot(verts[a], w), dot(verts[a], u)) - Math.atan2(dot(verts[b], w), dot(verts[b], u))
    );
    return order.map((j) => corner(i, j));
  });
  const seams: [V3, V3][] = [];
  near.forEach((js, i) => js.forEach((j) => i < j && seams.push([corner(i, j), corner(j, i)])));
  return { verts, pentagons, seams };
})();

export class GoalScene {
  private ctx: CanvasRenderingContext2D;
  private w = 0;
  private h = 0;
  private f = 1;
  private cx = 0;
  private horizon = 0;
  private raf = 0;
  private last = 0;
  private time = 0;

  private pos: V3 = [0, R, SPOT_Z];
  private vel: V3 = [0, 0, 0];
  private rot: number[] = [1, 0, 0, 0, 1, 0, 0, 0, 1];
  private mode: "rest" | "flight" | "loose" | "gone" = "rest";
  private flight = { t: 0, dur: 1, from: [0, 0, 0] as V3, to: [0, 0, 0] as V3, lift: 0 };
  private shot: Shot = "goal";
  private side = 1;
  private done: (() => void) | null = null;

  private net = new Float32Array((NX + 1) * (NY + 1));
  private netV = new Float32Array((NX + 1) * (NY + 1));
  private shake = 0;
  private cheer = 0;
  private fans: { x: number; row: number; shirt: string; skin: string; phase: number }[] = [];

  constructor(
    private canvas: HTMLCanvasElement,
    private still: boolean
  ) {
    this.ctx = canvas.getContext("2d")!;
  }

  /** Fit the canvas: the ball sits `reserve` px above the bottom, clear of the
   *  buttons, and the goal is as big as it can be with `words` px of plain wall
   *  left for the text between the crowd and the crossbar. Returns that gap. */
  resize(w: number, h: number, reserve: number, words: number): { top: number; height: number } {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    this.w = w;
    this.h = h;
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const spot = CAM_H / (CAM_D + SPOT_Z); // horizon to ball, per unit of f
    const bar = (GOAL_H - CAM_H) / CAM_D; // horizon to crossbar, per unit of f
    const top = this.wallTop();
    const most = (((h - reserve - top - words) / (spot + bar)) * GOAL_W) / CAM_D;
    const goal = Math.max(240, Math.min(w * 0.8, 660, most));
    this.f = (goal * CAM_D) / GOAL_W;
    this.cx = w / 2;
    this.horizon = h - reserve - this.f * spot;
    // The same fans in the same seats at any width.
    let seed = 11;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    this.fans = [];
    const size = this.fan();
    for (let row = 0; row < 3; row++)
      for (let x = -size * (row % 2 ? 0.5 : 0); x < w + size; x += size)
        this.fans.push({
          x: x + (rnd() - 0.5) * size * 0.18,
          row,
          shirt: SHIRTS[Math.floor(rnd() * SHIRTS.length)],
          skin: SKIN[Math.floor(rnd() * SKIN.length)],
          phase: rnd() * Math.PI * 2,
        });
    this.draw();
    return { top, height: this.horizon - this.f * bar - top };
  }

  private fan() {
    return Math.max(17, Math.min(27, this.w * 0.05));
  }
  private wallTop() {
    return this.fan() * 2.5;
  }

  reset() {
    this.pos = [0, R, SPOT_Z];
    this.vel = [0, 0, 0];
    this.mode = "rest";
    this.done = null;
    this.draw();
  }

  take(shot: Shot, side: number, done: () => void) {
    this.shot = shot;
    this.side = side;
    this.done = done;
    const to: V3 =
      shot === "goal"
        ? [side * 2.55, 1.75, backZ(1.75) - R]
        : shot === "post"
          ? [side * (HALF - 0.05), 1.35, -R]
          : [side * 0.9, 1.15, -CAM_D + 0.9];
    this.flight = { t: 0, dur: shot === "own" ? 0.75 : 0.62, from: [...this.pos] as V3, to, lift: shot === "own" ? 0.5 : 0.55 };
    this.mode = "flight";
    if (this.still) {
      // Reduced motion: straight to where it ends up.
      this.pos = shot === "goal" ? [side * 2.2, R, 1.1] : shot === "post" ? [side * 5.2, R, -2.5] : [0, R, -40];
      this.mode = shot === "own" ? "gone" : "rest";
      this.draw();
      this.land();
      return;
    }
    this.start();
  }

  stop() {
    cancelAnimationFrame(this.raf);
    this.raf = 0;
  }

  private land() {
    const d = this.done;
    this.done = null;
    d?.();
  }

  private start() {
    if (this.raf) return;
    this.last = performance.now();
    const tick = (now: number) => {
      const dt = Math.min(0.05, (now - this.last) / 1000);
      this.last = now;
      // Two half steps keep the net's springs steady.
      const live = this.step(dt / 2) && this.step(dt / 2);
      this.draw();
      this.raf = live ? requestAnimationFrame(tick) : 0;
    };
    this.raf = requestAnimationFrame(tick);
  }

  private step(dt: number): boolean {
    this.time += dt;
    const from: V3 = [...this.pos] as V3;
    if (this.mode === "flight") {
      const f = this.flight;
      f.t = Math.min(1, f.t + dt / f.dur);
      const e = f.t;
      this.pos = [0, 1, 2].map((k) => f.from[k] + (f.to[k] - f.from[k]) * e) as unknown as V3;
      this.pos[1] += Math.sin(Math.PI * e) * f.lift;
      if (e >= 1) this.hit();
    } else if (this.mode === "loose") {
      this.vel[1] += G * dt;
      this.pos = this.pos.map((p, k) => p + this.vel[k] * dt) as unknown as V3;
      if (this.pos[1] < R) {
        this.pos[1] = R;
        this.vel[1] = Math.abs(this.vel[1]) > 0.9 ? -this.vel[1] * 0.52 : 0;
      }
      if (this.pos[1] <= R + 0.01) {
        const drag = Math.exp(-1.5 * dt);
        this.vel[0] *= drag;
        this.vel[2] *= drag;
      }
      if (this.shot === "goal") this.pos[2] = Math.min(this.pos[2], backZ(this.pos[1]) - R);
      if (Math.hypot(...this.vel) < 0.12 && this.pos[1] <= R + 0.01) this.mode = "rest";
    }
    this.spin([this.pos[0] - from[0], this.pos[1] - from[1], this.pos[2] - from[2]]);

    let energy = 0;
    const row = NX + 1;
    for (let j = 1; j < NY; j++)
      for (let i = 1; i < NX; i++) {
        const k = j * row + i;
        const pull = this.net[k - 1] + this.net[k + 1] + this.net[k - row] + this.net[k + row] - 4 * this.net[k];
        this.netV[k] += (pull * 900 - this.net[k] * 60 - this.netV[k] * 4.2) * dt;
        energy += Math.abs(this.netV[k]);
      }
    for (let k = 0; k < this.net.length; k++) this.net[k] += this.netV[k] * dt;

    this.shake *= Math.exp(-5 * dt);
    this.cheer = Math.max(0, this.cheer - dt / 2.6);
    return this.mode === "flight" || this.mode === "loose" || energy > 0.6 || this.shake > 0.01 || this.cheer > 0;
  }

  private hit() {
    if (this.shot === "goal") {
      const row = NX + 1;
      const ci = ((this.pos[0] + HALF) / GOAL_W) * NX;
      const cj = (this.pos[1] / GOAL_H) * NY;
      for (let j = 1; j < NY; j++)
        for (let i = 1; i < NX; i++) this.netV[j * row + i] += 26 * Math.exp(-((i - ci) ** 2 + (j - cj) ** 2) / 7);
      this.vel = [-this.side * 0.5, 0.2, -0.9];
      this.cheer = 1;
      this.mode = "loose";
    } else if (this.shot === "post") {
      this.vel = [this.side * 3.4, 2.4, -4.6];
      this.shake = 1;
      this.mode = "loose";
    } else {
      this.mode = "gone";
    }
    this.land();
  }

  /** Roll the ball about the axis across its path. */
  private spin(d: V3) {
    const dist = Math.hypot(...d);
    if (dist < 1e-5) return;
    const a = Math.min(dist / R, 0.5) * 0.55;
    const l = Math.hypot(d[2], d[0]) || 1;
    const [x, z] = [d[2] / l, -d[0] / l];
    const c = Math.cos(a);
    const s = Math.sin(a);
    const t = 1 - c;
    const m = [t * x * x + c, -s * z, t * x * z, s * z, c, -s * x, t * x * z, s * x, t * z * z + c];
    const r = this.rot;
    this.rot = [0, 1, 2].flatMap((i) => [0, 1, 2].map((j) => m[i * 3] * r[j] + m[i * 3 + 1] * r[3 + j] + m[i * 3 + 2] * r[6 + j]));
  }

  private at(x: number, y: number, z: number): [number, number, number] {
    const k = this.f / (z + CAM_D);
    return [this.cx + x * k, this.horizon - (y - CAM_H) * k, k];
  }

  private poly(points: V3[], fill?: string, stroke?: string, width = 1, close = true) {
    const g = this.ctx;
    g.beginPath();
    points.forEach((p, i) => {
      const [x, y] = this.at(...p);
      if (i) g.lineTo(x, y);
      else g.moveTo(x, y);
    });
    if (close) g.closePath();
    if (fill) {
      g.fillStyle = fill;
      g.fill();
    }
    if (stroke) {
      g.strokeStyle = stroke;
      g.lineWidth = width;
      g.stroke();
    }
  }

  private draw() {
    const g = this.ctx;
    if (!this.w) return;
    g.fillStyle = C.stand;
    g.fillRect(0, 0, this.w, this.h);
    this.drawCrowd();
    this.drawGrass();
    const inGoal = this.pos[2] > -R;
    this.drawNet();
    if (inGoal) this.drawBall();
    this.drawFrame();
    if (!inGoal && this.mode !== "gone") this.drawBall();
  }

  private drawCrowd() {
    const g = this.ctx;
    const size = this.fan();
    const top = this.wallTop();
    for (const fan of this.fans) {
      const hop = this.cheer > 0 ? Math.abs(Math.sin(this.time * 9 + fan.phase)) * size * 0.42 * Math.min(1, this.cheer * 2) : 0;
      const y = top - (2 - fan.row) * size * 0.62 - hop;
      g.fillStyle = fan.shirt;
      g.beginPath();
      g.arc(fan.x, y + size * 0.12, size * 0.42, Math.PI, 0);
      g.rect(fan.x - size * 0.42, y + size * 0.1, size * 0.84, size * 0.9);
      g.fill();
      g.fillStyle = fan.skin;
      g.beginPath();
      g.arc(fan.x, y - size * 0.45, size * 0.25, 0, Math.PI * 2);
      g.fill();
    }
    // The wall behind the goal: plain, so the net reads against it.
    const foot = this.at(0, 0, WALL_Z)[1];
    g.fillStyle = C.wall;
    g.fillRect(0, top, this.w, foot - top);
  }

  private drawGrass() {
    const g = this.ctx;
    const foot = this.at(0, 0, WALL_Z)[1];
    g.fillStyle = C.grassA;
    g.fillRect(0, foot, this.w, this.h - foot);
    g.fillStyle = C.grassB;
    for (let z = WALL_Z; z > -CAM_D + 1; z -= 4) {
      const y0 = this.at(0, 0, z)[1];
      const y1 = this.at(0, 0, Math.max(z - 2, -CAM_D + 0.6))[1];
      g.fillRect(0, y0, this.w, y1 - y0);
    }
    const flat = (x0: number, z0: number, x1: number, z1: number) =>
      this.poly(
        [
          [x0, 0, z0],
          [x1, 0, z0],
          [x1, 0, z1],
          [x0, 0, z1],
        ],
        C.line
      );
    flat(-40, -0.06, 40, 0.06);
    flat(-9.16, -5.56, 9.16, -5.42);
    for (const s of [-1, 1]) flat(s * 9.16 - 0.06, -5.5, s * 9.16 + 0.06, 0);
    // The spot
    const [x, y, k] = this.at(0, 0, SPOT_Z);
    g.fillStyle = C.line;
    g.beginPath();
    g.ellipse(x, y, k * 0.16, k * 0.16 * 0.22, 0, 0, Math.PI * 2);
    g.fill();
  }

  private drawNet() {
    const g = this.ctx;
    const row = NX + 1;
    const jolt = this.shake * Math.sin(this.time * 55) * 0.05;
    const back = (i: number, j: number): V3 => {
      const y = (j / NY) * GOAL_H;
      return [-HALF + (i / NX) * GOAL_W + jolt, y, backZ(y) + this.net[j * row + i]];
    };
    g.lineWidth = 1;
    g.strokeStyle = C.netFar;
    g.beginPath();
    const run = (n: number, p: (i: number) => V3) => {
      for (let i = 0; i <= n; i++) {
        const [x, y] = this.at(...p(i));
        if (i) g.lineTo(x, y);
        else g.moveTo(x, y);
      }
    };
    for (let j = 0; j <= NY; j++) run(NX, (i) => back(i, j));
    for (let i = 0; i <= NX; i++) run(NY, (j) => back(i, j));
    g.stroke();

    g.strokeStyle = C.net;
    g.beginPath();
    const depth = 8;
    for (const s of [-1, 1]) {
      const x = s * HALF + jolt;
      for (let j = 0; j <= NY; j++) {
        const y = (j / NY) * GOAL_H;
        run(1, (i) => [x, y, i * backZ(y)]);
      }
      for (let d = 1; d <= depth; d++) run(NY, (j) => [x, (j / NY) * GOAL_H, (d / depth) * backZ((j / NY) * GOAL_H)]);
    }
    for (let i = 0; i <= NX; i++) run(1, (d) => [-HALF + (i / NX) * GOAL_W + jolt, GOAL_H, d * backZ(GOAL_H)]);
    for (let d = 1; d <= 3; d++) run(1, (i) => [(i ? HALF : -HALF) + jolt, GOAL_H, (d / 3) * backZ(GOAL_H)]);
    g.stroke();
  }

  private drawFrame() {
    const g = this.ctx;
    const jolt = this.shake * Math.sin(this.time * 55) * 0.05;
    const thick = Math.max(5, (this.f / CAM_D) * 0.14);
    g.lineJoin = "round";
    g.lineCap = "butt";
    const frame: V3[] = [
      [-HALF + jolt, 0, 0],
      [-HALF + jolt, GOAL_H, 0],
      [HALF + jolt, GOAL_H, 0],
      [HALF + jolt, 0, 0],
    ];
    this.poly(frame, undefined, C.postShade, thick, false);
    g.save();
    g.translate(-thick * 0.14, -thick * 0.14);
    this.poly(frame, undefined, C.post, thick * 0.7, false);
    g.restore();
  }

  private drawBall() {
    const g = this.ctx;
    const [x, y, k] = this.at(...this.pos);
    const r = R * k;
    // Its shadow, on the ground right under it, fainter as it rises.
    const [sx, sy] = this.at(this.pos[0], 0, this.pos[2]);
    g.fillStyle = `rgba(10,40,20,${0.34 / (1 + this.pos[1] * 0.8)})`;
    g.beginPath();
    g.ellipse(sx, sy, r * 1.05, r * 0.26, 0, 0, Math.PI * 2);
    g.fill();

    g.save();
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.fillStyle = C.ball;
    g.fill();
    g.clip();
    const m = this.rot;
    const turn = (p: V3): V3 => [
      m[0] * p[0] + m[1] * p[1] + m[2] * p[2],
      m[3] * p[0] + m[4] * p[1] + m[5] * p[2],
      m[6] * p[0] + m[7] * p[1] + m[8] * p[2],
    ];
    g.strokeStyle = "#8d9096";
    g.lineWidth = Math.max(0.7, r * 0.05);
    g.beginPath();
    for (const [a, b] of PANELS.seams) {
      const p = turn(a);
      const q = turn(b);
      if (p[2] > 0.12 || q[2] > 0.12) continue; // the far side: +z is away
      g.moveTo(x + p[0] * r, y - p[1] * r);
      g.lineTo(x + q[0] * r, y - q[1] * r);
    }
    g.stroke();
    g.fillStyle = C.ink;
    PANELS.pentagons.forEach((corners, i) => {
      if (turn(PANELS.verts[i])[2] > 0.18) return;
      g.beginPath();
      corners.forEach((p, n) => {
        const q = turn(p);
        if (n) g.lineTo(x + q[0] * r, y - q[1] * r);
        else g.moveTo(x + q[0] * r, y - q[1] * r);
      });
      g.closePath();
      g.fill();
    });
    // One flat step of shade on the underside
    g.fillStyle = "rgba(20,30,50,0.16)";
    g.beginPath();
    g.rect(x - r * 2, y - r * 2, r * 4, r * 4);
    g.arc(x - r * 0.22, y - r * 0.28, r * 1.02, 0, Math.PI * 2, true);
    g.fill();
    g.restore();
    g.strokeStyle = "rgba(23,25,29,0.55)";
    g.lineWidth = Math.max(0.8, r * 0.05);
    g.beginPath();
    g.arc(x, y, r, 0, Math.PI * 2);
    g.stroke();
  }
}
