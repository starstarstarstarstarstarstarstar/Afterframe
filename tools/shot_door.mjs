// Playwright driver for the impossible-door page (viewer/door.html). Usage:
//   OUT=runs/door/check [PORT=5391] [WORLD=door1] node tools/shot_door.mjs look|walk|load|bench|latency|compare|all
//   look    six pictures per drawing mode (start, at the door, just before / just after the plane, inside the other place, looking back)
//   walk    both directions through the door, collisions, the door from behind, the frame posts (fixed-step, no real clock); checks.json
//   load    the destination held back: the door is a closed panel and solid, then opens
//   bench   ms per finished frame, per mode, at two poses in each place (1920 x 1080)
//   compare the picture through the door against the destination drawn alone from the matching pose (frame off)
// Exit code 1 when a check fails. playwright-core + chromium come from the shared scratch install (docs/PINS.md); windows open in
// the agent screen (DISPLAY comes from the environment file; never set it here). The owner's viewer answers on `localhost` only.
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const OUT = (process.env.OUT || "/home/star/Projects/Afterframe/runs/door/check") + "/";
const PORT = process.env.PORT || 5391, WORLD = process.env.WORLD || "door1";
const cmd = process.argv[2] || "all";
const MODES = (process.env.MODES || "spark,centre,cut").split(",");
mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist", "--disable-frame-rate-limit", "--disable-gpu-vsync"] });
const results = {}, fails = [];
const check = (name, ok, detail) => { results[name] = { ok: !!ok, ...detail }; if (!ok) fails.push(name); console.log(ok ? "ok  " : "FAIL", name, JSON.stringify(detail ?? {})); };

const open = async (mode, extra = "", size = [1600, 900], waitBoth = true) => {
  const p = await b.newPage({ viewport: { width: size[0], height: size[1] } });
  p.setDefaultTimeout(60000);
  p.on("pageerror", (e) => console.log("pageerror", String(e).slice(0, 300)));
  const t0 = Date.now();
  await p.goto(`http://localhost:${PORT}/door.html?world=${WORLD}&portal=${mode}&pr=1${extra}`);
  await p.waitForFunction(() => window.__door && (window.__door.ready || window.__door.error), null, { timeout: 240000 });
  const err = await p.evaluate(() => window.__door.error); if (err) throw new Error(mode + ": " + err);
  const firstMs = Date.now() - t0;
  if (waitBoth) await p.waitForFunction(() => window.__door.api.state().doorOpen || window.__door.error, null, { timeout: 240000 });
  return { p, firstMs, bothMs: Date.now() - t0, ev: (s) => p.evaluate(s) };
};
/** Wait until the drawn picture stops changing (the page's own waitStable: the library's sort flags never go idle in two of the
 *  three modes, and a picture taken on a stale splat order is garbage: found on the first run of this script). */
const settle = async (pg) => { const r = await pg.p.evaluate(() => window.__door.api.waitStable(600, 20000)); if (r.timedOut || r.readErrors) console.log("  settle:", JSON.stringify(r)); return r; };
const shot = async (pg, name) => { await settle(pg); await pg.p.screenshot({ path: OUT + name + ".png" }); };
const API = "window.__door.api";

// The poses of `look` and `compare`, door-local (x, z, yaw): yaw 0 looks along -z.
const POSES = { start: [0, 2.2, 0], near: [0.1, 0.8, 0], before: [0, 0.05, 0] };

if (cmd === "look" || cmd === "all") {
  for (const mode of MODES) {
    const pg = await open(mode);
    await pg.ev(`${API}.hud(false)`);
    const cover = {};
    for (const [name, [x, z, yaw]] of Object.entries(POSES)) { await pg.ev(`${API}.place(${x}, ${z}, ${yaw}, 0, 0)`); await shot(pg, `look_${mode}_A_${name}`); cover["A_" + name] = await pg.ev(`${API}.coverage()`); }
    // walk through: from 5 cm before the plane, 10 cm forward
    const r = await pg.ev(`${API}.sim(["KeyW"], 0.1 / 1.4)`);
    await shot(pg, `look_${mode}_B_after`);
    await pg.ev(`${API}.sim(["KeyW"], 0.1 / 1.4)`); await shot(pg, `look_${mode}_B_after_plus10cm`);   // control: the next 10 cm, no door in between
    await pg.ev(`${API}.place(0, -2.2, 0, 0, 1)`); await shot(pg, `look_${mode}_B_inside`); cover.B_inside = await pg.ev(`${API}.coverage()`);
    await pg.ev(`${API}.place(0, -2.2, Math.PI, 0, 1)`); await shot(pg, `look_${mode}_B_back`); cover.B_back = await pg.ev(`${API}.coverage()`);
    for (const k of Object.keys(cover)) cover[k] = Object.fromEntries(Object.entries(cover[k]).map(([a, v]) => [a, typeof v === "number" ? +v.toFixed(3) : v]));
    results["missing geometry/share of the picture per pose, " + mode] = { ok: true, note: "backdrop = flat grey, nothing reconstructed there; constructed = door frame / panel; recorded = splats", ...cover };
    await pg.ev(`${API}.place(0.6, -1.0, Math.PI + 0.5, 0, 1)`); await shot(pg, `look_${mode}_B_back_oblique`);
    await pg.ev(`${API}.hud(true)`); await pg.p.screenshot({ path: OUT + `look_${mode}_hud.png` });
    console.log(mode, "crossed", r.crossings.length, "now in", r.final.env);
    await pg.p.close();
  }
}

if (cmd === "walk" || cmd === "all") {
  for (const mode of MODES) {
    const pg = await open(mode); const T = (n) => `${mode}/${n}`;
    const s0 = await pg.ev(`${API}.state()`);
    check(T("starts in A, door open, both loaded"), s0.env === "A" && s0.doorOpen && s0.loaded.every(Boolean), { env: s0.env, loaded: s0.loaded });
    // 1. A -> B: walk straight from the start, 3.0 m in total (the door is 2.2 m ahead)
    const ab = await pg.ev(`${API}.sim(["KeyW"], 3.0 / 1.4)`);
    const c = ab.crossings[0];
    check(T("A to B: exactly one crossing, ends in B"), ab.crossings.length === 1 && ab.final.env === "B", { crossings: ab.crossings.length, env: ab.final.env });
    if (c) {
      const jump = [c.after.pos[0] - c.before.pos[0], c.after.pos[1] - c.before.pos[1], c.after.pos[2] - c.before.pos[2]];
      check(T("A to B: the crossing moves the player by the layout offset only"), Math.abs(jump[0] - s0.offset) < 1e-9 && jump[1] === 0 && jump[2] === 0, { jump, offset: s0.offset });
      check(T("A to B: yaw and pitch unchanged by the crossing"), c.after.yaw === c.before.yaw && c.after.pitch === c.before.pitch, { yaw: [c.before.yaw, c.after.yaw] });
    }
    const zs = ab.track.map((t) => t[1]); let maxStep = 0, back = 0; for (let i = 1; i < zs.length; i++) { maxStep = Math.max(maxStep, Math.abs(zs[i] - zs[i - 1])); if (zs[i] > zs[i - 1] + 1e-9) back++; }
    check(T("A to B: door-local track is continuous and monotonic"), maxStep <= 6 * 1.4 / 60 + 1e-6 && back === 0, { maxStepM: maxStep, expectedStepM: 6 * 1.4 / 60, backwardSamples: back });
    check(T("A to B: eye height constant"), Math.abs(ab.final.pos[1] - s0.pos[1]) < 1e-9, { y: [s0.pos[1], ab.final.pos[1]] });
    check(T("A to B: final door-local position = start + 3.0 m"), Math.abs(ab.final.doorLocal[1] - (2.2 - 3.0)) < 0.03 && Math.abs(ab.final.doorLocal[0]) < 0.03, { doorLocal: ab.final.doorLocal, collided: ab.collidedEver });
    // 2. B -> A: turn round, walk 3.0 m back
    await pg.ev(`${API}.look(Math.PI, 0)`);
    const ba = await pg.ev(`${API}.sim(["KeyW"], 3.0 / 1.4)`);
    check(T("B to A: exactly one crossing, ends in A"), ba.crossings.length === 1 && ba.final.env === "A", { crossings: ba.crossings.length, env: ba.final.env });
    check(T("B to A: back at the start within 3 cm"), Math.hypot(ba.final.doorLocal[0], ba.final.doorLocal[1] - 2.2) < 0.03, { doorLocal: ba.final.doorLocal });
    // 3. oblique crossing: 30 degrees off the door's axis, from 1 m in front; the heading must be the same before and after
    await pg.ev(`${API}.place(-0.25, 1.0, -Math.PI / 6, 0.2, 0)`);
    const ob = await pg.ev(`${API}.sim(["KeyW"], 2.0 / 1.4)`);
    const oc = ob.crossings[0];
    check(T("oblique crossing: one crossing, heading and pitch kept"), ob.crossings.length === 1 && oc && oc.after.yaw === oc.before.yaw && oc.after.pitch === 0.2, { crossings: ob.crossings.length, x: oc?.xAtPlane });
    // 4. the door from behind is solid (place A, standing behind the door plane, walking at the opening)
    await pg.ev(`${API}.place(0, -0.6, Math.PI, 0, 0)`);
    const sb = await pg.ev(`${API}.state()`);
    const bh = await pg.ev(`${API}.sim(["KeyW"], 1.5 / 1.4)`);
    check(T("from behind: no crossing, stopped at the plane, panel shown"), bh.crossings.length === 0 && bh.final.env === "A" && bh.final.doorLocal[1] < 0 && bh.blockedByDoor > 0 && sb.portalActive === false,
      { crossings: bh.crossings.length, z: bh.final.doorLocal[1], blocked: bh.blockedByDoor, portalActiveBehind: sb.portalActive });
    // 5. a frame post stops the walker (walking at the right-hand post from the front)
    await pg.ev(`${API}.place(0.49, 0.8, 0, 0, 0)`);
    const po = await pg.ev(`${API}.sim(["KeyW"], 1.5 / 1.4)`);
    check(T("frame post: no crossing through the post"), po.crossings.length === 0 && po.final.env === "A" && po.collidedEver, { crossings: po.crossings.length, doorLocal: po.final.doorLocal, collided: po.collidedEver });
    // 5b. known answer for the grid reading: every sampled solid cell must read solid through the place's own matrix
    for (const k of [0, 1]) { const pr = await pg.ev(`${API}.solidProbe(${k})`); check(T(`grid reading in place ${k}: every sampled solid cell reads solid`), pr.tried > 100 && pr.ok === pr.tried, pr); }
    // 6. each place's own collision: eight headings from the start, 6 s each; the walker must never stand inside a solid cell,
    //    and at least one heading per place must hit something (else the grid is not being read)
    for (const k of [0, 1]) {
      let hits = 0, inside = 0, crossed = 0; const ends = [];
      for (let h = 0; h < 8; h++) {
        await pg.ev(`${API}.place(0, ${k === 0 ? 2.2 : -2.2}, ${h} * Math.PI / 4, 0, ${k})`);
        const r = await pg.ev(`${API}.sim(["KeyW"], 6)`);
        if (r.collidedEver) hits++; inside += r.stepsInsideSolid; crossed += r.crossings.length; ends.push(r.final.doorLocal.map((v) => +v.toFixed(2)).concat(r.final.env));
      }
      check(T(`collision in place ${k}: never inside a solid cell, something is hit`), inside === 0 && hits >= 1, { headingsThatHit: hits, stepsInsideSolid: inside, crossingsDuringSweep: crossed, ends });
    }
    await pg.p.close();
  }
  // 7. the do-nothing arm of the collision check, and the missing-geometry failure it exists for (one mode: the rules do not depend on drawing)
  const sweep = async (extra) => {
    const pg = await open("cut", extra); let inside = 0, far = 0, edge = 0;
    for (const k of [0, 1]) for (let h = 0; h < 8; h++) {
      await pg.ev(`${API}.place(0, ${k === 0 ? 2.2 : -2.2}, ${h} * Math.PI / 4, 0, ${k})`);
      const r = await pg.ev(`${API}.sim(["KeyW"], 6)`); inside += r.stepsInsideSolid; edge += r.edgeHits;
      const w = await pg.ev(`window.__door.api.world`); const path = w.envs[r.final.envIndex].filmed_path_xz; const [x, z] = r.final.doorLocal;
      far = Math.max(far, Math.min(...path.map(([a, c]) => Math.hypot(a - x, c - z))));
    }
    await pg.p.close(); return { stepsInsideSolid: inside, farthestFromFilmedPathM: +far.toFixed(2), edgeHits: edge };
  };
  const none = await sweep("&nocollide=1&leash=0");
  check("control/with the grid switched off the same sweep DOES walk through solid cells", none.stepsInsideSolid > 0, none);
  const noLeash = await sweep("&leash=0");
  check("missing geometry/reproduced: without the leash the walker leaves the recording (more than 4 m from any filmed camera)", noLeash.farthestFromFilmedPathM > 4, noLeash);
  const withLeash = await sweep("");
  check("missing geometry/with the leash the walker stays within 2.5 m of a filmed camera", withLeash.farthestFromFilmedPathM <= 2.5 + 1e-6 && withLeash.edgeHits > 0 && withLeash.stepsInsideSolid === 0, withLeash);
}

if (cmd === "load" || cmd === "all") {
  const pg = await open("spark", "&delay=6000", [1600, 900], false);
  const s = await pg.ev(`${API}.state()`);
  check("load/first place usable while the destination is held back", s.loaded[0] && !s.loaded[1] && !s.doorOpen && s.panelVisible[0], { loaded: s.loaded, doorOpen: s.doorOpen, panel: s.panelVisible, firstMs: pg.firstMs });
  await pg.p.screenshot({ path: OUT + "load_closed_first_frame.png" });
  const cov0 = await pg.ev(`${API}.coverage()`);
  await settle(pg); await pg.p.screenshot({ path: OUT + "load_closed.png" });
  const cov = await pg.ev(`${API}.coverage()`);
  check("load/the first place is DRAWN while the destination is held back (recorded share of the picture over 0.5, and the closed panel is seen)", cov.recorded > 0.5 && cov.constructed > 0.05 && !cov.readError, { atReady: cov0, settled: cov, stillClosed: !(await pg.ev(`${API}.state()`)).doorOpen });
  const w = await pg.ev(`${API}.sim(["KeyW"], 3.0 / 1.4)`);
  check("load/closed door is solid", w.crossings.length === 0 && w.final.env === "A" && w.final.doorLocal[1] > 0 && w.blockedByDoor > 0, { z: w.final.doorLocal[1], blocked: w.blockedByDoor });
  await pg.p.waitForFunction(() => window.__door.api.state().doorOpen, null, { timeout: 240000 });
  const s2 = await pg.ev(`${API}.state()`);
  await pg.ev(`${API}.place(0, 2.2, 0, 0, 0)`);
  const w2 = await pg.ev(`${API}.sim(["KeyW"], 3.0 / 1.4)`);
  check("load/door opens when the destination is in, then lets the walker through", s2.doorOpen && w2.crossings.length === 1 && w2.final.env === "B", { loadMs: s2.loadMs, env: w2.final.env });
  await pg.p.close();
  // load times without the hold-back, per mode (cold cache is not forced: the dev server and the browser cache are as found)
  for (const mode of MODES) { const g = await open(mode); const st = await g.ev(`${API}.state()`); results["load/times " + mode] = { ok: true, firstPlaceUsableMs: g.firstMs, bothMs: g.bothMs, perPlaceMs: st.loadMs, splats: st.splats }; console.log("load", mode, g.firstMs, g.bothMs, st.loadMs.map((v) => Math.round(v))); await g.p.close(); }
}

if (cmd === "bench" || cmd === "all") {
  for (const mode of MODES) {
    const pg = await open(mode, "", [1920, 1080]);
    await pg.ev(`${API}.hud(false); ${API}.pause(true)`);
    const row = {};
    for (const [name, x, z, yaw, k] of [["A_start_facing_door", 0, 2.2, 0, 0], ["A_at_door", 0, 0.4, 0, 0], ["B_start_facing_door", 0, -2.2, Math.PI, 1], ["B_facing_away", 0, -2.2, 0, 1]]) {
      await pg.ev(`${API}.place(${x}, ${z}, ${yaw}, 0, ${k}); ${API}.drawNow()`);
      await pg.p.waitForTimeout(1500);
      await pg.ev(`${API}.bench(20)`);
      const a = await pg.ev(`${API}.bench(150)`); await pg.p.waitForTimeout(300); const c = await pg.ev(`${API}.bench(150)`);
      row[name] = { ms: [+a.ms.toFixed(3), +c.ms.toFixed(3)], fps: +(1000 / Math.max(a.ms, c.ms)).toFixed(1), readErrors: a.errs + c.errs };
    }
    results["bench/" + mode] = { ok: true, canvas: await pg.ev(`[document.querySelector("canvas").width, document.querySelector("canvas").height]`), ...row };
    console.log("bench", mode, JSON.stringify(row));
    await pg.p.close();
  }
}

if (cmd === "latency" || cmd === "all") {
  // How long the picture keeps changing after (a) stepping through the door, (b) a 180 degree turn on the spot: the time the splat
  // order needs to catch up, and how far the first frame after the event is from the settled picture.
  for (const [label, mode, extra] of [["spark", "spark", ""], ["centre", "centre", ""], ["cut", "cut", ""]]) {
    if (!MODES.includes(mode)) continue;
    const pg = await open(mode, extra); await pg.ev(`${API}.hud(false)`);
    const row = { cross: [], turn: [] };
    for (let rep = 0; rep < 5; rep++) {
      await pg.ev(`${API}.place(0, 0.05, 0, 0, 0)`); await settle(pg);
      const c = await pg.ev(`(() => { ${API}.sim(["KeyW"], 0.1 / 1.4); return ${API}.waitStable(600, 20000); })()`);   // one call: the probe sees the very next frame
      row.cross.push([Math.round(c.ms), c.changes, c.firstVsFinalDb === null ? null : +c.firstVsFinalDb.toFixed(1)]);
      await pg.ev(`${API}.place(0, -2.2, 0, 0, 1)`); await settle(pg);
      const t = await pg.ev(`(() => { ${API}.look(Math.PI, 0); return ${API}.waitStable(600, 20000); })()`); row.turn.push([Math.round(t.ms), t.changes, t.firstVsFinalDb === null ? null : +t.firstVsFinalDb.toFixed(1)]);
    }
    results["latency/" + label] = { ok: true, note: "[ms until the picture stopped changing, number of changed frames, PSNR dB of the first frame after the event against the settled picture (null = identical)]", ...row };
    console.log("latency", label, JSON.stringify(row));
    await pg.p.close();
  }
}

if (cmd === "compare" || cmd === "all") {
  // Reference for "what should be seen through the door": the destination drawn ALONE from the matching pose (cut mode, the
  // player put in place B at the same door-local pose, panel never shown because the player is then behind B's door... so the
  // frame and panel are switched off by hand). The picture through the opening must equal it inside the opening.
  const poses = { start: [0, 2.2, 0], near: [0.1, 0.8, 0], oblique: [-0.6, 1.2, -0.45] };
  const shots = {};
  for (const mode of ["cut", ...MODES.filter((m) => m !== "cut")]) {
    const pg = await open(mode, "&frame=0&leash=0");
    await pg.ev(`${API}.hud(false)`);
    for (const [name, [x, z, yaw]] of Object.entries(poses)) {
      await pg.ev(`${API}.place(${x}, ${z}, ${yaw}, 0, 0)`);
      if (mode === "cut") {
        shots[name] = { rect: await pg.ev(`${API}.doorRect()`) };
        await pg.ev(`${API}.panel(false)`);
        await pg.ev(`${API}.place(${x}, ${z}, ${yaw}, 0, 1)`); await shot(pg, `cmp_${name}_ref_B_alone`);
        await pg.ev(`${API}.place(${x}, ${z}, ${yaw}, 0, 0)`); await shot(pg, `cmp_${name}_ref_A_alone`);
      } else await shot(pg, `cmp_${name}_${mode}`);
    }
    await pg.p.close();
  }
  writeFileSync(OUT + "compare_rects.json", JSON.stringify(shots, null, 1));
  console.log("compare: pictures written; score them with tools/door_compare.py", OUT);
}

writeFileSync(OUT + `checks_${cmd}.json`, JSON.stringify({ made: new Date().toISOString(), world: WORLD, cmd, fails, results }, null, 1));
console.log(fails.length ? `FAILED ${fails.length}: ${fails.join(" | ")}` : "all checks passed", "->", OUT + `checks_${cmd}.json`);
await b.close();
process.exit(fails.length ? 1 : 0);
