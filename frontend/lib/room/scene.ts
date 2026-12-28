// File: scene.ts
// Path: var-ified-xi/frontend/lib/room/scene.ts
//
// The lab's review room in three.js: a slatted wall of monitors, a desk with
// two operators' panels, and a camera that walks up to whichever monitor is
// tapped. What's on the monitors comes from screens.ts. Two arrangements of
// the same furniture: the monitors stacked for a phone held upright, spread
// for anything wider. It only draws while something moves, shadows are drawn
// once, and it drops its resolution if frames come slowly.
//
// Loaded on demand (components/VarRoom.tsx), so three.js never reaches the
// other pages.

import * as THREE from "three";

export type Room = {
  /** Walk to a monitor, or back to the desk with -1. */
  go(i: number): void;
  /** Redraw one monitor's picture. */
  repaint(i: number): void;
  /** How many pixels at the bottom the caption covers. */
  inset(px: number): void;
  resize(): void;
  dispose(): void;
};

type Options = {
  canvas: HTMLCanvasElement;
  count: number;
  paint(i: number, canvas: HTMLCanvasElement): void;
  /** A tap: the monitor under it, or -1, and where on its picture. */
  onTap(i: number, x: number, y: number): void;
  /** Jump rather than walk, for visitors who ask for less motion. */
  still: boolean;
};

type Monitor = {
  group: THREE.Group;
  face: THREE.Mesh;
  canvas: HTMLCanvasElement;
  texture: THREE.CanvasTexture;
  w: number;
  h: number;
};
type Pose = { at: THREE.Vector3; to: THREE.Vector3 };

const vec = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
const standard = (color: string, roughness = 0.7, metalness = 0) =>
  new THREE.MeshStandardMaterial({ color, roughness, metalness });

/** A slab with rounded corners and a softened edge. */
function slab(w: number, h: number, depth: number, r: number, bevel = 0.012) {
  const s = new THREE.Shape();
  const x = -w / 2;
  const y = -h / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y);
  s.quadraticCurveTo(x + w, y, x + w, y + r);
  s.lineTo(x + w, y + h - r);
  s.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  s.lineTo(x + r, y + h);
  s.quadraticCurveTo(x, y + h, x, y + h - r);
  s.lineTo(x, y + r);
  s.quadraticCurveTo(x, y, x + r, y);
  return new THREE.ExtrudeGeometry(s, {
    depth,
    bevelEnabled: true,
    bevelSize: bevel,
    bevelThickness: bevel,
    bevelSegments: 3,
    curveSegments: 8,
  });
}

const lathe = (points: [number, number][], around: number) =>
  new THREE.LatheGeometry(points.map(([x, y]) => new THREE.Vector2(x, y)), around);

/** Wood grain: long uneven streaks, drawn once and shared. */
function grain() {
  const c = document.createElement("canvas");
  c.width = 1024;
  c.height = 256;
  const g = c.getContext("2d")!;
  g.fillStyle = "#b98f63";
  g.fillRect(0, 0, 1024, 256);
  let seed = 7;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (let i = 0; i < 260; i++) {
    const y = rand() * 256;
    g.strokeStyle = rand() > 0.5 ? `rgba(94,62,34,${0.05 + rand() * 0.14})` : `rgba(226,190,146,${0.05 + rand() * 0.12})`;
    g.lineWidth = 0.6 + rand() * 2.2;
    g.beginPath();
    g.moveTo(0, y);
    g.bezierCurveTo(340, y + (rand() - 0.5) * 22, 680, y + (rand() - 0.5) * 22, 1024, y + (rand() - 0.5) * 12);
    g.stroke();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}

export function createRoom({ canvas, count, paint, onTap, still }: Options): Room {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, powerPreference: "high-performance" });
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.15;
  const camera = new THREE.PerspectiveCamera(48, 1, 0.05, 40);

  let scene = new THREE.Scene();
  let monitors: Monitor[] = [];
  let tall: boolean | null = null;
  let on = -1;
  let covered = 0;
  let yaw = 0;
  let pitch = 0;
  let from: Pose = { at: vec(0, 2, 8), to: vec(0, 2, 0) };
  let goal: Pose = from;
  const looking = vec(0, 2, 0);
  let began = 0;
  let lasts = 0;
  let until = 0;
  let frame = 0;
  let ratio = Math.min(window.devicePixelRatio || 1, 2);
  let gone = false;

  // ---- Drawing, only while something moves ----

  let previous = 0;
  const gaps: number[] = [];
  function draw(now: number) {
    frame = 0;
    if (gone) return;
    const u = lasts ? Math.min(1, (now - began) / lasts) : 1;
    const e = u * u * (3 - 2 * u);
    camera.position.lerpVectors(from.at, goal.at, e);
    looking.lerpVectors(from.to, goal.to, e);
    if (on < 0) {
      camera.position.x += yaw * 2.2;
      camera.position.y += pitch;
    }
    camera.lookAt(looking);
    renderer.render(scene, camera);
    // Slow frames while walking: fewer pixels from here on
    if (previous && u < 1) gaps.push(now - previous);
    previous = u < 1 ? now : 0;
    if (gaps.length >= 14) {
      gaps.sort((a, b) => a - b);
      const typical = gaps[7];
      gaps.length = 0;
      if (typical > 42 && ratio > 1) {
        ratio = Math.max(1, ratio * 0.7);
        renderer.setPixelRatio(ratio);
      }
    }
    if (u < 1 || now < until) frame = requestAnimationFrame(draw);
  }
  function kick(ms = 0) {
    until = Math.max(until, performance.now() + ms);
    if (!frame && !gone) frame = requestAnimationFrame(draw);
  }

  // ---- Where the camera stands ----

  function pose(i: number): Pose {
    const half = Math.tan((camera.fov * Math.PI) / 360);
    const a = camera.aspect;
    if (i < 0) {
      if (!tall) return { at: vec(1.1, 2.45, Math.max(5.6, 3.7 / (half * a) + 0.3)), to: vec(0.05, 1.85, 0) };
      // The whole wall, with what's left of the height given to the desk
      const d = Math.max(1.66 / (half * a), 2.68 / half);
      const y = 5.36 - d * half;
      return { at: vec(1.25, y + 0.3, d), to: vec(0.03, y, 0) };
    }
    // Square on, filling what the caption leaves free
    const m = monitors[i];
    const height = canvas.clientHeight || 1;
    const free = Math.max(0.35, 1 - covered / height);
    const d = Math.max(m.h / (2 * half * free * 0.95), m.w / (2 * half * a * 0.97));
    const centre = m.group.position.clone();
    centre.y -= (1 - free) * half * d;
    const out = vec(0, 0, 1).applyQuaternion(m.group.quaternion);
    return { at: centre.clone().addScaledVector(out, d), to: centre };
  }

  function move(ms: number) {
    from = { at: camera.position.clone(), to: looking.clone() };
    if (on >= 0) yaw = pitch = 0;
    goal = pose(on);
    began = performance.now();
    lasts = still ? 0 : ms;
    previous = 0;
    kick(ms ? 60 : 0);
  }

  function repaint(i: number) {
    const m = monitors[i];
    if (!m) return;
    paint(i, m.canvas);
    m.texture.needsUpdate = true;
    kick();
  }

  // ---- The room ----

  function clear() {
    scene.traverse((o) => {
      const mesh = o as THREE.Mesh;
      mesh.geometry?.dispose();
      const materials = mesh.material ? (Array.isArray(mesh.material) ? mesh.material : [mesh.material]) : [];
      for (const m of materials as THREE.MeshStandardMaterial[]) {
        m.map?.dispose();
        m.dispose();
      }
      (o as THREE.InstancedMesh).isInstancedMesh && (o as THREE.InstancedMesh).dispose();
      (o as THREE.SpotLight).isSpotLight && (o as THREE.SpotLight).dispose();
    });
    scene.environment?.dispose();
    scene = new THREE.Scene();
    monitors = [];
  }

  function build() {
    clear();
    const T = !!tall;
    const ceiling = T ? 6.1 : 4.35;
    scene.background = new THREE.Color("#0c0e10");

    // Something for the metal and the glass to reflect
    const pmrem = new THREE.PMREMGenerator(renderer);
    const around = new THREE.Scene();
    around.background = new THREE.Color("#1c2126");
    for (const [x, y, z, w, h, c] of [
      [0, 4, 0, 5, 0.2, "#fff3df"],
      [0, 1, -4, 6, 2.4, "#5b86b5"],
      [-4, 1, 2, 0.2, 2, "#8c6f50"],
    ] as const) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, 1.6), new THREE.MeshBasicMaterial({ color: c }));
      m.position.set(x, y, z);
      around.add(m);
    }
    scene.environment = pmrem.fromScene(around, 0.039).texture;
    around.traverse((o) => {
      (o as THREE.Mesh).geometry?.dispose();
      ((o as THREE.Mesh).material as THREE.Material | undefined)?.dispose();
    });
    pmrem.dispose();

    const add = (g: THREE.BufferGeometry, m: THREE.Material, x: number, y: number, z: number, casts = true) => {
      const o = new THREE.Mesh(g, m);
      o.position.set(x, y, z);
      o.castShadow = casts;
      o.receiveShadow = true;
      scene.add(o);
      return o;
    };

    // Floor, back wall, ceiling, sides
    add(new THREE.PlaneGeometry(16, 16), standard("#33383c", 0.85), 0, 0, 4, false).rotation.x = -Math.PI / 2;
    add(new THREE.PlaneGeometry(16, ceiling), standard("#3a2d24", 0.9), 0, ceiling / 2, -0.42, false);
    add(new THREE.PlaneGeometry(16, 16), standard("#4a5056", 0.95), 0, ceiling, 4, false).rotation.x = Math.PI / 2;
    for (const s of [-1, 1]) {
      add(new THREE.PlaneGeometry(14, ceiling), standard("#3a4046", 0.95), s * (T ? 3.4 : 5.4), ceiling / 2, 6, false).rotation.y = (-s * Math.PI) / 2;
      const strip = new THREE.MeshBasicMaterial({ color: "#ffe9c9" });
      add(slab(0.07, 2.6, 0.04, 0.03), strip, s * (T ? 2.2 : 3.1), ceiling - 0.03, 1.5, false).rotation.x = Math.PI / 2;
    }

    // Timber slats, no two quite the same shade
    const n = 112;
    const spot = new THREE.Object3D();
    const shade = new THREE.Color();
    const slats = new THREE.InstancedMesh(new THREE.BoxGeometry(0.075, ceiling, 0.07), standard("#fff", 0.62), n);
    for (let i = 0; i < n; i++) {
      spot.position.set(-6.7 + i * 0.12, ceiling / 2, -0.36);
      spot.rotation.set(0, 0, 0);
      spot.updateMatrix();
      slats.setMatrixAt(i, spot.matrix);
      slats.setColorAt(i, shade.set("#7d5a3c").offsetHSL(0, 0, (((i * 37) % 11) / 11 - 0.5) * 0.07));
    }
    slats.receiveShadow = true;
    scene.add(slats);

    // The monitors: one big, two pairs of small
    const bezel = standard("#17191b", 0.38, 0.35);
    for (let i = 0; i < count; i++) {
      const big = i === 0;
      const w = big ? (T ? 2.62 : 3.3) : T ? 1.27 : 1.52;
      const h = big ? (T ? 2.2 : (3.3 * 9) / 16) : T ? 0.92 : (1.52 * 9) / 16;
      const side = i % 2 ? -1 : 1;
      const group = new THREE.Group();
      if (T) group.position.set(big ? 0 : side * 0.675, big ? 3.03 : i < 3 ? 4.65 : 1.41, 0);
      else if (big) group.position.set(0, 2.38, 0);
      else {
        const s = i < 3 ? -1 : 1;
        group.position.set(s * 2.5, i % 2 ? 2.84 : 1.92, 0.3);
        group.rotation.y = -s * 0.38;
      }
      const c = document.createElement("canvas");
      c.width = big ? (T ? 1040 : 1280) : 1024;
      c.height = Math.round((c.width * h) / w);
      const texture = new THREE.CanvasTexture(c);
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = renderer.capabilities.getMaxAnisotropy();
      const back = new THREE.Mesh(slab(w + 0.05, h + 0.05, 0.06, 0.03), bezel);
      back.position.z = -0.09;
      back.castShadow = true;
      const face = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: texture, toneMapped: false }));
      face.position.z = 0.004;
      face.userData.i = i;
      const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.35, 12), bezel);
      arm.rotation.x = Math.PI / 2;
      arm.position.z = -0.24;
      group.add(back, face, arm);
      scene.add(group);
      monitors.push({ group, face, canvas: c, texture, w, h });
      paint(i, c);
    }

    // The desk
    const dw = T ? 3.1 : 5.6;
    const dz = T ? 1.75 : 1.5;
    const dy = T ? 0.52 : 0.98;
    const timber = standard("#fff", 0.5);
    timber.map = grain();
    timber.map.repeat.set(0.32, 1.05);
    add(slab(dw, 0.95, 0.05, 0.1, 0.015), timber, 0, dy, dz).rotation.x = -Math.PI / 2;
    for (const s of [-1, 1]) add(slab(0.8, dy - 0.03, 0.05, 0.02), standard("#2a2d30", 0.5, 0.3), s * (dw / 2 - 0.35), dy / 2, dz).rotation.y = Math.PI / 2;
    add(new THREE.BoxGeometry(dw - 0.7, dy * 0.7, 0.03), standard("#2a2d30", 0.6), 0, dy * 0.6, dz - 0.3);

    // Each operator's place: a replay panel with a jog wheel, and a chair
    const top = dy + 0.066;
    const casing = standard("#202326", 0.45, 0.2);
    const leather = standard("#22262a", 0.7);
    const steel = standard("#9aa0a5", 0.3, 0.9);
    for (const s of [-1, 1]) {
      const cx = s * (T ? 0.72 : 1.25);
      add(slab(0.95, 0.4, 0.045, 0.03, 0.008), casing, cx, top + 0.03, dz - 0.05).rotation.x = -Math.PI / 2 + 0.12;
      const keys = 36;
      const caps = new THREE.InstancedMesh(new THREE.BoxGeometry(0.052, 0.022, 0.052), standard("#fff", 0.5), keys);
      for (let i = 0; i < keys; i++) {
        const px = (i % 9) * 0.07 - 0.4;
        const pz = Math.floor(i / 9) * 0.075 - 0.1;
        spot.position.set(cx + px, top + 0.098 - pz * 0.12, dz - 0.05 + pz);
        spot.rotation.set(0.12, 0, 0);
        spot.updateMatrix();
        caps.setMatrixAt(i, spot.matrix);
        caps.setColorAt(i, shade.set(i % 13 === 4 ? "#d8322b" : i % 11 === 7 ? "#e8b93c" : i % 7 === 3 ? "#3f8f5a" : "#c9cdd0"));
      }
      caps.castShadow = true;
      scene.add(caps);
      add(lathe([[0, 0.05], [0.045, 0.05], [0.052, 0.042], [0.075, 0.04], [0.085, 0.03], [0.085, 0]], 28), standard("#b9bec2", 0.28, 0.9), cx + 0.33, top + 0.085, dz - 0.04).rotation.x = 0.12;

      const chair = new THREE.Group();
      const backrest = new THREE.Mesh(slab(0.5, 0.66, 0.07, 0.14, 0.03), leather);
      backrest.position.set(0, 1.02, 0.02);
      backrest.rotation.x = -0.12;
      const seat = new THREE.Mesh(slab(0.52, 0.5, 0.08, 0.12, 0.03), leather);
      seat.rotation.x = -Math.PI / 2;
      seat.position.set(0, 0.5, -0.25);
      const post = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.5, 12), steel);
      post.position.set(0, 0.25, -0.25);
      chair.add(backrest, seat, post);
      for (let i = 0; i < 5; i++) {
        const foot = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.03, 0.05), leather);
        foot.position.set(Math.cos(i * 1.257) * 0.15, 0.05, -0.25 + Math.sin(i * 1.257) * 0.15);
        foot.rotation.y = -i * 1.257;
        chair.add(foot);
      }
      chair.traverse((o) => (o.castShadow = true));
      chair.position.set(cx * (T ? 0.95 : 1), T ? -0.36 : 0, dz + 1.05);
      chair.rotation.y = s * -0.22;
      scene.add(chair);
    }

    // A mug and the team sheet
    const china = standard("#e9e6df", 0.35);
    china.side = THREE.DoubleSide;
    add(lathe([[0, 0], [0.04, 0], [0.043, 0.008], [0.043, 0.095], [0.039, 0.095], [0.038, 0.012], [0, 0.012]], 28), china, 0, top, dz + 0.12);
    add(new THREE.TorusGeometry(0.026, 0.007, 10, 20), china, 0.052, top + 0.05, dz + 0.12);
    add(new THREE.PlaneGeometry(0.21, 0.29), standard("#f1efe9", 0.9), T ? -0.1 : -0.3, top + 0.004, dz + 0.18, false).rotation.set(-Math.PI / 2, 0, 0.2);

    // One lamp over the desk that casts shadows, small ones washing the wall
    scene.add(new THREE.HemisphereLight("#e6ecf1", "#6b5644", 1.25));
    const lamp = new THREE.SpotLight("#ffe6c4", 38, 12, 0.75, 0.7, 1.6);
    lamp.position.set(0.8, ceiling - 0.15, 3.3);
    lamp.target.position.set(0, 0.9, 1);
    lamp.castShadow = true;
    lamp.shadow.mapSize.set(1024, 1024);
    lamp.shadow.bias = -0.0006;
    lamp.shadow.normalBias = 0.02;
    scene.add(lamp, lamp.target);
    for (const x of T ? [-1.9, 0, 1.9] : [-3.6, -1.2, 1.2, 3.6]) {
      const wash = new THREE.SpotLight("#ffd9a8", 26, 7, 0.62, 0.9, 1.5);
      wash.position.set(x, ceiling - 0.1, 1.15);
      wash.target.position.set(x, T ? 2.2 : 1.3, -0.4);
      scene.add(wash, wash.target);
      add(new THREE.CylinderGeometry(0.07, 0.07, 0.05, 20), new THREE.MeshBasicMaterial({ color: "#fff1d8" }), x, ceiling - 0.03, 1.15, false);
    }
    // What the big screen throws on the desk
    const spill = new THREE.PointLight("#a9d0b0", 3.2, 5, 1.8);
    spill.position.set(0, T ? 1.5 : 1.7, 1);
    scene.add(spill);
    renderer.shadowMap.needsUpdate = true;
  }

  function resize() {
    const w = canvas.clientWidth;
    const h = canvas.clientHeight;
    if (!w || !h || gone) return;
    renderer.setPixelRatio(ratio);
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
    const upright = w < h * 0.9;
    if (upright !== tall) {
      tall = upright;
      build();
    }
    goal = from = pose(on);
    lasts = 0;
    kick();
  }

  // ---- Fingers and mice ----
  // Sideways looks about; up and down is left to the page's own scrolling.

  let held: { x: number; y: number; yaw: number; pitch: number; moved: boolean } | null = null;
  const down = (e: PointerEvent) => {
    held = { x: e.clientX, y: e.clientY, yaw, pitch, moved: false };
    if (e.pointerType === "mouse") canvas.setPointerCapture(e.pointerId);
  };
  const drag = (e: PointerEvent) => {
    if (!held) return;
    const dx = e.clientX - held.x;
    const dy = e.clientY - held.y;
    if (Math.hypot(dx, dy) > 8) held.moved = true;
    if (!held.moved || on >= 0) return;
    yaw = Math.max(-0.6, Math.min(0.6, held.yaw - dx / 400));
    if (e.pointerType === "mouse") pitch = Math.max(-0.5, Math.min(0.5, held.pitch + dy / 400));
    kick();
  };
  const cancel = () => (held = null);
  const up = (e: PointerEvent) => {
    const tap = held && !held.moved;
    held = null;
    if (!tap) return;
    const r = canvas.getBoundingClientRect();
    const ray = new THREE.Raycaster();
    ray.setFromCamera(
      new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2),
      camera
    );
    const hit = ray.intersectObjects(monitors.map((m) => m.face))[0];
    if (!hit?.uv) return onTap(-1, 0, 0);
    const i = hit.object.userData.i as number;
    onTap(i, hit.uv.x * monitors[i].canvas.width, (1 - hit.uv.y) * monitors[i].canvas.height);
  };
  const lost = (e: Event) => e.preventDefault();
  const restored = () => {
    tall = null;
    resize();
  };
  canvas.addEventListener("pointerdown", down);
  canvas.addEventListener("pointermove", drag);
  canvas.addEventListener("pointercancel", cancel);
  canvas.addEventListener("pointerup", up);
  canvas.addEventListener("webglcontextlost", lost);
  canvas.addEventListener("webglcontextrestored", restored);

  resize();

  return {
    go(i) {
      on = i;
      move(900);
    },
    repaint,
    inset(px) {
      if (Math.abs(px - covered) < 2) return;
      covered = px;
      if (on >= 0) move(lasts && performance.now() < began + lasts ? 900 : 250);
    },
    resize,
    dispose() {
      gone = true;
      cancelAnimationFrame(frame);
      canvas.removeEventListener("pointerdown", down);
      canvas.removeEventListener("pointermove", drag);
      canvas.removeEventListener("pointercancel", cancel);
      canvas.removeEventListener("pointerup", up);
      canvas.removeEventListener("webglcontextlost", lost);
      canvas.removeEventListener("webglcontextrestored", restored);
      clear();
      renderer.dispose();
    },
  };
}
