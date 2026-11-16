import * as THREE from "three";
import { SparkRenderer, SplatMesh, dyno } from "@sparkjsdev/spark";
import { initGuess, refusal } from "./guess";   // the AI guess layer: does nothing without ?guess=NAME

// ---- honest-mode thresholds: PLACEHOLDERS, not calibrated (Stage 3 chooses them on VAL, docs/PLAN.md "Honesty-layer validity check").
// They live in scene.json `honest: {min_views, min_spread_deg}`; a bundle without the field gets these defaults. ----
const DEFAULT_MIN_VIEWS = 3;      // "not filmed" when fewer training cameras saw the splat
const DEFAULT_MIN_SPREAD_DEG = 5; // ...or when their viewing directions span less than this
// "soft" fade: a splat is fully drawn from SOFT_*[1] upward and not at all at or below SOFT_*[0] (angle between the filmed
// directions that saw it, and how many filmed cameras saw it).
// Set on the owner's clip 2026-11-12: the bright blobs beside the window were pieces seen by many cameras but all from within 10
// degrees of each other (hidden at spread >= 10, still there at spread >= 8; the number of cameras made no difference).
const SOFT_SPREAD_DEG: [number, number] = [10, 14];
const SOFT_VIEWS: [number, number] = [2, 5];
// "tidy" style: how many camera spacings off the filmed path the style starts, and where it is fully on
const TIDY_SPACINGS: [number, number] = [1, 4];
// Aim-aware part of the tidy style (2026-11-12, the owner's saved view: standing ON the path but turned 117 deg away from where
// the camera pointed there, everything was drawn and smeared). Each splat carries the mean direction it was filmed from
// (support_dir.bin) and the range of directions (spread). A splat looked at from outside that range fades out: fully drawn up
// to half the spread + AIM_MARGIN_DEG[0], gone at half the spread + AIM_MARGIN_DEG[1]. The strength follows the viewer's
// distance from the nearest filmed POSE (the F key's cost: camera spacings + degrees of aim / 10): 0 up to AIM_COST[0], full
// at AIM_COST[1], so at a filmed camera nothing changes. Set on one clip.
const AIM_MARGIN_DEG = [20, 45];
const AIM_COST = [0.5, 2];
// ... and only for pieces whose position was NOT pinned down: a piece filmed over AIM_PINNED_DEG[1] degrees or more is drawn
// from every side (20:30 the same day: the first version hid 95 to 97 % of the worktop at the owner's two saved views although
// it was filmed over a median 67 deg; drawn alone, the pinned pieces are coherent from the far side, sheet 33).
const AIM_PINNED_DEG = [30, 60];
// EVIDENCE fade (2026-11-13; bundles that carry evidence.bin, afterframe/export/evidence.py). Each piece stores how much the
// filmed cameras really drew it (looks, in steradians of blending weight). The viewer works out the footprint the piece asks for
// from where the eye is NOW (same unit) and its share of all the looks the piece ever got: share = footprint / (looks + footprint).
// A piece is fully drawn up to EV_SHARE[0] and gone at EV_SHARE[1] (0.1 = this one look would be a tenth of all its looks).
// With the style on, this REPLACES the soft rule, and the aim rule reads the evidence's own fan of directions and mean direction
// (?fade=old keeps the older pair, ?ev=lo,hi tries other limits). Scored on real held-out photos (runs/make/owner_tools/
// rating_eval.py, five hold-outs): catch - damage off the path 0.32 for evidence x aim-on-fan, 0.28 evidence alone, 0.19 the older pair.
const EV_SHARE = [0.1, 0.4];   // chosen 2026-11-13 by a rule fixed beforehand: best mean (catch - damage) on the two corner-clip hold-outs (0.31), not negative on the two older ones
const SNAP_ANGLE_DEG_PER_SPACING = 10; // F snaps to argmin( distance / spacing + angle between look directions[deg] / 10 ): 10 deg of turning costs one camera spacing
// ---- walking / snapping constants: PLACEHOLDERS (the step 17 report lists them) ----
const EXPLORE_FOV = 60;           // vertical degrees while exploring; snap animates to the photo's own fov
const BODY_RADIUS_SPACINGS = 0.4; // collision radius, in median camera spacings
const WALK_SPACINGS_PER_S = 3;    // walking speed, shift = x3
const STEP_FRAC = 0.35;           // the column starts this fraction of the eye height above the ground: lower things (grass, kerbs) are stepped over
const SNAP_S = 0.6, FADE_S = 0.4; // snap animation, photo cross-fade
// Honest treatment: a splat that is not supported becomes ONE flat neutral colour at its full opacity (no photo colour, no texture),
// so a region nobody filmed reads as a flat grey surface, not as a slightly greyer photo.
const NOT_FILMED_RGB: [number, number, number] = [0.5, 0.5, 0.5];

const hud = document.getElementById("hud")!;
const A: { fps: number; splats: number; mode: string; fadedShare: number; [k: string]: unknown } =
  { fps: 0, splats: 0, mode: "raw", fadedShare: 0 };
(window as any).__afterframe = A;

// ---- study mode (`study=1`, set only by the user test's own manifest): tells the explore page above this frame "ready" / "error" /
// "stop_key" and hides the readout line. Without `study=1` none of this runs. Messages go to the parent only, always to our own origin. ----
const STUDY = new URLSearchParams(location.search).get("study") === "1";
const studyPosted = { ready: false, error: false };
const studyPost = (m: { type: string; reason?: string }) => { if (STUDY && parent !== window) parent.postMessage(m, location.origin); };
const studyError = (reason: string) => {
  if (!STUDY || studyPosted.error) return;
  studyPosted.error = true; (window as any).__afterframe.studyError = reason;
  studyPost({ type: "error", reason: reason.slice(0, 200) });
};

async function main() {
  const q = new URLSearchParams(location.search);
  const dir = "/" + (q.get("bundle") || "bundle") + "/";
  const sceneRes = await fetch(dir + "scene.json");
  if (STUDY && !sceneRes.ok) throw new Error("scene.json: HTTP " + sceneRes.status);
  const scene = await sceneRes.json();
  if (scene.kind === "guess") throw new Error(refusal(scene));   // a guess bundle never opens as the faithful picture
  let minViews: number = scene.honest?.min_views ?? DEFAULT_MIN_VIEWS;
  let minSpread: number = scene.honest?.min_spread_deg ?? DEFAULT_MIN_SPREAD_DEG;
  A.minViews = minViews; A.minSpread = minSpread;
  const sup = new Uint8Array(await (await fetch(dir + "support.bin")).arrayBuffer());
  const N: number = scene.splats;
  if (sup.length !== 2 * N) throw new Error(`support.bin ${sup.length} != 2*${N}`);

  const renderer = new THREE.WebGLRenderer({ antialias: false });
  // Draw at the screen's own pixel density (capped at 2: four times the pixels of 1). Before 2026-11-12 this was always 1, so on a
  // high-density screen the picture was drawn at half size and stretched. The study viewer keeps 1 (its speed bars were set at 1);
  // ?pr= overrides either way.
  const pixelRatio = Number(q.get("pr") || (STUDY ? 1 : Math.min(window.devicePixelRatio || 1, 2)));
  renderer.setPixelRatio(pixelRatio);
  renderer.setSize(innerWidth, innerHeight);
  document.body.appendChild(renderer.domElement);
  renderer.domElement.addEventListener("webglcontextlost", () => studyError("WebGL context lost"));
  // How the scene was trained decides how its splats must be drawn. The library's default (blurAmount 0.3: blur WITH an opacity
  // cut) is for scenes trained with anti-aliasing. Ours are trained the classic way (0.3 px^2 added to every footprint, opacity
  // untouched), which is preBlurAmount 0.3. With the default the owner's scene came out 6.6 levels of 255 too dark in its bright
  // third against a direct render of the same model (2026-11-12). scene.json `raster` says which; ?blur=aa|classic|fixed overrides
  // (fixed = classic with the padding left at 0.3 screen pixels, see syncPad below).
  const qBlur = q.get("blur");
  const drawAA = qBlur === "aa" || (qBlur !== "classic" && qBlur !== "fixed" && scene.raster === "antialiased");
  // Draw order (2026-11-12, "fix the walls"). The trainer blends splats in order of depth along the view axis; the library's default
  // orders them by distance from the eye. On a scene whose walls are one tight layer of splats the two orders disagree away from
  // the picture's centre and plain surfaces came out with pastel streaks: five cameras against the real frame 8.6 -> 6.0 levels of
  // 255 for the solid-wall build, 6.3 -> 5.4 for the first build. So: the trainer's order, except in the study viewer (its
  // settings are fixed with the study); ?sort=radial|z overrides. ?ext=1 keeps splat centres at full precision in the library
  // (default: 16-bit floats): a further 0.2, twice the splat memory, so opt-in.
  // X23 adoption (2026-11-15): ext defaults ON (and file defaults to scene.ply, below); ?ext=0 and ?file=spz give the old behaviour
  // exactly. The study viewer (?study=1) keeps the old defaults: its settings are fixed with the study.
  const qExtRaw = q.get("ext");
  const qExt = qExtRaw === null ? !STUDY : qExtRaw === "1", qSort = q.get("sort");
  const qSortZ = qSort === "z" || (qSort !== "radial" && !STUDY);
  // Test switches (2026-11-15, viewer parity): ?stddev= ?maxpx= ?minalpha= set the library's footprint cut-offs (maxStdDev,
  // maxPixelRadius, minAlpha). Absent = the library's own defaults (sqrt 8 sigma, 512 px, 0.5/255), exactly as before.
  // ?clipxy= (X23 addendum 3) sets clipXY: the library does not draw a piece centred more than (clipXY - 1) of the half-picture
  // outside the view (default 1.4). Absent = the library's value.
  const qNum = (k: string) => { const v = q.get(k); return v !== null && v !== "" && Number.isFinite(Number(v)) ? Number(v) : undefined; };
  const cut: { maxStdDev?: number; maxPixelRadius?: number; minAlpha?: number; clipXY?: number } = {};
  if (qNum("stddev") !== undefined) cut.maxStdDev = qNum("stddev");
  if (qNum("maxpx") !== undefined) cut.maxPixelRadius = qNum("maxpx");
  if (qNum("minalpha") !== undefined) cut.minAlpha = qNum("minalpha");
  if (qNum("clipxy") !== undefined) cut.clipXY = qNum("clipxy");
  const spark = new SparkRenderer({ renderer, preBlurAmount: drawAA ? 0.0 : 0.3, blurAmount: drawAA ? 0.3 : 0.0,
                                    accumExtSplats: qExt, sortRadial: !qSortZ, ...cut });
  A.cut = { maxStdDev: spark.maxStdDev, maxPixelRadius: spark.maxPixelRadius, minAlpha: spark.minAlpha, clipXY: spark.clipXY };
  A.raster = drawAA ? "antialiased" : "classic"; A.ext = qExt; A.sort = qSortZ ? "z" : "radial";
  const threeScene = new THREE.Scene();
  threeScene.add(spark);
  const camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.02, 500);
  // The classic padding is 0.3 px^2 in TRAINING pixels. On screen the same padding is 0.3 * (screen focal / training focal)^2:
  // drawn larger than the training frames a fixed 0.3 leaves thin splats too thin (dimmer picture), drawn smaller it fattens them.
  const fTrain: number = Number(scene.K?.[1]?.[1]) || 0;
  const bufSize = new THREE.Vector2();
  const syncPad = () => {
    if (drawAA || qBlur === "fixed" || !fTrain) return;
    const fScreen = 0.5 * renderer.getDrawingBufferSize(bufSize).y / Math.tan(THREE.MathUtils.degToRad(camera.fov) / 2);
    spark.preBlurAmount = 0.3 * (fScreen / fTrain) ** 2;
    A.pad = spark.preBlurAmount;
  };
  threeScene.onBeforeRender = syncPad;
  const up = new THREE.Vector3(...(scene.up as [number, number, number])).normalize();
  camera.up.copy(up);
  let applyExact: () => void = () => { /* replaced below by the viewer-parity test hook */ };
  let afterRender: (() => void) | null = null;   // test hook (viewer parity, frame probe): null unless a test sets it
  addEventListener("resize", () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });

  // ---- per-splat support texture: RG8UI, texel (i % W, i / W) = (n_views, spread_deg) ----
  const TW = 2048, TH = Math.ceil(N / TW);
  const tex = new Uint8Array(TW * TH * 2);
  for (let i = 0; i < N; i++) { tex[2 * i] = sup[i]; tex[2 * i + 1] = sup[N + i]; }
  const supportTex = new THREE.DataTexture(tex, TW, TH, THREE.RGIntegerFormat, THREE.UnsignedByteType);
  supportTex.internalFormat = "RG8UI";
  supportTex.minFilter = supportTex.magFilter = THREE.NearestFilter;
  supportTex.needsUpdate = true;
  // each splat's mean filmed direction (3 bytes per splat, 128 = 0); bundles built before 2026-11-12 have no such file
  let dirBytes: Uint8Array | null = null;
  try { const r = await fetch(dir + "support_dir.bin"); if (r.ok) { const b = new Uint8Array(await r.arrayBuffer()); if (b.length === 3 * N) dirBytes = b; } } catch { /* no file: the style stays position-only */ }
  const dtex = new Uint8Array(TW * TH * 4).fill(128);
  if (dirBytes) for (let i = 0; i < N; i++) { dtex[4 * i] = dirBytes[3 * i]; dtex[4 * i + 1] = dirBytes[3 * i + 1]; dtex[4 * i + 2] = dirBytes[3 * i + 2]; }
  const dirTex = new THREE.DataTexture(dtex, TW, TH, THREE.RGBAIntegerFormat, THREE.UnsignedByteType);
  dirTex.internalFormat = "RGBA8UI";
  dirTex.minFilter = dirTex.magFilter = THREE.NearestFilter;
  dirTex.needsUpdate = true;
  const aimAvail = dirBytes !== null; A.aimAvail = aimAvail;
  let evBytes: Uint8Array | null = null;
  if ((scene as any).evidence?.file) try { const r = await fetch(dir + (scene as any).evidence.file); if (r.ok) { const b = new Uint8Array(await r.arrayBuffer()); if (b.length === 2 * N || b.length === 6 * N) evBytes = b; } } catch { /* no file: the older fade stays */ }
  const etex = new Uint8Array(TW * TH * 2);
  if (evBytes) for (let i = 0; i < N; i++) { etex[2 * i] = evBytes[i]; etex[2 * i + 1] = evBytes[N + i]; }   // (looks code, misfit)
  const evTex = new THREE.DataTexture(etex, TW, TH, THREE.RGIntegerFormat, THREE.UnsignedByteType);
  evTex.internalFormat = "RG8UI";
  evTex.minFilter = evTex.magFilter = THREE.NearestFilter;
  evTex.needsUpdate = true;
  const evAvail = evBytes !== null && q.get("fade") !== "old"; A.evAvail = evAvail;
  // the 6-byte form also holds the fan of directions the piece was drawn from and its mean direction: the aim rule then reads
  // those (in the direction texture: xyz, fan in the 4th channel) in place of support.bin's range and support_dir.bin
  const evFan = evAvail && evBytes!.length === 6 * N; A.evFan = evFan;
  if (evFan) { for (let i = 0; i < N; i++) { dtex[4 * i] = evBytes![3 * N + 3 * i]; dtex[4 * i + 1] = evBytes![3 * N + 3 * i + 1]; dtex[4 * i + 2] = evBytes![3 * N + 3 * i + 2]; dtex[4 * i + 3] = evBytes![2 * N + i]; } dirTex.needsUpdate = true; }
  const qEv = (q.get("ev") || "").split(",").map(Number);
  const evShare = qEv.length === 2 && qEv.every(Number.isFinite) ? qEv : EV_SHARE;
  const qAimM = (q.get("aimm") || "").split(",").map(Number);
  const aimMargin = qAimM.length === 2 && qAimM.every(Number.isFinite) ? qAimM : AIM_MARGIN_DEG;
  const qAimP = (q.get("aimp") || "").split(",").map(Number);
  const aimPinned = qAimP.length === 2 && qAimP.every(Number.isFinite) ? qAimP : AIM_PINNED_DEG;

  const honest = dyno.dynoFloat(0, "honest");
  const clean = dyno.dynoFloat(0, "clean");   // 1 = weak splats are not drawn (view "clean"); nothing is added in their place
  // "soft" (2026-11-12): how strongly weakly seen splats are faded out, 0..1. Unlike "clean" it is graded, so thinly seen
  // matter dissolves into the black background instead of leaving hard-edged holes.
  const softU = dyno.dynoFloat(0, "soft");
  const minViewsU = dyno.dynoFloat(minViews, "minViews");
  const minSpreadU = dyno.dynoFloat(minSpread, "minSpread");
  // debug render modes (API only): 0 none, 1 weak splats magenta + rest unchanged, 2 only weak splats drawn, 3 classify: weak red / strong blue
  const debugU = dyno.dynoFloat(0, "debugMode");
  const sampler = new dyno.DynoUsampler2D({ key: "supportTex", value: supportTex });
  const dirSampler = new dyno.DynoUsampler2D({ key: "dirTex", value: dirTex });
  const aimU = dyno.dynoFloat(0, "aim");                        // 0..1 strength of the aim-aware fade
  const evU = dyno.dynoFloat(0, "evStrength");                  // 0..1 strength of the evidence fade
  const evSampler = new dyno.DynoUsampler2D({ key: "evTex", value: evTex });
  const eyeU = dyno.dynoVec3(new THREE.Vector3(), "eye");       // the viewer's position (the scene has no transform of its own)
  const F = (x: number) => dyno.dynoConst("float", x);
  const modifier = dyno.dynoBlock({ gsplat: dyno.Gsplat }, { gsplat: dyno.Gsplat }, ({ gsplat }) => {
    const parts = dyno.splitGsplat(gsplat!);
    const idx = parts.outputs.index;
    const W = dyno.dynoConst("int", TW);
    const xy = dyno.combine({ vectorType: "ivec2", x: dyno.imod(idx, W), y: dyno.div(idx, W) });
    const s = dyno.texelFetch(sampler, xy); // uvec4: (n_views, spread_deg, 0, 1)
    const sp4 = dyno.split(s);
    const nv = dyno.float(sp4.outputs.x);
    const sd = dyno.float(sp4.outputs.y);
    const weak = dyno.or(dyno.lessThan(nv, minViewsU), dyno.lessThan(sd, minSpreadU));
    const weakF = dyno.select(weak, F(1), F(0));
    const fade = dyno.mul(weakF, honest); // 1 for weak splats in honest mode, else 0
    const grey = dyno.dynoConst("vec3", new THREE.Vector3(...NOT_FILMED_RGB));
    const isDbg = (k: number) => dyno.select(dyno.lessThan(dyno.abs(dyno.sub(debugU, F(k))), F(0.5)), F(1), F(0));
    const c = (x: number, y: number, z: number) => dyno.dynoConst("vec3", new THREE.Vector3(x, y, z));
    let rgb = dyno.mix(parts.outputs.rgb, grey, fade);
    rgb = dyno.mix(rgb, parts.outputs.rgb, isDbg(2));                       // mode 2: natural colours
    rgb = dyno.mix(rgb, dyno.mix(parts.outputs.rgb, c(1, 0, 1), weakF), isDbg(1)); // mode 1: weak -> magenta
    rgb = dyno.mix(rgb, dyno.mix(c(0, 0, 1), c(1, 0, 0), weakF), isDbg(3));        // mode 3: weak red, strong blue
    const keep = dyno.mix(F(1), dyno.sub(F(1), weakF), isDbg(2));           // mode 2: strong splats get opacity 0
    const conf = dyno.mul(dyno.smoothstep(F(SOFT_SPREAD_DEG[0]), F(SOFT_SPREAD_DEG[1]), sd), dyno.smoothstep(F(SOFT_VIEWS[0]), F(SOFT_VIEWS[1]), nv));
    const softKeep = dyno.mix(F(1), conf, softU);
    const d4 = dyno.split(dyno.texelFetch(dirSampler, xy));     // uvec4: mean filmed direction, each axis as 127 * v + 128
    const ax = (v: any) => dyno.div(dyno.sub(dyno.float(v), F(128)), F(127));
    const mdir = dyno.combine({ vectorType: "vec3", x: ax(d4.outputs.x), y: ax(d4.outputs.y), z: ax(d4.outputs.z) });
    const ray = dyno.normalize(dyno.sub(parts.outputs.center, eyeU));
    const ang = dyno.degrees(dyno.acos(dyno.clamp(dyno.dot(ray, mdir), F(-1), F(1))));
    const sdAim = evFan ? dyno.float(d4.outputs.w) : sd;        // direction range the aim rule reads: the evidence fan when the bundle has it
    const half = dyno.mul(sdAim, F(0.5));
    const offRange = dyno.smoothstep(dyno.add(half, F(aimMargin[0])), dyno.add(half, F(aimMargin[1])), ang);   // 1 = looked at from outside its filmed range
    const unpinned = dyno.sub(F(1), dyno.smoothstep(F(aimPinned[0]), F(aimPinned[1]), sdAim));                    // 1 = its position was never pinned down
    const aimKeep = dyno.sub(F(1), dyno.mul(offRange, unpinned));
    // evidence fade: looks (steradians) from the code, the footprint asked for now = 2 pi (o - 1/255) |S* r| / d^2 with r the ray
    // in the piece's own axes and S* = (sy sz, sx sz, sx sy) (no division: a flat piece has one scale of 0); evidence.py, footprint_sr
    const e4 = dyno.split(dyno.texelFetch(evSampler, xy));
    const code = dyno.float(e4.outputs.x);
    const looksSr = dyno.mul(dyno.step(F(0.5), code), dyno.mul(F(1e-9), dyno.exp2(dyno.div(dyno.sub(code, F(1)), F(6)))));
    const toC = dyno.sub(parts.outputs.center, eyeU);
    const d2 = dyno.max(dyno.dot(toC, toC), F(1e-12));
    const qs = dyno.split(parts.outputs.quaternion);
    const conj = dyno.combine({ vectorType: "vec4", x: dyno.neg(qs.outputs.x), y: dyno.neg(qs.outputs.y), z: dyno.neg(qs.outputs.z), w: qs.outputs.w });
    const rl = dyno.split(dyno.transformDir(ray, { rotate: conj }));
    const ss = dyno.split(parts.outputs.scales);
    const t1 = dyno.mul(rl.outputs.x, dyno.mul(ss.outputs.y, ss.outputs.z)), t2 = dyno.mul(rl.outputs.y, dyno.mul(ss.outputs.x, ss.outputs.z)), t3 = dyno.mul(rl.outputs.z, dyno.mul(ss.outputs.x, ss.outputs.y));
    const area = dyno.sqrt(dyno.add(dyno.add(dyno.mul(t1, t1), dyno.mul(t2, t2)), dyno.mul(t3, t3)));
    const fp = dyno.div(dyno.mul(dyno.mul(F(2 * Math.PI), dyno.max(dyno.sub(parts.outputs.opacity, F(1 / 255)), F(0))), area), d2);
    const share = dyno.div(fp, dyno.max(dyno.add(looksSr, fp), F(1e-30)));
    const evKeep = dyno.sub(F(1), dyno.smoothstep(F(evShare[0]), F(evShare[1]), share));
    const opacity = dyno.mul(dyno.mul(dyno.mul(dyno.mul(dyno.mul(parts.outputs.opacity, keep), dyno.sub(F(1), dyno.mul(weakF, clean))), softKeep), dyno.mix(F(1), aimKeep, aimU)), dyno.mix(F(1), evKeep, evU));
    return { gsplat: dyno.combineGsplat({ gsplat: gsplat!, rgb, opacity }) };
  });

  // Which file: default scene.ply (the unquantised pieces; X23 arm B2). ?file=spz = the compressed file. A bundle without a scene.ply
  // falls back to scene.spz (existence check: 4 bytes of the ply header, because the dev server answers a missing file with the page).
  const fileRaw = q.get("file");
  const hasPly = await fetch(dir + "scene.ply", { headers: { Range: "bytes=0-3" } })
    .then(async (r) => r.ok && new TextDecoder().decode((await r.arrayBuffer()).slice(0, 3)) === "ply", () => false);
  const splatFile = (fileRaw === "ply" || (fileRaw === null && !STUDY)) && hasPly ? "scene.ply" : "scene.spz";
  A.splatFile = splatFile; A.splatFileFallback = (fileRaw === "ply" || (fileRaw === null && !STUDY)) && !hasPly;
  const mesh = new SplatMesh({ url: dir + splatFile, objectModifier: modifier, extSplats: qExt });
  mesh.objectModifier = modifier;
  mesh.enableViewToObject = true;   // redo the per-splat pass when the view moves (the aim-aware fade depends on it)
  mesh.updateGenerator();
  threeScene.add(mesh);
  await mesh.initialized;
  A.splats = mesh.numSplats;
  A.nBundle = N;
  // test switches: ?soft=0..1 fixes the fade strength, ?sh=0..3 caps the view-dependent colour terms that are drawn
  if (q.get("soft") !== null) { softU.value = Number(q.get("soft")); mesh.updateGenerator(); }
  if (q.get("sh") !== null) mesh.maxSh = Number(q.get("sh"));
  A.soft = softU.value; A.maxSh = mesh.maxSh;
  let faded = 0;
  const countWeak = () => { let n = 0; for (let i = 0; i < N; i++) if (sup[i] < minViews || sup[N + i] < minSpread) n++; return n / N; };
  A.fadedShare = countWeak();

  // order check: Spark's splat i must be the PLY record i (support.bin is in PLY order)
  if (hasPly) {
  const head = new Uint8Array(await (await fetch(dir + "scene.ply", { headers: { Range: "bytes=0-4095" } })).arrayBuffer());
  const hdrEnd = new TextDecoder().decode(head).indexOf("end_header\n") + 11;
  const nProps = (new TextDecoder().decode(head.slice(0, hdrEnd)).match(/property float/g) || []).length;
  const stride = nProps * 4;
  let maxErr = 0;
  for (const i of [0, 1, 1000, 123456, N - 1]) {
    const r = await (await fetch(dir + "scene.ply", { headers: { Range: `bytes=${hdrEnd + i * stride}-${hdrEnd + i * stride + 11}` } })).arrayBuffer();
    const f = new Float32Array(r.slice(0, 12));
    const c = (mesh.packedSplats ?? mesh.extSplats)!.getSplat(i).center;
    maxErr = Math.max(maxErr, Math.abs(c.x - f[0]), Math.abs(c.y - f[1]), Math.abs(c.z - f[2]));
  }
  A.orderCheckMaxErr = maxErr;
  } else A.orderCheckMaxErr = null;   // no scene.ply to check the order against

  // ---- filmed path as a line + camera ----
  const c2w = (m: number[][]) => new THREE.Matrix4().set(...(m.flat() as [number, number, number, number, number, number, number, number, number, number, number, number, number, number, number, number]));
  const flip = new THREE.Matrix4().makeScale(1, -1, -1); // colmap camera (y down, z fwd) -> three camera (y up, -z fwd)
  const camPos = (scene.cameras as { c2w: number[][] }[]).map((c) => new THREE.Vector3().setFromMatrixPosition(c2w(c.c2w)));
  const camQuat = (scene.cameras as { c2w: number[][] }[]).map((c) => { const q = new THREE.Quaternion(); c2w(c.c2w).multiply(flip).decompose(new THREE.Vector3(), q, new THREE.Vector3()); return q; });
  const pts = camPos;
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xffd400 }));
  threeScene.add(line);
  const fovPhoto = 2 * Math.atan(scene.image.height / 2 / scene.K[1][1]) * 180 / Math.PI;
  // A scene built from several sources has one lens per source (every picture is written at the same size, the focal differs):
  // snapping to a filmed camera must use THAT camera's lens. Before 2026-11-12 the first camera's was used for all of them, and a
  // photo camera of the clip-plus-photos scene came out 40 levels of 255 from its own picture.
  const fovOf = (i: number) => { const f = Number(scene.cameras?.[i]?.K?.[1]?.[1]); return f > 0 ? 2 * Math.atan(scene.image.height / 2 / f) * 180 / Math.PI : fovPhoto; };
  const qFov = q.get("fov");   // ?fov=photo = explore at the footage's own angle; ?fov=20..100 = that angle; default EXPLORE_FOV
  const exploreFov = STUDY ? EXPLORE_FOV : qFov === "photo" ? fovPhoto : (Number(qFov) >= 20 && Number(qFov) <= 100) ? Number(qFov) : EXPLORE_FOV;
  camera.fov = exploreFov; camera.updateProjectionMatrix();
  const setFov = (f: number) => { camera.fov = f; camera.updateProjectionMatrix(); };

  // ---- constants from the bundle (placeholders are named in docs/ and the step report) ----
  const spacing: number = scene.median_spacing;
  // Round 3: `walk === false` (no floor found under the filmed path, or an eye plane outside the grid) = fly only, with a notice.
  // Older bundles have no `walk` field and keep walking.
  const canWalk: boolean = scene.walk !== false && scene.ground_height != null && scene.eye_height != null;
  const eyeH: number = canWalk ? scene.eye_height : 0, groundH: number = canWalk ? scene.ground_height : 0;
  const planeH = groundH + eyeH; // height along `up` of the walking eye plane
  const R = BODY_RADIUS_SPACINGS * spacing;
  const WALK_SPEED = WALK_SPACINGS_PER_S * spacing;
  const col = scene.collision;
  const grid = new Uint8Array(await (await fetch(dir + col.file)).arrayBuffer());
  const [nx, ny, nz] = col.shape as number[];
  const org = new THREE.Vector3(...(col.origin as [number, number, number])), cell: number = col.cell;
  const solid = (ix: number, iy: number, iz: number) => {
    if (ix < 0 || iy < 0 || iz < 0 || ix >= nx || iy >= ny || iz >= nz) return false;
    const k = (ix * ny + iy) * nz + iz; return ((grid[k >> 3] >> (k & 7)) & 1) === 1;
  };
  const hOf = (p: THREE.Vector3) => p.dot(up);

  // ---- movement state ----
  const ypr = {
    yaw: 0, pitch: 0, right: new THREE.Vector3(), fwd0: new THREE.Vector3(),
    basis() {
      this.right.set(1, 0, 0); if (Math.abs(up.dot(this.right)) > 0.9) this.right.set(0, 0, 1);
      this.right.addScaledVector(up, -up.dot(this.right)).normalize(); this.fwd0.crossVectors(up, this.right).normalize();
    },
    sync() { // derive yaw/pitch from the camera's current look direction
      this.basis(); const f = new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
      this.pitch = Math.asin(THREE.MathUtils.clamp(f.dot(up), -1, 1));
      const h = f.addScaledVector(up, -f.dot(up)).normalize();
      this.yaw = Math.atan2(h.dot(this.right), h.dot(this.fwd0));
    },
    heading() { return this.fwd0.clone().multiplyScalar(Math.cos(this.yaw)).addScaledVector(this.right, Math.sin(this.yaw)); },
    apply() {
      const f = this.heading().multiplyScalar(Math.cos(this.pitch)).addScaledVector(up, Math.sin(this.pitch));
      camera.lookAt(camera.position.clone().add(f));
    },
  };
  ypr.basis();
  const setCamera = (m: number[][], offUp = 0) => {
    const M = c2w(m).multiply(flip);
    M.decompose(camera.position, camera.quaternion, new THREE.Vector3());
    camera.position.addScaledVector(up, offUp);
    ypr.sync();
  };

  let moveMode: "walk" | "fly" = canWalk ? "walk" : "fly";
  const notice = document.createElement("div");
  notice.id = "notice";
  notice.style.cssText = "position:fixed;left:50%;bottom:14px;transform:translateX(-50%);z-index:2;font:13px/1.4 ui-monospace,monospace;color:#e8e8e8;background:#0009;padding:5px 12px;border-radius:4px;pointer-events:none";
  notice.textContent = canWalk ? "" : "No floor was filmed here: flying";
  notice.style.display = canWalk ? "none" : "block";
  document.body.appendChild(notice);
  let simClock = 0, lastCollide = -1e9;
  // vertical column of spheres from step height above ground to just above the eye: low things are stepped over
  const sphereH: number[] = [];
  for (let h = groundH + STEP_FRAC * eyeH + R; h < planeH + R; h += 0.6 * R) sphereH.push(h);
  sphereH.push(planeH);
  const tmp = new THREE.Vector3(), cp = new THREE.Vector3(), v = new THREE.Vector3();
  /** Push `pos` (horizontal, on the walking plane) out of solid cells; returns true if it moved. */
  const pushOut = (pos: THREE.Vector3): boolean => {
    let hit = false;
    for (let it = 0; it < 4; it++) {
      let moved = false;
      for (const h of sphereH) {
        tmp.copy(pos).addScaledVector(up, h - hOf(pos)); // same horizontal position, height h
        const i0 = Math.floor((tmp.x - R - org.x) / cell), i1 = Math.floor((tmp.x + R - org.x) / cell);
        const j0 = Math.floor((tmp.y - R - org.y) / cell), j1 = Math.floor((tmp.y + R - org.y) / cell);
        const k0 = Math.floor((tmp.z - R - org.z) / cell), k1 = Math.floor((tmp.z + R - org.z) / cell);
        for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) for (let k = k0; k <= k1; k++) {
          if (!solid(i, j, k)) continue;
          cp.set(Math.min(Math.max(tmp.x, org.x + i * cell), org.x + (i + 1) * cell),
                 Math.min(Math.max(tmp.y, org.y + j * cell), org.y + (j + 1) * cell),
                 Math.min(Math.max(tmp.z, org.z + k * cell), org.z + (k + 1) * cell));
          v.copy(tmp).sub(cp);
          const dy = v.dot(up);
          v.addScaledVector(up, -dy); // horizontal part
          const hl = v.length(), hr2 = R * R - dy * dy;
          if (hr2 <= 0) continue;
          const hr = Math.sqrt(hr2);
          if (hl >= hr) continue;
          if (hl < 1e-6) { // centre inside the cell column: push back along the way we came is unknown; use away-from-cell-centre
            v.set(org.x + (i + .5) * cell, org.y + (j + .5) * cell, org.z + (k + .5) * cell).sub(tmp); v.addScaledVector(up, -v.dot(up));
            if (v.lengthSq() < 1e-12) continue;
            v.normalize().multiplyScalar(-1); pos.addScaledVector(v, hr);
          } else pos.addScaledVector(v, (hr - hl) / hl);
          moved = true; hit = true;
        }
      }
      if (!moved) break;
    }
    return hit;
  };
  /** Move on the walking plane by `delta`, sub-stepped so it cannot tunnel; slides along walls. */
  const walkMove = (delta: THREE.Vector3) => {
    const n = Math.max(1, Math.ceil(delta.length() / (0.25 * R)));
    const d = delta.clone().divideScalar(n);
    for (let s = 0; s < n; s++) { camera.position.add(d); if (pushOut(camera.position)) lastCollide = simClock; }
    camera.position.addScaledVector(up, planeH - hOf(camera.position));
  };

  // ---- photo overlay + snap ----
  const photo = document.getElementById("photo") as HTMLImageElement;
  let snapped = false, snapIdx = -1, photoAlpha = 0, photoTarget = 0, photoForce: number | null = null;
  let anim: { t: number; dur: number; p0: THREE.Vector3; q0: THREE.Quaternion; f0: number; p1: THREE.Vector3; q1: THREE.Quaternion; f1: number; then?: () => void } | null = null;
  const nearest = (p: THREE.Vector3) => { let b = 0, bd = 1e30; camPos.forEach((c, i) => { const d = c.distanceToSquared(p); if (d < bd) { bd = d; b = i; } }); return { i: b, d: Math.sqrt(bd) }; };
  const layoutPhoto = () => { const h = innerHeight, w = h * (scene.image.width / scene.image.height); photo.style.height = h + "px"; photo.style.width = w + "px"; photo.style.left = (innerWidth - w) / 2 + "px"; };
  layoutPhoto(); addEventListener("resize", layoutPhoto);
  const photoRect = () => { const h = innerHeight, w = h * (scene.image.width / scene.image.height); return { x: (innerWidth - w) / 2, y: 0, w, h }; };
  const showPhoto = async (i: number) => {
    const name = String(i).padStart(4, "0") + ".jpg";
    if (!photo.src.endsWith(name)) { photo.src = dir + "frames/" + name; try { await photo.decode(); } catch { /* shown anyway */ } }
    photoTarget = 1;
  };
  const startAnim = (i: number, instant: boolean) => {
    snapped = true; snapIdx = i; photoTarget = 0;
    const done = () => { camera.position.copy(camPos[i]); camera.quaternion.copy(camQuat[i]); setFov(fovOf(i)); showPhoto(i); };
    if (instant) { anim = null; done(); photoAlpha = 0; return; }
    anim = { t: 0, dur: SNAP_S, p0: camera.position.clone(), q0: camera.quaternion.clone(), f0: camera.fov, p1: camPos[i].clone(), q1: camQuat[i].clone(), f1: fovOf(i), then: () => showPhoto(i) };
  };
  // "nearest filmed camera" for F: one formula, position AND viewing direction:
  //   cost(i) = |p - c_i| / median_spacing + angle(look, look_i)[deg] / 10 (SNAP_ANGLE_DEG_PER_SPACING) ; F picks the argmin.
  const camFwd = camQuat.map((qq) => new THREE.Vector3(0, 0, -1).applyQuaternion(qq));
  const nearestFilmed = (p: THREE.Vector3, look: THREE.Vector3) => {
    let b = 0, bc = 1e30;
    for (let i = 0; i < camPos.length; i++) {
      const ang = Math.acos(THREE.MathUtils.clamp(look.dot(camFwd[i]), -1, 1)) * 180 / Math.PI;
      const cost = camPos[i].distanceTo(p) / spacing + ang / SNAP_ANGLE_DEG_PER_SPACING;
      if (cost < bc) { bc = cost; b = i; }
    }
    return { i: b, cost: bc };
  };
  const lookDir = () => new THREE.Vector3(0, 0, -1).applyQuaternion(camera.quaternion);
  const snap = (i?: number, instant = false) => { const k = i ?? nearestFilmed(camera.position, lookDir()).i; startAnim(k, instant); return k; };
  const step = (d: number) => { const k = THREE.MathUtils.clamp((snapped ? snapIdx : nearestFilmed(camera.position, lookDir()).i) + d, 0, camPos.length - 1); startAnim(k, false); return k; };
  const unsnap = () => {
    if (!snapped) return;
    snapped = false; anim = null; photoTarget = 0;
    setFov(exploreFov); ypr.sync();
    if (moveMode === "walk") camera.position.addScaledVector(up, planeH - hOf(camera.position));
  };
  const setModeMove = (m: "walk" | "fly") => { if (m === "walk" && !canWalk) m = "fly"; moveMode = m; if (m === "walk") camera.position.addScaledVector(up, planeH - hOf(camera.position)); };
  const teleport = (p: number[], yaw: number, pitch: number) => {
    unsnap(); camera.position.set(p[0], p[1], p[2]); ypr.yaw = yaw; ypr.pitch = pitch;
    if (moveMode === "walk") { camera.position.addScaledVector(up, planeH - hOf(camera.position)); pushOut(camera.position); }
    ypr.apply();
  };

  const MOVE_KEYS = ["KeyW", "KeyA", "KeyS", "KeyD", "KeyQ", "KeyE", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight"];
  const keys = new Set<string>();
  const setMode = (m: string) => {
    A.mode = m; honest.value = m === "honest" ? 1 : 0; clean.value = m === "clean" ? 1 : 0;
    renderer.setClearColor(m === "clean" ? new THREE.Color(...NOT_FILMED_RGB) : new THREE.Color(0, 0, 0), 1);   // clean: empty space = the "not filmed" colour
    mesh.updateGenerator();
  };
  const setDebug = (k: number) => { debugU.value = k; mesh.updateGenerator(); };
  const setRule = (mv: number, ms: number) => { minViews = mv; minSpread = ms; minViewsU.value = mv; minSpreadU.value = ms; A.fadedShare = countWeak(); mesh.updateGenerator(); };
  addEventListener("keydown", (e) => {
    if (STUDY && e.ctrlKey && e.shiftKey && !e.altKey && !e.metaKey && e.code === "KeyP") { e.preventDefault(); studyPost({ type: "stop_key" }); return; }
    keys.add(e.code);
    if (e.code === "KeyH") setMode(A.mode === "raw" ? "honest" : "raw");
    else if (e.code === "KeyC" && !STUDY) setMode(A.mode === "clean" ? "raw" : "clean");
    else if (e.code === "KeyM") setModeMove(moveMode === "walk" ? "fly" : "walk");
    else if (e.code === "KeyF") snap();
    else if (e.code === "BracketLeft") step(-1);
    else if (e.code === "BracketRight") step(1);
    else if (MOVE_KEYS.includes(e.code)) unsnap();
  });
  addEventListener("keyup", (e) => keys.delete(e.code));
  let drag = false;
  renderer.domElement.addEventListener("pointerdown", () => (drag = true));
  addEventListener("pointerup", () => (drag = false));
  addEventListener("pointermove", (e) => { if (!drag) return; unsnap(); ypr.yaw -= e.movementX * 0.004; ypr.pitch = THREE.MathUtils.clamp(ypr.pitch - e.movementY * 0.004, -1.5, 1.5); });

  const fwd = new THREE.Vector3(), side = new THREE.Vector3(), mv = new THREE.Vector3();
  /** One simulation step: dt seconds with the given held keys. Used by the frame loop and by api.sim (fixed dt). */
  const update = (dt: number, held: Set<string>, tdt = dt) => { // dt: movement step (clamped); tdt: wall time for the snap / fade clocks
    simClock += dt;
    if (anim) {
      anim.t += tdt; const u = Math.min(1, anim.t / anim.dur), s = u * u * (3 - 2 * u);
      camera.position.lerpVectors(anim.p0, anim.p1, s); camera.quaternion.slerpQuaternions(anim.q0, anim.q1, s); setFov(anim.f0 + (anim.f1 - anim.f0) * s);
      if (u >= 1) { const f = anim.then; anim = null; f && f(); }
    }
    if (!snapped) {
      ypr.apply();
      const fast = held.has("ShiftLeft") ? 3 : 1;
      const f = (held.has("KeyW") || held.has("ArrowUp") ? 1 : 0) - (held.has("KeyS") || held.has("ArrowDown") ? 1 : 0);
      const r = (held.has("KeyD") || held.has("ArrowRight") ? 1 : 0) - (held.has("KeyA") || held.has("ArrowLeft") ? 1 : 0);
      if (moveMode === "walk") {
        fwd.copy(ypr.heading()); side.crossVectors(fwd, up).normalize();
        mv.set(0, 0, 0).addScaledVector(fwd, f).addScaledVector(side, r);
        if (mv.lengthSq() > 0) walkMove(mv.normalize().multiplyScalar(WALK_SPEED * fast * dt));
      } else {
        const sp = fast * 0.6 * dt * (scene.mean_dist_splat_to_path_centroid / 3);
        camera.getWorldDirection(fwd); side.crossVectors(fwd, up).normalize();
        camera.position.addScaledVector(fwd, f * sp).addScaledVector(side, r * sp);
        if (held.has("KeyE")) camera.position.addScaledVector(up, sp);
        if (held.has("KeyQ")) camera.position.addScaledVector(up, -sp);
      }
    }
    const rate = tdt / FADE_S;
    photoAlpha = photoTarget > photoAlpha ? Math.min(photoTarget, photoAlpha + rate) : Math.max(photoTarget, photoAlpha - 2.5 * rate);
  };
  const stateOf = () => {
    const n = nearest(camera.position);
    return { position: camera.position.toArray(), yaw: ypr.yaw, pitch: ypr.pitch, nearestCamera: n.i, nearestDistance: n.d, nearestDistanceSpacings: n.d / spacing,
      mode: A.mode, moveMode, snapped, snapIndex: snapIdx, photoAlpha: photoForce ?? photoAlpha, collided: simClock - lastCollide < 0.5, height: hOf(camera.position) - groundH, photoRect: photoRect() };
  };
  const pathCentroid = camPos.reduce((s, p) => s.add(p), new THREE.Vector3()).divideScalar(camPos.length);
  (window as any).__afterframeApi = {
    setMode, setModeMove, snap, step, teleport, state: stateOf, setDebug, setRule, nearestFilmed: (p: number[], look: number[]) => nearestFilmed(new THREE.Vector3(...(p as [number, number, number])), new THREE.Vector3(...(look as [number, number, number])).normalize()),
    lookDir: () => lookDir().toArray(),
    resize: (w: number, h: number) => { renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix(); },
    drawDirect: () => { ypr.apply(); renderer.render(threeScene, camera); }, // test hook: draw now, from the current pose
    /** Finished-frame timing: n renders in a tight loop (no requestAnimationFrame, so no vsync), each followed by a 1-pixel readPixels that
     *  forces the GPU to complete it. The camera turns 0.2 deg per frame so the sort keeps working. Returns ms per frame. */
    bench: (n: number) => {
      const gl = renderer.getContext(); const px = new Uint8Array(4); const y0 = ypr.yaw; const t = performance.now();
      for (let k = 0; k < n; k++) { ypr.yaw = y0 + k * 0.0035; ypr.apply(); renderer.render(threeScene, camera); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); }
      ypr.yaw = y0; ypr.apply();
      return (performance.now() - t) / n;
    },
    setSplatCount: (k: number) => { const pk = (mesh.packedSplats ?? mesh.extSplats) as any; pk.numSplats = k; (mesh as any).numSplats && 0; mesh.updateGenerator(); return mesh.numSplats; },
    pause: (b: boolean) => { A.paused = b; },
    setPathLine: (on: boolean) => { line.visible = on; }, // the yellow filmed-path line must be off for any pixel measurement
    /** Classify mode (debug 3) must be on and the background black. Draws now and reads the whole canvas: R = weight of weak splats, B = weight of strong ones.
     *  A pixel is "weak" when the splats cover it (R+B >= 0.5) and weak splats give at least half of that (R >= 0.5 (R+B)); "strong" when they give at most 5%. */
    measure: () => {
      ypr.apply(); renderer.render(threeScene, camera);
      const gl = renderer.getContext(); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight; const px = new Uint8Array(w * h * 4);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
      let weak = 0, strong = 0, covered = 0;
      for (let i = 0; i < px.length; i += 4) { const r = px[i], b = px[i + 2], t = r + b; if (t >= 127.5) { covered++; if (r >= 0.5 * t) weak++; else if (r <= 0.05 * t) strong++; } }
      return { weakShare: weak / (w * h), strongShare: strong / (w * h), coveredShare: covered / (w * h) };
    },
    setPhotoAlpha: (a: number | null) => { photoForce = a; }, // test hook: pin the overlay (0 = render only, 1 = photo)
    sim: (heldKeys: string[], seconds: number, dt = 1 / 60, every = 30) => { // fixed-dt simulated time, no real clock
      const held = new Set(heldKeys); const out: number[][] = []; let ever = false; const n = Math.round(seconds / dt);
      for (let i = 0; i < n; i++) { update(dt, held); ever ||= simClock - lastCollide < dt * 1.5; if (i % every === 0) out.push([...camera.position.toArray(), simClock]); }
      return { samples: out, collidedEver: ever, final: camera.position.toArray() };
    },
    steer: (target: number[], maxSeconds: number, tol: number, dt = 1 / 60) => { // walk toward a point until within tol (horizontal) or time is up; reports the longest stall
      const tg = new THREE.Vector3(...(target as [number, number, number])); let stuckMax = 0, stuck = 0, t = 0; let prev = camera.position.clone();
      while (t < maxSeconds) {
        const d = tg.clone().sub(camera.position); d.addScaledVector(up, -d.dot(up));
        if (d.length() < tol) break;
        d.normalize(); ypr.yaw = Math.atan2(d.dot(ypr.right), d.dot(ypr.fwd0)); ypr.pitch = 0;
        update(dt, new Set(["KeyW"])); t += dt;
        if (camera.position.distanceTo(prev) < 0.2 * WALK_SPEED * dt) stuck += dt; else stuck = 0;
        stuckMax = Math.max(stuckMax, stuck); prev.copy(camera.position);
      }
      const d = tg.clone().sub(camera.position); d.addScaledVector(up, -d.dot(up));
      return { reached: d.length() < tol, seconds: t, stuckMax, remaining: d.length() };
    },
    info: () => ({ canWalk, spacing, eyeH, groundH, planeH, R, walkSpeed: WALK_SPEED, pathCentroid: pathCentroid.toArray(), cell, up: up.toArray(), nCameras: camPos.length, camPos: camPos.map((p) => p.toArray()), camYaws: camQuat.map((q) => { const f = new THREE.Vector3(0, 0, -1).applyQuaternion(q); f.addScaledVector(up, -f.dot(up)).normalize(); return Math.atan2(f.dot(ypr.right), f.dot(ypr.fwd0)); }), spheres: sphereH.length }),
    solidAt: (p: number[]) => solid(Math.floor((p[0] - org.x) / cell), Math.floor((p[1] - org.y) / cell), Math.floor((p[2] - org.z) / cell)), nSolid: () => { let c = 0; for (let i = 0; i < nx * ny * nz; i++) c += (grid[i >> 3] >> (i & 7)) & 1; return c; },
    yawToward: (target: number[]) => { const d = new THREE.Vector3(...(target as [number, number, number])).sub(camera.position); d.addScaledVector(up, -d.dot(up)).normalize(); return Math.atan2(d.dot(ypr.right), d.dot(ypr.fwd0)); },
    gotoCamera: (i: number, offUp = 0) => { unsnap(); setCamera(scene.cameras[i].c2w, offUp); },
    offPath: (i: number, d: number) => { unsnap(); setCamera(scene.cameras[i].c2w); const sd = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion); camera.position.addScaledVector(sd, d); },
    pathLength: () => pts.reduce((s, p, k) => s + (k ? p.distanceTo(pts[k - 1]) : 0), 0),
    nCameras: pts.length, setPose: (p: number[], yaw: number, pitch: number) => { camera.position.set(p[0], p[1], p[2]); ypr.yaw = yaw; ypr.pitch = pitch; },
  };
  // start on the first filmed camera (walk mode: on the eye plane)
  setCamera(scene.cameras[0].c2w); setFov(exploreFov);
  if (canWalk) camera.position.addScaledVector(up, planeH - hOf(camera.position));

  // ---- the view in the address (2026-11-12): P writes the current view into ?pose= (and copies the address), and a ?pose= in the
  // address is loaded on start, so a screenshot of a bad view can be reproduced exactly. "snap,I" = standing on filmed camera I;
  // otherwise x,y,z,yaw,pitch,w|f (walk / fly). Not in the study viewer.
  const poseText = () => snapped ? "snap," + snapIdx
    : [...camera.position.toArray().map((v) => v.toFixed(4)), ypr.yaw.toFixed(4), ypr.pitch.toFixed(4), moveMode === "walk" ? "w" : "f"].join(",");
  const loadPose = (t: string) => {
    const a = t.split(",");
    if (a[0] === "snap") { const i = Number(a[1]); if (!Number.isInteger(i) || i < 0 || i >= camPos.length) return false; snap(i, true); return true; }
    const v = a.slice(0, 5).map(Number);
    if (a.length < 5 || v.some((x) => !Number.isFinite(x))) return false;
    unsnap(); moveMode = a[5] === "w" && canWalk ? "walk" : "fly";   // the saved spot is used as it is: no push onto the eye plane, no push out of walls
    camera.position.set(v[0], v[1], v[2]); ypr.yaw = v[3]; ypr.pitch = v[4]; ypr.apply();
    return true;
  };
  let poseNote = "", poseNoteUntil = 0;
  if (!STUDY) {
    const qp = q.get("pose");
    if (qp !== null) { A.poseLoaded = loadPose(qp); if (!A.poseLoaded) { poseNote = "the view in the address could not be read"; poseNoteUntil = performance.now() + 6000; } }
    addEventListener("keydown", (e) => {
      if (e.code !== "KeyP" || e.ctrlKey || e.metaKey || e.altKey) return;
      const u = new URL(location.href); u.searchParams.set("pose", poseText());
      history.replaceState(null, "", u);
      poseNote = "this view is now in the address"; poseNoteUntil = performance.now() + 4000;
      navigator.clipboard?.writeText(u.href).then(() => { poseNote = "this view is now in the address (copied)"; }, () => { /* address bar still has it */ });
    });
  }
  Object.assign((window as any).__afterframeApi, { pose: poseText, loadPose });

  // ---- test hooks (2026-11-15, viewer parity; runs/investigate/13-viewer-parity). setCameraExact puts the camera on a pose with
  // the full pinhole K, principal point included (COLMAP c2w, pixels with (0,0) the top-left CORNER of the picture, as gsplat reads
  // K), and keeps it there every frame until clearCameraExact. readRGB draws once and returns the whole drawing buffer as RGB
  // rows from the top (base64). Without these calls nothing below runs. ----
  let exact: { M: THREE.Matrix4; fx: number; fy: number; cx: number; cy: number; w: number; h: number } | null = null;
  const gl2 = () => renderer.getContext() as WebGL2RenderingContext;
  /** readPixels of the drawing buffer into px with the pack buffer unbound for the read (keepPack: as found); err = gl error after it. */
  const readInto = (px: Uint8Array, keepPack: boolean, w: number, h: number) => {
    const gl = gl2(); let drained = 0; while (drained < 16 && gl.getError() !== gl.NO_ERROR) drained++;
    const pb = gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING) as WebGLBuffer | null;
    if (pb && !keepPack) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    const err = gl.getError();
    if (pb && !keepPack) gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pb);
    return { packBound: pb !== null, err, drained };
  };
  const pxStats = (px: Uint8Array) => { let mx = 0, sum = 0, aMax = 0; for (let i = 0; i < px.length; i += 4) { const r = px[i], g = px[i + 1], b = px[i + 2]; sum += r + g + b; if (r > mx) mx = r; if (g > mx) mx = g; if (b > mx) mx = b; if (px[i + 3] > aMax) aMax = px[i + 3]; } return { max: mx, mean: sum / (0.75 * px.length), aMax }; };
  const sparkState = () => {
    const sp = spark as any; const gl = gl2();
    const cp = camera.getWorldPosition(new THREE.Vector3()), cd = camera.getWorldDirection(new THREE.Vector3());
    const dCenter = cp.distanceTo(sp.sortedCenter), dirDot = cd.dot(sp.sortedDir);
    const st = { sorting: !!sp.sorting, sortDirty: !!sp.sortDirty, sortTimer: sp.sortTimeoutId !== undefined, updateTimer: sp.updateTimeoutId !== undefined,
      viewSorted: dCenter <= 0.001 && dirDot >= 0.999, dCenter, dirDot,
      mapOk: sp.latestMappingVersion === sp.current?.mappingVersion && sp.display?.mappingVersion === sp.current?.mappingVersion,
      displayIsCurrent: sp.display === sp.current, version: sp.current?.version ?? null, activeSplats: Number(sp.activeSplats ?? 0),
      lastSortTime: sp.lastSortTime ?? null, packBound: gl.getParameter(gl.PIXEL_PACK_BUFFER_BINDING) !== null,
      frame: renderer.info.render.frame, now: performance.now(), settled: false };
    st.settled = !st.sorting && !st.sortDirty && !st.sortTimer && st.viewSorted && st.mapOk && st.activeSplats > 0;
    return st;
  };
  applyExact = () => {
    if (!exact) return;
    const { M, fx, fy, cx, cy, w, h } = exact;
    M.decompose(camera.position, camera.quaternion, new THREE.Vector3());
    camera.fov = 2 * Math.atan(h / 2 / fy) * 180 / Math.PI;   // syncPad reads the focal from fov and the buffer height
    const n = camera.near;
    camera.projectionMatrix.makePerspective(-n * cx / fx, n * (w - cx) / fx, n * cy / fy, -n * (h - cy) / fy, n, camera.far);
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    camera.updateMatrixWorld(true);
  };
  Object.assign((window as any).__afterframeApi, {
    setCameraExact: (m: number[][], fx: number, fy: number, cx: number, cy: number, w: number, h: number) => {
      unsnap(); exact = { M: c2w(m).multiply(flip), fx, fy, cx, cy, w, h }; applyExact();
      const b = renderer.getDrawingBufferSize(new THREE.Vector2());
      return { bufferW: b.x, bufferH: b.y, fov: camera.fov, near: camera.near };
    },
    clearCameraExact: () => { exact = null; camera.aspect = innerWidth / innerHeight; setFov(exploreFov); ypr.sync(); },
    // Capture repair (2026-11-15, runs/investigate/13-viewer-parity/HANDBACK_FIX.md). Spark's sort reads the splat depths back with
    // three's readRenderTargetPixelsAsync, which leaves a PIXEL_PACK buffer BOUND while it waits for the GPU fence. A readPixels into
    // an array during that wait fails (INVALID_OPERATION) and leaves the array all zeros: an all-black "read" of a canvas that holds
    // the drawn frame. readRGB now unbinds that buffer for its own read and binds it back ({keepPack: true} = the old read;
    // {both: true} = old read, then the repaired read, of the same drawn buffer). It also returns the sort state before its draw.
    readRGB: (opts: { keepPack?: boolean; both?: boolean; render?: boolean } = {}) => {
      applyExact(); const before = sparkState();
      if (opts.render !== false) { syncPad(); renderer.render(threeScene, camera); }
      const gl = gl2(); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
      let keep: Record<string, unknown> | null = null, pk: Uint8Array | null = null;
      if (opts.both) { pk = new Uint8Array(w * h * 4); keep = { ...readInto(pk, true, w, h), ...pxStats(pk) }; }
      const px = new Uint8Array(w * h * 4); const rd = { ...readInto(px, !!opts.keepPack && !opts.both, w, h), ...pxStats(px) };
      let same: boolean | null = null;
      if (pk) { same = true; for (let i = 0; i < px.length; i++) if (px[i] !== pk[i]) { same = false; break; } }
      const rgb = new Uint8Array(w * h * 3);
      for (let y = 0; y < h; y++) { const src = (h - 1 - y) * w * 4, dst = y * w * 3; for (let x = 0; x < w; x++) { rgb[dst + 3 * x] = px[src + 4 * x]; rgb[dst + 3 * x + 1] = px[src + 4 * x + 1]; rgb[dst + 3 * x + 2] = px[src + 4 * x + 2]; } }
      let s = ""; for (let i = 0; i < rgb.length; i += 0x8000) s += String.fromCharCode.apply(null, rgb.subarray(i, i + 0x8000) as unknown as number[]);
      return { w, h, pad: spark.preBlurAmount, b64: btoa(s), read: rd, before, keep, same };
    },
    /** The sort state now (no draw). settled = no sort running or queued, the last sort was for this view by Spark's own rule
     *  (centre within 1 mm, direction within dot 0.999), mappings in step, pieces drawn > 0. */
    sparkState: () => { applyExact(); return sparkState(); },
    /** bench(n) with the 1-pixel read made safe (pack buffer unbound for it; keepPack = the old read) and its failures counted. */
    benchSafe: (n: number, keepPack = false) => {
      const px = new Uint8Array(4); const y0 = ypr.yaw; let errs = 0, bound = 0; const t = performance.now();
      for (let k = 0; k < n; k++) { ypr.yaw = y0 + k * 0.0035; ypr.apply(); renderer.render(threeScene, camera); const r = readInto(px, keepPack, 1, 1); if (r.err) errs++; if (r.packBound) bound++; }
      const ms = (performance.now() - t) / n; ypr.yaw = y0; ypr.apply();
      return { ms, errs, bound, n };
    },
    /** The next n frames of the frame loop as drawn: right after each frame's own draw, a repaired read of the drawing buffer
     *  (every step-th pixel both ways), its brightness, whether the old read would have met a bound pack buffer, the sort state,
     *  and its PSNR against the LAST probed frame (null = identical). Measurement only; it slows those frames by the read. */
    probeFrames: (n: number, step = 4) => new Promise((resolve) => {
      const gl = gl2(); const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight; const px = new Uint8Array(w * h * 4);
      const t0 = performance.now(); const rows: Record<string, unknown>[] = []; const subs: Uint8Array[] = [];
      afterRender = () => {
        const st = sparkState(); const rd = readInto(px, false, w, h);
        const sub = new Uint8Array(Math.ceil(h / step) * Math.ceil(w / step) * 3); let k = 0, mx = 0, sum = 0;
        for (let y = 0; y < h; y += step) for (let x = 0; x < w; x += step) { const i = (y * w + x) * 4; for (let c = 0; c < 3; c++) { const v = px[i + c]; sub[k++] = v; sum += v; if (v > mx) mx = v; } }
        subs.push(sub);
        rows.push({ t: performance.now() - t0, max: mx, mean: sum / k, err: rd.err, packBound: rd.packBound, sorting: st.sorting,
                    viewSorted: st.viewSorted, settled: st.settled, activeSplats: st.activeSplats });
        if (rows.length >= n) {
          afterRender = null; const last = subs[subs.length - 1];
          for (let j = 0; j < rows.length; j++) { let e = 0; const a = subs[j]; for (let i = 0; i < a.length; i++) { const d = a[i] - last[i]; e += d * d; } const m = e / a.length; rows[j].db_last = m === 0 ? null : 10 * Math.log10(65025 / m); }
          resolve(rows);
        }
      };
    }),
  });

  // ---- "tidy" style (2026-11-12, owner: "clean the artifacts up or put it in a style where noise is less apparent").
  // Away from the filmed path the noise is mostly splats that were only ever seen from a narrow range of directions: their depth
  // was never pinned down, so from a new spot they show as spikes, smears and bright blobs. As the viewer leaves the path those
  // splats fade out (the "soft" rule) into the black background. AT a filmed camera the strength is 0 and the picture is exactly
  // the raw one. Dropping the view-dependent colour terms as well was tried and changed almost nothing (picture colourfulness
  // 12.3 -> 12.2), so it is not part of the style. ?soft= / ?sh= (test switches) take over when given.
  // OFF by default since 2026-11-13 (owner: "turn fade off for default"): on the four-clip room the style removed 26 to 55 % of a
  // solidly built floor, because the per-piece rating it reads called real pieces unseen. ?tidy=1 or the T key turns it on.
  // The base layer follows the style, so it is off by default too.
  let tidyOn = !STUDY && q.get("tidy") === "1" && q.get("soft") === null && q.get("sh") === null;
  let tidyLast = -1;
  // What shows where splats have faded out. Black made a half-faded room look sooty (owner, 2026-11-12: "there still a lot of
  // black"), worst in scenes whose surfaces are fog-like. So the backdrop goes from black (at a filmed camera, strength 0) to a
  // haze of the scene's own average colour (strength 1). It is one flat colour: nothing is invented. ?haze=0 keeps it black.
  const haze = new THREE.Color(0, 0, 0);
  if (q.get("haze") !== "0") {
    const src = (mesh.packedSplats ?? mesh.extSplats)!;
    let r = 0, g = 0, b = 0, w = 0;
    const stepN = Math.max(1, Math.floor(mesh.numSplats / 4000));
    for (let i = 0; i < mesh.numSplats; i += stepN) { const sp = src.getSplat(i); const o = sp.opacity; r += sp.color.r * o; g += sp.color.g * o; b += sp.color.b * o; w += o; }
    if (w > 0) haze.setRGB(r / w, g / w, b / w);
  }
  A.haze = [haze.r, haze.g, haze.b];

  // ---- base layer (2026-11-12, owner: "we have footage of this but still ends with a lot of blanks"). The bundle's `base` is the
  // fused depth cloud as plain round splats (afterframe/export/base_layer.py): filmed pixels placed where two or more photos
  // agree. It is drawn UNDER the scene: each base splat is pushed BASE_BACK camera spacings away from the eye along its own line
  // of sight (its place in the picture does not move), so a scene piece on the same surface is drawn in front of it and the base
  // shows only where the scene's pieces have faded. A surface seen from behind (its normal points away from the eye) and
  // anything within BASE_NEAR spacings of the eye is not drawn. Strength follows the tidy style: 0 at a filmed camera (the layer
  // is not drawn there at all), full where the tidy fade is full. Never in the study viewer. ?base=0 or the B key turns it off.
  const BASE_BACK = 1.0, BASE_NEAR = [3, 6], BASE_FACING = [0.0, 0.2];   // set before any picture was looked at
  const baseU = dyno.dynoFloat(0, "baseStrength");
  let baseMesh: SplatMesh | null = null, baseOn = true, baseLast = -1;
  const baseAlt = q.get("basev") ? (scene as any)["base_" + q.get("basev")] : null;   // ?basev=NAME: the layer `base_NAME` of scene.json (mean, dot), for comparison
  const baseRec = baseAlt ?? scene.base;
  if (!STUDY && baseRec?.file && q.get("base") !== "0") {
    const NB: number = baseRec.n, BH = Math.ceil(NB / TW);
    const nb = new Uint8Array(await (await fetch(dir + baseRec.normals)).arrayBuffer());
    const ntex = new Uint8Array(TW * BH * 4).fill(128);
    if (nb.length === 3 * NB) for (let i = 0; i < NB; i++) { ntex[4 * i] = nb[3 * i]; ntex[4 * i + 1] = nb[3 * i + 1]; ntex[4 * i + 2] = nb[3 * i + 2]; }
    const normTex = new THREE.DataTexture(ntex, TW, BH, THREE.RGBAIntegerFormat, THREE.UnsignedByteType);
    normTex.internalFormat = "RGBA8UI";
    normTex.minFilter = normTex.magFilter = THREE.NearestFilter;
    normTex.needsUpdate = true;
    const normSampler = new dyno.DynoUsampler2D({ key: "baseNormalTex", value: normTex });
    const baseModifier = dyno.dynoBlock({ gsplat: dyno.Gsplat }, { gsplat: dyno.Gsplat }, ({ gsplat }) => {
      const parts = dyno.splitGsplat(gsplat!);
      const idx = parts.outputs.index, W = dyno.dynoConst("int", TW);
      const n4 = dyno.split(dyno.texelFetch(normSampler, dyno.combine({ vectorType: "ivec2", x: dyno.imod(idx, W), y: dyno.div(idx, W) })));
      const ax = (v: any) => dyno.div(dyno.sub(dyno.float(v), F(128)), F(127));
      const nrm = dyno.combine({ vectorType: "vec3", x: ax(n4.outputs.x), y: ax(n4.outputs.y), z: ax(n4.outputs.z) });
      const toEye = dyno.sub(eyeU, parts.outputs.center);
      const dist = dyno.length(toEye), dirE = dyno.normalize(toEye);
      const hasN = dyno.step(F(0.25), dyno.length(nrm));                                     // 0 = the file holds no normal for it: drawn from both sides
      const face = dyno.mix(F(1), dyno.smoothstep(F(BASE_FACING[0]), F(BASE_FACING[1]), dyno.dot(nrm, dirE)), hasN);
      const near = dyno.smoothstep(F(BASE_NEAR[0] * spacing), F(BASE_NEAR[1] * spacing), dist);
      const opacity = dyno.mul(dyno.mul(dyno.mul(parts.outputs.opacity, face), near), baseU);
      const center = dyno.sub(parts.outputs.center, dyno.mul(dirE, F(BASE_BACK * spacing)));
      return { gsplat: dyno.combineGsplat({ gsplat: gsplat!, center, opacity }) };
    });
    baseMesh = new SplatMesh({ url: dir + baseRec.file, objectModifier: baseModifier });
    baseMesh.objectModifier = baseModifier;
    baseMesh.enableViewToObject = true;
    baseMesh.visible = false;
    baseMesh.updateGenerator();
    threeScene.add(baseMesh);
    await baseMesh.initialized;
    A.baseSplats = baseMesh.numSplats;
    // order check, as for the scene: the library's base splat i must be base.ply's record i (base_normal.bin is in that order)
    const bh = new TextDecoder().decode(new Uint8Array(await (await fetch(dir + baseRec.ply, { headers: { Range: "bytes=0-2047" } })).arrayBuffer()));
    const bEnd = bh.indexOf("end_header\n") + 11, bStride = (bh.slice(0, bEnd).match(/property float/g) || []).length * 4;
    let bErr = 0;
    for (const i of [0, 1, 1000, 123456 % NB, NB - 1]) {
      const f = new Float32Array((await (await fetch(dir + baseRec.ply, { headers: { Range: `bytes=${bEnd + i * bStride}-${bEnd + i * bStride + 11}` } })).arrayBuffer()).slice(0, 12));
      const c = (baseMesh.packedSplats ?? baseMesh.extSplats)!.getSplat(i).center;
      bErr = Math.max(bErr, Math.abs(c.x - f[0]), Math.abs(c.y - f[1]), Math.abs(c.z - f[2]));
    }
    A.baseOrderMaxErr = bErr;
    addEventListener("keydown", (e) => { if (e.code === "KeyB") { baseOn = !baseOn; A.baseOn = baseOn; } });
  }
  A.baseOn = baseMesh !== null && baseOn; A.base = 0;
  let bgKey = "";
  let aimLast = -1;
  const syncAim = () => {
    eyeU.value.copy(camera.position);
    let a = 0;
    if (q.get("aim") !== null) a = Number(q.get("aim"));
    else if (tidyOn && (evAvail ? evFan : aimAvail)) a = Math.round(THREE.MathUtils.smoothstep(nearestFilmed(camera.position, lookDir()).cost, AIM_COST[0], AIM_COST[1]) * 20) / 20;
    if (!(aimAvail || evFan)) a = 0;
    if (a !== aimLast) { aimLast = a; aimU.value = a; A.aim = a; mesh.updateGenerator(); }
    return a;
  };
  const syncTidy = () => {
    const aim = syncAim();
    if (q.get("soft") !== null || q.get("sh") !== null) return;
    let s = 0;
    if (tidyOn) {
      let d = 1e30;
      for (const c of camPos) d = Math.min(d, c.distanceTo(camera.position));
      s = Math.round(THREE.MathUtils.smoothstep(d / spacing, TIDY_SPACINGS[0], TIDY_SPACINGS[1]) * 20) / 20;   // 5 % steps
    }
    const sb = Math.max(s, aim);   // the backdrop follows whichever fade is stronger, so faded pieces dissolve into haze, not black
    const bs = baseMesh && baseOn && tidyOn ? sb : 0;   // the base layer shows exactly as much as the scene's pieces are faded
    if (baseMesh && bs !== baseLast) { baseLast = bs; baseU.value = bs; baseMesh.visible = bs > 0; A.base = bs; baseMesh.updateGenerator(); }
    const key = A.mode + ":" + sb;
    if (key !== bgKey && A.mode !== "clean") { bgKey = key; renderer.setClearColor(new THREE.Color(haze.r * sb, haze.g * sb, haze.b * sb), 1); }
    if (s === tidyLast) return;
    tidyLast = s; softU.value = evAvail ? 0 : s; evU.value = evAvail ? s : 0; A.tidy = s; A.soft = softU.value; A.ev = evU.value;
    mesh.updateGenerator();
  };
  addEventListener("keydown", (e) => { if (e.code === "KeyT" && !STUDY) { tidyOn = !tidyOn; A.tidyOn = tidyOn; } });
  A.tidyOn = tidyOn;
  const guess = await initGuess({ q, scene, renderer, threeScene, spark, camPos, line, A, api: (window as any).__afterframeApi });
  const t0 = performance.now(); let last = t0; const stamps: number[] = [];   // (applyExact: a no-op unless a test set a pose)
  renderer.setAnimationLoop((now) => {
    const wall = Math.min(0.5, (now - last) / 1000), dt = Math.min(0.1, wall); last = now;
    update(dt, keys, wall);
    applyExact();
    const pa = photoForce ?? photoAlpha;
    photo.style.opacity = String(pa); photo.style.display = pa > 0.001 ? "block" : "none";
    syncTidy();
    if (!A.paused) { if (guess?.active(camera)) guess.draw(camera); else renderer.render(threeScene, camera); }
    afterRender?.();   // test hook (viewer parity frame probe); null unless a test set it
    if (q.get("sync") === "1") renderer.getContext().finish(); // block until the GPU is done, so fps is not just rAF rate
    stamps.push(now); while (stamps.length > 1 && now - stamps[0] > 2000) stamps.shift();
    A.fps = stamps.length > 1 ? ((stamps.length - 1) * 1000) / (now - stamps[0]) : 0;
    const showing = snapped && pa > 0.5;
    const readout = `fps ${A.fps.toFixed(1)}   splats ${A.splats.toLocaleString()}   view ${A.mode}${A.mode === "honest" ? ` (faded ${(A.fadedShare * 100).toFixed(1)}%)` : A.mode === "clean" ? ` (hidden ${(A.fadedShare * 100).toFixed(1)}% of splats)` : ""}   move ${moveMode}` +
      (showing ? `   real photo ${String(snapIdx).padStart(4, "0")}` : "") + `\n`;
    hud.textContent = (STUDY ? "" : readout) + (scene.range ? `range: ${scene.range.band_deg} deg off the filmed path (${scene.range.source})` : "range: not measured yet") +
      (Array.isArray(scene.constructed) && scene.constructed.length ? `\nconstructed, not a filmed surface: ${scene.constructed.join(" · ")}` : "") +
      `\nH raw/honest · ` + (STUDY ? "" : "C clean · ") + `M walk/fly · F snap to real photo · [ ] prev/next filmed frame · drag look · WASD move · shift fast` + (moveMode === "fly" ? " · QE down/up" : "") +
      (STUDY ? "" : " · T tidy · P save this view") + (baseMesh ? ` · B measured base layer (${A.baseOn ? "on" : "off"})` : "") + (guess ? guess.help() + "\n" + guess.hud() : "") + (now < poseNoteUntil ? "\n" + poseNote : "");
    if (STUDY && !studyPosted.ready && !studyPosted.error && !A.paused && A.splats > 0) { studyPosted.ready = true; studyPost({ type: "ready" }); }
  });
  if (q.get("mode") === "honest") setMode("honest");
  else if (q.get("mode") === "clean" && !STUDY) setMode("clean");
  A.ready = true;
}
main().catch((e) => { hud.textContent = "ERROR " + e; (window as any).__afterframe.error = String(e); console.error(e); studyError(String(e)); });
