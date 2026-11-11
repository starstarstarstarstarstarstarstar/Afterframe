// Frame-interval bench of the viewer at 1920 x 1080 (docs/BUNDLE_BUDGET.md Part D). Usage (inside the queue job, dev server up):
//   node tools/bundle_budget_fps.mjs OUT.json bundleDir1 bundleDir2 ...      (bundleDir = path under viewer/public, e.g. bb_garden/1500k_volume)
// Per bundle: navigation -> ready time; 3 s warm-up; then >= 600 requestAnimationFrame intervals over the filmed path (one filmed camera per
// 4 frames, fixed speed). The browser's 60 Hz frame limit is NOT disabled: if the median interval sits at 16.7 ms, the limit is what is read.
import { createRequire } from "node:module";
import { writeFileSync, statSync } from "node:fs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const [outFile, ...dirs] = process.argv.slice(2);
const res = {};
for (const dir of dirs) {
  const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist"] });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  const t0 = Date.now();
  await p.goto("http://localhost:5391/?bundle=" + dir);
  await p.waitForFunction(() => window.__afterframe && (window.__afterframe.ready || window.__afterframe.error), null, { timeout: 240000 });
  const err = await p.evaluate(() => window.__afterframe.error);
  const tReady = (Date.now() - t0) / 1000;
  if (err) { res[dir] = { error: String(err) }; await b.close(); continue; }
  await p.evaluate(`document.getElementById("hud").style.display="none"; __afterframeApi.setPathLine(false); __afterframeApi.setModeMove("fly"); __afterframeApi.setMode("raw"); __afterframeApi.pause(true)`);
  await p.waitForTimeout(3000);
  const iv = await p.evaluate(() => new Promise((ok) => {
    const n = __afterframeApi.nCameras, out = []; let last = performance.now(), f = 0;
    const step = (t) => { out.push(t - last); last = t; __afterframeApi.gotoCamera(Math.floor(f / 4) % n); if (++f < 660) requestAnimationFrame(step); else ok(out.slice(1)); };
    requestAnimationFrame(step);
  }));
  const s = [...iv].sort((x, y) => x - y), q = (r) => s[Math.min(s.length - 1, Math.floor(r * s.length))];
  const splats = await p.evaluate(() => window.__afterframe.splats);
  res[dir] = { frames: iv.length, median_ms: q(0.5), p95_ms: q(0.95), fps_median: 1000 / q(0.5), fps_mean: 1000 / (iv.reduce((a, c) => a + c, 0) / iv.length),
    at_60hz_limit: q(0.5) > 15.5 && q(0.5) < 18, ready_s: tReady, splats,
    spz_bytes: statSync("viewer/public/" + dir + "/scene.spz").size };
  console.log(dir, JSON.stringify(res[dir]));
  await b.close();
}
writeFileSync(outFile, JSON.stringify(res, null, 1));
