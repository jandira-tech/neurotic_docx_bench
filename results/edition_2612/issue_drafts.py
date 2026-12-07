"""Draft one issue per benched repository: results/edition_2612/issues/<owner>__<repo>.md and issues/INDEX.md.

    uv run python results/edition_2612/awards.py        # first: awards.json
    uv run python results/edition_2612/issue_drafts.py

Drafts only: nothing is posted. Each draft opens with the badges the tool earned (awards, then stars per track),
lists every lane of the tool with its configuration and ITT score, gives the one-command reproduction
(scripts/reproduce/reproduce.py) and the fixtures on Hugging Face (and the ones from the maintainer's own repository),
asks for corrections, offers the BENCHED! badge and a README PR. Ranks are never stated; stars and awards are. Not
drafted: jubarte (ours), the calibration lanes, and a tool that scored 0 (it produced no output to rank).
While lanes are still being scored, drafts say so and are marked provisional in INDEX.md.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
from collections import defaultdict
from pathlib import Path

from neurotic_docx_bench.bombs.report import EMBARGO_UNTIL

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'results/edition_2612'
OUT = E / 'issues'
BENCH = 'https://github.com/jandira-tech/neurotic_docx_bench'
SITE = 'https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/'
RAW = 'https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2'
HF = 'https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures'
EDITION = '2026-12'
# The hostile-input track (bench bombs): its scores.json and append-only runs.jsonl. NDB_BOMBS_DIR points at another
# checkout while the bombs branch is not merged.
BOMBS = Path(os.environ.get('NDB_BOMBS_DIR') or ROOT / 'results/bombs_2612')
# Security-relevant findings never go in a public issue: they are drafted here, outside git, to send privately.
ADVISORIES = E / 'advisories'
FLAGS = ('egress', 'escape', 'leak')

AWARD_FILE = {  # docs/badges/v2/winners/<file> once make_badges.py renders the winner's name in
    '01': 'award-01-pdf-conversion', '02': 'award-02-js-redline', '03': 'award-03-browser-conversion',
    '04': 'award-04-browser-redline', '05': 'award-05-python', '06': 'award-06-rust', '07': 'award-07-wasm-pdf',
    '08': 'award-08-node-pdf', '09': 'award-09-node-redline', '10': 'award-10-wasm-redline',
}
PER_TRACK = {'05': 'Best Python', '06': 'Best Rust'}  # given once per track: the badge names the track


def award_badge(a: dict) -> tuple[str, str | None]:
    """(file stem under docs/badges/v2/winners, label override or None) for one awards.json entry."""
    stem = AWARD_FILE[a['award']]
    if a['award'] in PER_TRACK:
        short = 'pdf' if a['track'] == 'convert' else 'redline'
        return f"{stem}-{short}-{slug(a['winner'])}", f"{PER_TRACK[a['award']]} {'PDF' if short == 'pdf' else 'redline'}"
    return f"{stem}-{slug(a['winner'])}", None


TRACK = {'convert': 'DOCX→PDF', 'redline': 'redline (compare two DOCX into tracked changes)'}
STAR_FILE = {'convert': 'stars-pdf', 'redline': 'stars-redline'}
# Repositories whose issue tracker is not GitHub's, or is closed: the draft is the same, the channel differs.
CHANNEL = {
    'LibreOffice/core': 'LibreOffice takes reports on bugs.documentfoundation.org (the GitHub mirror has no issues)',
    'gitcode.com/dnrops/libreoffice_convert_rust': 'gitcode.com issue tracker',
}

# Configuration choices a maintainer should look at, by tool: what we chose and why, so they can correct us.
CONFIG_NOTES = {
    'EigenPal docx-editor': (
        '`exportPdf` refuses, by default (`fidelityPolicy: "strict"`), any document it cannot draw without an '
        'approximation: 344 of the 1000. We ran it both ways and rank you by the better one, `best-effort`, the '
        'option your own refusal message names (the same rule ranks docxodus by its `--markup-mode inline` lane); the '
        'strict lane is published beside it. Every other option is your default (`all-markup`, comments on, system '
        'fonts, `@docx-editor.dev/fonts-cjk` installed as your README suggests). If you would rather be ranked on '
        'strict, or there is a setting we missed, tell us.'),
    'docx2pdf-converter': (
        'Your package picks its engine by platform: Word on Windows (Word is our reference, so that path would score '
        'Word against itself), `textutil` on macOS (which has no PDF writer, so it writes nothing), and `unoconv` on '
        'Linux. We rank the Linux path: the npm package as published, run in Debian bookworm (arm64) with unoconv '
        '0.7 and LibreOffice 7.4.7. If another set-up is the one you recommend, tell us.'),
    'moalhaddar/docx-to-pdf': (
        'We ran your published image (`moalhaddar/docx-to-pdf`, digest 279d0b47) as the README shows, with '
        '`pool.size=4` and a larger `/tmp`. 121 documents, all with comments, came back HTTP 422 '
        '"loadComponentFromURL returned an empty reference", every time, even one at a time on a fresh container, '
        "while the image's own `soffice --convert-to pdf` converts them; it looks like the service's load path. "
        'Happy to re-run if that is a bug you fix or a setting we missed.'),
}

spec = importlib.util.spec_from_file_location('reproduce', ROOT / 'scripts/reproduce/reproduce.py')
reproduce = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reproduce)


def slug(s: str) -> str:
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


def badge(file: str, alt: str) -> str:
    return f'[![{alt}]({RAW}/{file}.svg)]({SITE})'


def pair(scored: float | None, itt: float | None) -> str:
    """``scored (ITT)``, or the ITT figure alone when the scored-only one is missing."""
    if itt is None:
        return ''
    return f'{itt:.2f}' if scored is None else f'{scored:.2f} ({itt:.2f})'


def lane_numbers(lane: dict) -> dict | None:
    """ITT mean, median, scored n and failures of a lane, or None while it is not scored."""
    if lane['track'] == 'convert':
        p = ROOT / f"results/docx_to_pdf_{lane['lane']}_set-convert_1000.json"
        if not p.is_file():
            return None
        t = max(json.loads(p.read_text())['tools'].values(), key=lambda t: t.get('mean') or 0)
        fails = [f.get('doc') or f.get('stem') for f in t.get('generate_failures') or []]
        agg = t.get('aggregate') or {}
        return {'mean': t['mean'], 'median': t.get('median'), 'scored': t.get('n_scored'), 'n': t.get('itt_n'),
                'mean_scored': agg.get('mean'), 'median_scored': agg.get('median'), 'failures': fails}
    p = reproduce.R / f"scores_{lane['lane']}_set-redline_1000.json"
    if not p.is_file():
        return None
    s = json.loads(p.read_text())['summary']
    return {'mean': s['overall_itt']['mean'], 'median': s['overall_itt'].get('median'), 'scored': s.get('scored'),
            'n': s.get('pairs'), 'mean_scored': (s.get('overall') or {}).get('mean'),
            'median_scored': (s.get('overall') or {}).get('median'), 'failures': []}


def own_subset(lane: dict, own: set[str]) -> tuple[int, float] | None:
    if not own:
        return None
    _, mean, scored = reproduce.ours(lane['lane'], lane['track'])
    if mean is None:
        return None
    vals = [v or 0.0 for k, v in scored.items() if any(o in k for o in own)]
    return (len(vals), sum(vals) / len(vals)) if vals else None


def docxodus_section(numbers: dict[tuple[str, str], dict | None]) -> str:
    conv = numbers.get(('docxodus-17.1.0', 'convert'))
    red = numbers.get(('docxodus-17.1.0', 'redline'))
    failed = (conv or {}).get('failures', [])
    fails = ('\n\n   <details><summary>the documents it did not convert</summary>\n\n'
             + ''.join(f'   - `{f}`\n' for f in failed) + '\n   </details>\n') if failed else ''
    return f"""
## How we arrived at docxodus's configuration (please check us)

We went back and forth on docxodus more than on any other tool in this edition, and we would rather show you the whole
trail than just a number. Every step below is in [RUN.md]({BENCH}/blob/main/results/edition_2612/RUN.md).

1. **Where you came from.** 14.2.0 scored 57.50 in an earlier edition, on a different (2925-document) corpus. On the
   497 documents both versions converted, 17.1.0 goes from 49.09 to 61.36 with the same call. Congratulations on a
   twelve-point jump between releases.
2. **First 17.1.0 run, your CLI's defaults for markup.** Our reference is Word's own *Save as PDF* with *All Markup*,
   and Word draws revisions inline: none of the 410 documents with formatting changes gets a "Formatted:" balloon.
   The default `--markup-mode` (mixed) drew those balloons on 397 of the 410, which our scorer counts as layout that
   is not on Word's page. That run scored 53.16; it is kept on disk, not ranked.
3. **An A/B on 40 documents** (same scorer): the default call 48.98; `--markup-mode inline` 53.67; inline plus Word's
   own Latin fonts 53.91 vs 53.94 on the 39 both converted, so no gain from the fonts. (Word's font folder is 516 MB,
   over the 128 MB `fontTotalBytes` cap, and docxodus refuses a symlinked font folder, so we stage the metric-compatible
   faces Carlito, Caladea and Liberation in a plain folder.)
4. **What the edition runs:** `docxodus convert IN --to pdf --output OUT --review-profile markup
   --markup-presentation word --markup-mode inline --comments margin --comment-column-placement balloons
   --timeout 180000 --font-directory <staged faces>` (`@docxodus/export` 17.1.0). Over the 1000 documents:
   **{conv['mean']:.2f}** (ITT; failures count 0), {len(failed)} documents not converted.{fails}
   docxodus's own presentation (`--markup-presentation docxodus --comments margin`) is benched as a separate lane.
5. **Redline.** `compareDocuments(base, next)` from npm `docxodus` 17.1.0 with its defaults (17 has one engine, so
   there is nothing to pin): **{red['mean'] if red else float('nan'):.2f}** ITT over 1000 pairs. The same call in
   Chromium writes byte-identical DOCX to Node on 1000/1000 pairs, so the browser lane equals the Node lane.
6. **C# / NuGet.** We also run the NuGet `Docxodus` 17.1.0 package in-process, and separately your README's call
   `DocxCompare.Compare(new WmlDocument(a), new WmlDocument(b)).SaveAs(out)`: 975 of 1000 outputs are canonically
   identical to our worker's, and the 25 that differ (document.xml / styles.xml details) are scored as their own lane.
7. **react-docxodus-viewer 0.8.0** is ranked with `renderTrackedChanges: true, commentMode: "margin"` (what Word's
   All Markup shows); its defaults hide all markup and are benched as a separate `-default` lane.
8. **python-redlines 3.0.0** bundles Docxodus 17.0.0; it is benched under JSv4/Python-Redlines.

We settled on this configuration because we believe it is the most favorable one for docxodus on this task. You know
docxodus better than we do, though, and we would really appreciate a review: is `inline` + Word presentation the right
way to match Word's All Markup print? Is there a font setting we should use instead of the staged faces? Is there a
`compareDocuments` option (authors, dates, granularity) a real user would set? If anything is off, we re-run and
publish the corrected numbers.
"""


def load_bombs(meta: list[dict], name: str = 'scores.json') -> dict[str, list[dict]]:
    """Hostile-input lanes by repository: a bombs lane belongs to the edition lane of the same name, else to the
    repositories whose edition tool has the bombs lane's tool name. scores.json is the public report (network cases and
    security flags withheld until the embargo ends); scores.full.json, local only, feeds the private advisories."""
    path = BOMBS / name
    if not path.is_file():
        raise SystemExit(f'no hostile-input scores at {path} (set NDB_BOMBS_DIR)')
    by_lane = {r['lane']: r['repo'] for r in meta}
    by_tool: dict[str, set[str]] = defaultdict(set)
    for r in meta:
        by_tool[r['tool'].lower()].add(r['repo'])
    out: dict[str, list[dict]] = defaultdict(list)
    for lane in json.loads(path.read_text())['lanes']:
        repos = {by_lane[lane['lane']]} if lane['lane'] in by_lane else by_tool.get(lane['tool'].lower(), set())
        for repo in repos:
            out[repo].append(lane)
    return out


def escaped(r: dict) -> bool:
    """The bombs report's rule: in a Docker lane only a file with B6's traversal name (ndb_bomb*) is an escape; the rest
    of /tmp there is the worker's own scratch."""
    if r.get('isolation') == 'docker':
        return any('ndb_bomb' in f for f in r.get('files_outside_output') or [])
    return bool(r.get('escape'))


def flagged_attempts(lanes: list[dict]) -> list[dict]:
    """The last attempt of every cell of these lanes that the sink, the escape scan or the leak check flagged."""
    want = {(ln['lane'], c['attempt']) for ln in lanes for c in ln['cells'] if any(c.get(f) for f in FLAGS)}
    rows = []
    with (BOMBS / 'runs.jsonl').open() as fh:
        for line in fh:
            r = json.loads(line)
            if (r['lane'], r['attempt']) in want:
                rows.append(r)
    return rows


BOMB_COUNTS = (('crashed', 'crashes'), ('timeout/hang', 'timeouts'), ('memory guard', 'memory guard'),
               ('confirmed OOM', 'OOM'), ('disk guard', 'disk guard'))


def bombs_section(lanes: list[dict]) -> list[str]:
    lines = ['## Hostile inputs', '',
             (f'This edition adds a hostile-input track: 54 malformed or malicious packages (ZIP bombs, size lies, '
              f'entity expansion, deep nesting, external references, floods), one ordinary custom XML part at half '
              f'weight, and two ordinary controls, each run in a disposable sandbox with a 300 s and 6 GiB budget, no '
              f'network but a loopback sink. A refusal that names the problem or a verified, bounded output earns '
              f'full marks, a generic error exit 0.75; a crash, hang, memory blow-up or unverified output earns none. The cases and the method are in [docs/bombs.md]({BENCH}/blob/main/docs/bombs.md), every '
              f'cell in [RESULTS.md]({BENCH}/blob/main/results/bombs_2612/RESULTS.md). The seven cases that name a '
              f'network reference are withheld from the public report for every tool alike until {EMBARGO_UNTIL}, '
              f'so the scores below leave them out.'), '',
             '| Lane | Operation | Status | Score | ' + ' | '.join(n for _, n in BOMB_COUNTS) + ' |',
             '| --- | --- | --- | ---: | ' + ' | '.join('---:' for _ in BOMB_COUNTS) + ' |']
    for ln in sorted(lanes, key=lambda x: (x['operation'], x['lane'])):
        if ln['status'] == 'unavailable':
            continue
        score = '' if ln['mean'] is None else f"{100 * ln['mean']:.1f}"
        status = ln['status'] + (f" ({ln['measured']}/{ln['expected']})" if ln['status'] == 'partial' else '')
        lines.append(f"| `{ln['lane']}` | {ln['operation']} | {status} | {score} | "
                     + ' | '.join(str(ln['outcomes'].get(k, 0)) for k, _ in BOMB_COUNTS) + ' |')
    lines.append('')
    if any(ln['status'] == 'adapter broken' for ln in lanes):
        lines += [('*Adapter broken* means the lane did not give a verified output for the two ordinary controls, so '
                   'its hostile cells are not scored: that may well be our harness, and we would welcome a pointer.'), '']
    return lines


def advisory(repo: str, tool: str, lanes: list[dict]) -> str:
    rows = flagged_attempts(lanes)
    out = [f'# PRIVATE: security-relevant results for {tool} ({repo}), neurotic_docx_bench {EDITION}', '',
           'Not for a public issue. Send through the repository\'s security policy or a GitHub private advisory.', '',
           (f'Harness: one disposable worker per case; network limited to a loopback sink on ports 47613 and 445 '
            f'(any request it receives is *egress*); files written outside the output folder after the case started '
            f'are *escape*; local /etc/hosts text in the output is *leak*. Method: {BENCH}/blob/main/docs/bombs.md'), '']
    for r in sorted(rows, key=lambda r: (r['lane'], r['case'], r['direction'])):
        out.append(f"## `{r['lane']}` {r['operation']}, case {r['case']} ({r['direction']}), outcome {r['outcome']}")
        out.append('')
        if r.get('egress'):
            for q in (r.get('sink_requests') or [])[:5]:
                out.append(f"- egress: port {q.get('port')}: `{str(q.get('first_line') or q.get('line') or q)[:200]}`")
        if escaped(r):
            for f in (r.get('files_outside_output') or [])[:10]:
                out.append(f'- escape: `{f}`')
        if r.get('leak'):
            out.append('- leak: local /etc/hosts text reached the output')
        out.append(f"- attempt `{r['attempt']}`, tool `{r['tool_version']}`, isolation {r['isolation']}")
        out.append('')
    return '\n'.join(out) + '\n'


def draft(repo: str, lanes: list[dict], awards: list[dict], stars: dict[str, dict], numbers: dict,
          pending: bool, bombs: list[dict]) -> str:
    tool = lanes[0]['tool']
    _, own = reproduce.wanted('convert', repo)
    won = [a for a in awards if a['repo'] == repo]
    top = []
    for a in won:
        stem, label = award_badge(a)
        b = badge(f'winners/{stem}', f"{label or a['title']}: {a['winner']}")
        if b not in top:
            top.append(b)
    for track in ('convert', 'redline'):
        s = stars.get(track)
        if s and s['stars']:
            top.append(badge(f"{STAR_FILE[track]}-{s['stars']}", f"{TRACK[track].split(' ')[0]}: {s['stars']} of 3 stars"))
    top.append(badge('benched-shield', 'neurotic_docx_bench: BENCHED!'))

    lines = [' '.join(top), '']
    lines.append(f'# {tool} was benched in neurotic_docx_bench {EDITION}')
    lines.append('')
    if pending:
        lines.append('> Draft: some of these lanes are still being scored; the numbers and badges are provisional.')
        lines.append('')
    lines.append(f"Hi! We maintain [neurotic_docx_bench]({BENCH}), an open benchmark of DOCX tools against Microsoft Word "
                 f"itself: every output is printed or compared the way Word does it and scored page by page against "
                 f"Word's own PDF. {tool} is in the {EDITION} edition, at its latest release, on "
                 + ' and '.join(x for t, x in (('convert', '1000 documents for DOCX→PDF'),
                                               ('redline', '1000 document pairs for redlines'))
                                if any(ln['track'] == t for ln in lanes))
                 + ' (all public, linked below).')
    lines.append('')
    if won:
        lines.append('**Awards this edition:**')
        for a in won:
            lines.append(f"- 🏆 **{award_badge(a)[1] or a['title']}**: {a['score']:.2f}")
        lines.append('')
    if any(s and s['stars'] for s in stars.values()):
        lines.append('**Stars:** ' + '; '.join(f"{TRACK[t].split(' ')[0]} {'★' * s['stars']}{'☆' * (3 - s['stars'])}"
                                              for t, s in stars.items() if s and s['stars']))
        lines.append('')

    lines += ['## What we ran', '', '| Lane | Track | Package | Runs in | Mean: scored (ITT) | Median: scored (ITT) | Scored |',
              '| --- | --- | --- | --- | ---: | ---: | ---: |']
    for ln in lanes:
        n = numbers.get((ln['lane'], ln['track']))
        cells = ('_scoring_', '', '') if n is None else (
            pair(n['mean_scored'], n['mean']), pair(n['median_scored'], n['median']), f"{n['scored']}/{n['n']}")
        lines.append(f"| `{ln['lane']}` | {TRACK[ln['track']].split(' ')[0]} | {ln['package']} | {ln['runtime']} | "
                     + ' | '.join(cells) + ' |')
    lines += ['', ('Each figure reads `scored (ITT)`: over the documents your tool produced, then (in brackets) over '
                   'the whole set, a failure or a missing output counting 0. Awards and stars use the ITT mean. '
                   'Scores are 0-100 against Word; the method is in the README.'), '']

    if own:
        lines.append(f'**Your own fixtures.** {len(own)} documents of our corpus come from {repo}. ')
        for ln in lanes:
            sub = own_subset(ln, own)
            if sub:
                lines.append(f"On the {sub[0]} {'pairs' if ln['track'] == 'redline' else 'documents'} of the set "
                             f"built from them, `{ln['lane']}` scores {sub[1]:.2f}.")
        lines.append('The reproduction script downloads all of them for you to inspect.')
        lines.append('')

    if tool == 'docxodus':
        lines.append(docxodus_section(numbers))
    if tool in CONFIG_NOTES:
        lines += ['## How we configured it (please check)', '', CONFIG_NOTES[tool], '']

    if bombs:
        lines += bombs_section(bombs)

    lines += ['## Reproduce it (and tell us where we are wrong)', '',
              (f'The fixtures are public on Hugging Face: [{HF.split("/datasets/")[1]}]({HF}) (ODC-By). One script '
               'downloads exactly the files a lane is scored on, checks each against its sha256, runs the lane as the '
               'edition did and prints your score next to ours:'), '', '```sh',
              f'git clone {BENCH} && cd neurotic_docx_bench && uv sync']
    both = {ln['lane'] for ln in lanes if sum(x['lane'] == ln['lane'] for x in lanes) > 1}
    for ln in lanes:
        extra = f" --track {ln['track']}" if ln['lane'] in both else ''
        lines.append(f"uv run python scripts/reproduce/reproduce.py --lane {ln['lane']}{extra}")
    lines += ['```', '',
              ('Redlines are scored after Microsoft Word prints them (macOS); without Word, add `--no-score` and send '
               'us the DOCX. If a number differs from ours, a document is unfair to your tool, or the lane is not '
               f'configured the way you would configure it, please [open an issue]({BENCH}/issues) or reply here: we '
               'fix the bench, re-run the lane and credit you in the CHANGELOG.'), '']

    lines += ['## A badge for your README', '',
              (f"You earned it: {tool} is **BENCHED!** Plenty of tools say they are Word-compatible; very few have a "
               "public, reproducible number against Word to back it. The badge links to the edition's results, so "
               "your users can check the claim in one click. Any of these works:"), '', '```markdown']
    lines += [b for b in top]
    lines += ['```', '', ('More styles (light, dark, legal blackline, WordprocessingML) are in '
                          f'[docs/badges/v2]({BENCH}/tree/main/docs/badges/v2). If you like, we can open a tiny PR '
                          'that adds the badges to your README; just say so.'), '',
              f'Thanks for building and maintaining {tool}!']
    return '\n'.join(lines) + '\n'


def render_winner_badges(awards: list[dict]) -> list[Path]:
    """docs/badges/v2/winners/award-NN-<label>-<winner>.svg for every award that has a winner; the folder is
    regenerated whole (it holds nothing else)."""
    v2 = ROOT / 'docs/badges/v2'
    out = v2 / 'winners'
    out.mkdir(exist_ok=True)
    for old in out.glob('award-*.svg'):
        old.unlink()
    made = []
    for a in awards:
        if not a['winner']:
            continue
        stem, label = award_badge(a)
        dest = out / f'{stem}.svg'
        if dest not in made:
            subprocess.run(['python3', str(v2 / 'make_badges.py'), 'award', str(int(a['award'])), a['winner'],
                            '-o', str(dest)] + (['--label', label] if label else []), check=True, capture_output=True)
            made.append(dest)
    return made


def main() -> None:
    meta = json.loads((E / 'lanes_meta.json').read_text())
    aw = json.loads((E / 'awards.json').read_text())
    made = render_winner_badges(aw['awards'])
    print(f'{len(made)} winner badges in docs/badges/v2/winners')
    by_repo: dict[str, list[dict]] = defaultdict(list)
    for r in meta:
        if r['repo'] and not r['jubarte'] and not r['calibration']:
            by_repo[r['repo']].append(r)
    numbers = {(r['lane'], r['track']): lane_numbers(r) for r in meta}
    bombs, full = load_bombs(meta), load_bombs(meta, 'scores.full.json')
    private: list[str] = []
    for old in ADVISORIES.glob('*.md') if ADVISORIES.is_dir() else []:
        old.unlink()
    stars_by: dict[str, dict[str, dict]] = defaultdict(dict)
    for track, rows in aw['stars'].items():
        for s in rows:
            stars_by[s['repo']][track] = s
    OUT.mkdir(exist_ok=True)
    index = ['# Issue drafts, edition ' + EDITION, '',
             'Generated by `issue_drafts.py`; nothing here has been posted.', '',
             '| Repository | Tool | Awards | Stars | Status | Channel | Draft |', '| --- | --- | --- | --- | --- | --- | --- |']
    for repo in sorted(by_repo, key=str.lower):
        lanes = sorted(by_repo[repo], key=lambda r: (r['track'], r['lane']))
        tool = lanes[0]['tool']
        stars = stars_by.get(repo, {})
        scored = [numbers[(r['lane'], r['track'])] for r in lanes]
        pending = any(n is None for n in scored)
        if scored and all(n is not None and n['mean'] == 0 for n in scored):
            index.append(f'| {repo} | {tool} | | | no draft: produced no output | | |')
            continue
        won = [a for a in aw['awards'] if a['repo'] == repo]
        name = repo.replace('/', '__').replace('.', '_') + '.md'
        (OUT / name).write_text(draft(repo, lanes, aw['awards'], stars, numbers, pending, bombs.get(repo, [])))
        if any(ln[f] for ln in full.get(repo, []) for f in FLAGS):
            ADVISORIES.mkdir(exist_ok=True)
            (ADVISORIES / name).write_text(advisory(repo, tool, full[repo]))
            private.append(repo)
        st = ', '.join(f"{t} {s['stars']}" for t, s in stars.items() if s['stars'])
        index.append(f"| {repo} | {tool} | {', '.join(sorted({a['award'] for a in won}))} | {st} | "
                     f"{'provisional' if pending else 'final'} | {CHANNEL.get(repo, 'GitHub issue')} | [{name}]({name}) |")
    (OUT / 'INDEX.md').write_text('\n'.join(index) + '\n')
    print(f'{len(index) - 6} repositories, drafts in {OUT.relative_to(ROOT)}')
    print(f'{len(private)} private advisory drafts in {ADVISORIES.relative_to(ROOT)} (git-ignored): {", ".join(private)}')


if __name__ == '__main__':
    main()
