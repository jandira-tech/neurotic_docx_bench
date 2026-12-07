// jubarte-js (../jubarte-first, the TypeScript engine) through its Node library, the calls its own
// MCP server makes (bin/jubarte-js-mcp.js: compare_docx, docx_to_pdf), in one process per lane.
//
//   node results/edition_2612/jubarte_js.mjs redline lossless <lane>   (WmlComparer port, the default)
//   node results/edition_2612/jubarte_js.mjs redline ast <lane>        (the AST comparer)
//   node results/edition_2612/jubarte_js.mjs convert pdf <lane>        (docxToPdf over convert_1000)
//
// JUBARTE_JS points at the checkout (default ../jubarte-first, built with `pnpm run build`). The
// author is "jubarte", the MCP tool's default, so the library and MCP lanes can be compared byte for
// byte. Outputs and records follow the other generators: results/redlines_0929_full/<lane>/docx/
// <first key>_<lane>.docx (or results/edition_2612/work/convert/<lane>/pdf/<state>__<stem>.pdf),
// generate_failures.json and generate_timings.json beside them. Failures never stop the lane.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [mode, engine, lane] = process.argv.slice(2);
const ROOT = process.cwd();
const JS = path.resolve(process.env.JUBARTE_JS ?? "../jubarte-first");
const dist = (f) => pathToFileURL(path.join(JS, "dist", f)).href;
const csv = (p) => {
	const [head, ...lines] = readFileSync(p, "utf8").trim().split(/\r?\n/);
	const cols = head.split(",");
	return lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v])));
};

let call;
if (mode === "redline" && engine === "ast") {
	const { compareDocx } = await import(dist("node.mjs"));
	call = async (a, b) => compareDocx({ buffer: a }, { buffer: b }, { authorForRevisions: "jubarte" });
} else if (mode === "redline" && engine === "lossless") {
	const L = await import(dist("lossless.node.mjs"));
	L.wireLosslessNodeAdapter?.();
	L.wireWmlComparerNodeAdapter?.();
	call = async (a, b) => {
		const s = new L.WmlComparerSettings();
		s.AuthorForRevisions = "jubarte";
		return L.WmlComparer.Compare(new L.WmlDocument(a), new L.WmlDocument(b), s).DocumentByteArray;
	};
} else if (mode === "convert" && engine === "pdf") {
	const { docxToPdf } = await import(dist("pdf.node.mjs"));
	call = async (a) => docxToPdf({ buffer: a });
} else {
	console.error("usage: jubarte_js.mjs redline lossless|ast <lane> | convert pdf <lane>");
	process.exit(2);
}

const jobs =
	mode === "redline"
		? csv("results/redlines_0929_full/set-redline_1000_pairs.csv").map((r) => ({
				doc: r.key,
				inputs: [`corpus/word/${r.base}.docx`, `corpus/word/${r.next}.docx`],
				out: path.join(ROOT, "results/redlines_0929_full", lane, "docx", `${r.key}_${lane}.docx`),
			}))
		: csv("results/sets/convert_1000.csv").map((r) => ({
				doc: r.stem,
				inputs: [r.docx],
				out: path.join(ROOT, "results/edition_2612/work/convert", lane, "pdf", `${r.stem}.pdf`),
			}));
const outDir = path.dirname(jobs[0].out);
mkdirSync(outDir, { recursive: true });
const failures = [];
const timings = {};
let done = 0;
for (const job of jobs) {
	done++;
	if (existsSync(job.out)) continue;
	const bufs = job.inputs.map((p) => new Uint8Array(readFileSync(path.join(ROOT, p))));
	const t0 = performance.now();
	try {
		const out = await call(...bufs);
		const bytes = out instanceof Uint8Array ? out : new Uint8Array(out ?? []);
		if (bytes.length === 0) throw new Error("empty output");
		writeFileSync(job.out, bytes);
		timings[job.doc] = (performance.now() - t0) / 1000;
	} catch (e) {
		failures.push({ doc: job.doc, stage: "generate", error: String(e?.stack ?? e).split("\n")[0].slice(0, 600) });
	}
	if (done % 100 === 0) console.log(`${done}/${jobs.length}, ${failures.length} failed`);
}
writeFileSync(path.join(path.dirname(outDir), "generate_failures.json"), JSON.stringify(failures, null, 2));
writeFileSync(path.join(path.dirname(outDir), "generate_timings.json"), JSON.stringify(timings));
console.log(`[${lane}] ${jobs.length - failures.length} of ${jobs.length} written, ${failures.length} failed`);
