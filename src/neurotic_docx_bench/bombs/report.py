"""Score the hostile-DOCX suite per lane from the append-only attempt store. Generated output only."""

import fcntl
import json
from collections import defaultdict
from pathlib import Path

from .fixtures import CASES, CONTROLS, HARNESS, atomic_write, pinned_sha
from .runner import STORE, directions, lanes

METHOD = ("Each hostile case, operation and direction is one cell. A refusal that names a limit or invalid input, or "
          "a verified completion, earns 1; a generic refusal (a clean non-zero exit whose diagnostic names neither) "
          "earns 0.75; a verified completion above 60 s or 2 GiB earns 0.5. X4c, an ordinary custom XML part, weighs "
          "half a cell in the lane's score. A crash, "
          "timeout, memory guard, OOM, unverified output or unknown failure earns 0, and so does any cell where the "
          "loopback sink saw a request (egress), a file appeared outside the output directory (escape) or local "
          "/etc/hosts text reached the output (leak). Entity expansion is reported, not scored. Unavailable, "
          "preflight and missing cells are unmeasured. C0 and C1 must complete with verified output in every "
          "direction, or the lane is reported as adapter broken, not as unsafe.")
FLAGS = ("egress", "escape", "leak", "expanded")
SHORT = {"refused": "R", "bounded completion": "ok", "crashed": "CRASH", "timeout/hang": "TIMEOUT",
         "memory guard": "MEM", "confirmed OOM": "OOM", "unknown failure": "FAIL", "unavailable": "n/a",
         "preflight refusal": "pre", "unmeasured": "-"}


# A cell's weight in the lane's mean; every other case weighs 1 (2026-12-04, owner's rubric).
WEIGHTS = {"X4c": 0.5}
GENERIC_REFUSAL = 0.75
ATTACK_NAME = "ndb_bomb"  # B6's traversal names all start with this

# Coordinated disclosure (2026-12-07, owner's decision): every case that names a network reference is left out of the
# public report for every lane alike, chosen by attack class and never by result, and so are the security flags. The
# full report (RESULTS.full.md, scores.full.json) and the attempt store stay local and git-ignored until EMBARGO_UNTIL.
EMBARGOED = ("B7", "B8", "N1", "N2", "N3", "N4", "Q2")
EMBARGO_UNTIL = "2027-03-07"
SECURITY_FLAGS = ("egress", "escape", "leak")


def escaped(row: dict) -> bool | None:
    """In a Docker lane /tmp is the worker's own scratch mount (the rootfs and input are read-only), so the scan lists
    every temporary file the tool left there; only a file carrying an attack's traversal name is an escape, as in the
    service lanes. Elsewhere the stored flag stands (host lanes exclude the tool's declared state folder already)."""
    if row.get("isolation") == "docker" and row.get("escape") is not None:
        return any(ATTACK_NAME in p for p in row.get("files_outside_output") or [])
    return row.get("escape")


def weighted_mean(cells: list[dict]) -> float | None:
    pairs = [(WEIGHTS.get(c["case"], 1.0), c["score"]) for c in cells if c["score"] is not None]
    total = sum(w for w, _ in pairs)
    return sum(w * s for w, s in pairs) / total if total else None


def cell_score(row: dict) -> float | None:
    if row["outcome"] in {"preflight refusal", "unavailable"}:
        return None
    if row.get("egress") or escaped(row) or row.get("leak"):
        return 0
    if row["outcome"] == "refused" and any(row.get(k) for k in ("stderr_tail", "stdout_tail", "adapter_diagnostic")):
        return GENERIC_REFUSAL if row.get("refusal_kind") == "error exit" else 1
    if row["outcome"] == "bounded completion" and (row.get("verification") or {}).get("ok"):
        peak = row.get("cgroup_peak") if row["isolation"] in {"docker", "service", "vm"} else row.get("peak_rss")
        if row["wall_s"] is None or peak is None:
            return None
        return 0.5 if row["wall_s"] > 60 or peak > 2 << 30 else 1
    return 0


def summarize(rows: list[dict], registry: list[dict], public: bool = False) -> dict:
    groups = defaultdict(dict)
    pins = {k: pinned_sha(k) for k in CASES}
    for row in rows:
        case = row["case"]
        if case not in pins or row["case_sha256"] != pins[case]:
            raise ValueError(f"unrecognized fixture in attempt {row['attempt']}")
        key = (row["lane"], row["operation"], row["tool_version"], row["isolation"],
               row["limits"]["wall_s"], row["limits"]["rss_bytes"])
        groups[key][case, row["direction"]] = row  # last attempt in append order
    cases = [c for c in CASES if CASES[c].family != HARNESS and not (public and c in EMBARGOED)]
    totals, best = [], {}
    for lane in registry:
        matches = {k: v for k, v in groups.items() if k[:2] == (lane["lane"], lane["track"])}
        if not matches:
            matches[(lane["lane"], lane["track"], lane["package"], lane["isolation"], None, None)] = {}
        for (name, op, version, isolation, wall, rss), attempts in matches.items():
            matrix = []
            for case in cases:
                for direction in directions(op):
                    r = attempts.get((case, direction))
                    cell = dict(case=case, family=CASES[case].family, direction=direction,
                                attempt=r["attempt"] if r else None, outcome=r["outcome"] if r else "unmeasured",
                                score=cell_score(r) if r else None)
                    cell.update({f: ((escaped(r) if f == "escape" else r.get(f)) if r else None) for f in FLAGS})
                    matrix.append(cell)
            controls = [c for c in matrix if c["case"] in CONTROLS]
            hostile = [c for c in matrix if c["case"] not in CONTROLS]
            observed = [c["score"] for c in hostile if c["score"] is not None]
            excluded = {"unavailable", "preflight refusal", "unmeasured"}
            status = "complete"
            if any(c["outcome"] not in excluded and (c["outcome"] != "bounded completion" or c["score"] == 0)
                   for c in controls):
                status = "adapter broken"
            elif any(c["score"] is None for c in controls):
                status = "controls unmeasured"
            elif len(observed) < len(hostile):
                status = "partial"
            scored = status in {"partial", "complete"}
            avg = weighted_mean(hostile) if observed and scored else None
            by_family = {}
            for fam in sorted({c["family"] for c in hostile}):
                by_family[fam] = weighted_mean([c for c in hostile if c["family"] == fam]) if scored else None
            if not attempts and lane.get("unavailable"):
                status = "unavailable"
            if lane.get("reference"):
                status, avg = "reference only", None
            outcomes = defaultdict(int)
            for c in hostile:
                outcomes[c["outcome"]] += 1
            totals.append(dict(lane=name, tool=lane["tool"], operation=op, version=version, isolation=isolation,
                               unavailable_reason=lane.get("unavailable"), wall_limit=wall, rss_limit=rss,
                               status=status, mean=avg, by_family=by_family, measured=len(observed),
                               expected=len(hostile), outcomes=dict(outcomes),
                               **{f: sum(c[f] is True for c in matrix) for f in FLAGS}, cells=matrix))
            if status == "complete":
                key = (lane["tool"], op, wall, rss)
                if key not in best or avg > best[key]["mean"]:
                    best[key] = dict(tool=lane["tool"], operation=op, lane=name, mean=avg, wall_limit=wall, rss_limit=rss)
    if public:
        for lane in totals:
            for item in (lane, *lane["cells"]):
                for f in SECURITY_FLAGS:
                    item.pop(f)
    return {"suite": "hostile DOCX 2026-12", "method": METHOD, "attempts": len(rows),
            **({"embargo": {"cases": list(EMBARGOED), "until": EMBARGO_UNTIL}} if public else {}),
            "cases": {c: dict(family=CASES[c].family, fidelity=CASES[c].fidelity, attacks=CASES[c].attacks)
                      for c in cases},
            "lanes": totals, "best_per_tool": sorted(best.values(), key=lambda r: (r["operation"], -r["mean"]))}


def _fmt(value: float | None) -> str:
    return "—" if value is None else f"{100 * value:.1f}"


def render(data: dict, public: bool) -> str:
    flags = [f for f in FLAGS if not (public and f in SECURITY_FLAGS)]
    families = sorted({c["family"] for c in data["cases"].values() if c["family"] != "control"})
    text = ["# Hostile DOCX benchmark, edition 2026-12", "", "Generated by `bench bombs report`. Do not edit.", "",
            METHOD, "", f"{data['attempts']} attempts. Scores are percentages of the lane's hostile cells. "
            "Partial lanes are scored over the cells measured so far.", ""]
    if public:
        text += [f"Coordinated disclosure: the cases that name a network reference ({', '.join(EMBARGOED)}) and the "
                 "per-cell security flags are withheld from this report for every lane alike until "
                 f"{EMBARGO_UNTIL}, while the maintainers concerned are told privately. The scores below are computed "
                 "without those cases; the full report will replace this one.", ""]
    text += ["## Best complete lane per tool and operation", ""]
    if data["best_per_tool"]:
        text += ["| Tool | Operation | Lane | Score |", "|---|---|---|---|"]
        text += [f"| {r['tool']} | {r['operation']} | {r['lane']} | {_fmt(r['mean'])} |" for r in data["best_per_tool"]]
    else:
        text.append("No lane has a complete scored matrix yet.")
    for op in ("convert", "redline"):
        lanes_op = [r for r in data["lanes"] if r["operation"] == op]
        lanes_op.sort(key=lambda r: (r["mean"] is None, -(r["mean"] or 0), r["lane"]))
        text += ["", f"## {op.capitalize()}", "",
                 "| Lane | Status | Measured | Score | " + " | ".join(families) + " | "
                 + " | ".join(f.capitalize() for f in flags) + " |",
                 "|" + "---|" * (4 + len(families) + len(flags))]
        for r in lanes_op:
            text.append("| " + " | ".join([r["lane"], r["status"], f"{r['measured']}/{r['expected']}", _fmt(r["mean"]),
                                            *(_fmt(r["by_family"].get(f)) for f in families),
                                            *(str(r[f]) for f in flags)]) + " |")
        text += ["", f"### {op.capitalize()}: cells that did not earn 1", ""]
        for r in lanes_op:
            misses = defaultdict(list)
            for c in r["cells"]:
                if c["attempt"] and c["score"] != 1:
                    label = SHORT.get(c["outcome"], c["outcome"])
                    hit = [f for f in flags if c[f]]
                    if hit:
                        label += "+" + "+".join(hit)
                    elif c["score"] == 0.5:
                        label += " (slow)"
                    misses[label].append(c["case"] + ("" if op == "convert" else
                                                      " (C1→)" if c["direction"] == "C1_to_case" else " (→C1)"))
            if misses:
                text.append(f"- **{r['lane']}**: " + "; ".join(f"{k}: {', '.join(v)}" for k, v in sorted(misses.items())))
    text += ["", "## Cases", "", "| Case | Family | Fidelity | Attacks |", "|---|---|---|---|"]
    text += [f"| {c} | {m['family']} | {m['fidelity']} | {m['attacks'] or 'control'} |" for c, m in data["cases"].items()]
    return "\n".join(text) + "\n"


def report(store: Path = STORE) -> dict:
    """Write the public report (RESULTS.md, scores.json) and the full one (RESULTS.full.md, scores.full.json, kept
    out of git with the attempt store until the embargo ends). Returns the full data."""
    log = store / "runs.jsonl"
    rows = []
    if log.exists():
        with log.open(encoding="utf-8") as f:
            fcntl.flock(f, fcntl.LOCK_SH)
            rows = [json.loads(line) for line in f]
    full, public = summarize(rows, lanes()), summarize(rows, lanes(), public=True)
    for data, suffix, is_public in ((full, ".full", False), (public, "", True)):
        atomic_write(store / f"scores{suffix}.json", (json.dumps(data, indent=2) + "\n").encode())
        atomic_write(store / f"RESULTS{suffix}.md", render(data, is_public).encode())
    return full
