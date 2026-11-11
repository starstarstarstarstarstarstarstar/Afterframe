// Playwright driver for the step-17 viewer checks. Usage: node tools/shot_viewer.mjs snap|collide|shots|fps
// playwright-core + chromium come from the shared scratch install (see docs/PINS.md / step 10 report). Windows open in the agent screen
// (DISPLAY comes from the environment file; never set it here).
import { createRequire } from "node:module";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const shots = "/home/star/Projects/Afterframe/runs/bundle_garden/shots17/";
const cmd = process.argv[2] || "shots";
const W = 1600, H = 900;
const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist", "--disable-frame-rate-limit", "--disable-gpu-vsync"] });
const p = await b.newPage({ viewport: { width: W, height: H } });
p.on("pageerror", (e) => console.log("pageerror", String(e).slice(0, 300)));
await p.goto("http://localhost:5391/" + (cmd === "fps" ? "?sync=1" : ""));
await p.waitForFunction(() => window.__afterframe && (window.__afterframe.ready || window.__afterframe.error), null, { timeout: 180000 });
const err = await p.evaluate(() => window.__afterframe.error); if (err) { console.log("ERROR", err); await b.close(); process.exit(1); }
const ev = (s) => p.evaluate(s);
const hud = (on) => ev(`document.getElementById("hud").style.display="${on ? "block" : "none"}"`);
const photoLoaded = () => p.waitForFunction(() => { const i = document.getElementById("photo"); return i.complete && i.naturalWidth > 0; });
const out = {};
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
console.log(JSON.stringify(out, null, 1).slice(0, 20000));
await b.close();
