// EdenText 0.16.0 (github.com/stffnb/edentext, npm @edentext/app + @edentext/embed) DOCX -> PDF of one document,
// the way the README's "Embedding" section and docs/architecture/embed.md drive it:
//   npm install @edentext/app @edentext/embed ; npx edentext-copy public/edentext   (static files, any server)
//   const ed = new EdenTextFrame(el, { ai: false, ... }); await ed.ready;
//   await ed.load(bytes, 'name.docx'); const pdf = await ed.export('pdf');
// export('pdf') is the editor's default "Export PDF" (the raster PDF: pages rastered at ~192 dpi as JPEG plus an
// invisible, selectable text layer, review markup printed as the editor's default). It is the only PDF the embed
// API offers; the "Vector PDF (beta)" menu item opens the browser's print dialog, which has no headless form.
//
//   node results/edition_2612/edentext_one.mjs <in.docx> <out.pdf>
//
// The files are served from 127.0.0.1 by this script (results/edition_2612/bin/edentext-0.16.0/site/edentext, as
// edentext-copy wrote them; the helper from node_modules/@edentext/embed), in Playwright's headless Chromium; any
// request off 127.0.0.1 is aborted. Host settings: ai false and dictation false (the docs' advice for documents that
// must stay in-house), locale en, theme light. After load the pagination is let settle (same page count and height for 1.5 s, at most
// 60 s) before export, as a host would wait for the editor to finish laying out.
import { createReadStream, existsSync, readFileSync, statSync, writeFileSync, renameSync } from "node:fs";
import { createServer } from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright";

const [input, out] = process.argv.slice(2);
if (!input || !out) { console.error("usage: edentext_one.mjs <in.docx> <out.pdf>"); process.exit(2); }
const HERE = path.dirname(fileURLToPath(import.meta.url));
const BIN = path.join(HERE, "bin/edentext-0.16.0");
const SITE = path.join(BIN, "site");
const EMBED = path.join(BIN, "node_modules/@edentext/embed");
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm",
	".json": "application/json", ".css": "text/css", ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2",
	".woff": "font/woff", ".ttf": "font/ttf", ".otf": "font/otf", ".webmanifest": "application/manifest+json" };
const HOST = `<!doctype html><html><head><meta charset="utf-8"><title>host</title></head>
<body style="margin:0"><div id="ed" style="width:1280px;height:1000px"></div>
<script type="module">
import { EdenTextFrame } from '/embed/index.js';
const ed = new EdenTextFrame(document.getElementById('ed'), { ai: false, dictation: false, locale: 'en', theme: 'light' });
window.__warnings = [];
ed.on('warning', (m) => window.__warnings.push(...(m.warnings ?? [])));
ed.ready.then(() => { window.__ed = ed; window.__ready = true; }, (e) => { window.__readyError = String(e); });
</script></body></html>`;

const server = createServer((req, res) => {
	let url = decodeURIComponent(new URL(req.url, "http://x").pathname);
	if (url === "/" || url === "/host.html") { res.writeHead(200, { "content-type": "text/html" }).end(HOST); return; }
	let file;
	if (url.startsWith("/embed/")) file = path.join(EMBED, url.slice("/embed/".length));
	else { if (url.endsWith("/")) url += "index.html"; file = path.join(SITE, url); }
	if (!(file.startsWith(SITE + path.sep) || file.startsWith(EMBED + path.sep))) { res.writeHead(403).end(); return; }
	if (!existsSync(file) || !statSync(file).isFile()) { res.writeHead(404).end(); return; }
	res.writeHead(200, { "content-type": MIME[path.extname(file)] ?? "application/octet-stream" });
	createReadStream(file).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;

const browser = await chromium.launch();
let code = 0;
try {
	const page = await browser.newPage({ viewport: { width: 1280, height: 1000 } });
	await page.context().route("**/*", (route) => (route.request().url().startsWith(base + "/") ? route.continue() : route.abort()));
	page.on("pageerror", (e) => console.error("[page]", String(e).slice(0, 300)));
	await page.goto(`${base}/host.html`);
	await page.waitForFunction(() => window.__ready === true || window.__readyError, null, { timeout: 120_000 });
	const err = await page.evaluate(() => window.__readyError);
	if (err) throw new Error(`editor not ready: ${err}`);
	const b64 = readFileSync(input).toString("base64");
	const ok = await page.evaluate(async ({ b64, name }) => {
		const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
		return window.__ed.load(bytes, name);
	}, { b64, name: path.basename(input).replace(/\.docm$/i, ".docx") });
	if (!ok) throw new Error("load refused (password prompt)");
	// let pagination settle: the same page count and .paper height for 1.5 s (at most 60 s)
	const frame = page.frames().find((f) => f.url().includes("/edentext/"));
	let last = "", since = Date.now();
	const t0 = Date.now();
	while (Date.now() - t0 < 60_000) {
		const n = await frame.evaluate(() => `${document.querySelectorAll(".page-sheet-layer > *").length}:${document.querySelector(".paper")?.offsetHeight}`).catch(() => "");
		if (n !== last) { last = n; since = Date.now(); }
		else if (Date.now() - since >= 1500) break;
		await page.waitForTimeout(250);
	}
	const pdf = await page.evaluate(async () => {
		const f = await window.__ed.export("pdf");
		const u8 = new Uint8Array(await f.arrayBuffer());
		let s = "";
		for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000));
		return btoa(s);
	});
	const bytes = Buffer.from(pdf, "base64");
	if (bytes.length < 5 || bytes.subarray(0, 5).toString() !== "%PDF-") throw new Error("export gave no PDF");
	writeFileSync(out + ".part", bytes);
	renameSync(out + ".part", out);
	const warnings = await page.evaluate(() => window.__warnings);
	if (warnings.length) console.error(`[edentext] import warnings: ${warnings.join(" | ").slice(0, 500)}`);
} catch (e) {
	console.error(`[edentext] ${String(e?.message ?? e).split("\n")[0].slice(0, 600)}`);
	code = 1;
} finally {
	await browser.close().catch(() => {});
	server.close();
}
process.exit(code);
