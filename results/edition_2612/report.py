"""Write results/edition_2612/REPORT.md (and report.json) from the edition's own measured files.

    uv run python results/edition_2612/report.py

Nothing here is computed twice: redline figures are measure.py's summaries
(``scores_<lane>_set-redline_1000.json``), tracks are tracks.py's, conversions are
``bench docx-to-pdf``'s reports (``results/docx_to_pdf_<lane>_set-convert_1000.json``). The report
adds only counts read from the lane folders (redlines generated, Word PDFs, reused PDFs), the
cross-interface byte-identity table and the generation-time medians. Lanes still running show what
exists so far and say so. Intent-to-treat (ITT) figures count every missing item as 0.
"""

from __future__ import annotations

import csv
import hashlib
import json
import statistics
from datetime import UTC, datetime
from pathlib import Path

from neurotic_docx_bench.ledger.edition import SEMANTIC_LIMITS_NOTE

E = Path('results/edition_2612')
R = Path('results/redlines_0929_full')
CAL = {'null-baseline', 'word-identity'}
# Colour-free companion scores (secondary, 2026-12): measure.py / tracks.py files rescored with the
# score_nocolor fields (netcup, torch-cpu, same fingerprint), copied here unchanged. A file in R that
# already carries the fields (lanes scored after the change) is read from R.
NC = E / 'nocolor'


def jload(path: Path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def lanes() -> list[str]:
    queue = (E / 'word_queue.txt').read_text().split()
    out = []
    for name in ['jubarte-0.21.0-cli', *queue]:
        if ':' not in name and name not in out:
            out.append(name)
    return out


def fmt(x, nd=2):
    return '' if x is None else (f'{x:.{nd}f}' if isinstance(x, float) else str(x))


def KEYS() -> list[str]:
    return [r['key'] for r in csv.DictReader(open(R / 'set-redline_1000.csv'))]


def subset_itt(score: dict | None) -> tuple:
    """ITT means on the redline_600 subset and on the 400 compares the edition added."""
    if not score:
        return None, None
    from neurotic_docx_bench import pipeline

    s600 = {r['key'] for r in csv.DictReader(open('results/sets/redline_600.csv'))}
    keys = [r['key'] for r in csv.DictReader(open(R / 'set-redline_1000.csv'))]
    rows = score.get('rows', {})
    ov = [(k in s600, pipeline.overall_from_result(rows[k]) if rows.get(k) else 0.0) for k in keys]
    a = [v for in600, v in ov if in600]
    b = [v for in600, v in ov if not in600]
    return (statistics.mean(a) if a else None), (statistics.mean(b) if b else None)


def nocolor_itt(name: str, keys: list[str]) -> tuple:
    """ITT mean and median of the colour-free score over ``keys`` (missing = 0), or (None, None)."""
    from neurotic_docx_bench import pipeline

    for path in (R / name, NC / name):
        doc = jload(path)
        if doc is not None and keys and not doc.get('rows'):  # scored, nothing to score: every item is 0
            return 0.0, 0.0
        rows = (doc or {}).get('rows') or {}
        vals = {k: pipeline.overall_nocolor_from_result(v) for k, v in rows.items() if isinstance(v, dict)}
        if vals and all(v is not None for v in vals.values()):
            itt = [vals.get(k) or 0.0 for k in keys]
            return statistics.mean(itt), statistics.median(itt)
    return None, None


def gen_done(lane: str) -> bool:
    log = E / 'logs' / f'{lane}.generate.log'
    try:
        return ' exit 0 ' in log.read_text().strip().splitlines()[-1]
    except (OSError, IndexError):
        return False


def redline_rows(word_done: set[str]) -> list[dict]:
    rows = []
    for lane in lanes():
        d = R / lane
        docx = sorted((d / 'docx').glob('*.docx')) if (d / 'docx').is_dir() else []
        fails = jload(d / 'generate_failures.json') or []
        timings = jload(d / 'generate_timings.json') or {}
        pdfs = len(list((d / 'pdf_by_word').glob('*.pdf'))) if (d / 'pdf_by_word').is_dir() else 0
        reused = sum(1 for _ in (d / 'reused.jsonl').open()) if (d / 'reused.jsonl').is_file() else 0
        score = jload(R / f'scores_{lane}_set-redline_1000.json')
        s = (score or {}).get('summary', {})
        o, oi = s.get('overall', {}), s.get('overall_itt', {})
        itt600, itt400 = subset_itt(score)
        nc_mean, nc_median = nocolor_itt(f'scores_{lane}_set-redline_1000.json', KEYS())
        rows.append({
            'lane': lane, 'calibration': lane in CAL, 'redlines': len(docx), 'generate_failures': len(fails),
            'word_pdfs': pdfs, 'reused_pdfs': reused, 'word_done': lane in word_done,
            'scored': s.get('scored'), 'itt_mean': oi.get('mean'), 'itt_median': oi.get('median'),
            'mean': o.get('mean'), 'median': o.get('median'), 'exact_100': o.get('exact_100'),
            'at_least_90': o.get('at_least_90'), 'below_50': oi.get('below_50'),
            'ink_jaccard': (s.get('ink_jaccard') or {}).get('median'),
            'itt600': itt600, 'itt400': itt400, 'nocolor_itt_mean': nc_mean, 'nocolor_itt_median': nc_median,
            # the TS and SuperDoc generators record nanoseconds, the edition's own scripts seconds
            'gen_median_s': (lambda m: m / 1e9 if m > 1e4 else m)(statistics.median(timings.values())) if timings else None,
            'status': 'scored' if score else ('Word done, scoring' if lane in word_done else
                                              ('in Word queue' if gen_done(lane) else 'generating')),
        })
    return rows


def track_rows() -> list[dict]:
    out = []
    for lane in lanes():
        row = {'lane': lane}
        for track in ('accepted', 'rejected'):
            s = (jload(R / f'scores_{track}_{lane}_set-redline_1000.json') or {}).get('summary', {})
            row[track] = s
            name = f'scores_{track}_{lane}_set-redline_1000.json'
            keys = (jload(R / name) or {}).get('keys') or (jload(NC / name) or {}).get('keys') or []
            row[f'{track}_nocolor'] = dict(zip(('itt_mean', 'itt_median'), nocolor_itt(name, keys))) if keys else {}
        out.append(row)
    return out


def convert_rows() -> list[dict]:
    out = []
    for p in sorted(Path('results').glob('docx_to_pdf_*_set-convert_1000.json')):
        lane = p.name.removeprefix('docx_to_pdf_').removesuffix('_set-convert_1000.json')
        rep = jload(p) or {}
        for name, t in (rep.get('tools') or {}).items():
            out.append({'lane': lane, 'label': name, 'version': t.get('version'), 'n': t.get('itt_n'),
                        'scored': t.get('n_scored'), 'failures': t.get('failures'), 'itt_mean': t.get('mean'),
                        'itt_median': t.get('median'), 'perfect': t.get('perfects'),
                        'mean': (t.get('aggregate') or {}).get('mean'),
                        'median': (t.get('aggregate') or {}).get('median'),
                        'backend': rep.get('scorer_backend')})
    return out


def identity_pairs() -> list[tuple[str, str, int, int]]:
    pairs = [('jubarte-0.21.0-wasm-browser', 'jubarte-0.21.0-wasm-node'),
             ('docxodus-17.1.0-browser', 'docxodus-17.1.0'),
             ('jubarte-js-0.2.0-ast-browser', 'jubarte-js-0.2.0-ast'),
             ('jubarte-js-0.2.0-lossless-browser', 'jubarte-js-0.2.0-lossless'),
             ('jubarte-js-0.2.0-mcp', 'jubarte-js-0.2.0-lossless'),
             ('jubarte-0.21.0-mcp-rust', 'jubarte-0.21.0-cli'),
             ('jubarte-0.21.0-inproc', 'jubarte-0.21.0-cli'),
             ('jubarte-0.21.0-python', 'jubarte-0.21.0-cli'),
             ('jubarte-0.21.0-mcp-python', 'jubarte-0.21.0-cli'),
             ('docxodus-csharp-17.1.0', 'docxodus-17.1.0'),
             ('superdoc-node-2.34.0', 'superdoc-2.34.0'),
             ('safe-docx-0.26.1-mcp', 'safe-docx-0.26.1'),
             ('folio-0.89.0-emit', 'folio-0.89.0')]

    def shas(lane):
        return {p.name[:-len(f'_{lane}.docx')]: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in (R / lane / 'docx').glob('*.docx')} if (R / lane / 'docx').is_dir() else {}
    out = []
    for a, b in pairs:
        x, y = shas(a), shas(b)
        common = set(x) & set(y)
        out.append((a, b, sum(x[k] == y[k] for k in common), len(common)))
    return out


def main() -> None:
    word_done = set((E / 'word_done.txt').read_text().split()) if (E / 'word_done.txt').is_file() else set()
    red, tracks, conv, ident = redline_rows(word_done), track_rows(), convert_rows(), identity_pairs()
    # semantic score (functional lens): functional_scores.py's summary, attached to each redline lane
    sem = jload(E / 'functional_summary.json') or {}
    for r in red:
        f = (sem.get('lanes') or {}).get(r['lane']) or {}
        r['semantic_both_ok'], r['semantic_accept_ok'], r['semantic_reject_ok'] = (
            f.get('both_ok'), f.get('accept_ok'), f.get('reject_ok'))
    now = datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')
    L = [f'# Edition 2026-12: every tool, its newest release, every interface ({now})', '',
         'Sets: redline_1000 (Word for Mac compares; Word renders both sides) and convert_1000 (Word\'s own PDFs).',
         'Method, versions and rules: [RUN.md](RUN.md). ITT counts every missing redline, Word export or PDF as 0;',
         '"scored" figures are over what was scored. Calibration rows are not tools.',
         'redline_1000 is redline_600 plus 400 compares drawn from the rest of the pool; the 600 hold the 234',
         'curated jubarte.pro cases and score higher for every tool, so both subsets are shown.',
         'Primary scores are unchanged. The last redline column and the last tracks column are a secondary,',
         'colour-free score: the same scorer with the colour term (weight 0.15) taken out of every page score.',
         'Word colours revisions by author per session, so revision colour in a redline is partly a lottery;',
         'see RUN.md, "Revision colour is a lottery in redline scores". Conversions carry no revisions and keep one score.',
         'Semantic: the bench accepts (rejects) every change of the redline with its own neutral machinery and checks the',
         'text equals the next (base) document; "semantic ok" is the share of pairs where both hold (ITT, n = 989;',
         f'per-lane detail in [FUNCTIONAL.md](FUNCTIONAL.md)). {SEMANTIC_LIMITS_NOTE}', '',
         '## Redlines vs Word\'s compare (redline_1000)', '',
         '| lane | status | redlines | gen. failures | Word PDFs (reused) | scored | mean: scored (ITT) | median: scored (ITT) | =100 | >=90 | <50 (ITT) | ink Jaccard med. | ITT mean, 600 subset | ITT mean, 400 added | gen. s (median) | colour-free ITT mean (median) | semantic ok % (accept / reject) |',
         '|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|']
    for r in sorted(red, key=lambda r: (r['calibration'], -(r['itt_mean'] or -1))):
        L.append(f'| {r["lane"]}{" (calibration)" if r["calibration"] else ""} | {r["status"]} | {r["redlines"]} | '
                 f'{r["generate_failures"]} | {r["word_pdfs"]} ({r["reused_pdfs"]}) | {fmt(r["scored"])} | '
                 f'{fmt(r["mean"])} ({fmt(r["itt_mean"])}) | {fmt(r["median"])} ({fmt(r["itt_median"])}) | '
                 f'{fmt(r["exact_100"])} | {fmt(r["at_least_90"])} | {fmt(r["below_50"])} | {fmt(r["ink_jaccard"], 3)} | '
                 f'{fmt(r["itt600"])} | {fmt(r["itt400"])} | '
                 f'{fmt(r["gen_median_s"], 3)} | {fmt(r["nocolor_itt_mean"])} ({fmt(r["nocolor_itt_median"])}) | '
                 f'{fmt(r["semantic_both_ok"], 1)} ({fmt(r["semantic_accept_ok"], 1)} / {fmt(r["semantic_reject_ok"], 1)}) |')
    L += ['', '## Accepted / rejected tracks (Word accepts / rejects every change of the lane\'s redline)', '',
          'Against Word\'s own compare accepted (107 compares) / rejected (105) by Word.', '',
          '| lane | accepted ITT mean | accepted ITT median | accepted scored | rejected ITT mean | rejected ITT median | rejected scored | colour-free ITT mean: accepted / rejected |',
          '|---|---|---|---|---|---|---|---|']
    for t in tracks:
        a, rj = t['accepted'], t['rejected']
        if a or rj:
            L.append(f'| {t["lane"]} | {fmt(a.get("itt_mean"))} | {fmt(a.get("itt_median"))} | {fmt(a.get("n_scored"))}/{fmt(a.get("n"))} | '
                     f'{fmt(rj.get("itt_mean"))} | {fmt(rj.get("itt_median"))} | {fmt(rj.get("n_scored"))}/{fmt(rj.get("n"))} | '
                     f'{fmt(t["accepted_nocolor"].get("itt_mean"))} / {fmt(t["rejected_nocolor"].get("itt_mean"))} |')
    L += ['', '## DOCX to PDF vs Word\'s PDF (convert_1000, ITT over 1000)', '',
          ('Mean and median read `scored (ITT)`: over the documents the lane converted, then (in brackets) over all '
           '1000 with each failure counted as 0. Lanes are ranked by the ITT mean.'), '',
          '| lane | version | scored | failures | mean: scored (ITT) | median: scored (ITT) | =100 | scorer |',
          '|---|---|---|---|---|---|---|---|']
    for c in sorted(conv, key=lambda c: -(c['itt_mean'] or 0)):
        L.append(f'| {c["lane"]} | {c["version"]} | {c["scored"]} | {c["failures"]} | '
                 f'{fmt(c["mean"])} ({fmt(c["itt_mean"])}) | {fmt(c["median"])} ({fmt(c["itt_median"])}) | '
                 f'{fmt(c["perfect"])} | {c["backend"]} |')
    L += ['', '## Same engine, other interface: byte-identical redlines', '',
          '| lane | vs | identical | of common pairs |', '|---|---|---|---|']
    L += [f'| {a} | {b} | {n} | {m} |' for a, b, n, m in ident]
    L.append('')
    (E / 'REPORT.md').write_text('\n'.join(L))
    (E / 'report.json').write_text(json.dumps({'generated': now, 'redlines': red, 'tracks': tracks,
                                               'conversions': conv, 'identity': ident}, indent=1))
    print('\n'.join(L[:40]))


if __name__ == '__main__':
    main()
