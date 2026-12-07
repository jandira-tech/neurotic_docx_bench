// @matbee/libreoffice-converter 2.7.2 (npm; LibreOffice compiled to WebAssembly) converting set convert_1000.
// This is the Word-to-PDF engine of bentopdf 2.8.12 (alam00000/bentopdf, which depends on ^2.5.0 and calls
// WorkerBrowserConverter.convert(file, {outputFormat: 'pdf'}) with no fonts or filter options); here its Node
// worker, as its README recommends for servers: createWorkerConverter() once, then
// converter.convert(buffer, {outputFormat: 'pdf', inputFormat: 'docx'}) per document, defaults (the fonts in its
// own WASM data file). A document over 300 s, or a rejection, is a failure; after a timeout the worker is rebuilt.
//   node results/edition_2612/lo_wasm_pdf.mjs <lane> [--limit N]
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const { createWorkerConverter } = require('./bin/libreoffice-converter-2.7.2/node_modules/@matbee/libreoffice-converter/dist/server.cjs');

const lane = process.argv[2];
const li = process.argv.indexOf('--limit');
const limit = li > 0 ? Number(process.argv[li + 1]) : undefined;
const run = path.join('results/edition_2612/work/convert', lane);
const pdfDir = path.join(run, 'pdf');
fs.mkdirSync(pdfDir, { recursive: true });
const lines = fs.readFileSync('results/sets/convert_1000.csv', 'utf8').trim().split('\n');
const head = lines[0].split(',');
const iStem = head.indexOf('stem'), iDocx = head.indexOf('docx');
const rows = lines.slice(1).map((l) => l.split(',')).map((c) => ({ stem: c[iStem], docx: c[iDocx] })).slice(0, limit);

const failures = [], timings = {};
let conv = await createWorkerConverter();
const withTimeout = (p, ms) => Promise.race([p, new Promise((_, rej) => setTimeout(() => rej(new Error(`timeout after ${ms / 1000} s`)), ms))]);
let n = 0;
for (const r of rows) {
  n++;
  const dest = path.join(pdfDir, `${r.stem}.pdf`);
  if (fs.existsSync(dest)) continue;
  const t0 = performance.now();
  try {
    const res = await withTimeout(conv.convert(fs.readFileSync(r.docx), { outputFormat: 'pdf', inputFormat: 'docx' }), 300000);
    if (!res?.data?.length) throw new Error('empty PDF');
    fs.writeFileSync(dest + '.tmp', res.data);
    fs.renameSync(dest + '.tmp', dest);
    timings[r.stem] = (performance.now() - t0) / 1000;
  } catch (e) {
    failures.push({ doc: r.stem, stage: 'generate', error: String(e?.message || e).slice(0, 600) });
    if (/timeout/.test(String(e?.message))) {
      try { await withTimeout(conv.destroy(), 30000); } catch {}
      conv = await createWorkerConverter();
    }
  }
  if (n % 50 === 0) console.log(`${n}/${rows.length}, ${failures.length} failed`);
}
await conv.destroy();
fs.writeFileSync(path.join(run, 'generate_failures.json'), JSON.stringify(failures, null, 2));
fs.writeFileSync(path.join(run, 'generate_timings.json'), JSON.stringify(timings));
console.log(`[${lane}] ${rows.length - failures.length} of ${rows.length} written, ${failures.length} failed`);
process.exit(0);
