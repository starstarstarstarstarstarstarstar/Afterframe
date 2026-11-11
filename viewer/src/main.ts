import * as THREE from "three";
import { SparkRenderer, SplatMesh, dyno } from "@sparkjsdev/spark";

// ---- honest-mode thresholds: PLACEHOLDERS for the spike, not calibrated. Stage 3 replaces them with
// thresholds chosen on VAL (docs/PLAN.md "Honesty-layer validity check"). ----
const MIN_VIEWS = 3;      // fade when fewer training cameras saw the splat
const MIN_SPREAD_DEG = 5; // ...or when their viewing directions span less than this
const FADE_OPACITY = 0.35; // opacity multiplier for faded splats
const NOT_FILMED_RGB: [number, number, number] = [0.5, 0.5, 0.52]; // neutral grey

const hud = document.getElementById("hud")!;
const A: { fps: number; splats: number; mode: string; fadedShare: number; [k: string]: unknown } =
  { fps: 0, splats: 0, mode: "raw", fadedShare: 0 };
(window as any).__afterframe = A;

async function main() {
  const q = new URLSearchParams(location.search);
  const dir = "/bundle/";
  const scene = await (await fetch(dir + "scene.json")).json();
  const sup = new Uint8Array(await (await fetch(dir + "support.bin")).arrayBuffer());
  const N: number = scene.splats;
  if (sup.length !== 2 * N) throw new Error(`support.bin ${sup.length} != 2*${N}`);

  const renderer = new THREE.WebGLRenderer({ antialias: false });
  renderer.setPixelRatio(1);
  renderer.setSize(innerWidth, innerHeight);
  document.body.appendChild(renderer.domElement);
  const spark = new SparkRenderer({ renderer });
  const threeScene = new THREE.Scene();
  threeScene.add(spark);
  const camera = new THREE.PerspectiveCamera(60, innerWidth / innerHeight, 0.02, 500);
  const up = new THREE.Vector3(...(scene.up as [number, number, number])).normalize();
  camera.up.copy(up);
  addEventListener("resize", () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });

  // ---- per-splat support texture: RG8UI, texel (i % W, i / W) = (n_views, spread_deg) ----
  const TW = 2048, TH = Math.ceil(N / TW);
  const tex = new Uint8Array(TW * TH * 2);
  for (let i = 0; i < N; i++) { tex[2 * i] = sup[i]; tex[2 * i + 1] = sup[N + i]; }
  const supportTex = new THREE.DataTexture(tex, TW, TH, THREE.RGIntegerFormat, THREE.UnsignedByteType);
  supportTex.internalFormat = "RG8UI";
  supportTex.minFilter = supportTex.magFilter = THREE.NearestFilter;
  supportTex.needsUpdate = true;

  const honest = dyno.dynoFloat(0, "honest");
  const sampler = new dyno.DynoUsampler2D({ key: "supportTex", value: supportTex });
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
    const weak = dyno.or(dyno.lessThan(nv, F(MIN_VIEWS)), dyno.lessThan(sd, F(MIN_SPREAD_DEG)));
    const fade = dyno.mul(dyno.select(weak, F(1), F(0)), honest); // 1 for weak splats in honest mode, else 0
    const grey = dyno.dynoConst("vec3", new THREE.Vector3(...NOT_FILMED_RGB));
    const rgb = dyno.mix(parts.outputs.rgb, grey, fade);
    const opacity = dyno.mul(parts.outputs.opacity, dyno.mix(F(1), F(FADE_OPACITY), fade));
    return { gsplat: dyno.combineGsplat({ gsplat: gsplat!, rgb, opacity }) };
  });

  const mesh = new SplatMesh({ url: dir + "scene.spz", objectModifier: modifier });
  mesh.objectModifier = modifier;
  mesh.updateGenerator();
  threeScene.add(mesh);
  await mesh.initialized;
  A.splats = mesh.numSplats;
  A.nBundle = N;
  let faded = 0;
  for (let i = 0; i < N; i++) if (sup[i] < MIN_VIEWS || sup[N + i] < MIN_SPREAD_DEG) faded++;
  A.fadedShare = faded / N;

  // order check: Spark's splat i must be the PLY record i (support.bin is in PLY order)
  const head = new Uint8Array(await (await fetch(dir + "scene.ply", { headers: { Range: "bytes=0-4095" } })).arrayBuffer());
  const hdrEnd = new TextDecoder().decode(head).indexOf("end_header\n") + 11;
  const nProps = (new TextDecoder().decode(head.slice(0, hdrEnd)).match(/property float/g) || []).length;
  const stride = nProps * 4;
  let maxErr = 0;
  for (const i of [0, 1, 1000, 123456, N - 1]) {
    const r = await (await fetch(dir + "scene.ply", { headers: { Range: `bytes=${hdrEnd + i * stride}-${hdrEnd + i * stride + 11}` } })).arrayBuffer();
    const f = new Float32Array(r.slice(0, 12));
    const c = mesh.packedSplats!.getSplat(i).center;
    maxErr = Math.max(maxErr, Math.abs(c.x - f[0]), Math.abs(c.y - f[1]), Math.abs(c.z - f[2]));
  }
  A.orderCheckMaxErr = maxErr;

  // ---- filmed path as a line + camera ----
  const c2w = (m: number[][]) => new THREE.Matrix4().set(...(m.flat() as [number, number, number, number, number, number, number, number, number, number, number, number, number, number, number, number]));
  const flip = new THREE.Matrix4().makeScale(1, -1, -1); // colmap camera (y down, z fwd) -> three camera (y up, -z fwd)
  const pts = (scene.cameras as { c2w: number[][] }[]).map((c) => new THREE.Vector3().setFromMatrixPosition(c2w(c.c2w)));
  const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0xffd400 }));
  threeScene.add(line);
  const setCamera = (m: number[][], offUp = 0) => {
    const M = c2w(m).multiply(flip);
    M.decompose(camera.position, camera.quaternion, new THREE.Vector3());
    camera.position.addScaledVector(up, offUp);
    ypr.sync();
  };
  const fovY = 2 * Math.atan(scene.image.height / 2 / scene.K[1][1]) * 180 / Math.PI;
  camera.fov = fovY; camera.updateProjectionMatrix();

  // ---- fly controls: drag = look (about the scene up axis), WASD/arrows = move, Q/E = down/up, shift = fast ----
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
    apply() {
      const h = this.fwd0.clone().multiplyScalar(Math.cos(this.yaw)).addScaledVector(this.right, Math.sin(this.yaw));
      const f = h.multiplyScalar(Math.cos(this.pitch)).addScaledVector(up, Math.sin(this.pitch));
      camera.lookAt(camera.position.clone().add(f));
    },
  };
  ypr.basis();
  setCamera(scene.cameras[0].c2w);
  const keys = new Set<string>();
  addEventListener("keydown", (e) => { keys.add(e.code); if (e.code === "KeyH") setMode(A.mode === "raw" ? "honest" : "raw"); });
  addEventListener("keyup", (e) => keys.delete(e.code));
  let drag = false;
  renderer.domElement.addEventListener("pointerdown", () => (drag = true));
  addEventListener("pointerup", () => (drag = false));
  addEventListener("pointermove", (e) => { if (!drag) return; ypr.yaw -= e.movementX * 0.004; ypr.pitch = THREE.MathUtils.clamp(ypr.pitch - e.movementY * 0.004, -1.5, 1.5); });
  const setMode = (m: string) => { A.mode = m; honest.value = m === "honest" ? 1 : 0; mesh.updateGenerator(); };
  (window as any).__afterframeApi = {
    setMode,
    gotoCamera: (i: number, offUp = 0) => setCamera(scene.cameras[i].c2w, offUp),
    // place the camera `d` scene-units from camera i, sideways (perpendicular to up and view direction)
    offPath: (i: number, d: number) => { setCamera(scene.cameras[i].c2w); const side = new THREE.Vector3(1, 0, 0).applyQuaternion(camera.quaternion); camera.position.addScaledVector(side, d); },
    pathLength: () => pts.reduce((s, p, k) => s + (k ? p.distanceTo(pts[k - 1]) : 0), 0),
    nCameras: pts.length, setPose: (p: number[], yaw: number, pitch: number) => { camera.position.set(p[0], p[1], p[2]); ypr.yaw = yaw; ypr.pitch = pitch; },
  };

  const t0 = performance.now(); let last = t0; const stamps: number[] = [];
  renderer.setAnimationLoop((now) => {
    const dt = Math.min(0.1, (now - last) / 1000); last = now;
    const sp = (keys.has("ShiftLeft") ? 3 : 1) * 0.6 * dt * (scene.mean_dist_splat_to_path_centroid / 3);
    ypr.apply();
    const fwd = new THREE.Vector3(); camera.getWorldDirection(fwd);
    const side = new THREE.Vector3().crossVectors(fwd, up).normalize();
    if (keys.has("KeyW") || keys.has("ArrowUp")) camera.position.addScaledVector(fwd, sp);
    if (keys.has("KeyS") || keys.has("ArrowDown")) camera.position.addScaledVector(fwd, -sp);
    if (keys.has("KeyD") || keys.has("ArrowRight")) camera.position.addScaledVector(side, sp);
    if (keys.has("KeyA") || keys.has("ArrowLeft")) camera.position.addScaledVector(side, -sp);
    if (keys.has("KeyE")) camera.position.addScaledVector(up, sp);
    if (keys.has("KeyQ")) camera.position.addScaledVector(up, -sp);
    renderer.render(threeScene, camera);
    if (q.get("sync") === "1") renderer.getContext().finish(); // block until the GPU is done, so fps is not just rAF rate
    stamps.push(now); while (stamps.length > 1 && now - stamps[0] > 2000) stamps.shift();
    A.fps = stamps.length > 1 ? ((stamps.length - 1) * 1000) / (now - stamps[0]) : 0;
    hud.textContent = `fps ${A.fps.toFixed(1)}   splats ${A.splats.toLocaleString()}   mode ${A.mode}${A.mode === "honest" ? `   faded ${(A.fadedShare * 100).toFixed(1)}%` : ""}\nH toggle · drag look · WASD/QE move · shift fast`;
  });
  if (q.get("mode") === "honest") setMode("honest");
  A.ready = true;
}
main().catch((e) => { hud.textContent = "ERROR " + e; (window as any).__afterframe.error = String(e); console.error(e); });
