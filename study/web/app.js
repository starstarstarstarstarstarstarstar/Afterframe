// Plain ES module, no build step. The server decides everything (order, arm, what is next); this page only draws
// one screen at a time, measures the response time, and sends the answer. Nothing here knows a right answer.

const $ = (s, r = document) => r.querySelector(s);
const screen = $("#screen");
const bar = $("#bar");
const FAST = new URLSearchParams(location.search).get("fast") === "1";
let exploredPlace = null;
let confDone = null;

import { screenToSignedDegrees, canvasToMap } from "/convert.js";

async function api(path, opts) {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({}));
  return { status: r.status, body };
}

function setScreen(name, html) {
  screen.dataset.screen = name;
  screen.dataset.ready = "0";
  delete screen.dataset.qid;
  screen.innerHTML = html;
}

function imagesReady(root) {
  return Promise.all([...root.querySelectorAll("img")].map((i) => (i.complete && i.naturalWidth > 0 ? 1 :
    new Promise((res, rej) => { i.onload = res; i.onerror = () => rej(new Error("photo failed to load")); }))));
}

function onKeys(handler) {
  const f = (e) => { if (handler(e)) e.preventDefault(); };
  document.addEventListener("keydown", f);
  return () => document.removeEventListener("keydown", f);
}

function header(st) {
  bar.textContent = `Sitting ${st.sitting} of ${st.sitting_total} · place ${st.place_index} of ${st.place_total}`;
}

// ---- confidence: 1..5, after the answer is committed ----------------------------------------------------------
function askConfidence() {
  return new Promise((resolve) => {
    const box = document.createElement("div");
    box.className = "conf"; box.id = "conf";
    box.innerHTML = `<p>How sure are you?</p>` + [1, 2, 3, 4, 5].map((n) => `<button data-c="${n}">${n}</button>`).join("") +
      `<div class="keys">1 = guessing, 5 = certain. Keys 1 to 5 work.</div>`;
    screen.appendChild(box);
    const off = onKeys((e) => { if (/^[1-5]$/.test(e.key)) { done(+e.key); return true; } return false; });
    const done = (n) => { off(); resolve(n); };
    box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => done(+b.dataset.c)));
    box.querySelector("button").focus();
  });
}

// ---- screens ----------------------------------------------------------------------------------------------------
async function sittingBreak(st) {
  bar.textContent = `Sitting ${st.sitting} of ${st.sitting_total}`;
  setScreen("break", `<h2>Sitting ${st.sitting} of ${st.sitting_total}</h2><p>Take a break first if you want one.</p><button id="go">Start sitting ${st.sitting}</button>`);
  await new Promise((res) => {
    $("#go").addEventListener("click", res);
    $("#go").focus();
  });
}

// The one instruction page, shown once per page load before the first place of the series. It names the one key for a
// technical problem (PREREG section 16); the explore screen never does.
let instructed = false;
async function instructions(st) {
  instructed = true;
  bar.textContent = "Before you start";
  setScreen("instructions", `<h2>How this goes</h2>
    <p>You will see several places, one after another. For each place you explore it on screen for ${Math.round(st.explore_seconds / 60 * 10) / 10} minutes, then you answer some questions about it.</p>
    <p>If the picture breaks or something does not work while you are exploring, press <b>Ctrl + Shift + P</b>. The place stops, nothing is recorded for it, and it is shown to you again later.</p>
    <button id="begin">Start</button>`);
  screen.dataset.ready = "1";
  await new Promise((res) => { $("#begin").addEventListener("click", res); $("#begin").focus(); });
}

async function explore(st) {
  header(st);
  // The page /explore/<place> holds the arm's player full-window and the countdown; it tells this app when the
  // time is up, or that the player failed (then the app stops here and the place is not marked seen).
  setScreen("explore", `<iframe id="explore-frame" src="/explore/${encodeURIComponent(st.place)}?seconds=${st.explore_seconds}" title="place" allow="fullscreen; autoplay"></iframe>`);
  document.body.classList.add("exploring");
  screen.dataset.ready = "1";
  // The participant's key while the page above has focus (inside the player it is forwarded by the player itself).
  const keyFwd = (e) => { if (e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey && e.code === "KeyP") {
    e.preventDefault(); $("#explore-frame")?.contentWindow.postMessage({ type: "stop_key" }, location.origin); } };
  addEventListener("keydown", keyFwd);
  const msg = await new Promise((res) => {
    const f = (e) => {
      const fr = $("#explore-frame");
      if (e.origin !== location.origin || !fr || e.source !== fr.contentWindow || !e.data) return;
      if (e.data.type === "explore_done" || e.data.type === "explore_problem") { removeEventListener("message", f); res(e.data); }
    };
    addEventListener("message", f);
  });
  removeEventListener("keydown", keyFwd);
  if (msg.type === "explore_problem") {
    // The place stopped: no answer was recorded and the series does not move. Reopening the page offers this same place
    // again with the same player; nothing on this screen can change that.
    $("#explore-frame")?.remove();
    document.body.classList.remove("exploring");
    bar.textContent = "Stopped";
    setScreen("explore-problem", `<h2>Technical problem</h2><p>Stop here and tell the experimenter.</p><p>Nothing was recorded for this place. It will be shown to you again later.</p>`);
    screen.dataset.ready = "1";
    await new Promise(() => {});
  }
  $("#explore-frame").remove();                    // removed from the page, not hidden
  document.body.classList.remove("exploring");
  exploredPlace = st.place;
  setScreen("explore-end", `<h2>Time is up</h2><p>Questions next.</p>`);
  await new Promise((r) => setTimeout(r, 800));
}

function photo(id, cap, extra = "") {
  return `<figure><figcaption>${cap}</figcaption><img ${extra} src="/photo/${id}" alt=""></figure>`;
}

async function pointing(q) {
  setScreen("pointing", `<p class="prompt">${q.prompt}</p>
    <div class="row">${photo(q.shown[0], "A: you stand here, facing the way this photo looks")}
    ${photo(q.shown[1], "B: point to where this was taken")}
    <div><svg id="dial" viewBox="0 0 300 300" tabindex="0" aria-label="direction dial">
      <circle cx="150" cy="150" r="120" fill="#0e1014" stroke="#3a3f4a" stroke-width="2"/>
      <line x1="150" y1="22" x2="150" y2="44" stroke="#ffd34d" stroke-width="4"/>
      <text x="150" y="16" fill="#ffd34d" font-size="14" text-anchor="middle">ahead</text>
      <circle cx="150" cy="150" r="4" fill="#e8e8ea"/>
      <g id="arrow" visibility="hidden"><line x1="150" y1="150" x2="150" y2="46" stroke="#e8e8ea" stroke-width="4"/>
        <polygon points="150,34 140,54 160,54" fill="#e8e8ea"/></g></svg>
      <div id="deg" class="keys"> </div></div></div>
    <button id="ok" disabled>Confirm</button>
    <div class="keys">Drag on the dial, or use the left and right arrow keys (shift = bigger steps), then Enter.</div>`);
  await imagesReady(screen);
  const dial = $("#dial"), arrow = $("#arrow"), deg = $("#deg"), ok = $("#ok");
  let angle = null, drag = false;
  const show = () => { arrow.setAttribute("transform", `rotate(${angle} 150 150)`); arrow.setAttribute("visibility", "visible");
    deg.textContent = `${angle.toFixed(0)} degrees from ahead (+ = right)`; ok.disabled = false; };
  const fromEvent = (e) => { const r = dial.getBoundingClientRect(); return screenToSignedDegrees(e.clientX - (r.left + r.width / 2), e.clientY - (r.top + r.height / 2)); };
  dial.addEventListener("pointerdown", (e) => { drag = true; dial.setPointerCapture(e.pointerId); angle = fromEvent(e); show(); });
  dial.addEventListener("pointermove", (e) => { if (drag) { angle = fromEvent(e); show(); } });
  dial.addEventListener("pointerup", () => { drag = false; });
  dial.focus();
  screen.dataset.qid = q.id;
  screen.dataset.ready = "1";
  const t0 = performance.now();
  let stop;
  const committed = new Promise((res) => {
    const commit = () => { if (angle !== null) res({ answer: angle, ms: performance.now() - t0 }); };
    ok.addEventListener("click", commit);
    stop = onKeys((e) => {
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        const step = (e.shiftKey ? 10 : 1) * (e.key === "ArrowRight" ? 1 : -1);
        let a = (angle ?? 0) + step; if (a > 180) a -= 360; if (a <= -180) a += 360;
        angle = a; show(); return true;
      }
      if (e.key === "Enter" && angle !== null) { commit(); return true; }
      return false;
    });
  });
  const r = await committed; stop();
  return r;
}

async function mapScreen(q) {
  const size = 480;
  setScreen("map", `<p class="prompt">${q.prompt}</p>
    <div id="stage"><div id="mapcanvas" tabindex="-1" aria-label="blank map"></div><div id="tray"></div>
    ${q.shown.map((id, i) => `<div class="chip" data-i="${i}" tabindex="0"><img src="/photo/${id}" alt="photo ${i + 1}"></div>`).join("")}</div>
    <button id="ok" disabled>Confirm</button>
    <div class="keys">Drag every photo onto the square, as if looking down on the place from above. Turning the whole layout is fine.
    Keyboard: Tab to a photo, Enter puts it on the square, arrow keys move it (shift = bigger), Delete takes it off.</div>`);
  await imagesReady(screen);
  const stage = $("#stage"), cv = $("#mapcanvas"), tray = $("#tray"), ok = $("#ok");
  const chips = [...screen.querySelectorAll(".chip")];
  const rel = (r) => { const s = stage.getBoundingClientRect(); return { x: r.left - s.left, y: r.top - s.top }; };
  const cvPos = rel(cv.getBoundingClientRect()), trPos = rel(tray.getBoundingClientRect());
  const pos = chips.map(() => null);                // centre in stage px, or null = still in the tray
  const slot = (i) => [trPos.x + 70 + (i % 2) * 120, trPos.y + 52 + Math.floor(i / 2) * 90];
  const place = (i) => { const c = pos[i] ?? slot(i); chips[i].style.left = c[0] - 56 + "px"; chips[i].style.top = c[1] - 38 + "px"; };
  const inside = (c) => c[0] >= cvPos.x && c[0] <= cvPos.x + size && c[1] >= cvPos.y && c[1] <= cvPos.y + size;
  const clamp = (c) => [Math.min(cvPos.x + size, Math.max(cvPos.x, c[0])), Math.min(cvPos.y + size, Math.max(cvPos.y, c[1]))];
  const refresh = () => { chips.forEach((_, i) => place(i)); ok.disabled = pos.some((p) => p === null); };
  chips.forEach((ch, i) => {
    let off = null;
    ch.addEventListener("pointerdown", (e) => { ch.setPointerCapture(e.pointerId); const s = stage.getBoundingClientRect();
      const c = pos[i] ?? slot(i); off = [e.clientX - s.left - c[0], e.clientY - s.top - c[1]]; ch.style.zIndex = 10; delete ch.dataset.c; });
    ch.addEventListener("pointermove", (e) => { if (!off) return; const s = stage.getBoundingClientRect();
      const c = [e.clientX - s.left - off[0], e.clientY - s.top - off[1]]; ch.style.left = c[0] - 56 + "px"; ch.style.top = c[1] - 38 + "px"; ch.dataset.c = c.join(","); });
    ch.addEventListener("pointerup", () => { if (!off) return; off = null;
      if (ch.dataset.c) { const c = ch.dataset.c.split(",").map(Number); pos[i] = inside(c) ? clamp(c) : null; }
      refresh(); });
    ch.addEventListener("keydown", (e) => {
      const st = e.shiftKey ? 32 : 8;
      if (e.key === "Enter") { pos[i] = pos[i] ?? [cvPos.x + size / 2, cvPos.y + size / 2]; }
      else if (e.key === "Delete") { pos[i] = null; }
      else if (pos[i] && e.key.startsWith("Arrow")) {
        const d = { ArrowLeft: [-st, 0], ArrowRight: [st, 0], ArrowUp: [0, -st], ArrowDown: [0, st] }[e.key];
        pos[i] = clamp([pos[i][0] + d[0], pos[i][1] + d[1]]);
      } else return;
      e.preventDefault(); e.stopPropagation(); refresh();
    });
  });
  refresh();
  screen.dataset.qid = q.id;
  screen.dataset.ready = "1";
  const t0 = performance.now();
  await new Promise((res) => ok.addEventListener("click", res));
  const ms = performance.now() - t0;
  // Answer: [x, y] per photo in the shown order, x right, y UP, both 0..1 over the square.
  const answer = pos.map((c) => canvasToMap(c[0] - cvPos.x, c[1] - cvPos.y, size));
  return { answer, ms };
}

async function distance(q) {
  setScreen("distance", `<p class="prompt">${q.prompt}</p>
    <div class="row">${photo(q.shown[0], "Reference")}${photo(q.shown[1], "Photo 1")}${photo(q.shown[2], "Photo 2")}</div>
    <div class="row"><button data-pick="${q.shown[1]}" id="p1">Photo 1 was taken farther away</button>
    <button data-pick="${q.shown[2]}" id="p2">Photo 2 was taken farther away</button></div>
    <div class="keys">Click, or press 1 or 2.</div>`);
  await imagesReady(screen);
  screen.dataset.qid = q.id; screen.dataset.ready = "1";
  const t0 = performance.now();
  return new Promise((res) => {
    let stop;
    const pick = (id) => { stop(); res({ answer: id, ms: performance.now() - t0 }); };
    screen.querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => pick(b.dataset.pick)));
    stop = onKeys((e) => { if (e.key === "1") { pick(q.shown[1]); return true; } if (e.key === "2") { pick(q.shown[2]); return true; } return false; });
  });
}

async function recognition(q) {
  setScreen("recognition", `<p class="prompt">${q.prompt}</p>
    <div class="row">${photo(q.shown[0], "Photo")}</div>
    <div class="row"><button data-a="yes">Yes (Y)</button><button data-a="no">No (N)</button><button data-a="cannot tell">Cannot tell (C)</button></div>`);
  await imagesReady(screen);
  screen.dataset.qid = q.id; screen.dataset.ready = "1";
  const t0 = performance.now();
  return new Promise((res) => {
    let stop;
    const pick = (a) => { stop(); res({ answer: a, ms: performance.now() - t0 }); };
    screen.querySelectorAll("[data-a]").forEach((b) => b.addEventListener("click", () => pick(b.dataset.a)));
    stop = onKeys((e) => { const m = { y: "yes", n: "no", c: "cannot tell" }[e.key.toLowerCase()]; if (m) { pick(m); return true; } return false; });
  });
}

const SCREENS = { pointing, map: mapScreen, distance, recognition };

async function askOne(st) {
  const { status, body } = await api("/api/question");
  if (status !== 200) throw new Error(body.error || "no question");
  const q = body.question;
  const r = await SCREENS[q.kind](q);
  const confidence = await askConfidence();
  const res = await api("/api/answer", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question_id: q.id, answer: r.answer, confidence, response_ms: Math.round(r.ms) }) });
  if (res.status === 409) return;                    // already stored; the next state tells what comes next
  if (res.status !== 200) throw new Error(res.body.error || "the answer was refused");
}

// ---- items (step 46): seen before, three opinion statements, the final ranking. Wording comes from the server only. ----
const postItem = (payload) => api("/api/item", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });

async function lockedScreen(st) {
  bar.textContent = `Sitting ${st.sitting} of ${st.sitting_total}`;
  setScreen("locked", `<h2>Not today</h2><p id="lockmsg"></p><button id="again">Check again</button>`);
  $("#lockmsg").textContent = st.message;
  screen.dataset.ready = "1";
  await new Promise((res) => $("#again").addEventListener("click", res));
}

async function itemScreen(st) {
  const { status, body } = await api("/api/item");
  if (status !== 200) throw new Error(body.error || "no item");
  const it = body.item;
  if (st.place_index) header(st); else bar.textContent = `Sitting ${st.sitting} of ${st.sitting_total}`;
  let payload;
  if (it.kind === "seen_before") {
    setScreen("seen-before", `<h2 id="itemprompt"></h2><button data-a="yes">Yes</button> <button data-a="no">No</button>`);
    $("#itemprompt").textContent = it.prompt;
    screen.dataset.ready = "1";
    const a = await new Promise((res) => screen.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => res(b.dataset.a))));
    payload = { id: it.id, answer: a };
  } else if (it.kind === "opinion") {
    setScreen("opinion", `<p class="keys">Statement ${it.index} of ${it.total}</p><h2 id="itemprompt"></h2><div class="scale"></div><div class="keys" id="anch"></div>`);
    $("#itemprompt").textContent = it.prompt;
    $("#anch").textContent = `${it.anchors[0]}, ${it.anchors[1]}. Keys 1 to 7 work.`;
    const box = $(".scale");
    for (let n = it.scale[0]; n <= it.scale[1]; n++) box.insertAdjacentHTML("beforeend", `<button data-v="${n}">${n}</button> `);
    screen.dataset.ready = "1";
    const v = await new Promise((res) => {
      const off = onKeys((e) => { if (/^[1-7]$/.test(e.key)) { off(); res(+e.key); return true; } return false; });
      box.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { off(); res(+b.dataset.v); }));
    });
    payload = { id: it.id, value: v };
  } else {
    setScreen("ranking", `<h2 id="itemprompt"></h2><p class="keys">Click the arms in order, best first.</p><ol id="picked"></ol><div id="opts"></div>`);
    $("#itemprompt").textContent = it.prompt;
    const order = [];
    await new Promise((res) => {
      const opts = $("#opts");
      it.arms.forEach((x) => {
        const b = document.createElement("button"); b.textContent = x.label; b.dataset.arm = x.arm; opts.append(b, " ");
        b.addEventListener("click", () => {
          b.disabled = true; order.push(x.arm);
          const li = document.createElement("li"); li.textContent = x.label; $("#picked").appendChild(li);
          if (order.length === it.arms.length) res();
        });
      });
      screen.dataset.ready = "1";
    });
    payload = { id: it.id, order };
  }
  const r = await postItem(payload);
  if (r.status !== 200 && r.status !== 409) throw new Error(r.body.error || "the answer was refused");
}

async function run() {
  for (;;) {
    const sr = await api("/api/state" + (FAST ? "?fast=1" : ""));
    if (sr.status !== 200) { setScreen("error", `<p class="err">${sr.body.error || "server error"}</p>`); return; }
    const st = sr.body;
    if (st.done) { bar.textContent = ""; setScreen("done", `<h2>All done</h2><p>Thank you. Nothing more to do.</p>`); screen.dataset.ready = "1"; return; }
    if (st.locked) { await lockedScreen(st); continue; }
    if (["seen", "opinion", "ranking"].includes(st.phase)) {
      try { await itemScreen(st); }
      catch (e) { setScreen("error", `<p class="err">${e.message}</p><button id="retry">Try again</button>`); await new Promise((r) => $("#retry").addEventListener("click", r)); }
      continue;
    }
    if (st.sitting_break) await sittingBreak(st);
    if (st.phase === "explore" && st.place_index === 1 && !instructed) await instructions(st);
    if (st.phase === "explore" && exploredPlace !== st.place) await explore(st);
    header(st);
    try { await askOne(st); }
    catch (e) { setScreen("error", `<p class="err">${e.message}</p><button id="retry">Try again</button>`); await new Promise((r) => $("#retry").addEventListener("click", r)); }
  }
}

// ---- method-blind block (?blind=1): real photo, two renders, which is closer? ---------------------------------------
async function runBlind() {
  for (;;) {
    const { status, body } = await api("/api/blind/question");
    if (status === 404) { bar.textContent = ""; setScreen("done", `<h2>All done</h2><p>Thank you.</p>`); screen.dataset.ready = "1"; return; }
    bar.textContent = `Comparison ${body.index} of ${body.total}`;
    setScreen("blind", `<p class="prompt">${body.prompt}</p>
      <div class="row">${photo(body.shown[0], "Real photo")}</div>
      <div class="row">${photo(body.shown[1], "Left")}${photo(body.shown[2], "Right")}</div>
      <div class="row"><button id="bl">Left is closer (L)</button><button id="br">Right is closer (R)</button></div>`);
    await imagesReady(screen);
    screen.dataset.qid = body.trial_id; screen.dataset.ready = "1";
    const t0 = performance.now();
    const choice = await new Promise((res) => {
      let stop;
      const pick = (c) => { stop(); res(c); };
      $("#bl").addEventListener("click", () => pick("left")); $("#br").addEventListener("click", () => pick("right"));
      stop = onKeys((e) => { const m = { l: "left", r: "right", ArrowLeft: "left", ArrowRight: "right" }[e.key.length === 1 ? e.key.toLowerCase() : e.key]; if (m) { pick(m); return true; } return false; });
    });
    await api("/api/blind/answer", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ trial_id: body.trial_id, choice, response_ms: Math.round(performance.now() - t0) }) });
  }
}

if (typeof document !== "undefined" && screen) (new URLSearchParams(location.search).get("blind") === "1" ? runBlind() : run());
