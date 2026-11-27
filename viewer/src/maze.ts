// Endless room ("maze", 2026-11-27): ONE block cut out of a reconstructed room (tools/maze_cell.py), repeated for ever with
// every second copy mirrored, so each block edge is a mirror plane and the picture is continuous across it.
//   /maze.html?world=maze1[&reach=M][&mood=0][&tint=0][&flip=0][&torch=0|1][&nocollide=1][&pr=N]
// THIS IS AN ALTERED VIEW OF A RECORDING and the readout says so: the walls at the block's edges are cut away, the copies and
// their mirror images were never filmed, and the darkness, the per-copy tint and the torch are made by this page.
//
// How a mirrored copy is drawn. The library has no mirrored transform (rotation + one scale only), and it works out a splat's
// view-dependent colour from the eye's position in the mesh's own frame before any modifier runs. So a mirrored copy's mesh is
// placed where its UNMIRRORED content would be seen, from this eye, exactly as the mirror image should be seen (translation
// 2*eye - (i+1)*L along the mirrored axis), and a per-splat modifier then reflects centre and orientation about the plane
// through the eye. The colour the library computed is then the right one for the mirrored view. Known answer: tools/shot_maze.mjs `mirror`.
import * as THREE from "three";
import { SparkRenderer, SplatMesh, dyno } from "@sparkjsdev/spark";

const WALK_M_S = 1.4, FAST = 2.5, FOV = 60, FAR = 200;
const hud = document.getElementById("hud")!;
const D: Record<string, any> = { ready: false, error: null, fps: 0 };
(window as any).__maze = D;

const mod2 = (i: number) => ((i % 2) + 2) % 2;
const hash = (i: number, j: number, k: number) => { let h = (Math.imul(i, 374761393) + Math.imul(j, 668265263) + Math.imul(k, 2147483647)) | 0; h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };

async function main() {
  const q = new URLSearchParams(location.search);
  const world = await (await fetch(`/worlds/${q.get("world") || "maze1"}/maze.json`)).json();
  if (world.kind !== "maze-world") throw new Error("not a maze world file");
  const dir = `/worlds/${world.name}/`;
  const [Lx, Lz]: number[] = world.size_m, EYE: number = world.eye_m, R: number = world.body_radius_m;
  const mood = q.get("mood") !== "0", tintOn = q.get("tint") !== "0", flipOn = q.get("flip") !== "0", collideOn = q.get("nocollide") !== "1";
  const reachAsked = Number(q.get("reach") || 14);                      // metres drawn in every direction before the dark closes
  // More than about 20 million splats in one frame draws NOTHING here (measured: 20.65 M draws, 23.4 M is a black picture,
  // runs/door/maze_check/checks_bench.json), so the reach is cut until the copies fit, and the readout says so.
  const MAX_DRAWN = 20e6;
  let reach = reachAsked, rx = 1, rz = 1, nx = 3, nz = 3, fogD = 1;
  const fit = (splats: number) => { for (reach = reachAsked; ; reach -= 0.5) { rx = Math.max(1, Math.ceil(reach / Lx)); rz = Math.max(1, Math.ceil(reach / Lz)); nx = 2 * rx + 1; nz = 2 * rz + 1;
    if (nx * nz * splats <= MAX_DRAWN || reach <= 1) break; } fogD = Math.min(rx * Lx, rz * Lz); };   // nothing is drawn beyond fogD, so the light must be gone by there

  const renderer = new THREE.WebGLRenderer({ antialias: false });
  renderer.setPixelRatio(Number(q.get("pr") || Math.min(devicePixelRatio || 1, 2)));
  renderer.setSize(innerWidth, innerHeight);
  renderer.setClearColor(0x000000, 1);
  document.body.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, innerWidth / innerHeight, 0.02, FAR);
  camera.rotation.order = "YXZ";
  scene.add(camera);
  const spark = new SparkRenderer({ renderer, preBlurAmount: 0.3, blurAmount: 0.0, accumExtSplats: true, sortRadial: false });
  scene.add(spark);

  // ---- the per-splat rule: mirror about the eye plane (see the header), then the light ----
  const eyeU = dyno.dynoVec3(new THREE.Vector3(), "mzEye"), fwdU = dyno.dynoVec3(new THREE.Vector3(0, 0, -1), "mzFwd");
  const lightU = dyno.dynoVec4(new THREE.Vector4(mood ? 1 : 0, fogD, 0, 0), "mzLight");   // x mood on, y fog distance, z torch on, w unused
  const makeModifier = (flipU: any, tintU: any) => dyno.dynoBlock({ gsplat: dyno.Gsplat }, { gsplat: dyno.Gsplat }, ({ gsplat }) => {
    const d = new dyno.Dyno({
      inTypes: { gsplat: dyno.Gsplat, eye: "vec3", fwd: "vec3", light: "vec4", flip: "vec2", tint: "vec4" },
      outTypes: { gsplat: dyno.Gsplat },
      statements: ({ inputs, outputs }: any) => dyno.unindentLines(`
        ${outputs.gsplat} = ${inputs.gsplat};
        vec3 c = ${inputs.gsplat}.center;
        vec4 qq = ${inputs.gsplat}.quaternion;
        vec2 s = 1.0 - 2.0 * ${inputs.flip};
        if (${inputs.flip}.x > 0.5) c.x = 2.0 * ${inputs.eye}.x - c.x;
        if (${inputs.flip}.y > 0.5) c.z = 2.0 * ${inputs.eye}.z - c.z;
        ${outputs.gsplat}.center = c;
        ${outputs.gsplat}.quaternion = vec4(qq.x * s.y, qq.y * s.x * s.y, qq.z * s.x, qq.w);
        if (${inputs.light}.x > 0.5) {
          vec3 col = ${inputs.gsplat}.rgba.rgb;
          vec3 to = c - ${inputs.eye};
          float dist = length(to);
          float fade = clamp(1.0 - dist / ${inputs.light}.y, 0.0, 1.0);
          float lum = dot(col, vec3(0.299, 0.587, 0.114));
          col = mix(vec3(lum), col, 0.45) * ${inputs.tint}.rgb;
          float amb = 0.6 * ${inputs.tint}.a * fade * sqrt(fade);
          float cone = smoothstep(0.80, 0.95, dot(to / max(dist, 1e-4), ${inputs.fwd}));
          float torch = ${inputs.light}.z * cone * 2.0 / (1.0 + 0.10 * dist * dist) * fade;
          ${outputs.gsplat}.rgba.rgb = col * (amb + torch);
        }
      `),
    });
    return { gsplat: d.apply({ gsplat, eye: eyeU, fwd: fwdU, light: lightU, flip: flipU, tint: tintU }).gsplat };
  });

  // ---- one block, drawn (2 rx + 1) x (2 rz + 1) times: every copy shares the first one's splat data ----
  const C = new THREE.Matrix4().set(...(world.matrix.flat() as Parameters<THREE.Matrix4["set"]>)), Cinv = C.clone().invert();
  const cPos = new THREE.Vector3(), cQuat = new THREE.Quaternion(), cScale = new THREE.Vector3(); C.decompose(cPos, cQuat, cScale);
  type Slot = { mesh: SplatMesh; flipU: any; tintU: any; i: number; j: number };
  const slots: Slot[] = [];
  const t0 = performance.now();
  const first = new SplatMesh({ url: dir + world.ply, extSplats: true, onProgress: (ev: ProgressEvent) => { if (ev.total) hud.textContent = `loading the block ${(100 * ev.loaded / ev.total).toFixed(0)}%`; } });
  await first.initialized;
  D.loadMs = performance.now() - t0;
  fit(first.numSplats); lightU.value.y = fogD;
  for (let a = 0; a < nx * nz; a++) {
    const mesh = a === 0 ? first : new SplatMesh({ extSplats: (first as any).extSplats });
    const flipU = dyno.dynoVec2(new THREE.Vector2(), `mzFlip${a}`), tintU = dyno.dynoVec4(new THREE.Vector4(1, 1, 1, 1), `mzTint${a}`);
    mesh.quaternion.copy(cQuat); mesh.scale.copy(cScale);
    mesh.worldModifier = makeModifier(flipU, tintU); mesh.updateGenerator();
    scene.add(mesh);
    slots.push({ mesh, flipU, tintU, i: 0, j: 0 });
  }
  /** The fixed look of copy (i, j): brightness in a, a tint in rgb. The home copy is plain; most are dim; a few are lit a sick yellow or a cold blue. */
  const lookOf = (i: number, j: number): [number, number, number, number] => {
    if (!tintOn || (i === 0 && j === 0)) return [0.9, 0.95, 0.85, 1];
    const h = hash(i, j, 1), k = hash(i, j, 2);
    if (k < 0.10) return [1.0, 0.92, 0.55, 1.7];
    if (k < 0.17) return [0.55, 0.75, 1.0, 1.2];
    if (k < 0.24) return [1.0, 0.45, 0.4, 0.8];
    return [0.9, 0.95, 0.85, 0.3 + 0.7 * h];
  };

  // ---- the player: an unbounded position in metres; (floor(x / Lx), floor(z / Lz)) is the copy they stand in ----
  const pos = new THREE.Vector3(world.start[0], EYE, world.start[1]);
  let yaw = Number(q.get("yaw") ?? world.start_yaw ?? 0), pitch = 0, torch = q.get("torch") === "1";
  let simClock = 0, collideClock = -1e9, walked = 0, cellChanges = 0;
  const cellOf = (p: THREE.Vector3) => [Math.floor(p.x / Lx), Math.floor(p.z / Lz)];
  /** Fold a position into the one block: mirrored copies read the block backwards. Returns the local point and the two signs. */
  const fold = (p: THREE.Vector3) => {
    const [i, j] = cellOf(p), fi = flipOn ? mod2(i) : 0, fj = flipOn ? mod2(j) : 0;
    let u = p.x - i * Lx, w = p.z - j * Lz; if (fi) u = Lx - u; if (fj) w = Lz - w;
    return { u, w, sx: fi ? -1 : 1, sz: fj ? -1 : 1, i, j };
  };

  // ---- collision: the room's own occupancy grid (cells outside the block cleared), read in the block through the fold ----
  const grid = new Uint8Array(await (await fetch(dir + world.collision.file)).arrayBuffer());
  const col = world.collision, [gx, gy, gz]: number[] = col.shape, cell: number = col.cell, org: number[] = col.origin;
  const up = new THREE.Vector3(...(world.floor.normal as [number, number, number])).normalize();
  const solid = (ix: number, iy: number, iz: number) => { if (ix < 0 || iy < 0 || iz < 0 || ix >= gx || iy >= gy || iz >= gz) return false; const i = (ix * gy + iy) * gz + iz; return ((grid[i >> 3] >> (i & 7)) & 1) === 1; };
  const tmp = new THREE.Vector3(), cp = new THREE.Vector3(), v = new THREE.Vector3(), pb = new THREE.Vector3(), pl = new THREE.Vector3();
  /** Push the walker out of solid cells: a column of spheres from step height to the eye (as door.ts / main.ts), in the folded block. */
  const pushOut = (p: THREE.Vector3): boolean => {
    const f = fold(p);
    const s = world.metres_per_unit, Rb = R / s, eye = world.eye_height_units, fo = world.floor.offset;
    pb.set(f.u, EYE, f.w).applyMatrix4(Cinv);
    let hit = false;
    for (let it = 0; it < 4; it++) {
      let moved = false;
      for (let h = world.step_frac * eye + Rb; ; h += 0.6 * Rb) {
        const hh = Math.min(h, eye);
        tmp.copy(pb).addScaledVector(up, fo + hh - pb.dot(up));
        const i0 = Math.floor((tmp.x - Rb - org[0]) / cell), i1 = Math.floor((tmp.x + Rb - org[0]) / cell);
        const j0 = Math.floor((tmp.y - Rb - org[1]) / cell), j1 = Math.floor((tmp.y + Rb - org[1]) / cell);
        const k0 = Math.floor((tmp.z - Rb - org[2]) / cell), k1 = Math.floor((tmp.z + Rb - org[2]) / cell);
        for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) for (let l = k0; l <= k1; l++) {
          if (!solid(i, j, l)) continue;
          cp.set(Math.min(Math.max(tmp.x, org[0] + i * cell), org[0] + (i + 1) * cell), Math.min(Math.max(tmp.y, org[1] + j * cell), org[1] + (j + 1) * cell), Math.min(Math.max(tmp.z, org[2] + l * cell), org[2] + (l + 1) * cell));
          v.copy(tmp).sub(cp); const dy = v.dot(up); v.addScaledVector(up, -dy);
          const hl = v.length(), hr2 = Rb * Rb - dy * dy; if (hr2 <= 0) continue;
          const hr = Math.sqrt(hr2); if (hl >= hr) continue;
          if (hl < 1e-6) { v.set(org[0] + (i + .5) * cell, org[1] + (j + .5) * cell, org[2] + (l + .5) * cell).sub(tmp); v.addScaledVector(up, -v.dot(up)); if (v.lengthSq() < 1e-12) continue; v.normalize().multiplyScalar(-1); pb.addScaledVector(v, hr); }
          else pb.addScaledVector(v, (hr - hl) / hl);
          moved = true; hit = true;
        }
        if (hh >= eye) break;
      }
      if (!moved) break;
    }
    if (hit) { pl.copy(pb).applyMatrix4(C); p.x += (pl.x - f.u) * f.sx; p.z += (pl.z - f.w) * f.sz; }
    return hit;
  };
  const solidAt = (p: THREE.Vector3) => { const f = fold(p); pb.set(f.u, EYE, f.w).applyMatrix4(Cinv); return solid(Math.floor((pb.x - org[0]) / cell), Math.floor((pb.y - org[1]) / cell), Math.floor((pb.z - org[2]) / cell)); };

  const stepMove = (d: THREE.Vector3) => {
    const c0 = cellOf(pos); pos.add(d); walked += d.length();
    if (collideOn && pushOut(pos)) collideClock = simClock;
    const c1 = cellOf(pos); if (c0[0] !== c1[0] || c0[1] !== c1[1]) cellChanges++;
    pos.y = EYE;
  };
  const walk = (delta: THREE.Vector3) => { const n = Math.max(1, Math.ceil(delta.length() / (0.25 * R))); const d = delta.clone().divideScalar(n); for (let i = 0; i < n; i++) stepMove(d); };

  const keys = new Set<string>();
  addEventListener("keydown", (e) => { keys.add(e.code); if (e.code === "KeyF") torch = !torch; });
  addEventListener("keyup", (e) => keys.delete(e.code));
  let drag = false;
  renderer.domElement.addEventListener("pointerdown", () => (drag = true));
  addEventListener("pointerup", () => (drag = false));
  addEventListener("pointermove", (e) => { if (!drag) return; yaw -= e.movementX * 0.004; pitch = THREE.MathUtils.clamp(pitch - e.movementY * 0.004, -1.5, 1.5); });
  addEventListener("resize", () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });

  const mv = new THREE.Vector3();
  const update = (dt: number, held: Set<string>) => {
    simClock += dt;
    const f = (held.has("KeyW") || held.has("ArrowUp") ? 1 : 0) - (held.has("KeyS") || held.has("ArrowDown") ? 1 : 0);
    const r = (held.has("KeyD") || held.has("ArrowRight") ? 1 : 0) - (held.has("KeyA") || held.has("ArrowLeft") ? 1 : 0);
    if (f || r) { mv.set(-Math.sin(yaw) * f + Math.cos(yaw) * r, 0, -Math.cos(yaw) * f - Math.sin(yaw) * r).normalize(); walk(mv.multiplyScalar(WALK_M_S * (held.has("ShiftLeft") ? FAST : 1) * dt)); }
  };

  // ---- drawing: slot (a, b) shows the one copy (i, j) of the window round the player with i = a, j = b modulo the window size,
  // so when the player steps into the next copy only the far row that fell out of the window (in the dark) is moved ----
  const buf = new THREE.Vector2();
  const draw = () => {
    camera.position.copy(pos); camera.rotation.set(pitch, yaw, 0); camera.updateMatrixWorld(true);
    eyeU.value.copy(pos); camera.getWorldDirection(fwdU.value); lightU.value.z = torch ? 1 : 0;
    spark.preBlurAmount = 0.3 * (0.5 * renderer.getDrawingBufferSize(buf).y / Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2) / world.focal_train_px) ** 2;
    const [ci, cj] = cellOf(pos);
    for (let a = 0; a < nx; a++) for (let b = 0; b < nz; b++) {
      const s = slots[a * nz + b];
      const i = ci - rx + ((((a - (ci - rx)) % nx) + nx) % nx), j = cj - rz + ((((b - (cj - rz)) % nz) + nz) % nz);
      const fi = flipOn ? mod2(i) : 0, fj = flipOn ? mod2(j) : 0;
      if (s.i !== i || s.j !== j || !s.mesh.userData.set) { s.i = i; s.j = j; s.flipU.value.set(fi, fj); s.tintU.value.set(...lookOf(i, j)); s.mesh.userData.set = true; }
      s.mesh.position.set(cPos.x + (fi ? 2 * pos.x - (i + 1) * Lx : i * Lx), cPos.y, cPos.z + (fj ? 2 * pos.z - (j + 1) * Lz : j * Lz));
      s.mesh.updateVersion();
    }
    renderer.render(scene, camera);
  };
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const readAll = (px: Uint8Array, w: number, h: number) => {   // canvas read with the library's pixel-pack buffer unbound for it (see main.ts)
    const pk = gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING) as WebGLBuffer | null; if (pk) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); const err = gl.getError(); if (pk) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pk); return err;
  };
  let afterDraw: (() => void) | null = null;

  const state = () => { const f = fold(pos); return { pos: pos.toArray(), yaw, pitch, cell: [f.i, f.j], local: [f.u, f.w], mirrored: [f.sx < 0, f.sz < 0], torch, mood, tintOn, flipOn,
    collided: simClock - collideClock < 0.5, insideSolid: solidAt(pos), walked, cellChanges, fps: D.fps, copies: nx * nz, window: [nx, nz], splatsPerCopy: first.numSplats, splatsDrawn: first.numSplats * nx * nz, fogD, reach, reachAsked, size: [Lx, Lz] }; };
  D.api = {
    state, world,
    sim: (heldKeys: string[], seconds: number, dt = 1 / 60) => {
      const held = new Set(heldKeys), n = Math.round(seconds / dt); let hit = false, inSolid = 0; const track: number[][] = [], c0 = cellChanges;
      for (let i = 0; i < n; i++) { update(dt, held); hit ||= simClock - collideClock < dt * 1.5; if (solidAt(pos)) inSolid++; if (i % 6 === 0) track.push([pos.x, pos.z]); }
      return { track, collidedEver: hit, stepsInsideSolid: inSolid, cellChanges: cellChanges - c0, final: state() };
    },
    place: (x: number, z: number, yaw_: number, pitch_ = 0) => { pos.set(x, EYE, z); yaw = yaw_; pitch = pitch_; },
    look: (yaw_: number, pitch_ = 0) => { yaw = yaw_; pitch = pitch_; },
    torch: (on: boolean) => { torch = on; },
    hud: (on: boolean) => { hud.style.display = on ? "block" : "none"; },
    pause: (b: boolean) => { D.paused = b; },
    drawNow: () => draw(),
    /** Resolves when the drawn picture has not changed for quietMs (as door.ts waitStable). */
    waitStable: (quietMs = 500, maxMs = 15000) => new Promise((resolve) => {
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w * h * 4);
      const t0 = performance.now(); let lastHash = -1, lastChange = 0, frames = 0, changes = 0, errs = 0;
      afterDraw = () => {
        if (readAll(px, w, h)) errs++;
        let hsh = 0; for (let y = 3; y < h; y += 7) for (let x = 3; x < w; x += 7) { const i = (y * w + x) * 4; hsh = (Math.imul(hsh, 31) + px[i] * 65536 + px[i + 1] * 256 + px[i + 2]) | 0; }
        const now = performance.now() - t0; frames++;
        if (hsh !== lastHash) { if (lastHash !== -1 || frames === 1) { lastChange = now; changes++; } lastHash = hsh; }
        if (now - lastChange >= quietMs || now >= maxMs) { afterDraw = null; resolve({ ms: lastChange, frames, changes, readErrors: errs, timedOut: now >= maxMs && now - lastChange < quietMs }); }
      };
    }),
    /** Mean brightness (0..255) of the drawn picture and the share of pixels that are pure black. */
    brightness: () => { draw(); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w * h * 4); const err = readAll(px, w, h);
      let s = 0, nb = 0; for (let i = 0; i < px.length; i += 4) { const m = px[i] + px[i + 1] + px[i + 2]; s += m; if (m === 0) nb++; } const n = px.length / 4; return { mean: s / (3 * n), black: nb / n, readError: err }; },
    /** n draws in a tight loop, turning 0.2 degrees per frame, each closed by a 1-pixel read. ms per frame. */
    bench: (n: number) => { const px = new Uint8Array(4), y0 = yaw; let errs = 0; const t = performance.now();
      for (let i = 0; i < n; i++) { yaw = y0 + i * 0.0035; draw(); if (readAll(px, 1, 1)) errs++; } yaw = y0; draw(); return { ms: (performance.now() - t) / n, errs, n }; },
    /** Known answer for the fold: of up to n solid cells of the block, how many read solid when the eye is put at the cell's
     *  centre in copy (i, j). Must be all of them in every copy, mirrored or not. */
    solidProbe: (i: number, j: number, n = 300) => {
      const idx: number[] = []; for (let a = 0; a < gx * gy * gz; a++) if ((grid[a >> 3] >> (a & 7)) & 1) idx.push(a);
      let ok = 0, tried = 0; const st = Math.max(1, Math.floor(idx.length / n)), fi = flipOn ? mod2(i) : 0, fj = flipOn ? mod2(j) : 0;
      for (let b = 0; b < idx.length; b += st) { const a = idx[b], iz = a % gz, iy = Math.floor(a / gz) % gy, ix = Math.floor(a / (gy * gz));
        const w = new THREE.Vector3(org[0] + (ix + .5) * cell, org[1] + (iy + .5) * cell, org[2] + (iz + .5) * cell).applyMatrix4(C);
        if (w.x <= 0.01 || w.x >= Lx - 0.01 || w.z <= 0.01 || w.z >= Lz - 0.01) continue;
        const p = new THREE.Vector3(i * Lx + (fi ? Lx - w.x : w.x), 0, j * Lz + (fj ? Lz - w.z : w.z));
        const f = fold(p); pb.set(f.u, w.y, f.w).applyMatrix4(Cinv); tried++;
        if (solid(Math.floor((pb.x - org[0]) / cell), Math.floor((pb.y - org[1]) / cell), Math.floor((pb.z - org[2]) / cell))) ok++; }
      return { solidCells: idx.length, tried, ok };
    },
  };
  D.ready = true;

  let last = performance.now(); const stamps: number[] = [];
  renderer.setAnimationLoop((now) => {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (!D.paused) { update(dt, keys); draw(); afterDraw?.(); }
    stamps.push(now); while (stamps.length > 1 && now - stamps[0] > 2000) stamps.shift();
    D.fps = stamps.length > 1 ? ((stamps.length - 1) * 1000) / (now - stamps[0]) : 0;
    const f = fold(pos), pv = world.provenance as Record<string, string>;
    hud.textContent = `ALTERED RECORDING: one ${Lx.toFixed(1)} x ${Lz.toFixed(1)} m block of ${world.label}, repeated for ever${flipOn ? ", every second copy mirrored" : ""}.\n` +
      `Filmed: that one block [${pv.capture}; ${pv.recorded_by}]. Made by this page: every copy, the missing walls, the dark, the tints, the torch.\n` +
      `copy ${f.i}, ${f.j}${f.sx < 0 || f.sz < 0 ? " (mirror image)" : ""}   walked ${walked.toFixed(0)} m   torch ${torch ? "on" : "off"} (F)   fps ${D.fps.toFixed(0)}   ${nx * nz} copies drawn${reach < reachAsked ? ` (reach cut from ${reachAsked} to ${reach} m: more would not draw)` : ``}\n` +
      `drag look · WASD walk · shift fast · F torch`;
  });
}
main().catch((e) => { hud.textContent = "ERROR " + e; D.error = String(e); console.error(e); });
