// Shared by the V and P players: query contract, the one control bar, the ready / error messages.
// Contract: /players/{v,p}.html?src=URL&t0=S&t1=S. Posts {type:"ready"} to the parent once the first frame at t0 is
// decoded and drawn, or {type:"error", reason} if it cannot play. No outside request: everything is same-origin.
export const READY_TIMEOUT_MS = 8000;

export function params() {
  const q = new URLSearchParams(location.search);
  const num = (k, d) => { const v = q.get(k); return v === null || v === "" ? d : Number(v); };
  return { src: q.get("src"), t0: num("t0", 0), t1: num("t1", null) };
}

// The participant's "technical problem" key (PREREG section 16): the player has focus, so the page above never sees it.
// Forward that one combination; the explore page decides whether it counts. Nothing else is forwarded.
addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey && e.code === "KeyP" && window.parent !== window) {
    e.preventDefault(); window.parent.postMessage({ type: "stop_key" }, location.origin);
  }
});

export function post(msg) {
  window.__player.messages.push(msg);
  if (window.parent !== window) window.parent.postMessage(msg, location.origin);
}

export function makeVideo() {
  const v = document.createElement("video");
  v.muted = true; v.defaultMuted = true; v.loop = false; v.playsInline = true; v.preload = "auto";
  v.controls = false; v.disablePictureInPicture = true;
  v.setAttribute("muted", ""); v.setAttribute("playsinline", "");
  return v;
}

// Starts the clip at t0 (paused on its first frame), wires end-at-t1 and the control bar, and calls
// onFirstFrame(draw) -> it must draw one frame and return; then "ready" is posted. Any failure posts "error" once.
export function boot(video, kind, onFirstFrame) {
  const P = params();
  const api = window.__player = {
    kind, ready: false, error: null, messages: [], video, t0: P.t0, t1: P.t1,
    quality: () => { const q = video.getVideoPlaybackQuality(); return { total: q.totalVideoFrames, dropped: q.droppedVideoFrames }; },
    seek: (t) => new Promise((res) => { video.addEventListener("seeked", () => res(video.currentTime), { once: true }); video.currentTime = t; }),
    play: () => video.play(), pause: () => video.pause(),
    time: () => video.currentTime,
  };
  const fail = (reason) => {
    if (api.ready || api.error) return;
    api.error = reason; post({ type: "error", reason });
  };
  api.fail = fail;
  if (!P.src) { fail("no src in the URL"); return api; }
  const timer = setTimeout(() => fail(`no first frame within ${READY_TIMEOUT_MS / 1000} s`), READY_TIMEOUT_MS);
  video.addEventListener("error", () => { const e = video.error; fail(`video error ${e ? e.code : "?"}: ${e && e.message ? e.message : "cannot play this clip"}`); });
  video.addEventListener("loadedmetadata", () => {
    if (P.t1 === null || !(P.t1 <= video.duration)) P.t1 = video.duration;
    api.t1 = P.t1;
    range.min = P.t0; range.max = P.t1; range.step = "any";
    video.currentTime = P.t0;
  });
  video.addEventListener("seeked", function first() {
    video.removeEventListener("seeked", first);
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (api.error) return;
      try { onFirstFrame(); } catch (e) { return fail("draw failed: " + e.message); }
      clearTimeout(timer);
      api.ready = true; post({ type: "ready" });
    }));
  });
  video.addEventListener("timeupdate", () => {
    if (video.currentTime >= P.t1 - 0.001) { video.pause(); }
    if (!dragging) range.value = video.currentTime;
    clock.textContent = fmt(video.currentTime - P.t0) + " / " + fmt(P.t1 - P.t0);
  });
  video.addEventListener("ended", () => video.pause());
  video.addEventListener("play", () => { if (video.currentTime >= P.t1 - 0.05) video.currentTime = P.t0; btn.textContent = "Pause"; });
  video.addEventListener("pause", () => { btn.textContent = "Play"; });

  const bar = document.createElement("div"); bar.id = "bar";
  const btn = document.createElement("button"); btn.textContent = "Play"; btn.id = "playbtn";
  const range = document.createElement("input"); range.type = "range"; range.id = "scrub"; range.value = P.t0;
  const clock = document.createElement("span"); clock.id = "clock"; clock.textContent = "0:00 / 0:00";
  bar.append(btn, range, clock); document.body.append(bar);
  let dragging = false;
  const fmt = (s) => { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
  btn.addEventListener("click", () => (video.paused ? video.play() : video.pause()));
  range.addEventListener("pointerdown", () => { dragging = true; });
  range.addEventListener("input", () => { video.currentTime = Number(range.value); });
  range.addEventListener("change", () => { dragging = false; });
  window.addEventListener("keydown", (e) => { if (e.code === "Space") { e.preventDefault(); btn.click(); } });
  video.src = P.src;
  video.load();
  return api;
}
