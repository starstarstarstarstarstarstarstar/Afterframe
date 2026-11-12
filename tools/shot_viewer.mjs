// Playwright driver for the viewer checks (steps 17 and 25). Usage:
//   BUNDLE=bundle_garden_30k OUT=runs/viewer25 [PORT=5391] node tools/shot_viewer.mjs snap|honest|bench|snapf|collide|shots|keys|round3
// round3 (step 53) = the four pictures per bundle: 1 start view, 2 after 20 spacings of W, 3 after a 90 degree turn, 4 fly mode from the same spot
// snap = Part B native-scale PNGs; honest = Part C search + shots; bench = Part D; snapf = Part E; (old: fps, shots, keys)
// playwright-core + chromium come from the shared scratch install (see docs/PINS.md / step 10 report). Windows open in the agent screen
// (DISPLAY comes from the environment file; never set it here).
import { createRequire } from "node:module";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const BUNDLE = process.env.BUNDLE || "bundle";
const shots = (process.env.OUT || "/home/star/Projects/Afterframe/runs/bundle_garden/shots17") + "/";
const cmd = process.argv[2] || "shots";
// native scale for the 1297 x 840 scene photos (snap / honest); 1920 x 1080 for the frame-rate bench
const [W, H] = cmd === "bench" ? [1920, 1080] : (cmd === "shots" || cmd === "keys" || cmd === "collide" || cmd === "fps") ? [1600, 900] : [1297, 840];
import { mkdirSync, writeFileSync } from "node:fs";
mkdirSync(shots, { recursive: true });
const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist", "--disable-frame-rate-limit", "--disable-gpu-vsync"] });
const p = await b.newPage({ viewport: { width: W, height: H } });
p.setDefaultTimeout(Number(process.env.SHOT_TIMEOUT_MS || 30000)); // under load a screenshot can take > 30 s
p.on("pageerror", (e) => console.log("pageerror", String(e).slice(0, 300)));
await p.goto("http://127.0.0.1:" + (process.env.PORT || 5391) + "/?bundle=" + BUNDLE + (cmd === "fps" ? "&sync=1" : "") + (process.env.PR ? "&pr=" + process.env.PR : ""));
await p.waitForFunction(() => window.__afterframe && (window.__afterframe.ready || window.__afterframe.error), null, { timeout: 180000 });
const err = await p.evaluate(() => window.__afterframe.error); if (err) { console.log("ERROR", err); await b.close(); process.exit(1); }
const ev = (s) => p.evaluate(s);
const hud = (on) => ev(`document.getElementById("hud").style.display="${on ? "block" : "none"}"`);
const photoLoaded = () => p.waitForFunction(() => { const i = document.getElementById("photo"); return i.complete && i.naturalWidth > 0; });
const out = {};
if (["snap", "honest", "bench"].includes(cmd)) await ev(`__afterframeApi.setPathLine(false)`); // the yellow path line would contaminate every pixel measurement
if (cmd === "snap") {
  const idx = [0, 30, 60, 90, 120, 150];
  await hud(false);
  for (const i of idx) {
    const j = (i + 10) % 161;
    await ev(`__afterframeApi.setMode("raw"); __afterframeApi.setPhotoAlpha(0); __afterframeApi.snap(${i}, true)`);
    await p.waitForTimeout(1800);
    const r = await ev(`__afterframeApi.state().photoRect`);
    const clip = { x: Math.round(r.x), y: 0, width: Math.round(r.w), height: Math.round(r.h) };
    await p.screenshot({ path: `${shots}render_${i}.png`, clip });
    await ev(`__afterframeApi.setPhotoAlpha(1)`); await photoLoaded(); await p.waitForTimeout(500);
    await p.screenshot({ path: `${shots}photo_${i}.png`, clip });
    await ev(`__afterframeApi.setPhotoAlpha(0); __afterframeApi.snap(${j}, true)`); await p.waitForTimeout(500);
    await ev(`__afterframeApi.setPhotoAlpha(1)`); await photoLoaded(); await p.waitForTimeout(500);
    // the photo of frame j drawn on the same rectangle
    await p.screenshot({ path: `${shots}photo_${i}_plus10.png`, clip });
    console.log("snap", i, JSON.stringify(clip));
  }
}
if (cmd === "collide") {
  const info = await ev(`__afterframeApi.info()`);
  out.info = { spacing: info.spacing, eyeH: info.eyeH, groundH: info.groundH, R: info.R, walkSpeed: info.walkSpeed, spheres: info.spheres, cell: info.cell };
  const c = info.pathCentroid, start = info.camPos[0];
  const run = async (mode) => {
    await ev(`__afterframeApi.setModeMove("${mode}")`);
    await ev(`__afterframeApi.teleport(${JSON.stringify(start)}, 0, 0)`);
    const yaw = await ev(`__afterframeApi.yawToward(${JSON.stringify(c)})`);
    await ev(`__afterframeApi.teleport(${JSON.stringify(start)}, ${yaw}, 0)`);
    const s0 = await ev(`__afterframeApi.state()`);
    const r = await ev(`__afterframeApi.sim(["KeyW"], 5)`);
    const s1 = await ev(`__afterframeApi.state()`);
    const horiz = (a) => { const up = info.up; const d = a.map((v, k) => v - c[k]); const h = d[0] * up[0] + d[1] * up[1] + d[2] * up[2]; return Math.hypot(...d.map((v, k) => v - h * up[k])); };
    const d0 = horiz(s0.position), d1 = horiz(s1.position);
    // positions over the last 2 s: did it stop?
    const tail = r.samples.slice(-4).map((s) => s.slice(0, 3));
    const move = Math.hypot(...tail[3].map((v, k) => v - tail[0][k]));
    return { mode, startDistToCentreUnits: d0, endDistToCentreUnits: d1, passedCentre: d1 < 0.3 * d0 && false, lastSecondMove: move, collidedEver: r.collidedEver, stateCollided: s1.collided, samples: r.samples.map((s) => [+horiz(s.slice(0, 3)).toFixed(3), +s[3].toFixed(2)]) };
  };
  out.walk = await run("walk"); out.fly = await run("fly");
  // walk the first 30 filmed camera positions in order
  await ev(`__afterframeApi.setModeMove("walk")`);
  await ev(`__afterframeApi.teleport(${JSON.stringify(info.camPos[0])}, 0, 0)`);
  const legs = [];
  for (let i = 1; i < 30; i++) legs.push(await ev(`__afterframeApi.steer(${JSON.stringify(info.camPos[i])}, 12, ${0.5 * info.spacing})`));
  out.pathWalk = { legs: legs.length, reachedAll: legs.every((l) => l.reached), worstStall: Math.max(...legs.map((l) => l.stuckMax)), totalSeconds: legs.reduce((s, l) => s + l.seconds, 0), failed: legs.map((l, k) => ({ k: k + 1, ...l })).filter((l) => !l.reached || l.stuckMax > 1) };
}
if (cmd === "shots") {
  const info = await ev(`__afterframeApi.info()`);
  const shot = async (name) => { await p.waitForTimeout(2500); await p.screenshot({ path: shots + name }); out[name] = await ev(`__afterframeApi.state()`); };
  await ev(`__afterframeApi.setMode("raw"); __afterframeApi.setModeMove("walk")`);
  await ev(`__afterframeApi.teleport(${JSON.stringify(info.camPos[0])}, ${info.camYaws[0]}, 0)`);
  await shot("s1_walk_start.png");
  await ev(`__afterframeApi.snap(40)`); await p.waitForTimeout(2500); await shot("s2_snapped_photo.png");
  await ev(`__afterframeApi.setPhotoAlpha(0)`); await shot("s3_snapped_photo_hidden.png"); await ev(`__afterframeApi.setPhotoAlpha(null)`);
  // a view that is really ~2 camera spacings from the NEAREST filmed camera: slide sideways from camera 40 (either side, growing distance) until it is
  const off = await ev(`(() => { const A = __afterframeApi; for (const sgn of [1, -1]) for (let d = 1; d < 12; d += 0.25) { A.offPath(40, sgn * d * A.info().spacing); const s = A.state(); if (s.nearestDistanceSpacings >= 2.0) return { sgn, d, nd: s.nearestDistanceSpacings }; } return null; })()`);
  out.offPathChoice = off;
  await ev(`__afterframeApi.setModeMove("fly")`);
  await ev(`__afterframeApi.setMode("honest")`); await shot("s4_off2sp_honest.png");
  await ev(`__afterframeApi.setMode("raw")`); await shot("s5_off2sp_raw.png");
}
if (cmd === "keys") { // real key events: F snap, ] next, W leaves the photo, M toggles
  const S = async () => { const s = await ev(`__afterframeApi.state()`); return { snapped: s.snapped, idx: s.snapIndex, alpha: +s.photoAlpha.toFixed(2), moveMode: s.moveMode, near: s.nearestCamera }; };
  await ev(`__afterframeApi.teleport(__afterframeApi.info().camPos[20], 0.3, 0)`);
  await p.keyboard.press("f"); await p.waitForTimeout(300); out.f_mid = await S(); await p.waitForTimeout(1800); out.f_after = await S();
  await p.keyboard.press("]"); await p.waitForTimeout(2200); out.next = await S();
  await p.keyboard.press("["); await p.keyboard.press("["); await p.waitForTimeout(2200); out.prev2 = await S();
  await p.keyboard.down("w"); await p.waitForTimeout(150); out.w_down = await S(); await p.waitForTimeout(700); out.w_later = await S(); await p.keyboard.up("w");
  await p.keyboard.press("m"); out.m = await S();
}
if (cmd === "fps") {
  await ev(`__afterframeApi.gotoCamera(0)`);
  for (const mode of ["raw", "honest"]) {
    await ev(`__afterframeApi.setMode("${mode}")`); await p.waitForTimeout(4000); out["fps_" + mode + "_1"] = await ev("window.__afterframe.fps");
    await p.waitForTimeout(3000); out["fps_" + mode + "_2"] = await ev("window.__afterframe.fps");
  }
  out.gpuBusy = "see queue ledger";
}

if (cmd === "honest") { // Part C: pose search (fixed list), then six poses x {raw, raw again, honest, classify, magenta, weak only}
  await hud(false);
  const info = await ev(`__afterframeApi.info()`);
  // six fixed looking directions at every camera place: (yaw offset from "outward" in degrees, pitch in degrees). outward = away from the path centroid.
  const SORT_MS = Number(process.env.SORT_MS || 200);
  const DIRS = [[0, 0], [0, -35], [0, 35], [90, 0], [-90, 0], [0, 70]];
  const R = Math.PI / 180;
  const API = `__afterframeApi`;
  await ev(`${API}.setModeMove("fly"); ${API}.resize(640, 360); ${API}.setDebug(3)`); await p.waitForTimeout(3000);
  await ev(`${API}.pause(true)`); // search: the page loop is paused; each pose = one kick render, a wait for the sort, one measuring render
  const rows = [];
  for (let i = 0; i < info.nCameras; i++) {
    
    // yawToward uses the CURRENT camera position: place the camera first
    await ev(`${API}.teleport(${JSON.stringify(info.camPos[i])}, 0, 0)`);
    const yawOut = (await ev(`${API}.yawToward(${JSON.stringify(info.pathCentroid)})`)) + Math.PI;
    for (const [dy, dp] of DIRS) {
      await ev(`${API}.teleport(${JSON.stringify(info.camPos[i])}, ${yawOut + dy * R}, ${dp * R})`);
      await ev(`${API}.drawDirect()`); await p.waitForTimeout(SORT_MS);
      const m = await ev(`${API}.measure()`);
      rows.push({ cam: i, yawDeg: Math.round((yawOut + dy * R) / R), dy, dp, ...m });
    }
    if (i % 20 === 0) console.log("searched", i, rows[rows.length - 1].weakShare);
  }
  writeFileSync(shots + "search.json", JSON.stringify({ dirs: DIRS, rows }));
  const top = [...rows].sort((a, b) => b.weakShare - a.weakShare).slice(0, 3);
  out.top = top;
  await ev(`${API}.pause(false)`);
  const onPath = [20, 80, 140].map((i) => ({ cam: i }));
  await ev(`${API}.resize(1297, 840); ${API}.setDebug(0)`);
  const poses = [...top.map((t, k) => ({ name: `hi${k}`, kind: "search", ...t })), ...onPath.map((t, k) => ({ name: `on${k}`, kind: "onpath", ...t }))];
  const shotRaw = async (nm) => { await p.waitForTimeout(1500); await p.screenshot({ path: shots + nm + ".png" }); };
  const setPose = async (q) => {
    if (q.kind === "search") await ev(`${API}.teleport(${JSON.stringify(info.camPos[q.cam])}, ${q.yawDeg * R}, ${q.dp * R})`);
    else await ev(`${API}.gotoCamera(${q.cam})`);
  };
  for (const q of poses) {
    await setPose(q);
    await ev(`${API}.setMode("raw"); ${API}.setDebug(0)`); await shotRaw(`${q.name}_raw`); await shotRaw(`${q.name}_raw2`);
    await ev(`${API}.setMode("honest")`); await shotRaw(`${q.name}_honest`);
    await ev(`${API}.setMode("raw"); ${API}.setDebug(3)`); await shotRaw(`${q.name}_class`);
    await ev(`${API}.setDebug(1)`); await shotRaw(`${q.name}_magenta`);
    await ev(`${API}.setDebug(2)`); await shotRaw(`${q.name}_weakonly`);
    await ev(`${API}.setDebug(0)`);
    if (q.kind === "search") { // control: rule switched off (0, 0) -> nothing is weak -> honest == raw
      const r0 = await ev(`[__afterframe.minViews, __afterframe.minSpread]`);
      await ev(`${API}.setRule(0, 0); ${API}.setMode("honest")`); await shotRaw(`${q.name}_ctl_off`);
      await ev(`${API}.setRule(${r0[0]}, ${r0[1]}); ${API}.setMode("raw")`);
    }
    console.log("shots", q.name, JSON.stringify(q));
  }
  out.poses = poses;
}
if (cmd === "bench") { // Part D
  await hud(false);
  const API = `__afterframeApi`;
  const N = Number(process.env.NFRAMES || 120);
  await ev(`${API}.setModeMove("fly"); ${API}.gotoCamera(60); ${API}.pause(true)`);
  await p.waitForTimeout(2500);
  const run = async (label) => { await ev(`${API}.bench(10)`); const a = await ev(`${API}.bench(${N})`); await p.waitForTimeout(300); const b = await ev(`${API}.bench(${N})`); out[label] = { ms_run1: a, ms_run2: b, fps_run1: 1000 / a, fps_run2: 1000 / b, agree_pct: 100 * Math.abs(a - b) / Math.min(a, b) }; console.log(label, JSON.stringify(out[label])); };
  out.canvas = await ev(`[innerWidth, innerHeight, devicePixelRatio, document.querySelector("canvas").width, document.querySelector("canvas").height]`);
  await ev(`${API}.setMode("raw")`); await p.waitForTimeout(1500); await run("raw");
  await ev(`${API}.setMode("honest")`); await p.waitForTimeout(1500); await run("honest");
  const full = await ev(`__afterframe.splats`);
  await ev(`${API}.setMode("raw")`);
  out.splatsFull = full; out.splatsQuarter = await ev(`${API}.setSplatCount(Math.floor(${full} / 4))`); await p.waitForTimeout(2500); await run("raw_quarter_splats");
  await ev(`${API}.setSplatCount(${full})`); await p.waitForTimeout(2500); await run("raw_full_again");
}
if (cmd === "snapf") { // Part E: which photo F snaps to
  const API = `__afterframeApi`;
  await ev(`${API}.setModeMove("fly"); ${API}.setPhotoAlpha(0)`);
  const info = await ev(`${API}.info()`);
  for (const k of [20, 60, 100]) {
    await ev(`${API}.gotoCamera(${k})`); await p.waitForTimeout(400);
    const look = await ev(`${API}.lookDir()`);
    const pos = await ev(`${API}.state().position`);
    await p.keyboard.press("f"); await p.waitForTimeout(2200);
    out["same_way_" + k] = await ev(`${API}.state().snapIndex`);
    // control: same place, turned 180 degrees about the up axis
    await ev(`${API}.gotoCamera(${k})`);
    const yaw = await ev(`${API}.state().yaw`);
    await ev(`${API}.teleport(${JSON.stringify(pos)}, ${yaw + Math.PI}, 0)`); await p.waitForTimeout(400);
    await p.keyboard.press("f"); await p.waitForTimeout(2200);
    out["turned_180_" + k] = await ev(`${API}.state().snapIndex`);
    out["old_rule_nearest_by_position_" + k] = await ev(`(() => { const c = ${JSON.stringify(info.camPos)}, p = ${JSON.stringify(pos)}; let b = 0, bd = 1e30; c.forEach((q, i) => { const d = Math.hypot(q[0]-p[0], q[1]-p[1], q[2]-p[2]); if (d < bd) { bd = d; b = i; } }); return b; })()`);
  }
}
if (cmd === "round3") { // step 53: four pictures + the numbers that go with them (dark share is computed afterwards from the PNGs)
  const API = `__afterframeApi`;
  await ev(`${API}.setPathLine(false)`); await hud(false);
  const info = await ev(`${API}.info()`);
  out.info = { canWalk: info.canWalk, spacing: info.spacing, eyeH: info.eyeH, groundH: info.groundH, up: info.up, nCameras: info.nCameras };
  const shot = async (name, extra = {}) => {
    await p.waitForTimeout(3000); await p.screenshot({ path: shots + name + ".png" });
    const s = await ev(`${API}.state()`);
    out[name] = { moveMode: s.moveMode, nearestDistanceSpacings: s.nearestDistanceSpacings, heightAboveGround: s.height, eyeH: info.eyeH, heightOverEye: info.eyeH ? s.height / info.eyeH : null, position: s.position, yaw: s.yaw, pitch: s.pitch, ...extra };
  };
  await shot("1_start");
  // W in 0.25 s chunks until 20 spacings have been covered (walk and fly move at different speeds); stops at 60 chunks
  const p0 = (await ev(`${API}.state()`)).position; let T = 0, travelled = 0, collidedEver = false;
  while (travelled < 20 * info.spacing && T < 15) {
    const r = await ev(`${API}.sim(["KeyW"], 0.25)`); T += 0.25; collidedEver = collidedEver || r.collidedEver;
    const q = (await ev(`${API}.state()`)).position; travelled = Math.hypot(...q.map((v, k) => v - p0[k]));
  }
  await shot("2_walk20", { simSeconds: T, collidedEver, travelledSpacings: travelled / info.spacing });
  const s2 = await ev(`${API}.state()`);
  await ev(`${API}.teleport(${JSON.stringify(s2.position)}, ${s2.yaw + Math.PI / 2}, ${s2.pitch})`);
  await shot("3_turn90");
  const s3 = await ev(`${API}.state()`);
  await ev(`${API}.setModeMove("fly"); ${API}.teleport(${JSON.stringify(s3.position)}, ${s3.yaw}, ${s3.pitch})`);
  await shot("4_fly_same_spot");
  writeFileSync(shots + "round3.json", JSON.stringify(out, null, 1));
}
console.log(JSON.stringify(out, null, 1).slice(0, 20000));
await b.close();
