// @ansonlai/docx-redline-js 0.11.3 (npm) on set redline_1000, with the bench's own former adapter
// (scripts/generate-native-redlines.ts before 7daeac3a, #88), unchanged in substance. The library
// reconciles TEXT edits into w:ins/w:del on a document's OOXML; it has no document-to-document
// compare, so the pair's two bodies are read as plain text (ingestWordOoxmlToPlainText), the edit is
// reconciled into the base body (applyRedlineToOxml, generateRedlines), the replacement nodes are
// spliced into the base document.xml (its sectPr kept), numbering merged and the package validated.
// #88 retired it only because its workspace package pointed at an unavailable sibling repository;
// the published npm package has no such dependency.
//
//   node results/edition_2612/docx_redline_js.mjs <lane>
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";

const lane = process.argv[2];
const ROOT = process.cwd();
const BIN = path.join(ROOT, "results/edition_2612/bin/docx-redline-js-npm-0.11.3/node_modules");
const req = createRequire(path.join(BIN, "x.js"));
const JSZip = req("jszip");
const xmldom = req("@xmldom/xmldom");
const rl = await import(path.join(BIN, "@ansonlai/docx-redline-js/index.js"));
rl.configureXmlProvider({ DOMParser: xmldom.DOMParser, XMLSerializer: xmldom.XMLSerializer });

const toText = (xml) => {
	const t = rl.ingestWordOoxmlToPlainText(xml);
	return typeof t === "string" ? t : (t?.text ?? "");
};
const spliceIntoBase = (baseXml, nodes) => {
	const doc = new xmldom.DOMParser().parseFromString(baseXml, "application/xml");
	const body = doc.getElementsByTagNameNS("*", "body")[0];
	if (!body) throw new Error("base document.xml has no <w:body>");
	const sectPrs = Array.from(body.childNodes).filter((n) => n.nodeType === 1 && /(^|:)sectPr$/.test(n.nodeName));
	while (body.firstChild) body.removeChild(body.firstChild);
	for (const n of nodes) body.appendChild(doc.importNode(n, true));
	for (const s of sectPrs) body.appendChild(s);
	return new xmldom.XMLSerializer().serializeToString(doc);
};
const redline = async (base, next) => {
	const baseZip = await JSZip.loadAsync(base);
	const baseXml = await baseZip.file("word/document.xml").async("string");
	const nextXml = await (await JSZip.loadAsync(next)).file("word/document.xml").async("string");
	const res = await rl.applyRedlineToOxml(baseXml, toText(baseXml), toText(nextXml), {
		generateRedlines: true,
		numberingXml: await baseZip.file("word/numbering.xml")?.async("string"),
		author: "docx-redline-js",
	});
	const normalized = rl.extractReplacementNodesFromOoxml(res.oxml ?? res.ooxml);
	if (!normalized?.replacementNodes || normalized.replacementNodes.length === 0) {
		throw new Error(`extractReplacementNodesFromOoxml returned no replacementNodes (sourceType=${normalized?.sourceType ?? "unknown"})`);
	}
	baseZip.file("word/document.xml", spliceIntoBase(baseXml, normalized.replacementNodes));
	if (normalized.numberingXml) await rl.ensureNumberingArtifactsInZip(baseZip, normalized.numberingXml);
	await rl.validateDocxPackage(baseZip);
	return baseZip.generateAsync({ type: "uint8array" });
};

const [head, ...lines] = readFileSync("results/redlines_0929_full/set-redline_1000_pairs.csv", "utf8").trim().split(/\r?\n/);
const cols = head.split(",");
const rows = lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [cols[i], v])));
const outDir = path.join(ROOT, "results/redlines_0929_full", lane, "docx");
mkdirSync(outDir, { recursive: true });
const failures = [];
const timings = {};
let n = 0;
for (const r of rows) {
	n++;
	const out = path.join(outDir, `${r.key}_${lane}.docx`);
	if (existsSync(out)) continue;
	const t0 = performance.now();
	try {
		const bytes = await redline(readFileSync(`corpus/word/${r.base}.docx`), readFileSync(`corpus/word/${r.next}.docx`));
		writeFileSync(out, bytes);
		timings[r.key] = (performance.now() - t0) / 1000;
	} catch (e) {
		failures.push({ doc: r.key, stage: "generate", error: String(e?.message ?? e).split("\n")[0].slice(0, 600) });
	}
	if (n % 100 === 0) console.log(`${n}/${rows.length}, ${failures.length} failed`);
}
writeFileSync(path.join(path.dirname(outDir), "generate_failures.json"), JSON.stringify(failures, null, 2));
writeFileSync(path.join(path.dirname(outDir), "generate_timings.json"), JSON.stringify(timings));
console.log(`[${lane}] ${rows.length - failures.length} of ${rows.length} written, ${failures.length} failed`);
