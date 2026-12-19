"""Typer CLI for neurotic-docx-bench.

PR2 commands: ``render`` (DOCX/PDF folder → PDFs), ``compare`` (two PDF folders → scores),
``run`` (drive a single tool from bench.yaml: render its source, score vs the oracle).
Sequential multi-tool runs, JSONL emission and gating arrive in later PRs.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import uuid
from collections.abc import Callable, Collection, Iterable
from functools import lru_cache
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, TypedDict, cast
from urllib.error import URLError
from urllib.request import urlopen

import typer
from rich import box
from rich.align import Align
from rich.console import Console
from rich.highlighter import RegexHighlighter
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table
from rich.text import Text
from rich.theme import Theme

from neurotic_docx_bench import (
    content_cache,
    functional_lens,
    hardware,
    kernels,
    lens_health,
    noise_floor,
    pipeline,
    profile,
    provenance,
    stages,
    tool_updater,
)
from neurotic_docx_bench.benchmarks import BenchmarkName, BenchmarkOutcome
from neurotic_docx_bench.bombs.cli import app as bombs_app
from neurotic_docx_bench.config import (
    BenchConfig,
    RunConfig,
    corpora_for_run,
    environment_config_for_run,
    expand_generate_commands,
    load_config,
)
from neurotic_docx_bench.emit import gallery as gallery_emit
from neurotic_docx_bench.ledger import docset as docset_mod
from neurotic_docx_bench.emit import jsonl as jsonl_emit
from neurotic_docx_bench.emit import snapshot as snapshot_emit
from neurotic_docx_bench.gate import gate as run_gate
from neurotic_docx_bench.render.base import Renderer, RenderReport
from neurotic_docx_bench.render.passthrough import PassthroughRenderer
from neurotic_docx_bench.render.soffice import SofficeRenderer
from neurotic_docx_bench.visual_oracles import visual_benchmarks_for_run

# Type aliases for complex data structures
HarnessConfig = dict[str, str]
ScoreResult = pipeline.ScoreResult
PerDocScores = dict[str, ScoreResult]
FailureRecord = dict[str, str]
AggregateStats = dict[str, float | int]


class ReportData(TypedDict):
    tool: str
    n_docs: int
    aggregate_redline: AggregateStats
    aggregate_accepted: AggregateStats
    per_doc: dict[str, dict[str, float | None]]
    accept_failures: list[dict[str, str | None]]
    page_metrics: dict[str, pipeline.PageMetricValues]
    page_metrics_mean: pipeline.PageMetricValues


# Helper to extract overall_score safely
def _get_overall_score(result: ScoreResult) -> float:
    """Doc-level score: pagefair when present (penalizes page-count mismatch), else raw."""
    return pipeline.overall_from_result(result)


def _pool_rows(cfg: BenchConfig) -> list[dict[str, str]]:
    """The ``key, base, next`` rows of every ``corpora:`` pool table (corpus/word/pools)."""
    rows: list[dict[str, str]] = []
    for entry in cfg.corpora:
        manifest = Path(entry.manifest)
        manifest = manifest if manifest.is_absolute() else cfg.config_dir / manifest
        if not manifest.is_file():
            continue
        with manifest.open(encoding="utf-8", newline="") as fh:
            rows.extend(r for r in csv.DictReader(fh) if r.get("key") and r.get("base") and r.get("next"))
    return rows


def _base_pdf_map(cfg: BenchConfig) -> dict[str, Path] | None:
    """Base-PDF resolver for the v2/skill metrics.

    With ``oracle_roots``: the pool tables name each pair's base docx under the corpus
    root, and its PDF sits at ``<state>/pdf/<stem>.pdf`` under the root of the renderer
    in use, so the base is rendered like the oracle. Otherwise by the legacy corpus
    convention: the mapping CSVs and ``pdf_source`` dir live next to the oracle dir
    (``<corpus>/pdf_source``, ``<corpus>/centralized_mapping*.csv``). Returns None when
    neither holds (synthetic test corpora); v2 fields then stay None."""
    if cfg.oracle_roots:
        root = cfg.oracle_roots[cfg.renderer]
        found = {}
        for row in _pool_rows(cfg):
            state, _, stem = row["base"].rpartition("/docx/")
            pdf = root / state / "pdf" / f"{stem}.pdf"
            if pdf.is_file():
                found[row["key"].lower()] = pdf
        return found or None
    corpus_root = cfg.source_of_truth.parent
    base_dir = corpus_root / "pdf_source"
    csvs = sorted(corpus_root.glob("centralized_mapping*.csv"))
    if not base_dir.is_dir() or not csvs:
        return None
    from neurotic_docx_bench import score_v2 as sv2

    return sv2.resolve_base_pdfs(csvs, base_dir) or None


def _source_docx_map(cfg: BenchConfig) -> dict[str, tuple[Path, Path]] | None:
    """Base/next source-DOCX resolver for the functional lens, by the same corpus
    convention as :func:`_base_pdf_map` (``<corpus>/docx_source`` + mapping CSVs
    next to the oracle dir), or from the pool tables and the Word corpus when the config
    has ``oracle_roots``. None when the convention does not hold."""
    if "word" in cfg.oracle_roots:
        word = cfg.oracle_roots["word"]
        pairs = {}
        for row in _pool_rows(cfg):
            base, next_ = word / f"{row['base']}.docx", word / f"{row['next']}.docx"
            if base.is_file() and next_.is_file():
                pairs[row["key"].lower()] = (base, next_)
        return pairs or None
    corpus_root = cfg.source_of_truth.parent
    src_dirs = [
        d
        for d in (corpus_root / "docx_source", corpus_root / "docx_source_randomized")
        if d.is_dir()
    ]
    csvs = sorted(corpus_root.glob("centralized_mapping*.csv"))
    if not src_dirs or not csvs:
        return None
    return functional_lens.resolve_source_docx(csvs, src_dirs) or None


def _functional_stage(
    rc: RunConfig, run_dir: Path, src_dir: Path, per_doc: PerDocScores, cfg: BenchConfig,
) -> list[FailureRecord]:
    """Functional accept/reject invariant over the scored candidates (PR7).

    Accepts and rejects each candidate DOCX with the bench's own neutral machinery
    (docx-revisions — never the tool's own accept) and compares extracted text
    against the next/base sources. Verdicts merge into ``per_doc``
    (``functional_accept_ok``/``functional_reject_ok`` + ``*_strict``); a machinery
    crash on a doc becomes a stage-"functional" failure record.
    """
    sources = _source_docx_map(cfg)
    if not sources:
        return []
    candidates: dict[str, Path] = {}
    colliding: set[str] = set()
    for p in sorted(Path(src_dir).glob("*.docx")):
        if p.name.startswith("~$"):
            continue
        key = pipeline.redline_key(p.stem, rc.name)
        if key in candidates:
            colliding.add(key)
            continue
        candidates[key] = p
    if colliding:
        # Two candidate files mapping to one key (e.g. `_redline` + `_word_redline`
        # variants): never silently pick one — the verdict could be computed on a
        # file that is not the scored candidate. Skip those keys.
        for key in colliding:
            candidates.pop(key, None)
        console.print(
            f"[yellow]functional lens: {len(colliding)} candidate key "
            f"collision(s) skipped[/yellow]"
        )
    tasks: list[functional_lens.CheckTask] = []
    for key in per_doc:
        cand, pair = candidates.get(key), sources.get(key)
        if cand is None or pair is None:
            continue
        tasks.append((key, cand, pair[0], pair[1], run_dir / "functional" / key))
    if not tasks:
        return []
    verdicts = functional_lens.check_folder(tasks, jobs=rc.jobs)
    failures: list[FailureRecord] = []
    n_accept = n_reject = n_err = n_blind = 0
    for key, v in verdicts.items():
        d = per_doc[key]
        d["functional_accept_ok"] = v.accept_ok
        d["functional_reject_ok"] = v.reject_ok
        d["functional_accept_strict"] = v.accept_strict
        d["functional_reject_strict"] = v.reject_strict
        d["functional_blind"] = v.blind
        if v.error:
            n_err += 1
            failures.append({"doc": key, "stage": "functional", "error": v.error})
        elif v.blind:
            n_blind += 1
        else:
            n_accept += 1 if v.accept_ok else 0
            n_reject += 1 if v.reject_ok else 0
    # "checked" matches results_schema._functional_counts: crashed and blind
    # (base ≡ next at text level — no signal) docs are excluded.
    n_checked = len(verdicts) - n_err - n_blind
    console.print(
        f"functional lens: {n_checked} checked — "
        f"accept-ok {n_accept}, reject-ok {n_reject}"
        + (f", {n_blind} blind" if n_blind else "")
        + (f", [yellow]{n_err} crashed[/yellow]" if n_err else "")
    )
    return failures


app = typer.Typer(
    name="bench",
    help="neurotic-docx-bench — DOCX tool fidelity benchmark vs a Microsoft Word oracle.",
    no_args_is_help=True,
    add_completion=False,
)


class _BenchmarkHighlighter(RegexHighlighter):
    """Auto-highlight the benchmark keyword and the document count in header lines.

    Mirrors Rich's ``RegexHighlighter`` recipe (the email-highlighter example): feed
    it plain text and the words ``benchmark`` and ``<n> documents`` get styled by the
    themed ``bench.*`` styles below — no handrolled markup.
    """

    base_style = "bench."
    highlights = [
        r"(?P<keyword>benchmark)",
        r"(?P<count>\d+)\s+(?P<unit>documents?)",
    ]


# Named theme styles for the benchmark header highlighter. Additive over Rich's
# defaults, so existing markup like [bold]/[green]/[cyan] is unaffected.
console = Console(
    theme=Theme(
        {
            "bench.keyword": "bold #3B82E0",
            "bench.count": "bold bright_green",
            "bench.unit": "green",
        },
    ),
)


def _cached_renderer(renderer: Renderer, renderer_id: str) -> Renderer:
    """``renderer`` behind the active content cache (content_cache.py), or as is."""
    cache = content_cache.active()
    if cache is None:
        return renderer
    return content_cache.CachedRenderer(renderer, cache, renderer_id=renderer_id)


def _soffice_renderer_id() -> str:
    return f"soffice-{hardware.soffice_version() or 'unknown'}"


def _seed_word_pdfs(docx_dir: Path, work_dir: Path, backend: str) -> int:
    """Clone the Word PDFs filed beside ``docx_dir`` (``../pdf/<stem>.pdf``) into the
    renderer's ``work_dir/pdf`` when the renderer is Word, so it does not print them
    again; returns how many. A LibreOffice cache is never seeded with Word PDFs."""
    pdfs = docx_dir.parent / "pdf"
    if backend != "word" or not pdfs.is_dir():
        return 0
    from neurotic_docx_bench.word_corpus import copy_file

    seeded = 0
    for docx in sorted(docx_dir.glob("*.docx")):
        src, dst = pdfs / f"{docx.stem}.pdf", work_dir / "pdf" / f"{docx.stem}.pdf"
        if src.is_file() and not dst.exists():
            copy_file(src, dst)
            seeded += 1
    return seeded


def _docx_renderer(backend: str) -> tuple[Renderer, str]:
    """The renderer for the bench's own docx renders (accepted and roundtrip copies,
    their ground truth) and its content-cache id: Word or LibreOffice, per ``backend``."""
    if backend == "word":
        return _renderer("word"), f"word-{hardware.word_version() or 'unknown'}"
    return SofficeRenderer(), _soffice_renderer_id()


def _renderer(backend: str, harness: HarnessConfig | None = None) -> Renderer:
    """Factory for render backends; ``auto`` is Word where this machine has it, else soffice."""
    from neurotic_docx_bench.render import resolve_backend

    backend = resolve_backend(backend)
    if backend == "soffice":
        return SofficeRenderer()
    if backend == "passthrough":
        return PassthroughRenderer()
    if backend == "playwright":
        from neurotic_docx_bench.render.playwright import PlaywrightRenderer

        return PlaywrightRenderer(harness)
    if backend == "word":
        from neurotic_docx_bench.render.word import WordRenderer

        return WordRenderer()
    raise typer.BadParameter(f"unknown render backend: {backend!r}")


def _device_option() -> Any:
    return typer.Option(
        None,
        "--device",
        help="run the scorer kernels (CIEDE2000, SSIM) on torch: auto|cpu|mps|cuda|numpy "
        "(the gpu extra); default is mps where available, else the numpy path (numpy forces the parity-locked path). An unavailable "
        "device warns and falls back to numpy",
        callback=_validate_device,
    )


def _validate_device(value: str | None) -> str | None:
    if value and value not in kernels.DEVICE_SPECS:
        raise typer.BadParameter(f"expected one of: {', '.join(kernels.DEVICE_SPECS)}")
    return value


def _limited_source(
    source: Path,
    pattern: str,
    limit: int | None,
    *,
    keys: Collection[str] | None = None,
    tool: str | None = None,
    seed: int | None = None,
) -> tuple[Path, bool]:
    """Return (source_dir, is_temp). With ``keys`` (document keys, matched through the
    redline key of each file's stem for ``tool`` or its plain stem) or ``limit``, copy
    the selected files into a temp dir so only that subset is rendered and scored.
    ``limit`` takes the first files in name order; with ``seed`` it takes a
    deterministic random sample instead (``bench profile``).
    """
    if not limit and keys is None:
        return source, False
    files = sorted(source.glob(pattern))
    if keys is not None:
        files = [f for f in files if docset_mod.stem_in_keys(f.stem, keys, tool)]
    if limit:
        files = profile.sample_files(files, limit, seed) if seed is not None else files[:limit]
    tmp = Path(tempfile.mkdtemp(prefix="bench-subset."))
    for f in files:
        _ = shutil.copy(f, tmp / f.name)
    return tmp, True


def _warn_mismatches(per_doc: PerDocScores) -> None:
    bad = [
        f'{k} (oracle {v["page_count_oracle"]} vs candidate {v["page_count_candidate"]})'
        for k, v in per_doc.items()
        if v.get("page_count_mismatch")
    ]
    if bad:
        console.print(
            f'[yellow]page-count mismatch on {len(bad)} doc(s)[/yellow] (scored on the shared pages only): {"; ".join(bad[:5])}{(" …" if len(bad) > 5 else "")}',
        )


def _score_style(score: float) -> str:
    """Rich style for a fidelity score, on a six-tier gradient:

    bright green (100) → green (≥70) → Michigan Blue (≥50) → Michigan Blue (≥30)
    → red (≥15) → bright red (<15). Anything above 70% lands in the green family.
    Blue/yellow tiers use a bright blue (#3B82E0).
    """
    if score >= 100.0 - 1e-6:
        return "bold bright_green"
    if score >= 70.0:
        return "green"
    if score >= 50.0:
        return "#3B82E0"
    if score >= 30.0:
        return "#3B82E0"
    if score >= 15.0:
        return "red"
    return "bright_red"


def _score_table(scores: dict[str, float], *, title: str | None = None) -> Table:
    """An elegant Rich table of ``{document: score}`` with the distribution stats
    in the caption. Scores are colour-coded against the 90/50 fidelity bands.
    """
    values = list(scores.values())
    table = Table(
        title=title,
        title_style="bold",
        caption=(
            f"mean {statistics.mean(values):.2f} · median {statistics.median(values):.2f} · "
            f"min {min(values):.2f} · max {max(values):.2f} · n {len(values)}"
        ),
        caption_style="dim",
        box=box.ROUNDED,
        row_styles=["", "dim"],
    )
    table.add_column("document", overflow="fold", justify="left", style="#3B82E0")
    table.add_column("score", justify="right", header_style="bold")
    for key in sorted(scores):
        s = scores[key]
        table.add_row(key, f"[{_score_style(s)}]{s:.2f}[/]")
    return table


def _print_scores(scores: dict[str, float], *, title: str | None = None) -> None:
    if not scores:
        console.print("[yellow]no matched documents scored[/yellow]")
        return
    console.print(Align.center(_score_table(scores, title=title)))


def _print_benchmark_header(*, vendor: str, benchmark: str, n_docs: int) -> None:
    """A centralized Rich line announcing a benchmark, with the vendor and the
    document count below it.

    A blank line + ``console.rule`` (a Rich horizontal rule — not a handrolled
    divider) separates one benchmark from the previous; a ``RegexHighlighter``
    auto-styles ``benchmark`` and ``<n> documents`` via the themed ``bench.*``
    styles.
    """
    console.print()  # visual breathing room between benchmarks
    console.rule(f"[bold #FFCB05]benchmark: {benchmark}[/bold #FFCB05]", align="center")
    line = Text(f"{vendor}  ·  {n_docs} document{'s' if n_docs != 1 else ''}")
    _BenchmarkHighlighter().highlight(line)
    console.print(Align.center(line))


def _print_benchmark_block(
    scores: dict[str, float], *, vendor: str, benchmark: str,
) -> None:
    """Print one benchmark's results: a centralized header (Rich rule + highlighted
    vendor/doc-count line) followed by the centralized, left-aligned, boxed, captioned
    score table with the six-tier colour gradient. No table title — the header line
    already carries the vendor and doc count, so a title would duplicate it.
    """
    if not scores:
        console.print("[yellow]no matched documents scored[/yellow]")
        return
    _print_benchmark_header(vendor=vendor, benchmark=benchmark, n_docs=len(scores))
    console.print(Align.center(_score_table(scores)))


def _print_accept_compare_table(data: ReportData) -> None:
    """Render the accept-compare report to the console as an elegant Rich table.

    The markdown report is still written to ``accepted_report.md`` for the record;
    this is the live console view (redline vs accepted, with per-doc delta).
    """
    per_doc = data["per_doc"]
    if not per_doc:
        console.print("[yellow]accept-compare: no matched documents scored[/yellow]")
        return
    _print_benchmark_header(vendor=data["tool"], benchmark="accepted_changes", n_docs=data["n_docs"])
    ar = data["aggregate_redline"]
    aa = data["aggregate_accepted"]

    def fmt(v: float | None) -> str:
        return "—" if v is None else f"{v:.2f}"

    def cell(v: float | None) -> str:
        return "[dim]—[/]" if v is None else f"[{_score_style(v)}]{v:.2f}[/]"

    def delta_cell(d: float | None) -> str:
        if d is None:
            return "[dim]—[/]"
        if d >= 1e-6:
            return f"[green]+{d:.2f}[/]"
        if d <= -1e-6:
            return f"[red]{d:.2f}[/]"
        return f"[dim]{d:.2f}[/]"

    table = Table(
        caption=(
            f'redline  mean {fmt(ar.get("mean"))} · median {fmt(ar.get("median"))}    '
            f'accepted  mean {fmt(aa.get("mean"))} · median {fmt(aa.get("median"))}    '
            f'n {data["n_docs"]}'
        ),
        caption_style="dim",
        box=box.ROUNDED,
        row_styles=["", "dim"],
    )
    table.add_column("document", overflow="fold", justify="left", style="#3B82E0")
    table.add_column("redline", justify="right", header_style="bold")
    table.add_column("accepted", justify="right", header_style="bold")
    table.add_column("delta", justify="right", header_style="bold")
    for k in sorted(per_doc):
        d = per_doc[k]
        table.add_row(k, cell(d["redline_score"]), cell(d["accepted_score"]), delta_cell(d["delta"]))
    if data["accept_failures"]:
        table.add_section()
        for f in data["accept_failures"]:
            table.add_row(
                str(f.get("doc", "?")),
                "[red]accept failed[/]",
                "",
                str(f.get("error", "")),
            )
    console.print(Align.center(table))


@app.command()
def render(
    source: Path = typer.Argument(..., help="folder of DOCX (auto/word/soffice) or PDF (passthrough)"),
    work_dir: Path = typer.Argument(..., help="scratch dir; PDFs land in <work_dir>/pdf"),
    backend: str = typer.Option(
        "auto", "--backend", "-b",
        help="auto = Word through scripts/word_pdf.py where this machine has it, else soffice",
    ),
    jobs: int = typer.Option(12, "--jobs", "-j"),
    force: bool = typer.Option(False, "--force", "-f"),
) -> None:
    """Render a folder of documents to PDF."""
    report = _renderer(backend).to_pdfs(source, work_dir, force=force, jobs=jobs)
    console.print(
        f"rendered [green]{report.ok_count}[/green] ok, [red]{report.fail_count}[/red] failed → {report.pdf_dir}",
    )
    for r in report.results:
        if not r.ok:
            console.print(f"  [red]FAIL[/red] {r.source.name}: {r.error}")
    raise typer.Exit(1 if report.fail_count else 0)


@app.command(name="word-validate")
def word_validate(
    target: Path = typer.Argument(..., help="a .docx file or a folder of .docx"),
    timeout: float = typer.Option(60.0, "--timeout", help="minimum per-file budget in seconds"),
    k: float = typer.Option(4.0, "--k", help="budget multiplier over the measured reference open"),
    reference: Path | None = typer.Option(
        None, "--reference",
        help="known-Word-valid .docx (or a dir; the largest .docx is used), opened "
        "ONCE to calibrate the per-doc budget to this machine's Word speed",
    ),
    json_out: Path | None = typer.Option(
        None, "--json", help="write per-doc outcomes (valid/invalid/unjudgeable) to this JSON file",
    ),
) -> None:
    """Word-validity gate: open each .docx in Microsoft Word; an observed modal
    (repair/warning dialog, via System Events) is INVALID, a clean open is VALID,
    and budget exhaustion with no modal is UNJUDGEABLE (recorded, not a failure —
    Word was merely slow; TODO §1).

    LOCAL/INTERACTIVE only (macOS + Word). Word windows will open and close; grant
    any automation-permission prompt (permission prompts never fail validity).
    """
    from neurotic_docx_bench.render import word as word_mod

    if not word_mod.word_available():
        console.print("[red]word-validate needs macOS with Microsoft Word installed[/red]")
        raise typer.Exit(2)
    if not target.exists():
        console.print(f"[red]no such file or directory: {target}[/red]")
        raise typer.Exit(2)
    docs = sorted(target.glob("*.docx")) if target.is_dir() else [target]
    if not docs:
        console.print(f"[yellow]no .docx found at {target}[/yellow]")
        raise typer.Exit(2)

    ref_duration: float | None = None
    if reference is not None:
        ref_docx: Path | None = reference
        if reference.is_dir():
            candidates = sorted(reference.glob("*.docx"), key=lambda p: p.stat().st_size)
            ref_docx = candidates[-1] if candidates else None
        if ref_docx is None or not ref_docx.is_file():
            console.print(f"[yellow]no reference .docx at {reference} — using plain timeout[/yellow]")
        else:
            ref_duration = word_mod.measure_reference_open(ref_docx, timeout=max(timeout, 600.0))
            if ref_duration is None:
                console.print(
                    f"[yellow]reference open failed ({ref_docx.name}) — using plain timeout[/yellow]",
                )
            else:
                console.print(
                    f"reference open {ref_docx.name}: {ref_duration:.1f}s → "
                    f"budget {max(timeout, k * ref_duration):.0f}s per doc"
                )

    n_valid = n_invalid = n_unjudgeable = 0
    records: dict[str, dict[str, object]] = {}
    target_resolved = target.resolve()
    # Directory target → keys relative to the folder; single-file target → filename only.
    record_root = target_resolved if target.is_dir() else target_resolved.parent
    for docx in docs:
        try:
            result = word_mod.validate_one(
                docx, timeout=timeout, k=k, reference_duration_s=ref_duration,
            )
        except word_mod.ModalProbeError as exc:
            console.print(f"[red]word-validate probe unavailable:[/red] {exc}")
            raise typer.Exit(2) from exc
        try:
            record_key = str(docx.resolve().relative_to(record_root))
        except ValueError:
            record_key = str(docx.resolve())
        records[record_key] = {
            "outcome": result.outcome,
            "error": result.error,
            "duration_s": round(result.duration_s, 3),
        }
        if result.outcome == "valid":
            n_valid += 1
            console.print(f"  [green]VALID[/green] {docx.name}")
        elif result.outcome == "invalid":
            n_invalid += 1
            console.print(f"  [red]INVALID[/red] {docx.name}: {result.error}")
        else:
            n_unjudgeable += 1
            console.print(f"  [yellow]UNJUDGEABLE[/yellow] {docx.name}: {result.error}")
    console.print(
        f"word-validate: [green]{n_valid} valid[/green], [red]{n_invalid} invalid[/red], "
        f"[yellow]{n_unjudgeable} unjudgeable[/yellow]",
    )
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps({
            "target": str(target),
            "timeout": timeout,
            "k": k,
            "reference": str(reference) if reference else None,
            "reference_duration_s": ref_duration,
            "generated_at": datetime.now(UTC).isoformat(),
            "results": records,
        }, indent="\t", sort_keys=True) + "\n")
        console.print(f"per-doc outcomes → {json_out}")
    raise typer.Exit(1 if n_invalid else 0)


@app.command()
def compare(
    candidate: Path = typer.Argument(..., help="folder of candidate PDFs"),
    oracle: Path = typer.Argument(..., help="folder of Word oracle PDFs"),
    tool: str | None = typer.Option(None, "--tool", help="tool token in candidate names (…_<tool>_redline)"),
    dpi: int = typer.Option(144, "--dpi"),
    jobs: int = typer.Option(12, "--jobs", "-j"),
    limit: int | None = typer.Option(None, "--limit"),
    json_out: Path | None = typer.Option(None, "--json", help="write scores as JSON"),
    device: str | None = _device_option(),
) -> None:
    """Score a folder of candidate redline PDFs against the Word oracle redlines."""
    cand_dir, is_temp = _limited_source(candidate, "*.pdf", limit)
    try:
        with tempfile.TemporaryDirectory(prefix="bench-work.") as work, kernels.device_env(device):
            per_doc = pipeline.score_folders_full(
                oracle, cand_dir, Path(work), dpi=dpi, jobs=jobs, candidate_tool=tool,
            )
    finally:
        if is_temp:
            shutil.rmtree(cand_dir, ignore_errors=True)
    scores = {k: _get_overall_score(v) for k, v in per_doc.items()}
    _warn_mismatches(per_doc)
    _print_benchmark_block(
        scores,
        vendor=tool or "candidate",
        benchmark="compare",
    )
    if json_out:
        json_out.write_text(json.dumps(scores, indent=2, sort_keys=True))
        console.print(f"wrote {json_out}")


def _stamp_tool_version(report: dict, json_out: Path, tool_version: str | None) -> None:
    """Record ``tool_version`` on every tool row that has none, and rewrite ``json_out``.

    A ``--score-only`` run never sees the binary that made the PDFs, so without
    this its report and its converters.jsonl line carry ``version: null``.
    """
    if not tool_version:
        return
    for data in (report.get("tools") or {}).values():
        if data.get("version") is None:
            data["version"] = tool_version
    json_out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _ledger_report_path(json_out: Path) -> str:
    """``json_out`` relative to the working directory when it lies inside it, so a
    converters.jsonl line does not carry one machine's absolute path."""
    try:
        return Path(json_out).resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return str(json_out)


def _append_converter_lines(report: dict, json_out: Path) -> None:
    """Append one store line per tool of a converter report to results/converters.jsonl;
    the published tables are built from that store by ``bench report``."""
    from neurotic_docx_bench.ledger import converters as conv

    n = conv.append_report(
        conv.DEFAULT_CONVERTERS_PATH,
        report,
        hardware=hardware.hardware_info(),
        report_path=_ledger_report_path(json_out),
    )
    console.print(f"appended {n} line(s) to {conv.DEFAULT_CONVERTERS_PATH}")


@app.command(name="ingest-converter-reports")
def ingest_converter_reports(
    reports: list[Path] = typer.Argument(..., help="report JSON files from docx-to-pdf / docxide-metrics"),
    store: Path = typer.Option(Path("results/converters.jsonl"), "--store"),
) -> None:
    """Backfill results/converters.jsonl from existing report JSON files (one line per tool)."""
    from neurotic_docx_bench.ledger import converters as conv

    total = 0
    for p in reports:
        report = json.loads(Path(p).read_text(encoding="utf-8"))
        total += conv.append_report(store, report, hardware=None, report_path=str(p))
    console.print(f"appended {total} line(s) to {store}")


@app.command(name="itt-complete-reports")
def itt_complete_reports(
    reports: list[Path] = typer.Argument(..., help="listed score-only docx-to-pdf report JSON files"),
    store: Path = typer.Option(Path("results/converters.jsonl"), "--store"),
) -> None:
    """Score 0 the listed documents a score-only report dropped (#69).

    Writes ``<report>_itt.json`` beside each report that dropped any and appends
    its lines to the store (append-only; the earlier lines stay). The hardware is
    the one the store recorded for the original report.
    """
    from neurotic_docx_bench import docx_to_pdf
    from neurotic_docx_bench.ledger import converters as conv

    known: dict[str, object] = {}
    if store.is_file():
        for raw in store.read_text(encoding="utf-8").splitlines():
            line = json.loads(raw)
            if line.get("hardware"):
                known[str(line.get("report_path"))] = line["hardware"]
    total = 0
    for p in reports:
        done, added = docx_to_pdf.itt_complete_listed(json.loads(Path(p).read_text(encoding="utf-8")))
        if not added:
            console.print(f"{p}: nothing dropped")
            continue
        out = Path(p).with_name(f"{Path(p).stem}_itt.json")
        out.write_text(json.dumps(done, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        hw = known.get(str(p)) or known.get(_ledger_report_path(Path(p)))
        n = conv.append_report(store, done, hardware=hw if isinstance(hw, dict) else None,
                               report_path=_ledger_report_path(out))
        total += n
        console.print(f"{p}: {len(added)} dropped document(s) scored 0 -> {out} ({n} line(s))")
    console.print(f"appended {total} line(s) to {store}")


def _conversion_source(path: Path, tool: str) -> dict:
    """The report of the run a score-only re-score replaces.

    The lane must be named exactly: a report with one lane is not this lane
    unless it says so, and a conversion record carried into the wrong lane
    would be a lie.
    """
    source = json.loads(Path(path).read_text(encoding="utf-8"))
    tools = source.get("tools") if isinstance(source, dict) else None
    if not isinstance(tools, dict) or not tools:
        raise typer.BadParameter(f"{path}: no tool scores to carry the conversion record from")
    block = tools.get(tool)
    if not isinstance(block, dict):
        raise typer.BadParameter(f"{path}: no {tool!r} lane to carry the conversion record from")
    return source


def _carry_conversions(
    report: dict, source: dict, tool: str, source_path: Path, json_out: Path,
) -> None:
    """Put the conversion record of ``source`` back into a score-only report.

    The re-score knows the scores; the conversion (the binary, the seconds it
    took, the documents the vendor refused) belongs to the run that converted
    them.  The report says where that record came from.
    """
    from neurotic_docx_bench.docx_to_pdf import carry_conversion_record

    try:
        carry_conversion_record(report, source, tool)
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    report["carried_conversions"] = {
        "from": str(source_path),
        "at": datetime.now(UTC).isoformat(),
    }
    json_out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def _corpus_word_selection(
    *,
    origin: str | None,
    files_list: list[Path],
    score_only: bool,
    locations: list[Path],
    config: Path,
    tool: str | None,
):
    """Resolve corpus/word pairs for the two DOCX→PDF commands. Warn, do not fail, on gaps."""
    from neurotic_docx_bench.word_pdf_source import select_corpus_word_pdfs, word_pdf_from_config

    root, states = word_pdf_from_config(config)
    try:
        selected = select_corpus_word_pdfs(
            origin=origin or "all",
            root=root,
            states=states,
            files_list=files_list,
            score_only=score_only,
            locations=locations,
            tool=tool,
        )
    except ValueError as exc:
        raise typer.BadParameter(str(exc)) from exc
    for warning in selected.warnings:
        console.print(f"warning: {warning}")
    return selected


def _write_empty_word_pdf_report(json_out: Path, track: str, warnings: list[str]) -> dict:
    """A selection with nothing to measure is a warning, not a failed run."""
    report = {
        "track": track,
        "oracle": "microsoft_word",
        "n": 0,
        "stems": [],
        "warnings": warnings,
        "tools": {},
    }
    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def _registered_converter(name: str) -> bool:
    """A --score-only label: the PDFs were made elsewhere, so the label only has to be a
    converter spelling bench.registry.yaml maps (the store line is useless otherwise)."""
    if name == "soffice":
        return True
    from neurotic_docx_bench.ledger.registry import load_registry

    try:
        return load_registry().resolve_converter(name) is not None
    except (OSError, TypeError, ValueError):
        return False


@app.command(name="docx-to-pdf")
def docx_to_pdf_eval(
    converter: Path = typer.Option(
        None,
        "--converter",
        help="override binary for a single --tool (or jubarte-shaped convert if no --tool).",
    ),
    tool: list[str] = typer.Option(
        [],
        "--tool",
        help="converter to run (repeatable): rdocx, office2pdf, pdfitdown, doxx, libreoffice_convert_rust, dxpdf, docxide-pdf, pymupdf-pro, genoffice, docxodus, apryse.",
    ),
    json_out: Path = typer.Option(
        Path("results/docx_to_pdf.json"),
        "--json",
        help="write per-doc scores + ITT aggregates",
    ),
    work_dir: Path | None = typer.Option(None, "--work-dir", help="scratch dir for PDFs and rasters"),
    jobs: int = typer.Option(os.cpu_count() or 8, "--jobs", "-j"),
    dpi: int = typer.Option(144, "--dpi"),
    limit: int | None = typer.Option(None, "--limit", help="score only the first N fixtures (tests)"),
    resume: bool = typer.Option(True, "--resume/--no-resume", help="reuse existing candidate PDFs"),
    convert_workers: int = typer.Option(8, "--convert-workers", help="parallel convert processes per tool"),
    track: str | None = typer.Option(
        None,
        "--track",
        help=(
            "legacy pinned set: docx_to_pdf (accepted+randomized redlines) or "
            "docx_to_pdf_no_redline_docs (source PDFs). Omit this to measure corpus/word."
        ),
    ),
    origin: str | None = typer.Option(
        None,
        "--origin",
        help=(
            "corpus/word state to convert: clean, tracking_without_comments, "
            "with_comments_clean, with_comments_tracking, all, or list. "
            "Default when --track is omitted: all."
        ),
    ),
    files_list: list[Path] = typer.Option(
        [],
        "--files-list",
        help=(
            "with --origin list: a corpus docx that has its Word PDF, or a Word PDF "
            "under <state>/pdf. Repeat for each path."
        ),
    ),
    score_only: bool = typer.Option(
        False,
        "--score-only",
        help=(
            "skip conversion and score the PDFs given by --location-to-score; needs the "
            "single --tool that made them (its results/converters.jsonl label, e.g. soffice)."
        ),
    ),
    location_to_score: list[Path] = typer.Option(
        [],
        "--location-to-score",
        help="with --score-only: a folder of PDFs, or a PDF path. Repeatable.",
    ),
    config: Path = typer.Option(
        Path("bench.yaml"),
        "--config",
        help="bench yaml whose word_pdf.root is the corpus (default corpus/word).",
    ),
    tool_version: str | None = typer.Option(
        None,
        "--tool-version",
        help="with --score-only: version of the tool that made the PDFs (e.g. 'jubarte 0.9.3').",
    ),
    carry_conversions_from: Path | None = typer.Option(
        None,
        "--carry-conversions-from",
        help=(
            "with --score-only: the report of the run that converted the documents. "
            "Its conversion record (the converter and the per-document conversion "
            "seconds) is carried into this report: a score-only run knows the "
            "scores, not the conversion."
        ),
    ),
    store: bool = typer.Option(
        True,
        "--store/--no-store",
        help="append the report's lines to results/converters.jsonl; --no-store is a scratch evaluation",
    ),
) -> None:
    """Score Word PDFs from corpus/word.

    ``--origin`` is one of the four states, ``all``, or ``list``. Conversion
    runs on every Word PDF that has a DOCX with the same stem. A DOCX with no
    Word PDF is a warning and is not converted. ``--score-only`` skips
    conversion and scores every Word PDF that also has a PDF under
    ``--location-to-score``. ``--track`` is the older pinned set and does not
    combine with ``--origin``.

    Each ``--tool`` is invoked on its own headless convert path. Convert crashes
    and non-PDF output are generate failures scored as 0 (intent-to-treat).
    """
    from neurotic_docx_bench.docx_to_pdf import TRACKS, WORD_PDF_TOOLS, run_eval

    tools = tool or None
    if tools:
        unknown = [
            name
            for name in tools
            if name not in WORD_PDF_TOOLS
            and name != "jubarte"
            and not (score_only and _registered_converter(name))
        ]
        if unknown:
            raise typer.BadParameter(f"unknown --tool: {', '.join(unknown)}")
    if track is not None:
        if origin is not None or files_list or score_only or location_to_score:
            raise typer.BadParameter(
                "--track uses the pinned Word sets and does not take "
                "--origin, --files-list, --score-only, or --location-to-score",
            )
        if track not in TRACKS:
            raise typer.BadParameter(f"unknown --track {track}; known: {sorted(TRACKS)}")
        report = run_eval(
            json_out,
            converter=converter,
            tools=tools,
            jobs=jobs,
            dpi=dpi,
            work_dir=work_dir,
            limit=limit,
            resume=resume,
            convert_workers=convert_workers,
            track=track,
        )
    else:
        if score_only and len(tool) > 1:
            raise typer.BadParameter("--score-only scores one PDF set; pass a single --tool")
        if score_only and not tool:
            raise typer.BadParameter(
                "--score-only needs the --tool that made the PDFs (its "
                "results/converters.jsonl label, e.g. --tool soffice)"
            )
        label = tool[0] if score_only else None
        run_tools = (label,) if score_only else tools
        carry = None
        if carry_conversions_from is not None:
            if not score_only:
                raise typer.BadParameter(
                    "--carry-conversions-from is for a --score-only re-score: a run "
                    "that converts has the conversion record already",
                )
            carry = _conversion_source(carry_conversions_from, label or "")
        selected = _corpus_word_selection(
            origin=origin,
            files_list=files_list,
            score_only=score_only,
            locations=location_to_score,
            config=config,
            tool=label,
        )
        if not selected.fixtures:
            report = _write_empty_word_pdf_report(
                json_out, f"corpus/word:{origin or 'all'}", selected.warnings,
            )
            console.print(f"docx-to-pdf  n=0  → {json_out}")
            return
        report = run_eval(
            json_out,
            converter=converter,
            tools=run_tools,
            jobs=jobs,
            dpi=dpi,
            work_dir=work_dir,
            limit=limit,
            resume=resume,
            convert_workers=convert_workers,
            track=f"corpus/word:{origin or 'all'}",
            fixtures=selected.fixtures,
            check_pins=False,
            score_only=score_only,
            candidates=selected.candidates,
            warnings=selected.warnings,
        )
        if score_only:
            _stamp_tool_version(report, json_out, tool_version)
        if carry is not None:
            _carry_conversions(report, carry, label or "", carry_conversions_from, json_out)
    bits = [f"docx-to-pdf  n={report['n']}"]
    for name, data in (report.get("tools") or {}).items():
        bits.append(
            f"{name}: scored={data.get('n_scored')} itt={data.get('itt_n')} "
            f"mean={data.get('mean')} median={data.get('median')} "
            f"fail={data.get('failures')}",
        )
    bits.append(f"→ {json_out}")
    console.print("  ".join(bits))
    if store:
        _append_converter_lines(report, json_out)
    else:
        console.print("--no-store: nothing appended to results/converters.jsonl")


@app.command(name="docxide-metrics")
def docxide_metrics_eval(
    tool: list[str] = typer.Option(
        [],
        "--tool",
        help="converter to run (repeatable); default: docxide-pdf and jubarte.",
    ),
    converter: Path = typer.Option(
        None, "--converter", help="override the binary when a single --tool is given.",
    ),
    json_out: Path = typer.Option(
        Path("results/docxide_metrics.json"),
        "--json",
        help="write per-doc Jaccard/text-boundary + ITT aggregates",
    ),
    work_dir: Path | None = typer.Option(None, "--work-dir", help="scratch dir for candidate PDFs"),
    limit: int | None = typer.Option(None, "--limit", help="score only the first N fixtures (tests)"),
    resume: bool = typer.Option(True, "--resume/--no-resume", help="reuse existing candidate PDFs"),
    convert_workers: int = typer.Option(8, "--convert-workers", help="parallel convert processes per tool"),
    score_workers: int = typer.Option(os.cpu_count() or 4, "--score-workers", help="parallel scoring processes"),
    origin: str | None = typer.Option(
        None,
        "--origin",
        help=(
            "corpus/word state to convert: clean, tracking_without_comments, "
            "with_comments_clean, with_comments_tracking, all, or list. Default: all."
        ),
    ),
    files_list: list[Path] = typer.Option(
        [],
        "--files-list",
        help=(
            "with --origin list: a corpus docx that has its Word PDF, or a Word PDF "
            "under <state>/pdf. Repeat for each path."
        ),
    ),
    score_only: bool = typer.Option(
        False,
        "--score-only",
        help=(
            "skip conversion and score the PDFs given by --location-to-score; needs the "
            "single --tool that made them (its results/converters.jsonl label, e.g. soffice)."
        ),
    ),
    location_to_score: list[Path] = typer.Option(
        [],
        "--location-to-score",
        help="with --score-only: a folder of PDFs, or a PDF path. Repeatable.",
    ),
    config: Path = typer.Option(
        Path("bench.yaml"),
        "--config",
        help="bench yaml whose word_pdf.root is the corpus (default corpus/word).",
    ),
    tool_version: str | None = typer.Option(
        None,
        "--tool-version",
        help="with --score-only: version of the tool that made the PDFs (e.g. 'jubarte 0.9.3').",
    ),
) -> None:
    """Score corpus/word with docxide-pdf's Jaccard and text-boundary metrics.

    ``--origin`` is one of the four states, ``all``, or ``list``. Conversion
    runs on every Word PDF that has a DOCX with the same stem. A DOCX with no
    Word PDF is a warning and is not converted. ``--score-only`` skips
    conversion and scores every Word PDF that also has a PDF under
    ``--location-to-score``. Metrics are page_metrics.py at 150 DPI. Convert
    failures score 0 on both metrics (intent-to-treat).
    """
    from neurotic_docx_bench import docxide_metrics as dm
    from neurotic_docx_bench.docx_to_pdf import WORD_PDF_TOOLS

    if score_only and len(tool) > 1:
        raise typer.BadParameter("--score-only scores one PDF set; pass a single --tool")
    if score_only and not tool:
        raise typer.BadParameter(
            "--score-only needs the --tool that made the PDFs (its "
            "results/converters.jsonl label, e.g. --tool soffice)"
        )
    if score_only:
        tools = (tool[0],)
        label = tool[0]
    else:
        tools = tuple(tool) or dm.DEFAULT_TOOLS
        label = None
    unknown = [
        name
        for name in tools
        if name not in WORD_PDF_TOOLS
        and name != "jubarte"
        and not (score_only and _registered_converter(name))
    ]
    if unknown:
        raise typer.BadParameter(f"unknown --tool: {', '.join(unknown)}")
    selected = _corpus_word_selection(
        origin=origin,
        files_list=files_list,
        score_only=score_only,
        locations=location_to_score,
        config=config,
        tool=label,
    )
    if not selected.fixtures:
        _write_empty_word_pdf_report(
            json_out, f"corpus/word:{origin or 'all'}", selected.warnings,
        )
        console.print(f"docxide-metrics  n=0  → {json_out}")
        return
    report = dm.run_eval(
        json_out,
        tools=tools,
        converter=converter,
        work_dir=work_dir,
        limit=limit,
        resume=resume,
        convert_workers=convert_workers,
        score_workers=score_workers,
        fixtures=selected.fixtures,
        check_pins=False,
        score_only=score_only,
        candidates=selected.candidates,
        warnings=selected.warnings,
        fixture_track=f"corpus/word:{origin or 'all'}",
    )
    if score_only:
        _stamp_tool_version(report, json_out, tool_version)
    bits = [f"docxide-metrics  n={report['n']}"]
    for name, data in (report.get("tools") or {}).items():
        m = data.get("metrics") or {}
        get = lambda key, stat: float((m.get(key) or {}).get(stat) or 0.0)  # noqa: E731
        bits.append(
            f"{name}: scored={data.get('n_scored')} "
            f"jaccard={get('jaccard', 'mean'):.2f}/{get('jaccard', 'median'):.2f} "
            f"ssim={get('ssim', 'mean'):.2f}/{get('ssim', 'median'):.2f} "
            f"textbnd={get('text_boundary', 'mean'):.2f}/{get('text_boundary', 'median'):.2f} "
            f"fail={data.get('failures')}",
        )
    bits.append(f"→ {json_out}")
    console.print("  ".join(bits))
    _append_converter_lines(report, json_out)


def _agg(values: Iterable[float | None]) -> dict[str, float | int]:
    vals = [v for v in values if v is not None]
    if not vals:
        return {}
    return {
        "mean": round(statistics.mean(vals), 2),
        "median": round(statistics.median(vals), 2),
        "min": round(min(vals), 2),
        "max": round(max(vals), 2),
        "n": len(vals),
    }


def _accepted_report(
    tool: str,
    redline_scores: dict[str, float],
    accepted_scores: dict[str, float],
    accept_failures: list[dict[str, str | None]],
    *,
    accepted_per_doc: PerDocScores | None = None,
) -> tuple[str, ReportData]:
    """Build the accepted-vs-accepted report (markdown, json-able dict).

    ``redline_scores`` are the run's normal scores (tool redline vs Word-oracle redline);
    ``accepted_scores`` diff the ACCEPTED tool output against the ACCEPTED ground truth.
    """
    keys = sorted(set(redline_scores) | set(accepted_scores))
    per_doc: dict[str, dict[str, float | None]] = {}
    for k in keys:
        r = redline_scores.get(k)
        a = accepted_scores.get(k)
        per_doc[k] = {
            "redline_score": r,
            "accepted_score": a,
            "delta": round(a - r, 2) if (a is not None and r is not None) else None,
        }
    data: ReportData = {
        "tool": tool,
        "n_docs": len(keys),
        "aggregate_redline": _agg(redline_scores.values()),
        "aggregate_accepted": _agg(accepted_scores.values()),
        "per_doc": per_doc,
        "accept_failures": accept_failures,
        **pipeline.page_metrics_summary(accepted_per_doc or {}),
    }

    def fmt(v: float | None) -> str:
        return "—" if v is None else f"{v:.2f}"

    md = [
        f"# accepted-changes comparison — {tool}",
        "",
        "Scores of the tool's redline with ALL changes accepted, diffed against the",
        "accepted ground truth (Word's redline, all changes accepted), next to the",
        "normal redline-vs-redline score.",
        "",
        "| aggregate | redline | accepted |",
        "| --- | ---: | ---: |",
    ]
    aggregate_redline = data["aggregate_redline"]
    aggregate_accepted = data["aggregate_accepted"]
    for m in ("mean", "median", "min", "max", "n"):
        redline_val = aggregate_redline.get(m, "—")  # type: ignore[arg-type]
        accepted_val = aggregate_accepted.get(m, "—")  # type: ignore[arg-type]
        md.append(f"| {m} | {redline_val} | {accepted_val} |")
    md += ["", "Page metrics are 0-1 (accepted output); means exclude uncomputable values.",
           "", "| document | redline | accepted | delta | Jaccard | SSIM | Text boundary |",
           "| --- | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for k in keys:
        d = per_doc[k]
        metrics = data["page_metrics"].get(k, {})
        cells = ["—" if metrics.get(key) is None else f"{metrics[key]:.6f}"
                 for key in ("jaccard", "ssim", "text_boundary")]
        md.append(f'| {k} | {fmt(d["redline_score"])} | {fmt(d["accepted_score"])} | {fmt(d["delta"])} | '
                  + " | ".join(cells) + " |")
    if accept_failures:
        md += ["", f"## accept failures ({len(accept_failures)})", ""]
        md += [f'- `{f["doc"]}`: {f["error"]}' for f in accept_failures]
    return "\n".join(md) + "\n", data


def _accept_compare_stage(
    rc: RunConfig,
    run_dir: Path,
    docx_source: Path,
    per_doc: PerDocScores,
    accepted_oracle_pdf: Path,
    use_dpi: int,
    *,
    exclude_keys: set[str] | None = None,
    only_keys: set[str] | None = None,
    backend: str = "soffice",
) -> BenchmarkOutcome:
    """Copy the freshly generated redlines, accept ALL tracked changes, render, and score
    the accepted copies against the accepted ground truth; write the diff report.
    Returns a :class:`BenchmarkOutcome` with scores, per_doc, failures, and timings
    for the ``accepted_changes`` benchmark.

    ``exclude_keys``/``only_keys`` apply the run's sealed-holdout filter to this
    stage's scored keys AND failure records, so the emitted ``accepted_changes``
    line's scoring universe matches its ``holdout_mode`` stamp (the accepted
    side of a sealed pair must not be published by a normal run). Lenient key
    matching (``strict_filter_keys=False``): the accepted oracle covers only a
    subset of the holdout sampling universe.
    """
    from neurotic_docx_bench import accept_changes

    console.print("[bold]accept-compare:[/bold] accepting tracked changes on the generated redlines")
    accepted_dir = run_dir / "accepted_docx"
    results = accept_changes.process_folder(docx_source, accepted_dir, reject=False, jobs=rc.jobs)
    accept_failures = [
        # Normalize into the score key space (strip .docx + `_<tool>_redline` infix).
        {"doc": pipeline.redline_key(r.source.stem, rc.name), "stage": "accept", "error": r.error}
        for r in results
        if not r.ok
    ]
    if accept_failures:
        console.print(f"[yellow]{len(accept_failures)} accept failure(s)[/yellow]")

    docx_renderer, soffice_id = _docx_renderer(backend)
    report = _cached_renderer(docx_renderer, soffice_id).to_pdfs(accepted_dir, run_dir / "accepted", jobs=rc.jobs)
    if report.fail_count:
        console.print(f"[yellow]{report.fail_count} accepted-render failure(s)[/yellow]")

    accepted_per_doc = pipeline.score_folders_full(
        accepted_oracle_pdf,
        report.pdf_dir,
        run_dir / "accepted_score",
        dpi=use_dpi,
        jobs=rc.jobs,
        candidate_tool=rc.name,
        exclude_keys=exclude_keys,
        cache=content_cache.active(),
        renderer_id=soffice_id,
        only_keys=only_keys,
        strict_filter_keys=False,
    )
    accepted_scores = {k: _get_overall_score(v) for k, v in accepted_per_doc.items()}
    redline_scores = {k: _get_overall_score(v) for k, v in per_doc.items()}
    md, data = _accepted_report(rc.name, redline_scores, accepted_scores, accept_failures,
                                accepted_per_doc=accepted_per_doc)
    (run_dir / "accepted_report.md").write_text(md)
    (run_dir / "accepted_report.json").write_text(json.dumps(data, indent=2, sort_keys=True))
    _print_accept_compare_table(data)
    console.print(f'accepted report → {run_dir / "accepted_report.md"}')

    # Collect accept-stage failures (accept + render) and timings for the
    # self-contained Results line. Failures share the scores' holdout universe
    # (else the line's ITT stats leak across the seal).
    stage_failures: list[FailureRecord] = list(accept_failures)
    stage_failures.extend(
        {"doc": pipeline.redline_key(r.source.stem, rc.name), "stage": "render", "error": r.error or "render failed"}
        for r in report.results
        if not r.ok
    )
    stage_failures = pipeline.filter_failure_records(
        stage_failures, exclude_keys=exclude_keys, only_keys=only_keys,
    )
    stage_timings: dict[str, dict[str, float]] = {}
    for r in report.results:
        if r.duration_ns is not None:
            key = pipeline.redline_key(r.source.stem, rc.name)
            stage_timings.setdefault(key, {})["render_s"] = r.duration_ns / 1e9
    for key, result in accepted_per_doc.items():
        entry = stage_timings.setdefault(key, {})
        raster_ns = result.get("raster_ns")
        if raster_ns is not None:
            entry["raster_s"] = float(raster_ns) / 1e9
        score_ns = result.get("score_ns")
        if score_ns is not None:
            entry["score_s"] = float(score_ns) / 1e9

    return BenchmarkOutcome(
        benchmark="accepted_changes",
        scores=accepted_scores,
        per_doc=cast("dict[str, dict[str, object]] | None", accepted_per_doc),
        failures=stage_failures,
        speed_samples_ms=stages.speed_samples_from_timings(stage_timings, "render_s"),
        timings=stage_timings,
    )


def _roundtrip_report(tool: str, scores: dict[str, float], per_doc: PerDocScores) -> dict:
    """Standalone roundtrip report, keeping pixel scores and parallel page metrics."""
    return {"tool": tool, "n_docs": len(scores), "scores": scores,
            **pipeline.page_metrics_summary(per_doc)}


def _roundtrip_stage(
    rc: RunConfig, run_dir: Path, roundtrip_oracle_pdf: Path, use_dpi: int, limit: int | None,
    sample_seed: int | None = None, backend: str = "soffice",
) -> BenchmarkOutcome | None:
    """Score the tool's roundtrip output (``out/roundtrip/<tool>/``) against the original
    corpus rendered to PDF — an identity / re-serialization fidelity test. A perfect
    roundtrip (no visual change) scores 100. Returns a :class:`BenchmarkOutcome` with
    scores, per_doc, failures, and timings for the ``roundtrip`` benchmark, or ``None``
    when skipped.
    """
    rt_dir = Path("out/roundtrip") / rc.name
    if not rt_dir.is_dir():
        console.print(f"[yellow]roundtrip: no output for {rc.name} (expected {rt_dir}), skipping[/yellow]")
        return None

    console.print(f"[bold]roundtrip:[/bold] scoring {rc.name} roundtrip fidelity ({rt_dir})")
    rt_source, is_temp = _limited_source(rt_dir, "*.docx", limit, seed=sample_seed)
    try:
        docx_renderer, soffice_id = _docx_renderer(backend)
        report = _cached_renderer(docx_renderer, soffice_id).to_pdfs(rt_source, run_dir / "roundtrip", jobs=rc.jobs)
        if report.fail_count:
            console.print(f"[yellow]{report.fail_count} roundtrip-render failure(s)[/yellow]")
        per_doc = pipeline.score_folders_plain(
            roundtrip_oracle_pdf, report.pdf_dir, run_dir / "roundtrip_score", dpi=use_dpi, jobs=rc.jobs,
            cache=content_cache.active(), renderer_id=soffice_id,
        )
    finally:
        if is_temp:
            shutil.rmtree(rt_source, ignore_errors=True)

    scores = {k: _get_overall_score(v) for k, v in per_doc.items()}
    if scores:
        _print_benchmark_block(
            scores, vendor=rc.name, benchmark="roundtrip",
        )
    else:
        console.print("[yellow]roundtrip: no matched documents scored[/yellow]")
    data = _roundtrip_report(rc.name, scores, per_doc)
    (run_dir / "roundtrip_report.json").write_text(json.dumps(data, indent=2, sort_keys=True))
    console.print(f'roundtrip report → {run_dir / "roundtrip_report.json"}')

    # Collect roundtrip-stage failures and timings for the self-contained Results line.
    stage_failures: list[FailureRecord] = []
    stage_failures.extend(
        {"doc": pipeline.redline_key(r.source.stem, rc.name), "stage": "render", "error": r.error or "render failed"}
        for r in report.results
        if not r.ok
    )
    stage_timings: dict[str, dict[str, float]] = {}
    for r in report.results:
        if r.duration_ns is not None:
            key = pipeline.redline_key(r.source.stem, rc.name)
            stage_timings.setdefault(key, {})["render_s"] = r.duration_ns / 1e9
    for key, result in per_doc.items():
        entry = stage_timings.setdefault(key, {})
        raster_ns = result.get("raster_ns")
        if raster_ns is not None:
            entry["raster_s"] = float(raster_ns) / 1e9
        score_ns = result.get("score_ns")
        if score_ns is not None:
            entry["score_s"] = float(score_ns) / 1e9

    return BenchmarkOutcome(
        benchmark="roundtrip",
        scores=scores,
        per_doc=cast("dict[str, dict[str, object]] | None", per_doc),
        failures=stage_failures,
        speed_samples_ms=stages.speed_samples_from_timings(stage_timings, "render_s"),
        timings=stage_timings,
    )


class GenerateTimeout(RuntimeError):
    """A run's ``generate`` command was killed by OUR clock, not by its own defect.

    Kept distinct from a generic failure on purpose (plan Chapter 6, D4). A tool
    that is merely *slow* must be reported as slow, with how far it got, because
    zero-filling our budget as the vendor's score is both wrong and self-serving.
    """


#: Per-pair generate budget, and a floor so a small pool still covers process
#: startup (Node/.NET/WASM cold start dwarfs per-document cost on tiny pools).
GENERATE_S_PER_PAIR = 8.0
GENERATE_TIMEOUT_FLOOR_S = 300.0


@lru_cache(maxsize=None)
def _manifest_pair_count(manifest: str) -> int:
    """Rows in a corpus manifest, i.e. how many pairs a pool asks a tool to produce.

    Best-effort: an unreadable manifest yields 0 so the floor applies, because a
    missing count must never shrink a budget below the floor.
    """
    path = Path(manifest)
    if not path.is_file():
        return 0
    try:
        with path.open(newline="", encoding="utf-8") as fh:
            return max(0, sum(1 for _ in csv.reader(fh)) - 1)  # minus header
    except (OSError, csv.Error):
        return 0


def _generate_timeout_s(pairs: int) -> float:
    """Budget for generating ``pairs`` documents.

    The previous budget was a hard-coded 1800 s chosen when a run meant 207
    pairs. The corpus later grew to 803 pairs against that unchanged clock, and
    docxodus was killed at exactly 1800 s having produced 622 of ~763 documents
    — recorded as ``1 run(s) failed``, which reads as the tool crashing.
    """
    return max(GENERATE_TIMEOUT_FLOOR_S, GENERATE_S_PER_PAIR * max(0, pairs))


def _run_generate(cmds: list[str], run_dir: Path, timeout_s: float | None = None) -> None:
    """Execute a run's ``generate`` command(s) with ``$RUN_DIR`` set; they write ``$RUN_DIR/docx``.

    One command per corpus pool (see ``config.expand_generate_commands``). Every
    generator *overwrites* ``$RUN_DIR/generate_timings.json`` and
    ``generate_failures.json``, so across several invocations only the last pool's
    artifacts would survive — ITT would silently under-count the per-doc failures
    it exists to count. Collect and merge them here instead of changing four
    generators.
    """
    (run_dir / "docx").mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "RUN_DIR": str(run_dir.resolve())}
    single = len(cmds) <= 1
    merged_timings: dict[str, object] = {}
    merged_failures: list[object] = []
    for cmd in cmds:
        console.print(f"generate: {cmd}")
        budget = timeout_s if timeout_s is not None else _generate_timeout_s(0)
        try:
            subprocess.run(cmd, shell=True, cwd=str(Path.cwd()), env=env, check=True, timeout=budget)
        except subprocess.TimeoutExpired as exc:
            # Report what the tool ACHIEVED, not just that we stopped it — the
            # difference between "slow" and "broken" is the whole point (D4).
            produced = len(list((run_dir / "docx").glob("*.docx")))
            raise GenerateTimeout(
                f"generate timed out after {budget}s having produced {produced} document(s): {cmd}. "
                f"This is our budget, not necessarily the tool's defect — report it as a timeout "
                f"with throughput, never as the vendor's failure.",
            ) from exc
        if single:  # byte-identical to the pre-expansion behaviour
            continue
        for fname, sink in (
            ("generate_timings.json", merged_timings),
            ("generate_failures.json", merged_failures),
        ):
            artifact = run_dir / fname
            if not artifact.is_file():
                continue
            try:
                payload = json.loads(artifact.read_text())
            except (json.JSONDecodeError, OSError):
                payload = None
            # Consume it so the next invocation's write cannot be double-counted
            # (and a generator that writes nothing cannot resurrect stale data).
            artifact.unlink(missing_ok=True)
            if isinstance(payload, dict) and isinstance(sink, dict):
                sink.update(payload)
            elif isinstance(payload, list) and isinstance(sink, list):
                sink.extend(payload)
    if not single:
        (run_dir / "generate_timings.json").write_text(json.dumps(merged_timings))
        (run_dir / "generate_failures.json").write_text(json.dumps(merged_failures, indent=2))


def _collect_timings(
    rc: RunConfig, run_dir: Path, report: RenderReport, per_doc: PerDocScores,
) -> dict[str, dict[str, float]]:
    """Assemble per-doc step durations (seconds) from all pipeline stages.

    Steps tracked: ``generate_s`` (from the generator's ``generate_timings.json``),
    ``render_s`` (soffice per-doc), ``raster_s`` and ``score_s`` (pipeline per-doc).
    All measured with ``perf_counter_ns`` / ``process.hrtime.bigint`` and stored as
    float seconds for readability.
    """
    timings: dict[str, dict[str, float]] = {}

    # Generate timings (generator writes $RUN_DIR/generate_timings.json as
    # { "<output_stem>": <nanoseconds> }).
    gen_timings_path = run_dir / "generate_timings.json"
    if gen_timings_path.is_file():
        try:
            gen_timings = json.loads(gen_timings_path.read_text())
            for stem, ns in gen_timings.items():
                key = pipeline.redline_key(stem, rc.name)
                timings.setdefault(key, {})["generate_s"] = float(ns) / 1e9
        except (json.JSONDecodeError, OSError):
            pass

    # Render timings (per-doc duration_ns from RenderReport.results).
    for r in report.results:
        if r.duration_ns is not None:
            key = pipeline.redline_key(r.source.stem, rc.name)
            timings.setdefault(key, {})["render_s"] = r.duration_ns / 1e9

    # Raster + score timings (per-doc from ScoreResult, populated by score_pdf_pair).
    for key, result in per_doc.items():
        entry = timings.setdefault(key, {})
        raster_ns = result.get("raster_ns")
        if raster_ns is not None:
            entry["raster_s"] = float(raster_ns) / 1e9
        score_ns = result.get("score_ns")
        if score_ns is not None:
            entry["score_s"] = float(score_ns) / 1e9

    return timings


def _corpus_revision(cfg: BenchConfig) -> str | None:
    """Short content hash of the committed oracle manifest — stamps every Results
    line with the exact corpus vintage it was scored against, so re-baselining
    events (dual-variant preference, added randomized pairs) are visible in the
    data instead of silently mixing vintages."""
    import hashlib

    from neurotic_docx_bench import oracle_manifest

    path = oracle_manifest.default_manifest_path(cfg.source_of_truth)
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def _registry_entry(rc: RunConfig):
    """The registry entry for a run, or None when there is no registry file."""
    from neurotic_docx_bench.ledger.registry import DEFAULT_REGISTRY_PATH, load_registry

    if not DEFAULT_REGISTRY_PATH.is_file():
        return None
    return load_registry(DEFAULT_REGISTRY_PATH).resolve_bench(
        vendor=rc.vendor or rc.name, run_name=rc.name, render=rc.render
    )


def _registry_tool_id(rc: RunConfig) -> str | None:
    entry = _registry_entry(rc)
    return entry.id if entry else None


def _registry_configuration(rc: RunConfig) -> str | None:
    entry = _registry_entry(rc)
    return entry.configuration if entry else None


def _docset_for(
    cfg: BenchConfig,
    benchmark: BenchmarkName,
    holdout_mode: str | None,
    *,
    gate_set: bool = False,
) -> docset_mod.DocSet | None:
    """The benchmark's fixed document set for this run's holdout regime, or None when
    the oracle directory is not configured (the line is then emitted without a docset).
    With ``gate_set`` it is the benchmark's gate subset (its own docset id)."""
    dirs = docset_mod.oracle_dirs_for(cfg, benchmark)
    if not any(docset_mod.present(d) for d in dirs):
        return None
    holdout: set[str] = set()
    if cfg.holdout_list and Path(cfg.holdout_list).is_file():
        holdout = pipeline.load_holdout(cfg.holdout_list)
    full = docset_mod.benchmark_docset(
        benchmark, dirs, holdout=holdout, holdout_mode=holdout_mode
    )
    if not gate_set:
        return full
    strata = docset_mod.benchmark_strata(dirs, docset_mod.KEY_KIND[benchmark], full.keys)
    return docset_mod.gate_docset(full, strata)


def _gate_keys_for_run(
    cfg: BenchConfig, rc: RunConfig, holdout_mode: str | None
) -> set[str]:
    """The union of the gate subsets of every source-keyed benchmark this run can
    emit, so the renderer only sees the gate documents. Roundtrip is left out: its
    documents come from the fixed roundtrip corpus, not from the run's source, and
    the family is detailed-only, so it has no gate."""
    benchmarks: list[str] = ["script_redlines", "accepted_changes"]
    if cfg.visual_oracles:
        benchmarks.extend(name for name, _ in visual_benchmarks_for_run(rc, cfg.visual_oracles))
    keys: set[str] = set()
    for b in benchmarks:
        d = _docset_for(cfg, cast("BenchmarkName", b), holdout_mode, gate_set=True)
        if d is not None:
            keys |= set(d.keys)
    return keys


def _emit_and_gate_benchmark(
    *,
    benchmark: BenchmarkName,
    rc: RunConfig,
    cfg: BenchConfig,
    tool_version: str | None,
    scores: dict[str, float],
    per_doc: dict[str, dict[str, float | int | bool | list[dict[str, object]] | dict[str, object]]] | None,
    failures: list[FailureRecord],
    timings: dict[str, dict[str, float]],
    speed_key: str,
    jsonl_path: Path,
    snapshots_dir: Path,
    cfg_hash: str,
    id_run: uuid.UUID,
    timestamp: datetime,
    emit: bool,
    only_on_change: bool,
    do_gate: bool,
    n_oracle_unmatched: int | None = None,
    holdout_mode: str | None = None,
    gate_set: bool = False,
) -> int:
    """Emit one schema-v4 ``Results`` JSONL line for ``(vendor, benchmark)`` and gate it
    vs the benchmark's snapshot. With ``gate_set`` the line is restricted to, and
    stamped with, the benchmark's gate subset.

    Returns the gate's exit contribution (1 on FAIL, 0 otherwise). Each benchmark
    (``script_redlines``, ``accepted_changes``, ``roundtrip``, …) is its own
    self-contained ``Results`` line keyed by ``vendor``/``benchmark``.
    """
    # A run with zero scores but recorded failures is a total wipeout — it must land
    # a line (ITT stats at 0), not vanish. Zero scores AND zero failures = nothing ran.
    if not scores and not failures:
        return 0
    # A --no-emit run opts out of recording; do not gate against the snapshot
    # on data the user chose not to write (gating is a property of the emitted
    # line, so it only runs alongside emission).
    if not emit:
        return 0
    vendor = rc.vendor or rc.name
    speed_samples_ms = stages.speed_samples_from_timings(timings, speed_key)
    docset = _docset_for(cfg, benchmark, holdout_mode, gate_set=gate_set)
    failures = list(failures)
    if docset is not None and gate_set:
        full = _docset_for(cfg, benchmark, holdout_mode)
        console.print(
            f"{benchmark}: gate set: {docset.n} of {full.n if full else 0} documents "
            f"(docset {docset.id}, gate of {docset.gate_of})"
        )
    if docset is not None:
        restricted = docset_mod.restrict_to_docset(docset.keys, scores, per_doc, failures)
        if restricted.dropped_scores or restricted.dropped_failures:
            console.print(
                f"[yellow]{benchmark}: {len(restricted.dropped_scores)} scored and "
                f"{len(restricted.dropped_failures)} failed document(s) are outside the "
                f"document set {docset.id}; kept out of the ITT pool[/yellow]"
            )
        scores = restricted.scores
        per_doc = cast("PerDocScores | None", restricted.per_doc)
        failures = cast("list[FailureRecord]", restricted.failures)
    line = jsonl_emit.build_results_line(
        id_run=id_run,
        vendor=vendor,
        benchmark=benchmark,
        scores=scores,
        per_doc=cast("dict[str, dict[str, object]] | None", per_doc),
        speed_samples_ms=speed_samples_ms,
        environment_config=environment_config_for_run(cfg, rc.name),
        timestamp=timestamp,
        tool_version=tool_version,
        config_hash=cfg_hash,
        failures=failures,
        timings=timings,
        n_oracle_unmatched=n_oracle_unmatched,
        scorer=pipeline.scorer_for_benchmark(benchmark),
        corpus_revision=_corpus_revision(cfg),
        holdout_mode=holdout_mode,
        docset_id=docset.id if docset is not None else None,
        tool_id=_registry_tool_id(rc),
        configuration=_registry_configuration(rc),
        renderer_id=hardware.renderer_id(rc),
        hardware=hardware.hardware_info(),
    )
    appended = (
        jsonl_emit.append_if_changed(jsonl_path, line)
        if only_on_change
        else jsonl_emit.append_line(jsonl_path, line)
    )
    console.print(
        f'jsonl[{benchmark}]: {"appended" if appended else "no change, skipped"} → {jsonl_path}',
    )
    if do_gate:
        if holdout_mode == "only":
            # Holdout-only lines are diagnostics on the sealed subset — never
            # regressions. Snapshots are keyed (vendor, benchmark) and hold the
            # full-corpus baseline, so gating a 20-doc holdout line against one
            # compares disjoint universes and manufactures spurious FAILs.
            console.print(
                f"gate[{benchmark}]: holdout-only line is a diagnostic — never gated",
            )
            return 0
        baseline = snapshot_emit.load_snapshot_for_benchmark(snapshots_dir, vendor, benchmark)
        result = run_gate(
            scores, baseline,
            eps=noise_floor.eps_from_file(jsonl_path.parent / "noise_floor.json"),
        )
        colour = {"pass": "green", "warn": "yellow", "fail": "red"}[result.status]
        console.print(
            f"gate[{benchmark}]: [{colour}]{result.status.upper()}[/{colour}] — {result.reason}",
        )
        if result.regressed_docs:
            console.print("  regressed: " + ", ".join(result.regressed_docs))
        return result.exit_code
    return 0


def _execute_run(
    rc: RunConfig,
    cfg: BenchConfig,
    run_dir: Path,
    *,
    use_dpi: int,
    limit: int | None,
    emit: bool,
    only_on_change: bool,
    do_gate: bool,
    no_update: bool,
    jsonl_path: Path,
    snapshots_dir: Path,
    cfg_hash: str,
    id_run: uuid.UUID,
    timestamp: datetime,
    accept_compare: bool = False,
    accepted_oracle_pdf: Path | None = None,
    roundtrip: bool = False,
    roundtrip_oracle_pdf: Path | None = None,
    stage_cb: Callable[[str, int | None], None] | None = None,
    holdout_keys: set[str] | None = None,
    holdout_mode: str | None = None,
    gate_set: bool = False,
    timings_sink: dict[str, dict[str, dict[str, float]]] | None = None,
    sample_seed: int | None = None,
) -> int:
    """Run one tool: (update/resolve version) → generate/locate source → render → score →
    emit → gate. Returns this run's exit contribution (1 on gate FAIL).
    ``gate_set`` renders and scores only the gate subset of each benchmark's set.
    ``timings_sink`` (``bench profile``) receives each benchmark's per-document stage
    timings; ``sample_seed`` turns ``limit`` into a seeded sample instead of the head.

    ``holdout_keys``/``holdout_mode`` (from the config's ``holdout_list``): mode
    "excluded" drops the sealed keys from the primary score, "only" scores just
    them. The same filter is threaded through every pair-keyed benchmark
    (script_redlines, accepted_changes, visual_redlines,
    visual_accepted_changes) and their failure records, so each emitted line's
    scoring universe matches its ``holdout_mode`` stamp. Benchmarks keyed by
    plain doc stems (roundtrip, visual_rendering) cannot be filtered by pair
    key and are stamped ``holdout_mode=None``.
    """
    run_dir.mkdir(parents=True, exist_ok=True)
    # The two mutually-exclusive filter arguments, derived once from the mode.
    holdout_exclude = holdout_keys if holdout_mode == "excluded" else None
    holdout_only = holdout_keys if holdout_mode == "only" else None

    def _stage(name: str, total: int | None = None) -> None:
        """Notify the outer progress display that stage ``name`` started.

        ``total`` is set once (on the first stage) so the per-run bar is determinate.
        No-op when no progress display is attached (tests, CI, piped output).
        """
        if stage_cb is not None:
            stage_cb(name, total)

    tool_version = tool_updater.resolve_tool_version(
        dist=rc.dist, package=rc.package, python_package=rc.python_package, cwd=Path.cwd(), no_update=no_update,
    )
    if tool_version:
        console.print(f"tool_version: {tool_version}")

    # Locate/produce the candidate source folder.
    if rc.generate:
        _stage("generate")
        # Budget the LARGEST pool this run covers, applied to each invocation.
        # Erring generous is deliberate: an over-tight clock misreports a slow
        # tool as a broken one, which is the failure mode D4 exists to prevent.
        pools = corpora_for_run(cfg, rc)
        largest = max((_manifest_pair_count(c.manifest) for c in pools), default=0)
        _run_generate(
            expand_generate_commands(cfg, rc), run_dir, timeout_s=_generate_timeout_s(largest),
        )
        source: Path | None = run_dir / "docx"
        pattern = "*.docx"
    elif rc.render in ("soffice", "playwright"):
        source, pattern = rc.docx, "*.docx"
    else:  # passthrough
        source, pattern = rc.modified, "*.pdf"
    if source is None or not Path(source).is_dir():
        raise RuntimeError(f"source not found: {source}")

    # Progress: count this run's stages so the per-run bar is determinate.
    _n_stages = 2  # setup + render/score (always run)
    if rc.generate:
        _n_stages += 1
    if pattern == "*.docx":
        _n_stages += 1  # functional lens (needs candidate DOCX)
    if accept_compare and accepted_oracle_pdf is not None and pattern == "*.docx":
        _n_stages += 1
    if roundtrip and roundtrip_oracle_pdf is not None:
        _n_stages += 1
    _n_visual = len(visual_benchmarks_for_run(rc, cfg.visual_oracles)) if cfg.visual_oracles else 0
    _n_stages += _n_visual
    if emit:
        _n_stages += 1
    _stage("setup", _n_stages)

    roundtrip_outcome: BenchmarkOutcome | None = None
    accept_outcome: BenchmarkOutcome | None = None
    visual_outcomes: list[BenchmarkOutcome] = []
    src_dir, is_temp = _limited_source(
        Path(source),
        pattern,
        limit,
        keys=_gate_keys_for_run(cfg, rc, holdout_mode) if gate_set else None,
        tool=rc.name,
        seed=sample_seed,
    )
    try:
        _stage("render + score")
        run_renderer_id = hardware.renderer_id(rc)
        cache = content_cache.active()
        report = _cached_renderer(_renderer(rc.render, rc.harness), run_renderer_id).to_pdfs(
            src_dir, run_dir, jobs=rc.jobs, timeout=rc.timeout,
        )
        if report.fail_count:
            console.print(f"[yellow]{report.fail_count} render failures[/yellow]")
        restored = sum(1 for r in report.results if r.cached)
        if restored:
            console.print(f"content cache: {restored} render(s) restored")
        per_doc = pipeline.score_folders_full(
            [cfg.source_of_truth, *cfg.extra_oracle_dirs],
            report.pdf_dir, run_dir / "score", dpi=use_dpi, jobs=rc.jobs, candidate_tool=rc.name,
            base_map=_base_pdf_map(cfg), null_cache_path=jsonl_path.parent / "null_baseline.json",
            exclude_keys=holdout_exclude,
            only_keys=holdout_only,
            cache=cache, renderer_id=run_renderer_id,
        )
        hits = sum(1 for v in per_doc.values() if v.get("cached"))
        if hits:
            console.print(f"content cache: {hits}/{len(per_doc)} score(s) restored")
        gallery_path = gallery_emit.write_gallery(
            run_dir,
            {k: _get_overall_score(v) for k, v in per_doc.items()},
            title=f"{rc.name} — script_redlines vs Word oracle",
            page_metrics=pipeline.page_metrics_summary(per_doc),
        )
        console.print(f"visual report → {gallery_path}")
        functional_failures: list[FailureRecord] = []
        if pattern == "*.docx":
            _stage("functional lens")
            functional_failures = _functional_stage(rc, run_dir, src_dir, per_doc, cfg)
        if accept_compare and accepted_oracle_pdf is not None:
            if pattern == "*.docx":
                _stage("accept-compare")
                accept_outcome = _accept_compare_stage(
                    rc, run_dir, src_dir, per_doc, accepted_oracle_pdf, use_dpi,
                    exclude_keys=holdout_exclude, only_keys=holdout_only, backend=cfg.renderer,
                )
            else:
                console.print("[yellow]accept-compare skipped (no DOCX source for this run)[/yellow]")
        if roundtrip and roundtrip_oracle_pdf is not None:
            _stage("roundtrip")
            roundtrip_outcome = _roundtrip_stage(
                rc, run_dir, roundtrip_oracle_pdf, use_dpi, limit, sample_seed=sample_seed,
                backend=cfg.renderer,
            )
        # Visual benchmarks: re-score the SAME rendered candidate PDFs (already
        # produced by the renderer above) against each visual_* oracle declared on
        # the run. visual_rendering uses the plain-stem matcher (base PDFs); the
        # redlines/accepted variants use the redline-key matcher. Each emits its
        # own JSONL line. This is what makes rc.benchmarks decide the visual_* lines.
        # The three visual_* benchmarks share ONE render pass (the ``report``
        # above), so they share its render-speed distribution: build the per-doc
        # ``render_s`` timings once and attach to each outcome.
        vis_render_timings = stages.render_timings_from_report(report, rc.name)
        # visual_* shares the same render pass — attach the same render failures so
        # JSONL does not silently drop them (previous code always set failures=[]).
        vis_render_failures: list[FailureRecord] = [
            {
                "doc": pipeline.redline_key(r.source.stem, rc.name),
                "stage": "render",
                "error": r.error or "render failed",
            }
            for r in report.results
            if not r.ok
        ]
        for vis_name, vis_oracle in visual_benchmarks_for_run(rc, cfg.visual_oracles):
            if not Path(vis_oracle).is_dir():
                console.print(f"[yellow]{vis_name}: oracle {vis_oracle} missing, skipping[/yellow]")
                continue
            _stage(f"visual: {vis_name}")
            # visual_redlines / visual_accepted_changes are keyed by pair key,
            # so the sealed-holdout filter applies to them exactly as it does
            # to script_redlines (lenient key matching: their oracle corpora
            # cover only a subset of the holdout sampling universe).
            # visual_rendering is keyed by plain doc stems — unfilterable by
            # pair key; its line is stamped holdout_mode=None at emission.
            if vis_name == "visual_rendering":
                vis_per_doc = pipeline.score_folders_base(
                    Path(vis_oracle), report.pdf_dir, run_dir / f"score_{vis_name}",
                    dpi=use_dpi, jobs=rc.jobs, cache=cache, renderer_id=run_renderer_id, candidate_tool=rc.name,
                )
            elif vis_name == "visual_accepted_changes":
                vis_per_doc = pipeline.score_folders_accepted(
                    Path(vis_oracle), report.pdf_dir, run_dir / f"score_{vis_name}",
                    dpi=use_dpi, jobs=rc.jobs,
                    exclude_keys=holdout_exclude, only_keys=holdout_only,
                    cache=cache, renderer_id=run_renderer_id,
                )
            else:
                vis_per_doc = pipeline.score_folders_full(
                    Path(vis_oracle), report.pdf_dir, run_dir / f"score_{vis_name}",
                    dpi=use_dpi, jobs=rc.jobs, candidate_tool=rc.name,
                    exclude_keys=holdout_exclude, only_keys=holdout_only,
                    strict_filter_keys=False, cache=cache, renderer_id=run_renderer_id,
                )
            # visual_* stay on the RAW score: candidate and oracle come from DIFFERENT
            # engines, so repagination (page-count mismatch) is endemic and pagefair
            # would measure pagination agreement instead of render quality.
            vis_scores = {k: pipeline.raw_overall_from_result(v) for k, v in vis_per_doc.items()}
            if vis_scores:
                _print_benchmark_block(
                    vis_scores, vendor=rc.vendor or rc.name, benchmark=vis_name,
                )
            # Pair-keyed visual lines share the scores' holdout universe for
            # their failures too; visual_rendering (plain-stem keys, stamped
            # holdout_mode=None) keeps the full failure list.
            vis_failures = (
                list(vis_render_failures)
                if vis_name == "visual_rendering"
                else pipeline.filter_failure_records(
                    vis_render_failures,
                    exclude_keys=holdout_exclude, only_keys=holdout_only,
                )
            )
            if vis_failures:
                console.print(
                    f"[yellow]{len(vis_failures)} render failure(s) "
                    f"recorded on {vis_name}[/yellow]"
                )
            visual_outcomes.append(BenchmarkOutcome(
                benchmark=vis_name, scores=vis_scores,
                per_doc=cast("dict[str, dict[str, object]] | None", vis_per_doc),
                failures=vis_failures, speed_samples_ms=[],
                timings=vis_render_timings,
            ))
    finally:
        if is_temp:
            shutil.rmtree(src_dir, ignore_errors=True)

    scores = {k: _get_overall_score(v) for k, v in per_doc.items()}
    _warn_mismatches(per_doc)
    _print_benchmark_block(
        scores, vendor=rc.vendor or rc.name, benchmark="script_redlines",
    )

    # Record which docs did NOT work: generate failures (a generator writes
    # $RUN_DIR/generate_failures.json) + render failures (from the RenderReport).
    # Failure doc keys are normalized through redline_key so they live in the SAME
    # key space as the (lowercased) score keys — otherwise ITT dedup and the
    # silent-drop diagnostic silently miscount (generators emit raw-case
    # `<base>_<next>`; some stems are mixed-case).
    failures: list[FailureRecord] = []
    gen_fail = run_dir / "generate_failures.json"
    if gen_fail.is_file():
        try:
            failures.extend(
                {**f, "doc": pipeline.redline_key(str(f.get("doc", "")), rc.name)}
                for f in json.loads(gen_fail.read_text())
                if isinstance(f, dict)
            )
        except (json.JSONDecodeError, OSError):
            pass
    failures.extend(
        {"doc": pipeline.redline_key(r.source.stem, rc.name), "stage": "render", "error": r.error or "render failed"}
        for r in report.results
        if not r.ok
    )
    # Functional-lens machinery crashes are recorded for visibility; the docs keep
    # their pixel scores (ITT only zeroes docs with NO score).
    failures.extend(functional_failures)
    # The failures on a line must share the scores' holdout universe: scoring is
    # key-filtered above but generate/render failures come from the FULL corpus,
    # and compute_aggregate_itt zero-fills every failed doc — unfiltered, sealed
    # docs' failures would enter the headline ITT (and a holdout-only line's ITT
    # would absorb non-holdout failures).
    failures = pipeline.filter_failure_records(
        failures, exclude_keys=holdout_exclude, only_keys=holdout_only,
    )
    if failures:
        console.print(f"[yellow]{len(failures)} doc(s) recorded as failed in the JSONL[/yellow]")

    # Silent-drop diagnostic: oracle docs with neither a score nor a failure record.
    # Only meaningful on a full run — a --limit run leaves most of the oracle unmatched
    # by design, so the count would be noise there.
    n_oracle_unmatched: int | None = None
    if limit is None:
        try:
            oracle_only, _ = pipeline.coverage(
                [cfg.source_of_truth, *cfg.extra_oracle_dirs],
                report.pdf_dir, candidate_tool=rc.name,
            )
            # Same universe as the scores/failures: an excluded run must not
            # count sealed docs as silently dropped, and a holdout-only run
            # only cares about the sealed keys.
            if holdout_exclude is not None:
                oracle_only -= holdout_exclude
            elif holdout_only is not None:
                oracle_only &= holdout_only
            failed_docs = {str(f.get("doc", "")) for f in failures}
            n_oracle_unmatched = len(oracle_only - failed_docs)
        except (OSError, ValueError):
            n_oracle_unmatched = None

    # Optional WV-1 lens: merge per-doc outcomes from a local `bench word-validate
    # --json` record so the lens-disagreement metric sees all three lenses.
    # Keyed by RUN NAME first (record stems embed the tool token, so a shared
    # vendor file can only ever match the one run whose name equals that token);
    # the vendor file stays as a fallback. Record stems are candidate filenames —
    # normalized through redline_key into the score key space.
    wv1_path = jsonl_path.parent / "wv1" / f"{rc.name}.json"
    if not wv1_path.is_file() and rc.vendor and rc.vendor != rc.name:
        wv1_path = jsonl_path.parent / "wv1" / f"{rc.vendor}.json"
    wv1_outcomes = lens_health.load_wv1_outcomes(wv1_path)
    if wv1_outcomes:
        n_merged = 0
        for stem, outcome in wv1_outcomes.items():
            key = pipeline.redline_key(stem, rc.name)
            if key in per_doc:
                per_doc[key]["wv1_outcome"] = outcome
                n_merged += 1
        if n_merged:
            recorded_at = ""
            try:
                raw = json.loads(wv1_path.read_text())
                if isinstance(raw.get("generated_at"), str):
                    recorded_at = f" (recorded {raw['generated_at'][:19]})"
            except (json.JSONDecodeError, OSError):
                pass
            console.print(
                f"WV-1 lens: merged {n_merged} outcome(s) from {wv1_path.name}{recorded_at}"
                " — a local record; re-run word-validate --json after regenerating"
                " candidates"
            )
        else:
            # A configured lens silently discarded is a trap — say so.
            console.print(
                f"[yellow]WV-1 lens: {wv1_path.name} loaded "
                f"{len(wv1_outcomes)} outcome(s) but 0 matched this run's doc keys "
                f"(recorded for a different tool name?)[/yellow]"
            )

    timings = _collect_timings(rc, run_dir, report, per_doc)
    if timings_sink is not None:
        # ``bench profile``: hand every benchmark's per-document stage seconds back to
        # the driver, whether or not the benchmark is emitted.
        if scores or failures:
            timings_sink["script_redlines"] = timings
        if accept_outcome is not None:
            timings_sink[accept_outcome.benchmark] = accept_outcome.timings
        if roundtrip_outcome is not None:
            timings_sink[roundtrip_outcome.benchmark] = roundtrip_outcome.timings
        for vis_outcome in visual_outcomes:
            timings_sink[vis_outcome.benchmark] = vis_outcome.timings

    # Schema v4: emit one self-contained Results line per benchmark. The primary
    # redline score is "script_redlines"; accept-compare and roundtrip are their
    # own benchmark lines when those flags are enabled. A total wipeout (no scores
    # but recorded failures) still emits, so intent-to-treat stats show the tool at
    # 0 instead of the run vanishing from the record.
    worst = 0
    if emit and (scores or failures):
        _stage("emit + gate")
        worst = max(worst, _emit_and_gate_benchmark(
            benchmark="script_redlines", rc=rc, cfg=cfg, tool_version=tool_version, scores=scores,
            per_doc=per_doc, failures=failures, timings=timings, speed_key="generate_s",
            jsonl_path=jsonl_path, snapshots_dir=snapshots_dir,
            cfg_hash=cfg_hash, id_run=id_run, timestamp=timestamp,
            emit=emit, only_on_change=only_on_change, do_gate=do_gate,
            n_oracle_unmatched=n_oracle_unmatched, holdout_mode=holdout_mode,
            gate_set=gate_set,
        ))

    if accept_outcome is not None:
        worst = max(worst, _emit_and_gate_benchmark(
            benchmark=accept_outcome.benchmark, rc=rc, cfg=cfg, tool_version=tool_version,
            scores=accept_outcome.scores,
            per_doc=accept_outcome.per_doc,
            failures=accept_outcome.failures,
            timings=accept_outcome.timings, speed_key="render_s",
            jsonl_path=jsonl_path, snapshots_dir=snapshots_dir,
            cfg_hash=cfg_hash, id_run=id_run, timestamp=timestamp,
            emit=emit, only_on_change=only_on_change, do_gate=do_gate,
            holdout_mode=holdout_mode, gate_set=gate_set,
        ))

    if roundtrip_outcome is not None:
        worst = max(worst, _emit_and_gate_benchmark(
            benchmark=roundtrip_outcome.benchmark, rc=rc, cfg=cfg, tool_version=tool_version,
            scores=roundtrip_outcome.scores,
            per_doc=roundtrip_outcome.per_doc,
            failures=roundtrip_outcome.failures,
            timings=roundtrip_outcome.timings, speed_key="render_s",
            jsonl_path=jsonl_path, snapshots_dir=snapshots_dir,
            cfg_hash=cfg_hash, id_run=id_run, timestamp=timestamp,
            emit=emit, only_on_change=only_on_change, do_gate=do_gate,
            # roundtrip is keyed by plain roundtrip doc stems, not pair keys —
            # the pair-key seal cannot filter it, so stamping the run's mode
            # would be false provenance (and "only" would wrongly drop the line
            # from every headline table). None = truthfully unfiltered.
            # The gate set does not reach roundtrip either (see _gate_keys_for_run),
            # so the line keeps its full docset.
            holdout_mode=None, gate_set=False,
        ))

    for vis_outcome in visual_outcomes:
        # Emit when we have scores *or* failures so a total wipeout still lands
        # a JSONL line documenting why n_docs is 0 (e.g. 176 viewer ArgumentNulls).
        if vis_outcome.scores or vis_outcome.failures:
            worst = max(worst, _emit_and_gate_benchmark(
                benchmark=vis_outcome.benchmark, rc=rc, cfg=cfg, tool_version=tool_version,
                scores=vis_outcome.scores,
                per_doc=vis_outcome.per_doc,
                failures=vis_outcome.failures,
                timings=vis_outcome.timings, speed_key="render_s",
                jsonl_path=jsonl_path, snapshots_dir=snapshots_dir,
                cfg_hash=cfg_hash, id_run=id_run, timestamp=timestamp,
                emit=emit, only_on_change=only_on_change, do_gate=do_gate,
                # visual_rendering is keyed by plain doc stems — unfilterable
                # by pair key, so its stamp is None (see roundtrip above). The
                # pair-keyed visual_* lines were filtered and stamp truthfully.
                holdout_mode=(
                    None if vis_outcome.benchmark == "visual_rendering" else holdout_mode
                ),
                gate_set=gate_set,
            ))

    # A run succeeds if ANY of its benchmarks produced scores — not just the
    # primary script_redlines score. A visual-only run (e.g. folio-playwright-*)
    # has an empty `scores` (its candidate DOCX aren't redlines) but still emits
    # valid visual_* lines; treating it as failed would discard that work.
    any_scores = bool(scores) or any(o.scores for o in visual_outcomes) \
        or (accept_outcome is not None and accept_outcome.scores) \
        or (roundtrip_outcome is not None and roundtrip_outcome.scores)
    if not any_scores:
        console.print(f"[red]run {rc.name!r}: no documents scored — treating as failed[/red]")
        return 1
    return worst


def _wait_for_url(url: str, timeout_s: float = 30.0, interval_s: float = 0.5) -> bool:
    """Poll ``url`` until it responds with HTTP 200, or until ``timeout_s`` elapses.
    Returns True if the server became reachable, False on timeout.
    """
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=2) as resp:  # noqa: S310 — localhost dev server
                if resp.status == 200:
                    return True
        except (URLError, OSError, TimeoutError):
            pass
        time.sleep(interval_s)
    return False


def _start_harness_server(rc: RunConfig) -> subprocess.Popen[bytes] | None:
    """Start the harness dev server for a playwright run (Phase D).

    ``harness.server`` is a shell command; ``harness.url`` is the URL to poll.
    Returns the Popen handle if a server was started, or None if the run has no
    ``harness.server`` (the user is expected to have started it manually, e.g. via
    ``bench serve``).
    """
    if not rc.harness:
        return None
    server_cmd = rc.harness.get("server")
    url = rc.harness.get("url")
    if not server_cmd or not url:
        return None
    console.print(f"[dim]starting harness server for {rc.name}: {server_cmd}[/dim]")
    proc = subprocess.Popen(
        server_cmd,
        shell=True,
        cwd=str(Path.cwd()),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    timeout_s = float(rc.harness.get("server_timeout_s", 30))
    if not _wait_for_url(url, timeout_s=timeout_s):
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        raise RuntimeError(
            f"harness server for {rc.name} did not become ready at {url} within {timeout_s:.0f}s",
        )
    console.print(f"[green]harness server ready[/green] → {url}")
    return proc


def _stop_harness_server(proc: subprocess.Popen[bytes] | None) -> None:
    if proc is None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
    console.print("[dim]harness server stopped[/dim]")


def _canary_gate(
    cfg: BenchConfig, names: list[str] | None, *, enabled: bool, dpi: int,
) -> None:
    """Renderer fingerprint check (PR5): abort before scoring when the LO/font
    environment drifted. Runs only when a selected run uses the soffice renderer;
    a missing baseline for this LO version warns and proceeds (CI runs another LO)."""
    if not enabled:
        return
    selected = [r for r in cfg.runs if names is None or r.name in names]
    if not any(r.render == "soffice" for r in selected):
        return
    from neurotic_docx_bench import canary as canary_mod

    spec_path = canary_mod.DEFAULT_SPEC_PATH
    with tempfile.TemporaryDirectory(prefix="bench-canary.") as work:
        outcome = canary_mod.check(spec_path, Path(work), dpi=dpi)
    if outcome.status == "ok":
        console.print(f"renderer canary OK — {outcome.detail}")
        return
    if outcome.status == "no-baseline":
        console.print(f"[yellow]renderer canary skipped: {outcome.detail}[/yellow]")
        return
    if outcome.status == "invalid-spec":
        console.print(f"[red]RENDERER CANARY SPEC INVALID — refusing to score:[/red] {outcome.detail}")
        raise typer.Exit(2)
    console.print(f"[red]RENDERER DRIFT — refusing to score:[/red] {outcome.detail}")
    console.print(
        "Every score produced in this environment would be incomparable with the "
        "committed results. If the change is intentional (LO upgrade, font change), "
        "re-baseline with `bench canary --write`; use --no-canary to bypass.",
    )
    raise typer.Exit(2)


def _oracle_manifest_gate(cfg: BenchConfig, *, enabled: bool) -> None:
    """Refuse to run against a drifted oracle (PR4). A missing manifest warns but
    proceeds — synthetic test corpora and configs that have not adopted a manifest
    must not hard-fail. ``--no-oracle-check`` disables entirely."""
    if not enabled:
        return
    from neurotic_docx_bench import oracle_manifest

    manifest_path = oracle_manifest.default_manifest_path(cfg.source_of_truth)
    if not manifest_path.is_file():
        console.print(
            f"[yellow]no oracle manifest at {manifest_path} — oracle integrity unchecked "
            f"(create one: bench oracle-manifest --write)[/yellow]",
        )
        return
    corpus_root = cfg.source_of_truth.parent
    dirs = oracle_manifest.oracle_dirs_from_config(cfg)
    drift = oracle_manifest.verify_manifest(manifest_path, corpus_root, dirs)
    if drift.clean:
        console.print(f"oracle manifest OK ({manifest_path})")
        return
    console.print(f"[red]ORACLE DRIFT — refusing to score:[/red] {drift.summary()}")
    console.print(
        "If the change is intentional (oracle regenerated on purpose), re-baseline with "
        "`bench oracle-manifest --write` and commit the manifest; otherwise restore the "
        "oracle files. Use --no-oracle-check to bypass (scores would be incomparable).",
    )
    raise typer.Exit(2)


def _drive_runs(
    *,
    config: Path,
    names: list[str] | None,
    limit: int | None,
    dpi: int | None,
    results_dir: Path,
    runs_dir: Path,
    clean_runs: bool,
    emit: bool,
    only_on_change: bool,
    do_gate: bool,
    no_update: bool,
    generate: bool,
    accept_compare: bool,
    accepted_oracle_cache: Path,
    roundtrip: bool,
    roundtrip_oracle_cache: Path,
    rerun: bool = False,
    oracle_check: bool = True,
    canary_check: bool = True,
    holdout: bool = False,
    gate_set: bool = False,
    timings_sink: dict[str, dict[str, Any]] | None = None,
    sample_seed: int | None = None,
) -> None:
    """Shared driver for ``run`` / ``run-all`` / ``profile``: execute the selected
    bench.yaml runs sequentially. ``names=None`` runs everything; otherwise the runs
    execute in the given order (deduplicated).

    With ``holdout_list`` configured, normal runs EXCLUDE the sealed keys from
    scoring; ``holdout=True`` (``bench run --holdout``) flips to scoring ONLY them.

    ``timings_sink`` (``bench profile``) receives, per run name, ``{"renderer_id",
    "wall_s", "benchmarks": {benchmark: {doc_key: {stage: seconds}}}}``;
    ``sample_seed`` makes ``limit`` a seeded sample instead of the first files.
    """
    cfg = load_config(config)
    holdout_keys: set[str] | None = None
    holdout_mode: str | None = None
    if cfg.holdout_list is not None:
        holdout_keys = pipeline.load_holdout(cfg.holdout_list)
        holdout_mode = "only" if holdout else "excluded"
        console.print(
            f"holdout: {len(holdout_keys)} sealed key(s) "
            f'{"scored exclusively" if holdout else "excluded from scoring"} '
            f"({cfg.holdout_list})",
        )
    elif holdout:
        raise typer.BadParameter(
            "--holdout needs 'holdout_list' in bench.yaml pointing at the sealed key list",
        )
    _oracle_manifest_gate(cfg, enabled=oracle_check)
    use_dpi = dpi if dpi is not None else cfg.scoring.dpi
    _canary_gate(cfg, names, enabled=canary_check, dpi=use_dpi)
    if os.environ.get("BENCH_CLEAN_RUNS") == "1":
        clean_runs = True
    if os.environ.get("BENCH_NO_UPDATE") == "1":
        no_update = True
    if names:
        by_name = {r.name: r for r in cfg.runs}
        unknown = [n for n in names if n not in by_name]
        if unknown:
            raise typer.BadParameter(
                f'unknown run name(s): {", ".join(unknown)} (available: {", ".join(sorted(by_name))})',
            )
        runs = [by_name[n] for n in dict.fromkeys(names)]
    else:
        runs = list(cfg.runs)
    if not runs:
        raise typer.BadParameter(f"no runs to execute (names={names!r})")

    rid = provenance.run_id()
    cfg_hash = provenance.config_hash(config, renderer=cfg.renderer)
    jsonl_path = results_dir / "bench.jsonl"
    snapshots_dir = results_dir / "score-snapshots"
    worst_exit = 0
    failures: list[str] = []

    if generate:
        if not cfg.generate_scripts:
            console.print("[yellow]--generate: no generate_scripts in the config[/yellow]")
        # Scope the generate scripts to the selected runs: scripts read $BENCH_TOOLS
        # (comma-separated run names) and skip work for tools that aren't running.
        # Scripts that finish with exit code 100 signal "nothing to do" — the CLI
        # suppresses every trace of that script (no rule, no header, no blank line)
        # so the user doesn't see a banner announcing a no-op script invocation
        # (e.g. roundtrips-superdoc when the BENCH_TOOLS scope excludes superdoc).
        gen_env = {k: v for k, v in os.environ.items() if k != "BENCH_TOOLS"}
        if names:
            gen_env["BENCH_TOOLS"] = ",".join(r.name for r in runs)
        for script in cfg.generate_scripts:
            proc = subprocess.run(script.command, shell=True, cwd=str(Path.cwd()), env=gen_env)
            if proc.returncode == 100:
                # Silent no-op scope — the script decided it had no work; stay quiet.
                continue
            console.rule(script.name, align="left")
            if proc.returncode != 0:
                console.print(f"[red]generate '{script.name}' failed (exit {proc.returncode})[/red]")
                worst_exit = max(worst_exit, 1)

    accepted_oracle_pdf: Path | None = None
    if accept_compare:
        agt = cfg.accepted_ground_truth
        if agt is None or not agt.is_dir():
            raise typer.BadParameter(
                "--accept-compare needs 'accepted_ground_truth' in bench.yaml pointing at an "
                "existing folder (produce it with `bench accept … --out …` or `--generate`)",
            )
        console.rule("[bold]accepted ground truth → PDF (cached)[/bold]")
        # one cache per renderer: the ground truth is rendered like the candidates
        _seed_word_pdfs(agt, accepted_oracle_cache / cfg.renderer, cfg.renderer)
        rep = _docx_renderer(cfg.renderer)[0].to_pdfs(agt, accepted_oracle_cache / cfg.renderer, jobs=12)
        if rep.fail_count:
            console.print(f"[yellow]{rep.fail_count} accepted-oracle render failure(s)[/yellow]")
        accepted_oracle_pdf = rep.pdf_dir

    roundtrip_oracle_pdf: Path | None = None
    if roundtrip:
        rt_corpus = Path("<no roundtrip_list in the config>")
        if cfg.roundtrip_list is not None:
            from neurotic_docx_bench.word_corpus import stage_list

            staged = roundtrip_oracle_cache / "source"
            stage_list(cfg.roundtrip_list, staged)
            rt_corpus = staged / "docx"
            _seed_word_pdfs(rt_corpus, roundtrip_oracle_cache / cfg.renderer, cfg.renderer)
        if rt_corpus.is_dir():
            console.rule("[bold]roundtrip oracle → PDF (cached)[/bold]")
            rep = _docx_renderer(cfg.renderer)[0].to_pdfs(rt_corpus, roundtrip_oracle_cache / cfg.renderer, jobs=12)
            if rep.fail_count:
                console.print(f"[yellow]{rep.fail_count} roundtrip-oracle render failure(s)[/yellow]")
            roundtrip_oracle_pdf = rep.pdf_dir
        else:
            console.print(f"[yellow]roundtrip: corpus not found at {rt_corpus}, skipping[/yellow]")

    # Dynamic progress: an overall bar across all runs + a per-run bar that advances
    # through its stages (setup → generate → render+score → accept → roundtrip → emit).
    # Only animate on a real interactive terminal so tests (CliRunner capture), CI logs
    # and piped output stay clean — Rich's Live would otherwise redraw over them.
    interactive = sys.stdout.isatty()
    progress: Progress | None = None
    overall_task: TaskID | None = None
    if interactive:
        progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            MofNCompleteColumn(),
            TimeElapsedColumn(),
            console=console,
            redirect_stdout=False,
            redirect_stderr=False,
            transient=False,
        )
        progress.start()
        overall_task = progress.add_task("[bold]Overall bench[/]", total=len(runs))

    for rc in runs:
        console.rule(f"[bold]{rc.name}[/bold]  (render={rc.render})")
        current_task: TaskID | None = None
        if progress is not None:
            current_task = progress.add_task(f"[bold]{rc.name}[/]", total=None)

        def _stage(name: str, total: int | None = None) -> None:
            if progress is not None and current_task is not None:
                if total is not None:
                    progress.update(current_task, total=total)
                progress.update(current_task, description=f"[bold]{rc.name}[/] · {name}")
                progress.advance(current_task)

        if not rerun and not rc.generate and emit:
            # resolve_tool_version raises when a CONFIGURED pin cannot be resolved.
            # This call sits outside the per-run try/except below, so it must do its
            # own isolation — otherwise one uninstalled tool aborts the whole bench
            # instead of failing its own run.
            try:
                tv = tool_updater.resolve_tool_version(
                    dist=rc.dist, package=rc.package, python_package=rc.python_package,
                    cwd=Path.cwd(), no_update=no_update,
                )
            except Exception as exc:
                console.print(f"[red]run '{rc.name}' FAILED:[/red] {exc}")
                failures.append(rc.name)
                worst_exit = max(worst_exit, 1)
                if progress is not None and overall_task is not None:
                    progress.advance(overall_task)
                if progress is not None and current_task is not None:
                    progress.remove_task(current_task)
                continue
            vendor = rc.vendor or rc.name
            # Skip only when the run's PRIMARY benchmark (script_redlines) already
            # ran with the same (vendor, tool_version, config_hash) identity.
            # Accept-compare/roundtrip share that identity and depend on the
            # primary stage, so a matching script_redlines line implies they were
            # produced from the same generate pass; re-running them would just
            # re-render the same redlines. Runs with no version pin
            # (generate:-only) intentionally never skip — their output may differ.
            prior = jsonl_emit.has_already_ran_benchmark(
                jsonl_path,
                vendor=vendor,
                benchmark="script_redlines",
                tool_version=tv,
                config_hash=cfg_hash,
                # A holdout-only rerun is never satisfied by a full-corpus line
                # (nor the reverse); pre-holdout lines count as full-corpus.
                holdout_only=(holdout_mode == "only"),
            )
            if prior is not None:
                console.print(
                    f'[cyan]skip (already ran[/cyan] '
                    f'tool_version={prior.get("tool_version")}, '
                    f'vendor={prior.get("vendor")}, '
                    f'benchmark={prior.get("benchmark")})',
                )
                if progress is not None and overall_task is not None:
                    progress.advance(overall_task)
                if progress is not None and current_task is not None:
                    progress.remove_task(current_task)
                continue

        run_dir = runs_dir / f"{rc.name}_{rid}"
        # Fresh per-run identity for the schema-v4 Results lines.
        id_run = provenance.run_uuid7()
        timestamp = datetime.now(UTC)
        # Phase D: auto-start the harness dev server for playwright runs that
        # declare ``harness.server``. Runs without it (soffice, passthrough, or a
        # manually-started server via ``bench serve``) are unaffected.
        server_proc: subprocess.Popen[bytes] | None = None
        if rc.render == "playwright" and rc.harness and rc.harness.get("server"):
            try:
                server_proc = _start_harness_server(rc)
            except Exception as exc:
                console.print(f"[red]run '{rc.name}' harness server failed:[/red] {exc}")
                failures.append(rc.name)
                worst_exit = max(worst_exit, 1)
                if progress is not None and overall_task is not None:
                    progress.advance(overall_task)
                if progress is not None and current_task is not None:
                    progress.remove_task(current_task)
                continue
        run_sink: dict[str, dict[str, dict[str, float]]] | None = (
            {} if timings_sink is not None else None
        )
        wall_start = time.perf_counter()
        try:
            worst_exit = max(
                worst_exit,
                _execute_run(
                    rc,
                    cfg,
                    run_dir,
                    use_dpi=use_dpi,
                    limit=limit,
                    emit=emit,
                    only_on_change=only_on_change,
                    do_gate=do_gate,
                    no_update=no_update,
                    jsonl_path=jsonl_path,
                    snapshots_dir=snapshots_dir,
                    cfg_hash=cfg_hash,
                    id_run=id_run,
                    timestamp=timestamp,
                    accept_compare=accept_compare,
                    accepted_oracle_pdf=accepted_oracle_pdf,
                    roundtrip=roundtrip,
                    roundtrip_oracle_pdf=roundtrip_oracle_pdf,
                    stage_cb=_stage,
                    holdout_keys=holdout_keys,
                    holdout_mode=holdout_mode,
                    gate_set=gate_set,
                    timings_sink=run_sink,
                    sample_seed=sample_seed,
                ),
            )
        except Exception as exc:  # one run's failure must not stop the rest
            console.print(f"[red]run '{rc.name}' FAILED:[/red] {exc}")
            failures.append(rc.name)
            worst_exit = max(worst_exit, 1)
            if clean_runs and run_dir.exists():
                console.print(f"[yellow]kept {run_dir} (run failed before its scores were obtained)[/yellow]")
        else:
            # Clean ONLY at the end of a successful run, after every compare stage
            # (score + accept-compare) has consumed the run's artifacts. The accepted
            # report is preserved into results/ first so --clean-runs doesn't lose it.
            if clean_runs and run_dir.exists():
                for rpt in ("accepted_report.md", "accepted_report.json", "roundtrip_report.json"):
                    src = run_dir / rpt
                    if src.is_file():
                        dest_dir = results_dir / "accepted-reports"
                        dest_dir.mkdir(parents=True, exist_ok=True)
                        _ = shutil.copy(src, dest_dir / f"{rc.name}_{rid}{src.suffix}")
                shutil.rmtree(run_dir, ignore_errors=True)
                console.print(f"cleaned {run_dir}")
        finally:
            _stop_harness_server(server_proc)
            if timings_sink is not None and run_sink is not None:
                timings_sink[rc.name] = {
                    "renderer_id": hardware.renderer_id(rc),
                    "wall_s": time.perf_counter() - wall_start,
                    "benchmarks": run_sink,
                }
        # one run processed (ok or failed) → advance the overall bar and retire the
        # per-run bar (skips & harness failures do their own cleanup before `continue`).
        if progress is not None and overall_task is not None:
            progress.advance(overall_task)
        if progress is not None and current_task is not None:
            progress.remove_task(current_task)

    if progress is not None:
        progress.stop()
    if failures:
        console.print(f'[red]{len(failures)} run(s) failed:[/red] {", ".join(failures)}')
    if worst_exit:
        raise typer.Exit(worst_exit)


@app.command()
def run(
    config: Path = typer.Option(Path("bench.yaml"), "--config", "-c"),
    only: str | None = typer.Option(None, "--only", help="run only this run name"),
    limit: int | None = typer.Option(None, "--limit", help="cap docs per run (for speed)"),
    dpi: int | None = typer.Option(None, "--dpi"),
    results_dir: Path = typer.Option(Path("results"), "--results-dir"),
    runs_dir: Path = typer.Option(Path("runs"), "--runs-dir", help="per-run work folders"),
    clean_runs: bool = typer.Option(
        False,
        "--clean-runs",
        help="delete a run's work folder only at the END of that run, after its scores and "
        "every compare stage (e.g. accept-compare) finished; kept on failure (CI)",
    ),
    no_update: bool = typer.Option(False, "--no-update", help="don't npm-update packaged tools"),
    emit: bool = typer.Option(True, "--emit/--no-emit", help="append a JSONL line per run"),
    only_on_change: bool = typer.Option(
        False, "--only-on-change", help="append only when scores/aggregate changed (delta log)",
    ),
    do_gate: bool = typer.Option(True, "--gate/--no-gate", help="gate vs accepted snapshot"),
    generate: bool = typer.Option(
        False,
        "--generate",
        help="execute the yaml's generate_scripts (roundtrips, accepted corpus, …) before the runs",
    ),
    accept_compare: bool = typer.Option(
        False,
        "--accept-compare/--no-accept-compare",
        help="after generating each tool's redlines, copy them, accept ALL tracked changes, "
        "and score/report vs the accepted ground truth (yaml: accepted_ground_truth)",
    ),
    accepted_oracle_cache: Path = typer.Option(
        Path("out/accepted_oracle"),
        "--accepted-oracle-cache",
        help="cache dir for the rendered accepted ground-truth PDFs",
    ),
    roundtrip: bool = typer.Option(
        False,
        "--roundtrip/--no-roundtrip",
        help="score the tool's roundtrip output (out/roundtrip/<tool>/) against the original "
        "corpus — an identity / re-serialization fidelity test",
    ),
    roundtrip_oracle_cache: Path = typer.Option(
        Path("out/roundtrip_oracle"),
        "--roundtrip-oracle-cache",
        help="cache dir for the rendered roundtrip oracle (original corpus) PDFs",
    ),
    rerun: bool = typer.Option(
        False,
        "--rerun/--no-rerun",
        "-r",
        help="force re-running even if (tool, tool_version, config_hash) already exists in "
        "results/bench.jsonl (env BENCH_RERUN=1 also enables this)",
    ),
    oracle_check: bool = typer.Option(
        True,
        "--oracle-check/--no-oracle-check",
        help="verify the committed oracle manifest before running (drift → exit 2; "
        "missing manifest warns and proceeds — synthetic corpora need not hard-fail)",
    ),
    canary_check: bool = typer.Option(
        True,
        "--canary/--no-canary",
        help="verify the renderer fingerprint canary before soffice runs (drift → exit 2)",
    ),
    holdout: bool = typer.Option(
        False,
        "--holdout",
        help="score ONLY the sealed holdout keys (yaml: holdout_list) instead of "
        "excluding them — the on-demand overfitting check",
    ),
    gate_set: bool = typer.Option(
        False,
        "--gate-set",
        help="render and score only each benchmark's gate subset (50 documents per "
        "family, stamped with the gate set's own docset id); the run a tool needs "
        "before it enters the main page",
    ),
    use_cache: bool = typer.Option(
        True,
        "--cache/--no-cache",
        help="reuse renders, rasters and scores by content hash from .bench-cache/ next "
        "to the results dir (BENCH_CACHE_DIR moves it, BENCH_NO_CACHE=1 disables it)",
    ),
    device: str | None = _device_option(),
) -> None:
    """Drive bench.yaml runs **sequentially** (one per tool). Each run gets its own
    ``runs/{name}_{datetime}`` work folder (kept locally; ``--clean-runs`` deletes it only
    after the run's scores and compare stages complete); a run's failure is recorded and
    the next still runs. Resolves each tool's version, renders → scores → appends a JSONL
    line on change → gates vs the accepted snapshot.

    By default runs that already exist in ``results/bench.jsonl`` (same tool, tool_version,
    and config_hash) are SKIPPED; use ``--rerun`` (or ``BENCH_RERUN=1``) to force them.
    """
    if os.environ.get("BENCH_RERUN"):
        rerun = True
    # The content cache is scoped to this command: the stages read it through
    # ``content_cache.active()``, and nothing after the run (another command in the same
    # process, a test) inherits it.
    content_cache.configure(content_cache.from_env(Path(results_dir).resolve().parent, enabled=use_cache))
    try:
        with kernels.device_env(device):
            _drive_runs(
                config=config,
                names=[only] if only else None,
                limit=limit,
                dpi=dpi,
                results_dir=results_dir,
                runs_dir=runs_dir,
                clean_runs=clean_runs,
                no_update=no_update,
                emit=emit,
                only_on_change=only_on_change,
                do_gate=do_gate,
                generate=generate,
                accept_compare=accept_compare,
                accepted_oracle_cache=accepted_oracle_cache,
                roundtrip=roundtrip,
                roundtrip_oracle_cache=roundtrip_oracle_cache,
                rerun=rerun,
                oracle_check=oracle_check,
                canary_check=canary_check,
                holdout=holdout,
                gate_set=gate_set,
            )
    finally:
        content_cache.configure(None)


@app.command(name="cache")
def cache_cmd(
    results_dir: Path = typer.Option(Path("results"), "--results-dir", help="locates the default cache dir"),
    clear: bool = typer.Option(False, "--clear", help="delete every cached render, raster and score"),
) -> None:
    """Show (or ``--clear``) the content-addressed render/raster/score cache."""
    cache = content_cache.from_env(Path(results_dir).resolve().parent)
    if cache is None:
        console.print("content cache disabled (BENCH_NO_CACHE)")
        return
    if clear:
        cache.clear()
        console.print(f"cleared {cache.root}")
    stats = cache.stats()
    console.print(cache.root, soft_wrap=True)
    console.print(f"render: {stats['render']}, raster: {stats['raster']}, score: {stats['score']}")
    console.print(f"{stats['bytes'] / 2**20:.1f} MiB")
    console.print(f"scorer fingerprint {content_cache.scorer_fingerprint()}, engine {content_cache.raster_engine()}")


@app.command(name="profile")
def profile_cmd(
    config: Path = typer.Option(Path("bench.yaml"), "--config", "-c"),
    run_names: list[str] | None = typer.Option(
        None, "--run", help="profile only this run name (repeatable); default: every run",
    ),
    sample: int = typer.Option(10, "--sample", min=1, help="documents per benchmark, a seeded sample"),
    seed: int = typer.Option(0, "--seed", help="sample seed; the same seed picks the same documents"),
    dpi: int | None = typer.Option(None, "--dpi"),
    results_dir: Path = typer.Option(Path("results"), "--results-dir", help="nothing is written under it"),
    runs_dir: Path = typer.Option(Path("runs"), "--runs-dir", help="per-run work folders"),
    clean_runs: bool = typer.Option(False, "--clean-runs", help="delete each run's work folder at its end"),
    accept_compare: bool = typer.Option(
        False, "--accept-compare/--no-accept-compare", help="also time the accept-compare stage",
    ),
    accepted_oracle_cache: Path = typer.Option(Path("out/accepted_oracle"), "--accepted-oracle-cache"),
    roundtrip: bool = typer.Option(False, "--roundtrip/--no-roundtrip", help="also time the roundtrip stage"),
    roundtrip_oracle_cache: Path = typer.Option(Path("out/roundtrip_oracle"), "--roundtrip-oracle-cache"),
    json_out: Path | None = typer.Option(None, "--json", help="write the per-stage report here"),
    device: str | None = _device_option(),
) -> None:
    """Time every pipeline stage (generate, render, raster, score) on a seeded sample of
    documents and print per-benchmark statistics (n, total, mean, median, p95, max and
    each stage's share of the run) plus each run's wall time.

    Profiling is always one uncached pass (the content cache is neither read nor
    written) and never a bench result: nothing is appended to ``results/bench.jsonl``,
    no gate runs, and already-recorded runs are not skipped.
    """
    use_dpi = dpi if dpi is not None else load_config(config).scoring.dpi
    sink: dict[str, dict[str, Any]] = {}
    content_cache.configure(None)
    try:
        with kernels.device_env(device):
            backend = kernels.backend_id()
            _drive_runs(
                config=config,
                names=list(run_names) if run_names else None,
                limit=sample,
                dpi=use_dpi,
                results_dir=results_dir,
                runs_dir=runs_dir,
                clean_runs=clean_runs,
                no_update=True,
                emit=False,
                only_on_change=False,
                do_gate=False,
                generate=False,
                accept_compare=accept_compare,
                accepted_oracle_cache=accepted_oracle_cache,
                roundtrip=roundtrip,
                roundtrip_oracle_cache=roundtrip_oracle_cache,
                rerun=True,
                # A profile is never a result, so the comparability gates (oracle manifest,
                # renderer canary) do not apply to it.
                oracle_check=False,
                canary_check=False,
                timings_sink=sink,
                sample_seed=seed,
            )
    finally:
        content_cache.configure(None)
    report = profile.build_report(sink, sample=sample, seed=seed, dpi=use_dpi, backend=backend)
    for table in profile.render_tables(report):
        console.print(table)
    console.print(f"sample {sample} (seed {seed}), dpi {use_dpi}, cache off, stage columns in seconds")
    console.print(f"scorer {report['scorer_fingerprint']}, engine {report['raster_engine']}, backend {backend}")
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        console.print(f"wrote {json_out}")


@app.command(name="canary")
def canary_cmd(
    write: bool = typer.Option(
        False, "--write", help="baseline the CURRENT environment's renderer fingerprint",
    ),
    dpi: int = typer.Option(144, "--dpi"),
) -> None:
    """Verify (default) or ``--write`` the renderer fingerprint canary.

    Renders one small committed corpus DOCX via soffice and compares the page-1 PNG
    hash against ``corpus/canary_expected.json`` for the current LibreOffice version.
    Verify mode exits 2 on mismatch.
    """
    from neurotic_docx_bench import canary as canary_mod

    with tempfile.TemporaryDirectory(prefix="bench-canary.") as work:
        if write:
            version = canary_mod.current_soffice_version()
            if version is None:
                console.print("[red]soffice not found on PATH[/red]")
                raise typer.Exit(2)
            digest = canary_mod.render_canary_hash(
                canary_mod.DEFAULT_CANARY_DOCX, Path(work), dpi=dpi,
            )
            canary_mod.write_canary_spec(
                canary_mod.DEFAULT_SPEC_PATH,
                canary_mod.DEFAULT_CANARY_DOCX,
                {version: {"dpi": dpi, "page1_sha256": digest}},
            )
            console.print(
                f"baselined LibreOffice {version} @ {dpi}dpi → {canary_mod.DEFAULT_SPEC_PATH}",
            )
            return
        outcome = canary_mod.check(canary_mod.DEFAULT_SPEC_PATH, Path(work), dpi=dpi)
    colour = {
        "ok": "green",
        "no-baseline": "yellow",
        "mismatch": "red",
        "invalid-spec": "red",
    }.get(outcome.status, "red")
    console.print(f"[{colour}]{outcome.status}[/{colour}] — {outcome.detail}")
    if outcome.status in ("mismatch", "invalid-spec"):
        raise typer.Exit(2)


@app.command(name="noise-floor")
def noise_floor_cmd(
    docs: int = typer.Option(10, "--docs", help="number of oracle DOCX to double-render"),
    dpi: int = typer.Option(144, "--dpi"),
    source: Path = typer.Option(
        Path("corpus/word/tracking_without_comments/docx"), "--source",
        help="DOCX folder to sample from",
    ),
    out: Path = typer.Option(Path("results/noise_floor.json"), "--out"),
) -> None:
    """Measure the render noise floor: render each sampled DOCX twice and score the
    two renders' rasters against each other; record per-doc score deltas from 100.

    Deterministic rendering ⇒ all-zero deltas (the expected result — recorded as
    evidence). A nonzero sigma means rendering stopped being deterministic in THIS
    environment, and the gate epsilon grows to 3σ automatically.
    """
    from neurotic_docx_bench import canary as canary_mod
    from neurotic_docx_bench.render.soffice import SofficeRenderer

    docx_files = sorted(source.glob("*.docx"))[:docs]
    if not docx_files:
        console.print(f"[red]no .docx under {source}[/red]")
        raise typer.Exit(2)
    renderer = SofficeRenderer()
    deltas: list[float] = []
    with tempfile.TemporaryDirectory(prefix="bench-noise.") as work_s:
        work = Path(work_s)
        for i, docx in enumerate(docx_files):
            sub = work / f"d{i}"
            src_dir = sub / "src"
            src_dir.mkdir(parents=True)
            shutil.copy(docx, src_dir / docx.name)
            r1 = renderer.to_pdfs(src_dir, sub / "r1", jobs=1)
            r2 = renderer.to_pdfs(src_dir, sub / "r2", jobs=1, force=True)
            p1 = next((r.pdf for r in r1.results if r.ok and r.pdf), None)
            p2 = next((r.pdf for r in r2.results if r.ok and r.pdf), None)
            if p1 is None or p2 is None:
                console.print(f"[yellow]render failed for {docx.name}; skipped[/yellow]")
                continue
            result = pipeline.score_pdf_pair(p1, p2, sub / "score", dpi=dpi)
            deltas.append(abs(100.0 - float(result["overall_score"])))
            console.print(f"{docx.name}: delta {deltas[-1]:.6f}")
    record = noise_floor.write_noise_floor(
        out, deltas, lo_version=canary_mod.current_soffice_version(), dpi=dpi,
    )
    console.print(
        f"noise floor: n={record['n']} sigma={record['sigma']:.6f} "
        f"max={record['max_delta']:.6f} → gate eps {noise_floor.eps_from_file(out):.6f} → {out}",
    )


@app.command(name="oracle-manifest")
def oracle_manifest_cmd(
    config: Path = typer.Option(Path("bench.yaml"), "--config", "-c"),
    write: bool = typer.Option(
        False, "--write", help="(re)generate the manifest from the current oracle state",
    ),
) -> None:
    """Verify (default) or ``--write`` the oracle checksum manifest.

    The manifest lives at ``<corpus root>/oracle_manifest.json`` (corpus root =
    parent of ``source_of_truth``) and pins SHA-256 of every oracle PDF + mapping
    CSV. Verify mode exits 2 on drift.
    """
    from neurotic_docx_bench import oracle_manifest

    cfg = load_config(config)
    manifest_path = oracle_manifest.default_manifest_path(cfg.source_of_truth)
    corpus_root = cfg.source_of_truth.parent
    dirs = oracle_manifest.oracle_dirs_from_config(cfg)
    if write:
        manifest = oracle_manifest.build_manifest(corpus_root, dirs)
        oracle_manifest.write_manifest(manifest_path, manifest)
        console.print(f"wrote {manifest_path} ({len(manifest)} files pinned)")
        return
    if not manifest_path.is_file():
        console.print(f"[yellow]no manifest at {manifest_path} — run with --write first[/yellow]")
        raise typer.Exit(2)
    drift = oracle_manifest.verify_manifest(manifest_path, corpus_root, dirs)
    if drift.clean:
        console.print("oracle manifest OK")
        return
    console.print(f"[red]ORACLE DRIFT:[/red] {drift.summary()}")
    for label, items in (("changed", drift.changed), ("missing", drift.missing), ("extra", drift.extra)):
        for item in items[:20]:
            console.print(f"  {label}: {item}")
    raise typer.Exit(2)


@app.command(name="docset")
def docset_cmd(
    config: Path = typer.Option(Path("bench.yaml"), "--config", "-c"),
    write: bool = typer.Option(
        False, "--write", help="record every benchmark's document set in results/docsets.json"
    ),
) -> None:
    """Print (and with --write record) the fixed document set of every benchmark."""
    from neurotic_docx_bench.benchmarks import BENCHMARKS

    cfg = load_config(config)
    holdout: set[str] = set()
    if cfg.holdout_list and Path(cfg.holdout_list).is_file():
        holdout = pipeline.load_holdout(cfg.holdout_list)
    sets: list[docset_mod.DocSet] = []
    dirs_by_id: dict[str, list[str]] = {}
    for benchmark in BENCHMARKS:
        dirs = docset_mod.oracle_dirs_for(cfg, benchmark)
        if not any(docset_mod.present(d) for d in dirs):
            console.print(f"{benchmark}: no oracle directory configured")
            continue
        d = docset_mod.benchmark_docset(benchmark, dirs, holdout=holdout, holdout_mode="excluded")
        sets.append(d)
        dirs_by_id[d.id] = [str(p) for p in dirs]
        console.print(f"{benchmark}: {d.n} documents, docset {d.id}")
        strata = docset_mod.benchmark_strata(dirs, docset_mod.KEY_KIND[benchmark], d.keys)
        g = docset_mod.gate_docset(d, strata)
        sets.append(g)
        console.print(f"  gate: {g.n} documents, docset {g.id} (gate of {d.id})")
    if write:
        docset_mod.write_docsets(docset_mod.DEFAULT_DOCSETS_PATH, sets, source_dirs=dirs_by_id)
        console.print(f"wrote {docset_mod.DEFAULT_DOCSETS_PATH}")


@app.command(name="report")
def report_cmd(
    root: Path = typer.Option(Path("."), "--root", help="repository root"),
    check: bool = typer.Option(False, "--check", help="exit 1 when the published views are stale"),
) -> None:
    """Regenerate RESULTS.md, RESULTS_DETAILED.md, the README vendor table and
    results/scores.json (the release contract's numbers, with the release-evidence
    sample tables) from the stores.

    The results/release/ bundle (case shards and speed.json) is NOT written or
    checked here: it needs bench-ops, a PEP 723 inline dependency — regenerate
    it with `uv run scripts/release_views.py [--check]` (#134)."""
    from neurotic_docx_bench.ledger import build as ledger_build

    raise typer.Exit(
        code=ledger_build.run_page_views(root, check=check, echo=console.print)
    )


@app.command(name="archive")
def archive_cmd(
    dry_run: bool = typer.Option(False, "--dry-run", help="report what would move, change nothing"),
) -> None:
    """Move legacy, holdout-only and retracted rows from results/bench.jsonl to results/archive/."""
    from neurotic_docx_bench.ledger import archive as ledger_archive
    from neurotic_docx_bench.ledger import policy as ledger_policy
    from neurotic_docx_bench.ledger.registry import DEFAULT_REGISTRY_PATH, load_registry

    result = ledger_archive.split_store(
        Path("results/bench.jsonl"),
        ledger_archive.DEFAULT_ARCHIVE_DIR,
        registry=load_registry(DEFAULT_REGISTRY_PATH),
        retractions=ledger_policy.load_retractions(ledger_policy.DEFAULT_RETRACTIONS_PATH),
        now=datetime.now(UTC),
        dry_run=dry_run,
    )
    verb = "would archive" if dry_run else "archived"
    console.print(f"kept {result.kept}, {verb} {result.archived}")
    if result.archive_path:
        console.print(f"archive: {result.archive_path}; manifest: {result.manifest_path}")


@app.command(name="retract")
def retract_cmd(
    id_run: str = typer.Argument(..., help="the id_run of the line to retract"),
    reason: str = typer.Option(..., "--reason", help="why the run is not a measurement of the tool"),
    by: str = typer.Option(os.environ.get("USER", "unknown"), "--by"),
    benchmark: str | None = typer.Option(
        None, "--benchmark", help="limit the retraction to one benchmark of that run"
    ),
) -> None:
    """Record that a run must never be ranked, with the reason stated. Never deletes data."""
    from neurotic_docx_bench.ledger import policy as ledger_policy

    if not reason.strip():
        raise typer.BadParameter("--reason must state why")
    ledger_policy.append_retraction(
        ledger_policy.DEFAULT_RETRACTIONS_PATH,
        ledger_policy.Retraction(
            id_run=id_run,
            benchmark=benchmark,
            reason=reason.strip(),
            retracted_at=datetime.now(UTC),
            by=by,
        ),
    )
    console.print(f"retracted {id_run}: {reason.strip()}")


@app.command(name="calibrate")
def calibrate_cmd(
    config: Path = typer.Option(Path("bench.yaml"), "--config", "-c"),
    out: Path = typer.Option(Path("runs/calibration"), "--out", help="work folder for the candidate DOCX"),
    limit: int | None = typer.Option(None, "--limit", help="cap docs per run (smoke)"),
    results_dir: Path = typer.Option(Path("results"), "--results-dir"),
) -> None:
    """Emit the oracle-identity and null-baseline rows for script_redlines on the current
    corpus, through the same driver as every vendor run."""
    import yaml

    from neurotic_docx_bench import calibration as cal

    base = yaml.safe_load(Path(config).read_text(encoding="utf-8"))
    if not isinstance(base, dict):
        raise typer.BadParameter(f"{config}: not a mapping")
    dirs: dict[str, Path] = {}
    for kind in cal.KINDS:
        out_dir = out / kind / "docx"
        total = 0
        for corpus in base.get("corpora") or []:
            manifest = Path(corpus["manifest"])
            root = manifest.parent
            report = cal.build_candidates(
                kind,
                manifest=manifest,
                source_dir=Path(corpus["source_dir"]),
                redline_dirs=[root / "docx_redlines_word", root / "docx_redlines_randomized"],
                out_dir=out_dir,
            )
            total += report.written
        console.print(f"{kind}: {total} candidate DOCX in {out_dir}")
        dirs[kind] = out_dir
    derived = out / "bench.calibration.yaml"
    derived.parent.mkdir(parents=True, exist_ok=True)
    derived.write_text(
        yaml.safe_dump(
            cal.calibration_config(
                base, oracle_dir=dirs["oracle-identity"], null_dir=dirs["null-baseline"]
            ),
            sort_keys=False,
        ),
        encoding="utf-8",
    )
    _drive_runs(
        config=derived,
        names=None,
        limit=limit,
        dpi=None,
        results_dir=results_dir,
        runs_dir=out / "runs",
        clean_runs=False,
        no_update=True,
        emit=True,
        only_on_change=False,
        do_gate=False,
        generate=False,
        accept_compare=False,
        accepted_oracle_cache=Path("out/accepted_oracle"),
        roundtrip=False,
        roundtrip_oracle_cache=Path("out/roundtrip_oracle"),
        rerun=True,
        oracle_check=True,
        canary_check=True,
        holdout=False,
    )


@app.command(name="coverage-matrix")
def coverage_matrix_cmd(
    mapping: list[Path] = typer.Option(
        [
            Path("corpus/word/pools/word_based_pairs.csv"),
            Path("corpus/word/pools/word_based_randomized_pairs.csv"),
        ],
        "--mapping",
        help="pair mapping CSV(s)",
    ),
    source_dir: list[Path] = typer.Option(
        [Path("corpus/word")],
        "--source-dir",
        help="folder(s) searched for source DOCX",
    ),
    redline_dir: list[Path] = typer.Option(
        [Path("corpus/word")],
        "--redline-dir",
        help="folder(s) searched for oracle redline DOCX",
    ),
    jsonl: Path | None = typer.Option(
        None, "--jsonl",
        help="bench JSONL; adds a per-tag per-vendor median score table "
        "(each vendor's latest script_redlines line)",
    ),
    out_json: Path = typer.Option(Path("corpus/word/pools/coverage_tags.json"), "--out-json"),
    out_md: Path = typer.Option(Path("docs/COVERAGE.md"), "--out-md"),
) -> None:
    """Tag every corpus pair with OOXML feature + revision coverage → JSON + markdown.

    Feature tags come from the pair's two source DOCX (union), revision tags from
    its oracle redline (``redline_docx_word`` preferred). The markdown calls out
    every known tag with ZERO pairs — the corpus's blind spots.
    """
    from neurotic_docx_bench import coverage_matrix

    if jsonl is not None and not jsonl.is_file():
        console.print(f"[red]no such JSONL:[/red] {jsonl}")
        raise typer.Exit(2)
    coverage = coverage_matrix.build_coverage(mapping, source_dir, redline_dir)
    scores_by_vendor = coverage_matrix.latest_scores_by_vendor(jsonl) if jsonl else None
    if scores_by_vendor:
        coverage["unjoined_scores"] = coverage_matrix.unjoined_score_keys(coverage, scores_by_vendor)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(coverage, indent=2, sort_keys=True) + "\n")
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(coverage_matrix.render_markdown(coverage, scores_by_vendor))
    console.print(
        f"tagged [green]{len(coverage['pairs'])}[/green] pairs "
        f"({len(coverage['errors'])} errors, {len(coverage['skipped'])} skipped) → {out_json} + {out_md}",
    )
    for stem, reason in list(coverage["errors"].items())[:10]:
        console.print(f"  [yellow]error[/yellow] {stem}: {reason}")
    if coverage["zero_coverage"]:
        console.print(f"[yellow]zero coverage:[/yellow] {', '.join(coverage['zero_coverage'])}")


@app.command(name="run-all")
def run_all(
    tools: list[str] | None = typer.Argument(
        None,
        help="one or more bench.yaml run names, executed in the given order "
        "(omit and pass --really-all to run every run in the config)",
    ),
    really_all: bool = typer.Option(
        False,
        "--really-all",
        help="run EVERY run in bench.yaml, in config order (makes the positional run names optional)",
    ),
    config: Path = typer.Option(Path("bench.yaml"), "--config", "-c"),
    limit: int | None = typer.Option(None, "--limit", help="cap docs per run (for speed)"),
    dpi: int | None = typer.Option(None, "--dpi"),
    results_dir: Path = typer.Option(Path("results"), "--results-dir"),
    runs_dir: Path = typer.Option(Path("runs"), "--runs-dir", help="per-run work folders"),
    clean_runs: bool = typer.Option(
        False,
        "--clean-runs",
        help="delete a run's work folder only at the END of that run, after its scores and "
        "every compare stage (e.g. accept-compare) finished; kept on failure (CI)",
    ),
    no_update: bool = typer.Option(False, "--no-update", help="don't npm-update packaged tools"),
    emit: bool = typer.Option(True, "--emit/--no-emit", help="append a JSONL line per run"),
    only_on_change: bool = typer.Option(
        False, "--only-on-change", help="append only when scores/aggregate changed (delta log)",
    ),
    do_gate: bool = typer.Option(True, "--gate/--no-gate", help="gate vs accepted snapshot"),
    generate: bool = typer.Option(
        True,
        "--generate/--no-generate",
        help="execute the yaml's generate_scripts (roundtrips, accepted corpus, …) before the runs (default: on)",
    ),
    accept_compare: bool = typer.Option(
        True,
        "--accept-compare/--no-accept-compare",
        help="accept ALL tracked changes on each tool's redlines and score vs the accepted ground truth (default: on)",
    ),
    accepted_oracle_cache: Path = typer.Option(
        Path("out/accepted_oracle"),
        "--accepted-oracle-cache",
        help="cache dir for the rendered accepted ground-truth PDFs",
    ),
    roundtrip: bool = typer.Option(
        True,
        "--roundtrip/--no-roundtrip",
        help="score each tool's roundtrip output (out/roundtrip/<tool>/) against the original "
        "corpus — an identity / re-serialization fidelity test (default: on)",
    ),
    roundtrip_oracle_cache: Path = typer.Option(
        Path("out/roundtrip_oracle"),
        "--roundtrip-oracle-cache",
        help="cache dir for the rendered roundtrip oracle (original corpus) PDFs",
    ),
    rerun: bool = typer.Option(
        False,
        "--rerun/--no-rerun",
        "-r",
        help="force re-running even if (tool, tool_version, config_hash) already exists in "
        "results/bench.jsonl (env BENCH_RERUN=1 also enables this)",
    ),
    oracle_check: bool = typer.Option(
        True,
        "--oracle-check/--no-oracle-check",
        help="verify the committed oracle manifest before running (drift → exit 2; "
        "missing manifest warns and proceeds — synthetic corpora need not hard-fail)",
    ),
) -> None:
    """Run the NAMED bench.yaml runs sequentially, in the given order, e.g.
    ``bench run-all jubarte-final-lossless docxodus superdoc``. With ``--really-all``
    the names are optional and EVERY run in bench.yaml executes, in config order.

    By default this runs ALL three benchmark stages per tool with no extra flags:
    (1) redline fidelity (generate → render → score vs Word oracle),
    (2) accept-compare (accept tracked changes → score vs accepted ground truth),
    (3) roundtrip identity (score roundtripped DOCX vs original corpus).

    Generation scripts (roundtrip files, accepted corpus) also run by default and are
    scoped to the named tools ($BENCH_TOOLS), so e.g. roundtrip files are only
    (re)generated for the runs actually executing.
    Use ``--no-accept-compare``, ``--no-roundtrip``, ``--no-generate`` to skip stages.
    Unknown names fail fast listing the available runs.
    """
    if really_all and tools:
        raise typer.BadParameter("--really-all runs every run in bench.yaml; don't also pass run names")
    if not really_all and not tools:
        raise typer.BadParameter("pass one or more bench.yaml run names, or --really-all to run everything")
    if os.environ.get("BENCH_RERUN"):
        rerun = True
    _drive_runs(
        config=config,
        names=None if really_all else tools,
        limit=limit,
        dpi=dpi,
        results_dir=results_dir,
        runs_dir=runs_dir,
        clean_runs=clean_runs,
        no_update=no_update,
        emit=emit,
        only_on_change=only_on_change,
        do_gate=do_gate,
        generate=generate,
        accept_compare=accept_compare,
        accepted_oracle_cache=accepted_oracle_cache,
        roundtrip=roundtrip,
        roundtrip_oracle_cache=roundtrip_oracle_cache,
        rerun=rerun,
        oracle_check=oracle_check,
    )


@app.command(name="accept-scores")
def accept_scores(
    tool: str = typer.Argument(..., help="vendor/run name to promote to baseline"),
    render: str | None = typer.Option(None, "--render", help="scope to a render backend (legacy v3 lines)"),
    stage: str = typer.Option(
        jsonl_emit.STAGE_REDLINE,
        "--stage",
        help="legacy benchmark stage (redline | accepted | roundtrip); mapped to the "
        "schema-v4 benchmark name. Prefer --benchmark for new baselines.",
    ),
    benchmark: str | None = typer.Option(
        None,
        "--benchmark",
        help="schema-v4 benchmark name to promote "
        "(script_redlines | accepted_changes | roundtrip | visual_rendering | "
        "visual_redlines | visual_accepted_changes)",
    ),
    results_dir: Path = typer.Option(Path("results"), "--results-dir"),
) -> None:
    """Promote a vendor's latest JSONL line to its accepted score snapshot (PLAN §8).

    Schema v4 snapshots live at ``score-snapshots/{vendor}__{benchmark}.json``. The
    benchmark is resolved from ``--benchmark``; if omitted, ``--stage`` is mapped to its
    benchmark name (``redline → script_redlines``, etc.) for back-compat. Both the new
    vendor/benchmark line and any legacy tool/stage line for this run are considered.
    """
    from neurotic_docx_bench.benchmarks import BENCHMARKS, LEGACY_STAGE_TO_BENCHMARK

    # Runtime validation: --benchmark and --stage are free-form strings on the
    # CLI surface (cast('BenchmarkName', ...) is typing-only). Reject unknown
    # values here so a typo (e.g. --benchmark visual_xyz) can't silently write
    # a snapshot under a misspelled filename.
    if benchmark is not None and benchmark not in BENCHMARKS:
        raise typer.BadParameter(
            f'unknown --benchmark {benchmark!r}; known: {", ".join(BENCHMARKS)}',
        )
    if stage not in LEGACY_STAGE_TO_BENCHMARK:
        raise typer.BadParameter(
            f'unknown --stage {stage!r}; known: {", ".join(LEGACY_STAGE_TO_BENCHMARK)}',
        )
    bm: BenchmarkName = cast(
        "BenchmarkName",
        benchmark or LEGACY_STAGE_TO_BENCHMARK.get(stage, "script_redlines"),
    )
    jsonl_path = results_dir / "bench.jsonl"
    # Prefer the schema-v4 vendor/benchmark line; fall back to legacy tool/stage.
    line = jsonl_emit.last_line_for_benchmark(jsonl_path, tool, bm)
    if line is None:
        line = jsonl_emit.last_line_for_tool(jsonl_path, tool, render=render, stage=stage)
    if line is None:
        raise typer.BadParameter(
            f"no JSONL line for vendor {tool!r} benchmark {bm!r} in {jsonl_path}",
        )
    scores = cast("dict[str, float]", line["scores"])
    path = snapshot_emit.write_snapshot_for_benchmark(
        results_dir / "score-snapshots", tool, bm, scores,
    )
    console.print(
        f"accepted {len(scores)} scores for [bold]{tool}[/bold] benchmark={bm} → {path}",
    )


@app.command()
def accept(
    in_folder: Path = typer.Argument(
        ..., help="folder of tracked-change DOCX", exists=True, file_okay=False, dir_okay=True, readable=True,
    ),
    out: Path = typer.Option(..., "--out", help="output folder for accepted copies"),
) -> None:
    """Accept all tracked changes in every DOCX under IN_FOLDER → OUT (docx-revisions)."""
    from neurotic_docx_bench import accept_changes

    results = accept_changes.process_folder(in_folder, out, reject=False)
    ok = sum(1 for r in results if r.ok)
    console.print(f"accepted [green]{ok}[/green]/{len(results)} → {out}")
    for r in results:
        if not r.ok:
            console.print(f"  [red]FAIL[/red] {r.source.name}: {r.error}")
    raise typer.Exit(1 if ok < len(results) else 0)


@app.command()
def reject(
    in_folder: Path = typer.Argument(
        ..., help="folder of tracked-change DOCX", exists=True, file_okay=False, dir_okay=True, readable=True,
    ),
    out: Path = typer.Option(..., "--out", help="output folder for rejected copies"),
) -> None:
    """Reject all tracked changes in every DOCX under IN_FOLDER → OUT (docx-revisions)."""
    from neurotic_docx_bench import accept_changes

    results = accept_changes.process_folder(in_folder, out, reject=True)
    ok = sum(1 for r in results if r.ok)
    console.print(f"rejected [green]{ok}[/green]/{len(results)} → {out}")
    for r in results:
        if not r.ok:
            console.print(f"  [red]FAIL[/red] {r.source.name}: {r.error}")
    raise typer.Exit(1 if ok < len(results) else 0)


@app.command()
def version() -> None:
    """Print the installed package version."""
    from importlib.metadata import version as _v

    typer.echo(_v("neurotic-docx-bench"))


@app.command()
def serve(
    run_name: str = typer.Argument(..., help="bench.yaml run name whose harness server to start"),
    config: Path = typer.Option(Path("bench.yaml"), "--config", "-c"),
) -> None:
    """Start a run's harness dev server in the foreground (dev use, Phase D).

    Reads ``harness.server`` (shell command) from the named run in bench.yaml and runs
    it in the foreground. Use Ctrl+C to stop. During ``bench run`` / ``run-all``, if a
    playwright run declares ``harness.server``, the server is auto-started in the
    background instead — this command is for manual/dev iteration on the harness itself.
    """
    cfg = load_config(config)
    by_name = {r.name: r for r in cfg.runs}
    if run_name not in by_name:
        raise typer.BadParameter(
            f'unknown run name: {run_name!r} (available: {", ".join(sorted(by_name))})',
        )
    rc = by_name[run_name]
    if not rc.harness or not rc.harness.get("server"):
        raise typer.BadParameter(
            f"run {run_name!r} has no harness.server to start "
            "(add a harness.server shell command to bench.yaml)",
        )
    url = rc.harness.get("url", "?")
    cmd = rc.harness["server"]
    console.print(f"[bold]serving {run_name}[/bold] → {url}")
    console.print(f"[dim]command: {cmd}[/dim]")
    console.print("[dim]Ctrl+C to stop[/dim]")
    try:
        subprocess.run(cmd, shell=True, cwd=str(Path.cwd()))
    except KeyboardInterrupt:
        console.print("\n[yellow]stopped[/yellow]")


# --- Hugging Face hub: fixtures and results datasets ------------------------

fixtures_app = typer.Typer(
    name="fixtures",
    help="Source fixtures dataset on the Hugging Face hub (sha256-verified).",
    no_args_is_help=True,
)
results_app = typer.Typer(
    name="results",
    help="Results dataset on the Hugging Face hub (stores, pages, fixtures used, run outputs).",
    no_args_is_help=True,
)
app.add_typer(fixtures_app)
app.add_typer(bombs_app)
app.add_typer(results_app)


@fixtures_app.command(name="download")
def fixtures_download_cmd(
    dest: Path = typer.Option(Path("corpus"), "--dest", help="where the fixtures land"),
    revision: str | None = typer.Option(None, "--revision", help="tag, branch or commit of the dataset (default main)"),
    repo: str = typer.Option(None, "--repo", help="dataset repo id", show_default=False),
) -> None:
    """Download the source fixtures and verify every file against MANIFEST.sha256.json."""
    from neurotic_docx_bench import hub

    repo_id = repo or hub.FIXTURES_REPO
    try:
        report = hub.download_fixtures(dest, api=hub.default_api(), repo_id=repo_id, revision=revision)
    except hub.ManifestError as exc:
        console.print(f"[red]refused[/red] {exc}")
        raise typer.Exit(code=1) from exc
    console.print(f"{repo_id}@{revision or 'main'} → {dest}: {report.describe()}")


@fixtures_app.command(name="list")
def fixtures_list_cmd(
    name: str | None = typer.Argument(None, help="a fixture set (default: every set)", show_default=False),
) -> None:
    """The versioned fixture sets this package ships: hub commit, cases per test, files and bytes."""
    from neurotic_docx_bench import fixture_sets as fs
    from neurotic_docx_bench.hub_get import human

    try:
        sets = [fs.load(name)] if name else [fs.load(n) for n in fs.names()]
    except fs.FixtureSetError as exc:
        console.print(Text(str(exc)))
        raise typer.Exit(code=2) from exc
    for s in sets:
        console.print(Text(f"{s.name}: {s.repo_id}@{s.revision} {s.path}/ → {s.dest}; "
                           f"{s.files} files ({human(s.bytes)})"), soft_wrap=True)
        for test in s.tests:
            console.print(Text(f"  {test}: {s.cases.get(test, 0)} cases"))


@fixtures_app.command(name="get")
def fixtures_get_cmd(
    name: str = typer.Argument("v1", help="the fixture set (`bench fixtures list`)"),
    test: list[str] | None = typer.Option(None, "--test", help="only this test's files (repeatable)"),
    dest: Path | None = typer.Option(None, "--dest", help="where the files land (default: corpus/word)", show_default=False),
    overwrite: bool = typer.Option(False, "--overwrite", help="replace local files whose bytes differ from the set's"),
    keep_local: bool = typer.Option(False, "--keep-local", help="keep local files whose bytes differ; fetch the rest"),
    dry_run: bool = typer.Option(False, "--dry-run", help="list what would be downloaded; download and write nothing"),
    workers: int = typer.Option(8, "--workers", help="parallel downloads"),
) -> None:
    """Download a fixture set at the hub commit it is pinned to; every file is checked against the set's sha256."""
    from neurotic_docx_bench import fixture_sets as fs
    from neurotic_docx_bench import hub_get

    if overwrite and keep_local:
        console.print(Text("--overwrite and --keep-local exclude each other"))
        raise typer.Exit(code=2)
    policy = "overwrite" if overwrite else "keep-local" if keep_local else "refuse"
    try:
        report = fs.get(name, dest=dest, tests=tuple(test or ()), on_conflict=policy, dry_run=dry_run,
                        workers=workers)
    except (fs.FixtureSetError, hub_get.GetError) as exc:
        console.print(Text.assemble(("refused ", "red"), str(exc), *(f"; {n}" for n in getattr(exc, "__notes__", ()))),
                      soft_wrap=True)
        raise typer.Exit(code=1) from exc
    console.print(Text(report.describe()), soft_wrap=True)


@fixtures_app.command(name="build-set")
def fixtures_build_set_cmd(
    name: str = typer.Argument(..., help="the set to write, e.g. v1"),
    revision: str = typer.Option(..., "--revision", help="the fixtures dataset commit (40 hex) the set is pinned to"),
    word: Path = typer.Option(None, "--word", show_default=False,
                              help="the corpus folder whose tables name the files "
                                   "(default corpus/word, or corpus/word_windows with --oracle windows)"),
    oracle: str = typer.Option("mac", "--oracle",
                               help="mac: corpus/word, every test; windows: corpus/word_windows, docx_to_pdf"),
    out: Path = typer.Option(Path("src/neurotic_docx_bench/data/fixture_sets"), "--out", help="where the manifest goes"),
) -> None:
    """Rebuild a set's manifest from the corpus tables and the hub listing at --revision (maintainers)."""
    import re as _re

    from neurotic_docx_bench import fixture_sets as fs
    from neurotic_docx_bench import hub, hub_get

    if not _re.fullmatch(r"[0-9a-f]{40}", revision):
        raise typer.BadParameter("--revision must be a full commit id: a set is pinned to one commit")
    if oracle not in ("mac", "windows"):
        raise typer.BadParameter("--oracle is mac or windows")
    windows = oracle == "windows"
    path = fs.WINDOWS_PATH if windows else hub.WORD_CORPUS
    folder = word if word is not None else Path("corpus") / path
    remote = hub_get.remote_files(hub.default_api(), hub.FIXTURES_REPO, revision, path)
    listing = {f.rel: (f.size, f.blob_id or "", f.sha256) for f in remote}
    try:
        built = fs.build_windows(folder, listing) if windows else fs.build(folder, listing)
    except fs.FixtureSetError as exc:
        console.print(Text.assemble(("refused ", "red"), str(exc)), soft_wrap=True)
        raise typer.Exit(code=1) from exc
    meta = fs.FixtureSet(name=name, repo_id=hub.FIXTURES_REPO, revision=revision, path=path,
                         tests=("docx_to_pdf",) if windows else fs.TESTS,
                         about=fs.WINDOWS_ABOUT if windows
                         else "every file whose oracle Microsoft Word made, for every test")
    paths = fs.write(name, out, built, meta)
    console.print(Text(f"{len(built)} rows → {', '.join(map(str, paths))}"), soft_wrap=True)


@fixtures_app.command(name="upload")
def fixtures_upload_cmd(
    root: Path = typer.Option(Path("corpus"), "--root", help="fixture tree to upload"),
    repo: str = typer.Option(None, "--repo", help="dataset repo id", show_default=False),
    dry_run: bool = typer.Option(False, "--dry-run", help="count the files, touch nothing, call nothing"),
) -> None:
    """Write MANIFEST.sha256.json and the dataset card, then upload the whole fixture tree."""
    from neurotic_docx_bench import hub

    repo_id = repo or hub.FIXTURES_REPO
    report = hub.upload_fixtures(root, api=hub.default_api(), repo_id=repo_id, dry_run=dry_run)
    if report.dry_run:
        console.print(f"dry run: {report.n_files} files would go to {repo_id}")
        return
    if not report.verified:
        console.print(f"[red]hub copy differs[/red] for: {', '.join(report.mismatched)}")
        raise typer.Exit(code=1)
    console.print(f"uploaded {report.n_files} files to {repo_id}; hashes verified")


@results_app.command(name="upload")
def results_upload_cmd(
    root: Path = typer.Option(Path("."), "--root", help="repository root"),
    bench_version_opt: str | None = typer.Option(
        None, "--version", help="bench version folder (default: the installed package version)",
    ),
    with_outputs: bool = typer.Option(False, "--with-outputs", help="also upload the raw run outputs under runs/"),
    run_dir: list[Path] = typer.Option(
        [], "--run-dir", help="with --with-outputs: only these run folders (default: every folder under runs/)",
    ),
    prune_local: bool = typer.Option(
        False,
        "--prune-local",
        help="delete the uploaded run folders, only after every uploaded hash was read back and matched",
    ),
    repo: str = typer.Option(None, "--repo", help="dataset repo id", show_default=False),
    dry_run: bool = typer.Option(False, "--dry-run", help="stage under results/hub/ and stop"),
) -> None:
    """Stage results/, the pages, the fixtures each docset used and (optionally) run outputs; upload; verify."""
    from neurotic_docx_bench import hub

    repo_id = repo or hub.RESULTS_REPO
    report = hub.upload_results(
        root,
        api=hub.default_api(),
        repo_id=repo_id,
        version=bench_version_opt,
        with_outputs=with_outputs,
        run_dirs=run_dir or None,
        prune_local=prune_local,
        dry_run=dry_run,
    )
    if report.dry_run:
        console.print(f"dry run: {report.n_files} files staged under {report.root} for {repo_id} (v{report.version})")
        return
    if not report.verified:
        console.print(f"[red]hub copy differs[/red] for: {', '.join(report.mismatched)}; nothing pruned")
        raise typer.Exit(code=1)
    console.print(f"uploaded {report.n_files} files to {repo_id} (v{report.version}); hashes verified")
    if prune_local:
        console.print(f"pruned {len(report.pruned)} run folders" + (": " + ", ".join(str(p) for p in report.pruned) if report.pruned else ""))


hub_app = typer.Typer(
    name="hub",
    help="Ready-made downloads from the Hugging Face hub: pinned to a commit, every file hash-verified.",
    no_args_is_help=True,
)
app.add_typer(hub_app)


@hub_app.command(name="list")
def hub_list_cmd(
    sizes: bool = typer.Option(False, "--sizes", help="count the files and bytes on the hub (one listing per preset)"),
) -> None:
    """Every download preset: what it holds, where on the hub, where it lands."""
    from neurotic_docx_bench import hub, hub_get

    api = hub.default_api() if sizes else None
    for p in hub_get.PRESETS.values():
        line = Text.assemble((p.name, "bold"), f"  {p.repo_id}/{p.path} → {p.dest}")
        if api is not None:
            try:
                sha = hub_get.resolve_revision(api, p.repo_id)
                files = hub_get.remote_files(api, p.repo_id, sha, p.path, exclude=p.exclude)
            except hub_get.GetError as exc:  # a private repo without a token: say so, list the rest
                line.append(f"  (unavailable: {exc})", style="yellow")
            else:
                line.append(f"  ({len(files)} files, {hub_get.human(sum(f.size for f in files))})")
        console.print(line, soft_wrap=True)
        console.print(Text(f"    {p.about}", style="dim"), soft_wrap=True)
    console.print(Text("uv run bench hub get <preset> [--include GLOB] [--dest DIR] [--revision SHA] [--dry-run]"))


@hub_app.command(name="get")
def hub_get_cmd(
    name: str | None = typer.Argument(None, help="a preset from `bench hub list`", show_default=False),
    repo: str | None = typer.Option(None, "--repo", help="without a preset: the dataset repo id", show_default=False),
    path: str | None = typer.Option(None, "--path", help="without a preset: the folder in the repo ('' = all)", show_default=False),
    dest: Path | None = typer.Option(None, "--dest", help="where the files land (default: the preset's)", show_default=False),
    revision: str | None = typer.Option(None, "--revision", help="branch, tag or commit (default main), resolved to a commit once"),
    include: list[str] | None = typer.Option(None, "--include", help="only files matching this glob, relative to the preset's folder; fnmatch, so * also crosses / (repeatable)"),
    overwrite: bool = typer.Option(False, "--overwrite", help="replace local files whose bytes differ from the hub's"),
    keep_local: bool = typer.Option(False, "--keep-local", help="keep local files whose bytes differ; fetch the rest"),
    dry_run: bool = typer.Option(False, "--dry-run", help="list what would be downloaded; download and write nothing"),
    workers: int = typer.Option(8, "--workers", help="parallel downloads"),
) -> None:
    """Download a preset (or --repo/--path/--dest), verify every file against the hub, move it into place."""
    from neurotic_docx_bench import hub, hub_get

    if overwrite and keep_local:
        console.print(Text("--overwrite and --keep-local exclude each other"))
        raise typer.Exit(code=2)
    if name is not None:
        if repo is not None or path is not None:
            console.print(Text("give a preset name or --repo/--path, not both"))
            raise typer.Exit(code=2)
        preset = hub_get.PRESETS.get(name)
        if preset is None:
            console.print(Text(f"unknown preset {name!r}; `bench hub list` shows them"))
            raise typer.Exit(code=2)
    elif repo is not None and path is not None and dest is not None:
        preset = hub_get.Preset("custom", repo, path.strip("/"), dest, "--repo/--path")
    else:
        console.print(Text("give a preset name (see `bench hub list`), or --repo, --path and --dest"))
        raise typer.Exit(code=2)
    policy = "overwrite" if overwrite else "keep-local" if keep_local else "refuse"
    try:
        report = hub_get.get(
            preset, api=hub.default_api(), revision=revision, dest=dest, include=include or (),
            on_conflict=policy, dry_run=dry_run, workers=workers,
        )
    except hub_get.GetError as exc:
        console.print(Text.assemble(("refused ", "red"), str(exc), *(f"; {n}" for n in getattr(exc, "__notes__", ()))),
                      soft_wrap=True)
        raise typer.Exit(code=1) from exc
    except KeyboardInterrupt as exc:  # typer would exit 130 silently; the notes say what the rollback left
        console.print(Text.assemble(("stopped by Ctrl-C", "red"), *(f"; {n}" for n in getattr(exc, "__notes__", ()))),
                      soft_wrap=True)
        raise typer.Exit(code=130) from exc
    console.print(Text(report.describe()), soft_wrap=True)
    if report.kept_local:
        keep = "would keep local" if report.dry_run else "kept local"
        console.print(Text(f"{keep}: {', '.join(report.kept_local)}", style="yellow"))


cases_app = typer.Typer(
    name="cases",
    help="The legacy_cases snapshot: upload it once and record the pointer `scripts/release_views.py` downloads.",
    no_args_is_help=True,
)
app.add_typer(cases_app)


@cases_app.command(name="snapshot-upload")
def cases_snapshot_upload_cmd(
    root: Path = typer.Option(Path("."), "--root", help="repository root"),
    repo: str | None = typer.Option(
        None, "--repo", help="the results dataset repo (default: arthrod/neurotic_docx_bench)", show_default=False
    ),
    source: str | None = typer.Option(
        None,
        "--source",
        help="the pointer's source line (default: cases_adapter.from_published of the gh-pages site at its current commit)",
        show_default=False,
    ),
) -> None:
    """Upload the local legacy_cases input to inputs/legacy_cases/<sha256>.jsonl
    (content-addressed, never overwritten), verify it through the plain tree
    listing, and write/update results/legacy_cases.ref.json — the committed
    pointer a fresh clone's `scripts/release_views.py` downloads the snapshot through."""
    from neurotic_docx_bench import hub
    from neurotic_docx_bench.ledger import cases_ref

    try:
        ref, uploaded = cases_ref.snapshot_upload(
            root, repo=repo or hub.RESULTS_REPO, source=source
        )
    except cases_ref.CasesRefError as exc:
        console.print(Text.assemble(("error: ", "red"), str(exc)), soft_wrap=True)
        raise typer.Exit(code=1) from exc
    verb = "uploaded" if uploaded else "already on the hub"
    console.print(
        f"{verb}: {ref.repo}/{ref.path} ({ref.bytes} bytes), verified at {ref.revision[:12]}"
    )
    console.print(f"pointer: results/legacy_cases.ref.json (source: {ref.source})")


# --- bench sets: the fixed evaluation sets ----------------------------------

sets_app = typer.Typer(
    name="sets",
    help="The fixed evaluation sets convert_860 and redline_600: built once, committed, never redrawn.",
    no_args_is_help=True,
)
app.add_typer(sets_app)


@sets_app.command(name="build")
def sets_build_cmd(
    bench_root: Path = typer.Option(
        Path("."),
        "--bench-root",
        help="where corpus/ and results/redlines_0929_full/oracle_pdf are read for hashing "
        "(this worktree holds neither; the canonical checkout holds both); files missing "
        "there are looked up on the hub",
    ),
    out: Path = typer.Option(Path("results/sets"), "--out", help="where the three files land"),
    sample_csv: Path | None = typer.Option(
        None,
        "--sample-csv",
        help="the release sample CSV the drawn pairs come from "
        "(default: newest results/release_*_evidence/release_info/sample_redline_*.csv)",
        show_default=False,
    ),
    cases: Path | None = typer.Option(
        None,
        "--cases",
        help="jubarte.pro's cases-redline.json (default: the jubarte-app checkout)",
        show_default=False,
    ),
) -> None:
    """Build results/sets/{convert_860,redline_600}.csv and sets.json (#128, plan 7.1)."""
    from neurotic_docx_bench import fixed_sets

    try:
        report = fixed_sets.build(
            bench_root=bench_root,
            out=out,
            sample_csv=sample_csv,
            cases_json=cases or fixed_sets.CASES_PATH,
        )
    except RuntimeError as exc:
        console.print(Text.assemble(("refused ", "red"), str(exc)), soft_wrap=True)
        raise typer.Exit(code=1) from exc
    console.print(f"{report['out']}: convert_860 {report['convert_rows']} rows, "
                  f"redline_600 {report['redline_rows']} rows, seed {fixed_sets.SEED}")
    for name, counts in report["counts"].items():
        console.print(f"  {name}: " + ", ".join(f"{state} {n}" for state, n in sorted(counts.items())))
    console.print("  origins: " + ", ".join(f"{origin} {n}" for origin, n in sorted(report["origins"].items())))
    console.print("  hf rows: " + ", ".join(f"{name} {n}" for name, n in sorted(report["hf_rows"].items())))
    if report["excluded"]:
        console.print(Text(f"  excluded {len(report['excluded'])} pairs (no oracle anywhere):",
                           style="yellow"))
        for entry in report["excluded"]:
            console.print(Text(f"    {entry['key']} ({entry['origin']}): {entry['reason']}"), soft_wrap=True)


# --- bench pages: the shown-page renderer (plan 7.4, #131) --------------------

pages_app = typer.Typer(
    name="pages",
    help="Render the shown pages of a lane of PDFs: the first 12 pages at 180 DPI, "
         "16-colour lossless WebP.",
    no_args_is_help=True,
)
app.add_typer(pages_app)


@pages_app.command(name="render")
def pages_render_cmd(
    set_csv: Path = typer.Option(
        ...,
        "--set",
        help="the lane's CSV (e.g. results/sets/convert_860.csv); every row's PDF is rendered",
    ),
    column: str = typer.Option("word_pdf", "--column", help="the column holding the PDF path"),
    root: Path = typer.Option(
        Path("."),
        "--root",
        help="the bench root the column's relative paths hang off (the corpus lives there)",
    ),
    out: Path = typer.Option(..., "--out", help="where the per-case page directories go"),
    jobs: int = typer.Option(4, "--jobs", help="how many PDFs to render at once (a process pool)"),
    dpi: int = typer.Option(180, "--dpi", help="the stored resolution"),
    max_pages: int = typer.Option(12, "--max-pages", help="the page cap"),
    force: bool = typer.Option(False, "--force", help="re-render even when the input hash matches"),
) -> None:
    """Render a lane's shown pages (#131): 12 pages at 180 DPI, 16-colour lossless WebP.

    The run is resumable: a case whose render directory already holds the pages
    for this input's sha256 is skipped.
    """
    from neurotic_docx_bench.pages import render as pages_render

    try:
        report = pages_render.render_lane(
            set_csv,
            column,
            out,
            jobs,
            root=root,
            max_pages=max_pages,
            dpi=dpi,
            force=force,
        )
    except pages_render.RenderError as exc:
        console.print(Text.assemble(("error: ", "red"), str(exc)), soft_wrap=True)
        raise typer.Exit(code=1) from exc
    per_page = report.image_bytes / report.pages / 1024 if report.pages else 0.0
    console.print(
        f"{set_csv}: {report.rendered} rendered, {report.reused} reused, {report.failed} failed "
        f"({report.rows} rows, {report.pages} pages)"
    )
    console.print(
        f"  page images: {report.image_bytes / 1024 / 1024:.1f} MB ({per_page:.1f} KB/page)"
    )
    for case, message in report.errors:
        console.print(Text(f"  {case}: {message}", style="red"), soft_wrap=True)
    if report.failed:
        raise typer.Exit(code=1)


@app.command(name="release-pages")
def release_pages_cmd(
    version: str = typer.Argument(..., help="the jubarte release version, x.y.z"),
    root: Path = typer.Option(Path("."), "--root", help="the bench repository root"),
    out: Path = typer.Option(
        None,
        "--out",
        help="the staging root (default: <root>/out/release-pages/<version>)",
    ),
    kind: str = typer.Option(
        "both",
        "--kind",
        help="which fixed set to stage: convert | redline | both",
    ),
    limit: int = typer.Option(
        None,
        "--limit",
        help="stage only the first N rows of each set (the full sets by default)",
    ),
    jobs: int = typer.Option(4, "--jobs", help="how many PDFs to render at once"),
    vendor_root: Path = typer.Option(
        None,
        "--vendor-root",
        help="the root holding the vendor-refresh work directories (default: --root)",
    ),
    hf_revision: str = typer.Option(
        "main",
        "--hf-revision",
        help="the results-dataset revision the release file links resolve against",
    ),
) -> None:
    """Stage a release's shown pages and write its R2 upload plan (no upload)."""
    from neurotic_docx_bench import bench_ops_pin

    kinds: tuple[str, ...]
    if kind == "both":
        kinds = ("convert", "redline")
    elif kind in ("convert", "redline"):
        kinds = (kind,)
    else:
        raise typer.BadParameter("--kind must be convert, redline or both")
    root = root.resolve()
    out_dir = out if out is not None else root / "out" / "release-pages" / version
    if not out_dir.is_absolute():
        out_dir = root / out_dir
    vendor_dir = vendor_root
    if vendor_dir is not None and not vendor_dir.is_absolute():
        vendor_dir = root / vendor_dir
    files_base = (
        "https://huggingface.co/datasets/arthrod/neurotic_docx_bench/resolve/"
        f"{hf_revision}/"
    )

    try:
        from bench_ops import models as _contract  # noqa: F401
    except ModuleNotFoundError:
        # bench-ops is deliberately not an ndb venv dependency (#134).  The
        # command still works from the plain `uv run bench` environment: it
        # launches the same worker in the reviewed contract overlay.
        worker = [
            "uv",
            "run",
            "--with",
            bench_ops_pin.BENCH_OPS_REQUIREMENT,
            "python",
            "-m",
            "neurotic_docx_bench.release_pages_cli",
            version,
            "--root",
            str(root),
            "--out",
            str(out_dir),
            "--kind",
            kind,
            "--jobs",
            str(jobs),
            "--files-base",
            files_base,
        ]
        if limit is not None:
            worker.extend(["--limit", str(limit)])
        if vendor_dir is not None:
            worker.extend(["--vendor-root", str(vendor_dir)])
        finished = subprocess.run(worker, cwd=root, check=False)
        if finished.returncode:
            raise typer.Exit(code=finished.returncode)
        return

    from neurotic_docx_bench import release_pages

    try:
        report = release_pages.stage_release_pages(
            root,
            version,
            out=out_dir,
            files_base=files_base,
            vendor_root=vendor_dir,
            kinds=kinds,  # type: ignore[arg-type]
            limit=limit,
            jobs=jobs,
        )
    except (release_pages.ReleasePageError, RuntimeError, ValueError) as exc:
        console.print(Text.assemble(("error: ", "red"), str(exc)), soft_wrap=True)
        raise typer.Exit(code=1) from exc
    console.print(
        f"release {version}: {report.rendered} lane(s), {report.pages} shown page(s), "
        f"{report.bytes / 1024 / 1024:.1f} MB"
    )
    console.print(f"  R2 plan: {report.plan_path} ({len(report.plan)} files; nothing uploaded)")
    console.print(f"  per-page scores: {report.page_scores.get('message', 'not recorded')}")


# --- bench try: one fixture, any tool, against jubarte -----------------------

try_app = typer.Typer(
    name="try",
    help="Pick one tryout fixture (random or by name), run your tool on it, score it against Word "
    "next to jubarte's precomputed output. Nothing is written under results/.",
    no_args_is_help=True,
)
app.add_typer(try_app)


def _try_fail(message: str, code: int = 1) -> typer.Exit:
    console.print(f"[red]refused[/red] {message}")
    return typer.Exit(code=code)


def _try_candidate(
    template: str,
    fixture: Any,
    task: str,
    out_dir: Path,
    *,
    root: Path,
    renderer: str,
    label: str,
) -> tuple[Path, str, dict[str, float]]:
    """Run ``template`` for ``fixture`` and render its output; the PDF to score."""
    from neurotic_docx_bench import tryout

    ext = "pdf" if renderer == "passthrough" else "docx"
    run = tryout.run_tool(template, fixture, task, out_dir / label, root=root, ext=ext)
    rendered = tryout.render(run.output, renderer, out_dir / f"{label}_render")
    return rendered.pdf, rendered.renderer_id, {f"{label}_s": run.seconds, f"{label}_render_s": rendered.seconds}


@try_app.command(name="list")
def try_list_cmd(
    root: Path = typer.Option(Path("."), "--root", help="repository root (or a `bench try fetch` dest)"),
) -> None:
    """Print every fixture of the tryout set."""
    from neurotic_docx_bench import tryout

    try:
        tryout_set = tryout.load_set(root)
    except tryout.TryoutError as exc:
        raise _try_fail(str(exc)) from exc
    for fixture in tryout_set.fixtures:
        console.print(f"{fixture.pair_stem}  ({fixture.base} → {fixture.next})", highlight=False)
    console.print(f"{len(tryout_set.fixtures)} fixtures in {tryout_set.csv_path} (sha256 {tryout_set.sha256[:12]})")


@try_app.command(name="run")
def try_run_cmd(
    root: Path = typer.Option(Path("."), "--root", help="repository root (or a `bench try fetch` dest)"),
    random_pick: bool = typer.Option(False, "--random", help="pick a fixture at random (see --seed)"),
    seed: int | None = typer.Option(None, "--seed", help="with --random: the seed; default a fresh one, reported"),
    fixture_stem: str | None = typer.Option(None, "--fixture", help="pick this pair_stem"),
    task: str = typer.Option("redline", "--task", help="redline | convert"),
    tool: str | None = typer.Option(
        None,
        "--tool",
        help="command template: {base} {next} {out} for redline, {input} {out} for convert",
    ),
    against: str = typer.Option(
        "jubarte", "--against", help="jubarte (precomputed), another command template, or a PDF path"
    ),
    renderer: str = typer.Option(
        "passthrough", "--renderer", help="passthrough (the tool writes the PDF) | soffice | word"
    ),
    out: Path = typer.Option(Path("runs/try"), "--out", help="where the tool output and the pages go"),
    json_out: Path | None = typer.Option(None, "--json", help="write the report here"),
    dpi: int = typer.Option(144, "--dpi"),
) -> None:
    """Run one tool on one fixture and score it against Word next to jubarte."""
    from neurotic_docx_bench import tryout

    if random_pick == (fixture_stem is not None):
        raise _try_fail("pass exactly one of --random or --fixture PAIR_STEM", code=2)
    if not tool:
        raise _try_fail("--tool is required: a command template with {out}", code=2)
    if task not in tryout.TASKS:
        raise _try_fail(f"--task must be one of {', '.join(tryout.TASKS)}", code=2)
    if renderer not in tryout.RENDERERS:
        raise _try_fail(f"--renderer must be one of {', '.join(tryout.RENDERERS)}", code=2)
    try:
        tryout_set = tryout.load_set(root)
        picked = tryout.pick(tryout_set, stem=fixture_stem, seed=seed if random_pick else None)
        fixture = picked.fixture
        out_dir = out / fixture.pair_stem
        candidate, renderer_id, timings = _try_candidate(
            tool, fixture, task, out_dir, root=root, renderer=renderer, label="tool"
        )
        against_pdf: Path | None = None
        against_label: str | None = None
        if against != "jubarte":
            if "{out}" in against:
                against_pdf, _, more = _try_candidate(
                    against, fixture, task, out_dir, root=root, renderer=renderer, label="against"
                )
                timings.update(more)
                against_label = against
            else:
                against_pdf = Path(against)
                if not against_pdf.is_file():
                    raise tryout.TryoutError(
                        f"--against is neither jubarte, a template with {{out}}, nor a PDF: {against}"
                    )
        report = tryout.compare(
            tryout_set,
            fixture,
            task,
            candidate,
            out_dir / "pages",
            dpi=dpi,
            renderer_id=renderer_id,
            against_pdf=against_pdf,
            against_label=against_label,
            timings=timings,
            seed=picked.seed,
        )
    except tryout.TryoutError as exc:
        raise _try_fail(str(exc)) from exc

    table = Table(title=f"{fixture.pair_stem} · {task} · oracle {report.oracle.name}", box=box.SIMPLE)
    for column in ("candidate", "overall", "raw", "score_v2", "pages", "sha256"):
        table.add_column(column)
    for label, scores, sha in (
        ("your tool", report.tool, report.sha256["candidate"]),
        (report.against_label, report.against, report.sha256["against"]),
    ):
        v2 = scores["score_v2"]
        table.add_row(
            label,
            f"{scores['overall']:.2f}",
            f"{scores['overall_raw']:.2f}",
            "" if v2 is None else f"{float(v2):.2f}",
            f"{scores['page_count_candidate']}/{scores['page_count_oracle']}",
            sha[:12],
        )
    console.print(table)
    sign = "+" if report.delta >= 0 else ""
    console.print(
        f"delta {sign}{report.delta:.2f} points (your tool minus {report.against_label}); "
        f"renderer {report.renderer_id}, scorer {report.scorer_fingerprint}, engine {report.raster_engine}, dpi {dpi}"
    )
    if picked.seed is not None:
        console.print(f"seed {picked.seed} (pass --seed {picked.seed} to pick {fixture.pair_stem} again)")
    console.print(f"pages under {out_dir / 'pages'}")
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(report.to_dict(), indent=1))
        console.print(f"report {json_out}")


@try_app.command(name="build-set")
def try_build_set_cmd(
    root: Path = typer.Option(Path("."), "--root", help="repository root"),
    size: int = typer.Option(None, "--size", help="fixtures in the set", show_default="100"),
    seed: int = typer.Option(None, "--seed", help="sampling seed", show_default="20260927"),
    force: bool = typer.Option(False, "--force", help="rewrite an existing set"),
) -> None:
    """Draw the tryout set from the Word corpus and write corpus/tryout/tryout_100.csv."""
    from neurotic_docx_bench import tryout

    target = root / tryout.TRYOUT_DIR / tryout.SET_NAME
    if target.is_file() and not force:
        raise _try_fail(
            f"{target} exists; pass --force to rewrite it (jubarte's outputs then need regenerating)", code=2
        )
    try:
        fixtures = tryout.build_set(
            root, size=size if size is not None else tryout.SET_SIZE, seed=seed if seed is not None else tryout.SET_SEED
        )
    except tryout.TryoutError as exc:
        raise _try_fail(str(exc)) from exc
    path = tryout.write_set(root, fixtures)
    console.print(f"wrote {path}: {len(fixtures)} pairs from {tryout.CORPUS}")


@try_app.command(name="fetch")
def try_fetch_cmd(
    stem: str = typer.Argument(..., help="pair_stem of the fixture to download"),
    dest: Path = typer.Option(
        Path("tryout_dl"), "--dest", help="root to download under (then `bench try run --root DEST`)"
    ),
    repo: str = typer.Option(None, "--repo", help="dataset repo id", show_default=False),
    revision: str | None = typer.Option(None, "--revision", help="tag, branch or commit (default main)"),
) -> None:
    """Download one fixture of the tryout set (and jubarte's outputs for it), sha256-verified."""
    from neurotic_docx_bench import hub, tryout

    repo_id = repo or hub.FIXTURES_REPO
    try:
        tryout_set, fixture = tryout.fetch(repo_id, revision, stem, dest, api=hub.default_api())
    except tryout.TryoutError as exc:
        raise _try_fail(str(exc)) from exc
    console.print(
        f"{repo_id}@{revision or 'main'}: {fixture.pair_stem} → {dest} "
        f"({len(fixture.files)} files, jubarte outputs verified); {len(tryout_set.fixtures)} fixtures in the set"
    )


@try_app.command(name="remote")
def try_remote_cmd(
    tool: str = typer.Option(
        ...,
        "--tool",
        help="a known tool (jubarte, docxodus, soffice, pdftoppm, mutool, pymupdf) or a command template: "
        "{base} {next} {out} redline, {input} {out} convert, {pdf}|{input} {outdir} [{dpi}] png",
    ),
    version: str | None = typer.Option(
        None, "--version", help="jubarte only: exact version (local, else GitHub release, else crates.io); default latest"
    ),
    tasks: list[str] | None = typer.Option(None, "--task", help="redline | convert | png; default every task the tool runs"),
    seed: int | None = typer.Option(None, "--seed", help="pick seed; default a fresh one, reported"),
    language: str | None = typer.Option("en", "--language", help="docx-corpus language filter ('' for any)"),
    doc_type: str | None = typer.Option(None, "--type", help="docx-corpus document type filter (legal, forms, ...)"),
    with_sot: bool = typer.Option(False, "--with-sot", help="pick only documents (pairs) we hold Word SOT for"),
    renderer: str = typer.Option("soffice", "--renderer", help="renders both redlines: soffice | word"),
    corpus_root: Path = typer.Option(Path("corpus/word"), "--corpus-root", help="where the Word SOT lives"),
    root: Path = typer.Option(Path("."), "--root", help="repository root (docxodus runs from here)"),
    dpi: int = typer.Option(144, "--dpi"),
    json_out: Path | None = typer.Option(None, "--json", help="write the report here"),
    jsonl_out: Path | None = typer.Option(None, "--jsonl", help="append one line per task here"),
    revision: str | None = typer.Option(None, "--revision", help="docx-corpus dataset revision (default main)"),
) -> None:
    """Score a tool on random superdoc docx-corpus documents: against Word when we hold its
    output for them, else against docxodus (redline), soffice (DOCX->PDF), pdftoppm (PDF->PNG)."""
    import random as _random
    import tempfile as _tempfile

    from neurotic_docx_bench import jubarte_release, tryout_remote as tr

    if renderer not in ("soffice", "word"):
        raise _try_fail("--renderer must be soffice or word", code=2)
    try:
        the_tool = tr.make_tool(tool, root=root, version=version)
        chosen = tr.select_tasks(the_tool, tasks)
        seed = seed if seed is not None else _random.SystemRandom().randrange(1, 2**31)
        sot = tr.load_sot(corpus_root)
        need = max(tr.DOCS_NEEDED[t] for t in chosen)
        rows = tr.pick_rows(tr.load_index(revision=revision), need, seed=seed, language=language or None,
                            doc_type=doc_type, sot=sot if with_sot else None)
        with _tempfile.TemporaryDirectory(prefix="bench-try-docs.") as tmp:
            docs = [tr.download_doc(r, Path(tmp), fetch=jubarte_release.http_get) for r in rows]
            results = tr.run(the_tool, docs, sot, chosen, fallback=tr.fallback_tools(root), renderer=renderer, dpi=dpi)
    except tr.RemoteError as exc:
        raise _try_fail(str(exc)) from exc

    table = Table(title=f"{the_tool.version} · seed {seed}", box=box.SIMPLE)
    for column in ("task", "SOT", "score", "jaccard", "pages", "tool s", "note"):
        table.add_column(column)
    for r in results:
        s = r["scores"] or {}
        score = s.get("overall", s.get("pixel"))
        jac = s.get("jaccard", s.get("ink_jaccard"))
        if jac is not None and "ink_jaccard" in s:
            jac = 100.0 * float(jac)
        sot_label = f"{r['sot']['source']}" if r["sot"] else "-"
        table.add_row(
            r["task"],
            sot_label,
            "" if score is None else f"{score:.2f}",
            "" if jac is None else f"{jac:.2f}",
            f"{s['page_count_candidate']}/{s['page_count_oracle']}" if s else "",
            f"{r['seconds'].get('tool', 0):.2f}" if "tool" in r["seconds"] else "",
            r["skipped"] or r["error"] or "",
        )
    console.print(table)
    for doc in docs:
        console.print(f"{doc.id[:16]}  {doc.language}/{doc.type}  {doc.url}", highlight=False)
    console.print(f"seed {seed} (pass --seed {seed} to pick these documents again)")
    stamp = {"timestamp": datetime.now(UTC).isoformat(timespec="seconds"), "seed": seed, "renderer": renderer,
             "language": language or None, "type": doc_type, "with_sot": with_sot}
    lines = [{**stamp, **r} for r in results]
    if json_out is not None:
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(lines, indent=1))
        console.print(f"report {json_out}")
    if jsonl_out is not None:
        jsonl_out.parent.mkdir(parents=True, exist_ok=True)
        with jsonl_out.open("a") as fh:
            for line in lines:
                fh.write(json.dumps(line) + "\n")
        console.print(f"appended {len(lines)} lines to {jsonl_out}")
    if any(r["error"] for r in results):  # a skip (the tool is the SOT) is not a failure
        raise typer.Exit(code=1)


# --- bench corpus: the Word corpus under corpus/word ---------------------------

corpus_app = typer.Typer(
    name="corpus",
    help="corpus/word is the tracked source of truth. build gathers what Word produced (its working "
    "folders under --origins: word_based and its siblings, the wr09xx runs, the Word oracle renders; "
    "optionally the jubarte-first fixtures) into it: one state folder per kind of document, one naming "
    "scheme, a rename record, tables, pools, provenance and a sha256 manifest. Copies only: the origins "
    "are never moved or deleted.",
    no_args_is_help=True,
)
app.add_typer(corpus_app)


def _corpus_fail(message: str, code: int = 1) -> typer.Exit:
    console.print(f"[red]refused[/red] {message}")
    return typer.Exit(code=code)


@corpus_app.command(name="build")
def corpus_build_cmd(
    origins: Path = typer.Option(..., "--origins", help="the folder holding Word's working folders (word_based, wr0926, ...)"),
    dest: Path = typer.Option(Path("corpus/word"), "--dest", help="where the corpus goes"),
    fixtures: Path | None = typer.Option(
        None, "--fixtures", help="the jubarte-first _fixtures folder; without it the fixtures sets are skipped"
    ),
    only: list[str] = typer.Option([], "--only", help="build these sets only (repeatable)"),
    force: bool = typer.Option(False, "--force", help="replace a destination file whose bytes differ"),
    dry_run: bool = typer.Option(False, "--dry-run", help="plan and report; copy nothing"),
) -> None:
    """Copy the Word sets into --dest and write their tables, pools, notices, provenance and manifest."""
    from neurotic_docx_bench import word_corpus

    target = dest
    try:
        report = word_corpus.build(
            origins, target, fixtures=fixtures, only=tuple(only) or None, force=force, dry_run=dry_run
        )
    except word_corpus.CorpusError as exc:
        raise _corpus_fail(str(exc)) from exc
    for name, s in report.plan.sets.items():
        line = f"{name}: {len(s.documents)} documents, {len(s.comparisons)} comparisons"
        if s.absent:
            line += f"; {len(s.absent)} without a Word PDF (left out)"
        if s.superseded:
            line += f"; {len(s.superseded)} whose render of this set went to pdf_prior"
        if s.redundant:
            line += f"; {len(s.redundant)} further renders of bytes that already had two (not copied)"
        if s.filled:
            line += f"; {len(s.filled)} filled from a fallback folder"
        if s.orphans:
            line += f"; {len(s.orphans)} PDFs whose docx is gone (not copied)"
        if s.unresolved:
            line += f"; {len(s.unresolved)} compares whose base/next are unknown (left out)"
        if s.refused:
            line += f"; {len(s.refused)} PDFs not produced by Word (left out)"
        if s.excluded:
            line += "; excluded " + ", ".join(f"{k} {len(v)}" for k, v in s.excluded.items())
        console.print(line, highlight=False)
    if report.plan.skipped:
        console.print(
            f"skipped for want of --fixtures: {', '.join(report.plan.skipped)}", highlight=False
        )
    prefix = "would have " if dry_run else ""
    console.print(f"{prefix}{report.describe()} under {target}", highlight=False)


@corpus_app.command(name="libreoffice")
def corpus_libreoffice_cmd(
    origins: Path = typer.Option(..., "--origins", help="the folder holding Word's working folders and their LibreOffice renders"),
    dest: Path = typer.Option(Path("corpus/libreoffice"), "--dest", help="where the LibreOffice corpus goes"),
    word: Path = typer.Option(Path("corpus/word"), "--word", help="the built Word corpus"),
    dry_run: bool = typer.Option(False, "--dry-run", help="plan and report; copy nothing"),
) -> None:
    """File the LibreOffice renders the bench used as oracles under their Word stems, with word_map.csv."""
    from neurotic_docx_bench import libreoffice_corpus

    try:
        plan_ = libreoffice_corpus.build(origins, dest, word=word, dry_run=dry_run)
    except libreoffice_corpus.LibreofficeCorpusError as exc:
        raise _corpus_fail(str(exc)) from exc
    for name, s in plan_.sets.items():
        with_pdf = sum(1 for e in s.entries if e.word_pdf)
        console.print(
            f"{name}: {len(s.entries)} renders, {with_pdf} with a Word PDF; unmatched {len(s.unmatched)}, "
            f"refused {len(s.refused)}, redundant {len(s.redundant)}",
            highlight=False,
        )


@corpus_app.command(name="actions")
def corpus_actions_cmd(
    root: Path = typer.Option(Path("."), "--root", help="origin paths in accept_all.csv / reject_all.csv are recorded relative to it"),
    dest: Path = typer.Option(Path("corpus/word"), "--dest", help="the built Word corpus"),
    accept_out: Path = typer.Option(..., "--accept-out", help="word_pdf.py --accept-all output folder"),
    reject_out: Path = typer.Option(..., "--reject-out", help="word_pdf.py --reject-all output folder"),
) -> None:
    """File Word's Accept All / Reject All of the split comparisons under their pair keys."""
    from neurotic_docx_bench import word_actions

    try:
        counts = word_actions.build(root, dest, {"accept_all": accept_out, "reject_all": reject_out})
    except word_actions.WordActionsError as exc:
        raise _corpus_fail(str(exc)) from exc
    for action, c in counts.items():
        console.print(f"{action}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())), highlight=False)


@corpus_app.command(name="stage")
def corpus_stage_cmd(
    list_csv: Path = typer.Argument(..., help="a pool table with docx/pdf columns (corpus/word/pools/*.csv)"),
    out: Path = typer.Argument(..., help="working folder; files land in <out>/docx and <out>/pdf"),
) -> None:
    """Clone the documents a pool table names into a working folder (a list made a folder, when needed)."""
    from neurotic_docx_bench.word_corpus import stage_list

    console.print(f"staged {stage_list(list_csv, out)} docx into {out}", highlight=False)


@corpus_app.command(name="check")
def corpus_check_cmd(
    dest: Path = typer.Option(Path("corpus/word"), "--dest", help="the built Word corpus"),
) -> None:
    """Verify every file of the Word corpus against its manifest (exit 1 on drift)."""
    from neurotic_docx_bench import word_corpus

    try:
        report = word_corpus.check(dest)
    except word_corpus.CorpusError as exc:
        raise _corpus_fail(str(exc)) from exc
    console.print(report.describe(), highlight=False)
    if not report.ok:
        raise typer.Exit(code=1)


@corpus_app.command(name="list")
def corpus_list_cmd(
    dest: Path = typer.Option(Path("corpus/word"), "--dest", help="the built Word corpus"),
) -> None:
    """Print the sets of the Word corpus with their counts and docset ids."""
    from neurotic_docx_bench import word_corpus

    rows = word_corpus.summary(dest)
    if not rows:
        raise _corpus_fail(f"no corpus under {dest}; run `bench corpus build` first")
    for row in rows:
        console.print(
            f"{row['name']}  {row['documents']} documents, {row['comparisons']} comparisons  "
            f"id {row['docset_id']}; absent {row['absent']}, superseded {row['superseded']}, "
            f"filled {row['filled']}, orphans {row['orphans']}, unresolved {row['unresolved']}, "
            f"excluded {row['excluded']}, refused {row['refused']}",
            highlight=False,
        )


if __name__ == "__main__":
    app()
