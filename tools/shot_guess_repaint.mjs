// The viewer's "AI repaint on rest" (run pq-20261114-guess, DESIGN_P section 2): known answers K-V1..K-V8, the fake tag, and the screenshot mode.
// REVIEW_PV fixes: fakeTag = /health's "fake" sent as the boolean true (package S's server) gives "[FAKE repaint service]" with no mode,
// a mode string gives "[FAKE repaint service: <mode>]" (K-V2, invert); K-V8 = window 1920 x 1080 at pr 2 (a 3840 x 2160 buffer): the
// capture is posted at the service's work size (1024 x 576 PNG under 2.5 MB, equal to the area average of G within 1/255), shown the
// right way up, and the hitch of one rest is measured (paused frame cost and the running loop's longest frame gap).
// Called through tools/shot_guess.mjs:
//
//   node tools/shot_guess.mjs --repaint-known OUT NEW FAKE OLD538 OLD79
//     NEW    the viewer under test, e.g. http://localhost:5394 (public folder with owner_room4_all3 + guess_fixture_couch)
//     FAKE   tools/guess_repaint_fake.mjs, e.g. http://127.0.0.1:5397 (its /_fake/* control endpoints are used)
//     OLD538 the same viewer at 538b05e, OLD79 at 79bbd31, both served with the same public folder
//     Prints one JSON object; exit 0 when every check passes. Pictures in OUT (to be LOOKED AT; this script cannot).
//
//   node tools/shot_guess.mjs --repaint-shots OUT URL [--size 1280x720] [--wait-s 20]
//     URL    a viewer link with guess=, repaint=1 and pose= (the real service, or a fake)
//     Waits for the repaint to be shown (phase "shown", up to --wait-s), then saves four screenshots with a state JSON each:
//     3_repaint_marked, 4_repaint_unmarked, 2_guess_marked (repaint off), 1_faithful (layer off). Exit 0 when all four were saved
//     with the repaint shown in 3 and 4.
import { createRequire } from "node:module";
import fs from "node:fs";
import { decodePng } from "./guess_repaint_fake.mjs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const BUNDLE = "owner_room4_all3", GUESS = "guess_fixture_couch", OFF_CAM = 600, DEAD = "http://127.0.0.1:5399";
const LINE_SHOWN = "AI repaint of this resting view (Difix, research-only, not filmed):";

const PAGE = `
  window.__rv = {
    read() { const gl = document.querySelector("canvas").getContext("webgl2"); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
             const px = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); px.w = w; px.h = h; return px; },
    b64(px) { let s = ""; for (let i = 0; i < px.length; i += 0x8000) s += String.fromCharCode.apply(null, px.subarray(i, i + 0x8000)); return btoa(s); },
    // one frame through the loop's own path, from the current pose (drawDirect applies yaw / pitch, as the loop's update does)
    frame() { const api = window.__afterframeApi; api.drawDirect(); if (api.guess) api.guess.drawNow(); return window.__rv.read(); },
    frameB64() { const px = window.__rv.frame(); return { w: px.w, h: px.h, b64: window.__rv.b64(px) }; },
    diff(a, b) { let n = 0, w1 = 0, mx = 0; for (let i = 0; i < a.length; i += 4) { const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
      if (d > 0) n++; if (d <= 1) w1++; if (d > mx) mx = d; } const N = a.length / 4; return { diffShare: n / N, within1: w1 / N, maxDiff: mx }; },
    px(a, x, y) { const i = (y * a.w + x) * 4; return [a[i], a[i + 1], a[i + 2]]; },
    rp() { return window.__afterframeApi.guess.repaint.state(); },
    hud() { return document.getElementById("hud").textContent; },
    async until(f, ms) { const t = performance.now(); while (!f()) { if (performance.now() - t > ms) return false; await new Promise((r) => setTimeout(r, 25)); } return true; },
    raf() { return new Promise((r) => requestAnimationFrame(() => r())); },
    // one frame through the loop's own guess path only, finished by a 1-pixel read: its cost in ms
    tframe() { const api = window.__afterframeApi, gl = document.querySelector("canvas").getContext("webgl2"), one = new Uint8Array(4);
               const t = performance.now(); api.guess.drawNow(); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, one); return performance.now() - t; },
    flip(a) { const w = a.w, h = a.h, o = new Uint8Array(a.length); for (let y = 0; y < h; y++) o.set(a.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4); o.w = w; o.h = h; return o; },
    // mean and max over the pixels of the largest RGB channel difference, in 1/255
    dstat(a, b) { let s = 0, mx = 0; for (let i = 0; i < a.length; i += 4) { const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2])); s += d; if (d > mx) mx = d; }
      return { mean: +(s / (a.length / 4)).toFixed(3), max: mx }; },
    // area average: each target pixel = the coverage-weighted mean of the source pixels under it (RGB, alpha 255), rows kept in their order
    area(a, W, H, w, h) { const o = new Uint8Array(w * h * 4), sx = W / w, sy = H / h;
      for (let j = 0; j < h; j++) { const y0 = j * sy, y1 = y0 + sy, ya = Math.floor(y0), yb = Math.min(H, Math.ceil(y1));
        for (let i = 0; i < w; i++) { const x0 = i * sx, x1 = x0 + sx, xa = Math.floor(x0), xb = Math.min(W, Math.ceil(x1)); let r = 0, g = 0, b = 0, ws = 0;
          for (let y = ya; y < yb; y++) { const wy = Math.min(y + 1, y1) - Math.max(y, y0);
            for (let x = xa; x < xb; x++) { const wt = (Math.min(x + 1, x1) - Math.max(x, x0)) * wy, k = (y * W + x) * 4; r += a[k] * wt; g += a[k + 1] * wt; b += a[k + 2] * wt; ws += wt; } }
          const q = (j * w + i) * 4; o[q] = Math.round(r / ws); o[q + 1] = Math.round(g / ws); o[q + 2] = Math.round(b / ws); o[q + 3] = 255; } }
      o.w = w; o.h = h; return o; },
  };`;

function nodeDiff(a, b) {
  const A = Buffer.from(a.b64, "base64"), B = Buffer.from(b.b64, "base64");
  if (a.w !== b.w || a.h !== b.h || A.length !== B.length) return { sizeA: [a.w, a.h], sizeB: [b.w, b.h], maxDiff: 255, diffShare: 1 };
  let n = 0, mx = 0;
  for (let i = 0; i < A.length; i += 4) { const d = Math.max(Math.abs(A[i] - B[i]), Math.abs(A[i + 1] - B[i + 1]), Math.abs(A[i + 2] - B[i + 2])); if (d) n++; if (d > mx) mx = d; }
  return { diffShare: n / (A.length / 4), maxDiff: mx, size: [a.w, a.h] };
}

export async function run(mode, args) {
  if (mode === "--repaint-shots") return shots(args);
  if (mode === "--repaint-known") return known(args);
  console.error("modes: --repaint-known OUT NEW FAKE OLD538 OLD79 | --repaint-shots OUT URL [--size WxH] [--wait-s S]"); return 2;
}

async function launch() { return chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist"] }); }
function opener(res, watchHosts) {
  return async (ctx, u, label, { allowRefused = null } = {}) => {
    const p = await ctx.newPage();
    const log = { bad: [], errors: [], console: [], repaintReq: [], ignored: [] };
    p.on("request", (r) => { const x = r.url(); if (watchHosts.some((h) => x.startsWith(h)) || /\/(health|repaint)(\?|$)/.test(new URL(x).pathname))
      log.repaintReq.push({ t: Date.now(), method: r.method(), url: x.slice(0, 120) }); });
    p.on("response", (r) => { if (r.status() >= 400) log.bad.push(r.status() + " " + r.url().slice(0, 140)); });
    p.on("pageerror", (e) => log.errors.push(String(e).slice(0, 240)));
    p.on("console", (m) => { if (m.type() !== "error") return; const at = m.location()?.url ?? "", t = m.text();
      if (/\/favicon\.ico$/.test(at) || (allowRefused && at.startsWith(allowRefused) && /ERR_CONNECTION_REFUSED|Failed to load resource/.test(t))) log.ignored.push((t + " @ " + at).slice(0, 160));
      else log.console.push((t + (at ? " @ " + at : "")).slice(0, 240)); });
    log.t0 = Date.now();
    await p.goto(u, { waitUntil: "load", timeout: 60000 });
    await p.waitForFunction(() => window.__afterframe && (window.__afterframe.ready || window.__afterframe.error), null, { timeout: 120000 }).catch(() => {});
    res.logs[label] = log;
    await p.evaluate(PAGE);
    return p;
  };
}
const settle = async (p, setup, ms = 2000) => {
  await p.evaluate((s) => { const api = window.__afterframeApi; api.pause(false); new Function("api", s)(api); }, setup);
  await sleep(ms);
  await p.evaluate(() => window.__afterframeApi.pause(true));
  await sleep(100);
};
const strip = (s) => s.replace(/fps [0-9.]+/, "fps _");

// =====================================================================================================================================
async function known([out, NEW, FAKE, OLD538, OLD79]) {
  if (!out || !NEW || !FAKE || !OLD538 || !OLD79) { console.error("usage: --repaint-known OUT NEW FAKE OLD538 OLD79"); return 2; }
  fs.mkdirSync(out, { recursive: true });
  const res = { new: NEW, fake: FAKE, old538: OLD538, old79: OLD79, checks: {}, fails: [], logs: {} };
  const fail = (w) => res.fails.push(w);
  const fake = async (path) => (await fetch(FAKE + path)).json();
  const fakeSet = (q) => fake("/_fake/set?" + q), fakeStats = () => fake("/_fake/stats"), fakeReset = () => fake("/_fake/reset");
  const L = (base, q) => base + "/?" + new URLSearchParams(q).toString();
  const withRp = { bundle: BUNDLE, guess: GUESS, repaint: "1", repaint_url: FAKE, pr: "1" };
  const b = await launch();
  const open = opener(res, [FAKE, DEAD]);
  const c720 = await b.newContext({ viewport: { width: 1280, height: 720 } });
  const c576 = await b.newContext({ viewport: { width: 1024, height: 576 } });
  const block = async (name, f) => { try { await f(); } catch (e) { fail(`${name} driver: ` + String(e?.message ?? e).split("\n")[0].slice(0, 300)); } };
  const noErr = (label) => { const l = res.logs[label]; if (l.bad.length || l.errors.length || l.console.length) fail(`${label}: page / HTTP errors ${[...l.bad, ...l.errors, ...l.console].join("; ").slice(0, 400)}`); };
  const openRp = async (ctx, q, label, opt) => {
    const p = await open(ctx, L(NEW, q), label, opt);
    await p.waitForFunction(() => window.__afterframe.guess?.repaint && window.__afterframeApi?.guess?.repaint, null, { timeout: 60000 }).catch(() => {});
    return p;
  };
  try {
    await fakeSet("mode=echo&delay_ms=0&loading=0&health_fake=mode"); await fakeReset();

    // ---------------- K-V5: the default path is today's ----------------
    await block("K-V5", async () => {
      const poses = (sp) => [`api.gotoCamera(${OFF_CAM})`, `api.offPath(${OFF_CAM}, ${3 * sp})`, `api.offPath(${OFF_CAM}, ${8 * sp})`];
      const grab = async (p, sp) => { const fr = []; for (const pose of poses(sp)) { await settle(p, pose, 2500); fr.push({ pose: pose.slice(4), ...(await p.evaluate(() => window.__rv.frameB64())), hud: strip(await p.evaluate(() => window.__rv.hud())) }); } return fr; };
      const prep = (p) => p.evaluate(() => { window.__afterframeApi.setModeMove("fly"); return window.__afterframeApi.info().spacing; });
      res.checks.KV5 = {};
      for (const [tag, qNew, qOld, OLD] of [
        ["guessNoRepaint", { bundle: BUNDLE, guess: GUESS, repaint_url: FAKE, pr: "1" }, { bundle: BUNDLE, guess: GUESS, pr: "1" }, OLD538],
        ["noGuess", { bundle: BUNDLE, repaint: "1", repaint_url: FAKE, pr: "1" }, { bundle: BUNDLE, pr: "1" }, OLD79]]) {
        await fakeReset();
        const pn = await open(c720, L(NEW, qNew), "KV5_new_" + tag); noErr("KV5_new_" + tag);
        await sleep(3000);
        const sp = await prep(pn);
        const fN = await grab(pn, sp);
        const st = await pn.evaluate(() => ({ g: window.__afterframe.guess ? Object.keys(window.__afterframe.guess) : null, hasRp: !!window.__afterframe.guess?.repaint,
          apiRp: typeof window.__afterframeApi.guess?.repaint }));
        const h0 = strip(await pn.evaluate(() => window.__rv.hud()));
        await pn.evaluate(() => window.__afterframeApi.pause(false)); await pn.mouse.click(640, 360); await pn.keyboard.press("KeyR"); await sleep(800);
        const h1 = strip(await pn.evaluate(() => window.__rv.hud()));
        const reqs = res.logs["KV5_new_" + tag].repaintReq.length, fs1 = await fakeStats();
        await pn.close();
        const po = await open(c720, L(OLD, qOld), "KV5_old_" + tag); noErr("KV5_old_" + tag);
        await sleep(3000);
        await prep(po);
        const fO = await grab(po, sp);
        await po.close();
        const rows = fN.map((x, i) => ({ pose: x.pose, ...nodeDiff(x, fO[i]), hudSame: x.hud === fO[i].hud }));
        res.checks.KV5[tag] = { rows, requestsToService: reqs, fake: { health: fs1.health, repaint: fs1.repaint, options: fs1.options }, guessKeys: st.g, stateHasRepaint: st.hasRp, apiRepaint: st.apiRp,
          rKeyChangesNothing: h0 === h1, hudMentionsRepaint: /repaint/i.test(h0 + h1) };
        if (reqs || fs1.health || fs1.repaint || fs1.options) fail(`K-V5 ${tag}: ${reqs} requests to the repaint service (fake saw health ${fs1.health}, repaint ${fs1.repaint})`);
        if (st.hasRp || st.apiRp !== "undefined") fail(`K-V5 ${tag}: repaint state / hooks present without repaint=1 and guess=`);
        if (h0 !== h1 || /repaint/i.test(h0 + h1)) fail(`K-V5 ${tag}: R changed the HUD or the HUD mentions repaint`);
        for (const r of rows) if (r.maxDiff !== 0 || !r.hudSame) fail(`K-V5 ${tag} ${r.pose}: frame differs from ${tag === "noGuess" ? "79bbd31" : "538b05e"} on ${(r.diffShare * 100).toFixed(3)} % (max ${r.maxDiff}/255), HUD same ${r.hudSame}`);
      }
    });

    // ---------------- K-V1: identity (echo) fake at 1024 x 576, pr 1, path line hidden ----------------
    await block("K-V1", async () => {
      await fakeSet("mode=echo&delay_ms=0"); await fakeReset();
      const p = await openRp(c576, withRp, "KV1"); noErr("KV1");
      await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
      const sp = await p.evaluate(() => { const api = window.__afterframeApi; api.setModeMove("fly"); api.setPathLine(false); api.setMode("raw"); api.guess.repaint.setOn(false); return api.info().spacing; });
      res.checks.KV1 = [];
      for (const k of [8, 3]) {
        await settle(p, `api.offPath(${OFF_CAM}, ${k * sp})`, 2500);
        const r = await p.evaluate(async () => {
          const G = window.__afterframeApi.guess, rv = window.__rv;
          G.repaint.setOn(true); G.repaint.now(); rv.frame();                       // the capture + POST happen in this frame
          const ok = await rv.until(() => rv.rp().shown, 10000);
          const P = rv.frame(); const g1 = G.state(), s1 = rv.rp();
          G.repaint.drop(); G.repaint.setOn(false);
          const Gf = rv.frame(); const g2 = G.state();
          return { shown: ok, phaseWithP: g1.repaint.phase, r: +g1.r.toFixed(4), shareWithP: g1.share, shareWithG: g2.share, posts: s1.posts, answerSize: s1.answerSize, buffer: [P.w, P.h], ...rv.diff(P, Gf) };
        });
        const st = await fakeStats();
        r.posted = st.lastPost ? { kind: st.lastPost.kind, w: st.lastPost.w, h: st.lastPost.h, colourType: st.lastPost.colourType, contentType: st.lastPost.contentType, bytes: st.lastPost.bytes } : null;
        res.checks.KV1.push({ spacings: k, ...r });
        if (!r.shown || r.phaseWithP !== "shown" || r.within1 !== 1 || !r.posted || r.posted.kind !== "png" || r.posted.w !== 1024 || r.posted.h !== 576 || r.posted.contentType !== "image/png")
          fail(`K-V1 ${k} spacings: shown ${r.shown} phase ${r.phaseWithP}, P vs G within 1/255 on ${(r.within1 * 100).toFixed(3)} % (max ${r.maxDiff}), posted ${JSON.stringify(r.posted)}`);
      }
      await p.close();
    });

    // ---------------- K-V2 invert at r = 0 (+ orientation with the quad picture), K-V3 move, pictures ----------------
    await block("K-V2/3", async () => {
      await fakeSet("mode=invert&delay_ms=0"); await fakeReset();
      const p = await openRp(c720, withRp, "KV2"); noErr("KV2");
      await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
      const sp = await p.evaluate(() => { const api = window.__afterframeApi; api.setModeMove("fly"); api.setPathLine(false); api.setMode("raw"); api.guess.repaint.setOn(false); return api.info().spacing; });
      await settle(p, `api.offPath(${OFF_CAM}, ${8 * sp})`, 2500);
      res.poseText8 = await p.evaluate(() => window.__afterframeApi.pose());
      const r2 = await p.evaluate(async () => {
        const G = window.__afterframeApi.guess, rv = window.__rv;
        G.repaint.setOn(true); G.repaint.now(); rv.frame();
        const ok = await rv.until(() => rv.rp().shown, 10000);
        rv.frame(); const g = G.state();
        return { shown: ok, r: g.r, share: g.share, phase: g.repaint.phase, ms: g.repaint.ms };
      });
      await p.evaluate(() => window.__afterframeApi.pause(false)); await sleep(1500);
      r2.hud = (await p.evaluate(() => window.__rv.hud())).split("\n").slice(-3).join(" | ");
      r2.loopPhase = (await p.evaluate(() => window.__rv.rp())).phase;
      await p.screenshot({ path: out + "/repaint_marked.png" });
      await p.evaluate(() => window.__afterframeApi.guess.set(true, false)); await sleep(1200);
      r2.hudMarkOff = (await p.evaluate(() => window.__rv.hud())).split("\n").slice(-2).join(" | ");
      await p.screenshot({ path: out + "/repaint_unmarked.png" });
      await p.evaluate(() => window.__afterframeApi.guess.set(true, true));
      res.checks.KV2 = r2;
      if (!r2.shown || !(r2.r === 0) || !(r2.share >= 0.95) || !r2.hud.includes(LINE_SHOWN) || !/% of view marked magenta/.test(r2.hud) || r2.loopPhase !== "shown" ||
          !r2.hud.includes("[FAKE repaint service: invert]"))
        fail(`K-V2: shown ${r2.shown} r ${r2.r} marked share ${r2.share} loop phase ${r2.loopPhase} HUD "${r2.hud}"`);
      if (!/AI repaint shown, marking OFF \(X\)/.test(r2.hudMarkOff)) fail(`K-V2: marking-off HUD does not name the repaint: "${r2.hudMarkOff}"`);

      // orientation: the quad picture (top-left red, top-right green, bottom-left blue, bottom-right yellow), marking off, r = 0
      await p.evaluate(() => window.__afterframeApi.pause(true)); await fakeSet("mode=quad");
      res.checks.orientation = await p.evaluate(async () => {
        const G = window.__afterframeApi.guess, rv = window.__rv;
        G.set(true, false); G.repaint.drop(); G.repaint.now(); rv.frame();
        const ok = await rv.until(() => rv.rp().shown, 10000);
        const a = rv.frame(), w = a.w, h = a.h;   // readPixels rows run bottom-up
        const got = { tl: rv.px(a, w >> 2, (3 * h) >> 2), tr: rv.px(a, (3 * w) >> 2, (3 * h) >> 2), bl: rv.px(a, w >> 2, h >> 2), br: rv.px(a, (3 * w) >> 2, h >> 2) };
        G.set(true, true);
        return { shown: ok, r: G.state().r, answerSize: rv.rp().answerSize, ...got };
      });
      const want = { tl: [230, 30, 30], tr: [30, 230, 30], bl: [30, 30, 230], br: [230, 230, 30] }, o = res.checks.orientation;
      for (const k of Object.keys(want)) if (!o[k] || o[k].some((v, i) => Math.abs(v - want[k][i]) > 1)) fail(`orientation: ${k} is ${o[k]} (want ${want[k]})`);

      // K-V3: P shown (invert), the camera moves: that frame is phase "moving" and equals the no-repaint guess frame exactly
      await fakeSet("mode=invert");
      res.checks.KV3 = await p.evaluate(async (sp) => {
        const api = window.__afterframeApi, G = api.guess, rv = window.__rv;
        G.repaint.drop(); G.repaint.now(); rv.frame();
        const ok = await rv.until(() => rv.rp().shown, 10000);
        rv.frame(); const before = rv.rp().phase;
        api.offPath(600, 7 * sp);
        const A = rv.frame(); const sA = rv.rp();
        G.repaint.setOn(false); const B = rv.frame(); G.repaint.setOn(true);
        return { shownBefore: ok, phaseBefore: before, phaseAfterMove: sA.phase, shownAfterMove: sA.shown, ...rv.diff(A, B) };
      }, sp);
      // ... and through the running loop: one frame after the move the phase is "moving" and nothing is held
      await settle(p, `api.offPath(${OFF_CAM}, ${8 * sp})`, 10);
      res.checks.KV3.loop = await p.evaluate(async (sp) => {
        const api = window.__afterframeApi, rv = window.__rv; api.pause(false);
        const ok = await rv.until(() => rv.rp().shown, 8000);
        api.offPath(600, 7 * sp); await rv.raf(); const s = rv.rp();
        return { shownBeforeMove: ok, phase: s.phase, shown: s.shown };
      }, sp);
      const k3 = res.checks.KV3;
      if (!k3.shownBefore || k3.phaseBefore !== "shown" || k3.phaseAfterMove !== "moving" || k3.shownAfterMove || k3.maxDiff !== 0) fail(`K-V3: ${JSON.stringify(k3)}`);
      if (!k3.loop.shownBeforeMove || k3.loop.phase !== "moving" || k3.loop.shown) fail(`K-V3 loop: ${JSON.stringify(k3.loop)}`);

      // help line: its own line, lists R, inside the window
      await sleep(800);
      res.checks.helpLine = await p.evaluate(() => {
        const el = document.getElementById("hud"), lines = el.textContent.split("\n"), line = lines.find((x) => x.startsWith("G guess layer · X AI marking")) ?? null;
        const node = el.firstChild, at = line ? node.textContent.indexOf("\n" + line) + 1 : -1; let rect = null;
        if (at > 0) { const rg = document.createRange(); rg.setStart(node, at); rg.setEnd(node, at + line.length); const q = rg.getBoundingClientRect(); rect = { left: q.left, right: q.right, bottom: q.bottom }; }
        return { line, rect, innerWidth: innerWidth, innerHeight: innerHeight };
      });
      const hl = res.checks.helpLine;
      if (!hl.line || !hl.line.includes("R AI repaint on rest") || !hl.rect || !(hl.rect.right <= hl.innerWidth && hl.rect.bottom <= hl.innerHeight)) fail(`helpLine: ${JSON.stringify(hl)}`);

      // R toggles
      await p.mouse.click(640, 360); await p.keyboard.press("KeyR"); await sleep(400);
      const t1 = await p.evaluate(() => ({ s: window.__rv.rp(), hud: window.__rv.hud().split("\n").slice(-1)[0] }));
      await p.keyboard.press("KeyR"); await sleep(400);
      const t2 = await p.evaluate(() => window.__rv.rp());
      res.checks.rKey = { offOn: t1.s.on, offPhase: t1.s.phase, offHud: t1.hud, backOn: t2.on };
      if (t1.s.on || t1.s.phase !== "off" || !/AI repaint off \(R\)/.test(t1.hud) || !t2.on) fail(`R key: ${JSON.stringify(res.checks.rKey)}`);
      noErr("KV2");
      await p.close();
    });

    // ---------------- K-V4: no service ----------------
    await block("K-V4", async () => {
      const p = await openRp(c720, { ...withRp, repaint_url: DEAD }, "KV4", { allowRefused: DEAD });
      const l = res.logs.KV4; if (l.errors.length || l.console.length) fail(`KV4: page errors ${[...l.errors, ...l.console].join("; ").slice(0, 300)}`);
      const sp = await p.evaluate(() => { const api = window.__afterframeApi; api.setModeMove("fly"); api.setPathLine(false); api.setMode("raw"); return api.info().spacing; });
      await p.evaluate((sp) => { const api = window.__afterframeApi; api.pause(false); api.offPath(600, 8 * sp); }, sp);
      await sleep(12000);
      const s = await p.evaluate(() => ({ rp: window.__rv.rp(), hud: window.__rv.hud().split("\n").slice(-3).join(" | ") }));
      await p.screenshot({ path: out + "/repaint_absent.png" });
      await p.evaluate(() => window.__afterframeApi.pause(true)); await sleep(100);
      const d = await p.evaluate(() => { const G = window.__afterframeApi.guess, rv = window.__rv; const A = rv.frame(); const ph = rv.rp().phase; G.repaint.setOn(false); const B = rv.frame(); G.repaint.setOn(true); return { phase: ph, ...rv.diff(A, B) }; });
      const hs = l.repaintReq.filter((x) => x.url.startsWith(DEAD + "/health")).map((x) => x.t), gaps = hs.slice(1).map((t, i) => t - hs[i]);
      res.checks.KV4 = { available: s.rp.available, phase: s.rp.phase, posts: s.rp.posts, hud: s.hud, healthRequests: hs.length, healthGapsMs: gaps, posts2: l.repaintReq.filter((x) => x.method === "POST").length, frame: d, ignoredConsole: l.ignored.length };
      if (s.rp.available !== false || s.rp.phase !== "unavailable" || s.rp.posts !== 0 || !s.hud.includes("AI repaint: service not running (tools/guess_repaint.sh start)")) fail(`K-V4: ${JSON.stringify(res.checks.KV4)}`);
      if (hs.length < 2 || hs.length > 4 || gaps.some((g) => g < 4900)) fail(`K-V4: /health ${hs.length} times, gaps ${gaps} ms (want once at start, then at most every 5 s)`);
      if (d.maxDiff !== 0) fail(`K-V4: picture with repaint on (no service) differs from repaint off on ${(d.diffShare * 100).toFixed(3)} % (max ${d.maxDiff})`);
      await p.close();
    });

    // ---------------- K-V6 (r = 1, no POST) and K-V7 (one POST per rested pose; a move during a slow answer) ----------------
    await block("K-V6/7", async () => {
      await fakeSet("mode=echo&delay_ms=0"); await fakeReset();
      const p = await openRp(c720, withRp, "KV67"); noErr("KV67");
      await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
      const sp = await p.evaluate(() => { const api = window.__afterframeApi; api.setModeMove("fly"); api.setPathLine(true); api.setMode("raw"); api.pause(false); return api.info().spacing; });
      const go = (pose) => p.evaluate((s) => new Function("api", s)(window.__afterframeApi), pose);
      const rp = () => p.evaluate(() => window.__rv.rp());
      // K-V6
      await go(`api.gotoCamera(${OFF_CAM})`); await sleep(500); await fakeReset();
      const p6 = (await rp()).posts;
      await sleep(2500);
      const s6 = await p.evaluate(() => ({ rp: window.__rv.rp(), r: window.__afterframeApi.guess.state().r, composite: window.__afterframeApi.guess.state().composite }));
      const f6 = await fakeStats();
      res.checks.KV6 = { r: s6.r, composite: s6.composite, phase: s6.rp.phase, shown: s6.rp.shown, postsDelta: s6.rp.posts - p6, fakeRepaint: f6.repaint };
      if (s6.r !== 1 || s6.rp.posts !== p6 || f6.repaint !== 0 || s6.rp.shown || s6.rp.phase === "requesting") fail(`K-V6: ${JSON.stringify(res.checks.KV6)}`);
      // K-V7
      const p7 = (await rp()).posts;
      await go(`api.offPath(${OFF_CAM}, ${8 * sp})`); await sleep(3000);
      const a = { fake: (await fakeStats()).repaint, rp: await rp() };
      await sleep(2000);
      const a2 = { fake: (await fakeStats()).repaint, rp: await rp() };
      // path line ON here: wherever the line is on screen the shown picture must be F's own pixels (no repaint, no mark)
      const line = await p.evaluate(() => {
        const api = window.__afterframeApi, G = api.guess, rv = window.__rv; api.pause(true);
        const C = rv.frame(); const st = G.state();
        api.setPathLine(false); api.drawDirect(); const F0 = rv.read(); api.setPathLine(true); api.drawDirect(); const F1 = rv.read();
        let n = 0, bad = 0, mx = 0; for (let i = 0; i < F1.length; i += 4) { const lineHere = F1[i] !== F0[i] || F1[i + 1] !== F0[i + 1] || F1[i + 2] !== F0[i + 2]; if (!lineHere) continue; n++;
          const d = Math.max(Math.abs(C[i] - F1[i]), Math.abs(C[i + 1] - F1[i + 1]), Math.abs(C[i + 2] - F1[i + 2])); if (d) bad++; if (d > mx) mx = d; }
        rv.frame(); api.pause(false);
        return { phase: st.repaint.phase, linePixels: n, linePixelsNotF: bad, maxDiff: mx };
      });
      await go(`api.offPath(${OFF_CAM}, ${6 * sp})`); await sleep(3000);
      const b2 = { fake: (await fakeStats()).repaint, rp: await rp() };
      await fakeSet("delay_ms=3000");
      await go(`api.offPath(${OFF_CAM}, ${5 * sp})`); await sleep(1400);
      const c = { fake: (await fakeStats()).repaint, rp: await rp(), hud: (await p.evaluate(() => window.__rv.hud())).split("\n").slice(-2).join(" | ") };
      await p.screenshot({ path: out + "/repaint_working.png" });
      const mv = await p.evaluate(async (sp) => {
        const api = window.__afterframeApi, rv = window.__rv; const ign0 = rv.rp().ignored;
        api.offPath(600, 4 * sp); await rv.raf(); const s = rv.rp();
        let frames = 0, wrong = 0; const t = performance.now(); let shownAt = null;
        while (performance.now() - t < 9000) { await rv.raf(); frames++; const q = rv.rp(); if (q.shown && q.pose !== q.key) wrong++; if (q.shown && shownAt === null) shownAt = Math.round(performance.now() - t); }
        return { phase: s.phase, shown: s.shown, ignoredDelta: s.ignored - ign0, frames, wrongPoseFrames: wrong, shownAfterMs: shownAt, final: rv.rp() };
      }, sp);
      const f7 = await fakeStats();
      await fakeSet("delay_ms=0");
      res.checks.KV7 = {
        rest8: { fakeRepaint: a.fake, posts: a.rp.posts - p7, shown: a.rp.shown, afterTwoMoreSeconds: { fakeRepaint: a2.fake, posts: a2.rp.posts - p7 } }, line,
        rest6: { fakeRepaint: b2.fake, posts: b2.rp.posts - p7, shown: b2.rp.shown },
        slow5: { fakeRepaint: c.fake, phase: c.rp.phase, hud: c.hud }, moveDuringSlow: { ...mv, final: { phase: mv.final.phase, shown: mv.final.shown, posts: mv.final.posts - p7, ignored: mv.final.ignored } },
        fake: { repaint: f7.repaint, aborted: f7.aborted, answered: f7.answered, busyMax: f7.busyMax },
      };
      const k = res.checks.KV7;
      if (a.fake !== 1 || a.rp.posts - p7 !== 1 || !a.rp.shown || a2.fake !== 1 || a2.rp.posts - p7 !== 1) fail(`K-V7 rest at 8 spacings: ${JSON.stringify(k.rest8)}`);
      if (b2.fake !== 2 || b2.rp.posts - p7 !== 2 || !b2.rp.shown) fail(`K-V7 rest at 6 spacings: ${JSON.stringify(k.rest6)}`);
      if (c.fake !== 3 || c.rp.phase !== "requesting" || !c.hud.includes("AI repaint: working (showing the guess model)")) fail(`K-V7 slow answer: ${JSON.stringify(k.slow5)}`);
      if (mv.phase !== "moving" || mv.shown || mv.ignoredDelta !== 1 || mv.wrongPoseFrames !== 0 || mv.shownAfterMs === null || mv.final.posts - p7 !== 4 || f7.repaint !== 4 || f7.aborted < 1)
        fail(`K-V7 move during the slow answer: ${JSON.stringify(k.moveDuringSlow)} fake ${JSON.stringify(k.fake)}`);
      if (line.phase !== "shown" || !(line.linePixels > 100) || line.linePixelsNotF !== 0) fail(`path line with the repaint shown: ${JSON.stringify(line)}`);
      noErr("KV67");
      await p.close();
    });

    // ---------------- fake tag (REVIEW_PV should-fix 1): /health's "fake" = true, as package S's server sends it in its --fake mode ----------------
    await block("fakeTag", async () => {
      // also: /health's work_long_side 512 -> the 1024 x 576 buffer is area-averaged to 512 x 288 before it is posted (the viewer follows S's work size)
      await fakeSet("mode=echo&delay_ms=0&loading=0&health_fake=bool&work_long=512"); await fakeReset();
      const h = await fake("/health");
      const p = await openRp(c576, withRp, "fakeTag"); noErr("fakeTag");
      await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
      const sp = await p.evaluate(() => { const api = window.__afterframeApi; api.setModeMove("fly"); api.setPathLine(false); api.setMode("raw"); api.guess.repaint.setOn(false); return api.info().spacing; });
      await settle(p, `api.offPath(${OFF_CAM}, ${8 * sp})`, 2500);
      const t = await p.evaluate(async () => { const G = window.__afterframeApi.guess, rv = window.__rv;
        G.repaint.setOn(true); G.repaint.now(); rv.frame(); const ok = await rv.until(() => rv.rp().shown, 10000); return { shown: ok }; });
      await p.evaluate(() => window.__afterframeApi.pause(false)); await sleep(1200);
      t.hud = (await p.evaluate(() => window.__rv.hud())).split("\n").find((x) => x.startsWith(LINE_SHOWN.slice(0, 31))) ?? null;
      t.healthFake = h.fake; t.healthWorkLong = h.work_long_side;
      const lp = (await fakeStats()).lastPost; t.posted = lp ? [lp.w, lp.h] : null;
      res.checks.fakeTag = t;
      noErr("fakeTag");
      await p.close();
      await fakeSet("health_fake=mode&work_long=1024");
      if (h.fake !== true || !t.shown || !t.hud || !t.hud.includes("[FAKE repaint service]") || /FAKE repaint service:/.test(t.hud)) fail(`fakeTag (health "fake": true): ${JSON.stringify(t)}`);
      if (h.work_long_side !== 512 || !t.posted || t.posted[0] !== 512 || t.posted[1] !== 288) fail(`fakeTag (work_long_side 512): posted ${JSON.stringify(t.posted)} (want 512 x 288)`);
    });

    // ---------------- K-V8 (REVIEW_PV should-fix 2): window 1920 x 1080 at pr 2 = a 3840 x 2160 buffer, echo fake ----------------
    // r = 0 (8 spacings), marking off, path line off. The POST body must be a 1024 x 576 PNG under 2.5 MB that equals the area average
    // of the G frame within 1/255 (the average computed here on the CPU); P must be shown the right way up (P vs G small, P vs G
    // flipped upside down at least 3 times larger); the hitch is measured twice: the paused frame cost (5 plain frames, then the capture
    // frame, each finished by a 1-pixel read) and the running loop's frame gaps over 3 s after a move, repaint off (control) and on.
    await block("K-V8", async () => {
      await fakeSet("mode=echo&delay_ms=0&loading=0&health_fake=mode&work_long=1024"); await fakeReset();
      const c1080 = await b.newContext({ viewport: { width: 1920, height: 1080 } });
      const p = await openRp(c1080, { ...withRp, pr: "2" }, "KV8"); noErr("KV8");
      await p.waitForFunction(() => window.__afterframe.guess?.repaint?.available === true, null, { timeout: 15000 }).catch(() => {});
      const sp = await p.evaluate(() => { const api = window.__afterframeApi; api.setModeMove("fly"); api.setPathLine(false); api.setMode("raw"); api.guess.repaint.setOn(false); api.guess.set(true, false); return api.info().spacing; });
      await settle(p, `api.offPath(${OFF_CAM}, ${8 * sp})`, 2500);
      const r = await p.evaluate(async () => {
        const G = window.__afterframeApi.guess, rv = window.__rv;
        rv.frame(); rv.tframe(); rv.tframe();                                         // the repaint is still off here: no rest timer runs
        const plain = []; for (let i = 0; i < 5; i++) plain.push(rv.tframe());
        G.repaint.setOn(true); G.repaint.now(); const capture = rv.tframe();         // the capture + POST happen in this frame
        const ok = await rv.until(() => rv.rp().shown || rv.rp().phase === "error", 20000); const s = rv.rp();
        const P = rv.frame(); const g1 = G.state();
        G.repaint.drop(); G.repaint.setOn(false);
        const Gf = rv.frame();
        const small = s.answerSize && s.answerSize[0] * s.answerSize[1] <= 1024 * 1024;
        const ref = small ? rv.area(rv.flip(Gf), Gf.w, Gf.h, s.answerSize[0], s.answerSize[1]) : null;   // rows top-down, as the PNG's
        const pl = [...plain].sort((a, b) => a - b);
        return { buffer: [Gf.w, Gf.h], shown: ok, phase: s.phase, error: s.error, r: +g1.r.toFixed(4), answerSize: s.answerSize, workSize: s.workSize, answerMs: s.ms,
          plainFrameMs: plain.map((x) => +x.toFixed(1)), plainMedianMs: +pl[2].toFixed(1), captureFrameMs: +capture.toFixed(1), captureExtraMs: +(capture - pl[2]).toFixed(1),
          PvsG: rv.dstat(P, Gf), PvsGflipped: rv.dstat(P, rv.flip(Gf)), ref: ref ? { w: ref.w, h: ref.h, b64: rv.b64(ref) } : null };
      });
      const st = await fakeStats();
      r.posted = st.lastPost ? { kind: st.lastPost.kind, w: st.lastPost.w, h: st.lastPost.h, colourType: st.lastPost.colourType, contentType: st.lastPost.contentType, bytes: st.lastPost.bytes } : null;
      const last = Buffer.from(await (await fetch(FAKE + "/_fake/last")).arrayBuffer());
      if (r.posted && r.posted.bytes <= 4 << 20) fs.writeFileSync(out + "/kv8_posted.png", last);   // the capture as posted (to be LOOKED AT)
      try {
        const dp = decodePng(last);
        if (r.ref && dp.w === r.ref.w && dp.h === r.ref.h) {
          const R = Buffer.from(r.ref.b64, "base64"); let mx = 0, n = 0, s = 0;
          for (let i = 0, j = 0; i < R.length; i += 4, j += dp.ch) { let d = 0; for (let k = 0; k < 3; k++) d = Math.max(d, Math.abs(R[i + k] - dp.px[j + (dp.ch >= 3 ? k : 0)])); if (d) n++; if (d > mx) mx = d; s += d; }
          r.postedVsAreaAverage = { maxDiff: mx, diffShare: +(n / (R.length / 4)).toFixed(5), mean: +(s / (R.length / 4)).toFixed(4) };
        } else r.postedVsAreaAverage = { decoded: [dp.w, dp.h, dp.ch], ref: r.ref ? [r.ref.w, r.ref.h] : null };
      } catch (e) { r.postedVsAreaAverage = { error: String(e?.message ?? e).slice(0, 200) }; }
      delete r.ref;
      // the running loop: frame gaps over 3 s after a move from 8 to 7 spacings, the repaint off (control) and on (one rest: capture + answer)
      const loopRun = (on) => p.evaluate(async ([sp, on]) => {
        const api = window.__afterframeApi, G = api.guess, rv = window.__rv;
        api.offPath(600, 8 * sp); G.repaint.setOn(on); api.pause(false);
        await new Promise((r) => setTimeout(r, 1500));
        const p0 = rv.rp().posts; let reqT = null, postT = null, shownT = null;
        api.offPath(600, 7 * sp);
        const t0 = performance.now(); let last = t0; const gaps = [];
        while (performance.now() - t0 < 3000) { await rv.raf(); const t = performance.now(); gaps.push([t - t0, t - last]); last = t; const s = rv.rp();
          if (reqT === null && s.phase === "requesting") reqT = t - t0; if (postT === null && s.posts > p0) postT = t - t0; if (shownT === null && s.shown) shownT = t - t0; }
        const g = gaps.map((x) => x[1]).sort((a, b) => a - b), mx = gaps.reduce((m, x) => (x[1] > m[1] ? x : m), [0, 0]);
        const win = (a, z) => { const v = gaps.filter((x) => x[0] >= a && x[0] <= z).map((x) => x[1]); return v.length ? +Math.max(...v).toFixed(1) : null; };
        return { on, frames: gaps.length, medianGapMs: +g[g.length >> 1].toFixed(1), maxGapMs: +mx[1].toFixed(1), maxGapAtMs: Math.round(mx[0]), top3GapsMs: g.slice(-3).map((x) => +x.toFixed(1)),
          gapAtCaptureMs: reqT === null ? null : win(reqT, reqT + 150), gapAtShownMs: shownT === null ? null : win(shownT - 50, shownT + 50), maxGapAfter1sMs: win(1000, 3000),
          requestingAtMs: reqT === null ? null : Math.round(reqT), postedAtMs: postT === null ? null : Math.round(postT), shownAtMs: shownT === null ? null : Math.round(shownT), posts: rv.rp().posts - p0 };
      }, [sp, on]);
      r.loopRepaintOff = await loopRun(false);
      r.loopRepaintOn = await loopRun(true);
      r.hitchMs = { pausedCaptureExtra: r.captureExtraMs, loopGapAtCapture: r.loopRepaintOn.gapAtCaptureMs, loopGapAtShown: r.loopRepaintOn.gapAtShownMs,
        encodeMs: r.loopRepaintOn.postedAtMs === null || r.loopRepaintOn.requestingAtMs === null ? null : r.loopRepaintOn.postedAtMs - r.loopRepaintOn.requestingAtMs,
        loopMaxGapOn: r.loopRepaintOn.maxGapMs, loopMaxGapOff: r.loopRepaintOff.maxGapMs, controlMaxGapAfter1s: r.loopRepaintOff.maxGapAfter1sMs, loopMedianGap: r.loopRepaintOn.medianGapMs };
      await p.evaluate(() => window.__afterframeApi.guess.set(true, true)); await sleep(1500);
      r.screenshotState = await p.evaluate(() => ({ phase: window.__rv.rp().phase, shown: window.__rv.rp().shown, hud: window.__rv.hud().split("\n").find((x) => x.startsWith("AI repaint")) ?? null }));
      await p.screenshot({ path: out + "/repaint_hidpi_marked.png" });
      // the work-size rule in the shipped module against package S's work_size (values printed by its Python function, half-even rounding:
      // 2048 x 1032 gives 64.5 -> 64 -> 512) and the posted size rule (the buffer as it is when its long side is not over 1024)
      const WS = [[3840, 2160, 1024, 576], [1920, 1080, 1024, 576], [2560, 1440, 1024, 576], [2048, 1032, 1024, 512], [2048, 1048, 1024, 528], [1080, 1920, 576, 1024],
        [4000, 40, 1024, 64], [1025, 577, 1024, 576], [1200, 1200, 1024, 1024], [5000, 2000, 1024, 408], [3000, 1999, 1024, 680], [2880, 1800, 1024, 640], [3456, 2234, 1024, 664]];
      const CS = [[1024, 576, 1024, 576], [957, 537, 957, 537], [1024, 600, 1024, 600], [1280, 720, 1024, 576], [3840, 2160, 1024, 576], [1080, 1920, 576, 1024]];
      r.sizeRules = await p.evaluate(async ([WS, CS]) => { const m = await import("/src/guess.ts");
        if (typeof m.workSize !== "function" || typeof m.captureSize !== "function") return { missing: true };
        const bad = [...WS.map(([w, h, a, b]) => ["workSize", w, h, a, b, m.workSize(w, h)]), ...CS.map(([w, h, a, b]) => ["captureSize", w, h, a, b, m.captureSize(w, h)])]
          .filter(([, , , a, b, g]) => g[0] !== a || g[1] !== b);
        return { n: WS.length + CS.length, bad };
      }, [WS, CS]);
      if (r.sizeRules.missing || r.sizeRules.bad.length) fail(`K-V8 size rules: ${JSON.stringify(r.sizeRules)}`);
      res.checks.KV8 = r;
      noErr("KV8");
      await p.close(); await c1080.close();
      const pa = r.posted, av = r.postedVsAreaAverage;
      if (!(r.buffer[0] === 3840 && r.buffer[1] === 2160)) fail(`K-V8: drawing buffer ${r.buffer} (want 3840 x 2160)`);
      if (!r.shown || r.phase !== "shown") fail(`K-V8: repaint not shown (phase ${r.phase}, error ${r.error})`);
      if (!pa || pa.kind !== "png" || pa.w !== 1024 || pa.h !== 576 || pa.contentType !== "image/png" || !(pa.bytes < 2500000)) fail(`K-V8: posted ${JSON.stringify(pa)} (want a 1024 x 576 image/png under 2,500,000 bytes)`);
      if (!r.answerSize || r.answerSize[0] !== 1024 || r.answerSize[1] !== 576) fail(`K-V8: answer ${r.answerSize} (want 1024 x 576)`);
      if (!av || !(av.maxDiff <= 1)) fail(`K-V8: posted picture vs the area average of G: ${JSON.stringify(av)} (want max 1/255)`);
      if (!(r.PvsG.mean <= 6) || !(r.PvsGflipped.mean >= 3 * r.PvsG.mean)) fail(`K-V8: orientation / likeness: P vs G ${JSON.stringify(r.PvsG)}, vs G flipped ${JSON.stringify(r.PvsGflipped)}`);
      if (r.loopRepaintOn.posts !== 1 || r.loopRepaintOn.shownAtMs === null || r.loopRepaintOff.posts !== 0) fail(`K-V8 loop: ${JSON.stringify({ on: r.loopRepaintOn, off: r.loopRepaintOff })}`);
    });
  } catch (e) { fail("driver: " + String(e?.stack ?? e).slice(0, 400)); }
  await b.close();
  for (const l of Object.values(res.logs)) { delete l.t0; l.repaintReq = l.repaintReq.length; }
  res.pass = res.fails.length === 0;
  res.pictures = ["repaint_marked.png", "repaint_unmarked.png", "repaint_working.png", "repaint_absent.png", "repaint_hidpi_marked.png", "kv8_posted.png"].filter((f) => fs.existsSync(out + "/" + f)).map((f) => out + "/" + f);
  console.log(JSON.stringify(res, null, 1));
  return res.pass ? 0 : 1;
}

// =====================================================================================================================================
async function shots([out, url, ...rest]) {
  if (!out || !url) { console.error("usage: --repaint-shots OUT URL [--size WxH] [--wait-s S]"); return 2; }
  const opt = (k, d) => { const i = rest.indexOf(k); return i >= 0 ? rest[i + 1] : d; };
  const [W, H] = opt("--size", "1280x720").split("x").map(Number), waitS = Number(opt("--wait-s", "20"));
  const u = new URL(url);
  if (!u.searchParams.get("guess") || u.searchParams.get("repaint") !== "1") { console.error("the URL needs guess= and repaint=1"); return 2; }
  fs.mkdirSync(out, { recursive: true });
  const res = { url, size: [W, H], shots: [], fails: [], logs: {} };
  const rpUrl = u.searchParams.get("repaint_url") || "http://127.0.0.1:5392";
  const b = await launch();
  const ctx = await b.newContext({ viewport: { width: W, height: H } });
  const open = opener(res, [rpUrl]);
  const save = async (p, name) => {
    const st = await p.evaluate(() => { const G = window.__afterframeApi.guess, s = G.state(); const { repaint, ...g } = s;
      return { pose: window.__afterframeApi.pose(), guess: g, repaint: G.repaint ? G.repaint.state() : null, hud: document.getElementById("hud").textContent, fps: window.__afterframe.fps }; });
    await p.screenshot({ path: `${out}/${name}.png` });
    fs.writeFileSync(`${out}/${name}.json`, JSON.stringify({ file: `${out}/${name}.png`, url, time: new Date().toISOString(), ...st }, null, 1));
    res.shots.push({ name, phase: st.repaint?.phase, shown: st.repaint?.shown, on: st.guess.on, mark: st.guess.mark, r: st.guess.r, share: st.guess.share, hud: st.hud.split("\n").slice(-2).join(" | ") });
    return st;
  };
  try {
    const p = await open(ctx, url, "shots");
    await p.waitForFunction(() => window.__afterframe.guess && window.__afterframeApi?.guess, null, { timeout: 120000 }).catch(() => {});
    const g = await p.evaluate(() => ({ ...window.__afterframe.guess, repaint: undefined }));
    if (!g.parentOk) throw new Error("the guess layer did not open: " + (g.error ?? "?"));
    if (!(await p.evaluate(() => !!window.__afterframeApi.guess.repaint))) throw new Error("no repaint hooks (repaint=1 not taken)");
    await p.evaluate(() => { const G = window.__afterframeApi.guess; G.set(true, true); G.repaint.setOn(true); });
    const t0 = Date.now();
    const ok = await p.waitForFunction(() => window.__afterframeApi.guess.repaint.state().phase === "shown", null, { timeout: waitS * 1000, polling: 100 }).then(() => true).catch(() => false);
    res.waitedMs = Date.now() - t0;
    if (!ok) { const st = await save(p, "0_not_shown"); throw new Error(`the repaint was not shown within ${waitS} s (phase ${st.repaint?.phase}, r ${st.guess.r}${st.guess.r >= 1 ? ": the view is on the filmed path, nothing to repaint; give an off-path pose=" : ""}, available ${st.repaint?.available}, error ${st.repaint?.error})`); }
    await sleep(1000);
    const s3 = await save(p, "3_repaint_marked");
    await p.evaluate(() => window.__afterframeApi.guess.set(true, false)); await sleep(1000);
    const s4 = await save(p, "4_repaint_unmarked");
    await p.evaluate(() => { const G = window.__afterframeApi.guess; G.set(true, true); G.repaint.setOn(false); }); await sleep(1000);
    await save(p, "2_guess_marked");
    await p.evaluate(() => window.__afterframeApi.guess.set(false, true)); await sleep(1000);
    await save(p, "1_faithful");
    await p.evaluate(() => { const G = window.__afterframeApi.guess; G.set(true, true); G.repaint.setOn(true); });
    if (s3.repaint?.phase !== "shown" || s4.repaint?.phase !== "shown") res.fails.push("the repaint was dropped between the shots (did the view move?)");
    const l = res.logs.shots; if (l.errors.length || l.console.length) res.fails.push("page errors: " + [...l.errors, ...l.console].join("; ").slice(0, 300));
  } catch (e) { res.fails.push(String(e?.message ?? e).slice(0, 300)); }
  await b.close();
  for (const l of Object.values(res.logs)) { delete l.t0; l.repaintReq = l.repaintReq.length; }
  res.pass = res.fails.length === 0;
  console.log(JSON.stringify(res, null, 1));
  return res.pass ? 0 : 1;
}
