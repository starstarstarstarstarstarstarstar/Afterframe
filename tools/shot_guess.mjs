// Check of the viewer's AI guess layer (run pq-20261114-guess, package V; DESIGN.md sections 1, 3, 4 V).
//
//   node tools/shot_guess.mjs OUT URL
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
import { createRequire } from "node:module";
import fs from "node:fs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const [out, url] = process.argv.slice(2);
if (!out || !url) { console.error("usage: node tools/shot_guess.mjs OUT URL"); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const CAMS = [0, 300, 600, 900, 1199];      // the filmed cameras tried (indices into scene.json cameras)
const OFF_CAM = 600;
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
} catch (e) { fail("driver: " + String(e).slice(0, 300)); }
await b.close();
res.pass = res.fails.length === 0;
res.pictures = ["default.png", "layer_off.png", "mark_on.png", "mark_off.png", "layer_off_8.png", "mark_on_8.png", "mark_off_8.png"].filter((f) => fs.existsSync(out + "/" + f)).map((f) => out + "/" + f);
console.log(JSON.stringify(res, null, 1));
process.exit(res.pass ? 0 : 1);
