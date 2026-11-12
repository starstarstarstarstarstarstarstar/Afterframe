// Scripted participant for the user-test app (step 24). Drives the REAL page through its screen controls in a
// headed Chromium inside the agent screen (DISPLAY comes from the environment; never set it here).
// node tools/shot_study.mjs --plan PLAN.json --mode truth|neg|mirror|random [--shots DIR] [--leak FILE]
//                           [--reload-after N] [--port 5392] [--result FILE]
// PLAN.json: {"count": N, "answers": {question_id: {kind, deg | pts, pts_mirror | pick (1|2) | ans}}}
// The plan is written by runs/study/partc.py from the private files; this script never opens them.
import { createRequire } from "node:module";
import fs from "node:fs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";

const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : d; };
const plan = JSON.parse(fs.readFileSync(arg("plan"), "utf8"));
const mode = arg("mode", "truth");
const shots = arg("shots", null);
const leakFile = arg("leak", null);
const reloadAfter = +arg("reload-after", -1);
const port = arg("port", "5392");
if (shots) fs.mkdirSync(shots, { recursive: true });

let seed = 12345;
const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };

const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist"] });
const p = await b.newPage({ viewport: { width: 1600, height: 900 } });
const seen = [];
const errors = [];
p.on("pageerror", (e) => errors.push(String(e).slice(0, 300)));
p.on("response", async (r) => {
  const ct = r.headers()["content-type"] || "";
  const rec = { url: r.url(), status: r.status(), ctype: ct };
  if (/json|html|javascript|css|text/.test(ct)) { try { rec.body = await r.text(); } catch { rec.body = null; } }
  seen.push(rec);
});
const out = { mode, answered: [], reload: null, explore: null, errors };
const shot = async (name) => { if (shots) await p.screenshot({ path: `${shots}/${name}.png` }); };
const base = `http://127.0.0.1:${port}/`;
await p.goto(base + "?fast=1");

// step 57: a one-time instruction page comes first; press Start when it is there
await p.waitForSelector('#begin, #screen[data-screen="explore"]', { timeout: 15000 });
if (await p.$('#begin')) await p.click('#begin');
// explore phase: iframe present, then REMOVED (not hidden) when the time is up
await p.waitForSelector('#screen[data-screen="explore"][data-ready="1"]');
out.explore = { frameBefore: await p.evaluate(() => document.querySelectorAll("iframe").length) };
await p.waitForTimeout(1600);
await shot("1_explore");
await p.waitForSelector('#screen[data-screen="explore-end"]', { timeout: 20000 });
out.explore.frameAfter = await p.evaluate(() => document.querySelectorAll("iframe").length);

const waitQ = async (notId) => {
  await p.waitForFunction((n) => { const s = document.getElementById("screen"); return s.dataset.ready === "1" && s.dataset.qid && s.dataset.qid !== n; }, notId, { timeout: 30000 });
  return p.evaluate(() => ({ qid: document.getElementById("screen").dataset.qid, kind: document.getElementById("screen").dataset.screen }));
};
const confidence = async (n) => { await p.waitForSelector("#conf"); await p.click(`#conf button[data-c="${n}"]`); };
const shotKinds = new Set();

async function dragTo(x0, y0, x1, y1) {
  await p.mouse.move(x0, y0);
  await p.mouse.down();
  await p.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, { steps: 4 });
  await p.mouse.move(x1, y1, { steps: 6 });
  await p.mouse.up();
}

let prev = null;
for (let n = 0; n < plan.count; n++) {
  let { qid, kind } = await waitQ(prev);
  if (n === reloadAfter) {                       // reload in the middle of the place: the same question must come back
    await p.reload();
    const again = await waitQ(null);
    out.reload = { before: qid, after: again.qid, same: again.qid === qid, afterAnswers: n };
    qid = again.qid; kind = again.kind;
  }
  const a = plan.answers[qid];
  if (!a) throw new Error("no plan for " + qid);
  if (kind === "pointing") {
    let deg = a.deg;
    if (mode === "neg") deg = -deg;
    if (mode === "random") deg = rnd() * 360 - 180;
    const box = await (await p.$("#dial")).boundingBox();
    const cx = box.x + box.width / 2, cy = box.y + box.height / 2, R = 100, t = (deg * Math.PI) / 180;
    await dragTo(cx, cy - R, cx + R * Math.sin(t), cy - R * Math.cos(t));
    if (!shotKinds.has("pointing")) { await p.waitForTimeout(200); await shot("2_pointing"); }
    await p.click("#ok");
    out.answered.push({ qid, kind, sent_deg: deg });
  } else if (kind === "map") {
    const cvb = await (await p.$("#mapcanvas")).boundingBox();
    if (!shotKinds.has("map")) await shot("3_map_empty");
    let pts = mode === "mirror" ? a.pts_mirror : a.pts;
    if (mode === "random") pts = a.pts.map(() => [0.1 + 0.8 * rnd(), 0.1 + 0.8 * rnd()]);
    const chips = await p.$$(".chip");
    for (let i = 0; i < chips.length; i++) {
      const cb = await chips[i].boundingBox();
      const [x, y] = pts[i];                                  // y is UP in the plan; the screen y is down: flip here
      await dragTo(cb.x + cb.width / 2, cb.y + cb.height / 2, cvb.x + x * cvb.width, cvb.y + (1 - y) * cvb.height);
    }
    if (!shotKinds.has("map")) { await p.waitForTimeout(200); await shot("3_map"); }
    await p.click("#ok");
    out.answered.push({ qid, kind, sent_pts: pts });
  } else if (kind === "distance") {
    if (!shotKinds.has("distance")) await shot("4_distance");
    await p.click(a.pick === 1 ? "#p1" : "#p2");
    out.answered.push({ qid, kind, pick: a.pick });
  } else {
    if (!shotKinds.has("recognition")) await shot("5_recognition");
    await p.click(`[data-a="${a.ans}"]`);
    out.answered.push({ qid, kind, ans: a.ans });
  }
  shotKinds.add(kind);
  await confidence(3);
  prev = qid;
  await p.waitForTimeout(60);
}
await p.waitForTimeout(500);
if (leakFile) fs.writeFileSync(leakFile, JSON.stringify(seen));
fs.writeFileSync(arg("result", "/dev/null"), JSON.stringify(out, null, 1));
console.log(JSON.stringify({ ...out, answered: out.answered.length, responses: seen.length }));
await b.close();
