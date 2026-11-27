// Playwright driver for the endless-room page (viewer/maze.html). Usage:
//   OUT=runs/door/maze_check [PORT=5391] [WORLD=maze1] node tools/shot_maze.mjs look|mirror|seam|walk|bench|all
//   look    pictures: the plain block, the dark, the torch, far copies, the readout
//   mirror  known answer for a mirrored copy: the picture from the mirrored pose in the mirrored copy, flipped left to right,
//           must be the picture from the pose in the home copy (do-nothing arm: without the flip it must NOT be)
//   seam    the step across a block edge changes the picture no more than the steps beside it
//   walk    50 m out and back, collision in plain and mirrored copies, the fold's known answer, control arms
//   bench   ms per finished frame for several reaches (1920 x 1080)
// Exit code 1 when a check fails. Pictures are compared by tools/maze_compare.py (called by `mirror` and `seam`).
import { createRequire } from "node:module";
import { mkdirSync, writeFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const ROOT = "/home/star/Projects/Afterframe/";
const OUT = (process.env.OUT || ROOT + "runs/door/maze_check") + "/";
const PORT = process.env.PORT || 5391, WORLD = process.env.WORLD || "maze1";
const cmd = process.argv[2] || "all";
mkdirSync(OUT, { recursive: true });
const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist", "--disable-frame-rate-limit", "--disable-gpu-vsync"] });
const results = {}, fails = [];
const check = (name, ok, detail) => { results[name] = { ok: !!ok, ...detail }; if (!ok) fails.push(name); console.log(ok ? "ok  " : "FAIL", name, JSON.stringify(detail ?? {})); };
const API = "window.__maze.api";
const open = async (extra = "", size = [1600, 900]) => {
  const p = await b.newPage({ viewport: { width: size[0], height: size[1] } });
  p.setDefaultTimeout(60000);
  p.on("pageerror", (e) => console.log("pageerror", String(e).slice(0, 400)));
  p.on("console", (m) => { if (m.type() === "error") console.log("console.error", m.text().slice(0, 400)); });
  await p.goto(`http://localhost:${PORT}/maze.html?world=${WORLD}&pr=1${extra}`);
  await p.waitForFunction(() => window.__maze && (window.__maze.ready || window.__maze.error), null, { timeout: 240000 });
  const err = await p.evaluate(() => window.__maze.error); if (err) throw new Error(err);
  return { p, ev: (s) => p.evaluate(s) };
};
const settle = async (pg) => { const r = await pg.p.evaluate(() => window.__maze.api.waitStable(600, 20000)); if (r.timedOut || r.readErrors) console.log("  settle:", JSON.stringify(r)); return r; };
const shot = async (pg, name) => { await settle(pg); await pg.p.screenshot({ path: OUT + name + ".png" }); };
const compare = (...args) => JSON.parse(execFileSync(ROOT + ".venv/bin/python", ["-I", ROOT + "tools/maze_compare.py", ...args], { encoding: "utf8" }));

if (cmd === "look" || cmd === "all") {
  const plain = await open("&mood=0&reach=3"); await plain.ev(`${API}.hud(false)`);
  const st = await plain.ev(`${API}.state()`); const [sx, sz] = [st.pos[0], st.pos[2]];
  for (const [n, yaw] of [["a", 0], ["b", Math.PI / 2], ["c", Math.PI], ["d", -Math.PI / 2]]) { await plain.ev(`${API}.look(${yaw})`); await shot(plain, `look_plain_${n}`); }
  await plain.p.close();
  const pg = await open(""); await pg.ev(`${API}.hud(false)`);
  for (const [n, yaw] of [["a", 0], ["b", Math.PI / 2], ["c", Math.PI], ["d", -Math.PI / 2]]) { await pg.ev(`${API}.look(${yaw})`); await shot(pg, `look_dark_${n}`); }
  results["look/brightness, dark, no torch"] = { ok: true, ...(await pg.ev(`${API}.brightness()`)) };
  await pg.ev(`${API}.torch(true)`);
  for (const [n, yaw] of [["a", 0], ["b", Math.PI / 2], ["c", Math.PI], ["d", -Math.PI / 2]]) { await pg.ev(`${API}.look(${yaw})`); await shot(pg, `look_torch_${n}`); }
  results["look/brightness, dark, torch"] = { ok: true, ...(await pg.ev(`${API}.brightness()`)) };
  await pg.ev(`${API}.place(${sx} + 3 * ${st.size[0]}, ${sz} + 4 * ${st.size[1]}, 0.6)`); await shot(pg, "look_torch_far_copy");
  await pg.ev(`${API}.hud(true)`); await pg.p.screenshot({ path: OUT + "look_hud.png" });
  results["look/state"] = { ok: true, ...(await pg.ev(`${API}.state()`)) };
  await pg.p.close();
}

if (cmd === "bench" || cmd === "all") {
  for (const reach of [5, 9, 14, 20]) {
    const pg = await open(`&reach=${reach}&torch=1`, [1920, 1080]); await pg.ev(`${API}.hud(false)`); await settle(pg);
    await pg.ev(`${API}.pause(true)`);
    const st = await pg.ev(`${API}.state()`);
    const lit = await pg.ev(`${API}.brightness()`);
    const r = await pg.ev(`${API}.bench(200)`);
    await pg.ev(`${API}.pause(false)`); await new Promise((r) => setTimeout(r, 3000));
    const live = await pg.ev(`${API}.state().fps`);
    check(`bench/reach ${reach} m asked`, r.errs === 0 && lit.mean > 1 && r.ms > 0.5 && st.splatsDrawn <= 20e6, { reachUsed: st.reach, meanBrightness: +lit.mean.toFixed(1), blackShare: +lit.black.toFixed(3), copies: st.copies, window: st.window, splatsDrawn: st.splatsDrawn, fogD: +st.fogD.toFixed(2), msPerFrame: +r.ms.toFixed(2), fps: +(1000 / r.ms).toFixed(0), liveFps: +live.toFixed(0), readErrors: r.errs });
    await pg.p.close();
  }
}

// Mirror images of a pose (x, z, yaw; yaw 0 looks along -z) in the copies next to the home copy, and whether the picture flips.
const MIR = (Lx, Lz) => ({
  x: { cell: [1, 0], f: ([x, z, yaw]) => [2 * Lx - x, z, -yaw], flip: true },
  z: { cell: [0, 1], f: ([x, z, yaw]) => [x, 2 * Lz - z, Math.PI - yaw], flip: true },
  xz: { cell: [1, 1], f: ([x, z, yaw]) => [2 * Lx - x, 2 * Lz - z, yaw + Math.PI], flip: false },
});

if (cmd === "mirror" || cmd === "all") {
  // plain light, no tints: only the geometry and the library's view-dependent colour are compared
  for (const arm of ["flip", "noflip"]) {
    const pg = await open(`&mood=0&tint=0&reach=9${arm === "noflip" ? "&flip=0" : ""}`); await pg.ev(`${API}.hud(false)`);
    const st = await pg.ev(`${API}.state()`), [Lx, Lz] = st.size, [sx, sz] = [st.pos[0], st.pos[2]];
    const W = await pg.ev(`${API}.world`);
    const poses = { p1: [sx, sz, st.yaw], p2: [sx, sz, st.yaw + 2.2], p3: [W.edge_mid.z1, Lz - 0.6, 1.0] };
    for (const [pn, pose] of Object.entries(poses)) {
      await pg.ev(`${API}.place(${pose[0]}, ${pose[1]}, ${pose[2]})`); await shot(pg, `mir_${arm}_${pn}_home`);
      for (const [mn, m] of Object.entries(MIR(Lx, Lz))) {
        const q = m.f(pose); await pg.ev(`${API}.place(${q[0]}, ${q[1]}, ${q[2]})`);
        const s2 = await pg.ev(`${API}.state()`); await shot(pg, `mir_${arm}_${pn}_${mn}`);
        const r = compare(OUT + `mir_${arm}_${pn}_home.png`, OUT + `mir_${arm}_${pn}_${mn}.png`, ...(m.flip ? ["--flip"] : []));
        const wrong = m.flip ? compare(OUT + `mir_${arm}_${pn}_home.png`, OUT + `mir_${arm}_${pn}_${mn}.png`) : null;   // the same two pictures WITHOUT the left-right flip
        const inCell = s2.cell[0] === m.cell[0] && s2.cell[1] === m.cell[1];
        if (arm === "flip") check(`mirror/${pn} seen from copy ${m.cell} = the home view${m.flip ? " mirrored" : " turned"}`, inCell && (r.psnr === null || r.psnr >= 35), { psnrDb: r.psnr, withoutImageFlipDb: wrong?.psnr ?? "n/a", cell: s2.cell, meanBrightness: r.mean });
        else check(`mirror/control, copies NOT mirrored: ${pn} from copy ${m.cell} must differ`, r.psnr !== null && r.psnr < 25, { psnrDb: r.psnr });
      }
    }
    await pg.p.close();
  }
}

if (cmd === "seam" || cmd === "all") {
  // Two arms. "dark" = the page as shown (the dark closes before the last drawn copy), tints off so only the edge is tested: judged.
  // "plain" = no dark: the last drawn row is visible, and stepping into the next copy moves that row, so a walk ALONG the
  // line of sight changes the far end of the picture. Recorded, not judged: it is the reason the dark must close in time.
  for (const arm of ["dark", "plain"]) {
  const pg = await open(arm === "dark" ? `&tint=0&torch=1&reach=14` : `&mood=0&tint=0&reach=14`); await pg.ev(`${API}.hud(false)`);
  const [Lx, Lz] = (await pg.ev(`${API}.state()`)).size, EM = (await pg.ev(`${API}.world`)).edge_mid;   // where the way through meets the far x and z edges
  // 10 cm steps across a block edge; the picture-to-picture change of the step that crosses the edge against the steps beside it
  const runs = { "x edge, looking along the walk": { at: (t) => [Lx + t, EM.x1, -Math.PI / 2] }, "x edge, looking sideways": { at: (t) => [Lx + t, EM.x1, 0.4] },
    "z edge, looking along the walk": { at: (t) => [EM.z1, Lz + t, Math.PI] }, "z edge, looking sideways": { at: (t) => [EM.z1, Lz + t, 1.2] } };
  for (const [name, run] of Object.entries(runs)) {
    const tag = arm + "_" + name.replace(/[^a-z]+/g, "_"), ts = [-0.35, -0.25, -0.15, -0.05, 0.05, 0.15, 0.25, 0.35], cells = [];
    for (let k = 0; k < ts.length; k++) { const [x, z, yaw] = run.at(ts[k]); await pg.ev(`${API}.place(${x}, ${z}, ${yaw})`); cells.push((await pg.ev(`${API}.state()`)).cell.join(",")); await shot(pg, `seam_${tag}_${k}`); }
    const steps = []; for (let k = 0; k + 1 < ts.length; k++) steps.push(compare(OUT + `seam_${tag}_${k}.png`, OUT + `seam_${tag}_${k + 1}.png`).psnr);
    const across = steps[3], beside = steps.filter((_, k) => k !== 3), worstBeside = Math.min(...beside);
    if (arm === "dark") check(`seam/${name}`, cells[3] !== cells[4] && across >= worstBeside - 1.0, { acrossEdgeDb: across, stepsBesideDb: beside, cellsBeforeAfter: [cells[3], cells[4]] });
    else results[`seam/recorded, no dark: ${name}`] = { ok: true, acrossEdgeDb: across, stepsBesideDb: beside, dipDb: +(worstBeside - across).toFixed(2) };
  }
  await pg.p.close();
  }
}

if (cmd === "walk" || cmd === "all") {
  const pg = await open(`&reach=5`); await pg.ev(`${API}.hud(false)`); await pg.ev(`${API}.pause(true)`);
  const st = await pg.ev(`${API}.state()`), [Lx, Lz] = st.size, [sx, sz] = [st.pos[0], st.pos[2]];
  // 1. the fold's known answer: every solid cell of the block reads solid in plain and mirrored copies, near and very far
  for (const c of [[0, 0], [1, 0], [0, 1], [1, 1], [-3, -2], [401, -400]]) { const r = await pg.ev(`${API}.solidProbe(${c[0]}, ${c[1]})`); check(`walk/solid cells read solid in copy ${c}`, r.tried > 50 && r.ok === r.tried, { solidCells: r.solidCells, tried: r.tried, readSolid: r.ok }); }
  // 2. 50 m out and back along the block's straight free line (maze.json free_line: free from edge to edge, so free for ever in the mirrored copies)
  const FL = (await pg.ev(`${API}.world`)).free_line;
  if (!FL) check("walk/50 m out and back", false, { reason: "this block has no straight free line; the check needs one" });
  else {
    const alongX = FL.axis === "x", p0 = alongX ? [0.5 * Lx, FL.at] : [FL.at, 0.5 * Lz], ax = alongX ? 0 : 2;
    await pg.ev(`${API}.place(${p0[0]}, ${p0[1]}, ${alongX ? -Math.PI / 2 : Math.PI})`);   // looking along +x or +z
    const out = await pg.ev(`${API}.sim(["KeyW"], 50 / 1.4)`), back = await pg.ev(`${API}.sim(["KeyS"], 50 / 1.4)`);
    const went = out.final.pos[ax] - p0[alongX ? 0 : 1];
    check(`walk/50 m out along ${FL.axis}: no collision, never inside anything solid`, !out.collidedEver && out.stepsInsideSolid === 0 && Math.abs(went - 50) < 0.05, { wentM: +went.toFixed(3), edgesCrossed: out.cellChanges, collided: out.collidedEver, stepsInsideSolid: out.stepsInsideSolid, endCopy: out.final.cell, lineWidthM: FL.width_m });
    check("walk/50 m back: returns to the start", Math.abs(back.final.pos[0] - p0[0]) < 0.01 && Math.abs(back.final.pos[2] - p0[1]) < 0.01 && back.cellChanges === out.cellChanges, { endOffStartM: +Math.hypot(back.final.pos[0] - p0[0], back.final.pos[2] - p0[1]).toExponential(1), edgesCrossed: back.cellChanges });
  }
  // 3. walking into furniture: it stops the walker in the home copy, and identically (as a mirror image) in the three kinds of mirrored copy
  const headings = [0, 1, 2, 3, 4, 5, 6, 7].map((k) => k * Math.PI / 4); const tracks = {};
  for (const [mn, m] of [["home", { f: (p) => p }], ...Object.entries(MIR(Lx, Lz))]) {
    tracks[mn] = []; let hits = 0, inside = 0, moved = 0;
    for (const h of headings) { const q = m.f([sx, sz, h]); await pg.ev(`${API}.place(${q[0]}, ${q[1]}, ${q[2]})`); const r = await pg.ev(`${API}.sim(["KeyW"], 12)`); tracks[mn].push({ r, back: m }); if (r.collidedEver) hits++; inside += r.stepsInsideSolid; moved += Math.hypot(r.final.pos[0] - q[0], r.final.pos[2] - q[1]); }
    if (mn === "home") check("walk/furniture stops the walker (8 headings, 12 s each)", hits >= 4 && inside === 0, { headingsThatHit: hits, stepsInsideSolid: inside, meanDistanceMovedM: +(moved / 8).toFixed(2), of: +(12 * 1.4).toFixed(1) });
    else { const per = tracks[mn].map(({ r }, k) => { let w = 0, first = 0; tracks.home[k].r.track.forEach((pt, n) => { const q = m.f([pt[0], pt[1], 0]), d = Math.hypot(q[0] - r.track[n][0], q[1] - r.track[n][1]); if (!first && d > 1e-9) first = d; w = Math.max(w, d); }); return { w, first }; });
      // A walk that rattles against a furniture corner amplifies rounding without limit (traced step by step: 1e-9 m at step 113,
      // 8e-8 thirty steps later, millimetres by the end; runs/door/maze_check/diag_mirror_walk.mjs). A wrong fold would be off by
      // centimetres from the first step. So: most walks exact, and where one is not, its difference must BEGIN as rounding.
      const exact = per.filter((x) => x.w < 1e-9).length, worstStart = Math.max(...per.map((x) => x.first)), worst = Math.max(...per.map((x) => x.w));
      check(`walk/the same 8 walks started in mirrored copy ${m.cell} are the mirror images of the home walks`, exact >= 6 && worstStart < 1e-6 && inside === 0, { walksExactTo1e9: exact, firstDifferenceOfTheOthersM: +worstStart.toExponential(1), theirDifferenceByTheEndM: +worst.toExponential(1), stepsInsideSolid: inside }); }
  }
  await pg.p.close();
  // 4. do-nothing arm: with the grid not read, the same 8 walks pass through the furniture
  const nc = await open(`&reach=5&nocollide=1`); await nc.ev(`${API}.pause(true)`); let inside = 0, hits = 0;
  for (const h of headings) { await nc.ev(`${API}.place(${sx}, ${sz}, ${h})`); const r = await nc.ev(`${API}.sim(["KeyW"], 12)`); inside += r.stepsInsideSolid; if (r.collidedEver) hits++; }
  check("walk/control, grid not read: the walker passes through furniture", inside > 0 && hits === 0, { stepsInsideSolid: inside, headingsThatHit: hits });
  await nc.p.close();
  // 5. very far away the picture is the same as at home (3 km out, same kind of copy, tints off)
  const far = await open(`&mood=0&tint=0&reach=9`); await far.ev(`${API}.hud(false)`);
  await far.ev(`${API}.place(${sx}, ${sz}, 0.7)`); await shot(far, "far_home");
  await far.ev(`${API}.place(${sx} + 400 * ${Lx}, ${sz} - 1000 * ${Lz}, 0.7)`); const fs = await far.ev(`${API}.state()`); await shot(far, "far_3km");
  const fr = compare(OUT + "far_home.png", OUT + "far_3km.png");
  check("walk/3 km from the start the view is the home view", fr.psnr === null || fr.psnr >= 35, { psnrDb: fr.psnr, copy: fs.cell, pos: fs.pos.map((v) => +v.toFixed(2)) });
  await far.p.close();
}
writeFileSync(OUT + `checks_${cmd}.json`, JSON.stringify(results, null, 1));
await b.close();
if (fails.length) { console.log("FAILED:", fails.join("; ")); process.exit(1); }
