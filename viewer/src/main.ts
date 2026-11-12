import * as THREE from "three";
import { SparkRenderer, SplatMesh, dyno } from "@sparkjsdev/spark";

// ---- honest-mode thresholds: PLACEHOLDERS, not calibrated (Stage 3 chooses them on VAL, docs/PLAN.md "Honesty-layer validity check").
// They live in scene.json `honest: {min_views, min_spread_deg}`; a bundle without the field gets these defaults. ----
const DEFAULT_MIN_VIEWS = 3;      // "not filmed" when fewer training cameras saw the splat
const DEFAULT_MIN_SPREAD_DEG = 5; // ...or when their viewing directions span less than this
const SNAP_ANGLE_DEG_PER_SPACING = 10; // F snaps to argmin( distance / spacing + angle between look directions[deg] / 10 ): 10 deg of turning costs one camera spacing
// ---- walking / snapping constants: PLACEHOLDERS (the step 17 report lists them) ----
const EXPLORE_FOV = 60;           // vertical degrees while exploring; snap animates to the photo's own fov
const BODY_RADIUS_SPACINGS = 0.4; // collision radius, in median camera spacings
const WALK_SPACINGS_PER_S = 3;    // walking speed, shift = x3
const STEP_FRAC = 0.35;           // the column starts this fraction of the eye height above the ground: lower things (grass, kerbs) are stepped over
const SNAP_S = 0.6, FADE_S = 0.4; // snap animation, photo cross-fade
// Honest treatment: a splat that is not supported becomes ONE flat neutral colour at its full opacity (no photo colour, no texture),
// so a region nobody filmed reads as a flat grey surface, not as a slightly greyer photo.
const NOT_FILMED_RGB: [number, number, number] = [0.5, 0.5, 0.5];

const hud = document.getElementById("hud")!;
const A: { fps: number; splats: number; mode: string; fadedShare: number; [k: string]: unknown } =
  { fps: 0, splats: 0, mode: "raw", fadedShare: 0 };
(window as any).__afterframe = A;

// ---- study mode (`study=1`, set only by the user test's own manifest): tells the explore page above this frame "ready" / "error" /
// "stop_key" and hides the readout line. Without `study=1` none of this runs. Messages go to the parent only, always to our own origin. ----
const STUDY = new URLSearchParams(location.search).get("study") === "1";
const studyPosted = { ready: false, error: false };
const studyPost = (m: { type: string; reason?: string }) => { if (STUDY && parent !== window) parent.postMessage(m, location.origin); };
const studyError = (reason: string) => {
  if (!STUDY || studyPosted.error) return;
  studyPosted.error = true; (window as any).__afterframe.studyError = reason;
  studyPost({ type: "error", reason: reason.slice(0, 200) });
};

async function main() {
  const q = new URLSearchParams(location.search);
  const dir = "/" + (q.get("bundle") || "bundle") + "/";
  const sceneRes = await fetch(dir + "scene.json");
  if (STUDY && !sceneRes.ok) throw new Error("scene.json: HTTP " + sceneRes.status);
  const scene = await sceneRes.json();
  let minViews: number = scene.honest?.min_views ?? DEFAULT_MIN_VIEWS;
  let minSpread: number = scene.honest?.min_spread_deg ?? DEFAULT_MIN_SPREAD_DEG;
  A.minViews = minViews; A.minSpread = minSpread;
  const sup = new Uint8Array(await (await fetch(dir + "support.bin")).arrayBuffer());
  const N: number = scene.splats;
  if (sup.length !== 2 * N) throw new Error(`support.bin ${sup.length} != 2*${N}`);

  const renderer = new THREE.WebGLRenderer({ antialias: false });
  const pixelRatio = Number(q.get("pr") || 1);
  renderer.setPixelRatio(pixelRatio);
  renderer.setSize(innerWidth, innerHeight);
  document.body.appendChild(renderer.domElement);
  renderer.domElement.addEventListener("webglcontextlost", () => studyError("WebGL context lost"));
  const spark = new SparkRenderer({ renderer });
  const threeScene = new THREE.Scene();
  threeScene.add(spark);
  const camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.02, 500);
  const up = new THREE.Vector3(...(scene.up as [number, number, number])).normalize();
  camera.up.copy(up);
  addEventListener("resize", () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });

  // ---- per-splat support texture: RG8UI, texel (i % W, i / W) = (n_views, spread_deg) ----
  const TW = 2048, TH = Math.ceil(N / TW);
  const tex = new Uint8Array(TW * TH * 2);
  for (let i = 0; i < N; i++) { tex[2 * i] = sup[i]; tex[2 * i + 1] = sup[N + i]; }
  const supportTex = new THREE.DataTexture(tex, TW, TH, THREE.RGIntegerFormat, THREE.UnsignedByteType);
  supportTex.internalFormat = "RG8UI";
  supportTex.minFilter = supportTex.magFilter = THREE.NearestFilter;
  supportTex.needsUpdate = true;

  const honest = dyno.dynoFloat(0, "honest");
  const minViewsU = dyno.dynoFloat(minViews, "minViews");
  const minSpreadU = dyno.dynoFloat(minSpread, "minSpread");
  // debug render modes (API only): 0 none, 1 weak splats magenta + rest unchanged, 2 only weak splats drawn, 3 classify: weak red / strong blue
  const debugU = dyno.dynoFloat(0, "debugMode");
  const sampler = new dyno.DynoUsampler2D({ key: "supportTex", value: supportTex });
  const F = (x: number) => dyno.dynoConst("float", x);
  const modifier = dyno.dynoBlock({ gsplat: dyno.Gsplat }, { gsplat: dyno.Gsplat }, ({ gsplat }) => {
    const parts = dyno.splitGsplat(gsplat!);
    const idx = parts.outputs.index;
    const W = dyno.dynoConst("int", TW);
    const xy = dyno.combine({ vectorType: "ivec2", x: dyno.imod(idx, W), y: dyno.div(idx, W) });
    const s = dyno.texelFetch(sampler, xy); // uvec4: (n_views, spread_deg, 0, 1)
    const sp4 = dyno.split(s);
    const nv = dyno.float(sp4.outputs.x);
    const sd = dyno.float(sp4.outputs.y);
    const weak = dyno.or(dyno.lessThan(nv, minViewsU), dyno.lessThan(sd, minSpreadU));
    const weakF = dyno.select(weak, F(1), F(0));
    const fade = dyno.mul(weakF, honest); // 1 for weak splats in honest mode, else 0
    const grey = dyno.dynoConst("vec3", new THREE.Vector3(...NOT_FILMED_RGB));
    const isDbg = (k: number) => dyno.select(dyno.lessThan(dyno.abs(dyno.sub(debugU, F(k))), F(0.5)), F(1), F(0));
    const c = (x: number, y: number, z: number) => dyno.dynoConst("vec3", new THREE.Vector3(x, y, z));
    let rgb = dyno.mix(parts.outputs.rgb, grey, fade);
    rgb = dyno.mix(rgb, parts.outputs.rgb, isDbg(2));                       // mode 2: natural colours
    rgb = dyno.mix(rgb, dyno.mix(parts.outputs.rgb, c(1, 0, 1), weakF), isDbg(1)); // mode 1: weak -> magenta
    rgb = dyno.mix(rgb, dyno.mix(c(0, 0, 1), c(1, 0, 0), weakF), isDbg(3));        // mode 3: weak red, strong blue
    const keep = dyno.mix(F(1), dyno.sub(F(1), weakF), isDbg(2));           // mode 2: strong splats get opacity 0
    const opacity = dyno.mul(parts.outputs.opacity, keep);
    return { gsplat: dyno.combineGsplat({ gsplat: gsplat!, rgb, opacity }) };
  });

  const mesh = new SplatMesh({ url: dir + "scene.spz", objectModifier: modifier });
  mesh.objectModifier = modifier;
  mesh.updateGenerator();
  threeScene.add(mesh);
  await mesh.initialized;
  A.splats = mesh.numSplats;
  A.nBundle = N;
  let faded = 0;
  const countWeak = () => { let n = 0; for (let i = 0; i < N; i++) if (sup[i] < minViews || sup[N + i] < minSpread) n++; return n / N; };
  A.fadedShare = countWeak();

  // order check: Spark's splat i must be the PLY record i (support.bin is in PLY order)
  const head = new Uint8Array(await (await fetch(dir + "scene.ply", { headers: { Range: "bytes=0-4095" } })).arrayBuffer());
  const hdrEnd = new TextDecoder().decode(head).indexOf("end_header\n") + 11;
  const nProps = (new TextDecoder().decode(head.slice(0, hdrEnd)).match(/property float/g) || []).length;
  const stride = nProps * 4;
  let maxErr = 0;
  for (const i of [0, 1, 1000, 123456, N - 1]) {
    const r = await (await fetch(dir + "scene.ply", { headers: { Range: `bytes=${hdrEnd + i * stride}-${hdrEnd + i * stride + 11}` } })).arrayBuffer();
    const f = new Float32Array(r.slice(0, 12));
    const c = mesh.packedSplats!.getSplat(i).center;
    maxErr = Math.max(maxErr, Math.abs(c.x - f[0]), Math.abs(c.y - f[1]), Math.abs(c.z - f[2]));
  }
  A.orderCheckMaxErr = maxErr;

  // ---- filmed path as a line + camera ----
  const c2w = (m: number[][]) => new THREE.Matrix4().set(...(m.flat() as [number, number, number, number, number, number, number, number, number, number, number, number, number, number, number, number]));
  const flip = new THREE.Matrix4().makeScale(1, -1, -1); // colmap camera (y down, z fwd) -> three camera (y up, -z fwd)
  const camPos = (scene.cameras as { c2w: number[][] }[]).map((c) => new THREE.Vector3().setFromMatrixPosition(c2w(c.c2w)));
  const camQuat = (scene.cameras as { c2w: number[][] }[]).map((c) => { const q = new THREE.Quaternion(); c2w(c.c2w).multiply(flip).decompose(new THREE.Vector3(), q, new THREE.Vector3()); return q; });
  const pts = camPos;
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xffd400 }));
  threeScene.add(line);
  const fovPhoto = 2 * Math.atan(scene.image.height / 2 / scene.K[1][1]) * 180 / Math.PI;
  camera.fov = EXPLORE_FOV; camera.updateProjectionMatrix();
  const setFov = (f: number) => { camera.fov = f; camera.updateProjectionMatrix(); };

  // ---- constants from the bundle (placeholders are named in docs/ and the step report) ----
  const spacing: number = scene.median_spacing;
  // Round 3: `walk === false` (no floor found under the filmed path, or an eye plane outside the grid) = fly only, with a notice.
  // Older bundles have no `walk` field and keep walking.
  const canWalk: boolean = scene.walk !== false && scene.ground_height != null && scene.eye_height != null;
  const eyeH: number = canWalk ? scene.eye_height : 0, groundH: number = canWalk ? scene.ground_height : 0;
  const planeH = groundH + eyeH; // height along `up` of the walking eye plane
  const R = BODY_RADIUS_SPACINGS * spacing;
  const WALK_SPEED = WALK_SPACINGS_PER_S * spacing;
  const col = scene.collision;
  const grid = new Uint8Array(await (await fetch(dir + col.file)).arrayBuffer());
  const [nx, ny, nz] = col.shape as number[];
  const org = new THREE.Vector3(...(col.origin as [number, number, number])), cell: number = col.cell;
  const solid = (ix: number, iy: number, iz: number) => {
    if (ix < 0 || iy < 0 || iz < 0 || ix >= nx || iy >= ny || iz >= nz) return false;
    const k = (ix * ny + iy) * nz + iz; return ((grid[k >> 3] >> (k & 7)) & 1) === 1;
  };
  const hOf = (p: THREE.Vector3) => p.dot(up);

  // ---- movement state ----
  const ypr = {
    yaw: 0, pitch: 0, right: new THREE.Vector3(), fwd0: new THREE.Vector3(),
    basis() {
      this.right.set(1, 0, 0); if (Math.abs(up.dot(this.right)) > 0.9) this.right.set(0, 0, 1);
      this.right.addScaledVector(up, -up.dot(this.right)).normalize(); this.fwd0.crossVectors(up, this.right).normalize();
    },
    sync() { // derive yaw/pitch from the camera's current look direction
      this.basis(); const f = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
      this.pitch = Math.asin(THREE.MathUtils.clamp(f.dot(up), -1, 1));
      const h = f.addScaledVector(up, -f.dot(up)).normalize();
      this.yaw = Math.atan2(h.dot(this.right), h.dot(this.fwd0));
    },
    heading() { return this.fwd0.clone().multiplyScalar(Math.cos(this.yaw)).addScaledVector(this.right, Math.sin(this.yaw)); },
    apply() {
      const f = this.heading().multiplyScalar(Math.cos(this.pitch)).addScaledVector(up, Math.sin(this.pitch));
      camera.lookAt(camera.position.clone().add(f));
    },
  };
  ypr.basis();
  const setCamera = (m: number[][], offUp = 0) => {
    const M = c2w(m).multiply(flip);
    M.decompose(camera.position, camera.quaternion, new THREE.Vector3());
    camera.position.addScaledVector(up, offUp);
    ypr.sync();
  };

  let moveMode: "walk" | "fly" = canWalk ? "walk" : "fly";
  const notice = document.createElement("div");
  notice.id = "notice";
  notice.style.cssText = "position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:2;font:13px/1.4 ui-monospace,monospace;color:#e8e8e8;background:#0009;padding:5px 12px;border-radius:4px;pointer-events:none";
  notice.textContent = canWalk ? "" : "No floor was filmed here: flying";
  notice.style.display = canWalk ? "none" : "block";
  document.body.appendChild(notice);
  let simClock = 0, lastCollide = -1e9;
  // vertical column of spheres from step height above ground to just above the eye: low things are stepped over
  const sphereH: number[] = [];
  for (let h = groundH + STEP_FRAC * eyeH + R; h < planeH + R; h += 0.6 * R) sphereH.push(h);
  sphereH.push(planeH);
  const tmp = new THREE.Vector3(), cp = new THREE.Vector3(), v = new THREE.Vector3();
  /** Push `pos` (horizontal, on the walking plane) out of solid cells; returns true if it moved. */
  const pushOut = (pos: THREE.Vector3): boolean => {
    let hit = false;
    for (let it = 0; it < 4; it++) {
      let moved = false;
      for (const h of sphereH) {
        tmp.copy(pos).addScaledVector(up, h - hOf(pos)); // same horizontal position, height h
        const i0 = Math.floor((tmp.x - R - org.x) / cell), i1 = Math.floor((tmp.x + R - org.x) / cell);
        const j0 = Math.floor((tmp.y - R - org.y) / cell), j1 = Math.floor((tmp.y + R - org.y) / cell);
        const k0 = Math.floor((tmp.z - R - org.z) / cell), k1 = Math.floor((tmp.z + R - org.z) / cell);
        for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) for (let k = k0; k <= k1; k++) {
          if (!solid(i, j, k)) continue;
          cp.set(Math.min(Math.max(tmp.x, org.x + i * cell), org.x + (i + 1) * cell),
                 Math.min(Math.max(tmp.y, org.y + j * cell), org.y + (j + 1) * cell),
                 Math.min(Math.max(tmp.z, org.z + k * cell), org.z + (k + 1) * cell));
          v.copy(tmp).sub(cp);
          const dy = v.dot(up);
          v.addScaledVector(up, -dy); // horizontal part
          const hl = v.length(), hr2 = R * R - dy * dy;
          if (hr2 <= 0) continue;
          const hr = Math.sqrt(hr2);
          if (hl >= hr) continue;
          if (hl < 1e-6) { // centre inside the cell column: push back along the way we came is unknown; use away-from-cell-centre
            v.set(org.x + (i + .5) * cell, org.y + (j + .5) * cell, org.z + (k + .5) * cell).sub(tmp); v.addScaledVector(up, -v.dot(up));
            if (v.lengthSq() < 1e-12) continue;
            v.normalize().multiplyScalar(-1); pos.addScaledVector(v, hr);
          } else pos.addScaledVector(v, (hr - hl) / hl);
          moved = true; hit = true;
        }
      }
      if (!moved) break;
    }
    return hit;
  };
  /** Move on the walking plane by `delta`, sub-stepped so it cannot tunnel; slides along walls. */
  const walkMove = (delta: THREE.Vector3) => {
    const n = Math.max(1, Math.ceil(delta.length() / (0.25 * R)));
    const d = delta.clone().divideScalar(n);
    for (let s = 0; s < n; s++) { camera.position.add(d); if (pushOut(camera.position)) lastCollide = simClock; }
    camera.position.addScaledVector(up, planeH - hOf(camera.position));
  };

  // ---- photo overlay + snap ----
  const photo = document.getElementById("photo") as HTMLImageElement;
  let snapped = false, snapIdx = -1, photoAlpha = 0, photoTarget = 0, photoForce: number | null = null;
  let anim: { t: number; dur: number; p0: THREE.Vector3; q0: THREE.Quaternion; f0: number; p1: THREE.Vector3; q1: THREE.Quaternion; f1: number; then?: () => void } | null = null;
  const nearest = (p: THREE.Vector3) => { let b = 0, bd = 1e30; camPos.forEach((c, i) => { const d = c.distanceToSquared(p); if (d < bd) { bd = d; b = i; } }); return { i: b, d: Math.sqrt(bd) }; };
  const layoutPhoto = () => { const h = innerHeight, w = h * (scene.image.width / scene.image.height); photo.style.height = h + "px"; photo.style.width = w + "px"; photo.style.left = (innerWidth - w) / 2 + "px"; };
  layoutPhoto(); addEventListener("resize", layoutPhoto);
  const photoRect = () => { const h = innerHeight, w = h * (scene.image.width / scene.image.height); return { x: (innerWidth - w) / 2, y: 0, w, h }; };
  const showPhoto = async (i: number) => {
    const name = String(i).padStart(4, "0") + ".jpg";
    if (!photo.src.endsWith(name)) { photo.src = dir + "frames/" + name; try { await photo.decode(); } catch { /* shown anyway */ } }
    photoTarget = 1;
  };
  const startAnim = (i: number, instant: boolean) => {
    snapped = true; snapIdx = i; photoTarget = 0;
    const done = () => { camera.position.copy(camPos[i]); camera.quaternion.copy(camQuat[i]); setFov(fovPhoto); showPhoto(i); };
    if (instant) { anim = null; done(); photoAlpha = 0; return; }
    anim = { t: 0, dur: SNAP_S, p0: camera.position.clone(), q0: camera.quaternion.clone(), f0: camera.fov, p1: camPos[i].clone(), q1: camQuat[i].clone(), f1: fovPhoto, then: () => showPhoto(i) };
  };
  // "nearest filmed camera" for F: one formula, position AND viewing direction:
  //   cost(i) = |p - c_i| / median_spacing + angle(look, look_i)[deg] / 10 (SNAP_ANGLE_DEG_PER_SPACING) ; F picks the argmin.
  const camFwd = camQuat.map((qq) => new THREE.Vector3(0, 0, -1).applyQuaternion(qq));
  const nearestFilmed = (p: THREE.Vector3, look: THREE.Vector3) => {
    let b = 0, bc = 1e30;
    for (let i = 0; i < camPos.length; i++) {
      const ang = Math.acos(THREE.MathUtils.clamp(look.dot(camFwd[i]), -1, 1)) * 180 / Math.PI;
      const cost = camPos[i].distanceTo(p) / spacing + ang / SNAP_ANGLE_DEG_PER_SPACING;
      if (cost < bc) { bc = cost; b = i; }
    }
    return { i: b, cost: bc };
  };
  const lookDir = () => new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
  const snap = (i?: number, instant = false) => { const k = i ?? nearestFilmed(camera.position, lookDir()).i; startAnim(k, instant); return k; };
  const step = (d: number) => { const k = THREE.MathUtils.clamp((snapped ? snapIdx : nearestFilmed(camera.position, lookDir()).i) + d, 0, camPos.length - 1); startAnim(k, false); return k; };
  const unsnap = () => {
    if (!snapped) return;
    snapped = false; anim = null; photoTarget = 0;
    setFov(EXPLORE_FOV); ypr.sync();
    if (moveMode === "walk") camera.position.addScaledVector(up, planeH - hOf(camera.position));
  };
  const setModeMove = (m: "walk" | "fly") => { if (m === "walk" && !canWalk) m = "fly"; moveMode = m; if (m === "walk") camera.position.addScaledVector(up, planeH - hOf(camera.position)); };
  const teleport = (p: number[], yaw: number, pitch: number) => {
    unsnap(); camera.position.set(p[0], p[1], p[2]); ypr.yaw = yaw; ypr.pitch = pitch;
    if (moveMode === "walk") { camera.position.addScaledVector(up, planeH - hOf(camera.position)); pushOut(camera.position); }
    ypr.apply();
  };

  const MOVE_KEYS = ["KeyW", "KeyA", "KeyS", "KeyD", "KeyQ", "KeyE", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"];
  const keys = new Set<string>();
  const setMode = (m: string) => { A.mode = m; honest.value = m === "honest" ? 1 : 0; mesh.updateGenerator(); };
  const setDebug = (k: number) => { debugU.value = k; mesh.updateGenerator(); };
  const setRule = (mv: number, ms: number) => { minViews = mv; minSpread = ms; minViewsU.value = mv; minSpreadU.value = ms; A.fadedShare = countWeak(); mesh.updateGenerator(); };
  addEventListener("keydown", (e) => {
    if (STUDY && e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey && e.code === "KeyP") { e.preventDefault(); studyPost({ type: "stop_key" }); return; }
    keys.add(e.code);
    if (e.code === "KeyH") setMode(A.mode === "raw" ? "honest" : "raw");
    else if (e.code === "KeyM") setModeMove(moveMode === "walk" ? "fly" : "walk");
    else if (e.code === "KeyF") snap();
    else if (e.code === "BracketLeft") step(-1);
    else if (e.code === "BracketRight") step(1);
    else if (MOVE_KEYS.includes(e.code)) unsnap();
  });
  addEventListener("keyup", (e) => keys.delete(e.code));
  let drag = false;
  renderer.domElement.addEventListener("pointerdown", () => (drag = true));
  addEventListener("pointerup", () => (drag = false));
  addEventListener("pointermove", (e) => { if (!drag) return; unsnap(); ypr.yaw -= e.movementX * 0.004; ypr.pitch = THREE.MathUtils.clamp(ypr.pitch - e.movementY * 0.004, -1.5, 1.5); });

  const fwd = new THREE.Vector3(), side = new THREE.Vector3(), mv = new THREE.Vector3();
  /** One simulation step: dt seconds with the given held keys. Used by the frame loop and by api.sim (fixed dt). */
  const update = (dt: number, held: Set<string>, tdt = dt) => { // dt: movement step (clamped); tdt: wall time for the snap / fade clocks
    simClock += dt;
    if (anim) {
      anim.t += tdt; const u = Math.min(1, anim.t / anim.dur), s = u * u * (3 - 2 * u);
      camera.position.lerpVectors(anim.p0, anim.p1, s); camera.quaternion.slerpQuaternions(anim.q0, anim.q1, s); setFov(anim.f0 + (anim.f1 - anim.f0) * s);
      if (u >= 1) { const f = anim.then; anim = null; f && f(); }
    }
    if (!snapped) {
      ypr.apply();
      const fast = held.has("ShiftLeft") ? 3 : 1;
      const f = (held.has("KeyW") || held.has("ArrowUp") ? 1 : 0) - (held.has("KeyS") || held.has("ArrowDown") ? 1 : 0);
      const r = (held.has("KeyD") || held.has("ArrowRight") ? 1 : 0) - (held.has("KeyA") || held.has("ArrowLeft") ? 1 : 0);
      if (moveMode === "walk") {
        fwd.copy(ypr.heading()); side.crossVectors(fwd, up).normalize();
        mv.set(0, 0, 0).addScaledVector(fwd, f).addScaledVector(side, r);
        if (mv.lengthSq() > 0) walkMove(mv.normalize().multiplyScalar(WALK_SPEED * fast * dt));
      } else {
        const sp = fast * 0.6 * dt * (scene.mean_dist_splat_to_path_centroid / 3);
        camera.getWorldDirection(fwd); side.crossVectors(fwd, up).normalize();
        camera.position.addScaledVector(fwd, f * sp).addScaledVector(side, r * sp);
        if (held.has("KeyE")) camera.position.addScaledVector(up, sp);
        if (held.has("KeyQ")) camera.position.addScaledVector(up, -sp);
      }
    }
    const rate = tdt / FADE_S;
    photoAlpha = photoTarget > photoAlpha ? Math.min(photoTarget, photoAlpha + rate) : Math.max(photoTarget, photoAlpha - 2.5 * rate);
  };
  const stateOf = () => {
    const n = nearest(camera.position);
    return { position: camera.position.toArray(), yaw: ypr.yaw, pitch: ypr.pitch, nearestCamera: n.i, nearestDistance: n.d, nearestDistanceSpacings: n.d / spacing,
      mode: A.mode, moveMode, snapped, snapIndex: snapIdx, photoAlpha: photoForce ?? photoAlpha, collided: simClock - lastCollide < 0.5, height: hOf(camera.position) - groundH, photoRect: photoRect() };
  };
  const pathCentroid = camPos.reduce((s, p) => s.add(p), new THREE.Vector3()).divideScalar(camPos.length);
  (window as any).__afterframeApi = {
    setMode, setModeMove, snap, step, teleport, state: stateOf, setDebug, setRule, nearestFilmed: (p: number[], look: number[]) => nearestFilmed(new THREE.Vector3(...(p as [number, number, number])), new THREE.Vector3(...(look as [number, number, number])).normalize()),
    lookDir: () => lookDir().toArray(),
    resize: (w: number, h: number) => { renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix(); },
    drawDirect: () => { ypr.apply(); renderer.render(threeScene, camera); }, // test hook: draw now, from the current pose
    /** Finished-frame timing: n renders in a tight loop (no requestAnimationFrame, so no vsync), each followed by a 1-pixel readPixels that
     *  forces the GPU to complete it. The camera turns 0.2 deg per frame so the sort keeps working. Returns ms per frame. */
    bench: (n: number) => {
      const gl = renderer.getContext(); const px = new Uint8Array(4); const y0 = ypr.yaw; const t = performance.now();
      for (let k = 0; k < n; k++) { ypr.yaw = y0 + k * 0.0035; ypr.apply(); renderer.render(threeScene, camera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
      ypr.yaw = y0; ypr.apply();
      return (performance.now() - t) / n;
    },
    setSplatCount: (k: number) => { const pk = mesh.packedSplats as any; pk.numSplats = k; (mesh as any).numSplats && 0; mesh.updateGenerator(); return mesh.numSplats; },
    pause: (b: boolean) => { A.paused = b; },
    setPathLine: (on: boolean) => { line.visible = on; }, // the yellow filmed-path line must be off for any pixel measurement
    /** Classify mode (debug 3) must be on and the background black. Draws now and reads the whole canvas: R = weight of weak splats, B = weight of strong ones.
     *  A pixel is "weak" when the splats cover it (R+B >= 0.5) and weak splats give at least half of that (R >= 0.5 (R+B)); "strong" when they give at most 5%. */
    measure: () => {
      ypr.apply(); renderer.render(threeScene, camera);
      const gl = renderer.getContext(); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight; const px = new Uint8Array(w * h * 4);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
      let weak = 0, strong = 0, covered = 0;
      for (let i = 0; i < px.length; i += 4) { const r = px[i], b = px[i + 2], t = r + b; if (t >= 127.5) { covered++; if (r >= 0.5 * t) weak++; else if (r <= 0.05 * t) strong++; } }
      return { weakShare: weak / (w * h), strongShare: strong / (w * h), coveredShare: covered / (w * h) };
    },
    setPhotoAlpha: (a: number | null) => { photoForce = a; }, // test hook: pin the overlay (0 = render only, 1 = photo)
    sim: (heldKeys: string[], seconds: number, dt = 1 / 60, every = 30) => { // fixed-dt simulated time, no real clock
      const held = new Set(heldKeys); const out: number[][] = []; let ever = false; const n = Math.round(seconds / dt);
      for (let i = 0; i < n; i++) { update(dt, held); ever ||= simClock - lastCollide < dt * 1.5; if (i % every === 0) out.push([...camera.position.toArray(), simClock]); }
      return { samples: out, collidedEver: ever, final: camera.position.toArray() };
    },
    steer: (target: number[], maxSeconds: number, tol: number, dt = 1 / 60) => { // walk toward a point until within tol (horizontal) or time is up; reports the longest stall
      const tg = new THREE.Vector3(...(target as [number, number, number])); let stuckMax = 0, stuck = 0, t = 0; let prev = camera.position.clone();
      while (t < maxSeconds) {
        const d = tg.clone().sub(camera.position); d.addScaledVector(up, -d.dot(up));
        if (d.length() < tol) break;
        d.normalize(); ypr.yaw = Math.atan2(d.dot(ypr.right), d.dot(ypr.fwd0)); ypr.pitch = 0;
        update(dt, new Set(["KeyW"])); t += dt;
        if (camera.position.distanceTo(prev) < 0.2 * WALK_SPEED * dt) stuck += dt; else stuck = 0;
        stuckMax = Math.max(stuckMax, stuck); prev.copy(camera.position);
      }
      const d = tg.clone().sub(camera.position); d.addScaledVector(up, -d.dot(up));
      return { reached: d.length() < tol, seconds: t, stuckMax, remaining: d.length() };
    },
    info: () => ({ canWalk, spacing, eyeH, groundH, planeH, R, walkSpeed: WALK_SPEED, pathCentroid: pathCentroid.toArray(), cell, up: up.toArray(), nCameras: camPos.length, camPos: camPos.map((p) => p.toArray()), camYaws: camQuat.map((q) => { const f = new THREE.Vector3(0, 0, -1).applyQuaternion(q); f.addScaledVector(up, -f.dot(up)).normalize(); return Math.atan2(f.dot(ypr.right), f.dot(ypr.fwd0)); }), spheres: sphereH.length }),
    solidAt: (p: number[]) => solid(Math.floor((p[0] - org.x) / cell), Math.floor((p[1] - org.y) / cell), Math.floor((p[2] - org.z) / cell)), nSolid: () => { let c = 0; for (let i = 0; i < nx * ny * nz; i++) c += (grid[i >> 3] >> (i & 7)) & 1; return c; },
    yawToward: (target: number[]) => { const d = new THREE.Vector3(...(target as [number, number, number])).sub(camera.position); d.addScaledVector(up, -d.dot(up)).normalize(); return Math.atan2(d.dot(ypr.right), d.dot(ypr.fwd0)); },
    gotoCamera: (i: number, offUp = 0) => { unsnap(); setCamera(scene.cameras[i].c2w, offUp); },
    offPath: (i: number, d: number) => { unsnap(); setCamera(scene.cameras[i].c2w); const sd = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion); camera.position.addScaledVector(sd, d); },
    pathLength: () => pts.reduce((s, p, k) => s + (k ? p.distanceTo(pts[k - 1]) : 0), 0),
    nCameras: pts.length, setPose: (p: number[], yaw: number, pitch: number) => { camera.position.set(p[0], p[1], p[2]); ypr.yaw = yaw; ypr.pitch = pitch; },
  };
  // start on the first filmed camera (walk mode: on the eye plane)
  setCamera(scene.cameras[0].c2w); setFov(EXPLORE_FOV);
  if (canWalk) camera.position.addScaledVector(up, planeH - hOf(camera.position));

  const t0 = performance.now(); let last = t0; const stamps: number[] = [];
  renderer.setAnimationLoop((now) => {
    const wall = Math.min(0.5, (now - last) / 1000), dt = Math.min(0.1, wall); last = now;
    update(dt, keys, wall);
    const pa = photoForce ?? photoAlpha;
    photo.style.opacity = String(pa); photo.style.display = pa > 0.001 ? "block" : "none";
    if (!A.paused) renderer.render(threeScene, camera);
    if (q.get("sync") === "1") renderer.getContext().finish(); // block until the GPU is done, so fps is not just rAF rate
    stamps.push(now); while (stamps.length > 1 && now - stamps[0] > 2000) stamps.shift();
    A.fps = stamps.length > 1 ? ((stamps.length - 1) * 1000) / (now - stamps[0]) : 0;
    const showing = snapped && pa > 0.5;
    const readout = `fps ${A.fps.toFixed(1)}   splats ${A.splats.toLocaleString()}   view ${A.mode}${A.mode === "honest" ? ` (faded ${(A.fadedShare * 100).toFixed(1)}%)` : ""}   move ${moveMode}` +
      (showing ? `   real photo ${String(snapIdx).padStart(4, "0")}` : "") + `\n`;
    hud.textContent = (STUDY ? "" : readout) + (scene.range ? `range: ${scene.range.band_deg} deg off the filmed path (${scene.range.source})` : "range: not measured yet") +
      `\nH raw/honest · M walk/fly · F snap to real photo · [ ] prev/next filmed frame · drag look · WASD move · shift fast` + (moveMode === "fly" ? " · QE down/up" : "");
    if (STUDY && !studyPosted.ready && !studyPosted.error && !A.paused && A.splats > 0) { studyPosted.ready = true; studyPost({ type: "ready" }); }
  });
  if (q.get("mode") === "honest") setMode("honest");
  A.ready = true;
}
main().catch((e) => { hud.textContent = "ERROR " + e; (window as any).__afterframe.error = String(e); console.error(e); studyError(String(e)); });
