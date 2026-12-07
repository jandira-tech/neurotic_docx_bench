// One safe-docx compare in its own process (the generator's call: compareDocuments, author
// "safe-docx"; 0.26 has one engine, so no engine option), so cli_lanes.py can time a pair out.
//   node results/edition_2612/safe_docx_one.mjs <base> <next> <out>
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";

const [base, next, out] = process.argv.slice(2);
const entry = path.resolve("results/edition_2612/bin/safe-docx-0.26.1/node_modules/@usejunior/docx-compare/dist/index.js");
const { compareDocuments } = await import(pathToFileURL(entry).href);
const result = await compareDocuments(new Uint8Array(readFileSync(base)), new Uint8Array(readFileSync(next)), { author: "safe-docx" });
const doc = result?.document;
const bytes = doc instanceof Uint8Array ? doc : new Uint8Array(doc ?? []);
if (bytes.length === 0) throw new Error("safe-docx compareDocuments returned empty output");
writeFileSync(out, bytes);
