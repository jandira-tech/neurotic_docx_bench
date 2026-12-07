// npm jubarte-wasm 0.21.0 (node target) converting set convert_1000 to PDF in one process, with the
// CLI convert's options (revisions "word", compressed streams).
//   node results/edition_2612/jubarte_wasm_pdf.mjs <lane>
import { createRequire } from "node:module";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const lane = process.argv[2];
const req = createRequire(import.meta.url);
const w = req(path.resolve("results/edition_2612/bin/jubarte-wasm-0.21.0/node_modules/jubarte-wasm/node/jubarte_wasm.js"));
w.initPanicHook?.();
const out = path.resolve("results/edition_2612/work/convert", lane, "pdf");
mkdirSync(out, { recursive: true });
const [head, ...lines] = readFileSync("results/sets/convert_1000.csv", "utf8").trim().split(/\r?\n/);
const cols = head.split(",");
const rows = lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v])));
const failures = [];
const timings = {};
let n = 0;
for (const r of rows) {
	n++;
	const dest = path.join(out, `${r.stem}.pdf`);
	if (existsSync(dest)) continue;
	const t0 = performance.now();
	try {
		const pdf = w.docxToPdf(new Uint8Array(readFileSync(r.docx)), true, "word");
		if (!pdf?.length) throw new Error("empty output");
		writeFileSync(dest, pdf);
		timings[r.stem] = (performance.now() - t0) / 1000;
	} catch (e) {
		failures.push({ doc: r.stem, stage: "generate", error: String(e?.message ?? e).slice(0, 600) });
	}
	if (n % 100 === 0) console.log(`${n}/${rows.length}, ${failures.length} failed`);
}
writeFileSync(path.join(path.dirname(out), "generate_failures.json"), JSON.stringify(failures, null, 2));
writeFileSync(path.join(path.dirname(out), "generate_timings.json"), JSON.stringify(timings));
console.log(`[${lane}] ${rows.length - failures.length} of ${rows.length} written, ${failures.length} failed`);
