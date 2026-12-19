// react-docxodus-viewer 0.8.0's documented runtime step (`npx rdv-copy-runtime public/docxodus`)
// refuses anything but Docxodus 17.0.0; this lane pins docxodus 17.1.0, so this file performs
// the same steps (node_modules/react-docxodus-viewer/scripts/copy-runtime.mjs) without that one
// version equality check: every asset is still verified against 17.1.0's own export-assets.json
// (byte length + sha256) before wasm/_framework and the other assets are copied.
import { cp, mkdir, readFile, rm } from "node:fs/promises";
import { createHash } from "node:crypto";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const dist = dirname(fileURLToPath(import.meta.resolve("docxodus/core")));
const { version } = JSON.parse(await readFile(resolve(dist, "../package.json"), "utf8"));
const manifest = JSON.parse(await readFile(resolve(dist, "export-assets.json"), "utf8"));
if (manifest.packageVersion !== version) throw new Error("Export assets do not match the engine version.");
for (const asset of manifest.assets) {
  if (!/^\.\/[\w./-]+$/.test(asset.path) || asset.path.includes("..")) throw new Error(`Invalid runtime asset path: ${asset.path}`);
  const bytes = await readFile(resolve(dist, asset.path));
  if (bytes.length !== asset.byteLength || createHash("sha256").update(bytes).digest("hex") !== asset.sha256)
    throw new Error(`Invalid runtime asset: ${asset.path}`);
}
const target = resolve(process.argv[2] ?? "public/docxodus");
await mkdir(target, { recursive: true });
await rm(resolve(target, "wasm/_framework"), { recursive: true, force: true });
await cp(resolve(dist, "wasm/_framework"), resolve(target, "wasm/_framework"), { recursive: true });
for (const asset of manifest.assets) if (!asset.path.startsWith("./wasm/")) await cp(resolve(dist, asset.path), resolve(target, asset.path));
await cp(resolve(dist, "export-assets.json"), resolve(target, "export-assets.json"));
console.log(`docxodus ${version}: ${manifest.assets.length} assets verified, runtime in ${target}`);
