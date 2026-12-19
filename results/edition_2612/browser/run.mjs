// The edition's browser-only lanes: the engine runs in Chromium (Playwright's build), the page
// loads it the way a web app does, and Node only moves bytes in and out.
//
//   node results/edition_2612/browser/run.mjs <page> redline <lane> [query]
//   node results/edition_2612/browser/run.mjs <page> convert <lane> [query]
//
// <page> is one of this folder's HTML files (jubarte-wasm, jubarte-js, docxodus). One page for the
// whole lane, as a user's tab would be; a page that crashes or a call over --timeout seconds
// (BROWSER_TIMEOUT_S, default 300) is reloaded and the document counts as a failure. Outputs and
// records as the other generators: results/redlines_0929_full/<lane>/docx/<first key>_<lane>.docx
// or results/edition_2612/work/convert/<lane>/pdf/<stem>.pdf, generate_failures.json and
// generate_timings.json beside them (timings are the in-page call, bytes already in the page).
import { createReadStream, existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { createServer } from "node:http";
import path from "node:path";
import { chromium } from "playwright";

const [pageName, mode, lane, query = ""] = process.argv.slice(2);
const ROOT = process.cwd();
const JS = path.resolve(process.env.JUBARTE_JS ?? "../jubarte-first");
const TIMEOUT = Number(process.env.BROWSER_TIMEOUT_S ?? 300) * 1000;
const MIME = { ".html": "text/html", ".js": "text/javascript", ".mjs": "text/javascript", ".wasm": "application/wasm",
	".json": "application/json", ".css": "text/css", ".map": "application/json" };

const server = createServer((req, res) => {
	const url = decodeURIComponent(new URL(req.url, "http://x").pathname);
	const file = url.startsWith("/jubarte-first/") ? path.join(JS, url.slice("/jubarte-first/".length)) : path.join(ROOT, url);
	if (!file.startsWith(ROOT) && !file.startsWith(JS)) { res.writeHead(403).end(); return; }
	if (!existsSync(file) || !statSync(file).isFile()) { res.writeHead(404).end(); return; }
	res.writeHead(200, { "content-type": MIME[path.extname(file)] ?? "application/octet-stream",
		"cross-origin-opener-policy": "same-origin", "cross-origin-embedder-policy": "require-corp" });
	createReadStream(file).pipe(res);
});
await new Promise((r) => server.listen(0, "127.0.0.1", r));
const base = `http://127.0.0.1:${server.address().port}`;

const csv = (p) => {
	const [head, ...lines] = readFileSync(p, "utf8").trim().split(/\r?\n/);
	const cols = head.split(",");
	return lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v])));
};
const jobs = mode === "redline"
	? csv("results/redlines_0929_full/set-redline_1000_pairs.csv").map((r) => ({ doc: r.key,
		inputs: [`corpus/word/${r.base}.docx`, `corpus/word/${r.next}.docx`],
		out: path.join(ROOT, "results/redlines_0929_full", lane, "docx", `${r.key}_${lane}.docx`) }))
	: csv("results/sets/convert_1000.csv").map((r) => ({ doc: r.stem, inputs: [r.docx],
		out: path.join(ROOT, "results/edition_2612/work/convert", lane, "pdf", `${r.stem}.pdf`) }));
const outDir = path.dirname(jobs[0].out);
mkdirSync(outDir, { recursive: true });

const browser = await chromium.launch();
let page;
const open = async () => {
	page?.close().catch(() => {});
	page = await browser.newPage();
	page.on("pageerror", (e) => console.error("[page]", String(e).slice(0, 300)));
	await page.goto(`${base}/results/edition_2612/browser/${pageName}.html${query ? `?${query}` : ""}`);
	await page.waitForFunction(() => window.__ready === true, null, { timeout: 180_000 });
	console.log(`[${lane}] ${pageName} ready`);
};
await open();
const kind = mode === "redline" ? "redline" : "pdf";
const failures = [];
const timings = {};
let n = 0;
for (const job of jobs) {
	n++;
	if (existsSync(job.out)) continue;
	const b64 = job.inputs.map((p) => readFileSync(path.join(ROOT, p)).toString("base64"));
	try {
		let timer;
		const result = await Promise.race([
			page.evaluate(async ({ kind, b64 }) => {
				const bytes = b64.map((s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0)));
				const t0 = performance.now();
				const out = await window.__engine[kind](...bytes);
				const ms = performance.now() - t0;
				const u8 = out instanceof Uint8Array ? out : new Uint8Array(out ?? []);
				let s = "";
				for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000));
				return { b64: btoa(s), ms };
			}, { kind, b64 }),
			// The timer is cleared below: left pending it kept Node alive TIMEOUT seconds after the
			// last document (found 2026-12-05 by the bombs runner, whose 300 s cap killed every cell).
			new Promise((_, rej) => { timer = setTimeout(() => rej(new Error(`no answer in ${TIMEOUT / 1000} s`)), TIMEOUT); }),
		]).finally(() => clearTimeout(timer));
		const bytes = Buffer.from(result.b64, "base64");
		if (bytes.length === 0) throw new Error("empty output");
		writeFileSync(job.out, bytes);
		timings[job.doc] = result.ms / 1000;
	} catch (e) {
		failures.push({ doc: job.doc, stage: "generate", error: String(e?.message ?? e).split("\n")[0].slice(0, 600) });
		if (/no answer|crash|closed|Target/.test(String(e))) await open();
	}
	if (n % 100 === 0) console.log(`${n}/${jobs.length}, ${failures.length} failed`);
}
writeFileSync(path.join(path.dirname(outDir), "generate_failures.json"), JSON.stringify(failures, null, 2));
writeFileSync(path.join(path.dirname(outDir), "generate_timings.json"), JSON.stringify(timings));
console.log(`[${lane}] ${jobs.length - failures.length} of ${jobs.length} written, ${failures.length} failed`);
await browser.close();
server.close();
