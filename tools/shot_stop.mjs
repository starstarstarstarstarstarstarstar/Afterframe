// Browser driver for step 57 (a place that stops after exploring has started, the stop screens, the sitting lock).
// node tools/shot_stop.mjs --base http://127.0.0.1:PORT --scenario NAME [--shots DIR] [--place pl0]
// The server is started by the caller (tests/test_study_stop.py, or by hand on 5397) from a made-up demo manifest whose places
// all use /players/fake.html. Windows open in the agent screen (DISPLAY comes from the environment, never set here).
// Prints ONE json line {scenario, ...observations}; the caller reads the server's logs for the rest.
import { createRequire } from "node:module";
import fs from "node:fs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
const arg = (k, d) => { const i = process.argv.indexOf("--" + k); return i > 0 ? process.argv[i + 1] : d; };
const base = arg("base"), scenario = arg("scenario"), shots = arg("shots", null), place = arg("place", "pl0");
if (shots) fs.mkdirSync(shots, { recursive: true });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const b = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist", "--disable-accelerated-video-decode"] });
const ctx = await b.newContext({ viewport: { width: 1280, height: 720 } });
const p = await ctx.newPage();
const out = { scenario, errors: [] };
p.on("pageerror", (e) => out.errors.push(String(e).slice(0, 200)));
const shot = async (name) => { if (shots) { for (let i = 0; ; i++) { try { await p.screenshot({ path: `${shots}/${name}.png` }); break; } catch (e) { if (i >= 3) throw e; await sleep(500); } } out.shots = [...(out.shots || []), `${shots}/${name}.png`]; } };
const player = () => p.frames().find((f) => f.url().includes("/players/fake.html"));
const exploreFrame = () => p.frames().find((f) => f.url().includes("/explore/"));
const screenName = () => p.evaluate(() => document.getElementById("screen")?.dataset.screen);
const begin = async () => { await p.waitForSelector("#begin"); await p.click("#begin"); };
const waitScreen = (name, ms = 20000) => p.waitForSelector(`#screen[data-screen="${name}"]`, { timeout: ms });
const stateOf = () => (exploreFrame() || p.mainFrame()).evaluate(() => document.body.dataset.state).catch(() => null);
const KEY = "Control+Shift+KeyP";
async function focusPlayer() { await p.mouse.click(640, 360); }      // the player fills the window: a click lands in it

try {
  if (scenario === "error_after_ready" || scenario === "error_before_ready") {
    await p.goto(base + "/"); await shot("5_instructions"); await begin();
    if (scenario === "error_after_ready") { await p.waitForSelector("#explore-frame"); await sleep(1200); out.state_at_1s = await stateOf(); await shot("1_explore_running"); }
    await waitScreen("explore-problem"); await shot("4_app_after_stop");
    out.screen = await screenName(); out.text = await p.evaluate(() => document.getElementById("screen").innerText);
  } else if (scenario === "key_in_player" || scenario === "key_in_parent" || scenario === "key_in_explore_page") {
    await p.goto(base + "/"); await begin(); await p.waitForSelector("#explore-frame");
    while ((await stateOf()) !== "running") await sleep(100);
    await sleep(2000);
    if (scenario === "key_in_player") { await focusPlayer(); await p.keyboard.press(KEY); }
    else if (scenario === "key_in_explore_page") { await exploreFrame().locator("#count").click({ force: true }).catch(() => {}); await exploreFrame().evaluate(() => { document.activeElement?.blur?.(); window.focus(); }); await p.keyboard.press(KEY); }
    else await p.evaluate(() => document.dispatchEvent(new KeyboardEvent("keydown", { code: "KeyP", ctrlKey: true, shiftKey: true, bubbles: true })));
    await waitScreen("explore-problem", 8000); out.screen = await screenName();
  } else if (scenario === "standalone_error" || scenario === "standalone_key") {      // the explore page alone: the stop screen itself
    await p.goto(`${base}/explore/${place}?seconds=${arg("seconds", "60")}`);
    while ((await stateOf()) !== "running") await sleep(100);
    if (scenario === "standalone_key") { await sleep(1300); await shot("1_explore_running"); await focusPlayer(); await p.keyboard.press(KEY); }
    while ((await stateOf()) !== "problem") await sleep(100);
    await sleep(300); await shot(scenario === "standalone_error" ? "2_stop_after_error" : "3_stop_after_key");
    out.state = await stateOf(); out.has_player = await p.evaluate(() => !!document.getElementById("player"));
    out.problem_visible = await p.evaluate(() => getComputedStyle(document.getElementById("problem")).display);
    out.count_visible = await p.evaluate(() => getComputedStyle(document.getElementById("count")).display);
  } else if (scenario === "key_loading_then_done") {          // fake player: ready at 1.5 s; seconds=2
    await p.goto(`${base}/explore/${place}?seconds=2`);
    await sleep(500); await focusPlayer(); await p.keyboard.press(KEY); await sleep(200);
    out.state_after_key_loading = await stateOf();
    while ((await stateOf()) !== "done") await sleep(100);
    await p.keyboard.press(KEY); await p.evaluate(() => document.dispatchEvent(new KeyboardEvent("keydown", { code: "KeyP", ctrlKey: true, shiftKey: true, bubbles: true })));
    await sleep(600); out.state_after_key_done = await stateOf();
  } else if (scenario === "foreign_messages") {
    await p.goto(`${base}/explore/${place}?seconds=6`);
    while ((await stateOf()) !== "running") await sleep(100);
    await p.evaluate(() => { postMessage({ type: "error", reason: "from the page itself" }, "*"); postMessage({ type: "stop_key" }, "*"); });
    const o = await ctx.newPage(); await o.goto(base.replace("127.0.0.1", "localhost") + "/preflight");     // another origin
    const pop = ctx.waitForEvent("page");
    await o.evaluate((u) => { window.__w = window.open(u); }, `${base}/explore/${place}?seconds=6`);
    const w = await pop; await w.waitForLoadState();
    const st = () => w.evaluate(() => document.body.dataset.state);
    while ((await st()) !== "running") await sleep(100);
    await o.evaluate(() => { __w.postMessage({ type: "error", reason: "other origin" }, "*"); __w.postMessage({ type: "stop_key" }, "*"); });
    await sleep(800);
    out.state_main = await stateOf(); out.state_popup = await st();
    out.popup_origin_sender = "http://localhost vs the page's own http://127.0.0.1";
  } else if (scenario === "stops_then_clean") {
    out.runs = [];
    for (let i = 0; i < 3; i++) {
      await p.goto(base + "/?fast=1"); await begin();
      await p.waitForSelector(`#screen[data-screen="explore-problem"], #screen[data-screen="explore-end"]`, { timeout: 20000 });
      out.runs.push(await screenName());
    }
  } else if (scenario === "lock") {
    await p.goto(base + "/");
    await p.waitForSelector('#screen[data-screen="locked"]', { timeout: 15000 }); await sleep(300);
    await shot("6_sitting_lock"); out.text = await p.evaluate(() => document.body.innerText);
  } else throw new Error("unknown scenario " + scenario);
} catch (e) { out.error = String(e).slice(0, 400); }
console.log(JSON.stringify(out));
await b.close();
