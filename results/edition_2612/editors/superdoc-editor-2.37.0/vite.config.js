import { defineConfig } from "vite";
// Static build of the harness page; run_editor_lane.py serves dist/ on 127.0.0.1.
export default defineConfig({ base: "./", build: { outDir: "dist", emptyOutDir: true, chunkSizeWarningLimit: 100000 } });
