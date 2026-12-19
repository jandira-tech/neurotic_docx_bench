from enum import Enum
from pathlib import Path

import typer

from . import fixtures

CORPUS = Path("corpus/bombs")

app = typer.Typer(name="bombs", help="Build and run the hostile DOCX (bomb) benchmark.", no_args_is_help=True)


class Operation(str, Enum):
    convert = "convert"
    redline = "redline"


@app.command()
def build() -> None:
    """Build every control and hostile package into corpus/bombs and verify it against the pinned manifest."""
    fixtures.build(CORPUS)
    fixtures.verify(CORPUS)
    typer.echo(f"Built and verified {len(fixtures.CASES)} packages in {CORPUS}")


@app.command()
def verify() -> None:
    """Check every package and member against the recorded edition."""
    fixtures.verify(CORPUS)
    typer.echo(f"Verified {len(fixtures.CASES)} packages")


SMOKE_LANES = {"reference", "jubarte-0.21.0", "jubarte-0.21.0-cli"}
SMOKE_MAX_INFLATED = 16 << 20


@app.command()
def run(lane: str = typer.Option(...), case: str | None = typer.Option(None, help="One case id, or several, comma-separated"),
        family: str | None = typer.Option(None, help="Only cases of this family, e.g. historical"),
        op: Operation | None = None, wall_s: float = typer.Option(300, min=0.001),
        rss_mib: int = typer.Option(6144, min=1), allow_word: bool = False, smoke: bool = False) -> None:
    """Run one lane on selected cases, one disposable worker per case and direction."""
    from .fixtures import HARNESS, pins
    from .runner import CASES, attempt, directions, lanes

    selected = [r for r in lanes() if r["lane"] == lane and (op is None or r["track"] == op.value)]
    if not selected:
        raise typer.BadParameter("unknown lane/operation")
    chosen = case.split(",") if case else [c for c in CASES if CASES[c].family != HARNESS]
    unknown = [c for c in chosen if c not in CASES]
    if unknown:
        raise typer.BadParameter(f"unknown cases {unknown}; runnable: {', '.join(CASES)}")
    if family:
        chosen = [c for c in chosen if CASES[c].family == family or c in {"C0", "C1"}]
    if smoke:
        big = [c for c in chosen if pins()[c]["inflated_bytes"] > SMOKE_MAX_INFLATED or c.startswith("Z")]
        if lane not in SMOKE_LANES or not case or big:
            raise typer.BadParameter("smoke needs a smoke lane and named small cases (no Z*, at most 16 MiB inflated)")
        wall_s, rss_mib = min(wall_s, 60), min(rss_mib, 1024)
    for adapter in selected:
        for cid in chosen:
            for d in directions(adapter["track"]):
                row = attempt(adapter, cid, d, wall_s=wall_s, rss_bytes=rss_mib << 20,
                              allow_word=allow_word, smoke=smoke)
                flags = [f for f in ("egress", "escape", "leak", "expanded") if row.get(f)]
                typer.echo(f"{lane} {cid} {d}  {row['outcome']}" + (f"  FLAGS {flags}" if flags else ""))
    if smoke:
        report()


@app.command()
def report() -> None:
    """Regenerate the control matrix and JSON scores from the attempt store."""
    from .report import report as write_report
    from .runner import STORE

    data = write_report()
    typer.echo(f"{data['attempts']} attempts in {STORE}/RESULTS.md")
