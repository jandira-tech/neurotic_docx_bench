"""Scoring pipeline: match candidate redline PDFs to their Word-oracle redline PDFs,
rasterize both, and score each pair.

Matching identity (from the committed ``centralized_mapping.csv``): every base→next pair
has an oracle redline named ``<base>_<next>_redline.pdf``; a tool's candidate for the same
pair is ``<base>_<next>_<tool>_redline.pdf``. The shared key is therefore ``<base>_<next>``
— obtained by stripping the trailing ``_redline`` (oracle) or ``_<tool>_redline``
(candidate). The oracle dir ALSO contains non-redline base PDFs; those are excluded.
Collisions (two files mapping to one key) are raised, never silently last-wins.

The Word corpus (``corpus/word``, see :mod:`neurotic_docx_bench.word_corpus`) names a
comparison ``<idA>_<a>__vs__<idB>_<b>_redline_<idC>``; that whole stem is the key, and a
tool's candidate for it is the stem plus ``_<tool>``. A document render is keyed by its
stem ``<idA>_<a>``, the candidate again with ``_<tool>`` appended.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import json
import re
import shutil
import statistics
import time
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, NotRequired, TypedDict, cast

import aiofiles
from skimage import color

# score.py is parity-locked (tests/test_parity.py); we import its helpers instead of
# duplicating the ink model, and never modify it.
from neurotic_docx_bench import content_cache as cc
from neurotic_docx_bench import kernels
from neurotic_docx_bench import page_metrics as pm
from neurotic_docx_bench import raster
from neurotic_docx_bench.score import (
    ScoreConfig,
    _ink_mask,
    _ink_threshold,
    _load_image,
    score_document,
)

_REDLINE = "_redline"

# Benchmarks where a page-count mismatch is the tool's fault and must be penalized.
# The visual_* benchmarks compare renders from DIFFERENT engines, where repagination
# is endemic (90-99% of docs mismatch) — penalizing it there measures pagination
# agreement, not render quality, so their scores stay raw.
PAGEFAIR_BENCHMARKS = frozenset({"script_redlines", "accepted_changes", "roundtrip"})
SCORER_PAGEFAIR = "pagefair-v2"
SCORER_RAW = "v1"


class RasterPageMetrics(TypedDict):
    """docxide metrics carried on a pipeline row (raw 0-1, or uncomputable)."""

    ink_jaccard: float | None
    ssim: float | None
    text_boundary: float | None


class PageMetricValues(TypedDict):
    jaccard: float | None
    ssim: float | None
    text_boundary: float | None


class PageMetricsSummary(TypedDict):
    page_metrics: dict[str, PageMetricValues]
    page_metrics_mean: PageMetricValues


class ScoreResult(RasterPageMetrics):
    overall_score: float
    overall_score_strict: float
    overall_score_drift: float
    page_count: int
    average_score: float
    average_score_strict: float
    average_score_drift: float
    min_score: float
    min_score_strict: float
    min_score_drift: float
    pages: list[dict[str, float | int | bool]]
    config: dict[str, float | dict[str, float]]
    page_count_oracle: int
    page_count_candidate: int
    page_count_mismatch: bool
    average_score_pagefair: float
    min_score_pagefair: float
    overall_score_pagefair: float
    null_score: float | None
    skill_score: float | None
    score_v2: float | None
    # Wall-clock cost of this pass; absent on a row restored from the content cache.
    raster_ns: NotRequired[int]
    score_ns: NotRequired[int]
    # docxide-pdf's page metrics (page_metrics.py), computed in the same pass from the
    # same rasters: ink Jaccard over the common pages (None when a page pair's sizes
    # differ by more than 2px or there are no common pages), the share of text lines
    # that start and end on the same words as the oracle (None when no lines were
    # compared), and the signed largest page-break drift in words.
    max_break_drift: int
    # Functional accept/reject invariant (merged in AFTER scoring by the CLI, only
    # for script_redlines docs whose base/next sources resolve — hence NotRequired).
    functional_accept_ok: NotRequired[bool | None]
    functional_reject_ok: NotRequired[bool | None]
    functional_accept_strict: NotRequired[bool | None]
    functional_reject_strict: NotRequired[bool | None]
    functional_blind: NotRequired[bool]
    wv1_outcome: NotRequired[str]
    # True when the row was restored from the content cache (content_cache.py) instead
    # of scored in this pass; such a row carries no raster_ns/score_ns.
    cached: NotRequired[bool]


# A Word-corpus comparison stem ends in ``_redline_<id>`` where the id is the
# comparison docx's own ten-hex id (word_corpus.py); a tool's candidate for it is
# the same stem plus ``_<tool>``.
_CORPUS_REDLINE = re.compile(r"_redline_[0-9a-f]{10}$")


def _strip_tool(stem: str, tool: str | None) -> str:
    """``stem`` (already lower-cased) without a trailing ``_<tool>``."""
    if tool:
        suffix = f"_{tool.lower()}"
        if stem.endswith(suffix):
            return stem[: -len(suffix)]
    return stem


def is_redline(stem: str, tool: str | None = None) -> bool:
    """True for a comparison filename: a Word-corpus ``…_redline_<id>`` stem (or that
    stem plus ``_<tool>`` when ``tool`` is given) or a legacy ``…_redline`` stem.
    Document renders (``<id>_<name>``, ``<id>_<name>_<tool>``) are not comparisons."""
    s = stem.lower()
    return s.endswith(_REDLINE) or bool(_CORPUS_REDLINE.search(_strip_tool(s, tool)))


def redline_key(stem: str, tool: str | None = None) -> str:
    """Canonical key for a comparison filename.

    Word-corpus stem ``<idA>_<a>__vs__<idB>_<b>_redline_<idC>`` → itself; the tool
    candidate ``<that>_<tool>`` (pass ``tool``) → the Word stem.
    Legacy oracle ``<base>_<next>_redline`` → ``<base>_<next>``; legacy tool candidate
    ``<base>_<next>_<tool>_redline`` (pass ``tool``) → ``<base>_<next>``.
    A non-redline stem is returned lower-cased unchanged.
    """
    s = stem.lower()
    if tool:
        suffix = f"_{tool.lower()}{_REDLINE}"
        if s.endswith(suffix):
            return s[: -len(suffix)]
    stripped = _strip_tool(s, tool)
    if _CORPUS_REDLINE.search(stripped):
        return stripped
    if s.endswith(_REDLINE):
        return s[: -len(_REDLINE)]
    return s


def render_key(stem: str, tool: str | None) -> str:
    """Key of a document render: the lower-cased stem without a trailing ``_<tool>``
    (``<idA>_<a>_<tool>`` keys as the Word render ``<idA>_<a>``)."""
    return _strip_tool(stem.lower(), tool)


# Backwards-compatible alias for the previous public name.
def normalize_stem(stem: str) -> str:
    return redline_key(stem)


_WORD_VARIANT = "_word"


def oracle_pair_key(stem: str) -> str:
    """Pair key for an ORACLE redline filename: :func:`redline_key` with the
    ``_word`` capture-variant marker normalized away (``a_b_word_redline`` and
    ``a_b_redline`` are the same pair)."""
    key = redline_key(stem)
    return key[: -len(_WORD_VARIANT)] if key.endswith(_WORD_VARIANT) else key


def _index_redlines(directory: Path, tool: str | None) -> dict[str, Path]:
    """Map ``<base>_<next>`` → redline PDF for every redline file in ``directory``.

    Non-redline PDFs are skipped. Two files mapping to the same key is a hard error
    (never silently drop one), so a mis-named corpus can't cause a wrong-oracle score.

    ORACLE side only (``tool is None``): ``<pair>_word_redline`` is the
    Word-captured VARIANT of ``<pair>`` — normalized to the pair key, else 43
    variant-only pairs are unreachable (no candidate ever keys ``<pair>_word``;
    no corpus stem ends in ``_word``). When both variants exist the Word capture
    is the provenance-matching one and wins deterministically, mirroring
    :func:`_index_accepted`; a SAME-variant collision still raises.
    """
    index: dict[str, Path] = {}
    ranks: dict[str, int] = {}
    collisions: dict[str, list[str]] = {}
    for pdf in sorted(directory.glob("*.pdf")):
        if not is_redline(pdf.stem, tool):
            continue
        key = redline_key(pdf.stem, tool)
        rank = 0
        if tool is None and key.endswith(_WORD_VARIANT):
            key = key[: -len(_WORD_VARIANT)]
            rank = 1
        if key in index:
            if rank == ranks[key]:
                collisions.setdefault(key, [index[key].name]).append(pdf.name)
            elif rank > ranks[key]:
                index[key], ranks[key] = pdf, rank
            continue
        index[key], ranks[key] = pdf, rank
    if collisions:
        detail = "; ".join(f"{k!r} <- {names}" for k, names in collisions.items())
        raise ValueError(f"redline key collision in {directory}: {detail}")
    return index


def _index_redlines_union(
    oracle_dirs: Path | Sequence[Path], tool: str | None,
) -> dict[str, Path]:
    """Union index over one or more oracle dirs (named + randomized corpora).

    Each dir is indexed with the variant preference above; the SAME key
    appearing in two dirs is a hard cross-dir collision — the corpora are
    disjoint namespaces and an overlap means a mis-placed file.
    """
    dirs = [oracle_dirs] if isinstance(oracle_dirs, Path) else list(oracle_dirs)
    union: dict[str, Path] = {}
    for directory in dirs:
        for key, pdf in _index_redlines(directory, tool).items():
            if key in union:
                raise ValueError(
                    f"redline key collision across oracle dirs: {key!r} in "
                    f"{union[key]} and {pdf}"
                )
            union[key] = pdf
    return union


def match_by_stem(
    oracle_dir: Path | Sequence[Path],
    candidate_dir: Path,
    *,
    oracle_tool: str | None = None,
    candidate_tool: str | None = None,
) -> list[tuple[str, Path, Path]]:
    """Pair oracle and candidate redline PDFs by ``<base>_<next>`` key.

    ``candidate_tool`` is the tool token in the candidate filenames (e.g. ``jubarte``);
    with it, ``<base>_<next>_jubarte_redline`` pairs to oracle ``<base>_<next>_redline``.
    ``oracle_dir`` may be several dirs (named + randomized corpora) — union-indexed.
    Returns ``[(key, oracle_pdf, candidate_pdf), ...]`` sorted by key, for keys in BOTH.
    """
    oracle = _index_redlines_union(oracle_dir, oracle_tool)
    candidate = _index_redlines(candidate_dir, candidate_tool)
    shared = sorted(oracle.keys() & candidate.keys())
    return [(key, oracle[key], candidate[key]) for key in shared]


def load_holdout(path: Path) -> set[str]:
    """Parse a sealed-holdout key list: one oracle ``<base>_<next>`` pair key per
    line (the same key space :func:`_index_redlines_union` returns). Blank lines
    and ``#`` comments are skipped; a duplicated key is a hard error — a bad merge
    must never silently change the sealed set's size.
    """
    keys: set[str] = set()
    for line_no, raw in enumerate(Path(path).read_text().splitlines(), start=1):
        key = raw.strip()
        if not key or key.startswith("#"):
            continue
        if key in keys:
            raise ValueError(f"{path}:{line_no}: duplicate holdout key {key!r}")
        keys.add(key)
    return keys


def filter_failure_records(
    failures: list[dict[str, str]],
    *,
    exclude_keys: set[str] | None = None,
    only_keys: set[str] | None = None,
) -> list[dict[str, str]]:
    """Apply the sealed-holdout key filter to failure records (same contract as
    :func:`score_folders_full`'s ``exclude_keys``/``only_keys``).

    Failure docs and scores must live in ONE universe: an unfiltered failure
    list next to filtered scores makes the intent-to-treat stats leak across
    the seal in both directions (sealed docs' failures enter the headline ITT
    at 0.0; a holdout-only line's ITT absorbs non-holdout failures).
    """
    if exclude_keys is not None and only_keys is not None:
        raise ValueError("exclude_keys and only_keys are mutually exclusive")
    if exclude_keys is not None:
        return [f for f in failures if str(f.get("doc", "")) not in exclude_keys]
    if only_keys is not None:
        return [f for f in failures if str(f.get("doc", "")) in only_keys]
    return failures


def coverage(
    oracle_dir: Path | Sequence[Path],
    candidate_dir: Path,
    *,
    oracle_tool: str | None = None,
    candidate_tool: str | None = None,
) -> tuple[set[str], set[str]]:
    """(oracle-only keys, candidate-only keys) — documents present in one side but not
    the other, so a run can report what it failed to cover instead of silently dropping.
    """
    oracle = set(_index_redlines_union(oracle_dir, oracle_tool))
    candidate = set(_index_redlines(candidate_dir, candidate_tool))
    return oracle - candidate, candidate - oracle


def score_pdf_pair(
    oracle_pdf: Path,
    candidate_pdf: Path,
    work_dir: Path,
    *,
    dpi: int = 144,
    key: str | None = None,
    base_pdf: Path | None = None,
    cached_null: float | None = None,
    cache: cc.ContentCache | None = None,
    renderer_id: str = "",
) -> ScoreResult:
    """Rasterize both PDFs to PNGs under ``work_dir`` and return ``score_document``'s dict,
    augmented with page-count provenance.

    With a ``cache`` the row is looked up by content (candidate, oracle and base
    sha256, DPI, ``renderer_id``, scorer fingerprint) before any work; a hit still
    materializes the page PNGs under ``work_dir`` (from the raster cache when it has
    them) because the gallery reads them from there, and is marked ``cached``.

    The lifted ``score_document`` scores only ``min(oracle, candidate)`` pages, so a
    page-count mismatch (a tool dropping/adding pages) would otherwise be invisible. We do
    NOT change the parity-locked score, but we record ``page_count_oracle``,
    ``page_count_candidate`` and ``page_count_mismatch`` so callers can surface/penalize it.
    """
    subdir = key or candidate_pdf.stem
    oracle_pages_dir = work_dir / subdir / "oracle"
    cand_pages_dir = work_dir / subdir / "candidate"
    # A reused work_dir must not leak stale page_*.png into the page lists — a stale
    # extra page would enter the pagefair aggregate at score 0.
    shutil.rmtree(oracle_pages_dir, ignore_errors=True)
    shutil.rmtree(cand_pages_dir, ignore_errors=True)
    if cache is not None:
        oracle_sha = cc.sha256_file(oracle_pdf)
        cand_sha = cc.sha256_file(candidate_pdf)
        score_key = cc.score_key(
            candidate_sha=cand_sha,
            oracle_sha=oracle_sha,
            base_sha=cc.sha256_file(base_pdf) if base_pdf is not None else None,
            dpi=dpi,
            renderer_id=renderer_id,
        )
        hit = cache.get_score(score_key)
        if hit is not None:
            cache.rasterize(oracle_pdf, oracle_pages_dir, dpi=dpi, sha=oracle_sha)
            cache.rasterize(candidate_pdf, cand_pages_dir, dpi=dpi, sha=cand_sha)
            hit.pop("raster_ns", None)
            hit.pop("score_ns", None)
            hit["cached"] = True
            return cast("ScoreResult", hit)
    t0 = time.perf_counter_ns()
    if cache is not None:
        oracle_pages = cache.rasterize(oracle_pdf, oracle_pages_dir, dpi=dpi, sha=oracle_sha)
        cand_pages = cache.rasterize(candidate_pdf, cand_pages_dir, dpi=dpi, sha=cand_sha)
    else:
        raster.rasterize_pdf(oracle_pdf, oracle_pages_dir, dpi=dpi)
        raster.rasterize_pdf(candidate_pdf, cand_pages_dir, dpi=dpi)
        oracle_pages = sorted(oracle_pages_dir.glob("page_*.png"))
        cand_pages = sorted(cand_pages_dir.glob("page_*.png"))
    t_raster = time.perf_counter_ns()
    result = score_document(oracle_pages, cand_pages)
    result["page_count_oracle"] = len(oracle_pages)  # type: ignore[assignment]
    result["page_count_candidate"] = len(cand_pages)  # type: ignore[assignment]
    result["page_count_mismatch"] = len(oracle_pages) != len(cand_pages)  # type: ignore[assignment]
    _add_pagefair(result, oracle_pages, cand_pages)
    _add_v2(
        result,
        oracle_pdf=oracle_pdf,
        oracle_pages=oracle_pages,
        cand_pages=cand_pages,
        base_pdf=base_pdf,
        cached_null=cached_null,
        pages_root=work_dir / subdir,
        dpi=dpi,
    )
    _add_page_metrics(result, oracle_pdf, candidate_pdf, oracle_pages, cand_pages)
    t_score = time.perf_counter_ns()
    result["raster_ns"] = t_raster - t0  # type: ignore[assignment]
    result["score_ns"] = t_score - t_raster  # type: ignore[assignment]
    if cache is not None:
        cache.put_score(score_key, result)
    return result  # type: ignore[return-value]


def _add_page_metrics(
    result: dict,
    oracle_pdf: Path,
    candidate_pdf: Path,
    oracle_pages: list[Path],
    cand_pages: list[Path],
) -> None:
    """docxide's metrics as columns on the same row, from the rasters this pass made."""
    result["ink_jaccard"] = pm.jaccard_from_rasters(oracle_pages, cand_pages)
    result["ssim"] = pm.ssim_from_rasters(oracle_pages, cand_pages)
    boundary = pm.text_boundary_for_pdfs(oracle_pdf, candidate_pdf)
    result["text_boundary"] = boundary.line_match_pct()
    result["max_break_drift"] = boundary.max_break_drift


def page_metrics_summary(rows: Mapping[str, RasterPageMetrics]) -> PageMetricsSummary:
    """Report raw 0-1 page metrics beside pixel scores, with per-metric means.

    Callers supply scored documents only. Missing/uncomputable metrics stay None;
    each mean excludes those values, so conversion failures never count as zero.
    """
    per_doc: dict[str, PageMetricValues] = {
        stem: {"jaccard": row.get("ink_jaccard"), "ssim": row.get("ssim"),
               "text_boundary": row.get("text_boundary")}
        for stem, row in rows.items()
    }
    means: PageMetricValues = {"jaccard": None, "ssim": None, "text_boundary": None}
    for key in ("jaccard", "ssim", "text_boundary"):
        values = [row[key] for row in per_doc.values() if row[key] is not None]
        means[key] = statistics.mean(values) if values else None
    return {"page_metrics": per_doc, "page_metrics_mean": means}


def _unmatched_page_weight(png: Path) -> int:
    gray = color.rgb2gray(_load_image(png))
    ink = _ink_mask(gray, ScoreConfig().ink_min_size, _ink_threshold(gray))
    return max(int(ink.sum()), 1)


def _add_pagefair(result: dict, oracle_pages: list[Path], cand_pages: list[Path]) -> None:
    """Fold unmatched pages (either side) into the doc aggregate at score 0.

    ``score_document`` silently truncates to ``min(oracle, candidate)`` pages, so a tool
    that drops or invents pages is invisible in ``overall_score``. The ``*_pagefair``
    fields re-derive the doc aggregate with every unmatched page contributing score 0 at
    a weight taken from its own ink (same ink model as the matched pages), using the same
    ``0.7*avg + 0.3*min`` combination as the parity-locked scorer. The min term is scaled
    by the MATCHED ink share rather than forced to 0, so a missing near-blank trailing
    page (a common pagination artifact) costs proportionally, while a missing dense page
    still collapses the score. Equal page counts reproduce the v1 values exactly.
    """
    n_matched = int(result["page_count"])
    unmatched = oracle_pages[n_matched:] + cand_pages[n_matched:]
    if not unmatched:
        avg = float(result["average_score"])
        min_pf = float(result["min_score"])
        overall = float(result["overall_score"])
    else:
        matched_w = [max(int(p["ink_area"]), 1) for p in result["pages"]]
        unmatched_w = [_unmatched_page_weight(p) for p in unmatched]
        total_w = sum(matched_w) + sum(unmatched_w)
        matched_share = sum(matched_w) / total_w
        avg = sum(p["score"] * w for p, w in zip(result["pages"], matched_w, strict=True)) / total_w
        min_pf = float(result["min_score"]) * matched_share
        overall = 0.7 * avg + 0.3 * min_pf
    result["average_score_pagefair"] = float(avg)
    result["min_score_pagefair"] = float(min_pf)
    result["overall_score_pagefair"] = float(overall)
    # Colour-blind companion (secondary): the same page-fair folding over the colour-blind pages.
    if "overall_score_nocolor" in result:
        if not unmatched:
            nc_avg = float(result["average_score_nocolor"])
            nc_min = float(result["min_score_nocolor"])
        else:
            nc_avg = sum(p["score_nocolor"] * w for p, w in zip(result["pages"], matched_w, strict=True)) / total_w
            nc_min = float(result["min_score_nocolor"]) * matched_share
        result["overall_score_pagefair_nocolor"] = float(0.7 * nc_avg + 0.3 * nc_min)


def _add_v2(
    result: dict,
    *,
    oracle_pdf: Path,
    oracle_pages: list[Path],
    cand_pages: list[Path],
    base_pdf: Path | None,
    cached_null: float | None,
    pages_root: Path,
    dpi: int,
) -> None:
    """Attach null_score / skill_score / score_v2 (all ``None`` without a base PDF).

    The null baseline (base render scored against the oracle) reuses the parity-locked
    scorer; ``cached_null`` skips that when the parent already had it cached.
    """
    if base_pdf is None:
        result["null_score"] = None
        result["skill_score"] = None
        result["score_v2"] = None
        return
    from neurotic_docx_bench import score_v2 as sv2

    base_pages_dir = pages_root / "base"
    shutil.rmtree(base_pages_dir, ignore_errors=True)
    raster.rasterize_pdf(base_pdf, base_pages_dir, dpi=dpi)
    base_pages = sorted(base_pages_dir.glob("page_*.png"))
    if cached_null is not None:
        null = float(cached_null)
    else:
        null = float(score_document(oracle_pages, base_pages)["overall_score"])
    result["null_score"] = null
    result["skill_score"] = sv2.skill_score(float(result["overall_score"]), null)
    result["score_v2"] = sv2.change_region_score(oracle_pages, base_pages, cand_pages)


def overall_from_result(result: Mapping[str, object]) -> float:
    """Doc-level score for ranking/gating: the pagefair value when present (new runs),
    else the raw ``overall_score`` (legacy dicts)."""
    value = result.get("overall_score_pagefair", result["overall_score"])
    return float(value)  # type: ignore[arg-type]


def overall_nocolor_from_result(result: Mapping[str, object]) -> float | None:
    """The colour-free companion of :func:`overall_from_result` (secondary score, 2026-12):
    the same decisions with the colour term taken out of every page score. ``None`` for a result
    scored before the companion existed."""
    value = result.get("overall_score_pagefair_nocolor", result.get("overall_score_nocolor"))
    return None if value is None else float(value)  # type: ignore[arg-type]


def raw_overall_from_result(result: Mapping[str, object]) -> float:
    """Raw ``overall_score``, ignoring pagefair — for the visual_* benchmarks, where
    cross-engine repagination makes page-count mismatch the norm, not a defect."""
    return float(result["overall_score"])  # type: ignore[arg-type]


def scorer_for_benchmark(benchmark: str) -> str:
    """Which scorer semantics a benchmark's ``scores`` dict carries — stamped into the
    JSONL line so pre/post-pagefair rows are distinguishable."""
    return SCORER_PAGEFAIR if benchmark in PAGEFAIR_BENCHMARKS else SCORER_RAW


def _score_one(args: tuple) -> tuple[str, ScoreResult]:
    """Worker entry. Accepts the legacy 5-tuple ``(key, oracle, cand, work, dpi)``, the
    7-tuple with ``(..., base_pdf, cached_null)`` or the 9-tuple that adds
    ``(..., cache, renderer_id)``."""
    key, oracle_pdf, cand_pdf, work_dir, dpi, *extra = args
    base_pdf, cached_null, cache, renderer_id = (extra + [None, None, None, ""])[:4]
    return key, score_pdf_pair(
        oracle_pdf, cand_pdf, work_dir, dpi=dpi, key=key,
        base_pdf=base_pdf, cached_null=cached_null,
        cache=cache, renderer_id=renderer_id or "",
    )


def _progress(done: int, total: int, key: str, result: ScoreResult, started: float) -> None:
    """One line per scored document: where the run is, which file, what it scored."""
    elapsed = time.monotonic() - started
    eta = elapsed / done * (total - done)
    now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    print(
        f"{now} [{done}/{total}] {done / total:6.1%} {result['overall_score']:6.2f}  {key}  "
        f"(elapsed {elapsed:.0f}s, eta {eta:.0f}s)",
        flush=True,
    )


def _task_signature(task: tuple) -> str:
    """Identity of one scoring task: the two PDFs' bytes, the dpi and the scorer (a size
    alone let a rewritten PDF of the same length restore the old score, #90)."""
    _key, oracle_pdf, cand_pdf, _work, dpi = task[:5]
    digests = []
    for pdf in (oracle_pdf, cand_pdf):
        with Path(pdf).open("rb") as fh:
            digests.append(hashlib.file_digest(fh, "sha256").hexdigest()[:16])
    return f"{digests[0]}:{digests[1]}:{dpi}:{cc.scorer_fingerprint()}"


async def _load_checkpoint(path: Path | None) -> dict[str, dict]:
    done: dict[str, dict] = {}
    if path is None or not path.is_file():
        return done
    async with aiofiles.open(path, encoding="utf-8") as fh:
        async for line in fh:
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue  # a line cut short by a kill
            done[row["key"]] = row
    return done


async def _run_tasks_async(tasks: list[tuple], jobs: int, checkpoint: Path | None) -> dict[str, ScoreResult]:
    total = len(tasks)
    started = time.monotonic()
    stamp = lambda: datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
    held = await _load_checkpoint(checkpoint)
    sigs = {t[0]: _task_signature(t) for t in tasks} if checkpoint is not None else {}
    results: dict[str, ScoreResult] = {
        t[0]: held[t[0]]["result"] for t in tasks if t[0] in held and held[t[0]]["sig"] == sigs[t[0]]
    }
    todo = [t for t in tasks if t[0] not in results]
    print(f"{stamp()} scoring started, {total} documents ({len(results)} from checkpoint, {len(todo)} to score)", flush=True)
    done = len(results)

    async def record(sink: Any, key: str, result: ScoreResult) -> None:
        nonlocal done
        done += 1
        results[key] = result
        if sink is not None:
            row = json.dumps({"key": key, "sig": sigs[key], "scored_at": stamp(), "result": result})
            await sink.write(row + "\n")
            await sink.flush()
        _progress(done, total, key, result, started)

    if todo:
        loop = asyncio.get_running_loop()
        async with contextlib.AsyncExitStack() as stack:
            sink = await stack.enter_async_context(aiofiles.open(checkpoint, "a", encoding="utf-8")) if checkpoint is not None else None
            if jobs and jobs > 1 and len(todo) > 1:
                pool = stack.enter_context(
                    ProcessPoolExecutor(max_workers=jobs, initializer=kernels.worker_init, initargs=(jobs,)),
                )
                for fut in asyncio.as_completed([loop.run_in_executor(pool, _score_one, t) for t in todo]):
                    await record(sink, *(await fut))
            else:
                for t in todo:
                    await record(sink, *_score_one(t))
    return {t[0]: results[t[0]] for t in tasks}  # task order, as pool.map gave


def _run_tasks(tasks: list[tuple], jobs: int, checkpoint: Path | None = None) -> dict[str, ScoreResult]:
    """Score every task. With ``checkpoint`` each finished document is appended to that
    JSONL file at once (aiofiles), and a rerun scores only the tasks it does not hold
    (same PDF sizes, dpi and scorer), so an interrupted pass continues, not restarts."""
    return asyncio.run(_run_tasks_async(tasks, jobs, checkpoint))


def score_folders_full(
    oracle_dir: Path | Sequence[Path],
    candidate_dir: Path,
    work_dir: Path,
    *,
    dpi: int = 144,
    jobs: int = 12,
    candidate_tool: str | None = None,
    base_map: dict[str, Path] | None = None,
    null_cache_path: Path | None = None,
    exclude_keys: set[str] | None = None,
    only_keys: set[str] | None = None,
    strict_filter_keys: bool = True,
    cache: cc.ContentCache | None = None,
    renderer_id: str = "",
) -> dict[str, ScoreResult]:
    """Score every matched pair; return ``{key: score_document_result}``.

    ``cache`` / ``renderer_id`` reach every worker: see :func:`score_pdf_pair`.

    CPU-bound rasterize+score is fanned out with a **process** pool (PyMuPDF and the
    skimage scoring are not safe/parallel under threads); ``jobs<=1`` runs serially.

    ``base_map`` (``{key: base_pdf}``) enables the v2/skill metrics for the covered
    keys. The null cache is read and written ONLY in this parent process — workers
    receive the cached value (or compute the null themselves) and the parent merges
    fresh entries back once, so pool workers never race on the file.

    ``exclude_keys`` / ``only_keys`` (mutually exclusive) filter the matched pairs
    BY ORACLE PAIR KEY before any scoring work happens — the sealed-holdout hook:
    everything downstream (scores, per-doc entries, counts) only ever sees the
    filtered set.

    ``strict_filter_keys`` (default True): a requested filter key that matches
    nothing in the ORACLE index is a hard error — a typo'd or drifted holdout
    list must never silently no-op (the sealed doc would leak into the visible
    score under its real key). The check is oracle-side on purpose: a missing
    CANDIDATE for a sealed key is a tool failure (recorded via failure records
    and ITT), not corpus drift, and ``--limit`` runs subset only the candidate
    side. Secondary benchmarks whose oracle universe is a legitimate subset of
    the holdout sampling universe (the accepted/visual corpora lack the
    randomized pairs) pass ``False``; the primary ``script_redlines`` path
    keeps the loud guard.
    """
    if exclude_keys is not None and only_keys is not None:
        raise ValueError("exclude_keys and only_keys are mutually exclusive")
    requested = exclude_keys if exclude_keys is not None else only_keys
    if requested is not None and strict_filter_keys:
        oracle_keys = set(_index_redlines_union(oracle_dir, None))
        unknown = set(requested) - oracle_keys
        if unknown:
            raise ValueError(
                f"holdout filter key(s) not in the oracle index: {sorted(unknown)}"
                " — corpus drift or a typo'd key list must never silently no-op"
            )
    pairs = match_by_stem(oracle_dir, candidate_dir, candidate_tool=candidate_tool)
    if exclude_keys is not None:
        pairs = [p for p in pairs if p[0] not in exclude_keys]
    elif only_keys is not None:
        pairs = [p for p in pairs if p[0] in only_keys]
    if not pairs:
        return {}
    from neurotic_docx_bench import score_v2 as sv2

    bases = base_map or {}
    null_cache = sv2.load_null_cache(null_cache_path) if null_cache_path else {}
    tasks = []
    cache_keys: dict[str, str] = {}
    for key, o, c in pairs:
        base_pdf = bases.get(key)
        cached = None
        if base_pdf is not None and null_cache_path is not None:
            cache_keys[key] = sv2.null_cache_key(o, base_pdf, dpi)
            cached = null_cache.get(cache_keys[key])
        tasks.append((key, o, c, work_dir, dpi, base_pdf, cached, cache, renderer_id))
    results = _run_tasks(tasks, jobs)
    if null_cache_path is not None:
        fresh = {
            cache_keys[key]: float(res["null_score"])  # type: ignore[arg-type]
            for key, res in results.items()
            if key in cache_keys
            and res.get("null_score") is not None
            and null_cache.get(cache_keys[key]) is None
        }
        sv2.merge_null_cache(null_cache_path, fresh)
    return results


def score_folders(
    oracle_dir: Path,
    candidate_dir: Path,
    work_dir: Path,
    *,
    dpi: int = 144,
    jobs: int = 12,
    candidate_tool: str | None = None,
) -> dict[str, float]:
    """Score every matched pair; return ``{key: overall_score}`` (0–100)."""
    full_results = score_folders_full(
        oracle_dir,
        candidate_dir,
        work_dir,
        dpi=dpi,
        jobs=jobs,
        candidate_tool=candidate_tool,
    )
    return {k: overall_from_result(v) for k, v in full_results.items()}


def match_by_plain_stem(oracle_dir: Path, candidate_dir: Path) -> list[tuple[str, Path, Path]]:
    """Pair PDFs by filename stem with no redline-suffix logic (for roundtrip identity
    tests where both sides are plain ``<name>.pdf``).
    """
    oracle = {f.stem: f for f in sorted(oracle_dir.glob("*.pdf"))}
    candidate = {f.stem: f for f in sorted(candidate_dir.glob("*.pdf"))}
    shared = sorted(oracle.keys() & candidate.keys())
    return [(k, oracle[k], candidate[k]) for k in shared]


def score_folders_plain(
    oracle_dir: Path,
    candidate_dir: Path,
    work_dir: Path,
    *,
    dpi: int = 144,
    jobs: int = 12,
    cache: cc.ContentCache | None = None,
    renderer_id: str = "",
    checkpoint: Path | None = None,
) -> dict[str, ScoreResult]:
    """Score every matched pair by plain filename stem (roundtrip identity test).

    Unlike ``score_folders_full``, this does NOT strip ``_redline`` / ``_<tool>_redline``
    suffixes — both oracle and candidate are matched by their raw stem.
    """
    pairs = match_by_plain_stem(oracle_dir, candidate_dir)
    if not pairs:
        return {}
    tasks = [(key, o, c, work_dir, dpi, None, None, cache, renderer_id) for key, o, c in pairs]
    return _run_tasks(tasks, jobs, checkpoint)


def _index_plain(directory: Path, tool: str | None = None) -> dict[str, Path]:
    """Map :func:`render_key` → PDF for every PDF in ``directory`` (no redline filtering).

    Two files colliding on the key is a hard error, mirroring
    :func:`_index_redlines`'s collision guarantee.
    """
    index: dict[str, Path] = {}
    collisions: dict[str, list[str]] = {}
    for pdf in sorted(directory.glob("*.pdf")):
        key = render_key(pdf.stem, tool)
        if key in index:
            collisions.setdefault(key, [index[key].name]).append(pdf.name)
        index[key] = pdf
    if collisions:
        detail = "; ".join(f"{k!r} <- {names}" for k, names in collisions.items())
        raise ValueError(f"base key collision in {directory}: {detail}")
    return index


def match_base_to_candidate(
    oracle_dir: Path, candidate_dir: Path, candidate_tool: str | None = None
) -> list[tuple[str, Path, Path]]:
    """Pair oracle and candidate PDFs by :func:`render_key`, for ``visual_rendering``
    (base/source DOCX rendered through a viewer vs committed base PDFs).

    Unlike :func:`match_by_stem`, this does NOT require a ``_redline`` suffix —
    both sides are ``<name>.pdf``, the candidate optionally ``<name>_<tool>.pdf``
    (pass ``candidate_tool``). Returns pairs for keys in BOTH dirs.
    """
    oracle = _index_plain(oracle_dir)
    candidate = _index_plain(candidate_dir, candidate_tool)
    shared = sorted(oracle.keys() & candidate.keys())
    return [(key, oracle[key], candidate[key]) for key in shared]


def score_folders_base(
    oracle_dir: Path,
    candidate_dir: Path,
    work_dir: Path,
    *,
    dpi: int = 144,
    jobs: int = 12,
    cache: cc.ContentCache | None = None,
    renderer_id: str = "",
    candidate_tool: str | None = None,
) -> dict[str, ScoreResult]:
    """Score every matched base pair (visual_rendering).

    See :func:`match_base_to_candidate` for the pairing rule (render key,
    no redline-suffix logic — unlike :func:`score_folders_full`).
    """
    pairs = match_base_to_candidate(oracle_dir, candidate_dir, candidate_tool)
    if not pairs:
        return {}
    tasks = [(key, o, c, work_dir, dpi, None, None, cache, renderer_id) for key, o, c in pairs]
    return _run_tasks(tasks, jobs)


# Suffixes used by the accepted-changes pairing (visual_accepted_changes).
# Oracle PDFs: <base>_<next>[_word]_redline_accepted.pdf
# Candidate PDFs (rendered from docx_accepted_word DOCX): <base>_<next>_redline.pdf
_ACCEPTED_SUFFIX = "_accepted"
_WORD_REDLINE = "_word_redline"
_REDLINE = "_redline"


def accepted_key(stem: str) -> str:
    """Canonical ``<base>_<next>`` key for an accepted-changes filename.

    Strips ``_accepted`` then ``_word_redline`` (oracle) or ``_redline``
    (candidate). Returns the stem lowercased with those suffixes removed.
    A stem that matches neither suffix is returned lowercased unchanged.
    """
    s = stem.lower()
    s = s.removesuffix(_ACCEPTED_SUFFIX)
    if s.endswith(_WORD_REDLINE):
        s = s[: -len(_WORD_REDLINE)]
    elif s.endswith(_REDLINE):
        s = s[: -len(_REDLINE)]
    return s


def _index_accepted(directory: Path) -> dict[str, Path]:
    """Map ``<base>_<next>`` → accepted PDF for every file in ``directory``.

    The accepted corpus can carry BOTH naming variants of the same pair
    (``<key>_redline`` and ``<key>_word_redline``). The oracle set is built
    exclusively from the ``_word_redline`` capture, so when both variants are
    present the ``_word_redline`` file is the provenance-matching one and wins
    deterministically. A collision between files of the SAME variant is still a
    hard error, mirroring :func:`_index_redlines`'s guarantee.
    """

    def rank(stem: str) -> int:
        return 1 if stem.lower().removesuffix(_ACCEPTED_SUFFIX).endswith(_WORD_REDLINE) else 0

    index: dict[str, Path] = {}
    collisions: dict[str, list[str]] = {}
    for pdf in sorted(directory.glob("*.pdf")):
        key = accepted_key(pdf.stem)
        if key in index:
            existing_rank, new_rank = rank(index[key].stem), rank(pdf.stem)
            if existing_rank == new_rank:
                collisions.setdefault(key, [index[key].name]).append(pdf.name)
            elif new_rank > existing_rank:
                index[key] = pdf
            continue
        index[key] = pdf
    if collisions:
        detail = "; ".join(f"{k!r} <- {names}" for k, names in collisions.items())
        raise ValueError(f"accepted key collision in {directory}: {detail}")
    return index


def match_accepted_to_candidate(
    oracle_dir: Path, candidate_dir: Path,
) -> list[tuple[str, Path, Path]]:
    """Pair accepted-oracle and candidate PDFs by ``<base>_<next>`` key.

    Oracle: ``<base>_<next>[_word]_redline_accepted`` (in pdf_accepted_word).
    Candidate: ``<base>_<next>_redline`` (rendered from docx_accepted_word DOCX).
    Returns pairs for keys in BOTH dirs.
    """
    oracle = _index_accepted(oracle_dir)
    candidate = _index_accepted(candidate_dir)
    shared = sorted(oracle.keys() & candidate.keys())
    return [(key, oracle[key], candidate[key]) for key in shared]


def score_folders_accepted(
    oracle_dir: Path,
    candidate_dir: Path,
    work_dir: Path,
    *,
    dpi: int = 144,
    jobs: int = 12,
    exclude_keys: set[str] | None = None,
    only_keys: set[str] | None = None,
    cache: cc.ContentCache | None = None,
    renderer_id: str = "",
) -> dict[str, ScoreResult]:
    """Score every matched accepted-changes pair (visual_accepted_changes).

    See :func:`match_accepted_to_candidate` for the pairing rule.

    ``exclude_keys`` / ``only_keys`` apply the sealed-holdout filter by pair
    key, mirroring :func:`score_folders_full`. No strict-key guard here: the
    accepted oracle corpus covers only a subset of the holdout sampling
    universe (no randomized pairs), so sealed keys absent from THIS oracle are
    expected; holdout-list drift is guarded loudly on the primary
    ``script_redlines`` path.
    """
    if exclude_keys is not None and only_keys is not None:
        raise ValueError("exclude_keys and only_keys are mutually exclusive")
    pairs = match_accepted_to_candidate(oracle_dir, candidate_dir)
    if exclude_keys is not None:
        pairs = [p for p in pairs if p[0] not in exclude_keys]
    elif only_keys is not None:
        pairs = [p for p in pairs if p[0] in only_keys]
    if not pairs:
        return {}
    tasks = [(key, o, c, work_dir, dpi, None, None, cache, renderer_id) for key, o, c in pairs]
    return _run_tasks(tasks, jobs)
