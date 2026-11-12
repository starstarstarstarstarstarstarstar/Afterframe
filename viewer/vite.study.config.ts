// Build of the viewer for the user test (arm A): relative base (the study server serves it at /players/a/app/), its own output
// folder, and NO public folder, so no scene file can end up inside the build. The scene comes from /bundles/<place>/ at run time.
import { defineConfig } from "vite";
export default defineConfig({ base: "./", publicDir: false, build: { outDir: "dist-study", emptyOutDir: true } });
