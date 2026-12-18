// npm @f-office/core 0.4.2 in Node (its WebAssembly engine), one document to PDF:
//   node results/edition_2612/f_office_core_one.mjs <in.docx> <out.pdf>
// The package README's Quickstart, unchanged: init(); new Renderer(); loadFontsFor(renderer, bytes, fetch);
// renderer.openDocx(bytes, { target: "word-win" }); doc.writePdf(). Fonts come the way the README and
// @compatifont/fonts document: fontFetcher() from @compatifont/fonts 0.2.2, pointed (its `fetch` option) at a
// local mirror made by that package's own `sync` CLI (bin/f-office-core-0.4.2/fonts, every family, SHA-256
// verified at sync and again on each load), so no document triggers a download. Run once per document by
// cli_lanes.py (fresh process, 300 s budget), as the other per-document lanes are.
import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const pin = path.join(here, "bin/f-office-core-0.4.2");
const { init, Renderer, loadFontsFor } = await import(pathToFileURL(path.join(pin, "node_modules/@f-office/core/dist/node.js")).href);
const { fontFetcher } = await import(pathToFileURL(path.join(pin, "node_modules/@compatifont/fonts/dist/index.js")).href);

const [src, out] = process.argv.slice(2);
const MIRROR = "local-mirror:";
const localFetch = async (url) => {
	const rel = url.slice(MIRROR.length).replace(/^\/+/, "");
	const file = path.join(pin, "fonts", rel);
	if (!file.startsWith(path.join(pin, "fonts") + path.sep)) return new Response(null, { status: 404 });
	try {
		return new Response(await readFile(file));
	} catch {
		return new Response(null, { status: 404 });
	}
};

await init();
const renderer = new Renderer();
try {
	const bytes = new Uint8Array(await readFile(src));
	await loadFontsFor(renderer, bytes, fontFetcher({ baseUrl: MIRROR, fetch: localFetch }));
	const doc = renderer.openDocx(bytes, { target: "word-win" });
	try {
		const pdf = doc.writePdf();
		if (!pdf?.length) throw new Error("empty output");
		await writeFile(out, pdf);
	} finally {
		doc.free();
	}
} finally {
	renderer.free();
}
