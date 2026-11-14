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

export interface GuessState { name: string; on: boolean; mark: boolean; r: number; kappa: number; share: number; composite: boolean; parentOk: boolean; error: string | null; [k: string]: unknown }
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

// The share readout's small target: only 0 / 1 per pixel is written there, so its colour handling does not matter.
const makeTarget = (w: number, h: number) => new THREE.WebGLRenderTarget(w, h, {
  type: THREE.UnsignedByteType, format: THREE.RGBAFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter,
  generateMipmaps: false, depthBuffer: false, stencilBuffer: false,
});
/** A copy of the canvas (RGBA8, nearest, no colour conversion): copyTexSubImage2D copies the canvas bytes as they are. */
const makeCopy = (w: number, h: number) => new THREE.FramebufferTexture(w, h);
/** Share as a percentage that never reads "0" while some pixel is counted (the 64 x 36 readout's smallest step is 0.04 %). */
export const pctText = (share: number) => (share > 0 && share < 0.005 ? "<1" : (share * 100).toFixed(0));

export async function initGuess(o: GuessInit): Promise<GuessLayer | null> {
  const name = o.q.get("guess");
  if (name === null) return null;
  const S: GuessState = { name, on: true, mark: true, r: 1, kappa: 0, share: 0, composite: false, parentOk: false, error: null };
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
  const centres = o.camPos.map((p) => [p.x, p.y, p.z]);

  // ---- the G picture: its own scene, its own SparkRenderer (own sort), the raster settings of F's ----
  const gScene = new THREE.Scene();
  let gSpark: SparkRenderer | null = null, gMesh: SplatMesh | null = null;
  const gLine = new THREE.Line(o.line.geometry, o.line.material);   // the filmed-path line is UI: drawn in both, so it is never "AI"
  if (S.parentOk) {
    gSpark = new SparkRenderer({ renderer, preBlurAmount: spark.preBlurAmount, blurAmount: spark.blurAmount, accumExtSplats: spark.accumExtSplats, sortRadial: spark.sortRadial });
    gScene.add(gSpark); gScene.add(gLine);
    gMesh = new SplatMesh({ url: gdir + (gs.file || "scene.spz"), extSplats: o.q.get("ext") === "1" });
    gScene.add(gMesh);
    // A guess .spz that does not load leaves the viewer drawing F with the layer off and the reason in the HUD (REVIEW_2: it used to
    // throw into main() and kill the whole viewer).
    try { await gMesh.initialized; } catch (e) { fail(`guess layer off: ${gdir}${gs.file || "scene.spz"} did not load (${String((e as Error)?.message ?? e).slice(0, 120)})`); }
    if (S.parentOk) {
      S.gSplats = gMesh.numSplats;
      if (Number(gs.splats) && gMesh.numSplats !== Number(gs.splats)) fail(`guess layer off: scene.spz has ${gMesh.numSplats} splats, scene.json says ${gs.splats}`);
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
    }
    const prev = renderer.getRenderTarget();
    renderer.setRenderTarget(null);
    try {
      gSpark!.preBlurAmount = spark.preBlurAmount; gSpark!.blurAmount = spark.blurAmount; gLine.visible = o.line.visible;
      renderer.render(gScene, camera); renderer.copyFramebufferToTexture(tG);       // G: the guess bundle, plain, on F's background
      renderer.render(threeScene, camera); renderer.copyFramebufferToTexture(tF);   // F: today's call, today's canvas, every mode included
    } finally { renderer.setRenderTarget(prev); }
  };
  const composite = (target: THREE.WebGLRenderTarget | null, maskMode: number) => {
    const u = mat.uniforms;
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
    const a = S.parentOk && S.on && (S.r < 1 || force);
    if (!a) { S.composite = false; S.share = 0; fresh = true; }   // no G on screen: 0 % is true; the next composite frame re-measures
    return a;
  };
  const hud = () => {
    const tag = S.label && S.label !== "plausible, unverified" ? `  [${S.label}]` : "";
    if (S.error) return S.error;
    if (!S.on) return "guess layer off (G)";
    if (S.r >= 1) return "AI guess: none here (on the filmed path)" + tag;
    const pct = pctText(S.share);
    // marking OFF never says "0 %": G is mixed in at weight 1 - r even where it changes no pixel by more than 5/255
    const off = S.share > 0 ? `AI guess shown, marking OFF (X): ${pct} % of view is AI-generated`
                            : `AI guess shown, marking OFF (X): mixed in at ${((1 - S.r) * 100).toFixed(0)} %, no pixel changed by more than 5/255`;
    return (S.mark ? `AI guess (Difix3D+, research-only, not filmed): ${pct} % of view marked magenta   r ${S.r.toFixed(2)}` : off) + tag +
           (S.mark ? "\nmagenta stripes = AI-generated, may be wrong" : "");
  };

  addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || !S.parentOk) return;
    if (e.code === "KeyG") S.on = !S.on;
    else if (e.code === "KeyX") S.mark = !S.mark;
  });
  o.api.guess = {
    set: (on: boolean, mark: boolean) => { if (S.parentOk) { S.on = !!on; S.mark = !!mark; } return { ...S }; },
    state: () => ({ ...S }),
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
  };
  // the guess keys on their own HUD line (REVIEW_2: appended to the long help line they were cut off at 1280 px)
  return { state: S, active, draw: (c) => draw(c), hud, help: () => (S.parentOk ? "\nG guess layer · X AI marking · the guess is drawn plain: H / C / T / B change the filmed picture only" : "") };
}
