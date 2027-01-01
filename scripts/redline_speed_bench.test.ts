import { describe, it, expect } from "vitest";
import { existsSync, readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import JSZip from "jszip";
import { loadEngine } from "./generate-native-redlines.ts";
import {
	buildPairs,
	collectFixtures,
	defaultCsharpDist,
	defaultCsharpInprocDist,
	defaultRustInprocDist,
	engineMethodId,
	fixturesFromPaths,
	isNativeCliMethod,
	pairsFromCsv,
	mulberry32,
	stats,
} from "./redline_speed_bench.ts";

const SOURCE = "corpus/word/clean/docx";
const haveCorpus = existsSync(SOURCE);
// The 1000-fixture plan tests need the FULL corpus; fixtures live on the HF hub and the
// tracked subset is smaller (277 today), so gate those two on the on-disk docx count.
const haveThousandFixtures =
	readdirSync(SOURCE, { withFileTypes: true }).filter(
		(d) => d.isFile() && d.name.endsWith(".docx"),
	).length >= 1000;

const csharpDist = defaultCsharpDist(process.cwd());
const haveCsharp = existsSync(join(csharpDist, "redline"));
const csharpInprocDist = defaultCsharpInprocDist(process.cwd());
const csharpInprocBin = join(csharpInprocDist, "docxodus-inproc");
const haveCsharpInproc = (() => {
	if (!existsSync(csharpInprocBin)) return false;
	const header = readFileSync(csharpInprocBin).subarray(0, 4);
	if (process.platform === "linux") {
		return header[0] === 0x7f && header[1] === 0x45 && header[2] === 0x4c && header[3] === 0x46;
	}
	return true;
})();
const rustDist = existsSync(
	"src/neurotic_docx_bench/utils/jubarte/jubarte-rust/redline",
)
	? "src/neurotic_docx_bench/utils/jubarte/jubarte-rust"
	: "jubarte-rs-probe";
const haveRust = existsSync(join(rustDist, "redline"));
const rustInprocDist = defaultRustInprocDist(process.cwd());
const haveRustInproc =
	existsSync(join(rustInprocDist, "jubarte-worker")) ||
	existsSync(join(rustInprocDist, "jubarte-inproc"));

const FIXTURE_DIRS = [
	"corpus/word/clean/docx",
	"corpus/word/accept_all/docx",
	"corpus/word/reject_all/docx",
	"corpus/word/with_comments_clean/docx",
	"corpus/word/tracking_without_comments/docx",
	"corpus/word/with_comments_tracking/docx",
];

async function documentXml(bytes: Uint8Array): Promise<string> {
	const zip = await JSZip.loadAsync(bytes);
	return zip.file("word/document.xml")!.async("string");
}

function twoSources(): string[] {
	return readdirSync(SOURCE)
		.filter((f) => f.endsWith(".docx") && !f.startsWith("~$"))
		.slice(0, 2)
		.map((f) => join(SOURCE, f));
}

describe("redline_speed_bench helpers", () => {
	it("engineMethodId maps csharp / rust / wasm aliases", () => {
		expect(engineMethodId("docxodus-csharp")).toBe("docxodus-csharp");
		expect(engineMethodId("docxodus-cs")).toBe("docxodus-csharp");
		expect(engineMethodId("docxodus-csharp-inproc")).toBe(
			"docxodus-csharp-inproc",
		);
		expect(engineMethodId("jubarte-rust-inproc")).toBe("jubarte-rust-inproc");
		expect(engineMethodId("docxodus-wasm")).toBe("docxodus");
		expect(engineMethodId("jubarte-rust")).toBe("jubarte-rust");
		expect(isNativeCliMethod("docxodus-csharp")).toBe(true);
		expect(isNativeCliMethod("docxodus-csharp-inproc")).toBe(false);
		expect(isNativeCliMethod("jubarte-rust-inproc")).toBe(false);
		expect(isNativeCliMethod("docxodus")).toBe(false);
		expect(isNativeCliMethod("jubarte-rust")).toBe(true);
		expect(isNativeCliMethod("jubarte-native")).toBe(false);
	});

	it("mulberry32 is deterministic", () => {
		const a = mulberry32(42);
		const b = mulberry32(42);
		expect([a(), a(), a()]).toEqual([b(), b(), b()]);
	});

	it("stats computes full distribution", () => {
		const s = stats([1, 2, 3, 4, 100]);
		expect(s.n).toBe(5);
		expect(s.min).toBe(1);
		expect(s.max).toBe(100);
		expect(s.median).toBe(3);
		expect(s.throughput_per_s).toBeGreaterThan(0);
	});

	it("buildPairs reaches minPairs with every fixture as base", () => {
		const names = ["a.docx", "b.docx", "c.docx"];
		const bytes = new Map(
			names.map((n) => [n, new Uint8Array([1, 2, 3])] as const),
		);
		const pairs = buildPairs(names, bytes, 10, 7);
		expect(pairs.length).toBe(10);
		const r0Bases = pairs.filter((p) => p.round === 0).map((p) => p.baseName);
		expect(new Set(r0Bases).size).toBe(3);
		expect(pairs.every((p) => p.baseName !== p.nextName)).toBe(true);
	});

	it.runIf(haveCorpus)(
		"collectFixtures gathers unique-by-content fixtures up to target",
		() => {
			const fx = collectFixtures(
				[
					"corpus/word/clean/docx",
					"corpus/word/accept_all/docx",
				],
				50,
			);
			expect(fx.length).toBe(50);
			expect(new Set(fx.map((f) => f.sha1)).size).toBe(50);
		},
	);

	it.runIf(haveThousandFixtures)(
		"collectFixtures can reach 1000 unique when enough corpus exists",
		() => {
			const fx = collectFixtures(FIXTURE_DIRS, 1000);
			expect(fx.length).toBeGreaterThanOrEqual(1000);
			expect(new Set(fx.map((f) => f.sha1)).size).toBe(fx.length);
		},
	);
});

describe("docxodus-csharp engine", () => {
	it.runIf(haveCorpus && haveCsharp)(
		"produces a redline docx with tracked changes via native C# CLI",
		async () => {
			const sources = twoSources();
			expect(sources.length).toBe(2);
			const engine = await loadEngine("docxodus-csharp", csharpDist);
			const out = await engine(
				new Uint8Array(readFileSync(sources[0]!)),
				new Uint8Array(readFileSync(sources[1]!)),
			);
			expect(out).toBeInstanceOf(Uint8Array);
			expect(out.length).toBeGreaterThan(500);
			const xml = await documentXml(out);
			expect(xml.includes("<w:ins") || xml.includes("<w:del")).toBe(true);
		},
		30_000,
	);

	it.runIf(haveCorpus && haveCsharpInproc)(
		"produces a redline via long-lived in-process C# worker",
		async () => {
			const sources = twoSources();
			expect(sources.length).toBe(2);
			const engine = await loadEngine(
				"docxodus-csharp-inproc",
				csharpInprocDist,
			);
			const out = await engine(
				new Uint8Array(readFileSync(sources[0]!)),
				new Uint8Array(readFileSync(sources[1]!)),
			);
			expect(out).toBeInstanceOf(Uint8Array);
			expect(out.length).toBeGreaterThan(500);
			const xml = await documentXml(out);
			expect(xml.includes("<w:ins") || xml.includes("<w:del")).toBe(true);
		},
		30_000,
	);
});

describe("jubarte-rust engine (speed bench path)", () => {
	it.runIf(haveCorpus && haveRust)(
		"produces a redline docx with tracked changes via Rust CLI",
		async () => {
			const sources = twoSources();
			expect(sources.length).toBe(2);
			const engine = await loadEngine("jubarte-rust", rustDist);
			const out = await engine(
				new Uint8Array(readFileSync(sources[0]!)),
				new Uint8Array(readFileSync(sources[1]!)),
			);
			expect(out).toBeInstanceOf(Uint8Array);
			expect(out.length).toBeGreaterThan(500);
			const xml = await documentXml(out);
			expect(xml.includes("<w:ins") || xml.includes("<w:del")).toBe(true);
		},
		30_000,
	);

	it.runIf(haveCorpus && haveRustInproc)(
		"produces a redline via long-lived warm jubarte-inproc worker",
		async () => {
			const sources = twoSources();
			expect(sources.length).toBe(2);
			const engine = await loadEngine("jubarte-rust-inproc", rustInprocDist);
			const out = await engine(
				new Uint8Array(readFileSync(sources[0]!)),
				new Uint8Array(readFileSync(sources[1]!)),
			);
			expect(out).toBeInstanceOf(Uint8Array);
			expect(out.length).toBeGreaterThan(500);
			const xml = await documentXml(out);
			expect(xml.includes("<w:ins") || xml.includes("<w:del")).toBe(true);
		},
		30_000,
	);
});

describe("speed_redlines pair plan", () => {
	it.runIf(haveThousandFixtures)(
		"1000 fixtures × buildPairs yields exactly 5000 pairs",
		() => {
			const fx = collectFixtures(FIXTURE_DIRS, 1000);
			expect(fx.length).toBeGreaterThanOrEqual(1000);
			const slice = fx.slice(0, 1000);
			const bytes = new Map(
				slice.map((f) => [f.name, new Uint8Array([0])] as const),
			);
			const pairs = buildPairs(
				slice.map((f) => f.name),
				bytes,
				5000,
				42,
			);
			expect(pairs.length).toBe(5000);
		},
	);
});

describe("--pairs-csv plan", () => {
	it("pairsFromCsv reads key, base, next and category in file order", () => {
		const rows = pairsFromCsv(
			"key,base,next,category\nk1,a/x.docx,b/y.docx,real\nk2,b/y.docx,a/x.docx,cross\n",
		);
		expect(rows).toEqual([
			{ key: "k1", base: "a/x.docx", next: "b/y.docx", category: "real" },
			{ key: "k2", base: "b/y.docx", next: "a/x.docx", category: "cross" },
		]);
	});

	it("pairsFromCsv rejects a duplicate key or a missing column", () => {
		expect(() => pairsFromCsv("key,base,next\nk,a,b\nk,b,a\n")).toThrow(
			/duplicate/,
		);
		expect(() => pairsFromCsv("key,base\nk,a\n")).toThrow(/next/);
	});

	it.runIf(haveCorpus)(
		"fixturesFromPaths dedupes by content and keeps names unique",
		() => {
			const files = readdirSync(SOURCE)
				.filter((f) => f.endsWith(".docx"))
				.slice(0, 2);
			const a = join(SOURCE, files[0]!);
			const b = join(SOURCE, files[1]!);
			const { fixtures, nameOf } = fixturesFromPaths([a, b, a]);
			expect(fixtures.length).toBe(2);
			expect(nameOf.get(a)).not.toBe(nameOf.get(b));
			expect(new Set(fixtures.map((f) => f.name)).size).toBe(2);
		},
	);
});
