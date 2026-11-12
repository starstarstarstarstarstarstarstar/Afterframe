// Browser checks for the study players (step 34). Usage: node tools/shot_players.mjs [A1 A2 A3 A4 A5 A6 B C1 C3 C4 C5 ...]
// Starts the study server in --demo mode on port 5393 (its own child process, stopped by pid at the end), drives it with playwright
// (windows open in the agent screen; DISPLAY comes from the environment file, never set here), prints PASS / FAIL lines with numbers.
// Pictures -> runs/study/players_demo/shots/. Image measurements: afterframe/study/players/check_pics.py.
import { createRequire } from "node:module";
import { spawn, execFileSync } from "node:child_process";
import { mkdirSync, readFileSync, existsSync, rmSync } from "node:fs";
const require = createRequire("/tmp/claude-1000/pw/package.json");
const { chromium } = require("playwright-core");
const REPO = new URL("..", import.meta.url).pathname.replace(/\/$/, "");
const DEMO = `${REPO}/runs/study/players_demo`, SHOTS = `${DEMO}/shots`;
const PORT = Number(process.env.PORT || 5393), B = `http://127.0.0.1:${PORT}`;
const exe = process.env.HOME + "/.cache/ms-playwright/chromium-1243/chrome-linux64/chrome";
mkdirSync(SHOTS, { recursive: true });
const want = process.argv.slice(2);
const on = (k) => want.length === 0 || want.includes(k);
const PY = `${REPO}/.venv/bin/python`;
const pic = (cmd, png, ...rest) => JSON.parse(execFileSync(PY, ["-m", "afterframe.study.players.check_pics", cmd, png, ...rest], { cwd: REPO, encoding: "utf8" }));
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const out = (ok, name, msg) => console.log(`${ok ? "PASS" : "FAIL"} ${name} ${msg}`);
const stage = (n) => `${B}/players/${n}`;

// ---- server ------------------------------------------------------------------------------------------------------------
for (const f of ["answers.jsonl", "answers.session.jsonl", "answers.blind.jsonl", "preflight.jsonl"]) rmSync(`${DEMO}/${f}`, { force: true });
rmSync(`${DEMO}/private`, { recursive: true, force: true });
const srv = spawn(PY, ["-m", "afterframe.study.server", "--manifest", `${DEMO}/manifest.json`, "--port", String(PORT), "--demo",
  "--clips", `${DEMO}/clips`, "--log", `${DEMO}/answers.jsonl`, "--private", `${DEMO}/private`, "--preflight-log", `${DEMO}/preflight.jsonl`,
  "--pidfile", `${DEMO}/server.pid`], { cwd: REPO, stdio: ["ignore", "ignore", "inherit"] });
for (let i = 0; i < 50; i++) { try { if ((await fetch(B + "/api/state")).ok) break; } catch {} await sleep(200); }
const design = JSON.parse(readFileSync(`${DEMO}/private/design.json`, "utf8"));
const placeOf = (arm) => design.find((d) => d.arm === arm).place;

const browser = await chromium.launch({ executablePath: exe, headless: false, args: ["--use-angle=gl", "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required", "--disable-accelerated-video-decode"] });
console.log("browser", browser.version());
const outside = new Set(); let nreq = 0;
const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
ctx.on("request", (r) => { const u = r.url(); nreq++; if (!u.startsWith(B) && !/^(data|blob|about):/.test(u)) outside.add(u); });
const newPage = async (w = 1280, h = 720) => { const p = await ctx.newPage(); await p.setViewportSize({ width: w, height: h }); p.on("pageerror", (e) => console.log("pageerror", String(e).slice(0, 200))); return p; };
const settle = async (p, ms = 15000) => { await p.waitForFunction(() => window.__player && (window.__player.ready || window.__player.error), null, { timeout: ms }); return p.evaluate(() => ({ ready: window.__player.ready, error: window.__player.error })); };
async function drag(p, dx, dy) {   // the picture follows the pointer; chunks keep every stroke inside the window
  const n = Math.ceil(Math.max(Math.abs(dx) / 900, Math.abs(dy) / 560, 1));
  for (let i = 0; i < n; i++) {
    const sx = dx < 0 ? 1200 : 80, sy = dy > 0 ? 40 : 640;
    await p.mouse.move(sx, sy); await p.mouse.down();
    await p.mouse.move(sx + dx / n, sy + dy / n, { steps: 12 }); await p.mouse.up();
  }
}
const shot = async (p, name) => { const f = `${SHOTS}/${name}.png`; await p.screenshot({ path: f }); return f; };
const run = async (k, fn) => { if (!on(k)) return; try { await fn(); } catch (e) { out(false, k, "threw: " + String(e).slice(0, 300)); } };
const P = (name, q = "") => `${stage(name)}?src=/clips/${q}`;

await run("A1", async () => {
  const p = await newPage(); await p.goto(P("p.html", "p_f.webm&t0=0&t1=6"));
  const s = await settle(p); console.log("A1 state", JSON.stringify(s)); const f = await shot(p, "A1_p_start"); const c = pic("f", f);
  out(s.ready && c.corr_F > 0.8 && c.corr_F - c.corr_mirrored_F > 0.3, "A1 P start: F upright", `corr_F=${c.corr_F.toFixed(3)} corr_mirrored_F=${c.corr_mirrored_F.toFixed(3)}`);
  const m = await newPage(); await m.goto(P("p.html", "p_f_mirror.webm&t0=0&t1=6")); await settle(m);
  const cm = pic("f", await shot(m, "A1_p_start_MIRRORED_CLIP"));
  out(!(cm.corr_F > 0.8 && cm.corr_F - cm.corr_mirrored_F > 0.3) && cm.corr_mirrored_F > cm.corr_F, "A1 control: a deliberately mirrored clip FAILS the F check", `corr_F=${cm.corr_F.toFixed(3)} corr_mirrored_F=${cm.corr_mirrored_F.toFixed(3)} (the A1 test needs corr_F > 0.8 and ahead of the mirror by 0.3: this clip does not pass it, so the mirrored clip is caught)`);
  await p.close(); await m.close();
});
await run("A2", async () => {
  const p = await newPage(); await p.goto(P("p.html", "p_f.webm&t0=0&t1=6")); await settle(p);
  await drag(p, -(90 / 69) * 1280, 0); await sleep(500);
  const v = await p.evaluate(() => window.__player.view()); const f = await shot(p, "A2_p_look_right_90");
  const r = pic("disc", f, "red"), b = pic("disc", f, "blue");
  out(r.cx_frac !== null && Math.abs(r.cx_frac - 0.5) < 0.06 && Math.abs(r.cy_frac - 0.5) < 0.08 && b.mass_px < 200, "A2 P after drag 90 right: red disc centred, blue not",
    `view yaw=${v.yaw.toFixed(1)} pitch=${v.pitch.toFixed(1)} red=(${r.cx_frac?.toFixed(3)},${r.cy_frac?.toFixed(3)}) mass=${r.mass_px} blue_mass=${b.mass_px}`);
  await p.keyboard.press("ArrowLeft"); await p.reload(); await settle(p);
  await drag(p, 0, (60 / 69) * 1280); await sleep(500);
  const v2 = await p.evaluate(() => window.__player.view()); const f2 = await shot(p, "A2_p_look_up_60"); const g = pic("disc", f2, "green");
  out(g.cx_frac !== null && Math.abs(g.cx_frac - 0.5) < 0.06 && Math.abs(g.cy_frac - 0.5) < 0.08, "A2 P after drag up 60: green disc centred",
    `view yaw=${v2.yaw.toFixed(1)} pitch=${v2.pitch.toFixed(1)} green=(${g.cx_frac?.toFixed(3)},${g.cy_frac?.toFixed(3)}) mass=${g.mass_px}`);
  // keys do the same job: six presses of Right = 90 degrees
  await p.reload(); await settle(p); await p.mouse.click(640, 300);
  for (let i = 0; i < 6; i++) await p.keyboard.press("ArrowRight");
  await sleep(400); const v3 = await p.evaluate(() => window.__player.view());
  out(Math.abs(v3.yaw - 90) < 0.5, "A2 P six Right-arrow presses = 90 deg", `yaw=${v3.yaw.toFixed(2)}`);
  await p.close();
});
await run("A3", async () => {
  const filt = execFileSync(PY, ["-c", "from afterframe.study.players import synth; print(synth.v360_filter())"], { cwd: REPO, encoding: "utf8" }).trim();
  const filt60 = execFileSync(PY, ["-c", "from afterframe.study.players import synth; print(synth.v360_filter(60))"], { cwd: REPO, encoding: "utf8" }).trim();
  console.log("A3 ffmpeg 69:", filt); console.log("A3 ffmpeg 60:", filt60);
  const p = await newPage(); await p.goto(P("v.html", "v_f.webm&t0=0&t1=6")); const s = await settle(p);
  const f = await shot(p, "A3_v_start"); const c = pic("f", f), l = pic("lines", f);
  out(s.ready && c.corr_F > 0.8 && c.corr_F - c.corr_mirrored_F > 0.3, "A3 V start: F upright", `corr_F=${c.corr_F.toFixed(3)} corr_mirrored_F=${c.corr_mirrored_F.toFixed(3)}`);
  out(l.edge_error_frac !== null && l.edge_error_frac < 0.01, "A3 V 69 deg crop: yellow lines at the image edges (within 1% of width)", `left_x=${l.left_x_frac?.toFixed(4)} right_x=${l.right_x_frac?.toFixed(4)} edge_error=${l.edge_error_frac?.toFixed(4)}`);
  const q = await newPage(); await q.goto(P("v.html", "v_f60.webm&t0=0&t1=6")); await settle(q);
  const l6 = pic("lines", await shot(q, "A3_v60_start"));
  out(l6.yellow_px < 20, "A3 control: a 60 deg crop puts the lines outside", `yellow_px=${l6.yellow_px} (69 deg crop: ${l.yellow_px})`);
  await p.close(); await q.close();
});
await run("A4", async () => {
  const v = await newPage(), p = await newPage();
  await v.goto(P("v.html", "v_f.webm&t0=0&t1=6")); await p.goto(P("p.html", "p_f.webm&t0=0&t1=6")); await settle(v); await settle(p);
  const tv = await v.evaluate(() => window.__player.seek(3.0)), tp = await p.evaluate(() => window.__player.seek(3.0)); await sleep(700);
  const cv = pic("counter", await shot(v, "A4_v_t3")).counter, cp = pic("counter", await shot(p, "A4_p_t3")).counter;
  out(Math.abs(cv - cp) <= 1 && Math.abs(cv - 90) <= 1, "A4 seek to 3.0 s: counters agree within one frame", `V=${cv} P=${cp} (expected 90) currentTime V=${tv} P=${tp}`);
  await v.close(); await p.close();
});
await run("A5", async () => {
  for (const arm of ["v", "p"]) for (const [file, what] of [["notvideo.webm", "text file renamed .webm"], ["odd_codec.avi", "mpeg4-in-avi clip"], ["h264.mp4", "H.264 mp4 (info only)"]]) {
    const p = await newPage(); const t0 = Date.now(); await p.goto(P(`${arm}.html`, `${file}&t0=0&t1=2`));
    let s; try { s = await settle(p, 12000); } catch { s = { ready: false, error: "TIMEOUT 12 s: neither message" }; }
    const dt = ((Date.now() - t0) / 1000).toFixed(1);
    if (file === "h264.mp4") console.log(`INFO A5 ${arm.toUpperCase()} ${what}: ready=${s.ready} error=${s.error} after ${dt} s`);
    else out(!s.ready && !!s.error && Number(dt) < 10, `A5 ${arm.toUpperCase()} ${what}`, `error="${s.error}" after ${dt} s`);
    await p.close();
  }
});
await run("A6", async () => {
  const p = await newPage(); await p.goto(P("p.html", "preflight_noise.webm&t0=0&t1=30")); const s = await settle(p, 30000);
  await p.evaluate(() => window.__player.play()); const t0 = Date.now();
  await p.waitForFunction(() => window.__player.video.paused && window.__player.time() >= 29.9, null, { timeout: 60000 });
  const q = await p.evaluate(() => window.__player.quality()); const pct = 100 * q.dropped / q.total;
  const size = await p.evaluate(() => [window.__player.video.videoWidth, window.__player.video.videoHeight]);
  out(s.ready && pct < 2, "A6 3840x1920 30 s VP9 in P: dropped frames under 2%", `dropped=${q.dropped} of ${q.total} (${pct.toFixed(2)}%) video=${size.join("x")} wall=${((Date.now() - t0) / 1000).toFixed(1)} s browser=${browser.version()}`);
  await p.close();
});
await run("B", async () => {
  const p = await newPage(1600, 900); const t0 = Date.now();
  await p.goto(`${stage("x.html")}?content=/clips/garden.ply&settings=/clips/garden_x_settings.json&noanim=1`);
  const s = await settle(p, 180000); const load = await p.evaluate(() => window.__player.load_ms);
  out(s.ready, "B1 X loads the garden model from the study origin and gives a ready signal", `ready=${s.ready} error=${s.error} load_ms=${load}`);
  await sleep(1500); const f0 = await shot(p, "B2_x_start"); await sleep(1000); const f1 = await shot(p, "B2_x_start_again");
  const floor = pic("diff", f0, f1).mean_abs_diff;
  await p.mouse.move(800, 450); await p.mouse.down(); await p.mouse.move(800 + 260, 450 + 40, { steps: 15 }); await p.mouse.up(); await sleep(1200);
  const f2 = await shot(p, "B3_x_after_drag"); const d = pic("diff", f0, f2).mean_abs_diff;
  out(d > 5 * floor + 1, "B3 X own navigation (mouse drag) moves the view", `still-camera noise floor=${floor.toFixed(3)} after drag=${d.toFixed(3)} (mean abs diff, 0..255)`);
  await p.keyboard.down("KeyW"); await sleep(1500); await p.keyboard.up("KeyW"); await sleep(800);
  const f3 = await shot(p, "B3_x_after_W"); const d2 = pic("diff", f2, f3).mean_abs_diff;
  console.log(`INFO C3 X keyboard W 1.5 s: diff=${d2.toFixed(3)} vs floor ${floor.toFixed(3)} -> ${d2 > 5 * floor + 1 ? "moved" : "did not visibly move (mode may be orbit)"}`);
  await p.close();
});
const exploreProbe = async (place, mode, extra = "") => {
  const p = await newPage(); await ctx.route("**/api/explore_info/*", (r) => r.fulfill({ json: { player: `/players/fake.html?mode=${mode}${extra}` } }));
  await p.goto(`${B}/explore/${place}?seconds=5`); return p;
};
await run("C1", async () => {
  const logf = `${DEMO}/answers.session.jsonl`; const lines = () => readFileSync(logf, "utf8").split("\n").filter((x) => x.includes("explore_"));
  const before = lines().length;
  let p = await exploreProbe(placeOf("P"), "ready", "&ms=2500");
  await sleep(800); const early = await p.evaluate(() => document.body.dataset.state + "|" + document.getElementById("count").textContent);
  await p.waitForFunction(() => document.body.dataset.state === "running", null, { timeout: 8000 }); const t1 = await p.evaluate(() => document.getElementById("count").textContent);
  await p.waitForFunction(() => document.body.dataset.state === "done", null, { timeout: 10000 });
  out(/\|Loading/.test(early) && /^0:0[1-5]$/.test(t1), "C1 ready branch: clock starts only when the player says ready, ends after 5 s", `before ready="${early}" first count="${t1}" end=done`);
  await p.close(); await ctx.unroute("**/api/explore_info/*");
  const t0 = Date.now(); p = await exploreProbe(placeOf("V"), "error");
  await p.waitForFunction(() => document.body.dataset.state === "problem", null, { timeout: 5000 });
  const txt = await p.evaluate(() => document.getElementById("problem").innerText); await p.close(); await ctx.unroute("**/api/explore_info/*");
  out(/Technical problem/.test(txt), "C1 error branch: technical-problem screen", `after ${((Date.now() - t0) / 1000).toFixed(1)} s: "${txt}"`);
  const t2 = Date.now(); p = await exploreProbe(placeOf("X"), "silent");
  await p.waitForFunction(() => document.body.dataset.state === "problem", null, { timeout: 40000 }); await p.close(); await ctx.unroute("**/api/explore_info/*");
  const dt = (Date.now() - t2) / 1000;
  out(dt > 29 && dt < 33, "C1 silent branch: no ready within 30 s -> technical problem", `after ${dt.toFixed(1)} s`);
  const mine = lines().slice(before); console.log("C1 session-log lines:\n  " + mine.join("\n  "));
  const st = await (await fetch(B + "/api/state")).json();
  out(mine.filter((x) => x.includes("explore_problem")).length === 2 && st.phase === "explore", "C1 two problem lines (place, arm, reason) logged and the due place is still unseen", `phase=${st.phase} answers=${st.done ? "done" : "none yet"}`);
});
await run("C3", async () => {
  let a = "closed"; try { a = (await fetch("http://127.0.0.1:5391/")).status; } catch {}
  if (a === "closed") console.log("OPEN C3 arm A embed not checked: nothing answers on 127.0.0.1:5391 (the viewer is another executor's; not started here). Run later: dev-server.sh start afterframe, then  node tools/shot_players.mjs C5  with the A line of the manifest");
  else console.log("INFO C3 port 5391 answers", a);
});
await run("C4", async () => {
  const p = await newPage(1100, 1900);
  await p.goto(`${B}/preflight`); await sleep(1500);
  await p.click("#run6"); await p.waitForFunction(() => /dropped of/.test(document.getElementById("r6").textContent), null, { timeout: 90000 });
  await p.click("#fyes");
  await p.waitForFunction(() => { const w = document.getElementById("fp").contentWindow; return w.__player && (w.__player.ready || w.__player.error); }, null, { timeout: 15000 });
  const fpOk = await p.evaluate(() => document.getElementById("fp").contentWindow.__player.ready);
  await p.locator("#fp").click({ position: { x: 300, y: 150 } });
  for (let i = 0; i < 6; i++) await p.keyboard.press("ArrowRight");
  await sleep(500);
  const yaw = await p.evaluate(() => document.getElementById("fp").contentWindow.__player.view().yaw);
  await p.click("#cred"); await p.click("#lock"); await sleep(3500); await p.click("#save"); await sleep(800);
  await shot(p, "C4_preflight");
  const lines = readFileSync(`${DEMO}/preflight.jsonl`, "utf8").trim().split("\n"); const row = JSON.parse(lines[lines.length - 1]);
  out(lines.length === 1 && row.f_right_way === true && row.red_on_right === true && Math.abs(yaw - 90) < 1 && fpOk, "C4 pre-flight writes one line (the dropped-frame percentage is the owner's to judge on his machine; this machine says " + row.dropped_pct + "%)", JSON.stringify(row) + ` yaw_after_keys=${yaw.toFixed(1)}`);
  await p.close();
});
await run("C5", async () => {
  for (const arm of ["V", "P", "X", "A"]) {
    const place = placeOf(arm);
    if (arm === "A") { let up = false; try { up = (await fetch("http://127.0.0.1:5391/")).ok; } catch {} if (!up) { console.log("OPEN C5 arm A: 5391 not answering, no picture"); continue; } }
    const p = await newPage(1280, 720); await p.goto(`${B}/explore/${place}?seconds=6`);
    try { await p.waitForFunction(() => document.body.dataset.state === "running", null, { timeout: 60000 }); } catch { console.log(`C5 ${arm}: never reached running; state=${await p.evaluate(() => document.body.dataset.state)}`); }
    await sleep(arm === "X" ? 2500 : 1200); await shot(p, `C5_explore_${arm}_${place}`); console.log(`C5 ${arm} place=${place} picture saved, state=${await p.evaluate(() => document.body.dataset.state)}`); await p.close();
  }
});
await run("PREP", async () => {     // step 55b: one picture per arm of a prepared place, 20 s after ready. Env: PREP_BASE (a --demo study server), PREP_PRIVATE (its private folder), PREP_SHOTS (output folder).
  const base = process.env.PREP_BASE, priv = process.env.PREP_PRIVATE, dir = process.env.PREP_SHOTS; mkdirSync(dir, { recursive: true });
  const des = JSON.parse(readFileSync(`${priv}/design.json`, "utf8"));
  for (const arm of ["V", "X", "A"]) {
    const place = des.find((d) => d.arm === arm).place;
    const p = await newPage(1280, 720); const t0 = Date.now(); await p.goto(`${base}/explore/${place}?seconds=60`);
    let ready = "never";
    if (arm !== "A") { try { await p.waitForFunction(() => document.body.dataset.state === "running", null, { timeout: 60000 }); ready = ((Date.now() - t0) / 1000).toFixed(1) + " s"; } catch {} }
    else await sleep(2000);
    const from = arm === "A" ? t0 : Date.now(); await sleep(Math.max(0, 20000 - (Date.now() - from)));
    const st = await p.evaluate(() => ({ state: document.body.dataset.state, count: document.getElementById("count")?.textContent, shown: getComputedStyle(document.getElementById("count")).display }));
    const f = `${dir}/${arm}.png`; await p.screenshot({ path: f });
    console.log(`PREP ${arm} place=${place} ready_after=${ready} state_at_shot=${st.state} countdown_text="${st.count}" countdown_display=${st.shown} file=${f}`);
    await p.close();
  }
});
console.log(`REQUESTS total=${nreq} outside=${outside.size}${outside.size ? " " + [...outside].slice(0, 5).join(" ") : ""}`);
await browser.close();
try { process.kill(srv.pid); } catch {}
