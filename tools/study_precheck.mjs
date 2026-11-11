// Browser half of `python -m afterframe.study.precheck` (step 46). Loads the explore page of each place on a SCRATCH study
// server (given by --base), a fresh browser context per try, and prints one JSON line per try: {id, arm, try, ms, state}.
// state = "running" (ready) | "problem" | "timeout". No screenshot, no file written. Launch flags are those of
// tools/shot_players.mjs (windows open inside the agent screen; DISPLAY is never set here).
import { createRequire } from "node:module";
const require = createRequire(process.env.PW_PACKAGE || "/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const arg = (k, d) => { const i = process.argv.indexOf(k); return i < 0 ? d : process.argv[i + 1]; };
const base = arg("--base"), tries = Number(arg("--tries", 3)), waitMs = Number(arg("--wait-ms", 35000));
const places = JSON.parse(arg("--places", "[]"));           // [{id, arm}]
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
let browser;
try {
  browser = await chromium.launch({ executablePath: exe, headless: false,
    args: ["--use-angle=gl", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required", "--disable-accelerated-video-decode"] });
} catch (e) { console.error("BROWSER_START_FAILED " + String(e).split("\n")[0].slice(0, 300)); process.exit(2); }
for (const p of places) {
  for (let t = 1; t <= tries; t++) {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
    const page = await ctx.newPage();
    const t0 = Date.now();
    let state = "timeout";
    try {
      await page.goto(`${base}/explore/${encodeURIComponent(p.id)}`, { timeout: waitMs });
      await page.waitForFunction(() => ["running", "problem", "done"].includes(document.body.dataset.state), null, { timeout: waitMs });
      state = await page.evaluate(() => document.body.dataset.state);
      if (state === "done") state = "running";
    } catch (e) { state = "timeout"; }
    console.log(JSON.stringify({ id: p.id, arm: p.arm, try: t, ms: Date.now() - t0, state }));
    await ctx.close();
  }
}
await browser.close();
