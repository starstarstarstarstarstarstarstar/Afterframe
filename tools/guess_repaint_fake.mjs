// Stand-in for the repaint service of DESIGN_P section 1 (run pq-20261114-guess), for the viewer checks only. No model, no GPU,
// writes no file (a pidfile only when asked).
//
//   node tools/guess_repaint_fake.mjs [--port 5392] [--host 127.0.0.1] [--mode echo|invert|file|quad] [--file PNG] [--delay-ms 0]
//                                     [--pidfile FILE]
//
// HTTP contract as section 1: GET /health -> JSON; POST /repaint (PNG or JPEG body) -> 200 image/png with X-Repaint-Ms,
// X-Repaint-Work-Size, X-Repaint-Model, X-Repaint-Label; 400 not a picture, 403 origin not allowed, 404 other paths, 413 body over
// 16 MiB, 503 while "loading"; OPTIONS answers the preflight. A non-loopback --host is refused (exit 2).
// Origin rule: a request WITH an Origin header is served only when the origin's host is localhost, 127.0.0.1 or [::1] (any port);
// the answer echoes that origin (never *), sets Vary: Origin and exposes the X-Repaint-* headers. Without Origin it is served.
// Modes: echo = the posted bytes back unchanged; invert = 255 - x per channel (8-bit RGB / RGBA PNG in, RGB PNG out);
// file = the PNG named by --file; quad = a fixed 1024 x 576 picture of four quarters (top-left red, top-right green, bottom-left
// blue, bottom-right yellow: the orientation check). --delay-ms holds every answer that long (a slow model).
// Fake-only endpoints for the checks: GET /_fake/stats (counts, the last posted picture's size and type),
// GET /_fake/set?mode=&delay_ms=&file=&loading=0|1&health_fake=mode|bool&work_long=N (change at run time; work_long = /health's work_long_side), GET /_fake/reset (zero the counts),
// GET /_fake/last (the last posted body, byte for byte). health_fake: /health's "fake" is the mode string (mode, the default) or
// the boolean true (bool: as package S's server answers in its --fake mode).
// One repaint at a time, as in the real service.
import http from "node:http";
import fs from "node:fs";
import zlib from "node:zlib";
import crypto from "node:crypto";
import { pathToFileURL } from "node:url";

// Imported (for its PNG helpers) it starts nothing; only `node tools/guess_repaint_fake.mjs ...` serves.
const isMain = !!process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href;
const arg = (k, d) => { const i = process.argv.indexOf(k); return isMain && i > 0 ? process.argv[i + 1] : d; };
const HOST = arg("--host", "127.0.0.1"), PORT = Number(arg("--port", "5392"));
if (isMain && !["127.0.0.1", "localhost", "::1"].includes(HOST)) { console.error(`refused: --host ${HOST} is not loopback`); process.exit(2); }
const cfg = { mode: arg("--mode", "echo"), file: arg("--file", null), delayMs: Number(arg("--delay-ms", "0")), loading: false, healthFake: "mode", workLong: 1024 };
if (isMain && !["echo", "invert", "file", "quad"].includes(cfg.mode)) { console.error("--mode echo|invert|file|quad"); process.exit(2); }
const MAX_BODY = 16 * 1024 * 1024;
const LABEL = "plausible, unverified", MODEL = "FAKE (no model)";
const zero = () => ({ health: 0, repaint: 0, options: 0, forbidden: 0, notFound: 0, tooLarge: 0, badPicture: 0, aborted: 0, answered: 0, busyMax: 0, lastPost: null });
let stats = zero(), busy = 0, lastBody = null;

// ---- minimal PNG codec (8-bit, non-interlaced; enough for what a browser canvas writes) ----
const CRC = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
const crc32 = (b) => { let c = -1; for (const x of b) c = CRC[(c ^ x) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
const chunk = (type, data) => { const t = Buffer.from(type, "latin1"), l = Buffer.alloc(4), c = Buffer.alloc(4);
  l.writeUInt32BE(data.length); c.writeUInt32BE(crc32(Buffer.concat([t, data]))); return Buffer.concat([l, t, data, c]); };
export function encodePng(w, h, rgb) {   // rgb: w*h*3 bytes, rows top-down
  const raw = Buffer.alloc((w * 3 + 1) * h);
  for (let y = 0; y < h; y++) { raw[y * (w * 3 + 1)] = 0; rgb.copy ? rgb.copy(raw, y * (w * 3 + 1) + 1, y * w * 3, (y + 1) * w * 3) : raw.set(rgb.subarray(y * w * 3, (y + 1) * w * 3), y * (w * 3 + 1) + 1); }
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(w, 0); ihdr.writeUInt32BE(h, 4); ihdr[8] = 8; ihdr[9] = 2; ihdr[10] = 0; ihdr[11] = 0; ihdr[12] = 0;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", zlib.deflateSync(raw, { level: 1 })), chunk("IEND", Buffer.alloc(0))]);
}
export function pngHeader(b) {
  if (b.length < 33 || b.readUInt32BE(0) !== 0x89504e47 || b.toString("latin1", 12, 16) !== "IHDR") return null;
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), bitDepth: b[24], colourType: b[25], interlace: b[28] };
}
export function decodePng(b) {           // -> { w, h, ch, px } with px rows top-down, ch channels; throws on what it cannot read
  const hd = pngHeader(b); if (!hd) throw new Error("not a PNG");
  const ch = { 0: 1, 2: 3, 4: 2, 6: 4 }[hd.colourType];
  if (hd.bitDepth !== 8 || !ch || hd.interlace) throw new Error(`PNG bit depth ${hd.bitDepth} colour type ${hd.colourType} interlace ${hd.interlace} not supported`);
  const idat = []; for (let o = 8; o < b.length;) { const n = b.readUInt32BE(o), t = b.toString("latin1", o + 4, o + 8); if (t === "IDAT") idat.push(b.subarray(o + 8, o + 8 + n)); if (t === "IEND") break; o += 12 + n; }
  const raw = zlib.inflateSync(Buffer.concat(idat)), st = hd.w * ch, px = Buffer.alloc(st * hd.h);
  for (let y = 0; y < hd.h; y++) {
    const f = raw[y * (st + 1)], s = raw.subarray(y * (st + 1) + 1, (y + 1) * (st + 1)), o = y * st;
    for (let x = 0; x < st; x++) {
      const a = x >= ch ? px[o + x - ch] : 0, up = y ? px[o - st + x] : 0, c = x >= ch && y ? px[o - st + x - ch] : 0;
      let v = s[x];
      if (f === 1) v += a; else if (f === 2) v += up; else if (f === 3) v += (a + up) >> 1;
      else if (f === 4) { const p = a + up - c, pa = Math.abs(p - a), pb = Math.abs(p - up), pc = Math.abs(p - c); v += pa <= pb && pa <= pc ? a : pb <= pc ? up : c; }
      else if (f !== 0) throw new Error("bad PNG filter " + f);
      px[o + x] = v & 255;
    }
  }
  return { w: hd.w, h: hd.h, ch, px };
}
const invert = (body) => { const d = decodePng(body), rgb = Buffer.alloc(d.w * d.h * 3);
  for (let i = 0, j = 0; i < d.px.length; i += d.ch, j += 3) for (let k = 0; k < 3; k++) rgb[j + k] = 255 - d.px[i + (d.ch >= 3 ? k : 0)];
  return { png: encodePng(d.w, d.h, rgb), w: d.w, h: d.h }; };
export const QUAD = [[230, 30, 30], [30, 230, 30], [30, 30, 230], [230, 230, 30]];   // TL, TR, BL, BR
const quad = (() => { const w = 1024, h = 576, rgb = Buffer.alloc(w * h * 3);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) rgb.set(QUAD[(y >= h / 2 ? 2 : 0) + (x >= w / 2 ? 1 : 0)], (y * w + x) * 3);
  return { png: encodePng(w, h, rgb), w, h }; })();

// ---- the origin rule ----
const originOk = (o) => { try { return ["localhost", "127.0.0.1", "[::1]"].includes(new URL(o).hostname); } catch { return false; } };
const cors = (req) => { const o = req.headers.origin; if (o === undefined) return { ok: true, h: {} };
  if (!originOk(o)) return { ok: false, h: {} };
  return { ok: true, h: { "Access-Control-Allow-Origin": o, "Vary": "Origin", "Access-Control-Expose-Headers": "X-Repaint-Ms, X-Repaint-Work-Size, X-Repaint-Model, X-Repaint-Label" } }; };
const send = (res, code, headers, body) => { if (res.destroyed) return; res.writeHead(code, headers); res.end(body); };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let chain = Promise.resolve();

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://x"), c = cors(req);
  if (url.pathname.startsWith("/_fake/")) {   // fake-only control, never from a page
    if (req.headers.origin !== undefined) return send(res, 403, {}, "");
    if (url.pathname === "/_fake/stats") return send(res, 200, { "Content-Type": "application/json" }, JSON.stringify({ ...stats, busy, cfg }));
    if (url.pathname === "/_fake/reset") { stats = zero(); lastBody = null; return send(res, 200, { "Content-Type": "application/json" }, "{}"); }
    if (url.pathname === "/_fake/last") return lastBody ? send(res, 200, { "Content-Type": "application/octet-stream" }, lastBody) : send(res, 404, {}, "");
    if (url.pathname === "/_fake/set") {
      const p = url.searchParams;
      if (p.has("mode")) cfg.mode = p.get("mode"); if (p.has("delay_ms")) cfg.delayMs = Number(p.get("delay_ms"));
      if (p.has("file")) cfg.file = p.get("file"); if (p.has("loading")) cfg.loading = p.get("loading") === "1";
      if (p.has("health_fake")) cfg.healthFake = p.get("health_fake") === "bool" ? "bool" : "mode";
      if (p.has("work_long")) cfg.workLong = Number(p.get("work_long"));
      return send(res, 200, { "Content-Type": "application/json" }, JSON.stringify(cfg));
    }
  }
  if (!c.ok) { stats.forbidden++; req.resume(); return send(res, 403, { "Content-Type": "text/plain" }, "origin not allowed"); }
  if (req.method === "OPTIONS") { stats.options++;
    return send(res, 204, { ...c.h, "Access-Control-Allow-Methods": "GET, POST, OPTIONS", "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "600" }, ""); }
  if (req.method === "GET" && url.pathname === "/health") { stats.health++;
    return send(res, 200, { ...c.h, "Content-Type": "application/json", "Cache-Control": "no-store" },
      JSON.stringify({ ok: true, loading: cfg.loading, mode: "noref", model: MODEL, work_long_side: cfg.workLong, fake: cfg.healthFake === "bool" ? true : cfg.mode, served: stats.answered, busy: busy > 0, label: LABEL })); }
  if (req.method === "POST" && url.pathname === "/repaint") {
    stats.repaint++;
    const parts = []; let n = 0, over = false;
    req.on("data", (d) => { n += d.length; if (n > MAX_BODY) over = true; else parts.push(d); });
    let closed = false; res.on("close", () => { if (!res.writableFinished) { closed = true; stats.aborted++; } });
    req.on("end", () => {
      if (over) { stats.tooLarge++; return send(res, 413, { ...c.h, "Content-Type": "text/plain" }, "body too large"); }
      if (cfg.loading) return send(res, 503, { ...c.h, "Content-Type": "text/plain" }, "model still loading");
      const body = Buffer.concat(parts), hd = pngHeader(body), jpeg = body.length > 3 && body[0] === 0xff && body[1] === 0xd8 && body[2] === 0xff;
      if (!hd && !jpeg) { stats.badPicture++; return send(res, 400, { ...c.h, "Content-Type": "text/plain" }, "not a picture"); }
      stats.lastPost = { bytes: body.length, sha256: crypto.createHash("sha256").update(body).digest("hex"), kind: hd ? "png" : "jpeg", ...(hd ?? {}), contentType: req.headers["content-type"] ?? null };
      lastBody = body;
      chain = chain.then(async () => {   // one repaint at a time
        busy++; stats.busyMax = Math.max(stats.busyMax, busy); const t0 = Date.now();
        try {
          if (cfg.delayMs > 0) await sleep(cfg.delayMs);
          let out, w = hd?.w ?? 0, h = hd?.h ?? 0;
          if (cfg.mode === "echo") out = body;
          else if (cfg.mode === "invert") ({ png: out, w, h } = invert(body));
          else if (cfg.mode === "quad") ({ png: out, w, h } = quad);
          else { out = fs.readFileSync(cfg.file); const fh = pngHeader(out); w = fh?.w ?? 0; h = fh?.h ?? 0; }
          if (!closed) stats.answered++;
          send(res, 200, { ...c.h, "Content-Type": cfg.mode === "echo" && jpeg ? "image/jpeg" : "image/png", "Cache-Control": "no-store", "X-Repaint-Ms": String(Date.now() - t0),
            "X-Repaint-Work-Size": `${w}x${h}`, "X-Repaint-Model": MODEL, "X-Repaint-Label": LABEL }, out);
        } catch (e) { send(res, 400, { ...c.h, "Content-Type": "text/plain" }, "fake could not read the picture: " + String(e.message ?? e)); }
        finally { busy--; }
      });
    });
    return;
  }
  stats.notFound++; req.resume(); send(res, 404, { ...c.h, "Content-Type": "text/plain" }, "not found");
});
if (isMain) server.listen(PORT, HOST, () => {
  const pf = arg("--pidfile", null); if (pf) fs.writeFileSync(pf, String(process.pid) + "\n");
  console.log(JSON.stringify({ listening: `http://${HOST.includes(":") ? "[" + HOST + "]" : HOST}:${PORT}`, pid: process.pid, ...cfg }));
});
