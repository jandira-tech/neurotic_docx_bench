// EdenText 0.16.0 desktop app (github.com/stffnb/edentext release EdenText-0.16.0-arm64.dmg, Electron) "Vector PDF (beta)"
// of one DOCX. The README's "Desktop app" section: it "opens documents from the file manager ... [and] writes PDFs
// directly without the print dialog"; desktop/CLAUDE.md: "Vector PDF skips the print dialog: the page hands its print
// HTML to printToPdf, main.mjs ... returns printToPDF's bytes" (Chromium's own PDF printer: real text, embedded fonts).
// The app has no CLI export, so this does what a user does, driven through Playwright's _electron (as the repo's
// desktop/smoke.mjs drives the packaged app): the document is passed on the command line (opened as from the file
// manager), then File > "Vector PDF (beta)" is clicked; the bytes are taken at the app's own test seam
// window.__edentextPdfSink (src/lib/export/pdf.ts printPdf), in place of its save picker. Nothing else is changed:
// default settings, review markup printed as the app's default.
//
//   node results/edition_2612/edentext_vector_one.mjs <in.docx> <out.pdf>
//
// Per document: a fresh --user-data-dir (no recovery copies or settings carried between documents), all network off
// (--proxy-server to a closed local port: the app's start-up update check to api.github.com fails quietly), and the
// window is never shown (BrowserWindow.show is a no-op; the app's print window is a hidden window anyway), so nothing
// takes the screen or the focus. The editor's pagination is let settle (same page count and .paper height for 1.5 s,
// at most 60 s) before the export, as a user would wait for the page count.
import { _electron as electron } from "playwright";
import { mkdtempSync, renameSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const [input, out] = process.argv.slice(2);
if (!input || !out) { console.error("usage: edentext_vector_one.mjs <in.docx> <out.pdf>"); process.exit(2); }
const HERE = path.dirname(fileURLToPath(import.meta.url));
const BIN = path.resolve("C:/ndbwin/tools/edentext-0.16.0-vector/EdenText.exe");
const profile = mkdtempSync(path.join(os.tmpdir(), "edentext-vector-"));
let app, code = 0;
try {
	app = await electron.launch({ executablePath: BIN, timeout: 60_000,
		// NDB_ELECTRON_NO_SANDBOX: set only by the bombs harness, whose macOS sandbox-exec cannot host Chromium's own.
		args: [`--user-data-dir=${profile}`, "--proxy-server=http://127.0.0.1:9",
			...(process.env.NDB_ELECTRON_NO_SANDBOX ? ["--no-sandbox"] : []), path.resolve(input)] });
	await app.evaluate(({ BrowserWindow }) => { BrowserWindow.prototype.show = function () {}; });
	const page = await app.firstWindow();
	page.on("pageerror", (e) => console.error("[page]", String(e).slice(0, 300)));
	// The editor says when it refuses a document ("Not a valid .docx file (...)", or a JS error such as "Maximum call
	// stack size exceeded") in an alert; once it has, nothing more will load, so every wait below ends on that alert
	// at once instead of running out its timeout. "Opened with limitations" is not a refusal: the document opens.
	let refuse;
	const refused = new Promise((_, reject) => { refuse = reject; });
	refused.catch(() => {});
	// A refusal starts with one of the two phrases, or names an error anywhere (a JS "TypeError: ...").
	const FATAL = /(?:^(?:Not a valid|Maximum call stack))|(?:error)/i;
	page.on("dialog", (d) => {
		const m = d.message();
		console.error(`[dialog] ${m.slice(0, 300)}`);
		d.dismiss().catch(() => {});
		if (FATAL.test(m) && !/^Opened with limitations/.test(m)) refuse(new Error(`the editor refused the document: ${m.slice(0, 200)}`));
	});
	const guard = (p) => Promise.race([p, refused]);
	await guard(page.waitForSelector(".ProseMirror", { timeout: 60_000 }));
	const name = path.basename(input);
	await guard(page.waitForFunction((n) => document.title.includes(n.replace(/\.docx$/i, "")), name, { timeout: 120_000 }));
	let last = "", since = Date.now();
	const t0 = Date.now();
	while (Date.now() - t0 < 60_000) {
		const n = await guard(page.evaluate(() => `${document.querySelectorAll(".page-sheet-layer > *").length}:${document.querySelector(".paper")?.offsetHeight}`));
		if (n !== last) { last = n; since = Date.now(); }
		else if (Date.now() - since >= 1500) break;
		await page.waitForTimeout(250);
	}
	await page.evaluate(() => { window.__pdf = null; window.__edentextPdfSink = (b) => { window.__pdf = new Uint8Array(b); }; });
	// Some documents open the app's first-use "Your name" dialog (author for comments/recorded changes), which blocks the
	// menu bar; a user answers it. Cancel leaves the name unset and the document unchanged.
	const nameDlg = page.locator("dialog[aria-label='Your name'][open]");
	if (await nameDlg.count()) await nameDlg.getByRole("button", { name: "Cancel" }).click();
	await page.click("button:has-text('File')");
	await page.click("[data-cmd=vectorPdf]");
	await guard(page.waitForFunction(() => window.__pdf !== null, null, { timeout: 240_000, polling: 250 }));
	const b64 = await page.evaluate(() => {
		const u8 = window.__pdf;
		let s = "";
		for (let i = 0; i < u8.length; i += 0x8000) s += String.fromCharCode(...u8.subarray(i, i + 0x8000));
		return btoa(s);
	});
	const bytes = Buffer.from(b64, "base64");
	if (bytes.subarray(0, 5).toString() !== "%PDF-") throw new Error("export gave no PDF");
	writeFileSync(out + ".part", bytes);
	renameSync(out + ".part", out);
} catch (e) {
	console.error(`[edentext-vector] ${String(e?.message ?? e).split("\n")[0].slice(0, 600)}`);
	code = 1;
} finally {
	await app?.evaluate(({ app }) => app.exit(0)).catch(() => {});
	await app?.close().catch(() => {});
	rmSync(profile, { recursive: true, force: true });
}
process.exit(code);
