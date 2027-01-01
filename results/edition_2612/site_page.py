"""Write the edition's page for the gh-pages site: <site>/edition-2026-12/index.html (and its badges).

    uv run python results/edition_2612/site_page.py site

Reads only the edition's own records: report.json (lanes, fidelity), awards.json (awards, stars),
corrections.json (dated corrections: old and new values), results/edition_2612_winword/summary.json (the same lanes
against Word for Windows) and results/bombs_2612/scores.json (hostile inputs: status, score and outcome counts per lane). Security flags are not
shown here; they go to maintainers privately first. The page reuses the site's tokens.css and arthur-law.css.
"""

from __future__ import annotations

import html
import json
import shutil
import sys
from pathlib import Path

from neurotic_docx_bench.ledger.edition import SEMANTIC_LIMITS_NOTE

E = Path('results/edition_2612')
WINDOWS = Path('results/edition_2612_winword/summary.json')
BOMBS = Path('results/bombs_2612/scores.json')
BADGES = Path('docs/badges/v2')
REPO = 'https://github.com/jandira-tech/neurotic_docx_bench'
HF = 'https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures'
SLUG = 'edition-2026-12'
STARS = {3: '★★★', 2: '★★☆', 1: '★☆☆'}
OUTCOMES = (('refused', 'refused'), ('bounded completion', 'completed'), ('crashed', 'crashed'),
            ('timeout/hang', 'timeout'), ('memory guard', 'memory guard'), ('confirmed OOM', 'OOM'),
            ('unknown failure', 'unverified'))

CSS = """
.ed table{border-collapse:collapse;width:100%;font-size:14px;margin-top:12px}
.ed th,.ed td{border-bottom:1px solid var(--faint);padding:6px 8px;text-align:left;vertical-align:top}
.ed th{font-family:var(--mono);font-size:12px;text-transform:none;color:var(--muted);font-weight:600}
.ed td.n,.ed th.n{text-align:right;font-family:var(--mono);font-variant-numeric:tabular-nums}
.ed tr.cal td{color:var(--muted)}
.ed .scroll-x{overflow-x:auto}
.ed .badges img{margin:4px 8px 4px 0;vertical-align:middle}
.ed .award td img{display:block}
.ed .stars{color:#bf8700;letter-spacing:2px}
.ed p.note{max-width:860px}
.ed h1.h1{font-size:clamp(36px,4.4vw,48px);line-height:1.1}
.ed h2{font-size:28px;line-height:1.2;margin-top:56px}
.ed h3{font-size:20px;line-height:1.3}
"""


def esc(x) -> str:
    return html.escape(str(x))


def num(x, nd=2) -> str:
    return '' if x is None else f'{x:.{nd}f}'


def table(head: list[tuple[str, bool]], rows: list[list[str]], classes: list[str] | None = None) -> str:
    th = ''.join(f'<th class="n">{esc(h)}</th>' if n else f'<th>{esc(h)}</th>' for h, n in head)
    body = []
    for i, r in enumerate(rows):
        cls = f' class="{classes[i]}"' if classes and classes[i] else ''
        tds = ''.join(f'<td class="n">{c}</td>' if n else f'<td>{c}</td>' for c, (_, n) in zip(r, head))
        body.append(f'<tr{cls}>{tds}</tr>')
    return f'<div class="scroll-x"><table><thead><tr>{th}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def section(id_: str, title: str, note: str, inner: str) -> str:
    return (f'<section class="mt-72" id="{id_}"><div class="section-head"><h2>{esc(title)}</h2></div>'
            f'<p class="note mt-12">{note}</p>{inner}</section>')


def awards_html(awards: dict, out: Path) -> str:
    rows = []
    for a in awards['awards']:
        files = sorted((BADGES / 'winners').glob(f"award-{a['award']}-*-{slug(a['winner'])}.svg"))
        img = ''.join(f'<img src="badges/winners/{esc(f.name)}" alt="{esc(a["title"])}: {esc(a["winner"])}" height="36">'
                      for f in files[:1])
        ru = ', '.join(f'{esc(t)} {s:.2f}' for t, s in a.get('runner_up') or [])
        rows.append([esc(a['award']), esc(a['title']), img, f'<a href="https://github.com/{esc(a["repo"])}">'
                     f'{esc(a["winner"])}</a>', f'<span class="mono">{esc(a["lane"])}</span>', num(a['score']), ru])
    return table([('#', False), ('Award', False), ('Badge', False), ('Holder', False), ('Lane', False),
                  ('ITT mean', True), ('Runners-up', False)], rows, ['award'] * len(rows))


def slug(name: str) -> str:
    return ''.join(c if c.isalnum() else '-' for c in name.lower()).strip('-').replace('--', '-')


def stars_html(awards: dict) -> str:
    out = []
    for track, title in (('convert', 'DOCX→PDF'), ('redline', 'Redline')):
        rows = [[str(s['rank']), f'<a href="https://github.com/{esc(s["repo"])}">{esc(s["tool"])}</a>',
                 f'<span class="mono">{esc(s["lane"])}</span>', num(s['score']),
                 f'<span class="stars">{STARS.get(s.get("stars"), "")}</span>']
                for s in awards['stars'][track]]
        out.append(f'<h3 class="mt-24">{title}</h3>' + table(
            [('Rank', True), ('Tool', False), ('Best lane', False), ('ITT mean', True), ('Stars', False)], rows))
    return ''.join(out)


def win(cell: dict | None) -> str:
    """A stored Word for Windows ITT mean; blank when the lane was not scored there."""
    return num((cell or {}).get('itt_mean'))


def conversions_html(rep: dict, windows: dict) -> str:
    rows = sorted(rep['conversions'], key=lambda r: -(r['itt_mean'] or 0))
    return table([('Lane', False), ('Version', False), ('Docs', True), ('Scored', True), ('Failures', True),
                  ('ITT mean', True), ('ITT median', True), ('Mean (scored)', True), ('=100', True),
                  ('Windows ITT mean', True)],
                 [[f'<span class="mono">{esc(r["lane"])}</span>', esc(r.get('version') or ''), str(r['n']),
                   str(r['scored']), str(r['failures']), num(r['itt_mean']), num(r['itt_median']), num(r['mean']),
                   str(r.get('perfect') or 0), win(windows['conversions'].get(r['lane']))] for r in rows])


def redlines_html(rep: dict, windows: dict) -> str:
    rows = sorted(rep['redlines'], key=lambda r: -(r['itt_mean'] or 0))
    return table([('Lane', False), ('Redlines', True), ('Scored', True), ('ITT mean', True), ('ITT median', True),
                  ('Mean (scored)', True), ('=100', True), ('≥90', True), ('<50', True), ('Colour-free ITT mean', True),
                  ('Windows ITT mean', True),
                  ('Semantic ok %', True), ('Accept ok %', True), ('Reject ok %', True)],
                 [[f'<span class="mono">{esc(r["lane"])}</span>' + (' (calibration)' if r.get('calibration') else ''),
                   str(r['redlines']), str(r['scored']), num(r['itt_mean']), num(r['itt_median']), num(r['mean']),
                   str(r['exact_100']), str(r['at_least_90']), str(r['below_50']), num(r.get('nocolor_itt_mean')),
                   win(windows['redlines'].get(r['lane'])),
                   num(r.get('semantic_both_ok'), 1), num(r.get('semantic_accept_ok'), 1), num(r.get('semantic_reject_ok'), 1)]
                  for r in rows], ['cal' if r.get('calibration') else '' for r in rows])


def tracks_html(rep: dict, windows: dict) -> str:
    rows = sorted(rep['tracks'], key=lambda r: -((r.get('accepted') or {}).get('itt_mean') or 0))
    def g(r, k, f):
        return num((r.get(k) or {}).get(f))
    return table([('Lane', False), ('Accept all: ITT mean', True), ('colour-free', True),
                  ('Reject all: ITT mean', True), ('colour-free', True),
                  ('Windows accept all: ITT mean', True), ('Windows reject all: ITT mean', True)],
                 [[f'<span class="mono">{esc(r["lane"])}</span>', g(r, 'accepted', 'itt_mean'),
                   g(r, 'accepted_nocolor', 'itt_mean'), g(r, 'rejected', 'itt_mean'), g(r, 'rejected_nocolor', 'itt_mean'),
                   *(win((windows['tracks'].get(r['lane']) or {}).get(k)) for k in ('accepted', 'rejected'))]
                  for r in rows])


def corrections_html(records: list[dict]) -> str:
    out = []
    for c in reversed(records):
        who = ' and '.join(f'{esc(r["name"])} (<a href="{REPO}/issues/{r["issue"]}">#{r["issue"]}</a>)' for r in c['reported_by'])
        out.append(f'<h3 class="mt-24">{esc(c["date"])}: {esc(", ".join(c["columns"]))}</h3>'
                   + ''.join(f'<p class="note mt-12">{esc(t)}</p>' for t in c['text'])
                   + f'<p class="note mt-12">Reported by {who}.</p>')
        head = [('Lane', False), *((f'{col}: {k}', True) for col in c['columns'] for k in ('was', 'now'))]
        lanes = sorted(c['lanes'].items(), key=lambda x: -x[1]['now'][0])
        out.append(table(head, [[f'<span class="mono">{esc(lane)}</span>',
                                 *(num(v[k][i], 1) for i in range(len(c['columns'])) for k in ('was', 'now'))]
                                for lane, v in lanes]))
    return ''.join(out)


def bombs_html(b: dict) -> str:
    lanes = [ln for ln in b['lanes'] if ln['status'] in ('complete', 'partial', 'adapter broken')
             and ln['wall_limit'] == 300.0]
    lanes.sort(key=lambda ln: (ln['operation'], -(ln['mean'] or -1)))
    rows = []
    for ln in lanes:
        status = ln['status'] + (f" ({ln['measured']}/{ln['expected']})" if ln['status'] == 'partial' else '')
        rows.append([f'<span class="mono">{esc(ln["lane"])}</span>', esc(ln['operation']), esc(ln['isolation']),
                     esc(status), '' if ln['mean'] is None else f"{100 * ln['mean']:.1f}",
                     *(str(ln['outcomes'].get(k, 0)) for k, _ in OUTCOMES)])
    return table([('Lane', False), ('Operation', False), ('Isolation', False), ('Status', False), ('Score', True),
                  *((h, True) for _, h in OUTCOMES)], rows)


def main(site: Path) -> None:
    rep = json.loads((E / 'report.json').read_text())
    awards = json.loads((E / 'awards.json').read_text())
    bombs = json.loads(BOMBS.read_text())
    windows = json.loads(WINDOWS.read_text())
    corrections = json.loads((E / 'corrections.json').read_text())
    out = site / SLUG
    if out.exists():
        shutil.rmtree(out)
    (out / 'badges').mkdir(parents=True)
    shutil.copytree(BADGES / 'winners', out / 'badges' / 'winners')
    for f in BADGES.glob('*.svg'):
        shutil.copy2(f, out / 'badges' / f.name)
    star_imgs = ''.join(f'<img src="badges/stars-{t}-{n}.svg" alt="{t} {n} of 3 stars" height="20">'
                        for t in ('pdf', 'redline') for n in (3, 2, 1))
    benched = ''.join(f'<img src="badges/{n}" alt="BENCHED!" height="20">'
                      for n in ('benched-shield.svg', 'benched-pill.svg', 'benched-legal.svg'))
    blob = f'{REPO}/blob/main'
    body = [
        '<header class="mt-56">',
        f'<p class="bench-badge">neurotic_docx_bench 1.1.0 · edition 2026-12 · generated {esc(rep["generated"][:10])}</p>',
        '<h1 class="h1">Edition 2026-12: every tool, its newest release, every interface.</h1>',
        ('<p class="lead">1000 documents converted to PDF and 1000 redline pairs, each scored against Microsoft '
         'Word’s own output: visually, page by page, and semantically, by accepting and rejecting every tracked change. CLIs, MCP servers, Node, browser, WASM, Python, Rust and .NET packages are '
         'separate lanes; a tool is ranked by its best lane. The headline figure is the ITT mean: a document a tool '
         'failed counts as 0. A new hostile-input track runs 55 malformed or malicious packages against every tool in '
         'a disposable sandbox. Unless a column says Windows, the scores are against Word for Mac. The Windows columns '
         f'score the lanes against {esc(windows["oracle"])}.</p>'),
        (f'<p class="note mt-12">Method and versions: <a href="{blob}/results/edition_2612/RUN.md">RUN.md</a> · full tables: '
         f'<a href="{blob}/results/edition_2612/REPORT.md">REPORT.md</a> · against Word for Windows: '
         f'<a href="{blob}/results/edition_2612_winword/REPORT.md">edition_2612_winword/REPORT.md</a> · hostile inputs: '
         f'<a href="{blob}/docs/bombs.md">docs/bombs.md</a> · fixtures: <a href="{HF}">Hugging Face</a> · '
         f'reproduce a lane: <span class="mono">uv run python scripts/reproduce/reproduce.py --lane &lt;lane&gt;</span>'
         '</p>'),
        (f'<p class="note mt-12">Corrected on {esc(corrections[-1]["date"])}: '
         f'{esc(", ".join(corrections[-1]["columns"]))}. <a href="#corrections">Old and new values</a>.</p>'),
        f'<p class="badges mt-12">{benched}</p>',
        '</header>',
        section('awards', 'Awards', 'Ten categories, decided on the ITT mean of the tool’s best eligible lane. '
                'jubarte and jubarte-js (made by the bench’s authors) and calibration lanes are not eligible. '
                'Awards and stars were given on 2026-12-07; the versions maintainers asked for afterwards '
                '(docs/REQUESTS_20261216.md) are scored in the tables below and leave them unchanged.',
                awards_html(awards, out)),
        section('stars', 'Stars', 'Per track, jubarte included: the top three tools get three stars; of the rest the '
                f'upper half gets two and the lower half one.</p><p class="badges mt-12">{star_imgs}',
                stars_html(awards)),
        section('conversion', 'DOCX→PDF (convert_1000)', 'Every lane’s PDF against Word’s PDF of the same document. '
                'In the Windows column the tool’s Windows build ran where one exists, and otherwise its Linux '
                'container.',
                conversions_html(rep, windows)),
        section('redline', 'Redlines vs Word’s compare (redline_1000)', 'The tool’s redline DOCX, printed by Word, '
                'against Word’s own compare of the same pair. The colour-free column drops the revision-colour term, '
                'since Word colours revisions per author and session. The Windows column scores the same redlines, without '
                'the two pairs Word for Windows gave no reference for. Semantic: the bench accepts (rejects) every change '
                'with its own neutral machinery and checks the text equals the revised (original) document; '
                '<em>semantic ok</em> is the share of the 989 text-changing pairs where both hold, a missing redline '
                f'counting as a fail (<a href="{blob}/results/edition_2612/FUNCTIONAL.md">FUNCTIONAL.md</a>). '
                f'{esc(SEMANTIC_LIMITS_NOTE)}',
                redlines_html(rep, windows)),
        section('tracks', 'Accept all / reject all', 'Word accepts or rejects every revision in the tool’s redline; '
                'the result is scored against the document that should come out.', tracks_html(rep, windows)),
        section('hostile', 'Hostile inputs', 'Each lane, 300 s and 6 GiB per case, no network but a loopback sink. '
                'Score: a refusal that names the problem or a verified bounded output earns 1, a generic error exit '
                '0.75, a slow verified output 0.5, a crash, hang, memory blow-up or unverified output 0. '
                f'<em>Adapter broken</em>: the lane failed the ordinary controls, so its hostile cells are not scored. '
                f'Every cell: <a href="{blob}/results/bombs_2612/RESULTS.md">RESULTS.md</a>. Coordinated disclosure: the '
                f'cases that name a network reference ({", ".join(json.loads(BOMBS.read_text())["embargo"]["cases"])}) '
                f'are withheld for every lane alike until {json.loads(BOMBS.read_text())["embargo"]["until"]}, and the '
                f'scores leave them out.', bombs_html(bombs)),
        section('corrections', 'Corrections', 'What changed on this page after it was published.', corrections_html(corrections)),
        f'<footer class="mt-72"><p class="note"><a href="{REPO}">Repository</a> · corrections welcome as issues; we re-run the lane and credit you.</p></footer>',
    ]
    page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<title>Edition 2026-12 · neurotic_docx_bench</title>\n'
            '<meta name="description" content="Every DOCX→PDF and redline tool at its newest release, scored against Word.">\n'
            '<link rel="stylesheet" href="../tokens.css">\n<link rel="stylesheet" href="../arthur-law.css">\n'
            f'<style>{CSS}</style>\n</head>\n<body>\n<main class="wrap ed">\n' + '\n'.join(body) + '\n</main>\n</body>\n</html>\n')
    (out / 'index.html').write_text(page)
    print(f'wrote {out / "index.html"}')
    write_root(site / 'index.html')


def write_root(root: Path) -> None:
    """The site's root shows the newest edition: it forwards to the edition page, which keeps a stable URL."""
    root.write_text('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
                    f'<title>neurotic_docx_bench</title>\n<link rel="canonical" href="./{SLUG}/">\n'
                    f'<meta http-equiv="refresh" content="0; url=./{SLUG}/">\n</head>\n<body>\n'
                    f'<p>The latest results: <a href="./{SLUG}/">edition {SLUG.removeprefix("edition-")}</a>.</p>\n'
                    '</body>\n</html>\n')
    print(f'wrote {root}')


if __name__ == '__main__':
    main(Path(sys.argv[1] if len(sys.argv) > 1 else 'site'))
