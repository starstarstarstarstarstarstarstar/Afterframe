// Step 46 K8: after a place's questions are answered (tools/shot_study.mjs), open the app again and walk the new items in
// the real page: seen-before, a reload at the item, three opinion statements, then the next place. Screenshots of DEMO only.
import { createRequire } from "node:module";
import fs from "node:fs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : d; };
const port = arg("port", "5395"), shots = arg("shots"), leak = arg("leak");
fs.mkdirSync(shots, { recursive: true });
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required", "--disable-accelerated-video-decode"] });
const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
const seen = [];
p.on("response", async (r) => { const ct = r.headers()["content-type"] || ""; const rec = { url: r.url(), status: r.status() };
  if (/json|html/.test(ct)) { try { rec.body = await r.text(); } catch { rec.body = ""; } } seen.push(rec); });
const base = `http://127.0.0.1:${port}/?fast=1`;
const out = { screens: [] };
const wait = (s) => p.waitForSelector(`#screen[data-screen="${s}"][data-ready="1"]`, { timeout: 20000 });
const plan = JSON.parse(fs.readFileSync(arg("plan"), "utf8"));
await p.goto(base);
// the place itself: explore in the real page (3 s demo clock), then its questions answered through the same routes
// the page uses (the question screens were proven by step 24; this step is about what comes after them)
await p.waitForSelector('#screen[data-screen="explore-end"]', { state: "attached", timeout: 30000 });
await p.screenshot({ path: `${shots}/0_explore_end.png` });
out.answers = await p.evaluate(async (plan) => {
  let n = 0;
  for (;;) {
    const r = await fetch("/api/question"); if (r.status !== 200) break;
    const q = (await r.json()).question, a = plan.answers[q.id];
    const ans = a.kind === "pointing" ? a.deg : a.kind === "map" ? a.pts : a.kind === "distance" ? q.shown[a.pick] : a.ans;
    const res = await fetch("/api/answer", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question_id: q.id, answer: ans, confidence: 3, response_ms: 500 }) });
    if (res.status !== 200) return "refused " + res.status + " " + q.id;
    n++;
  }
  return n;
}, plan);
await p.reload();
await wait("seen-before");
out.screens.push(await p.evaluate(() => document.getElementById("screen").innerText));
await p.screenshot({ path: `${shots}/1_seen_before.png` });
await p.reload(); await wait("seen-before");                       // reload at the item: shown again
await p.click('[data-a="no"]');
for (let n = 1; n <= 3; n++) {
  await wait("opinion");
  out.screens.push(await p.evaluate(() => document.getElementById("screen").innerText));
  if (n === 1) await p.screenshot({ path: `${shots}/2_opinion.png` });
  await p.waitForFunction((k) => document.getElementById("itemprompt") && document.querySelector(".keys").innerText.includes(`Statement ${k} of 3`), n);
  await p.keyboard.press(String(n + 3));
  await p.waitForTimeout(300);
}
await p.waitForSelector('#screen[data-screen="explore"]', { state: "attached", timeout: 20000 });
await p.screenshot({ path: `${shots}/3_next_place.png` });
out.next = await p.evaluate(() => document.getElementById("bar").innerText);
fs.writeFileSync(leak, JSON.stringify(seen));
console.log(JSON.stringify(out));
await b.close();
