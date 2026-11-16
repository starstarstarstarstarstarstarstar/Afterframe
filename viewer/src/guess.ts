// Guess layer (run pq-20261114-guess, DESIGN.md sections 1, 3, 5). Owner, 2026-11-14: "add a guess layer and point out where its ai gen".
//
// Off unless the address has ?guess=NAME: then nothing here runs, nothing is fetched, no key does anything (initGuess returns null).
// With ?guess the viewer holds two pictures: F = the faithful bundle exactly as main.ts draws it today (every mode, fade and base
// layer included) and G = the guess bundle drawn plain in its own scene with its own SparkRenderer (its own sort). Shown =
// r * F + (1 - r) * G, with r from the viewer's distance to the nearest filmed camera relative to that camera's depth (section 1).
// Every pixel where the shown picture differs from F is tinted magenta with diagonal stripes.
// At r = 1 (on the filmed path) the layer is not drawn at all: main.ts makes today's direct renderer.render call.
//
// How F stays today's picture (REVIEW_2): both pictures are drawn TO THE CANVAS with today's renderer.render call and copied from
// there into textures, then the composite is drawn over them. Drawing into WebGLRenderTargets instead changed F: three.js writes the
// clear colour (clean grey, tidy haze) and the path line's colour linear into a target but sRGB-encoded on the canvas, so F in the
// composite was not today's F (clean mode: 22 % of pixels, up to 61/255). Through the canvas, F inside the composite is today's
// canvas by construction in every mode, and a forced composite at r = 1 equals the direct draw exactly (0 / 255).
// G is ALWAYS drawn plain (DESIGN section 3): it has no support data, so the H, C, T modes and the base layer act on F only. G is
// drawn on the same canvas right after the same clear, so empty space has F's background colour in the current mode. The marking
// stays "where the shown picture differs from F as drawn in the current mode": "G = F gives share 0" therefore holds in raw mode;
// in H / C / T the invariant is the r = 1 equality (in clean mode, for example, what C hides in F but G shows is marked).
// G is READ the way F was read (X41 step 3): the same kind of file (scene.json's `file` when it names one, otherwise scene.ply when
// main.ts read F from scene.ply and the guess bundle has one, else scene.spz) and the same extSplats setting. With either one
// different the same pieces do not give the same canvas, and the marking counts that difference as AI-generated.
//
// AI repaint on rest (DESIGN_P section 2), armed only by ?repaint=1 together with a valid ?guess (and a repaint_url on this machine):
// without it none of the code below runs, no request is made, the R key does nothing and every frame is the one above. Armed: when
// the pose (position, rotation, fov, aspect, drawing-buffer size) has not changed for 400 ms and the layer is drawn with r = 0
// (G2b, 2026-11-14: only where the filmed picture has no say; ?repaint=band keeps the first rule, any r < 1, for comparison, and with
// it the composite below is r F + (1 - r) P. The evidence is narrow and mixed, one room, one fold: against held-out photos, at the 73
// views with 0 < r < 1, leaving the repaint out is +0.35 dB raw PSNR [+0.014, +0.963], median -0.01 dB, better at 31 of 73 views; the
// gain is at the 48 gap views (+0.60 dB), the 25 off-path views go the other way (-0.13 dB, LPIPS worse by 0.018). No rule was tested
// for r = 0 itself, where the repaint is still shown: at the 24 gap views with r = 0 it measures 1.5 dB WORSE than the guess model. The
// switch stays an experiment), G is
// drawn once more without the path line, read back (a buffer larger than the service's work size is first area-averaged down to that
// size on the GPU: REVIEW_PV, a 3840 x 2160 buffer was posted as an 11 MB PNG), sent as a PNG to the local repaint service (POST /repaint) and its answer P
// replaces G in the composite: shown = r F + (1 - r) P, marked exactly like G (the path line keeps F's own pixels). Since G2c P is
// SHOWN only if it changes the posted picture by at least REPAINT_MIN_CHANGE (below); otherwise G stays and the readout says so. Any pose change
// drops P at once, aborts a request in flight and ignores its late answer; one picture is held, nothing is cached or stored.
//
// SELF MODE (X43): a guess bundle whose scene.json carries `"self": true` holds no splats. No second mesh and no second SparkRenderer
// are made; the "guess" IS the faithful picture F. Without ?repaint=1 the layer does nothing (every frame is main.ts's direct draw).
// With it, the reliability is computed as above, and while no repaint is held (and none is being captured) active() says false, so
// main.ts makes its own direct draw: no composite, no second picture. At rest where r = 0 the picture posted to the service is F as
// drawn in the current mode with the path line hidden for that one render; the answer P is then shown over F with the same marking,
// gate, share and drop rule as above (the path line keeps F's pixels; any pose change drops P at once). The readout never says
// "AI guess" in this mode: while nothing generated is on screen it says so.
import * as THREE from "three";
import { SparkRenderer, SplatMesh } from "@sparkjsdev/spark";

// ---- section 1: the reliability proxy (the same numbers as afterframe/guess/proxy.py) ----
export const K0 = 0.025;          // the measured frontier kappa* (stock 0.0226, current recipe 0.0275 colour-fitted)
export const K1 = 3 * K0;         // r reaches 0 here
// ---- section 3: the marking (fixed before any picture was looked at; scene.json carries no tint setting) ----
export const MARK_LO = 0.02, MARK_HI = 0.10;          // d below 5/255 is invisible and unmarked; full tint weight from 0.10
export const MAGENTA: [number, number, number] = [1.0, 0.0, 0.784];
export const STRIPE_PERIOD = 16, STRIPE_DUTY = 0.375; // diagonal screen bands 6 px wide every 16 px
export const TINT_BASE = 0.30, TINT_STRIPE = 0.25;
export const SHARE_W = 64, SHARE_H = 36, SHARE_EVERY_MS = 500;
export const SHARE_D = 0.02;
// ---- DESIGN_P section 2: the AI repaint on rest ----
export const REPAINT_REST_MS = 400, REPAINT_HEALTH_MS = 5000;
export const REPAINT_URL = "http://127.0.0.1:5392";
export const REPAINT_LONG = 1024;   // the service's work long side when its /health does not say (work_long_side)
// G2c (2026-11-14): where r = 0 the repaint is SHOWN only if it changes the posted picture by at least this much: the mean of |P - G|
// over RGB, in 1/255. A repaint that changes little lies over a picture that was already clean, and there it only redraws edges.
// Fold leave4, 199 held-out views with r = 0, threshold fitted out of sample by time block (6.79 in 7 of 9 blocks): against showing
// every repaint +0.245 dB raw PSNR [+0.051, +0.640], colour-fitted PSNR and LPIPS unchanged; against never repainting +0.340 dB
// colour-fitted [+0.076, +0.595]. The solid part is the 24 near-path views (all withheld; the repaint there is 1.5 dB worse than G);
// on the 175 off-path views alone the gain is +0.075 dB [-0.002, +0.229] with -0.074 dB colour-fitted. One room, one fold, the first
// guess model: the number is carried over to other guess models untested. ?repaint_min=0 shows every repaint (the rule before G2c),
// ?repaint_min=X sets another line (a negative or non-finite X is ignored: the default line stays), ?repaint=band never uses the gate.
// G2e (2026-11-14): the line is 7.77 in the BROWSER's units (6.791 in the batch tool's units on fold leave4, G2c; converted in G2d as
// browser = 0.557 + 1.063 x batch; confirmed on decisions at 1600 and 3840 wide in G2e). The gate has a DOMAIN: it may withhold an answer
// only where kappa <= REPAINT_GATE_KAPPA (0.373, the largest value among the 199 fold views the gate was tested on; added after seeing the
// couch view, so post hoc with respect to G2c) AND the drawing buffer's long side is at least REPAINT_GATE_BUFFER (1.25) x the service's work
// long side (below that the viewer posts a picture drawn or averaged differently and the line was not converted for it). Outside the domain
// the repaint is shown as before the gate. Limits: a narrow win, +0.245 dB [+0.051, +0.640] on one fold, mostly from views in gaps of the
// filmed path; never tested against photos on a model taught on repaints. repaint.state().gate says which case the last answer was.
export const REPAINT_MIN_CHANGE = 7.77;
export const REPAINT_GATE_KAPPA = 0.373, REPAINT_GATE_BUFFER = 1.25;
/** The mean of |a - b| over RGB in 1/255; a and b are RGBA bytes of two pictures on the same grid (NaN if they are not). */
export function meanChange(a: ArrayLike<number>, b: ArrayLike<number>): number {
  if (a.length !== b.length || a.length === 0) return NaN;
  let s = 0;
  for (let i = 0; i < a.length; i += 4) s += Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]);
  return s / (a.length / 4 * 3);
}
/** The repaint service's work size, the rule of work_size in tools/guess_repaint_server.py: long side `long`, the other side
 *  max(64, 8 * round(long * short / long_side_of_input / 8)) with Python's round (half to even). */
export function workSize(w: number, h: number, long = REPAINT_LONG): [number, number] {
  const L = Math.max(w, h), s = Math.min(w, h), x = long * s / L / 8, f = Math.floor(x), d = x - f;
  const other = Math.max(64, 8 * (d > 0.5 ? f + 1 : d < 0.5 ? f : f % 2 === 0 ? f : f + 1));
  return w >= h ? [long, other] : [other, long];
}
/** The size the capture is posted at: the work size when the buffer's long side is over `long` (area-averaged down on the GPU),
 *  otherwise the buffer exactly as it is (no resample; the service resizes it, as before). */
export const captureSize = (w: number, h: number, long = REPAINT_LONG): [number, number] => (Math.max(w, h) > long ? workSize(w, h, long) : [w, h]);
/** The repaint service must be on this machine: http(s) on 127.0.0.1, localhost or [::1], no user info. Otherwise null. */
export function loopbackUrl(u: string): URL | null {
  try {
    const x = new URL(u);
    return (x.protocol === "http:" || x.protocol === "https:") && ["127.0.0.1", "localhost", "[::1]"].includes(x.hostname) && !x.username && !x.password ? x : null;
  } catch { return null; }
}
export interface RepaintState {
  on: boolean; available: boolean | null; phase: "off" | "moving" | "resting" | "requesting" | "shown" | "withheld" | "unavailable" | "error";
  ms: number | null; posts: number; shown: boolean; error: string | null; ignored: number; loading: boolean; checking: boolean;
  serverMs: number | null; workSize: string | null; answerSize: number[] | null; model: string | null;
  fake: boolean; fakeMode: string | null; workLong: number; postSize: number[] | null; url: string; refused: boolean; pose: string | null; key: string | null;
  band: boolean;   // ?repaint=band: the first rule (repaint wherever r < 1); false = only where r = 0
  change: number | null; minChange: number; withheld: number; gate: string | null;   // G2c: mean |P - G| of the last answer (1/255), the line it must reach (0 = no gate), answers withheld
}

export const smoothstep = (e0: number, e1: number, x: number) => { const t = Math.min(1, Math.max(0, (x - e0) / (e1 - e0))); return t * t * (3 - 2 * t); };
/** kappa(eye) = min over filmed cameras i of |eye - c_i| / D_i (position only; a stand-in for the evaluator's per-ray kappa). */
export function kappa(eye: ArrayLike<number>, centres: ArrayLike<number>[], depths: ArrayLike<number>): number {
  let k = Infinity;
  for (let i = 0; i < centres.length; i++) {
    const c = centres[i], dx = eye[0] - c[0], dy = eye[1] - c[1], dz = eye[2] - c[2];
    k = Math.min(k, Math.sqrt(dx * dx + dy * dy + dz * dz) / depths[i]);
  }
  return k;
}
export const reliability = (k: number) => 1 - smoothstep(K0, K1, k);
/** sha256 over "\n".join(camera names), hex (DESIGN section 5). */
export async function namesSha256(names: string[]): Promise<string> {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(names.join("\n")));
  return Array.from(new Uint8Array(h), (b) => b.toString(16).padStart(2, "0")).join("");
}
/** The refusal for a guess bundle opened as ?bundle (section 3). */
export const refusal = (scene: any) => `guess layer: open it as ?bundle=${scene?.parent?.bundle ?? "<parent.bundle>"}&guess=NAME`;

export interface GuessState { name: string; self: boolean; on: boolean; mark: boolean; r: number; kappa: number; share: number; composite: boolean; parentOk: boolean; error: string | null; [k: string]: unknown }
export interface GuessLayer { state: GuessState; active(camera: THREE.PerspectiveCamera): boolean; draw(camera: THREE.PerspectiveCamera): void; hud(): string; help(): string }
export interface GuessInit {
  q: URLSearchParams; scene: any; renderer: THREE.WebGLRenderer; threeScene: THREE.Scene; spark: SparkRenderer;
  camPos: THREE.Vector3[]; line: THREE.Line; A: Record<string, unknown>; api: Record<string, unknown>;
}

const VERT = `out vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }`;
// texelFetch at the target pixel: no filtering, so at r = 1 the output is F's own 8-bit value (mix(g, f, 1.0) = f exactly).
const FRAG = `
precision highp float;
uniform sampler2D tF; uniform sampler2D tG; uniform float r; uniform float markOn; uniform int maskMode; uniform vec2 scale;
in vec2 vUv;
out vec4 fragColor;
void main() {
  ivec2 p = ivec2(floor(gl_FragCoord.xy * scale));
  vec3 f = texelFetch(tF, p, 0).rgb, g = texelFetch(tG, p, 0).rgb;
  vec3 shown = mix(g, f, r);                                     // r F + (1 - r) G
  vec3 a = abs(shown - f); float d = max(a.r, max(a.g, a.b));    // = (1 - r) |G - F|
  if (maskMode == 1) { fragColor = vec4(d > ${SHARE_D.toFixed(4)} ? 1.0 : 0.0, 0.0, 0.0, 1.0); return; }
  float m = smoothstep(${MARK_LO.toFixed(4)}, ${MARK_HI.toFixed(4)}, d) * markOn;
  float stripe = fract((gl_FragCoord.x + gl_FragCoord.y) / ${STRIPE_PERIOD.toFixed(1)}) < ${STRIPE_DUTY.toFixed(4)} ? 1.0 : 0.0;
  fragColor = vec4(mix(shown, vec3(${MAGENTA.map((x) => x.toFixed(4)).join(", ")}), m * (${TINT_BASE.toFixed(4)} + ${TINT_STRIPE.toFixed(4)} * stripe)), 1.0);
}`;

// The composite with the repaint P in G's place (only built when the repaint is armed). P arrives at the service's work size with
// rows top-down, so it is sampled (linear) at the target pixel's centre in normalised coordinates; where the filmed-path line is on
// screen (tLine, the line alone drawn on black) the shown pixel is F's own: the line is UI, never repainted, never marked.
const fragP = () => {
  const sub = (t: string, a: string, b: string) => { if (t.split(a).length !== 2) throw new Error("guess.ts: the repaint shader could not be built"); return t.replace(a, b); };
  return sub(sub(FRAG, "uniform sampler2D tF; uniform sampler2D tG;", "uniform sampler2D tF; uniform sampler2D tP; uniform sampler2D tLine; uniform float lineOn;"),
    "vec3 f = texelFetch(tF, p, 0).rgb, g = texelFetch(tG, p, 0).rgb;",
    "vec3 f = texelFetch(tF, p, 0).rgb; vec2 fs = vec2(textureSize(tF, 0));\n" +
    "  vec3 g = texture(tP, vec2((float(p.x) + 0.5) / fs.x, 1.0 - (float(p.y) + 0.5) / fs.y)).rgb;\n" +
    "  if (lineOn > 0.5 && texelFetch(tLine, p, 0).r > 0.001) g = f;");
};

// The capture's area average (REVIEW_PV should-fix 2): each target pixel is the coverage-weighted mean of the source pixels under its
// footprint (ratio = source pixels per target pixel, per axis), read with texelFetch from the canvas copy, written as it is (no colour
// conversion: a ShaderMaterial that includes no colour chunk, into an RGBA8 target). Rows stay bottom-up, as the canvas's.
const FRAG_DOWN = `
precision highp float; precision highp int;
uniform sampler2D tSrc; uniform vec2 ratio;
out vec4 fragColor;
void main() {
  vec2 a = floor(gl_FragCoord.xy) * ratio, b = a + ratio;
  ivec2 lo = ivec2(floor(a)), hi = min(ivec2(ceil(b)), textureSize(tSrc, 0));
  vec3 s = vec3(0.0); float ws = 0.0;
  for (int y = lo.y; y < hi.y; y++) {
    float wy = min(float(y + 1), b.y) - max(float(y), a.y);
    for (int x = lo.x; x < hi.x; x++) {
      float w = (min(float(x + 1), b.x) - max(float(x), a.x)) * wy;
      s += texelFetch(tSrc, ivec2(x, y), 0).rgb * w; ws += w;
    }
  }
  fragColor = vec4(s / ws, 1.0);
}`;

// The share readout's small target: only 0 / 1 per pixel is written there, so its colour handling does not matter.
const makeTarget = (w: number, h: number) => new THREE.WebGLRenderTarget(w, h, {
  type: THREE.UnsignedByteType, format: THREE.RGBAFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter,
  generateMipmaps: false, depthBuffer: false, stencilBuffer: false,
});
/** A copy of the canvas (RGBA8, nearest, no colour conversion): copyTexSubImage2D copies the canvas bytes as they are. */
const makeCopy = (w: number, h: number) => new THREE.FramebufferTexture(w, h);
/** Share as a percentage that never reads "0" while some pixel is counted (the 64 x 36 readout's smallest step is 0.04 %). */
export const pctText = (share: number) => (share > 0 && share < 0.005 ? "<1" : (share * 100).toFixed(0));

/** "ply" (the unquantised pieces) or "spz" (the compressed file): the kind of splat file a name stands for, by its extension. */
export const fileKind = (f: string): "ply" | "spz" => (/\.ply$/i.test(f) ? "ply" : "spz");
/** The file the guess mesh reads (X41 step 3): scene.json's `file` when it names one, otherwise the SAME KIND as the faithful mesh's
 *  file: scene.ply only when the faithful mesh was read from one and the guess bundle has one (`hasPly`), else scene.spz. */
export async function guessFile(named: unknown, fFile: string, hasPly: () => Promise<boolean>): Promise<string> {
  if (typeof named === "string" && named !== "") return named;
  return fileKind(fFile) === "ply" && (await hasPly()) ? "scene.ply" : "scene.spz";
}

export async function initGuess(o: GuessInit): Promise<GuessLayer | null> {
  const name = o.q.get("guess");
  if (name === null) return null;
  const S: GuessState = { name, self: false, on: true, mark: true, r: 1, kappa: 0, share: 0, composite: false, parentOk: false, error: null };
  o.A.guess = S;
  const { renderer, threeScene, spark } = o;
  const fail = (why: string) => { S.error = why; S.on = false; S.parentOk = false; };
  const bundle = o.q.get("bundle") || "bundle";   // the name main.ts opened the faithful bundle under
  let gs: any = null;
  const gdir = "/" + name + "/";
  try {
    const res = await fetch(gdir + "scene.json");
    const ct = res.headers.get("content-type") || "";
    if (!res.ok || !ct.includes("json")) throw new Error(`no scene.json at ${gdir} (HTTP ${res.status}, ${ct || "no type"})`);
    gs = await res.json();
  } catch (e) { fail("guess layer off: " + String((e as Error).message ?? e)); }
  const names: string[] = (o.scene.cameras as { name: string }[]).map((c) => c.name);
  const depths: number[] = gs?.cam_depth?.depth ?? [];
  if (gs && !S.error) {
    const sha = await namesSha256(names);
    if (gs.kind !== "guess") fail(`guess layer off: ${name}/scene.json is not kind "guess"`);
    else if (gs.parent?.bundle !== bundle) fail(`guess layer off: made for bundle ${gs.parent?.bundle ?? "(none)"}, this bundle is ${bundle}`);
    else if (Number(gs.parent?.splats) !== Number(o.scene.splats)) fail(`guess layer off: made for a parent of ${gs.parent?.splats} splats, this bundle has ${o.scene.splats}`);
    else if (gs.parent?.camera_names_sha256 !== sha) fail("guess layer off: made for other filmed cameras (camera_names_sha256 differs)");
    else if (gs.cam_depth?.names_sha256 !== sha || depths.length !== names.length || !depths.every((d) => Number.isFinite(d) && d > 0)) fail("guess layer off: cam_depth does not match this bundle's cameras");
    else S.parentOk = true;
  }
  S.label = gs?.label ?? null;
  S.self = S.parentOk && gs?.self === true;   // X43: no splats of its own; F is drawn and repainted
  const centres = o.camPos.map((p) => [p.x, p.y, p.z]);

  // ---- the G picture: its own scene, its own SparkRenderer (own sort), the raster settings of F's ----
  const gScene = new THREE.Scene();
  let gSpark: SparkRenderer | null = null, gMesh: SplatMesh | null = null;
  const gLine = new THREE.Line(o.line.geometry, o.line.material);   // the filmed-path line is UI: drawn in both, so it is never "AI"
  if (S.parentOk && !S.self) {
    gSpark = new SparkRenderer({ renderer, preBlurAmount: spark.preBlurAmount, blurAmount: spark.blurAmount, accumExtSplats: spark.accumExtSplats, sortRadial: spark.sortRadial });
    gScene.add(gSpark); gScene.add(gLine);
    // G is read the way F was read (X41 steps 2b and 3). Before, G always came from scene.spz without extSplats while main.ts reads F
    // from scene.ply with extSplats (its defaults since the parity work): the SAME pieces then showed as 52 to 54 % "AI-generated"
    // and speckled a flat surface (the file), and still differed by 1.5 of 255 when read from the same file (the precision). With
    // both the same, G = F gives the same canvas (0 of 255). A difference in kind that remains (scene.json names the other kind, or
    // the guess bundle has no scene.ply) is said in the readout, because the share is then over-read.
    const fFile = typeof o.A.splatFile === "string" ? o.A.splatFile : "scene.spz";
    const gFile = await guessFile(gs.file, fFile, () => fetch(gdir + "scene.ply", { headers: { Range: "bytes=0-3" } })
      .then(async (r) => r.ok && new TextDecoder().decode((await r.arrayBuffer()).slice(0, 3)) === "ply", () => false));
    S.fFile = fFile; S.gFile = gFile; S.fileKindDiffers = fileKind(gFile) !== fileKind(fFile); S.ext = o.A.ext === true;
    gMesh = new SplatMesh({ url: gdir + gFile, extSplats: o.A.ext === true });
    gScene.add(gMesh);
    // A guess file that does not load leaves the viewer drawing F with the layer off and the reason in the HUD (REVIEW_2: it used to
    // throw into main() and kill the whole viewer).
    try { await gMesh.initialized; } catch (e) { fail(`guess layer off: ${gdir}${gFile} did not load (${String((e as Error)?.message ?? e).slice(0, 120)})`); }
    if (S.parentOk) {
      S.gSplats = gMesh.numSplats;
      if (Number(gs.splats) && gMesh.numSplats !== Number(gs.splats)) fail(`guess layer off: ${gFile} has ${gMesh.numSplats} splats, scene.json says ${gs.splats}`);
    }
    if (!S.parentOk) { gScene.remove(gMesh); try { gMesh.dispose(); } catch { /* nothing to free */ } gMesh = null; }
  }

  // ---- canvas copies and the composite ----
  const size = new THREE.Vector2();
  renderer.getDrawingBufferSize(size);
  let tF = makeCopy(size.x, size.y), tG = makeCopy(size.x, size.y);
  const tMask = makeTarget(SHARE_W, SHARE_H);
  const mat = new THREE.ShaderMaterial({
    glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: FRAG, depthTest: false, depthWrite: false,
    uniforms: { tF: { value: tF as THREE.Texture }, tG: { value: tG as THREE.Texture }, r: { value: 1 }, markOn: { value: 1 }, maskMode: { value: 0 }, scale: { value: new THREE.Vector2(1, 1) } },
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat); quad.frustumCulled = false;
  const quadScene = new THREE.Scene(); quadScene.add(quad);
  const quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const maskPx = new Uint8Array(SHARE_W * SHARE_H * 4);
  let force = false, forceR: number | null = null, lastShare = -1e9, fresh = true;   // fresh: the next composite frame measures the share at once

  // ---- the AI repaint on rest (DESIGN_P section 2): R stays null, and nothing below does anything, without ?repaint=1 ----
  const rpText = o.q.get("repaint_url") ?? REPAINT_URL;
  const rpArg = o.q.get("repaint");
  const rmText = o.q.get("repaint_min"), rmNum = rmText === null || rmText.trim() === "" ? NaN : Number(rmText);
  const rpMin = rpArg === "band" ? 0 : Number.isFinite(rmNum) && rmNum >= 0 ? rmNum : REPAINT_MIN_CHANGE;
  const R: RepaintState | null = (rpArg === "1" || rpArg === "band") && S.parentOk ? {
    on: true, available: null, phase: "unavailable", ms: null, posts: 0, shown: false, error: null, ignored: 0, loading: false, checking: false,
    serverMs: null, workSize: null, answerSize: null, model: null, fake: false, fakeMode: null, workLong: REPAINT_LONG, postSize: null, url: rpText, refused: false, pose: null, key: null, band: rpArg === "band",
    change: null, minChange: rpMin, withheld: 0, gate: null } : null;
  let capKappa = NaN, capBuf = 0;   // kappa and the buffer's long side at the moment the posted picture was captured (the gate's domain)
  let rpBase = "";
  if (R) {
    const u = loopbackUrl(rpText);
    if (u) rpBase = (u.origin + u.pathname).replace(/\/+$/, "");
    else { R.refused = true; R.on = false; R.phase = "off"; R.error = `AI repaint off: repaint_url must be a service on this machine (127.0.0.1, localhost or [::1]), not ${rpText.slice(0, 80)}`; }
    S.repaint = R;
  }
  const armed = R !== null && !R.refused;
  if (S.self) { S.fFile = typeof o.A.splatFile === "string" ? o.A.splatFile : "scene.spz"; S.gFile = null; S.gSplats = 0; S.fileKindDiffers = false; }
  /** Where a repaint is asked for and shown: only where the filmed picture has no say (r = 0); with ?repaint=band wherever r < 1. */
  const rpHere = () => R !== null && (R.band ? S.r < 1 : S.r <= 0);
  let matP: THREE.ShaderMaterial | null = null, tLine: THREE.FramebufferTexture | null = null;
  let matDown: THREE.ShaderMaterial | null = null, tCap: THREE.WebGLRenderTarget | null = null;   // the capture's area average (made on first use)
  const downScene = new THREE.Scene();
  const lineScene = new THREE.Scene(), keySize = new THREE.Vector2(), clear = new THREE.Color();
  if (armed) {
    tLine = makeCopy(size.x, size.y);
    matP = new THREE.ShaderMaterial({
      glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: fragP(), depthTest: false, depthWrite: false,
      uniforms: { tF: { value: tF as THREE.Texture }, tP: { value: null }, tLine: { value: tLine as THREE.Texture }, lineOn: { value: 0 }, r: { value: 1 }, markOn: { value: 1 }, maskMode: { value: 0 }, scale: { value: new THREE.Vector2(1, 1) } },
    });
    lineScene.add(new THREE.Line(o.line.geometry, new THREE.LineBasicMaterial({ color: 0xffffff })));   // the path line alone, white on black
    matDown = new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: FRAG_DOWN, depthTest: false, depthWrite: false,
      uniforms: { tSrc: { value: null }, ratio: { value: new THREE.Vector2(1, 1) } } });
    const dq = new THREE.Mesh(quad.geometry, matDown); dq.frustumCulled = false; downScene.add(dq);
  }
  let held: { key: string; tex: THREE.DataTexture } | null = null;          // the one picture held, and the pose it was made at
  let inflight: { gen: number; ac: AbortController } | null = null;
  let gen = 0, lastKey: string | null = null, restSince = 0, nowFlag = false, wantKey: string | null = null, errKey: string | null = null, skipKey: string | null = null, lastHealth = -1e9;
  /** The pose a repaint belongs to: position, rotation, fov, aspect and drawing-buffer size, exactly. */
  const poseKey = (c: THREE.PerspectiveCamera) => {
    renderer.getDrawingBufferSize(keySize);
    const p = c.position, q = c.quaternion;
    return [p.x, p.y, p.z, q.x, q.y, q.z, q.w, c.fov, c.aspect, keySize.x, keySize.y].join(",");
  };
  const dropP = () => {
    wantKey = null;
    if (inflight) { inflight.ac.abort(); inflight = null; gen++; R!.ignored++; }   // its answer, should it still come, is ignored
    if (held) { held.tex.dispose(); held = null; fresh = true; }
    if (R) { R.shown = false; R.pose = null; }
  };
  const health = () => {
    if (!armed || R!.checking) return;
    R!.checking = true; lastHealth = performance.now();
    fetch(rpBase + "/health", { cache: "no-store" })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
      .then((j: any) => {
        R!.available = !!j?.ok && !j?.loading; R!.loading = !!j?.loading; R!.model = j?.model ?? null;
        R!.fake = !!j?.fake; R!.fakeMode = typeof j?.fake === "string" && j.fake ? j.fake.slice(0, 40) : null;   // S sends true, the viewer's fake its mode
        const wl = Number(j?.work_long_side); R!.workLong = Number.isInteger(wl) && wl >= 64 && wl <= 4096 ? wl : REPAINT_LONG;
      })
      .catch(() => { R!.available = false; R!.loading = false; })
      .finally(() => { R!.checking = false; lastHealth = performance.now(); });
  };
  /** Send the captured G (rows top-down, opaque) and, if the pose still holds when the answer is in, hold it as P. */
  const post = async (key: string, w: number, h: number, rgba: Uint8ClampedArray<ArrayBuffer>) => {
    const my = ++gen, ac = new AbortController(), live = () => gen === my;
    inflight = { gen: my, ac }; R!.phase = "requesting"; R!.error = null;
    let res: Response | null = null;
    try {
      const oc = new OffscreenCanvas(w, h);
      oc.getContext("2d")!.putImageData(new ImageData(rgba, w, h), 0, 0);
      const body = await oc.convertToBlob({ type: "image/png" });
      if (!live()) return;
      const t = performance.now();
      R!.posts++;
      res = await fetch(rpBase + "/repaint", { method: "POST", body, headers: { "Content-Type": "image/png" }, signal: ac.signal, cache: "no-store" });
      if (!live()) return;
      if (res.status === 503) { inflight = null; R!.available = false; R!.loading = true; R!.phase = "unavailable"; lastHealth = performance.now(); return; }
      if (!res.ok) {
        const why = (await res.text().catch(() => "")).slice(0, 100);
        if (!live()) return;
        throw new Error(`HTTP ${res.status}${why ? " " + why : ""}`);
      }
      const ct = res.headers.get("content-type") || "";
      if (!ct.startsWith("image/png")) throw new Error(`the answer is ${ct || "untyped"}, not image/png`);
      const blob = await res.blob();
      if (!live()) return;
      const bmp = await createImageBitmap(blob, { colorSpaceConversion: "none", premultiplyAlpha: "none" });
      if (!live()) { bmp.close(); return; }
      const cx = new OffscreenCanvas(bmp.width, bmp.height).getContext("2d", { willReadFrequently: true })!;
      cx.drawImage(bmp, 0, 0); bmp.close();
      const im = cx.getImageData(0, 0, cx.canvas.width, cx.canvas.height);
      // G2c gate: P against the picture that was posted, on P's own grid (the posted picture is resampled to it when the sizes differ)
      let g: ArrayLike<number> = rgba;
      if (im.width !== w || im.height !== h) {
        const src = new OffscreenCanvas(w, h);
        src.getContext("2d")!.putImageData(new ImageData(rgba, w, h), 0, 0);
        const dst = new OffscreenCanvas(im.width, im.height).getContext("2d", { willReadFrequently: true })!;
        dst.imageSmoothingEnabled = true; dst.imageSmoothingQuality = "high"; dst.drawImage(src, 0, 0, im.width, im.height);
        g = dst.getImageData(0, 0, im.width, im.height).data;
      }
      const change = meanChange(im.data, g);
      const got = { ms: Math.round(performance.now() - t), serverMs: Number(res.headers.get("X-Repaint-Ms")) || null, workSize: res.headers.get("X-Repaint-Work-Size"),
        model: res.headers.get("X-Repaint-Model") ?? R!.model, answerSize: [im.width, im.height], change, error: null };
      const gate = rpArg === "band" ? "off: band" : R!.minChange <= 0 ? "off: repaint_min=0"
        : !(Number.isFinite(capKappa) && capKappa <= REPAINT_GATE_KAPPA) ? "off: far from the filmed path"
        : capBuf < REPAINT_GATE_BUFFER * R!.workLong ? "off: small window" : "on";
      R!.gate = gate;
      if (gate === "on" && !(change >= R!.minChange)) {   // withheld: G stays on screen; this pose is not asked again
        inflight = null; skipKey = key; R!.withheld++;
        Object.assign(R!, got, { shown: false, pose: null, phase: "withheld" });
        return;
      }
      const tex = new THREE.DataTexture(new Uint8Array(im.data.buffer, im.data.byteOffset, im.data.byteLength), im.width, im.height, THREE.RGBAFormat, THREE.UnsignedByteType);
      tex.minFilter = tex.magFilter = THREE.LinearFilter; tex.generateMipmaps = false; tex.flipY = false; tex.colorSpace = THREE.NoColorSpace; tex.needsUpdate = true;
      inflight = null; held = { key, tex }; fresh = true;
      Object.assign(R!, got, { shown: true, pose: key, phase: "shown" });
    } catch (e) {
      if (!live()) return;
      inflight = null;
      if (res === null && e instanceof TypeError) { R!.available = false; R!.loading = false; R!.phase = "unavailable"; lastHealth = performance.now(); }   // no answer at all
      else { errKey = key; R!.error = String((e as Error)?.message ?? e).slice(0, 120); R!.phase = "error"; }   // not asked again at this pose
    }
  };
  /** Once per frame from active(): the rest rule, the drop rule and when to ask. drawn = the layer is on screen and rpHere() holds. */
  const tick = (camera: THREE.PerspectiveCamera, drawn: boolean) => {
    if (!armed) return;
    const now = performance.now(), key = poseKey(camera), Rs = R!;
    Rs.key = key;
    if (held && held.key !== key) dropP();
    if (!Rs.on) { lastKey = key; nowFlag = false; skipKey = null; Rs.phase = "off"; return; }
    if (nowFlag) lastKey = key;
    if (key !== lastKey) { lastKey = key; restSince = now; dropP(); errKey = null; skipKey = null; if (Rs.phase === "error") Rs.error = null; Rs.phase = "moving"; return; }
    if (!drawn) { dropP(); nowFlag = false; skipKey = null; Rs.phase = Rs.available === false ? "unavailable" : "resting"; return; }
    if (held) { Rs.phase = "shown"; return; }
    if (inflight) { Rs.phase = "requesting"; return; }
    if (Rs.available !== true) { Rs.phase = "unavailable"; if (now - lastHealth >= REPAINT_HEALTH_MS) health(); return; }
    if (errKey === key) { Rs.phase = "error"; return; }
    if (skipKey === key) { Rs.phase = "withheld"; return; }   // G2c: the answer for this pose changed too little to be shown
    if (!nowFlag && now - restSince < REPAINT_REST_MS) { Rs.phase = "resting"; return; }
    nowFlag = false; wantKey = key; Rs.phase = "requesting";
  };
  const setOn = (b: boolean) => {
    if (!armed) return R ? { ...R } : null;
    const Rs = R!;
    Rs.on = !!b; restSince = performance.now();
    if (!Rs.on) { dropP(); nowFlag = false; skipKey = null; Rs.phase = "off"; }
    else if (Rs.available !== true && performance.now() - lastHealth >= REPAINT_HEALTH_MS) health();
    return { ...Rs };
  };
  if (armed) health();   // once at start; while unavailable at most every 5 s (tick)

  const updateR = (camera: THREE.Camera) => {
    if (!S.parentOk) { S.r = 1; S.kappa = NaN; return; }
    S.kappa = kappa(camera.position.toArray(), centres, depths);
    S.r = force && forceR !== null ? forceR : reliability(S.kappa);
  };
  const drawPictures = (camera: THREE.PerspectiveCamera) => {
    renderer.getDrawingBufferSize(size);
    if (tF.image.width !== size.x || tF.image.height !== size.y) {
      tF.dispose(); tG.dispose(); tF = makeCopy(size.x, size.y); tG = makeCopy(size.x, size.y);
      mat.uniforms.tF.value = tF; mat.uniforms.tG.value = tG;
      if (matP) { tLine!.dispose(); tLine = makeCopy(size.x, size.y); matP.uniforms.tF.value = tF; matP.uniforms.tLine.value = tLine; }
    }
    if (armed && (held || wantKey !== null)) {   // a repaint is only ever shown, or asked for, at the pose it belongs to
      const key = poseKey(camera);
      if (held && held.key !== key) dropP();
      if (wantKey !== null && wantKey !== key) wantKey = null;
    }
    const prev = renderer.getRenderTarget();
    renderer.setRenderTarget(null);
    try {
      if (gSpark) { gSpark.preBlurAmount = spark.preBlurAmount; gSpark.blurAmount = spark.blurAmount; }
      gLine.visible = o.line.visible;
      if (wantKey !== null) {   // the repaint's input: G plain, without the path line, after today's clear; read back once, rows top-down
        const key = wantKey, [w, h] = captureSize(size.x, size.y, R!.workLong), gl = renderer.getContext();
        wantKey = null;
        if (S.self) { const lv = o.line.visible; o.line.visible = false; renderer.render(threeScene, camera); o.line.visible = lv; }   // F without the path line
        else { gLine.visible = false; renderer.render(gScene, camera); gLine.visible = o.line.visible; }
        const px = new Uint8Array(w * h * 4), top = new Uint8ClampedArray(w * h * 4);
        if (w === size.x && h === size.y) gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);   // not larger than the work size: as it is
        else {   // larger: the area average at the work size, on the GPU, from a copy of the canvas (tG is drawn again below before it is used)
          renderer.copyFramebufferToTexture(S.self ? tF : tG);   // (self: tF is drawn again below)
          if (!tCap || tCap.width !== w || tCap.height !== h) { tCap?.dispose(); tCap = makeTarget(w, h); }
          matDown!.uniforms.tSrc.value = S.self ? tF : tG; matDown!.uniforms.ratio.value.set(size.x / w, size.y / h);
          renderer.setRenderTarget(tCap); renderer.render(downScene, quadCam);
          renderer.readRenderTargetPixels(tCap, 0, 0, w, h, px); renderer.setRenderTarget(null);
        }
        R!.postSize = [w, h]; capKappa = S.kappa; capBuf = Math.max(size.x, size.y);
        for (let y = 0; y < h; y++) top.set(px.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4);
        for (let i = 3; i < top.length; i += 4) top[i] = 255;
        void post(key, w, h, top);
      }
      if (S.self) {   // G is F itself: nothing to draw here; a held P needs the path line alone, as below
        if (held && o.line.visible) { const ca = renderer.getClearAlpha(); renderer.getClearColor(clear); renderer.setClearColor(0x000000, 1); renderer.render(lineScene, camera); renderer.copyFramebufferToTexture(tLine!); renderer.setClearColor(clear, ca); }
      } else if (!held) { renderer.render(gScene, camera); renderer.copyFramebufferToTexture(tG); }   // G: the guess bundle, plain, on F's background
      else if (o.line.visible) {   // P is held: G is not drawn; the path line alone, white on black, marks the pixels that stay F's
        const ca = renderer.getClearAlpha(); renderer.getClearColor(clear);
        renderer.setClearColor(0x000000, 1); renderer.render(lineScene, camera); renderer.copyFramebufferToTexture(tLine!);
        renderer.setClearColor(clear, ca);
      }
      renderer.render(threeScene, camera); renderer.copyFramebufferToTexture(tF);   // F: today's call, today's canvas, every mode included
    } finally { renderer.setRenderTarget(prev); }
  };
  const composite = (target: THREE.WebGLRenderTarget | null, maskMode: number) => {
    const m = held && matP ? matP : mat;
    if (quad.material !== m) quad.material = m;
    const u = m.uniforms;
    if (m === matP) { u.tP.value = held!.tex; u.lineOn.value = o.line.visible ? 1 : 0; }
    u.r.value = S.r; u.markOn.value = S.mark ? 1 : 0; u.maskMode.value = maskMode;
    u.scale.value.set(target ? tF.image.width / target.width : 1, target ? tF.image.height / target.height : 1);
    const prev = renderer.getRenderTarget();
    renderer.setRenderTarget(target); renderer.render(quadScene, quadCam); renderer.setRenderTarget(prev);
  };
  const measureShare = () => {
    composite(tMask, 1);
    renderer.readRenderTargetPixels(tMask, 0, 0, SHARE_W, SHARE_H, maskPx);
    let n = 0; for (let i = 0; i < maskPx.length; i += 4) if (maskPx[i] > 127) n++;
    S.share = n / (SHARE_W * SHARE_H);
  };
  let cam: THREE.PerspectiveCamera | null = null;
  const draw = (camera: THREE.PerspectiveCamera, shareNow = false) => {
    cam = camera;
    drawPictures(camera);
    if (S.self && !held) { S.composite = false; S.share = 0; fresh = true; return; }   // a capture frame: the canvas already holds F (the direct draw)
    composite(null, 0);
    S.composite = true;
    const now = performance.now();
    // at once on the first composite frame after an inactive one (REVIEW_2: a stale 0 was shown for up to 0.5 s), then every 0.5 s
    if (shareNow || fresh || now - lastShare >= SHARE_EVERY_MS) { lastShare = now; fresh = false; measureShare(); }
  };
  /** Called once per frame by main.ts: updates r from this camera; true = draw through the two pictures, false = today's direct draw. */
  const active = (camera: THREE.PerspectiveCamera) => {
    cam = camera;
    updateR(camera);
    if (S.self) {   // X43: composite only while a repaint is held or being captured; every other frame is main.ts's direct draw
      tick(camera, S.parentOk && S.on && S.r < 1 && rpHere());
      const use = S.parentOk && armed && (held !== null || wantKey !== null);
      if (!use) { S.composite = false; S.share = 0; fresh = true; }
      return use;
    }
    const a = S.parentOk && S.on && (S.r < 1 || force);
    if (!a) { S.composite = false; S.share = 0; fresh = true; }   // no G on screen: 0 % is true; the next composite frame re-measures
    tick(camera, a && S.r < 1 && rpHere());
    return a;
  };
  /** The repaint's own HUD line ("" when it is not armed). */
  const rpStatus = () => {
    if (!R) return "";
    if (R.refused) return "\n" + R.error;
    if (!R.on) return "\nAI repaint off (R)";
    // in the band the repaint is not used whatever the service says: no word about the service there (G2b review)
    if (S.on && S.r < 1 && !rpHere()) return "\nAI repaint: on, not used this close to the filmed path (showing the guess model)";
    if (R.available === false) return R.loading ? "\nAI repaint: the service is still loading its model (showing the guess model)" : "\nAI repaint: service not running (tools/guess_repaint.sh start)";
    if (R.available === null) return "\nAI repaint: checking the service at " + rpBase;
    if (R.phase === "requesting") return "\nAI repaint: working (showing the guess model)";
    if (R.phase === "error") return `\nAI repaint failed (${R.error}); move the view to try again (showing the guess model)`;
    if (R.phase === "withheld") return `\nAI repaint not shown: it would change this picture by only ${(R.change ?? NaN).toFixed(1)} of 255 (shown from ${R.minChange} up; showing the guess model)`;
    if (S.on && S.r < 1) return "\nAI repaint: on, rest the view to repaint it (showing the guess model)";
    return "\nAI repaint: on, nothing to repaint here";
  };
  const NOTHING = "showing the filmed model, nothing generated";
  const selfHud = () => {
    if (S.error) return S.error;
    if (!R) return `AI repaint not armed (add &repaint=1): ${NOTHING}`;
    if (R.refused) return R.error!;
    if (!S.on) return `AI repaint layer off (G): ${NOTHING}`;
    if (!R.on) return `AI repaint off (R): ${NOTHING}`;
    if (held) {
      const ft = R.fake ? `   [FAKE repaint service${R.fakeMode ? ": " + R.fakeMode : ""}]` : "", pct = pctText(S.share);
      return (S.mark ? `AI repaint of this resting view (Difix, research-only, not filmed): ${pct} % of view marked magenta   r ${S.r.toFixed(2)}`
        : S.share > 0 ? `AI repaint shown, marking OFF (X): ${pct} % of view is AI-generated`
        : `AI repaint shown, marking OFF (X): mixed in at ${((1 - S.r) * 100).toFixed(0)} %, no pixel changed by more than 5/255`) + ft + (S.mark ? "\nmagenta stripes = AI-generated, may be wrong" : "");
    }
    if (R.phase === "withheld") return `AI repaint not shown: it would change this picture by only ${(R.change ?? NaN).toFixed(1)} of 255 (shown from ${R.minChange} up; showing the filmed model)`;
    if (R.phase === "error") return `AI repaint failed (${R.error}); move the view to try again (showing the filmed model)`;
    if (R.available === false) return R.loading ? "AI repaint: the service is still loading its model (showing the filmed model)" : "AI repaint: service not running (tools/guess_repaint.sh start) (showing the filmed model)";
    return `AI repaint on rest: ${NOTHING}`;
  };
  const hud = () => {
    if (S.self) return selfHud();
    const tag = S.label && S.label !== "plausible, unverified" ? `  [${S.label}]` : "";
    const kinds = S.fileKindDiffers ? `\nfile kinds differ: the guess is read from ${S.gFile}, the filmed model from ${S.fFile}: the AI-generated share reads too high` : "";
    if (S.error) return S.error;
    if (!S.on) return "guess layer off (G)" + rpStatus();
    if (S.r >= 1) return "AI guess: none here (on the filmed path)" + tag + rpStatus();
    const pct = pctText(S.share);
    if (held && R) {   // P on screen in G's place: the same marking, the same share, the repaint named
      const ft = R.fake ? `   [FAKE repaint service${R.fakeMode ? ": " + R.fakeMode : ""}]` : "";
      const offP = S.share > 0 ? `AI repaint shown, marking OFF (X): ${pct} % of view is AI-generated`
                               : `AI repaint shown, marking OFF (X): mixed in at ${((1 - S.r) * 100).toFixed(0)} %, no pixel changed by more than 5/255`;
      return (S.mark ? `AI repaint of this resting view (Difix, research-only, not filmed): ${pct} % of view marked magenta   r ${S.r.toFixed(2)}` : offP) + ft + tag +
             (S.mark ? "\nmagenta stripes = AI-generated, may be wrong" : "") + kinds;
    }
    // marking OFF never says "0 %": G is mixed in at weight 1 - r even where it changes no pixel by more than 5/255
    const off = S.share > 0 ? `AI guess shown, marking OFF (X): ${pct} % of view is AI-generated`
                            : `AI guess shown, marking OFF (X): mixed in at ${((1 - S.r) * 100).toFixed(0)} %, no pixel changed by more than 5/255`;
    return (S.mark ? `AI guess (Difix3D+, research-only, not filmed): ${pct} % of view marked magenta   r ${S.r.toFixed(2)}` : off) + tag +
           (S.mark ? "\nmagenta stripes = AI-generated, may be wrong" : "") + kinds + rpStatus();
  };

  addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || !S.parentOk) return;
    if (e.code === "KeyG") S.on = !S.on;
    else if (e.code === "KeyX") S.mark = !S.mark;
    else if (e.code === "KeyR" && armed) setOn(!R!.on);
  });
  o.api.guess = {
    set: (on: boolean, mark: boolean) => { if (S.parentOk) { S.on = !!on; S.mark = !!mark; } return { ...S }; },
    state: () => (R ? { ...S, repaint: { ...R } } : { ...S }),
    /** Draw through the two pictures even at r = 1 (the V0 check: the composite at r = 1 must equal the direct draw). With a second
     *  argument r is also pinned to that value while forced (forceComposite(true, 1) off the path: F inside the composite = today's F). */
    forceComposite: (b: boolean, r?: number) => { force = !!b; forceR = force && r !== undefined ? r : null; return force; },
    /** Draw one frame now through the same path as the loop (direct or composite); share measured now. Test hook. */
    drawNow: () => { if (!cam) return null; if (active(cam)) draw(cam, true); else renderer.render(threeScene, cam); return { ...S }; },
    /** n frames through the two-picture path in a tight loop (each finished by a 1-pixel readPixels), the camera turning 0.2 deg per
     *  frame about its up axis so both sorts keep working; returns ms per frame. Needs a valid layer and a drawn frame. */
    bench: (n: number) => {
      if (!S.parentOk || !cam) return NaN;
      const c = cam, q0 = c.quaternion.clone(), gl = renderer.getContext(), px = new Uint8Array(4);
      const t = performance.now();
      for (let k = 0; k < n; k++) { c.rotateOnWorldAxis(c.up, 0.0035); c.updateMatrixWorld(); updateR(c); draw(c); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
      const ms = (performance.now() - t) / n;
      c.quaternion.copy(q0); c.updateMatrixWorld();
      return ms;
    },
    // the repaint's test hooks: present only when ?repaint=1 armed it
    ...(R ? { repaint: {
      state: () => ({ ...R }),
      setOn,
      /** Ask for the current pose at the next frame without waiting the 400 ms rest. */
      now: () => { if (armed) nowFlag = true; return { ...R }; },
      /** Drop the held picture (and abort a request in flight); the rest timer starts again. */
      drop: () => { dropP(); skipKey = null; restSince = performance.now(); return { ...R }; },
    } } : {}),
  };
  // the guess keys on their own HUD line (REVIEW_2: appended to the long help line they were cut off at 1280 px)
  return { state: S, active, draw: (c) => draw(c), hud, help: () => (!S.parentOk ? "" : S.self ? "\nG repaint layer · X AI marking" + (armed ? " · R AI repaint on rest" : "") + " · nothing is drawn but the filmed model; H / C / T / B change it" : "\nG guess layer · X AI marking" + (armed ? " · R AI repaint on rest" : "") + " · the guess is drawn plain: H / C / T / B change the filmed picture only") };
}
