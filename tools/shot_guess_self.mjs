// Check of the viewer's SELF mode (X43; docs/research/LOG.md "## X43", known answers S1 to S5). A guess bundle whose scene.json carries
// "self": true holds no splats: the viewer draws the FAITHFUL model while moving and, with &repaint=1, repaints that picture at rest.
//
//   node tools/shot_guess_self.mjs OUT VIEWER_URL FAKE_URL
//     VIEWER_URL  e.g. http://localhost:5394/?bundle=owner_room4_all3&guess=g_selfmode  (the self fixture of tools/guess_fixtures_self.py;
//                 NO repaint= in it: the script adds repaint=1, repaint_url and pr=1 where a check needs them)
//     FAKE_URL    tools/guess_repaint_fake.mjs, e.g. http://127.0.0.1:5397 (its /_fake/* endpoints are used). The real service is S7: not here.
//   Prints one JSON object, exits 0 only when every check passes. Pictures into OUT (to be LOOKED AT; this script cannot).
// Checks (S = the known answer of the note):
//   S1 selfNoRepaint  without repaint=1: the state says self, no second mesh (gSplats 0, the same splat count and the same splat-file
//                     requests as the page without guess=), composite false at every frame, no repaint hooks, no request to the service,
//                     the readout says the repaint is not armed; every frame equals the page without guess= (0 of 255) at 5 filmed cameras and
//                     2 poses off the path. The frame rates of the two pages are REPORTED, not asserted.
//   S2 selfMoving     with repaint=1, moving: composite false at every frame of a 3 s drive off the path (r < 1 throughout), no POST;
//                     frames equal the plain page's (same 7 poses, 0 of 255).
//   S3 selfRest       1024 x 576, fake in invert mode, at rest at r = 0: P shown, share > 90 %, P = 255 - F within 1/255 on >= 99.9 % of
//                     pixels (marking off); 1280 x 720 at a pose inside the gate's domain: invert shown, echo (change 0) withheld with
//                     "showing the filmed model" and no composite.
//   S4 selfKey        one key press while P is shown: on the first frame with a new pose P is gone, no composite, phase "moving", the
//                     readout is the waiting one.
//   S5 selfPosted     the posted picture (the fake's /_fake/last) has no path line and equals the faithful picture of that pose, drawn
//                     with the line hidden, 0 of 255 at 1024 x 576; the line IS on screen in the frame after the capture.
//   readout           no HUD seen in this mode ever says "AI guess"; the G / R keys and the help line.
import { createRequire } from "node:module";
import fs from "node:fs";
import { decodePng } from "./guess_repaint_fake.mjs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const [out, url, FAKE] = process.argv.slice(2);
if (!out || !url || !FAKE) { console.error("usage: node tools/shot_guess_self.mjs OUT VIEWER_URL FAKE_URL"); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const CAMS = [0, 300, 600, 900, 1199], OFF_CAM = 600;
const LINE_SHOWN = "AI repaint of this resting view (Difix, research-only, not filmed):";
const WAITING = "AI repaint on rest: showing the filmed model, nothing generated";
const res = { url, fake: FAKE, checks: {}, fails: [], logs: {}, fps: {}, huds: [] };
const fail = (w) => res.fails.push(w);
const fake = async (path) => (await fetch(FAKE + path)).json();
const fakeSet = (q) => fake("/_fake/set?" + q), fakeStats = () => fake("/_fake/stats"), fakeReset = () => fake("/_fake/reset");
const withQ = (q, drop = []) => { const u = new URL(url); for (const k of drop) u.searchParams.delete(k); for (const [k, v] of Object.entries(q)) u.searchParams.set(k, v); return u.href; };
const U = {
  plain: withQ({}, ["guess"]),
  self: withQ({ pr: "1" }, ["repaint"]),
  rp: withQ({ repaint: "1", repaint_url: FAKE, pr: "1" }),
};

const PAGE = `
  window.__sv = {
    read() { const gl = document.querySelector("canvas").getContext("webgl2"); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
             const px = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); px.w = w; px.h = h; return px; },
    b64(px) { let s = ""; for (let i = 0; i < px.length; i += 0x8000) s += String.fromCharCode.apply(null, px.subarray(i, i + 0x8000)); return btoa(s); },
    // one frame through the loop's own path from the current pose, then the whole canvas
    frame() { const api = window.__afterframeApi; api.drawDirect(); if (api.guess) api.guess.drawNow(); return window.__sv.read(); },
    frameB64() { const px = window.__sv.frame(); return { w: px.w, h: px.h, b64: window.__sv.b64(px) }; },
    gs() { return window.__afterframeApi.guess ? window.__afterframeApi.guess.state() : null; },
    rp() { return window.__afterframeApi.guess?.repaint?.state() ?? null; },
    hud() { return document.getElementById("hud").textContent; },
    raf() { return new Promise((r) => requestAnimationFrame(() => setTimeout(r, 0))); },   // resolves after every rAF callback of that frame (the loop's own included)
    async until(f, ms) { const t = performance.now(); while (!f()) { if (performance.now() - t > ms) return false; await new Promise((r) => setTimeout(r, 25)); } return true; },
    // mean / max over pixels of the largest channel difference, and the share within 1/255
    diff(a, b) { let n = 0, w1 = 0, mx = 0, s = 0; for (let i = 0; i < a.length; i += 4) { const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
      if (d > 0) n++; if (d <= 1) w1++; if (d > mx) mx = d; s += d; } const N = a.length / 4; return { diffShare: n / N, within1: w1 / N, maxDiff: mx, mean: s / N }; },
    // |a + b - 255| (a picture against the inverse of another)
    invdiff(a, b) { let w1 = 0, mx = 0, s = 0; for (let i = 0; i < a.length; i += 4) { const d = Math.max(Math.abs(a[i] + b[i] - 255), Math.abs(a[i + 1] + b[i + 1] - 255), Math.abs(a[i + 2] + b[i + 2] - 255));
      if (d <= 1) w1++; if (d > mx) mx = d; s += d; } const N = a.length / 4; return { within1: w1 / N, maxDiff: mx, mean: s / N }; },
    flip(a) { const w = a.w, h = a.h, o = new Uint8Array(a.length); for (let y = 0; y < h; y++) o.set(a.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); o.w = w; o.h = h; return o; },
  };`;
function nodeDiff(a, b) {
  const A = Buffer.from(a.b64, "base64"), B = Buffer.from(b.b64, "base64");
  if (a.w !== b.w || a.h !== b.h || A.length !== B.length) return { sizeA: [a.w, a.h], sizeB: [b.w, b.h], maxDiff: 255, diffShare: 1 };
  let n = 0, mx = 0;
  for (let i = 0; i < A.length; i += 4) { const d = Math.max(Math.abs(A[i] - B[i]), Math.abs(A[i + 1] - B[i + 1]), Math.abs(A[i + 2] - B[i + 2])); if (d) n++; if (d > mx) mx = d; }
  return { diffShare: n / (A.length / 4), maxDiff: mx, size: [a.w, a.h] };
}

const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist"] });
const c720 = await b.newContext({ viewport: { width: 1280, height: 720 } });
const c576 = await b.newContext({ viewport: { width: 1024, height: 576 } });
async function open(ctx, u, label) {
  const p = await ctx.newPage();
  const log = { bad: [], errors: [], console: [], requests: [], splatFiles: [] };
  p.on("request", (r) => { const x = r.url(); if (x.startsWith(FAKE)) log.requests.push({ method: r.method(), path: new URL(x).pathname }); if (/\/scene\.(ply|spz)(\?|$)/.test(x)) log.splatFiles.push(x.replace(/^https?:\/\/[^/]+/, "")); });
  p.on("response", (r) => { if (r.status() >= 400) log.bad.push(r.status() + " " + r.url().slice(0, 140)); });
  p.on("pageerror", (e) => log.errors.push(String(e).slice(0, 240)));
  p.on("console", (m) => { if (m.type() !== "error") return; const at = m.location()?.url ?? ""; if (!/\/favicon\.ico$/.test(at)) log.console.push((m.text() + (at ? " @ " + at : "")).slice(0, 240)); });
  await p.goto(u, { waitUntil: "load", timeout: 60000 });
  await p.waitForFunction(() => window.__afterframe && (window.__afterframe.ready || window.__afterframe.error), null, { timeout: 120000 }).catch(() => {});
  res.logs[label] = log;
  await p.evaluate(PAGE);
  return p;
}
const noErr = (label) => { const l = res.logs[label]; if (l.bad.length || l.errors.length || l.console.length) fail(`${label}: page / HTTP errors ${[...l.bad, ...l.errors, ...l.console].join("; ").slice(0, 400)}`); };
const settle = async (p, setup, ms = 2500) => {
  await p.evaluate((s) => { const api = window.__afterframeApi; api.pause(false); new Function("api", s)(api); }, setup);
  await sleep(ms);
  await p.evaluate(() => window.__afterframeApi.pause(true));
  await sleep(100);
};
const hudNow = (p) => p.evaluate(() => window.__sv.hud());
const noteHud = (h) => { res.huds.push(h.split("\n").slice(-4).join(" | ")); };
const block = async (name, f) => { try { await f(); } catch (e) { fail(`${name} driver: ` + String(e?.message ?? e).split("\n")[0].slice(0, 300)); } };
const waitReady = (p) => p.waitForFunction(() => window.__afterframe.guess, null, { timeout: 30000 }).catch(() => {});
const prep = (p) => p.evaluate(() => { const api = window.__afterframeApi; api.setModeMove("fly"); api.setMode("raw"); return api.info().spacing; });
const POSES = (sp) => [...CAMS.map((i) => `api.gotoCamera(${i})`), `api.offPath(${OFF_CAM}, ${3 * sp})`, `api.offPath(${OFF_CAM}, ${8 * sp})`];
let plainFrames = null, SP = null;

try {
  await fakeSet("mode=echo&delay_ms=0&loading=0&health_fake=mode&work_long=1024"); await fakeReset();

  // ============================ S1: no repaint=1 ============================
  await block("S1", async () => {
    const pp = await open(c720, U.plain, "plain"); noErr("plain"); await sleep(3000);
    const sp = SP = await prep(pp);
    plainFrames = [];
    for (const pose of POSES(sp)) { await settle(pp, pose); plainFrames.push({ pose: pose.slice(4), ...(await pp.evaluate(() => window.__sv.frameB64())) }); }
    await pp.evaluate(() => { window.__afterframeApi.pause(false); }); await sleep(2500);
    const plainInfo = await pp.evaluate(() => ({ splats: window.__afterframe.splats, fps: window.__afterframe.fps }));
    res.fps.plain = plainInfo.fps;
    await pp.close();

    const ps = await open(c720, U.self, "self_norepaint"); noErr("self_norepaint"); await waitReady(ps); await sleep(3000);
    await ps.evaluate(() => { window.__afterframeApi.pause(false); });
    await sleep(500);
    await prep(ps);
    const st0 = await ps.evaluate(() => ({ g: { ...window.__afterframe.guess }, api: typeof window.__afterframeApi.guess?.repaint, splats: window.__afterframe.splats }));
    const rows = [], flags = { composite: 0, frames: 0 };
    for (let i = 0; i < POSES(sp).length; i++) {
      const pose = POSES(sp)[i];
      await settle(ps, pose);
      const f = await ps.evaluate(() => { const x = window.__sv.frameB64(); x.comp = window.__sv.gs().composite; x.r = window.__sv.gs().r; return x; });
      flags.frames++; if (f.comp) flags.composite++;
      rows.push({ pose: pose.slice(4), r: f.r, ...nodeDiff(f, plainFrames[i]) });
    }
    // the loop itself: composite false at every frame while it runs off the path, the readout, the frame rate (reported)
    await ps.evaluate((sp) => { const api = window.__afterframeApi; api.pause(false); api.offPath(600, 8 * sp); }, sp);
    await sleep(500);
    const loop = await ps.evaluate(async () => { let comp = 0, n = 0; for (let i = 0; i < 90; i++) { await window.__sv.raf(); n++; if (window.__sv.gs().composite) comp++; } return { frames: n, composite: comp }; });
    await sleep(2000);
    const info = await ps.evaluate(() => ({ fps: window.__afterframe.fps, hud: window.__sv.hud(), help: window.__sv.hud().split("\n").find((x) => x.startsWith("G repaint layer")) ?? null }));
    res.fps.selfNoRepaint = info.fps; noteHud(info.hud);
    await ps.screenshot({ path: out + "/s1_self_unarmed_off_path.png" });
    const reqs = res.logs.self_norepaint.requests.length;
    const plainFiles = res.logs.plain.splatFiles, selfFiles = res.logs.self_norepaint.splatFiles;
    res.checks.selfNoRepaint = { self: st0.g.self, parentOk: st0.g.parentOk, error: st0.g.error ?? null, gSplats: st0.g.gSplats, splats: st0.splats, plainSplats: plainInfo.splats, repaintHook: st0.api,
      requestsToService: reqs, plainSplatFiles: plainFiles, selfSplatFiles: selfFiles, loop, frames: rows, hud: info.hud.split("\n").slice(-3).join(" | "), help: info.help };
    const c = res.checks.selfNoRepaint;
    if (c.self !== true || !c.parentOk) fail(`S1: the bundle did not open as a self bundle (self ${c.self}, parentOk ${c.parentOk}, error ${c.error})`);
    if (c.gSplats !== 0) fail(`S1: a second model was loaded (gSplats ${c.gSplats})`);
    if (c.splats !== c.plainSplats) fail(`S1: splat count ${c.splats} against the plain page's ${c.plainSplats}`);
    if (selfFiles.length !== plainFiles.length) fail(`S1: the page requested ${selfFiles.length} splat files, the plain page ${plainFiles.length} (${selfFiles.join(",")} | ${plainFiles.join(",")})`);
    if (c.repaintHook !== "undefined") fail("S1: repaint hooks present without repaint=1");
    if (reqs) fail(`S1: ${reqs} requests to the repaint service without repaint=1`);
    if (flags.composite || loop.composite) fail(`S1: composite true at ${flags.composite} of ${flags.frames} read frames and ${loop.composite} of ${loop.frames} loop frames`);
    for (const r of rows) if (r.maxDiff !== 0) fail(`S1 ${r.pose}: frame differs from the page without guess= on ${(r.diffShare * 100).toFixed(3)} % (max ${r.maxDiff}/255)`);
    if (!/AI repaint not armed/.test(info.hud) || /AI guess/.test(info.hud)) fail(`S1: the readout does not say the repaint is not armed ("${info.hud.split("\n").slice(-3).join(" | ")}")`);
    await ps.close();
  });

  // ============================ S2: repaint=1, moving ============================
  await block("S2", async () => {
    await fakeSet("mode=invert&delay_ms=0"); await fakeReset();
    const p = await open(c720, U.rp, "self_rp_moving"); noErr("self_rp_moving");
    await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
    const sp = await prep(p); SP = sp;
    const st = await p.evaluate(() => ({ self: window.__sv.gs().self, rp: typeof window.__afterframeApi.guess.repaint, avail: window.__sv.rp()?.available }));
    // the drive: 3 s, the pose changes at every frame, the loop runs
    await fakeReset();
    const drive = await p.evaluate(async (sp) => {
      const api = window.__afterframeApi, rv = window.__sv; api.setPathLine(false); api.pause(false);
      const t0 = performance.now(); let k = 0; const o = { frames: 0, composite: 0, rmin: 9, rmax: -1, phases: {}, held: 0 };
      while (performance.now() - t0 < 3000) {
        api.offPath(600, (4 + 4 * Math.abs(Math.sin(k * 0.05))) * sp + k * 1e-5); k++;
        await rv.raf(); const s = rv.gs(), rs = rv.rp();
        o.frames++; if (s.composite) o.composite++; o.rmin = Math.min(o.rmin, s.r); o.rmax = Math.max(o.rmax, s.r); o.phases[rs.phase] = (o.phases[rs.phase] ?? 0) + 1; if (rs.shown) o.held++;
      }
      o.fps = window.__afterframe.fps; o.hud = rv.hud().split("\n").slice(-3).join(" | ");
      return o;
    }, sp);
    res.fps.selfRepaintMoving = drive.fps; noteHud(drive.hud);
    await p.screenshot({ path: out + "/s2_moving_repaint_armed.png" });
    const fs2 = await fakeStats();
    // frames equal the plain page's at the same poses, in the state "the repaint is armed and the view just moved" (arm after the settle, read in the same task)
    await p.evaluate(() => { window.__afterframeApi.setPathLine(true); window.__afterframeApi.guess.repaint.setOn(false); });
    const rows = [];
    for (let i = 0; i < POSES(sp).length; i++) {
      const pose = POSES(sp)[i];
      await settle(p, pose);
      const f = await p.evaluate(() => { const rv = window.__sv; rv.rp(); window.__afterframeApi.guess.repaint.setOn(true); const x = rv.frameB64(); x.comp = rv.gs().composite; x.phase = rv.rp().phase; x.r = rv.gs().r; window.__afterframeApi.guess.repaint.setOn(false); return x; });
      rows.push({ pose: pose.slice(4), r: f.r, composite: f.comp, phase: f.phase, ...(plainFrames ? nodeDiff(f, plainFrames[i]) : { maxDiff: 255 }) });
    }
    res.checks.selfMoving = { self: st.self, repaintHook: st.rp, available: st.avail, drive, postsInDrive: fs2.repaint, frames: rows };
    if (st.self !== true) fail("S2: not a self bundle");
    if (drive.composite) fail(`S2: composite true at ${drive.composite} of ${drive.frames} frames of the drive`);
    if (!(drive.frames > 20) || !(drive.rmax < 1)) fail(`S2: the drive did not stay off the path (frames ${drive.frames}, r up to ${drive.rmax})`);
    if (drive.held) fail(`S2: a repaint was held at ${drive.held} frames of the drive`);
    if (fs2.repaint) fail(`S2: ${fs2.repaint} pictures posted during the drive`);
    for (const r of rows) { if (r.composite) fail(`S2 ${r.pose}: composite true while moving`); if (r.maxDiff !== 0) fail(`S2 ${r.pose}: frame differs from the page without guess= on ${((r.diffShare ?? 1) * 100).toFixed(3)} % (max ${r.maxDiff}/255)`); }
    if (!plainFrames) fail("S2: no plain frames to compare with (S1 did not run)");
    await p.close();
  });

  // ============================ S3 + S4 + S5 at 1024 x 576 (exact: no resize) ============================
  await block("S3/S4/S5", async () => {
    await fakeSet("mode=invert&delay_ms=0"); await fakeReset();
    const p = await open(c576, U.rp, "self_rest"); noErr("self_rest");
    await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
    const sp = await prep(p);
    await p.evaluate(() => { window.__afterframeApi.setPathLine(false); window.__afterframeApi.guess.repaint.setOn(false); });
    await settle(p, `api.offPath(${OFF_CAM}, ${8 * sp})`);
    // --- S3, exact ---
    const r3 = await p.evaluate(async () => {
      const G = window.__afterframeApi.guess, rv = window.__sv;
      const F = rv.frame(), s0 = rv.gs();                                      // the faithful picture (repaint off: direct draw)
      G.repaint.setOn(true); G.repaint.now(); rv.frame();                        // the capture + POST happen in this frame
      const ok = await rv.until(() => rv.rp().shown, 10000);
      G.set(true, false); const P = rv.frame(); const g1 = rv.gs(), s1 = rv.rp();   // marking off: the shown picture is P itself
      G.set(true, true); rv.frame(); const gm = rv.gs();
      await rv.raf();                                                              // the loop writes the readout after the frame: read it one frame later
      const hudMarked = rv.hud().split("\n").slice(-3).join(" | ");
      G.repaint.drop(); G.repaint.setOn(false);
      return { shown: ok, r: g1.r, kappa: g1.kappa, composite: g1.composite, phase: s1.phase, gate: s1.gate, buffer: [P.w, P.h], rBefore: s0.r, compositeBefore: s0.composite, shareMarked: gm.share, hudMarked, ...rv.invdiff(P, F) };
    });
    res.checks.selfRest = { exact1024x576: r3 };
    noteHud(r3.hudMarked);
    if (!r3.shown || r3.phase !== "shown" || !r3.composite || r3.r !== 0) fail(`S3: P not shown at r = 0 (shown ${r3.shown}, phase ${r3.phase}, composite ${r3.composite}, r ${r3.r})`);
    if (!(r3.shareMarked > 0.9)) fail(`S3: marked share ${r3.shareMarked} (need > 0.9)`);
    if (!(r3.within1 >= 0.999)) fail(`S3: P is not the inverse of F within 1/255 on ${(r3.within1 * 100).toFixed(3)} % of pixels (max ${r3.maxDiff})`);
    { const m = /: (\d+) % of view marked/.exec(r3.hudMarked); if (!m || Number(m[1]) <= 90) fail(`S3: the readout's marked percentage is ${m ? m[1] : "missing"} (need > 90)`); }
    if (!r3.hudMarked.includes(LINE_SHOWN) || /AI guess/.test(r3.hudMarked) || !r3.hudMarked.includes("[FAKE repaint service: invert]")) fail(`S3: readout with P shown: "${r3.hudMarked}"`);
    if (r3.compositeBefore) fail("S3: composite was on before any repaint was held");

    // --- S5: the posted picture ---
    // find an off-path pose at r = 0 where the path line is on screen; post with the line ON in the page
    await fakeSet("mode=echo"); await fakeReset();
    const tryPoses = [`api.offPath(${OFF_CAM}, ${8 * sp})`, `api.offPath(${OFF_CAM}, ${3 * sp})`, `api.offPath(${OFF_CAM}, ${12 * sp})`, `api.offPath(${OFF_CAM}, ${20 * sp})`, `api.offPath(300, ${8 * sp})`, `api.offPath(900, ${8 * sp})`];
    let chosen = null, lineRows = [];
    for (const pose of tryPoses) {
      await settle(p, pose, 1200);
      const m = await p.evaluate(() => { const api = window.__afterframeApi, rv = window.__sv; api.setPathLine(false); api.drawDirect(); const F0 = rv.read(); api.setPathLine(true); api.drawDirect(); const F1 = rv.read();
        let n = 0; for (let i = 0; i < F0.length; i += 4) if (F0[i] !== F1[i] || F0[i + 1] !== F1[i + 1] || F0[i + 2] !== F1[i + 2]) n++;
        return { linePixels: n, r: rv.gs().r }; });
      lineRows.push({ pose: pose.slice(4), ...m });
      if (m.linePixels >= 50 && m.r === 0) { chosen = pose; break; }
    }
    if (!chosen) fail(`S5: no pose off the path at r = 0 shows the path line (${JSON.stringify(lineRows)}): the check cannot test it`);
    else {
      const r5 = await p.evaluate(async () => {
        const api = window.__afterframeApi, G = api.guess, rv = window.__sv;
        api.setPathLine(true); G.repaint.setOn(false); G.repaint.drop();
        api.setPathLine(false); api.drawDirect(); const F0 = rv.flip(rv.read());   // the faithful picture, line hidden, rows top-down
        api.setPathLine(true);
        G.repaint.setOn(true); G.repaint.now(); rv.frame();                          // capture + POST in this frame, line ON in the page
        const after = rv.read();                                                      // the frame right after the capture: the line must be there
        api.setPathLine(false); api.drawDirect(); const F0b = rv.read(); api.setPathLine(true);
        let linePx = 0; for (let i = 0; i < after.length; i += 4) if (after[i] !== F0b[i] || after[i + 1] !== F0b[i + 1] || after[i + 2] !== F0b[i + 2]) linePx++;
        const ok = await rv.until(() => rv.rp().phase !== "requesting" && rv.rp().posts > 0, 10000);
        let b64 = ""; const s = F0; for (let i = 0; i < s.length; i += 0x8000) b64 += String.fromCharCode.apply(null, s.subarray(i, i + 0x8000));
        return { answered: ok, w: F0.w, h: F0.h, b64: btoa(b64), lineAfterCapture: linePx, postSize: rv.rp().postSize };
      });
      const last = await fetch(FAKE + "/_fake/last"); const body = Buffer.from(await last.arrayBuffer()), post = decodePng(body), F0 = Buffer.from(r5.b64, "base64");
      let n = 0, mx = 0;
      if (post.w === r5.w && post.h === r5.h) for (let i = 0, j = 0; j < F0.length; i += post.ch, j += 4) { const d = Math.max(Math.abs(post.px[i] - F0[j]), Math.abs(post.px[i + 1] - F0[j + 1]), Math.abs(post.px[i + 2] - F0[j + 2])); if (d) n++; if (d > mx) mx = d; }
      else { n = post.w * post.h; mx = 255; }
      res.checks.selfPosted = { pose: chosen.slice(4), linePixelsOnScreen: lineRows.at(-1).linePixels, lineAfterCapture: r5.lineAfterCapture, answered: r5.answered, posted: [post.w, post.h], canvas: [r5.w, r5.h], differShare: n / (post.w * post.h), maxDiff: mx };
      if (!r5.answered) fail("S5: the service was not asked / did not answer");
      if (mx !== 0) fail(`S5: the posted picture differs from the faithful picture (line hidden) on ${(100 * n / (post.w * post.h)).toFixed(3)} % of pixels (max ${mx}/255; sizes ${post.w}x${post.h} against ${r5.w}x${r5.h})`);
      if (!(r5.lineAfterCapture >= 50)) fail(`S5: the path line was not on screen in the frame after the capture (${r5.lineAfterCapture} pixels)`);
      await p.evaluate(() => window.__afterframeApi.setPathLine(false));
    }

    // --- S4: a key press while P is shown, the loop running ---
    await fakeSet("mode=invert"); await fakeReset();
    await p.evaluate((pose) => { const api = window.__afterframeApi; api.guess.repaint.drop(); api.guess.repaint.setOn(true); api.setPathLine(false); api.pause(false); new Function("api", pose)(api); }, chosen ?? `api.offPath(${OFF_CAM}, ${8 * sp})`);
    const shown = await p.evaluate(() => window.__sv.until(() => window.__sv.rp().shown, 15000));
    await sleep(300);
    await p.screenshot({ path: out + "/s3_rest_repaint_marked_1024.png" });
    const before = await p.evaluate(() => ({ key: window.__sv.rp().key, shown: window.__sv.rp().shown, hud: window.__sv.hud() }));
    noteHud(before.hud);
    await p.evaluate(() => { window.__s4 = []; window.__s4run = true; (async () => { while (window.__s4run) { await window.__sv.raf(); const rs = window.__sv.rp(), g = window.__sv.gs(); window.__s4.push({ key: rs.key, shown: rs.shown, phase: rs.phase, composite: g.composite, hud: window.__sv.hud().split("\n").slice(-2).join(" | ") }); } })(); });
    await sleep(150);
    await p.mouse.click(512, 288);                      // focus (a click does not move the camera)
    await sleep(150);
    await p.keyboard.press("KeyW", { delay: 60 });      // one key press
    await sleep(400);
    const seq = await p.evaluate(() => { window.__s4run = false; return window.__s4; });
    const k0 = before.key, firstNew = seq.findIndex((x) => x.key !== k0);
    const after = firstNew >= 0 ? seq[firstNew] : null;
    res.checks.selfKey = { shownBefore: shown && before.shown, frames: seq.length, firstNewPoseFrame: firstNew, after, frameBefore: firstNew > 0 ? seq[firstNew - 1] : null };
    if (after) noteHud(after.hud);
    if (!shown || !before.shown) fail("S4: P was not shown before the key press");
    else if (!after) fail("S4: the key press did not change the pose");
    else if (after.shown || after.composite || after.phase !== "moving" || !after.hud.includes(WAITING)) fail(`S4: on the first frame with a new pose: shown ${after.shown}, composite ${after.composite}, phase ${after.phase}, hud "${after.hud}"`);
    await p.close();
  });

  // ============================ S3 in the gate's domain, 1280 x 720 ============================
  await block("S3gate", async () => {
    await fakeSet("mode=echo&delay_ms=0"); await fakeReset();
    const p = await open(c720, U.rp, "self_gate"); noErr("self_gate");
    await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
    const sp = await prep(p);
    await p.evaluate(() => { window.__afterframeApi.setPathLine(false); window.__afterframeApi.guess.repaint.setOn(false); });
    // a pose with r = 0 and kappa inside the gate's domain (<= 0.373): search the side step
    let pose = null, found = [];
    for (const d of [4, 6, 8, 10, 12, 16, 20, 30].map((k) => k * sp)) {
      await settle(p, `api.offPath(${OFF_CAM}, ${d})`, 900);    // the loop updates r and kappa; a direct draw does not
      const q = await p.evaluate(() => ({ r: window.__sv.gs().r, kappa: window.__sv.gs().kappa }));
      found.push({ d, ...q }); if (q.r === 0 && q.kappa <= 0.35) { pose = `api.offPath(${OFF_CAM}, ${d})`; break; }
    }
    if (!pose) fail(`S3 gate: no pose with r = 0 and kappa in the gate's domain (${JSON.stringify(found)})`);
    else {
      await settle(p, pose);
      const once = (mode) => p.evaluate(async () => {
        const G = window.__afterframeApi.guess, rv = window.__sv; G.repaint.drop(); G.repaint.setOn(true); G.repaint.now(); rv.frame();
        await rv.until(() => { const s = rv.rp(); return s.phase === "shown" || s.phase === "withheld" || s.phase === "error"; }, 10000);
        rv.frame(); const g = rv.gs(), s = rv.rp(), hud = rv.hud().split("\n").slice(-3).join(" | ");
        G.repaint.drop(); G.repaint.setOn(false);
        return { phase: s.phase, shown: s.shown, gate: s.gate, change: s.change, composite: g.composite, share: g.share, r: g.r, kappa: g.kappa, hud, buffer: s.postSize };
      });
      await fakeSet("mode=echo"); const echo = await once();
      await fakeSet("mode=invert"); const inv = await once();
      // and the screenshots through the running loop
      await fakeSet("mode=echo"); await fakeReset();
      await p.evaluate((pose) => { const api = window.__afterframeApi; api.guess.repaint.drop(); api.guess.repaint.setOn(true); api.pause(false); new Function("api", pose)(api); }, pose);
      await p.evaluate(() => window.__sv.until(() => window.__sv.rp().phase === "withheld", 15000)); await sleep(400);
      await p.screenshot({ path: out + "/s3_gate_withheld_echo.png" });
      const hw = await hudNow(p); noteHud(hw);
      res.checks.selfRest.gateDomain = { pose, echo, invert: inv, withheldHudLine: hw.split("\n").slice(-2).join(" | ") };
      if (echo.gate !== "on") fail(`S3 gate: the gate was not in its domain (gate ${echo.gate}, kappa ${echo.kappa}, buffer ${JSON.stringify(echo.buffer)})`);
      if (echo.phase !== "withheld" || echo.shown || echo.composite || !(echo.change < 7.77) || !echo.hud.includes("showing the filmed model") || /AI guess/.test(echo.hud)) fail(`S3 gate echo: ${JSON.stringify(echo)}`);
      if (inv.phase !== "shown" || !inv.shown || !(inv.share > 0.9)) fail(`S3 gate invert: ${JSON.stringify(inv)}`);
    }
    await p.close();
  });

  // ============================ readout, keys ============================
  await block("readout", async () => {
    await fakeSet("mode=echo"); await fakeReset();
    const p = await open(c720, U.rp, "self_keys"); noErr("self_keys");
    await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
    const sp = await prep(p);
    await p.evaluate((sp) => { const api = window.__afterframeApi; api.pause(false); api.offPath(600, 8 * sp); }, sp);
    await sleep(300);
    await p.mouse.click(640, 360);
    const h = {};
    h.waitingOrShown = await hudNow(p);
    await p.keyboard.press("KeyR"); await sleep(300); h.rOff = await hudNow(p); const rpOff = await p.evaluate(() => ({ on: window.__sv.rp().on, phase: window.__sv.rp().phase }));
    await p.keyboard.press("KeyR"); await sleep(300);
    await p.keyboard.press("KeyG"); await sleep(300); h.gOff = await hudNow(p); const gOff = await p.evaluate(() => ({ on: window.__sv.gs().on, composite: window.__sv.gs().composite }));
    await p.keyboard.press("KeyG"); await sleep(300);
    for (const v of Object.values(h)) noteHud(v);
    const help = h.waitingOrShown.split("\n").find((x) => x.startsWith("G repaint layer")) ?? null;
    res.checks.readout = { rKey: { ...rpOff, hud: h.rOff.split("\n").slice(-2).join(" | ") }, gKey: { ...gOff, hud: h.gOff.split("\n").slice(-2).join(" | ") }, help };
    if (rpOff.on || rpOff.phase !== "off" || !h.rOff.includes("AI repaint off (R): showing the filmed model, nothing generated")) fail(`readout: R key: ${JSON.stringify(res.checks.readout.rKey)}`);
    if (gOff.on || gOff.composite || !h.gOff.includes("AI repaint layer off (G): showing the filmed model, nothing generated")) fail(`readout: G key: ${JSON.stringify(res.checks.readout.gKey)}`);
    if (!help || !help.includes("R AI repaint on rest")) fail(`readout: the help line is "${help}"`);
    await p.close();
  });
  const bad = res.huds.filter((h) => /AI guess/.test(h));
  res.checks.noAiGuessWords = { hudsSeen: res.huds.length, saying: bad.length };
  if (bad.length) fail(`readout: ${bad.length} readouts say "AI guess" in self mode: ${bad[0]}`);
  res.checks.fakeStatsAtEnd = await fakeStats();
} catch (e) { fail("driver: " + String(e).slice(0, 300)); }
await b.close();
res.pass = res.fails.length === 0;
res.pictures = ["s1_self_unarmed_off_path.png", "s2_moving_repaint_armed.png", "s3_rest_repaint_marked_1024.png", "s3_gate_withheld_echo.png"].filter((f) => fs.existsSync(out + "/" + f)).map((f) => out + "/" + f);
delete res.huds;
console.log(JSON.stringify(res, null, 1));
process.exit(res.pass ? 0 : 1);
