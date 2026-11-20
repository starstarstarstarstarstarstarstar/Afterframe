// Impossible door (feasibility sprint, 2026-11-19): two separately reconstructed places joined by one doorway.
//   /door.html?world=door1[&portal=spark|centre|cut][&delay=MS][&frame=0][&pr=N]
// The world file (tools/door_world.py) gives each place a matrix into ONE frame: +Y up, metres (an estimate), the door's floor
// point at the origin, opening in the plane z = 0. Place 0 is walked at z > 0, place 1 at z < 0.
//
// Three ways of drawing the door, chosen by ?portal= so they can be measured against each other on the same poses:
//   spark  (default) the splat library's own two-pass portal machinery (SparkPortals: two SparkRenderers and its per-fragment
//          clipping shader), with one line of that shader changed from a disk to a rectangle. The second place is kept OFFSET
//          metres away along x; crossing the door moves the player by that offset.
//   centre one pass. Both places are drawn in the same space; a splat is kept or dropped as a whole by where its CENTRE lies
//          (beyond the door plane and seen through the opening = the other place's splat is drawn, this place's is not).
//   cut    no view through the door: a flat constructed panel fills the opening and crossing swaps the place (the baseline).
// What is constructed by this page and not filmed: the door frame, the panel. They are drawn in one flat colour (SYNTH) that
// nothing else uses, and the readout says so. Where nothing was reconstructed the flat grey backdrop shows (NOT_FILMED).
import * as THREE from "three";
import { SparkRenderer, SparkPortals, SplatMesh, dyno, DISK_PORTAL_FRAGMENT_SHADER } from "@sparkjsdev/spark";

const SYNTH = 0x12b5a6;                      // constructed things: door frame, closed-door panel
const NOT_FILMED: [number, number, number] = [0.5, 0.5, 0.5];
const OFFSET = 400;                          // metres between the two places in the spark / cut layouts
const FAR = 150;                             // camera far plane, metres: the other place (OFFSET away) is never in range
const WALK_M_S = 1.4, FAST = 2.5, FOV = 60;
const POST = 0.05;                           // door frame thickness, metres

type Env = {
  id: string; bundle: string; label: string; provenance: Record<string, unknown>; raster: string; focal_train_px: number;
  floor: { normal: number[]; offset: number }; eye_height_units: number; metres_per_unit: number; matrix: number[][];
  start_world: number[]; filmed_path_xz: number[][]; collision: { file: string; origin: number[]; cell: number; shape: number[] };
};
const hud = document.getElementById("hud")!;
const D: Record<string, any> = { ready: false, error: null, fps: 0 };
(window as any).__door = D;

async function main() {
  const q = new URLSearchParams(location.search);
  const mode = (q.get("portal") || "spark") as "spark" | "centre" | "cut";
  if (!["spark", "centre", "cut"].includes(mode)) throw new Error("portal= must be spark, centre or cut");
  const world = await (await fetch(`/worlds/${q.get("world") || "door1"}/world.json`)).json();
  if (world.kind !== "door-world") throw new Error("not a door world file");
  const envs: Env[] = world.envs;
  const W: number = world.door.width_m, H: number = world.door.height_m, EYE: number = world.eye_m, R: number = world.body_radius_m;
  const offset = mode === "centre" ? 0 : OFFSET;
  const doorX = (k: number) => (k === 1 ? offset : 0);   // where place k's door stands along x
  const side = (k: number) => (k === 0 ? 1 : -1);        // the sign of z on which place k is walked

  const renderer = new THREE.WebGLRenderer({ antialias: false });
  renderer.setPixelRatio(Number(q.get("pr") || Math.min(devicePixelRatio || 1, 2)));
  renderer.setSize(innerWidth, innerHeight);
  renderer.setClearColor(new THREE.Color(...NOT_FILMED), 1);
  document.body.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(FOV, innerWidth / innerHeight, 0.02, FAR);
  camera.rotation.order = "YXZ";
  scene.add(camera);

  // ---- splat renderers. Draw settings as the main viewer's defaults: classic padding, the trainer's draw order, full-precision centres ----
  const sparkOpts = { renderer, preBlurAmount: 0.3, blurAmount: 0.0, accumExtSplats: true, sortRadial: false };
  let front: SparkRenderer, behind: SparkRenderer | null = null, cam2: THREE.PerspectiveCamera | null = null;
  let rectPatched: boolean | null = null;
  if (mode === "spark") {
    const RECT = DISK_PORTAL_FRAGMENT_SHADER
      .replace("uniform bool diskTwoSided;", "uniform bool diskTwoSided;\nuniform vec3 rectAxisX;\nuniform vec3 rectAxisY;\nuniform vec2 rectHalf;")
      .replace("hitsDisk = (dot(q, q) <= radius2);", "hitsDisk = (abs(dot(q, rectAxisX)) <= rectHalf.x && abs(dot(q, rectAxisY)) <= rectHalf.y);");
    rectPatched = RECT.includes("rectHalf.x &&") && RECT.includes("uniform vec2 rectHalf;");
    if (!rectPatched) throw new Error("the library's portal shader has changed: the rectangle patch did not apply");
    const portals = new SparkPortals({ renderer, scene, camera, localFrame: new THREE.Group(), sparkOptions: {
      ...sparkOpts, fragmentShader: RECT,
      extraUniforms: { diskCenter: { value: new THREE.Vector3() }, diskNormal: { value: new THREE.Vector3(0, 0, 1) }, diskRadius: { value: 0 },
        diskTwoSided: { value: false }, rectAxisX: { value: new THREE.Vector3(1, 0, 0) }, rectAxisY: { value: new THREE.Vector3(0, 1, 0) },
        rectHalf: { value: new THREE.Vector2(W / 2, H / 2) } } } });
    front = portals.portalRenderer; behind = portals.behindRenderer; cam2 = portals.camera2;   // its render() / teleport are not used: one-sided rectangle, own crossing rule
  } else { front = new SparkRenderer(sparkOpts); scene.add(front); }
  D.mode = mode; D.rectPatched = rectPatched;

  // ---- per-place state ----
  const M = envs.map((e, k) => new THREE.Matrix4().makeTranslation(doorX(k), 0, 0).multiply(new THREE.Matrix4().set(...(e.matrix.flat() as Parameters<THREE.Matrix4["set"]>))));
  const Minv = M.map((m) => m.clone().invert());
  const meshes: (SplatMesh | null)[] = [null, null];
  const loaded = [false, false], loadMs: (number | null)[] = [null, null], progress = [0, 0];
  const grids: (Uint8Array | null)[] = [null, null];
  let cur = 0;                                // the place the player is in
  const pos = new THREE.Vector3(...(envs[0].start_world as [number, number, number])).setY(EYE);
  let yaw = 0, pitch = 0;                     // yaw 0 looks along -z: from place 0's start straight at the door
  let crossings: Record<string, unknown>[] = [], collideClock = -1e9, simClock = 0, blockedByDoor = 0, edgeClock = -1e9, edgeHits = 0;
  // Missing geometry has no solid cells, so the grid alone lets the walker stroll out of the recording through any wall that was
  // not reconstructed (measured: 8.4 m in a straight line out of the apartment). The leash stops that at the edge of what was
  // filmed and says so. Test switches: ?leash=0 (off), ?nocollide=1 (the grid is not read: the do-nothing arm of the collision check).
  const leash: number = q.get("leash") !== null ? Number(q.get("leash")) : (world.leash_m ?? 0);
  const collideOn = q.get("nocollide") !== "1";

  // ---- centre mode: the per-splat rule (world space; the door frame is axis-aligned there) ----
  const eyeU = dyno.dynoVec3(new THREE.Vector3(), "doorEye");
  const sideU = dyno.dynoFloat(0, "doorSide");          // +1 / -1 = the walked side of the current place; 0 = the door shows nothing
  const roleU = [dyno.dynoFloat(1, "doorRole0"), dyno.dynoFloat(0, "doorRole1")];   // 1 = this is the place the player is in
  const F = (x: number) => dyno.dynoConst("float", x);
  const centreModifier = (k: number) => dyno.dynoBlock({ gsplat: dyno.Gsplat }, { gsplat: dyno.Gsplat }, ({ gsplat }) => {
    const parts = dyno.splitGsplat(gsplat!);
    const p = dyno.split(parts.outputs.center), e = dyno.split(eyeU);
    const beyond = dyno.mul(dyno.step(F(1e-6), dyno.neg(dyno.mul(p.outputs.z, sideU))), dyno.step(F(0.5), dyno.abs(sideU)));   // on the far side of the door plane
    const denom = dyno.mix(F(1), dyno.sub(e.outputs.z, p.outputs.z), beyond);
    const t = dyno.div(e.outputs.z, denom);
    const qx = dyno.add(e.outputs.x, dyno.mul(t, dyno.sub(p.outputs.x, e.outputs.x)));
    const qy = dyno.add(e.outputs.y, dyno.mul(t, dyno.sub(p.outputs.y, e.outputs.y)));
    const inRect = dyno.mul(dyno.mul(dyno.step(dyno.abs(qx), F(W / 2)), dyno.step(F(0), qy)), dyno.step(qy, F(H)));
    const through = dyno.mul(beyond, inRect);
    const keep = dyno.sub(dyno.add(roleU[k], through), dyno.mul(F(2), dyno.mul(roleU[k], through)));   // current place: 1 - through; the other: through
    return { gsplat: dyno.combineGsplat({ gsplat: gsplat!, opacity: dyno.mul(parts.outputs.opacity, keep) }) };
  });

  const loadEnv = async (k: number) => {
    const e = envs[k], dir = `/${e.bundle}/`, t0 = performance.now();
    const col = e.collision;
    grids[k] = new Uint8Array(await (await fetch(dir + col.file)).arrayBuffer());
    const hasPly = await fetch(dir + "scene.ply", { headers: { Range: "bytes=0-3" } })
      .then(async (r) => r.ok && new TextDecoder().decode((await r.arrayBuffer()).slice(0, 3)) === "ply", () => false);
    const mesh = new SplatMesh({ url: dir + (hasPly ? "scene.ply" : "scene.spz"), extSplats: true,
      onProgress: (ev: ProgressEvent) => { if (ev.total) progress[k] = ev.loaded / ev.total; } });
    M[k].decompose(mesh.position, mesh.quaternion, mesh.scale);
    if (mode === "centre") { mesh.worldModifier = centreModifier(k); mesh.updateGenerator(); }
    mesh.visible = false;
    scene.add(mesh);
    await mesh.initialized;
    meshes[k] = mesh; loaded[k] = true; progress[k] = 1; loadMs[k] = performance.now() - t0;
  };

  // ---- constructed door: frame at each door position, a panel that fills the opening when the door shows nothing ----
  const synthMat = new THREE.MeshBasicMaterial({ color: SYNTH });
  const panelMat = new THREE.MeshBasicMaterial({ color: SYNTH, side: THREE.DoubleSide });
  const frames: THREE.Group[] = [], panels: THREE.Mesh[] = [];
  const frameOn = q.get("frame") !== "0";
  for (const k of mode === "centre" ? [0] : [0, 1]) {
    const g = new THREE.Group();
    for (const sx of [-1, 1]) { const m = new THREE.Mesh(new THREE.BoxGeometry(POST, H + POST, POST), synthMat); m.position.set(sx * (W / 2 + POST / 2), (H + POST) / 2, 0); g.add(m); }
    const lintel = new THREE.Mesh(new THREE.BoxGeometry(W, POST, POST), synthMat); lintel.position.set(0, H + POST / 2, 0); g.add(lintel);
    g.position.x = doorX(k); g.visible = frameOn; scene.add(g); frames.push(g);
    const panel = new THREE.Mesh(new THREE.PlaneGeometry(W, H), panelMat); panel.position.set(doorX(k), H / 2, 0); panel.visible = false; scene.add(panel); panels.push(panel);
  }

  // ---- collision: each place's own occupancy grid, tested in that place's own coordinates ----
  const up = envs.map((e) => new THREE.Vector3(...(e.floor.normal as [number, number, number])).normalize());
  const tmp = new THREE.Vector3(), cp = new THREE.Vector3(), v = new THREE.Vector3(), pb = new THREE.Vector3();
  /** Push `p` (world) out of place k's solid cells: a column of spheres from step height to the eye, as the main viewer's walker. */
  const pushOut = (k: number, p: THREE.Vector3): boolean => {
    const e = envs[k], g = grids[k]; if (!g) return false;
    const s = e.metres_per_unit, Rb = R / s, eye = e.eye_height_units, u = up[k], fo = e.floor.offset;
    const [nx, ny, nz] = e.collision.shape, cell = e.collision.cell, org = e.collision.origin;
    const solid = (ix: number, iy: number, iz: number) => { if (ix < 0 || iy < 0 || iz < 0 || ix >= nx || iy >= ny || iz >= nz) return false; const i = (ix * ny + iy) * nz + iz; return ((g[i >> 3] >> (i & 7)) & 1) === 1; };
    pb.copy(p).applyMatrix4(Minv[k]);
    let hit = false;
    for (let it = 0; it < 4; it++) {
      let moved = false;
      for (let h = world.step_frac * eye + Rb; ; h += 0.6 * Rb) {
        const hh = Math.min(h, eye);
        tmp.copy(pb).addScaledVector(u, fo + hh - pb.dot(u));
        const i0 = Math.floor((tmp.x - Rb - org[0]) / cell), i1 = Math.floor((tmp.x + Rb - org[0]) / cell);
        const j0 = Math.floor((tmp.y - Rb - org[1]) / cell), j1 = Math.floor((tmp.y + Rb - org[1]) / cell);
        const k0 = Math.floor((tmp.z - Rb - org[2]) / cell), k1 = Math.floor((tmp.z + Rb - org[2]) / cell);
        for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) for (let l = k0; l <= k1; l++) {
          if (!solid(i, j, l)) continue;
          cp.set(Math.min(Math.max(tmp.x, org[0] + i * cell), org[0] + (i + 1) * cell), Math.min(Math.max(tmp.y, org[1] + j * cell), org[1] + (j + 1) * cell), Math.min(Math.max(tmp.z, org[2] + l * cell), org[2] + (l + 1) * cell));
          v.copy(tmp).sub(cp); const dy = v.dot(u); v.addScaledVector(u, -dy);
          const hl = v.length(), hr2 = Rb * Rb - dy * dy; if (hr2 <= 0) continue;
          const hr = Math.sqrt(hr2); if (hl >= hr) continue;
          if (hl < 1e-6) { v.set(org[0] + (i + .5) * cell, org[1] + (j + .5) * cell, org[2] + (l + .5) * cell).sub(tmp); v.addScaledVector(u, -v.dot(u)); if (v.lengthSq() < 1e-12) continue; v.normalize().multiplyScalar(-1); pb.addScaledVector(v, hr); }
          else pb.addScaledVector(v, (hr - hl) / hl);
          moved = true; hit = true;
        }
        if (hh >= eye) break;
      }
      if (!moved) break;
    }
    if (hit) { p.copy(pb).applyMatrix4(M[k]); p.y = EYE; }
    return hit;
  };
  const solidAt = (k: number, p: THREE.Vector3) => {   // is the eye point inside a solid cell of place k (test read-out)
    const e = envs[k], g = grids[k]; if (!g) return false; const c = e.collision; pb.copy(p).applyMatrix4(Minv[k]);
    const ix = Math.floor((pb.x - c.origin[0]) / c.cell), iy = Math.floor((pb.y - c.origin[1]) / c.cell), iz = Math.floor((pb.z - c.origin[2]) / c.cell);
    if (ix < 0 || iy < 0 || iz < 0 || ix >= c.shape[0] || iy >= c.shape[1] || iz >= c.shape[2]) return false;
    const i = (ix * c.shape[1] + iy) * c.shape[2] + iz; return ((g[i >> 3] >> (i & 7)) & 1) === 1;
  };

  // ---- the door's own rules ----
  const doorOpen = () => loaded[0] && loaded[1];
  const onFront = () => (pos.z * side(cur)) > 0;                       // the player stands on the walked side of the current place
  const portalActive = () => mode !== "cut" && doorOpen() && onFront();
  const posts = [-1, 1].map((sx) => sx * (W / 2 + POST / 2));
  /** One sub-step of walking by `d` (world, horizontal). Handles the door plane, the frame posts, then the place's own grid. */
  const stepMove = (d: THREE.Vector3) => {
    const z0 = pos.z, x0 = pos.x - doorX(cur);
    pos.add(d);
    const z1 = pos.z, x1 = pos.x - doorX(cur);
    if (z0 !== 0 && Math.sign(z0) !== Math.sign(z1)) {                 // the step meets the door plane
      const t = z0 / (z0 - z1), xc = x0 + t * (x1 - x0);
      if (Math.abs(xc) <= W / 2) {
        if (doorOpen() && Math.sign(z0) === side(cur)) {               // through the opening, from the walked side: cross
          const before = { env: envs[cur].id, pos: pos.toArray(), yaw, pitch, t: simClock };
          const to = 1 - cur;
          pos.x += doorX(to) - doorX(cur); cur = to;
          crossings.push({ before, after: { env: envs[cur].id, pos: pos.toArray(), yaw, pitch }, xAtPlane: xc });
        } else { pos.z = Math.sign(z0) * 1e-3; pos.x = x0 + doorX(cur); collideClock = simClock; blockedByDoor++; }   // closed, or met from behind: solid
      } else if (Math.abs(xc) <= W / 2 + POST) { pos.z = Math.sign(z0) * 1e-3; pos.x = x0 + doorX(cur); collideClock = simClock; }   // the frame itself
    }
    for (const px of posts) {                                          // frame posts: round obstacles
      const dx = pos.x - doorX(cur) - px, dz = pos.z, l = Math.hypot(dx, dz), rr = R + POST / 2;
      if (l < rr && l > 1e-9 && Math.abs(pos.z) > 1e-3) { pos.x += dx / l * (rr - l); pos.z += dz / l * (rr - l); collideClock = simClock; }
    }
    if (collideOn && pushOut(cur, pos)) collideClock = simClock;
    if (leash > 0) {                                                   // the edge of what was filmed: no further than `leash` from a filmed camera
      const lx = pos.x - doorX(cur), path = envs[cur].filmed_path_xz; let bd = 1e30, bx = 0, bz = 0;
      for (const [x, z] of path) { const dd = (x - lx) * (x - lx) + (z - pos.z) * (z - pos.z); if (dd < bd) { bd = dd; bx = x; bz = z; } }
      const dist = Math.sqrt(bd);
      if (dist > leash) { pos.x = doorX(cur) + bx + (lx - bx) * leash / dist; pos.z = bz + (pos.z - bz) * leash / dist; edgeClock = simClock; edgeHits++; }
    }
    pos.y = EYE;
  };
  const walk = (delta: THREE.Vector3) => { const n = Math.max(1, Math.ceil(delta.length() / (0.25 * R))); const d = delta.clone().divideScalar(n); for (let i = 0; i < n; i++) stepMove(d); };

  const keys = new Set<string>();
  addEventListener("keydown", (e) => keys.add(e.code));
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
    if (f || r) {
      mv.set(-Math.sin(yaw) * f + Math.cos(yaw) * r, 0, -Math.cos(yaw) * f - Math.sin(yaw) * r).normalize();
      walk(mv.multiplyScalar(WALK_M_S * (held.has("ShiftLeft") ? FAST : 1) * dt));
    }
  };

  // ---- drawing ----
  const buf = new THREE.Vector2();
  const pad = (k: number) => { const fScreen = 0.5 * renderer.getDrawingBufferSize(buf).y / Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2); return 0.3 * (fScreen / envs[k].focal_train_px) ** 2; };
  const setRect = (cam: THREE.Camera, k: number, radius: number) => {     // the door of place k in `cam`'s view space; radius +1 behind pass, -1 front pass, 0 no door
    const u = (front as any).uniforms; cam.updateMatrixWorld(true);
    const inv = cam.matrixWorld.clone().invert();
    u.diskCenter.value.set(doorX(k), H / 2, 0).applyMatrix4(inv);
    u.diskNormal.value.set(0, 0, side(cur)).transformDirection(inv);
    u.rectAxisX.value.set(1, 0, 0).transformDirection(inv); u.rectAxisY.value.set(0, 1, 0).transformDirection(inv);
    u.diskRadius.value = radius; u.diskTwoSided.value = false;
  };
  let lastVis = "", panelOn = true;
  let afterDraw: (() => void) | null = null;   // test hook (waitStable); null unless a test set it
  const draw = () => {
    camera.position.copy(pos); camera.rotation.set(pitch, yaw, 0); camera.updateMatrixWorld(true);
    const active = portalActive(), other = 1 - cur;
    const vis = `${cur}:${active}:${loaded}`;
    if (vis !== lastVis) {
      lastVis = vis;
      meshes.forEach((m, k) => { if (m) m.visible = k === cur || active; });
      panels.forEach((p, k) => { p.visible = panelOn && !active && (mode === "centre" || k === cur); });
      if (mode === "centre") { roleU[cur].value = 1; roleU[other].value = 0; sideU.value = active ? side(cur) : 0; }
    }
    if (mode === "centre") { eyeU.value.copy(pos); meshes.forEach((m) => m && m.visible && m.updateVersion()); }
    if (mode === "spark" && active && behind && cam2) {
      cam2.position.copy(pos).setX(pos.x + doorX(other) - doorX(cur)); cam2.quaternion.copy(camera.quaternion);
      cam2.fov = camera.fov; cam2.aspect = camera.aspect; cam2.near = camera.near; cam2.far = camera.far; cam2.updateProjectionMatrix(); cam2.updateMatrixWorld(true);
      // No hand-over of the two renderers at a crossing is needed: the draw order is by depth along the view axis, which a jump
      // sideways by the layout offset does not change (measured: the first frame after a crossing is 70 dB from the settled one
      // with and without a hand-over, runs/door/check/checks_latency.json and the LOG record).
      behind.preBlurAmount = pad(other); front.preBlurAmount = pad(cur);
      setRect(cam2, other, 1); renderer.autoClear = true; behind.render(scene, cam2);
      setRect(camera, cur, -1); renderer.autoClear = false; front.render(scene, camera); renderer.autoClear = true;
    } else {
      front.preBlurAmount = pad(cur);
      if (mode === "spark") { setRect(camera, cur, 0); front.render(scene, camera); } else renderer.render(scene, camera);
    }
  };
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const read1 = (px: Uint8Array) => {   // 1-pixel read with the library's pixel-pack buffer unbound for it (see main.ts, readInto)
    const pk = gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING) as WebGLBuffer | null; if (pk) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); const err = gl.getError(); if (pk) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pk); return err;
  };
  const settledOf = (sp: any, cam: THREE.Camera) => {   // the library's own "this view is sorted" state, as main.ts sparkState
    const cpos = cam.getWorldPosition(new THREE.Vector3()), cd = cam.getWorldDirection(new THREE.Vector3());
    // `idle` (no sort running or queued) is asked for only in cut mode: with two renderers (spark) each keeps the other's sort
    // dirty for ever, and centre mode re-runs the per-splat pass every frame; there the last FINISHED sort must be for this view.
    const idle = mode !== "cut" || (!sp.sorting && !sp.sortDirty && sp.sortTimeoutId === undefined);
    return idle && cpos.distanceTo(sp.sortedCenter) <= 0.001 && cd.dot(sp.sortedDir) >= 0.999 &&
      sp.latestMappingVersion === sp.current?.mappingVersion && sp.display?.mappingVersion === sp.current?.mappingVersion && Number(sp.activeSplats ?? 0) > 0;
  };

  const state = () => ({ env: envs[cur].id, envIndex: cur, label: envs[cur].label, pos: pos.toArray(), yaw, pitch, doorOpen: doorOpen(), onFront: onFront(),
    portalActive: portalActive(), mode, loaded: [...loaded], loadMs: [...loadMs], progress: [...progress], crossings: crossings.length, lastCrossing: crossings[crossings.length - 1] ?? null,
    collided: simClock - collideClock < 0.5, blockedByDoor, atEdge: simClock - edgeClock < 0.5, edgeHits, leash, insideSolid: solidAt(cur, pos), doorLocal: [pos.x - doorX(cur), pos.z], fps: D.fps,
    splats: meshes.map((m) => (m ? m.numSplats : 0)), offset, panelVisible: panels.map((p) => p.visible) });
  D.api = {
    state, world,
    /** Fixed-step walking with held keys, no real clock. Returns the track, every crossing made during it, and whether anything was hit. */
    sim: (heldKeys: string[], seconds: number, dt = 1 / 60) => {
      const held = new Set(heldKeys), n = Math.round(seconds / dt), c0 = crossings.length, b0 = blockedByDoor, e0 = edgeHits; let hit = false, inSolid = 0; const track: number[][] = [];
      for (let i = 0; i < n; i++) { update(dt, held); hit ||= simClock - collideClock < dt * 1.5; if (solidAt(cur, pos)) inSolid++; if (i % 6 === 0) track.push([pos.x - doorX(cur), pos.z, cur]); }
      return { track, crossings: crossings.slice(c0), collidedEver: hit, blockedByDoor: blockedByDoor - b0, edgeHits: edgeHits - e0, stepsInsideSolid: inSolid, final: state() };
    },
    /** Put the player at door-local (x, z) of the place they are in (or of place `env`), looking yaw / pitch. No collision push. */
    place: (x: number, z: number, yaw_: number, pitch_ = 0, env?: number) => { if (env !== undefined) cur = env; pos.set(x + doorX(cur), EYE, z); yaw = yaw_; pitch = pitch_; lastVis = ""; },
    look: (yaw_: number, pitch_ = 0) => { yaw = yaw_; pitch = pitch_; },
    /** Known answer for the grid reading: of up to n solid cells of place k (spread over the grid), how many does solidAt() call
     *  solid when the eye is put at the cell's centre through the place's own matrix. Must be all of them. */
    solidProbe: (k: number, n = 500) => {
      const e = envs[k], g = grids[k]!, c = e.collision, total = c.shape[0] * c.shape[1] * c.shape[2]; const idx: number[] = [];
      for (let i = 0; i < total; i++) if ((g[i >> 3] >> (i & 7)) & 1) idx.push(i);
      let ok = 0, tried = 0; const stepI = Math.max(1, Math.floor(idx.length / n));
      for (let j = 0; j < idx.length; j += stepI) { const i = idx[j], iz = i % c.shape[2], iy = Math.floor(i / c.shape[2]) % c.shape[1], ix = Math.floor(i / (c.shape[1] * c.shape[2]));
        const w = new THREE.Vector3(c.origin[0] + (ix + .5) * c.cell, c.origin[1] + (iy + .5) * c.cell, c.origin[2] + (iz + .5) * c.cell).applyMatrix4(M[k]); tried++; if (solidAt(k, w)) ok++; }
      return { solidCells: idx.length, tried, ok };
    },
    /** Draws now and reads the whole canvas: the share of pixels that are the flat "nothing was reconstructed" backdrop, and the
     *  share that are the constructed colour (frame, panel). What is left is splats: what a recording put there. */
    coverage: () => {
      draw(); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w * h * 4);
      const pk = gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING) as WebGLBuffer | null; if (pk) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); const err = gl.getError(); if (pk) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pk);
      const bg = new THREE.Color(...NOT_FILMED).convertLinearToSRGB(), sy = new THREE.Color(SYNTH).convertLinearToSRGB();   // three keeps colours linear inside: both go back to what the screen shows
      const near = (i: number, c: THREE.Color) => Math.abs(px[i] - c.r * 255) <= 3 && Math.abs(px[i + 1] - c.g * 255) <= 3 && Math.abs(px[i + 2] - c.b * 255) <= 3;
      let nb = 0, ns = 0; for (let i = 0; i < px.length; i += 4) { if (near(i, bg)) nb++; else if (near(i, sy)) ns++; }
      const n = px.length / 4; return { backdrop: nb / n, constructed: ns / n, recorded: 1 - (nb + ns) / n, readError: err };
    },
    hud: (on: boolean) => { hud.style.display = on ? "block" : "none"; },
    frame: (on: boolean) => { frames.forEach((g) => (g.visible = on)); },
    panel: (on: boolean) => { panelOn = on; lastVis = ""; },   // test switch: the reference pictures of `compare` need the opening empty
    pause: (b: boolean) => { D.paused = b; },
    drawNow: () => draw(),
    /** Resolves when the drawn picture has not changed for `quietMs` (a sparse grid of the canvas is read after every frame's
     *  draw), or after `maxMs`. ms = time from the call to the last change seen: after a turn or a crossing that is how long the
     *  splat order took to catch up; firstVsFinalDb = PSNR of the first frame drawn after the call against the settled one (null =
     *  identical): how wrong the picture was while it caught up. Works the same in every mode, which the library's own sort flags do not (see settledOf). */
    waitStable: (quietMs = 500, maxMs = 15000) => new Promise((resolve) => {
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w * h * 4);
      const t0 = performance.now(); let lastHash = -1, lastChange = 0, frames = 0, changes = 0, errs = 0;
      const grab = () => { const a: number[] = []; for (let y = 3; y < h; y += 7) for (let x = 3; x < w; x += 7) { const i = (y * w + x) * 4; a.push(px[i], px[i + 1], px[i + 2]); } return a; };
      let first: number[] | null = null;
      afterDraw = () => {
        const pk = gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING) as WebGLBuffer | null; if (pk) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
        gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); if (gl.getError()) errs++; if (pk) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pk);
        let hsh = 0; for (let y = 3; y < h; y += 7) for (let x = 3; x < w; x += 7) { const i = (y * w + x) * 4; hsh = (Math.imul(hsh, 31) + px[i] * 65536 + px[i + 1] * 256 + px[i + 2]) | 0; }
        const now = performance.now() - t0; frames++; if (!first) first = grab();
        if (hsh !== lastHash) { if (lastHash !== -1 || frames === 1) { lastChange = now; changes++; } lastHash = hsh; }
        if (now - lastChange >= quietMs || now >= maxMs) { afterDraw = null; const fin = grab(); let e = 0; for (let i = 0; i < fin.length; i++) { const dd = fin[i] - first![i]; e += dd * dd; }
          resolve({ ms: lastChange, frames, changes, readErrors: errs, firstVsFinalDb: e === 0 ? null : 10 * Math.log10(65025 / (e / fin.length)), timedOut: now >= maxMs && now - lastChange < quietMs }); }
      };
    }),
    settleInfo: () => [front, behind].map((sp: any) => sp && ({ sorting: !!sp.sorting, sortDirty: !!sp.sortDirty, sortTimer: sp.sortTimeoutId !== undefined,
      sortedCenter: sp.sortedCenter?.toArray?.(), sortedDir: sp.sortedDir?.toArray?.(), latest: sp.latestMappingVersion, cur: sp.current?.mappingVersion, disp: sp.display?.mappingVersion, active: sp.activeSplats })),
    settled: () => { camera.position.copy(pos); camera.rotation.set(pitch, yaw, 0); camera.updateMatrixWorld(true);
      return settledOf(front, camera) && (!(mode === "spark" && portalActive() && behind && cam2) || settledOf(behind, cam2!)); },
    /** n draws in a tight loop from the current pose, turning 0.2 degrees per frame, each closed by a 1-pixel read. ms per frame. */
    bench: (n: number) => { const px = new Uint8Array(4), y0 = yaw; let errs = 0; const t = performance.now();
      for (let i = 0; i < n; i++) { yaw = y0 + i * 0.0035; draw(); if (read1(px)) errs++; } yaw = y0; draw(); return { ms: (performance.now() - t) / n, errs, n }; },
    /** The door opening's corners in CSS pixels for the current pose (null when a corner is behind the eye). */
    doorRect: () => { camera.position.copy(pos); camera.rotation.set(pitch, yaw, 0); camera.updateMatrixWorld(true);
      const out: number[][] = []; for (const [x, y] of [[-W / 2, 0], [W / 2, 0], [W / 2, H], [-W / 2, H]]) { const p = new THREE.Vector3(x + doorX(cur), y, 0).project(camera); if (p.z > 1 || p.z < -1) return null; out.push([(p.x + 1) / 2 * innerWidth, (1 - p.y) / 2 * innerHeight]); } return out; },
  };

  // ---- load: the place the player starts in first, the destination after it (the door stays a closed panel until it is in) ----
  const tLoad = performance.now();
  await loadEnv(0);
  D.ready = true;
  const delay = Number(q.get("delay") || 0);   // test switch: hold the destination back by this many ms
  (async () => { if (delay > 0) await new Promise((r) => setTimeout(r, delay)); await loadEnv(1); D.bothLoadedMs = performance.now() - tLoad; })().catch((e) => { D.error = "destination: " + e; });

  let last = performance.now(); const stamps: number[] = [];
  renderer.setAnimationLoop((now) => {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    if (!D.paused) { update(dt, keys); draw(); afterDraw?.(); }
    stamps.push(now); while (stamps.length > 1 && now - stamps[0] > 2000) stamps.shift();
    D.fps = stamps.length > 1 ? ((stamps.length - 1) * 1000) / (now - stamps[0]) : 0;
    const e = envs[cur], pv = e.provenance as Record<string, string>, o = envs[1 - cur];
    hud.textContent = `you are in: ${e.label}   [${pv.capture}; ${pv.recorded_by}; ${pv.cameras} cameras; ${pv.geometry}]\n` +
      `source: ${pv.clips}\n` +
      (doorOpen() ? `door: open, leads to ${o.label}  [${(o.provenance as any).capture}]` : `door: closed, loading ${o.label} ${(progress[1 - cur] * 100).toFixed(0)}%`) +
      `   drawing: ${mode}   fps ${D.fps.toFixed(0)}\n` +
      (simClock - edgeClock < 1.5 ? `EDGE OF WHAT WAS FILMED: nothing beyond here was recorded (the walk stops ${leash} m from the nearest filmed camera)\n` : ``) +
      `teal = door frame and panel, constructed by this page, not filmed · flat grey = nothing was reconstructed there\n` +
      `scale is an estimate (filmed eye height taken as ${EYE} m) · drag look · WASD walk · shift fast`;
  });
}
main().catch((e) => { hud.textContent = "ERROR " + e; D.error = String(e); console.error(e); });
