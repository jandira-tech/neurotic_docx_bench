// One BetterOffice compare in its own process (npm @betteroffice/docx 0.6.1, Apache-2.0), so cli_lanes.py can
// time a pair out.
//   node results/edition_2612/betteroffice_one.mjs <base> <next> <out>
// The documented call (README "Compare documents"; docs.betteroffice.dev/docs/javascript#compare-docx-files-into-tracked-changes):
//   compareDocx(original, revised, { author, date }) -> { ok: true, docx, changes, diagnostics } | { ok: false, diagnostics }
// Options: author "Redline" and date 1970-01-01T00:00:00Z (the other lanes' attribution); granularity "word" (the
// default); unsupported "fail" (the default: neither mode ever returns a document while a blocking condition exists,
// "report" only collects more diagnostics, so the default is the faster equal choice); no `limits` (the docs say
// limits "can tighten the documented v1 bounds"; 0.6.1 rejects a raised one, so the defaults are the most it allows).
// A refusal ({ ok: false }) is a failure: its first diagnostics go to stderr and the script exits 1.
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [base, next, out] = process.argv.slice(2);
const entry = path.resolve("results/edition_2612/bin/betteroffice-0.6.1/node_modules/@betteroffice/docx/dist/core.mjs");
const { compareDocx } = await import(pathToFileURL(entry).href);
const options = { author: "Redline", date: "1970-01-01T00:00:00Z", granularity: "word", unsupported: "fail" };
const result = await compareDocx(new Uint8Array(readFileSync(base)), new Uint8Array(readFileSync(next)), options);
if (!result.ok) {
  for (const d of result.diagnostics.slice(0, 5)) console.error(`betteroffice refused: ${d.severity} ${d.code}: ${d.message}`);
  process.exit(1);
}
if (!result.docx || result.docx.length === 0) throw new Error("betteroffice compareDocx returned an empty document");
writeFileSync(out, result.docx);
console.log(`changes ${result.changes.length}, diagnostics ${result.diagnostics.length}`);
process.exit(0);
