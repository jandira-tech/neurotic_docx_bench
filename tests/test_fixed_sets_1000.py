"""The 1000-item editions of the fixed sets: supersets of convert_860 and redline_600."""

from __future__ import annotations

from collections import Counter

import pytest

from neurotic_docx_bench import fixed_sets_1000 as fs


def _pool_row(i: int, state: str, family: str = 'fam') -> dict:
    base = f'clean/docx/{i:04d}aaaaaa_{family}_a{i}'
    nxt = f'clean/docx/{i:04d}bbbbbb_{family}_b{i}'
    key = f'{i:04d}aaaaaa_{family}_a{i}__vs__{i:04d}bbbbbb_{family}_b{i}_redline_{i:010d}'
    return {'key': key, 'base': base, 'next': nxt,
            'docx': f'{state}/docx/{key}.docx', 'pdf': f'{state}/pdf/{key}.pdf',
            'state': state, 'id': f'{i:010d}', 'sets': 'word_based_0926'}


def _pool(n_fill: int = 40, n_scarce: int = 12) -> list[dict]:
    rows = [_pool_row(i, 'tracking_without_comments', family=f'f{i % 5}') for i in range(n_fill)]
    rows += [_pool_row(1000 + i, 'with_comments_tracking') for i in range(n_scarce)]
    return rows


def _base_rows(pool: list[dict], n: int) -> list[dict]:
    return [fs.shape_pool_row(r) | {'origin': 'sample_0.17.0'} for r in pool[:n]]


def test_redline_extension_is_a_superset_of_the_base_set():
    pool = _pool()
    base = _base_rows(pool, 10)
    rows = fs.extend_redline(base, pool, total=30, seed=7)
    assert len(rows) == 30
    assert {r['key'] for r in base} <= {r['key'] for r in rows}
    assert Counter(r['origin'] for r in rows)[fs.ORIGIN_EDITION] == 20


def test_redline_extension_never_repeats_a_pair_or_an_id():
    pool = _pool()
    # a second Word compare of the same pair must not come back in
    dup = dict(pool[0], key=pool[0]['key'] + 'x', id='dupdupdup0')
    rows = fs.extend_redline(_base_rows(pool, 10), [*pool, dup], total=40, seed=7)
    assert len({fs.pair_of(r) for r in rows}) == len(rows)
    assert len({r['id'] for r in rows}) == len(rows)


def test_redline_extension_takes_scarce_states_whole():
    pool = _pool(n_fill=40, n_scarce=12)
    rows = fs.extend_redline(_base_rows(pool, 5), pool, total=30, seed=1)
    assert Counter(r['state'] for r in rows)['with_comments_tracking'] == 12


def test_redline_extension_is_deterministic():
    pool = _pool()
    a = fs.extend_redline(_base_rows(pool, 10), pool, total=30, seed=3)
    b = fs.extend_redline(_base_rows(pool, 10), list(reversed(pool)), total=30, seed=3)
    assert [r['key'] for r in a] == [r['key'] for r in b]


def test_redline_extension_refuses_a_pool_too_small():
    pool = _pool(n_fill=5, n_scarce=0)
    with pytest.raises(RuntimeError, match='only'):
        fs.extend_redline(_base_rows(pool, 2), pool, total=50, seed=1)


def test_redline_extension_skips_excluded_keys():
    pool = _pool()
    banned = pool[20]['key']
    rows = fs.extend_redline(_base_rows(pool, 10), pool, total=40, seed=7, exclude={pool[20]['id']})
    assert banned not in {r['key'] for r in rows}


def _docs(n: int, state: str) -> list[dict]:
    return [{'state': state, 'name': f'{i:04d}{state[:3]}_doc{i}'} for i in range(n)]


def test_convert_extension_is_a_superset_and_keeps_the_state_mix():
    docs = _docs(200, 'clean') + _docs(200, 'tracking_without_comments') + _docs(30, 'with_comments_clean')
    base = [fs.convert_row(d['state'], d['name']) for d in docs[:10]] + \
           [fs.convert_row(d['state'], d['name']) for d in docs[200:210]]
    rows = fs.extend_convert(base, docs, total=60, seed=5)
    assert len(rows) == 60
    assert {r['stem'] for r in base} <= {r['stem'] for r in rows}
    added = Counter(r['state'] for r in rows if r['stem'] not in {b['stem'] for b in base})
    # the base mix is 50/50 clean/tracking, so the 40 new ones are too
    assert added == {'clean': 20, 'tracking_without_comments': 20}


def test_convert_extension_is_deterministic_and_unique():
    docs = _docs(100, 'clean') + _docs(100, 'tracking_without_comments')
    base = [fs.convert_row('clean', docs[0]['name']), fs.convert_row('tracking_without_comments', docs[100]['name'])]
    a = fs.extend_convert(base, docs, total=50, seed=9)
    b = fs.extend_convert(base, list(reversed(docs)), total=50, seed=9)
    assert [r['stem'] for r in a] == [r['stem'] for r in b]
    assert len({r['stem'] for r in a}) == 50


def test_largest_remainder_quota_sums_to_n():
    assert fs.quotas({'a': 380, 'b': 375, 'c': 22, 'd': 83}, 140) == {'a': 62, 'b': 61, 'c': 4, 'd': 13}
    assert sum(fs.quotas({'a': 1, 'b': 1, 'c': 1}, 10).values()) == 10
