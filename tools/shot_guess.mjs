// Check of the viewer's AI guess layer (run pq-20261114-guess, package V; DESIGN.md sections 1, 3, 4 V).
//
//   node tools/shot_guess.mjs OUT URL
//   node tools/shot_guess.mjs --repaint-known ... | --repaint-shots ...   (the AI repaint on rest: see tools/shot_guess_repaint.mjs)
//   URL = the layer link, e.g. http://localhost:5392/?bundle=owner_room4_all3&guess=guess_fixture_couch
//
// Prints one JSON object and exits 0 when every check passes, 1 otherwise. Checks:
//   default    the same URL without `guess`: no page / HTTP errors, __afterframe.guess and __afterframeApi.guess undefined,
//              the HUD carries no guess text, G and X change nothing
//   known      section 1 known answers, computed in the page by the shipped module (/src/guess.ts)
//   refusals   the guess bundle opened as ?bundle stops with the section 3 message; a parent mismatch keeps the layer off
//   v0         at 5 filmed cameras: the forced composite at r = 1 is within 1/255 of the direct draw on >= 99.9 % of pixels
//   onPath     at the same cameras with the layer on: r = 1, no composite, picture identical to the layer off
//   offPath    3 and 8 camera spacings off the path: r < 1, share > 0, fps >= 20 (finished frames, bench)
//   pictures   OUT/layer_off.png, OUT/mark_on.png, OUT/mark_off.png at the 3-spacing pose, *_8.png at 8 (to be LOOKED AT; this script cannot)
// Review-fix checks (REVIEW_2 findings; fixtures served next to the bundle, names below, made by tools/guess_fixtures_self.py):
//   modesEq    F inside the composite = today's canvas in EVERY mode: forced composite at r = 1 equals the direct draw exactly (0 / 255)
//              in raw, honest (H), clean (C), tidy (T) at 2 filmed cameras and 1 off-path pose, path line ON; and tidy + base layer (B)
//              off the path on BASE_BUNDLE with BASE_GUESS. G is drawn plain (no support data), so in H / C / T only this r = 1 equality
//              is required; "G = F gives share 0" is required in raw.
//   selfRaw    G = F (SELF_GUESS = the parent's own splats), raw, off the path: share 0, composite equals the direct draw; HUD never "0 %"
//              (X41 step 3: the fixture names NO file, so this also checks that G is read the way F was: same kind of file, same extSplats)
//   fileRule   the shipped module's rule for the guess file (fileKind, guessFile) on its known answers
//   fileKinds  SELFSPZ_GUESS (the parent's own splats with scene.spz NAMED) beside F from scene.ply: the state and the HUD say the kinds
//              differ and the share is above 0; with &file=spz they do not differ and G = F gives share 0 again
//   brokenSpz  BROKEN_GUESS (scene.json valid, scene.spz missing): viewer ready, F drawn, layer off, the reason in the HUD
//   wrongBundle WRONGB_GUESS (parent.bundle names another bundle): layer off, the reason in the HUD
//   shareLag   loop running, marking OFF: off path -> a filmed camera for 2 frames -> off path; the first composite frame already has
//              share > 0 and the HUD never says 0 % while G (here the couch fixture, different nearly everywhere) is on screen
//   helpLine   a HUD line of its own starting "G guess layer · X AI marking" lies wholly inside the 1280 px window
import { createRequire } from "node:module";
import fs from "node:fs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
// package PV (DESIGN_P section 2): the AI repaint known answers and the screenshot mode live in their own module
if (process.argv[2] === "--repaint-known" || process.argv[2] === "--repaint-shots") {
  const { run } = await import("./shot_guess_repaint.mjs");
  process.exit(await run(process.argv[2], process.argv.slice(3)));
}
const [out, url] = process.argv.slice(2);
if (!out || !url) { console.error("usage: node tools/shot_guess.mjs OUT URL"); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const CAMS = [0, 300, 600, 900, 1199];      // the filmed cameras tried (indices into scene.json cameras)
const OFF_CAM = 600;
const EQ_CAMS = [300, 900];                 // modesEq: filmed cameras; plus offPath(OFF_CAM, 8 spacings) with r forced to 1
const SELF_GUESS = "g_self", SELFSPZ_GUESS = "g_self_spz", BROKEN_GUESS = "g_nospz", WRONGB_GUESS = "g_wrongbundle", BASE_BUNDLE = "owner_land1_thin4", BASE_GUESS = "g_land_self";
const res = { url, checks: {}, fails: [] };
const fail = (what) => res.fails.push(what);

const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist"] });
const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
async function open(u, label) {
  const p = await ctx.newPage();
  const log = { bad: [], errors: [], console: [] };
  p.on("response", (r) => { if (r.status() >= 400) log.bad.push(r.status() + " " + r.url().slice(0, 140)); });
  p.on("pageerror", (e) => log.errors.push(String(e).slice(0, 240)));
  // Chromium's own favicon request is not reported as a page response; its 404 is the only console error ignored (and listed).
  p.on("console", (m) => { if (m.type() !== "error") return; const at = m.location()?.url ?? "";
    if (/\/favicon\.ico$/.test(at)) log.ignored = (log.ignored ?? []).concat(at); else log.console.push((m.text() + (at ? " @ " + at : "")).slice(0, 240)); });
  await p.goto(u, { waitUntil: "load", timeout: 60000 });
  await p.waitForFunction(() => window.__afterframe && (window.__afterframe.ready || window.__afterframe.error), null, { timeout: 120000 }).catch(() => {});
  res[label + "_log"] = log;
  return p;
}
const clean = (label, expectError = false) => {
  const l = res[label + "_log"];
  if (l.bad.length) fail(`${label}: HTTP errors ${l.bad.join("; ")}`);
  if (!expectError && (l.errors.length || l.console.length)) fail(`${label}: page errors ${[...l.errors, ...l.console].join("; ")}`);
};
const hud = (p) => p.evaluate(() => document.getElementById("hud").textContent);

// Settle at a pose: let the loop draw for a while (sorts converge), then stop it.
const settle = async (p, setup, ms = 1500) => {
  await p.evaluate((s) => { const api = window.__afterframeApi; api.pause(false); new Function("api", s)(api); }, setup);
  await sleep(ms);
  await p.evaluate(() => window.__afterframeApi.pause(true));
  await sleep(100);
};
// In-page: draw now (direct, or through the layer path) and read the whole canvas in the same task.
const PAGE_HELPERS = `
  window.__gv = {
    read() { const gl = document.querySelector("canvas").getContext("webgl2"); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
             const px = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); return px; },
    cmp(a, b) { let within = 0, exact = 0, maxd = 0, n = a.length / 4;
      for (let i = 0; i < a.length; i += 4) { const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
        if (d <= 1) within++; if (d === 0) exact++; if (d > maxd) maxd = d; }
      return { within1: within / n, exact: exact / n, maxDiff: maxd }; },
    diff(a, b) { let n = 0, mx = 0; for (let i = 0; i < a.length; i += 4) { const d = Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2]));
      if (d > 0) n++; if (d > mx) mx = d; } return { diffShare: n / (a.length / 4), maxDiff: mx }; },
    // forced composite at r = 1 against the direct draw, same pose, same task (same sorts)
    eqR1() { const api = window.__afterframeApi, G = api.guess, gv = window.__gv; const s0 = G.state();
      api.drawDirect(); const F = gv.read(); G.set(true, true); G.forceComposite(true, 1); const st = G.drawNow(); const C = gv.read();
      G.forceComposite(false); G.set(s0.on, s0.mark); return { r: st.r, composite: st.composite, ...gv.diff(F, C), mean: +gv.mean(F).toFixed(2) }; },
    mean(a) { let s = 0; for (let i = 0; i < a.length; i += 4) s += a[i] + a[i + 1] + a[i + 2]; return s / (a.length / 4 * 3); },
  };`;

try {
  // ---- default: no ?guess ----
  const u0 = new URL(url); u0.searchParams.delete("guess");
  {
    const p = await open(u0.href, "default");
    clean("default");
    await sleep(3000);
    const st = await p.evaluate(() => ({ guess: typeof window.__afterframe.guess, apiGuess: typeof window.__afterframeApi?.guess, ready: !!window.__afterframe.ready, error: window.__afterframe.error ?? null }));
    const h0 = await hud(p);
    await p.mouse.click(640, 360); await p.keyboard.press("KeyG"); await p.keyboard.press("KeyX"); await sleep(600);
    const h1 = await hud(p);
    const strip = (s) => s.replace(/fps [0-9.]+/, "fps _");
    res.checks.default = { ...st, hudHasGuess: /guess|AI /i.test(h0 + h1), keysChangeNothing: strip(h0) === strip(h1), hud: h0.split("\n").slice(1).join(" | ") };
    if (st.guess !== "undefined" || st.apiGuess !== "undefined" || !st.ready || st.error) fail("default: guess state present or page not ready");
    if (res.checks.default.hudHasGuess) fail("default: HUD mentions the guess layer");
    if (!res.checks.default.keysChangeNothing) fail("default: G / X changed the HUD");
    await p.screenshot({ path: out + "/default.png" });
    await p.close();
  }

  // ---- refusals ----
  {
    const gname = new URL(url).searchParams.get("guess");
    const ur = new URL(url); ur.searchParams.delete("guess"); ur.searchParams.set("bundle", gname);
    const p = await open(ur.href, "refuse_kind");
    const e = await p.evaluate(() => window.__afterframe.error ?? null);
    const h = await hud(p);
    res.checks.refuseKind = { error: e, hud: h.slice(0, 160) };
    if (!e || !e.includes("guess layer: open it as ?bundle=") || !h.includes("guess layer: open it as ?bundle=")) fail("refusal: a guess bundle opened as ?bundle did not stop with the section 3 message");
    await p.close();
    const um = new URL(url); um.searchParams.set("bundle", "owner_room4_couch");
    const p2 = await open(um.href, "refuse_parent");
    clean("refuse_parent");
    await sleep(1500);
    const s2 = await p2.evaluate(() => window.__afterframe.guess ?? null);
    const h2 = await hud(p2);
    res.checks.refuseParent = { parentOk: s2?.parentOk, on: s2?.on, error: s2?.error, hudSaysWhy: h2.includes(s2?.error ?? "\u0000") };
    if (!s2 || s2.parentOk || s2.on || !s2.error || !res.checks.refuseParent.hudSaysWhy) fail("refusal: a parent mismatch did not keep the layer off with the reason in the HUD");
    await p2.close();
  }

  // ---- the layer ----
  const p = await open(url, "layer");
  clean("layer");
  await p.waitForFunction(() => window.__afterframe.guess && window.__afterframeApi.guess, null, { timeout: 120000 });
  await sleep(4000);
  await p.evaluate(PAGE_HELPERS);
  const g0 = await p.evaluate(() => window.__afterframeApi.guess.state());
  res.checks.open = { parentOk: g0.parentOk, on: g0.on, mark: g0.mark, error: g0.error, label: g0.label, gSplats: g0.gSplats };
  if (!g0.parentOk || !g0.on || !g0.mark || g0.error) fail("layer: did not open ON with marking ON and a valid parent");

  // section 1 known answers through the shipped module
  res.checks.known = await p.evaluate(async () => {
    const m = await import("/src/guess.ts");
    const C = [[0, 0, 0], [1, 0, 0]], D = [2, 4];
    const rows = [[[0, 0.06, 0], 0.0300, 0.972], [[0.5, 0.1, 0], 0.12748, 0], [[0, 0.04, 0], 0.0200, 1]];
    return rows.map(([e, k, r]) => { const kk = m.kappa(e, C, D), rr = m.reliability(kk); return { eye: e, kappa: +kk.toFixed(5), r: +rr.toFixed(3), ok: Math.abs(kk - k) < 5e-5 && Math.abs(rr - r) < 5e-4 }; });
  });
  if (!res.checks.known.every((x) => x.ok)) fail("known answers: section 1 numbers not reproduced");
  // X41 step 3: which file the guess mesh reads (the shipped module's rule, on its known answers)
  res.checks.fileRule = await p.evaluate(async () => {
    const m = await import("/src/guess.ts");
    if (!m.fileKind || !m.guessFile) return { missing: true };
    let asked = 0; const yes = async () => { asked++; return true; }, no = async () => { asked++; return false; };
    const rows = [["kind ply", m.fileKind("scene.ply"), "ply"], ["kind spz", m.fileKind("scene.spz"), "spz"], ["kind PLY", m.fileKind("a/b.PLY"), "ply"], ["kind other", m.fileKind("missing.bin"), "spz"]];
    rows.push(["F ply, G has a ply", await m.guessFile(undefined, "scene.ply", yes), "scene.ply"]);
    rows.push(["F ply, G has no ply", await m.guessFile(undefined, "scene.ply", no), "scene.spz"]);
    const before = asked; rows.push(["F spz", await m.guessFile(undefined, "scene.spz", yes), "scene.spz"]); const askedForSpz = asked - before;
    rows.push(["spz named beside F ply", await m.guessFile("scene.spz", "scene.ply", yes), "scene.spz"]);
    rows.push(["ply named beside F spz", await m.guessFile("scene.ply", "scene.spz", no), "scene.ply"]);
    rows.push(["empty name", await m.guessFile("", "scene.ply", yes), "scene.ply"]);
    return { rows, askedForSpz };
  });
  if (res.checks.fileRule.missing) fail("fileRule: the module exports no fileKind / guessFile");
  else { for (const [what, got, want] of res.checks.fileRule.rows) if (got !== want) fail(`fileRule ${what}: ${got}, expected ${want}`);
         if (res.checks.fileRule.askedForSpz !== 0) fail("fileRule: looked for a scene.ply although the faithful mesh came from scene.spz"); }

  await p.evaluate(() => { window.__afterframeApi.setModeMove("fly"); window.__afterframeApi.setPathLine(false); });
  const info = await p.evaluate(() => window.__afterframeApi.info());
  res.spacing = info.spacing;

  // ---- v0 + onPath at filmed cameras ----
  res.checks.v0 = []; res.checks.onPath = [];
  for (const i of CAMS) {
    await settle(p, `api.gotoCamera(${i})`);
    const r = await p.evaluate(() => {
      const api = window.__afterframeApi, G = api.guess, gv = window.__gv;
      api.drawDirect(); const direct = gv.read();
      G.forceComposite(true); api.drawDirect(); const st = G.drawNow(); const comp = gv.read(); G.forceComposite(false);
      G.set(true, true); api.drawDirect(); const onSt = G.drawNow(); const on = gv.read();
      G.set(false, true); api.drawDirect(); G.drawNow(); const off = gv.read(); G.set(true, true);
      return { v0: { ...gv.cmp(direct, comp), r: st.r, composite: st.composite, meanDirect: +gv.mean(direct).toFixed(2), meanComposite: +gv.mean(comp).toFixed(2) },
               on: { r: onSt.r, kappa: onSt.kappa, composite: onSt.composite, ...gv.cmp(on, off) } };
    });
    res.checks.v0.push({ cam: i, ...r.v0 });
    res.checks.onPath.push({ cam: i, ...r.on });
    if (!(r.v0.within1 >= 0.999) || !r.v0.composite || r.v0.r !== 1) fail(`v0 cam ${i}: composite at r=1 within 1/255 on ${(r.v0.within1 * 100).toFixed(3)} % (need 99.9)`);
    if (r.on.r !== 1 || r.on.composite || r.on.exact !== 1) fail(`onPath cam ${i}: r=${r.on.r} composite=${r.on.composite} identical=${r.on.exact}`);
  }
  // sanity: the targets really hold a picture (not black); recorded with v0 (meanDirect vs meanComposite)

  // ---- offPath ----
  res.checks.offPath = [];
  for (const k of [3, 8]) {
    await settle(p, `api.offPath(${OFF_CAM}, ${k * info.spacing})`, 2500);
    const r = await p.evaluate(() => {
      const G = window.__afterframeApi.guess; window.__afterframeApi.drawDirect(); const st = G.drawNow();
      const ms = G.bench(40);
      return { r: st.r, kappa: st.kappa, share: st.share, composite: st.composite, benchMs: ms, benchFps: 1000 / ms };
    });
    await p.evaluate(() => window.__afterframeApi.pause(false)); await sleep(2500);
    r.loopFps = await p.evaluate(() => window.__afterframe.fps);
    r.hud = (await hud(p)).split("\n").slice(-3).join(" | ");
    res.checks.offPath.push({ spacings: k, ...r });
    if (!(r.r < 1) || !(r.share > 0) || !(r.benchFps >= 20) || !r.composite) fail(`offPath ${k} spacings: r=${r.r} share=${r.share} fps=${r.benchFps?.toFixed(1)}`);
    {
      const sfx = k === 3 ? "" : "_" + k;   // the Done-when pictures are the 3-spacing ones (mid cross-fade); _8 = further out
      await p.evaluate(() => window.__afterframeApi.guess.set(false, true)); await sleep(800);
      await p.screenshot({ path: out + `/layer_off${sfx}.png` });
      res.checks["hudLayerOff" + sfx] = (await hud(p)).split("\n").slice(-1)[0];
      await p.evaluate(() => window.__afterframeApi.guess.set(true, true)); await sleep(1200);
      await p.screenshot({ path: out + `/mark_on${sfx}.png` });
      res.checks["hudMarkOn" + sfx] = (await hud(p)).split("\n").slice(-2).join(" | ");
      await p.mouse.click(640, 360); await p.keyboard.press("KeyX"); await sleep(1200);
      await p.screenshot({ path: out + `/mark_off${sfx}.png` });
      res.checks["hudMarkOff" + sfx] = (await hud(p)).split("\n").slice(-1)[0];
      const s = await p.evaluate(() => window.__afterframeApi.guess.state());
      if (s.mark) fail("X did not turn the marking off");
      await p.keyboard.press("KeyG"); await sleep(400);
      const s2 = await p.evaluate(() => window.__afterframeApi.guess.state());
      if (s2.on) fail("G did not turn the layer off");
      await p.keyboard.press("KeyG"); await p.keyboard.press("KeyX"); await sleep(300);
    }
  }
  await p.evaluate(() => window.__afterframeApi.pause(false));
  res.gpu = await p.evaluate(() => { const gl = document.querySelector("canvas").getContext("webgl2"); const x = gl.getExtension("WEBGL_debug_renderer_info"); return x ? gl.getParameter(x.UNMASKED_RENDERER_WEBGL) : "?"; });
  clean("layer");
  await p.close();

  // ================= review-fix checks =================
  const base = new URL(url); const gname = base.searchParams.get("guess");
  const withGuess = (bundle, g) => { const u = new URL(url); u.searchParams.set("bundle", bundle); u.searchParams.set("guess", g); return u.href; };
  const openLayer = async (u, label) => {
    const q = await open(u, label);
    await q.waitForFunction(() => window.__afterframe.guess && window.__afterframeApi?.guess, null, { timeout: 120000 }).catch(() => {});
    await sleep(3000); await q.evaluate(PAGE_HELPERS); return q;
  };
  const bundleName = base.searchParams.get("bundle");

  // ---- (1) modesEq: F in the composite = today's canvas in every mode ----
  {
    const q = await openLayer(url, "modes");
    clean("modes");
    await q.evaluate(() => { window.__afterframeApi.setModeMove("fly"); window.__afterframeApi.setPathLine(true); });
    const sp = (await q.evaluate(() => window.__afterframeApi.info())).spacing;
    res.checks.modesEq = [];
    const tidy = async (want) => { const cur = await q.evaluate(() => !!window.__afterframe.tidyOn); if (cur !== want) { await q.mouse.click(640, 400); await q.keyboard.press("KeyT"); } };
    for (const [mode, setMode, t] of [["raw", "raw", false], ["honest", "honest", false], ["clean", "clean", false], ["tidy", "raw", true]]) {
      await tidy(t);
      for (const pose of [...EQ_CAMS.map((i) => `api.gotoCamera(${i})`), `api.offPath(${OFF_CAM}, ${8 * sp})`]) {
        await settle(q, `api.setMode('${setMode}'); ${pose}`, 2000);
        const r = await q.evaluate(() => { const hasForceR = window.__afterframeApi.guess.forceComposite.length >= 2; const e = window.__gv.eqR1(); return { hasForceR, ...e, tidy: window.__afterframe.tidy ?? 0 }; });
        res.checks.modesEq.push({ mode, pose: pose.slice(4), ...r });
        if (!(r.r === 1 && r.composite && r.maxDiff === 0)) fail(`modesEq ${mode} ${pose.slice(4)}: forced composite at r=1 differs from the direct draw on ${(r.diffShare * 100).toFixed(2)} % (max ${r.maxDiff}/255, r ${r.r}, composite ${r.composite})`);
      }
    }
    await tidy(false); await q.evaluate(() => window.__afterframeApi.setMode("raw"));
    await q.close();
  }
  // tidy + base layer (B), off the path, on a bundle that has a base layer
  {
    const q = await openLayer(withGuess(BASE_BUNDLE, BASE_GUESS), "modesB");
    clean("modesB");
    const ok = await q.evaluate(() => !!window.__afterframe.guess?.parentOk);
    if (!ok) fail(`modesB: fixture ${BASE_GUESS} on ${BASE_BUNDLE} did not open (${await q.evaluate(() => window.__afterframe.guess?.error ?? window.__afterframe.error ?? "?")})`);
    else {
      await q.evaluate(() => { window.__afterframeApi.setModeMove("fly"); window.__afterframeApi.setPathLine(true); });
      const sp = (await q.evaluate(() => window.__afterframeApi.info())).spacing;
      await q.mouse.click(640, 400); await q.keyboard.press("KeyT");
      res.checks.modesB = [];
      for (const k of [8, 20]) {
        await settle(q, `api.setMode('raw'); api.offPath(0, ${k * sp})`, 3000);
        const r = await q.evaluate(() => ({ ...window.__gv.eqR1(), tidy: window.__afterframe.tidy, base: window.__afterframe.base, baseOn: window.__afterframe.baseOn }));
        res.checks.modesB.push({ spacings: k, ...r });
        if (!(r.r === 1 && r.composite && r.maxDiff === 0)) fail(`modesB tidy+base ${k} spacings: forced composite at r=1 differs on ${(r.diffShare * 100).toFixed(2)} % (max ${r.maxDiff}/255)`);
      }
      if (!res.checks.modesB.some((x) => x.base > 0)) fail("modesB: the base layer never showed (base strength 0 at every pose tried)");
    }
    await q.close();
  }

  // ---- selfRaw: G = F, raw ----
  {
    const q = await openLayer(withGuess(bundleName, SELF_GUESS), "self");
    clean("self");
    res.checks.selfFiles = await q.evaluate(() => { const g = window.__afterframe.guess ?? {}; return { gFile: g.gFile ?? null, fFile: g.fFile ?? null, differs: g.fileKindDiffers ?? null, ext: g.ext ?? null, fExt: window.__afterframe.ext ?? null }; });
    { const f = res.checks.selfFiles; if (!f.gFile || f.differs !== false || f.ext !== f.fExt) fail(`selfRaw: G was not read the way F was (${JSON.stringify(f)})`); }
    await q.evaluate(() => { window.__afterframeApi.setModeMove("fly"); window.__afterframeApi.setPathLine(true); window.__afterframeApi.setMode("raw"); });
    const sp = (await q.evaluate(() => window.__afterframeApi.info())).spacing;
    res.checks.selfRaw = [];
    for (const k of [3, 8]) {
      await settle(q, `api.offPath(${OFF_CAM}, ${k * sp})`, 2500);
      const r = await q.evaluate(() => { const api = window.__afterframeApi, G = api.guess, gv = window.__gv;
        api.drawDirect(); const F = gv.read(); G.set(true, false); const st = G.drawNow(); const C = gv.read();
        G.set(true, true);
        return { r: st.r, composite: st.composite, share: st.share, ...gv.diff(F, C) }; });
      await q.evaluate(() => window.__afterframeApi.pause(false)); await sleep(800);
      r.hudMarkOff = await q.evaluate(() => { window.__afterframeApi.guess.set(true, false); return new Promise((ok) => setTimeout(() => ok(document.getElementById("hud").textContent.split("\n").slice(-1)[0]), 700)); });
      await q.evaluate(() => window.__afterframeApi.guess.set(true, true));
      res.checks.selfRaw.push({ spacings: k, ...r });
      if (!(r.r < 1 && r.composite && r.share === 0)) fail(`selfRaw ${k}: G = F in raw gave share ${r.share} (r ${r.r}, composite ${r.composite})`);
      if (/(^|\D)0 % of view/.test(r.hudMarkOff)) fail(`selfRaw ${k}: marking-off HUD claims 0 % while G is on screen: ${r.hudMarkOff}`);
    }
    await q.close();
  }

  // ---- fileKinds (X41 step 3): scene.spz NAMED beside F from scene.ply is said on screen; with &file=spz the kinds agree and G = F ----
  {
    res.checks.fileKinds = [];
    for (const [tag, fileParam, wantDiffers] of [["named_spz", null, true], ["named_spz_file_spz", "spz", false]]) {
      const u = new URL(withGuess(bundleName, SELFSPZ_GUESS)); if (fileParam) u.searchParams.set("file", fileParam);
      const q = await openLayer(u.href, "kinds_" + tag);
      clean("kinds_" + tag);
      await q.evaluate(() => { window.__afterframeApi.setModeMove("fly"); window.__afterframeApi.setPathLine(true); window.__afterframeApi.setMode("raw"); });
      const sp = (await q.evaluate(() => window.__afterframeApi.info())).spacing;
      await settle(q, `api.offPath(${OFF_CAM}, ${8 * sp})`, 2500);
      const st = await q.evaluate(() => { const api = window.__afterframeApi, G = api.guess, g = window.__afterframe.guess;
        api.drawDirect(); G.set(true, false); const s = G.drawNow(); G.set(true, true);
        return { r: s.r, composite: s.composite, share: s.share, gFile: g.gFile ?? null, fFile: g.fFile ?? null, differs: g.fileKindDiffers ?? null }; });
      await q.evaluate(() => window.__afterframeApi.pause(false)); await sleep(800);
      const row = { tag, ...st, hudNote: /file kinds differ/.test(await hud(q)) };
      res.checks.fileKinds.push(row);
      if (row.differs !== wantDiffers || row.hudNote !== wantDiffers) fail(`fileKinds ${tag}: differs ${row.differs}, HUD note ${row.hudNote}, expected ${wantDiffers} (${row.gFile} beside ${row.fFile})`);
      if (!wantDiffers && !(row.r < 1 && row.composite && row.share === 0)) fail(`fileKinds ${tag}: G = F from the same kind of file gave share ${row.share} (r ${row.r}, composite ${row.composite})`);
      if (wantDiffers && !(row.r < 1 && row.composite && row.share > 0)) fail(`fileKinds ${tag}: the known over-read did not show (share ${row.share}, r ${row.r}): the fixture does not test the note`);
      await q.close();
    }
  }

  // ---- (2) brokenSpz ----
  {
    const q = await open(withGuess(bundleName, BROKEN_GUESS), "broken");
    const l = res.broken_log; if (l.bad.length) fail(`broken: HTTP errors ${l.bad.join("; ")}`);
    if (l.errors.length) fail(`broken: page errors ${l.errors.join("; ")}`);
    await sleep(4000);
    const st = await q.evaluate(() => ({ ready: !!window.__afterframe.ready, error: window.__afterframe.error ?? null, fps: window.__afterframe.fps, g: window.__afterframe.guess ? { ...window.__afterframe.guess } : null }));
    const h = await hud(q);
    await q.evaluate(PAGE_HELPERS);
    const mean = await q.evaluate(() => { window.__afterframeApi.drawDirect(); return window.__gv.mean(window.__gv.read()); });
    res.checks.brokenSpz = { ready: st.ready, error: st.error, fps: st.fps, on: st.g?.on, parentOk: st.g?.parentOk, guessError: st.g?.error, hudSaysWhy: !!st.g?.error && h.includes(st.g.error), canvasMean: +mean.toFixed(2) };
    await q.screenshot({ path: out + "/broken_spz.png" });
    if (!st.ready || st.error || !(st.fps > 0) || !(mean > 5)) fail(`brokenSpz: the faithful picture was not drawn (ready ${st.ready}, error ${st.error}, fps ${st.fps}, mean ${mean})`);
    if (!st.g || st.g.on || st.g.parentOk || !st.g.error || !res.checks.brokenSpz.hudSaysWhy) fail("brokenSpz: the layer did not stay off with the reason in the HUD");
    await q.close();
  }

  // ---- (5) wrongBundle ----
  {
    const q = await open(withGuess(bundleName, WRONGB_GUESS), "wrongb");
    clean("wrongb");
    await sleep(1500);
    const s2 = await q.evaluate(() => window.__afterframe.guess ? { ...window.__afterframe.guess } : null);
    const h = await hud(q);
    res.checks.wrongBundle = { parentOk: s2?.parentOk, on: s2?.on, error: s2?.error, hudSaysWhy: !!s2?.error && h.includes(s2.error) };
    if (!s2 || s2.parentOk || s2.on || !/bundle/.test(s2.error ?? "") || !res.checks.wrongBundle.hudSaysWhy) fail("wrongBundle: a guess made for another bundle name did not keep the layer off with the reason in the HUD");
    await q.close();
  }

  // ---- (3) shareLag + (4) helpLine, on the given guess ----
  {
    const q = await openLayer(url, "lag");
    clean("lag");
    await q.evaluate(() => { window.__afterframeApi.setModeMove("fly"); window.__afterframeApi.setPathLine(false); window.__afterframeApi.setMode("raw"); });
    const sp = (await q.evaluate(() => window.__afterframeApi.info())).spacing;
    res.checks.shareLag = await q.evaluate(async (sp) => {
      const api = window.__afterframeApi, G = api.guess, raf = () => new Promise((r) => requestAnimationFrame(() => r()));
      const hudLine = () => document.getElementById("hud").textContent.split("\n").filter((x) => /AI guess/.test(x)).join(" | ");
      const rows = [];
      for (const mark of [false, true]) for (let k = 0; k < 6; k++) {
        G.set(true, mark);
        api.offPath(600, 8 * sp); for (let i = 0; i < 20 + 3 * k; i++) await raf();
        api.gotoCamera(600); await raf(); await raf();
        api.offPath(600, 8 * sp);
        let first = null, zeroFrames = 0, zeroHud = 0, frames = 0;
        for (let i = 0; i < 40; i++) { await raf(); const s = G.state(); const h = hudLine();
          if (s.composite) { frames++; if (first === null) first = { i, share: s.share, hud: h }; if (!(s.share > 0)) zeroFrames++; if (/(^|\D)0 % of view/.test(h)) zeroHud++; } }
        rows.push({ mark, k, first, frames, zeroFrames, zeroHud });
      }
      G.set(true, true); return rows;
    }, sp);
    for (const r of res.checks.shareLag) if (!r.first || !(r.first.share > 0) || r.zeroFrames || r.zeroHud) { fail(`shareLag: mark ${r.mark} trial ${r.k}: first composite share ${r.first?.share}, ${r.zeroFrames} frames share 0, ${r.zeroHud} HUD frames say 0 %`); break; }
    // helpLine: own line, inside the window
    await settle(q, `api.offPath(${OFF_CAM}, ${3 * sp})`, 1200);
    await q.evaluate(() => window.__afterframeApi.pause(false)); await sleep(600);
    res.checks.helpLine = await q.evaluate(() => {
      const el = document.getElementById("hud"), want = "G guess layer · X AI marking";
      const lines = el.textContent.split("\n"); const line = lines.find((x) => x.startsWith(want)) ?? null; const own = line !== null;
      const node = el.firstChild, at = own ? node.textContent.indexOf("\n" + line) + 1 : -1;   // the whole line must lie inside the window
      let rect = null; if (at > 0) { const rg = document.createRange(); rg.setStart(node, at); rg.setEnd(node, at + line.length); const b = rg.getBoundingClientRect(); rect = { left: b.left, right: b.right, top: b.top, bottom: b.bottom }; }
      return { own, rect, innerWidth: window.innerWidth, innerHeight: window.innerHeight, line: line ?? lines.find((x) => x.includes("G guess")) ?? null };
    });
    const hl = res.checks.helpLine;
    if (!hl.own || !hl.rect || !(hl.rect.right <= hl.innerWidth && hl.rect.left >= 0 && hl.rect.bottom <= hl.innerHeight && hl.rect.right > hl.rect.left)) fail(`helpLine: the guess keys are not on their own visible HUD line (${JSON.stringify(hl)})`);
    await q.screenshot({ path: out + "/help_line.png" });
    await q.close();
  }
} catch (e) { fail("driver: " + String(e).slice(0, 300)); }
await b.close();
res.pass = res.fails.length === 0;
res.pictures = ["help_line.png", "broken_spz.png", "default.png", "layer_off.png", "mark_on.png", "mark_off.png", "layer_off_8.png", "mark_on_8.png", "mark_off_8.png"].filter((f) => fs.existsSync(out + "/" + f)).map((f) => out + "/" + f);
console.log(JSON.stringify(res, null, 1));
process.exit(res.pass ? 0 : 1);
