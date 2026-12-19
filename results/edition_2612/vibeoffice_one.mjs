// VibeOffice v2026.11.22-6657e9 (github.com/tcchen2026/VibeOffice, Apache-2.0) Quire word processor: DOCX -> PDF of one
// document. VibeOffice has no CLI, no package and no API (README: "plain HTML and JavaScript with no build step";
// docs/testing.md: run public/ from a local server and drive it in Chromium). So this does what a user of the web app
// does, in Playwright's headless Chromium: open /quire/, File > Open (A.openDialog -> the browser's file chooser, which
// Playwright answers with the document), then File > "Export to PDF..." (commands.js exportPDF -> A.printPDF ->
// A.buildPDF -> L.saveFile, a browser download, taken here). Quire's PDF is its only PDF: each page drawn as a picture at
// 300 dpi (L.PDF_DPI, JPEG) with an invisible, selectable text layer, links and an outline (docs/quire.md "PDF"); there
// is no vector option and no setting for it.
//
//   node results/edition_2612/vibeoffice_one.mjs <in.docx> <out.pdf>
//
// The site is results/edition_2612/bin/vibeoffice-2026.11.22/src/public (the release tag's source tarball), served from
// 127.0.0.1 by this script; any request off 127.0.0.1 is aborted and the service worker is blocked. A fresh browser
// context per document (no settings or recovery copies carried over); UI in English (?lang=en, as the project's own
// tools/ooxml/cdp.mjs opens it); default options (print layout, markup shown as the app's default). After opening,
// the layout is let settle the way the project's tools/quire-pages.mjs waits (fonts ready, then the same page count
// 3 polls of 250 ms in a row, at most 60 s) before the export.
import { createReadStream, existsSync, renameSync, statSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { createServer } from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const [input, out] = process.argv.slice(2);
if (!input || !out) { console.error("usage: vibeoffice_one.mjs <in.docx> <out.pdf>"); process.exit(2); }
const HERE = path.dirname(fileURLToPath(import.meta.url));
const SITE = path.join(HERE, "bin/vibeoffice-2026.11.22/src/public");
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm",
	".json": "application/json", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
	".woff2": "font/woff2", ".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf", ".webmanifest": "application/manifest+json" };

const server = createServer((req, res) => {
	let url = decodeURIComponent(new URL(req.url, "http://x").pathname);
	if (url.endsWith("/")) url += "index.html";
	const file = path.join(SITE, url);
	if (!file.startsWith(SITE + path.sep) || !existsSync(file) || !statSync(file).isFile()) { res.writeHead(404).end(); return; }
	res.writeHead(200, { "content-type": MIME[path.extname(file)] ?? "application/octet-stream", "cache-control": "no-store" });
	createReadStream(file).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;

const browser = await chromium.launch();
let code = 0;
try {
	const ctx = await browser.newContext({ viewport: { width: 1400, height: 1000 }, serviceWorkers: "block", acceptDownloads: true, locale: "en-US" });
	await ctx.route("**/*", (route) => {
		const u = route.request().url();
		return u.startsWith(base + "/") || u.startsWith("blob:") || u.startsWith("data:") ? route.continue() : route.abort();
	});
	const page = await ctx.newPage();
	page.on("pageerror", (e) => console.error("[page]", String(e).slice(0, 300)));
	page.on("dialog", (d) => { console.error(`[dialog] ${d.message().slice(0, 300)}`); d.dismiss().catch(() => {}); });
	await page.goto(`${base}/quire/?new&lang=en`);
	await page.waitForFunction(() => document.readyState === "complete" && window.L?.app?.openDialog && window.L?.app?.printPDF && window.L?.layout?.pages?.length > 0, null, { timeout: 120_000 });
	// the app's own messages (import warnings, "The PDF could not be created: ..."), recorded as they are shown
	await page.evaluate(() => { const ui = window.L.ui, msg = ui.msg; window.__msgs = []; ui.msg = function (t, o) { window.__msgs.push(String(t)); return msg.apply(this, arguments); }; });
	// File > Open: the app's own picker (L.pickFiles), answered with the document
	const chooser = page.waitForEvent("filechooser", { timeout: 60_000 });
	await page.evaluate(() => { window.L.app.openDialog(); });
	await (await chooser).setFiles(path.resolve(input));
	const name = path.basename(input).replace(/\.(docx|docm)$/i, "");
	// Ends when the document is open, or at once when the app says it cannot open it ("Quire can't open ..."): nothing
	// more will load after that message, so waiting out the timeout would only add 120 s to a refusal.
	const opened = await page.waitForFunction((n) => (window.L.app.fileName === n && !document.querySelector(".busy:not([hidden])"))
		|| window.__msgs.some((m) => /can.t open/i.test(m)), name, { timeout: 120_000, polling: 250 })
		.then(() => page.evaluate((n) => window.L.app.fileName === n && !window.__msgs.some((m) => /can.t open/i.test(m)), name), () => false);
	if (!opened) throw new Error(`document did not open; app says: ${(await page.evaluate(() => window.__msgs.join(" | "))).slice(0, 400)}`);
	await page.evaluate(async () => {
		await document.fonts.ready;
		let last = -1, same = 0;
		for (let k = 0; k < 240 && same < 3; k++) { await new Promise((r) => setTimeout(r, 250)); const n = window.L.layout.pages.length; same = n === last ? same + 1 : 0; last = n; }
	});
	const msgs = await page.evaluate(() => window.__msgs.splice(0));
	if (msgs.length) console.error(`[vibeoffice] app messages: ${msgs.join(" | ").replace(/\s+/g, " ").slice(0, 500)}`);
	// File > Export to PDF... (commands.js: exportPDF runs A.printPDF), saved by the browser as a download
	const dl = page.waitForEvent("download", { timeout: 280_000 });
	await page.evaluate(() => { window.L.app.printPDF(); });
	const failed = page.waitForFunction(() => window.__msgs.length > 0, null, { timeout: 0, polling: 250 })
		.then(async () => { throw new Error(await page.evaluate(() => window.__msgs.join(" | "))); });
	failed.catch(() => {}); dl.catch(() => {});
	const d = await Promise.race([dl, failed]);
	const tmp = out + ".part";
	await d.saveAs(tmp);
	const head = (await readFile(tmp)).subarray(0, 5).toString();
	if (head !== "%PDF-") throw new Error("export gave no PDF");
	renameSync(tmp, out);
} catch (e) {
	console.error(`[vibeoffice] ${String(e?.message ?? e).split("\n")[0].slice(0, 600)}`);
	code = 1;
} finally {
	await browser.close().catch(() => {});
	server.close();
}
process.exit(code);
