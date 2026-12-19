"""convert_1000 and redline_1000: the fixed sets grown to 1000 items, as supersets.

The edition of 2026-12 benches every tool on at least 1000 conversions and 1000
redlines. Rather than draw two new samples, it keeps ``convert_860`` and
``redline_600`` whole and adds to them, so every lane already scored on the
smaller sets stays comparable on its subset and every new lane can be read on
both:

* ``redline_1000`` — the 600 rows of ``redline_600`` plus 400 compares drawn
  from the 0929 pool (``results/redlines_0929_full/pool_pairs.csv``, every
  Word compare we hold with its PDF) with ``draw_balanced``: scarce states
  whole, the plentiful state spread over document families, one compare per
  pair, no pair or id the base set already holds. ``origin`` is
  ``edition_2612`` for the added rows.
* ``convert_1000`` — the 860 rows of ``convert_860`` plus 140 corpus
  documents with Word's PDF, drawn per state in the base set's own state mix
  (largest remainder), seeded, the stem order made independent of the input
  order.

Both are seeded (``SEED``) and byte-identical for the same inputs. Provenance
— seed, input hashes, counts — goes into ``sets_1000.json`` beside them.

    uv run python -m neurotic_docx_bench.fixed_sets_1000
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from csv import DictWriter
from pathlib import Path

from neurotic_docx_bench.fixed_sets import (
    CONVERT_HEADER,
    ORACLE_DIR,
    REDLINE_SET_HEADER,
    _with_docx,
    pair_of,
)
from neurotic_docx_bench.jubarte_release_info import draw_balanced, read_csv

SET_VERSION = '2026-12-02.1'
SEED = 20261202
REDLINE_TOTAL = 1000
CONVERT_TOTAL = 1000
REDLINE_NAME = 'redline_1000'
CONVERT_NAME = 'convert_1000'
ORIGIN_EDITION = 'edition_2612'
META_JSON = 'sets_1000.json'
STATES = ('clean', 'tracking_without_comments', 'with_comments_clean', 'with_comments_tracking')
# Word opens it and refuses `save as` in every pass: it has no PDF (RUN.md, corpus checks)
KNOWN_BROKEN = frozenset({'b1b752d8e6'})


def shape_pool_row(row: Mapping) -> dict:
    """A pool_pairs.csv row in the set's spelling (paths from the bench root, .docx on)."""
    return {
        'key': row['key'],
        'base': f'corpus/word/{_with_docx(row["base"])}',
        'next': f'corpus/word/{_with_docx(row["next"])}',
        'docx': f'corpus/word/{row["docx"]}',
        'pdf': f'corpus/word/{row["pdf"]}',
        'state': row['state'], 'id': row['id'], 'sets': row['sets'],
        'oracle': 'corpus',
        'oracle_pdf': (ORACLE_DIR / f'{row["key"]}.pdf').as_posix(),
    }


def extend_redline(base: Sequence[dict], pool: Sequence[dict], *, total: int = REDLINE_TOTAL,
                   seed: int = SEED, exclude: Iterable[str] = KNOWN_BROKEN) -> list[dict]:
    """``base`` plus compares drawn from ``pool`` up to ``total``, sorted by id.

    ``pool`` rows are pool_pairs.csv rows (paths relative to corpus/word). A
    pool row whose pair or id the base already holds, or whose id is in
    ``exclude``, is never drawn. The pool is sorted by key before the draw, so
    the result does not depend on the order it was read in.
    """
    banned = set(exclude)
    held_pairs = {pair_of(row) for row in base}
    held_ids = {row['id'] for row in base}
    candidates = sorted(
        (shape_pool_row(row) for row in pool
         if row['id'] not in banned and row['id'] not in held_ids),
        key=lambda row: row['key'])
    candidates = [row for row in candidates if pair_of(row) not in held_pairs]
    want = total - len(base)
    if want < 0:
        raise RuntimeError(f'the base set has {len(base)} rows, more than the {total} wanted')
    chosen = draw_balanced(candidates, want, seed, covered=frozenset()) if want else []
    rows = [*(dict(row) for row in base), *(dict(row, origin=ORIGIN_EDITION) for row in chosen)]
    if len(rows) != total:
        raise RuntimeError(f'only {len(rows)} distinct pairs for {REDLINE_NAME}, want {total}')
    if len({row['id'] for row in rows}) != total or len({pair_of(row) for row in rows}) != total:
        raise RuntimeError(f'{REDLINE_NAME} holds a pair or an id twice')
    return sorted(rows, key=lambda row: row['id'])


def quotas(weights: Mapping[str, int], n: int) -> dict[str, int]:
    """``n`` split over ``weights`` by largest remainder (ties by name)."""
    total = sum(weights.values())
    exact = {k: n * w / total for k, w in weights.items()}
    out = {k: int(v) for k, v in exact.items()}
    left = n - sum(out.values())
    for k in sorted(exact, key=lambda k: (-(exact[k] - out[k]), k))[:left]:
        out[k] += 1
    return out


def convert_row(state: str, name: str) -> dict:
    return {'state': state, 'stem': f'{state}__{name}',
            'docx': f'corpus/word/{state}/docx/{name}.docx',
            'word_pdf': f'corpus/word/{state}/pdf/{name}.pdf'}


def extend_convert(base: Sequence[dict], docs: Sequence[dict], *, total: int = CONVERT_TOTAL,
                   seed: int = SEED) -> list[dict]:
    """``base`` plus documents of ``docs`` ({state, name}) up to ``total``, sorted by (state, stem).

    The added documents follow the base set's state mix; a state that runs out
    hands its remaining quota to the others in that same mix.
    """
    have = {row['stem'] for row in base}
    by_state: dict[str, list[str]] = {}
    for doc in docs:
        stem = f'{doc["state"]}__{doc["name"]}'
        if stem not in have:
            by_state.setdefault(doc['state'], []).append(doc['name'])
    rng = random.Random(seed)
    for state in sorted(by_state):
        names = sorted(set(by_state[state]))
        rng.shuffle(names)
        by_state[state] = names
    want = total - len(base)
    if want < 0:
        raise RuntimeError(f'the base set has {len(base)} rows, more than the {total} wanted')
    mix = Counter(row['state'] for row in base)
    added: list[dict] = []
    while want > 0:
        live = {s: w for s, w in mix.items() if by_state.get(s)}
        if not live:
            raise RuntimeError(f'only {len(base) + len(added)} documents for {CONVERT_NAME}, want {total}')
        for state, k in quotas(live, want).items():
            take, by_state[state] = by_state[state][:k], by_state[state][k:]
            added += [convert_row(state, name) for name in take]
            want -= len(take)
    rows = [*(dict(row) for row in base), *added]
    return sorted(rows, key=lambda row: (row['state'], row['stem']))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _pages(pdf: Path) -> int:
    import pymupdf

    with pymupdf.open(pdf) as doc:
        return doc.page_count


def corpus_documents(root: Path) -> list[dict]:
    """Every corpus/word document of the four conversion states that has Word's PDF."""
    docs = []
    for state in STATES:
        pdfs = {p.stem for p in (root / 'corpus/word' / state / 'pdf').glob('*.pdf')}
        for docx in sorted((root / 'corpus/word' / state / 'docx').glob('*.docx')):
            if docx.stem in pdfs and not docx.name.startswith('~$'):
                docs.append({'state': state, 'name': docx.stem})
    return docs


def _fill(row: dict, root: Path, columns: Mapping[str, Sequence[str]]) -> None:
    for path_col, sha_cols in columns.items():
        path = root / row[path_col]
        if not path.is_file():
            raise RuntimeError(f'{row.get("key", row.get("stem"))}: {row[path_col]} is missing')
        digest = _sha(path)
        for col in sha_cols:
            if row.get(col) and row[col] != digest:
                raise RuntimeError(f'{row[path_col]} hashes to {digest[:12]} but {col} says {row[col][:12]}')
            row[col] = digest
    row.setdefault('source', 'local')
    if not row.get('source'):
        row['source'] = 'local'


_REDLINE_SHAS = {'base': ('base_sha256',), 'next': ('next_sha256',), 'docx': ('docx_sha256',),
                 'pdf': ('pdf_sha256',), 'oracle_pdf': ('oracle_pdf_sha256', 'oracle_sha256')}
_CONVERT_SHAS = {'docx': ('docx_sha256',), 'word_pdf': ('word_pdf_sha256',)}


def _write(path: Path, header: Sequence[str], rows: Sequence[dict]) -> None:
    with path.open('w', newline='') as fh:
        w = DictWriter(fh, fieldnames=list(header), extrasaction='ignore', lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def build(root: Path = Path('.'), out: Path = Path('results/sets')) -> dict:
    """Write convert_1000.csv, redline_1000.csv and sets_1000.json under ``out``."""
    inputs = {
        'redline_600': out / 'redline_600.csv',
        'convert_860': out / 'convert_860.csv',
        'pool_pairs': root / 'results/redlines_0929_full/pool_pairs.csv',
    }
    redline = extend_redline(read_csv(inputs['redline_600']), read_csv(inputs['pool_pairs']))
    for row in redline:
        if row.get('origin') == ORIGIN_EDITION:
            _fill(row, root, _REDLINE_SHAS)
    convert = extend_convert(read_csv(inputs['convert_860']), corpus_documents(root))
    for row in convert:
        if not row.get('docx_sha256'):
            _fill(row, root, _CONVERT_SHAS)
            row['pages'] = _pages(root / row['word_pdf'])
            row['source'] = 'local'
    _write(out / f'{REDLINE_NAME}.csv', REDLINE_SET_HEADER, redline)
    _write(out / f'{CONVERT_NAME}.csv', CONVERT_HEADER, convert)
    meta = {
        'set_version': SET_VERSION,
        'seed': SEED,
        'supersets_of': {REDLINE_NAME: 'redline_600', CONVERT_NAME: 'convert_860'},
        'sources': [{'path': str(p.relative_to(root) if p.is_absolute() else p), 'sha256': _sha(p)}
                    for p in inputs.values()],
        'counts': {CONVERT_NAME: dict(sorted(Counter(r['state'] for r in convert).items())),
                   REDLINE_NAME: dict(sorted(Counter(r['state'] for r in redline).items()))},
        'totals': {CONVERT_NAME: len(convert), REDLINE_NAME: len(redline)},
        'origins': {REDLINE_NAME: dict(sorted(Counter(r['origin'] for r in redline).items()))},
        'excluded_ids': sorted(KNOWN_BROKEN),
    }
    (out / META_JSON).write_text(json.dumps(meta, indent=2) + '\n')
    return meta


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--root', type=Path, default=Path('.'))
    ap.add_argument('--out', type=Path, default=Path('results/sets'))
    args = ap.parse_args(argv)
    meta = build(args.root, args.out)
    print(json.dumps({k: meta[k] for k in ('totals', 'counts', 'origins')}, indent=1))


if __name__ == '__main__':
    main()
