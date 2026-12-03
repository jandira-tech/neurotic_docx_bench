// docx-editor (eigenpal/docx-editor, npm @docx-editor.dev/*) 2.42.1 lanes for edition 2026-12, through
// the packages' own Node libraries (notes: results/edition_2612/lanes_docx_editor.md).
//
//   node results/edition_2612/lanes_docx_editor.mjs convert [--limit N] [--jobs 2]
//        -> results/edition_2612/work/convert/docx-editor-2.42.1/pdf/<stem>.pdf
//           exportPdf(bytes) from @docx-editor.dev/docx-to-pdf, default options
//           (displayMode 'all-markup', comments true, fidelityPolicy 'strict', timeoutMs 60000)
//   node results/edition_2612/lanes_docx_editor.mjs convert --best-effort
//        -> .../docx-editor-2.42.1-best-effort/  the same with fidelityPolicy 'best-effort' (unranked)
//   node results/edition_2612/lanes_docx_editor.mjs redline [--limit N] [--jobs 2]
//        -> results/redlines_0929_full/docx-editor-2.42.1/docx/<key>_docx-editor-2.42.1.docx
//           compareDocuments(base, next) from @docx-editor.dev/pro, default options
//           (author = next's last author, detectFormatChanges true, dates kept)
//
// Run from the bench root. Each document runs in a worker thread (at most --jobs, capped at 2) under a
// hard 120 s budget: past it the worker is terminated and the item is a `timeout after 120 s` failure.
// Timed-out items (ours, or the converter's own `timedOut` deadline) get exactly one more attempt,
// same settings, at the end of the lane (generate_retries.json); other errors are final and never
// retried with other settings. Resumable: an existing output or a recorded failure is skipped
// (--retry-failures forgets recorded failures). Outputs are written as .part and renamed.
// Records beside pdf/ or docx/: generate_failures.json [{doc, stage, error}], generate_timings.json
// {doc: seconds}, generate_info.json {doc: {...tool's result fields}}, generate_retries.json.
import { existsSync, mkdirSync, readFileSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { Worker, isMainThread, parentPort, workerData } from "node:worker_threads";

const VERSION = "2.42.1";
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const NM = path.join(ROOT, `results/edition_2612/bin/docx-editor-${VERSION}/node_modules`);
const BUDGET_S = 120;

if (!isMainThread) {
	// ---- worker: load the library once, then one document per message ----
	const { mode, bestEffort } = workerData;
	const lib = (p) => import(pathToFileURL(path.join(NM, p)).href);
	let run;
	if (mode === "convert") {
		const { exportPdf } = await lib("@docx-editor.dev/docx-to-pdf/dist/index.js");
		run = async ([docx]) => {
			const r = await exportPdf(docx, bestEffort ? { fidelityPolicy: "best-effort" } : undefined);
			const diag = {};
			for (const d of r.diagnostics ?? []) diag[`${d.severity}:${d.code}`] = (diag[`${d.severity}:${d.code}`] ?? 0) + 1;
			return { bytes: r.bytes, info: { pageCount: r.pageCount, displayMode: r.displayMode, diagnostics: diag } };
		};
	} else {
		const { compareDocuments } = await lib("@docx-editor.dev/pro/dist/index.js");
		run = async ([base, next]) => {
			const r = compareDocuments(base, next);
			if (!r.ok) throw new Error(`compare refused: ${r.code}${r.reason ? ` (${r.reason})` : ""}: ${r.message}`);
			return { bytes: r.bytes, info: { revisionCount: r.revisionCount, changed: r.changed } };
		};
	}
	const describe = (e) => {
		const name = e?.name ?? "Error";
		if (e?.code === "timedOut") return `timeout (converter's own deadline, timeoutMs default): ${name} timedOut: ${e.message}`;
		if (Array.isArray(e?.diagnostics)) {
			const codes = [...new Set(e.diagnostics.filter((d) => d.severity !== "information").map((d) => `${d.severity}:${d.code}`))];
			const first = e.diagnostics.find((d) => d.severity !== "information");
			return `${name} ${e.code}: ${codes.join(", ")} | ${first?.message ?? e.message}`;
		}
		const extra = [e?.code, e?.reason, e?.detail].filter(Boolean).join(" ");
		return `${name}${extra ? ` ${extra}` : ""}: ${e?.message ?? String(e)}`;
	};
	parentPort.on("message", async ({ inputs, out }) => {
		const t0 = performance.now();
		try {
			const bufs = inputs.map((p) => new Uint8Array(readFileSync(p)));
			const { bytes, info } = await run(bufs);
			if (!bytes || bytes.length === 0) throw new Error("empty output");
			writeFileSync(`${out}.part`, bytes);
			renameSync(`${out}.part`, out);
			parentPort.postMessage({ ok: true, seconds: (performance.now() - t0) / 1000, info });
		} catch (e) {
			parentPort.postMessage({ ok: false, seconds: (performance.now() - t0) / 1000, error: describe(e).replace(/\s+/g, " ").slice(0, 600) });
		}
	});
	parentPort.postMessage({ ready: true });
} else {
	// ---- main: jobs, pool, budget, records ----
	const argv = process.argv.slice(2);
	const mode = argv[0];
	const flag = (f) => argv.includes(f);
	const val = (f, d) => (argv.includes(f) ? Number(argv[argv.indexOf(f) + 1]) : d);
	if (mode !== "convert" && mode !== "redline") {
		console.error("usage: lanes_docx_editor.mjs convert|redline [--limit N] [--jobs 2] [--best-effort] [--no-retry] [--retry-failures]");
		process.exit(2);
	}
	const bestEffort = mode === "convert" && flag("--best-effort");
	const lane = `docx-editor-${VERSION}${bestEffort ? "-best-effort" : ""}`;
	const jobsN = Math.max(1, Math.min(2, val("--jobs", 2)));
	const limit = val("--limit", 0);
	const csv = (p) => {
		const [head, ...lines] = readFileSync(path.join(ROOT, p), "utf8").trim().split(/\r?\n/);
		const cols = head.split(",");
		return lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v])));
	};
	let items =
		mode === "redline"
			? csv("results/redlines_0929_full/set-redline_1000_pairs.csv").map((r) => ({
					doc: r.key,
					inputs: [`corpus/word/${r.base}.docx`, `corpus/word/${r.next}.docx`].map((p) => path.join(ROOT, p)),
					out: path.join(ROOT, "results/redlines_0929_full", lane, "docx", `${r.key}_${lane}.docx`),
				}))
			: csv("results/sets/convert_1000.csv").map((r) => ({
					doc: r.stem,
					inputs: [path.join(ROOT, r.docx)],
					out: path.join(ROOT, "results/edition_2612/work/convert", lane, "pdf", `${r.stem}.pdf`),
				}));
	if (limit) items = items.slice(0, limit);
	const outDir = path.dirname(items[0].out);
	const recDir = path.dirname(outDir);
	mkdirSync(outDir, { recursive: true });
	const rec = (n, d) => {
		const p = path.join(recDir, n);
		return existsSync(p) ? JSON.parse(readFileSync(p, "utf8")) : d;
	};
	let failures = flag("--retry-failures") ? [] : rec("generate_failures.json", []);
	const timings = rec("generate_timings.json", {});
	const info = rec("generate_info.json", {});
	const retries = rec("generate_retries.json", []);
	const save = () => {
		writeFileSync(path.join(recDir, "generate_failures.json"), JSON.stringify(failures, null, 2));
		writeFileSync(path.join(recDir, "generate_timings.json"), JSON.stringify(timings, null, 0));
		writeFileSync(path.join(recDir, "generate_info.json"), JSON.stringify(info, null, 0));
		writeFileSync(path.join(recDir, "generate_retries.json"), JSON.stringify(retries, null, 2));
	};
	const failed = new Set(failures.map((f) => f.doc));
	const todo = items.filter((it) => !existsSync(it.out) && !failed.has(it.doc));
	console.log(`[${lane}] ${items.length} rows, ${items.length - todo.length} already done/failed, ${todo.length} to run, ${jobsN} workers`);

	const spawn = () =>
		new Promise((resolve, reject) => {
			const w = new Worker(fileURLToPath(import.meta.url), { workerData: { mode, bestEffort } });
			const onMsg = (m) => {
				if (m?.ready) {
					w.off("message", onMsg);
					w.off("error", reject);
					resolve(w);
				}
			};
			w.on("message", onMsg);
			w.once("error", reject);
		});
	const runOne = (w, it) =>
		new Promise((resolve) => {
			const t0 = performance.now();
			let settled = false;
			const finish = (r, dead) => {
				if (settled) return;
				settled = true;
				clearTimeout(timer);
				w.off("message", onMsg);
				w.off("error", onErr);
				w.off("exit", onExit);
				resolve({ ...r, dead });
			};
			const onMsg = (m) => finish(m, false);
			const onErr = (e) => finish({ ok: false, seconds: (performance.now() - t0) / 1000, error: `worker crashed: ${String(e?.message ?? e).slice(0, 400)}` }, true);
			const onExit = (c) => finish({ ok: false, seconds: (performance.now() - t0) / 1000, error: `worker exited (code ${c})` }, true);
			const timer = setTimeout(() => {
				w.terminate();
				finish({ ok: false, seconds: BUDGET_S, error: `timeout after ${BUDGET_S} s (worker terminated)` }, true);
			}, BUDGET_S * 1000);
			w.on("message", onMsg);
			w.once("error", onErr);
			w.once("exit", onExit);
			w.postMessage({ inputs: it.inputs, out: it.out });
		});

	let done = 0;
	let total = 0;
	const pass = async (queue, retry) => {
		total = queue.length;
		done = 0;
		const lanes = Array.from({ length: Math.min(jobsN, queue.length) }, async () => {
			let w = await spawn();
			for (let it = queue.shift(); it; it = queue.shift()) {
				const r = await runOne(w, it);
				if (r.dead) {
					try { unlinkSync(`${it.out}.part`); } catch {}
					await w.terminate();
					w = await spawn();
				}
				const secs = Math.round(r.seconds * 1000) / 1000;
				if (retry) retries.push({ doc: it.doc, attempt_1: it.first, attempt_2: { ok: r.ok, error: r.error ?? "", seconds: secs } });
				if (r.ok) {
					timings[it.doc] = secs;
					info[it.doc] = r.info;
				} else if (retry) {
					failures.push({ doc: it.doc, stage: "generate", error: r.error, attempts: [it.first, { error: r.error, seconds: secs }] });
				} else {
					failures.push({ doc: it.doc, stage: "generate", error: r.error, seconds: secs });
				}
				done++;
				if (done % 10 === 0 || done === total) save();
				if (done % 25 === 0 || done === total || retry || !r.ok)
					console.log(`${retry ? "retry " : ""}${done}/${total} ${it.doc} ${r.ok ? "ok" : `FAIL ${r.error.slice(0, 160)}`} (${secs.toFixed(1)}s; ${failures.length} failed)`);
			}
			await w.terminate();
		});
		await Promise.all(lanes);
	};

	try {
		await pass([...todo], false);
		if (!flag("--no-retry")) {
			const docs = new Set(items.map((i) => i.doc));
			const again = [];
			const keep = [];
			for (const f of failures) {
				if (f.error.startsWith("timeout") && !f.attempts && docs.has(f.doc)) {
					again.push({ ...items.find((i) => i.doc === f.doc), first: { error: f.error, seconds: f.seconds } });
				} else keep.push(f);
			}
			if (again.length) {
				failures = keep;
				console.log(`[${lane}] retrying ${again.length} timed-out item(s) once`);
				await pass(again, true);
			}
		}
	} finally {
		save();
	}
	const written = items.filter((i) => existsSync(i.out)).length;
	console.log(`[${lane}] ${written} of ${items.length} outputs present, ${failures.length} failures recorded`);
	process.exit(0);
}
