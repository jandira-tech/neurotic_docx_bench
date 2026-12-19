// Diagnostic only (not a lane): BetterOffice compareDocx on redline_1000 in two forms.
// A: the real pair, unsupported:"report" -> every blocking diagnostic code.
// B: body-only pair: original package with the revised word/document.xml swapped in, defaults -> ok?
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { createRequire } from "node:module";
const { unzipSync, zipSync } = createRequire(process.cwd() + "/package.json")("fflate");
const root = process.cwd();
const nm = path.resolve("results/edition_2612/bin/betteroffice-0.6.1/node_modules");
const { compareDocx } = await import(pathToFileURL(nm + "/@betteroffice/docx/dist/core.mjs").href);
const rows = readFileSync("results/sets/redline_1000.csv", "utf8").trim().split("\n").slice(1).map(l => l.split(","));
const opts = { author: "Redline", date: "1970-01-01T00:00:00Z" };
const out = [];
for (const r of rows) {
  const [key, base, , next] = r;
  const a = new Uint8Array(readFileSync(base)), b = new Uint8Array(readFileSync(next));
  const rec = { key };
  try {
    const ra = await compareDocx(a, b, { ...opts, unsupported: "report" });
    rec.A = ra.ok ? "ok" : [...new Set(ra.diagnostics.filter(d => d.severity === "error").map(d => d.code))];
  } catch (e) { rec.A = "throw:" + String(e.message).slice(0, 80); }
  try {
    const za = unzipSync(a), zb = unzipSync(b);
    za["word/document.xml"] = zb["word/document.xml"];
    const bb = zipSync(za);
    const rb = await compareDocx(a, bb, { ...opts, unsupported: "report" });
    rec.B = rb.ok ? "ok" : [...new Set(rb.diagnostics.filter(d => d.severity === "error").map(d => d.code))];
  } catch (e) { rec.B = "throw:" + String(e.message).slice(0, 80); }
  out.push(rec);
}
writeFileSync(process.argv[2], JSON.stringify(out));
console.log("done", out.length);
