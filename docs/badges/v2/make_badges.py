#!/usr/bin/env python3
"""Generator for the neurotic_docx_bench v2 badge set (python3, stdlib only).

Every file in docs/badges/v2/ except this script is produced here; do not hand-edit SVGs.

Usage
-----
  python3 make_badges.py                        # regenerate every v2 file in place
                                                #   (awards carry the WINNER placeholder)
  python3 make_badges.py award 2 "docxodus"     # one award badge for a winner -> stdout
  python3 make_badges.py award 2 "docxodus" -o award-02-js-redline.svg
  python3 make_badges.py awards "docxodus" -d out/   # all ten awards for one name
  python3 make_badges.py stars redline 3 -o x.svg    # track: pdf | redline, 1..3 stars
  python3 make_badges.py list                   # list award numbers / labels

Geometry rules (shared by every badge)
--------------------------------------
* Text is monospace with SVG textLength locked to a fixed advance per character
  (11px -> 6.6px, 10px -> 6.0px, 9px -> 5.4px), so no font can make text clip.
* Single-line shields are 20px tall (baseline 13.5); cards are 28px (baseline 16.5)
  or 36px (two rows). Baselines sit on .5 so 1px decorations land on whole pixels.
* All strikethrough / underline strokes are 1px: strike = baseline-3 (lowercase
  x-height middle); double underline = baseline+2 and baseline+4; legal double
  strike = baseline-4 and baseline-2.
* Corner radius: 3px for 20px shields and inner pills, 4px for cards, 10px for pills.

Award width formula (documented contract)
-----------------------------------------
  n       = max(len(name), 6)                       # characters in the winner name
  right   = ceil(24 + 6.6 * n)                      # winner segment, 12px padding each side
  middle  = ceil(20 + max(6.6 * (8 + len(label)),   # "nominee " + short label (11px)
                          5.4 * 29))                # "neurotic_docx_bench · 2026-12" (9px)
  width   = 36 + middle + right                     # 36 = trophy medallion
A 22-character name gives right = 170px. Longer names still render (the badge just
grows); a warning is printed.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono','Liberation Mono',monospace"
CW = {11: 6.6, 10: 6.0, 9: 5.4}  # locked advance per character, by font size
BENCH = "neurotic_docx_bench"
EDITION = "2026-12"
PLACEHOLDER = "WINNER"
MAX_NAME = 22
RAW = "https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/"
SITE = "https://jandira-tech.github.io/neurotic_docx_bench/"

# palette ---------------------------------------------------------------------
INK = "#1f2328"        # GitHub fg
SLATE = "#444c56"      # shield label segment
BLUE = "#0969da"       # Word-ish insertion blue (light)
RED = "#cf222e"        # deletion red (light)
GREEN = "#1a7f37"      # legal insertion green
GOLD = "#f2cc60"       # award / star accent (on dark)
GOLD_MED = "#e3b341"   # medallion fill
GOLD_DK = "#7d4e00"    # gold text on cream
GOLD_RULE = "#bf8700"  # gold underline on cream
NAVY = "#0a3069"       # star segment


# primitives ------------------------------------------------------------------
def f(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def tw(s: str, size: int = 11) -> float:
    return len(s) * CW[size]


def text(x, y, s, fill, size=11, bold=False, extra=""):
    a = f'x="{f(x)}" y="{f(y)}" fill="{fill}"'
    if size != 11:
        a += f' font-size="{size}"'
    if bold:
        a += ' font-weight="700"'
    return f'<text {a} textLength="{f(tw(s, size))}"{extra}>{escape(s)}</text>'


def rules(color, segs, extra=""):
    """1px horizontal decorations; segs = [(x, y, w)], y should be on .5."""
    d = "".join(f"M{f(x)} {f(y)}h{f(w)}" for x, y, w in segs)
    return f'<path d="{d}" stroke="{color}" fill="none"{extra}/>'


def seg(x, y, w, h, fill, rl=0, rr=0):
    """Filled rectangle with optional rounded left (rl) / right (rr) corners."""
    d = f"M{f(x + rl)} {f(y)}h{f(w - rl - rr)}"
    d += f"a{rr} {rr} 0 0 1 {rr} {rr}v{f(h - 2 * rr)}a{rr} {rr} 0 0 1 -{rr} {rr}" if rr else f"v{f(h)}"
    d += f"h{f(-(w - rl - rr))}"
    d += f"a{rl} {rl} 0 0 1 -{rl} -{rl}v{f(-(h - 2 * rl))}a{rl} {rl} 0 0 1 {rl} -{rl}" if rl else f"v{f(-h)}"
    return f'<path d="{d}z" fill="{fill}"/>'


def frame(w, h, r, fill, stroke):
    return f'<rect x=".5" y=".5" width="{f(w - 1)}" height="{f(h - 1)}" rx="{f(r - .5)}" fill="{fill}" stroke="{stroke}"/>'


def svg(w, h, title, body):
    w, h = int(math.ceil(w)), int(h)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
        f'role="img" aria-label="{escape(title, {chr(34): "&quot;"})}" font-family="{FONT}" font-size="11">\n'
        f"<title>{escape(title)}</title>\n" + "\n".join(body) + "\n</svg>\n"
    )


# benched family --------------------------------------------------------------
def benched_shield():
    L, R, b = BENCH, "BENCHED!", 13.5
    wl, wr = math.ceil(tw(L) + 16), math.ceil(tw(R) + 18)
    xl, xr = (wl - tw(L)) / 2, wl + (wr - tw(R)) / 2
    return svg(wl + wr, 20, f"{BENCH}: BENCHED!", [
        seg(0, 0, wl, 20, SLATE, rl=3), seg(wl, 0, wr, 20, BLUE, rr=3),
        text(xl, b, L, "#fff"),
        text(xr, b, R, "#fff", bold=True),
        rules("#fff", [(xr, b + 2, tw(R)), (xr, b + 4, tw(R))]),
    ])


def benched_pill():
    L, R, b = BENCH, "BENCHED!", 13.5
    wl, wr = math.ceil(10 + tw(L) + 8), math.ceil(8 + tw(R) + 11)
    W = wl + wr
    xr = wl + 8
    return svg(W, 20, f"{BENCH}: BENCHED!", [
        frame(W, 20, 10, "#fff", "#d0d7de"),
        seg(wl, 0, wr, 20, BLUE, rr=10),
        text(10, b, L, INK, bold=True),
        text(xr, b, R, "#fff", bold=True),
        rules("#fff", [(xr, b + 2, tw(R)), (xr, b + 4, tw(R))]),
    ])


INLINE_THEMES = {
    "light": dict(bg="#fffdf8", border="#d0d7de", bar=RED, dele=RED, ins=BLUE, ink=INK,
                  div="#d8dee4", pill="#ddf4ff", pill_stroke="#54aeff", pill_ink=BLUE),
    "dark": dict(bg="#161b22", border="#3d444d", bar="#ff7b72", dele="#ff7b72", ins="#58a6ff",
                 ink="#e6edf3", div="#3d444d", pill="#0c2d6b", pill_stroke="#1f6feb", pill_ink="#79c0ff"),
}


def _pill(x, b, s, fill, stroke, ink, double_under=True, rx=3):
    """Inner pill on a 28px card: y 4.5..23.5, text padded 9px each side. Returns (svg, width)."""
    pw = math.ceil(tw(s) + 18)
    out = [f'<rect x="{f(x + .5)}" y="4.5" width="{pw - 1}" height="19" rx="{rx}" fill="{fill}" stroke="{stroke}"/>',
           text(x + 9, b, s, ink, bold=True)]
    if double_under:
        out.append(rules(ink, [(x + 9, b + 2, tw(s)), (x + 9, b + 4, tw(s))]))
    return out, pw


def benched_inline(theme):
    c, b, x = INLINE_THEMES[theme], 16.5, 14
    body = ['<rect x="6" y="6" width="2" height="16" rx="1" fill="%s"/>' % c["bar"]]
    body += [text(x, b, "chill", c["dele"]), rules(c["dele"], [(x - 1, b - 3, tw("chill") + 2)])]
    x += tw("chill ")
    body += [text(x, b, "neurotic", c["ins"], bold=True),
             rules(c["ins"], [(x, b + 2, tw("neurotic")), (x, b + 4, tw("neurotic"))])]
    x += tw("neurotic")
    body.append(text(x, b, "_docx_bench", c["ink"], bold=True))
    xd = math.floor(x + tw("_docx_bench") + 10) + .5
    body.append(f'<path d="M{f(xd)} 6v16" stroke="{c["div"]}"/>')
    pill, pw = _pill(xd + 9.5, b, "BENCHED!", c["pill"], c["pill_stroke"], c["pill_ink"])
    W = xd + 9.5 + pw + 5
    return svg(W, 28, f"chill → {BENCH} | BENCHED! ({theme})",
               [frame(math.ceil(W), 28, 4, c["bg"], c["border"])] + body + pill)


def benched_legal():
    b, x = 16.5, 14
    body = [f'<path d="M5.5 6v16M8.5 6v16" stroke="{RED}"/>',
            text(x, b, "§", "#6e7781")]
    x += tw("§ ")
    body += [text(x, b, "chill", RED), rules(RED, [(x - 1, b - 4, tw("chill") + 2), (x - 1, b - 2, tw("chill") + 2)])]
    x += tw("chill ")
    body.append(text(x, b, BENCH, INK, bold=True))
    xd = math.floor(x + tw(BENCH) + 10) + .5
    body.append(f'<path d="M{f(xd)} 6v16M{f(xd + 3)} 6v16" stroke="#c8c1b4"/>')
    pill, pw = _pill(xd + 12.5, b, "BENCHED!", "#dafbe1", "#4ac26b", GREEN)
    W = xd + 12.5 + pw + 5
    return svg(W, 28, f"§ chill → {BENCH} | BENCHED! (legal blackline)",
               [frame(math.ceil(W), 28, 4, "#fbf9f4", "#c8c1b4")] + body + pill)


def benched_wml():
    S, b1, b2 = 10, 13.5, 26.5
    red, blue, ink = "#ff7b72", "#79c0ff", "#e6edf3"
    dim = ' fill-opacity=".7"'
    body = ['<rect x="6" y="6" width="2" height="24" rx="1" fill="%s"/>' % red]
    x = 14
    for s, col, bold, deco in (("<w:del>", red, False, None), ("chill", red, True, "strike"), ("</w:del>", red, False, None)):
        body.append(text(x, b1, s, col, S, bold, "" if bold else dim))
        if deco:
            body.append(rules(red, [(x - 1, b1 - 3, tw(s, S) + 2)]))
        x += tw(s, S)
    x = 14
    for s, col, bold, deco in (("<w:ins>", blue, False, None), ("neurotic", blue, True, "ins"),
                               ("</w:ins>", blue, False, None), ("_docx_bench", ink, True, None)):
        body.append(text(x, b2, s, col, S, bold, "" if (bold or col == ink) else dim))
        if deco:
            body.append(rules(blue, [(x, b2 + 2, tw(s, S)), (x, b2 + 4, tw(s, S))]))
        x += tw(s, S)
    xd = math.floor(x + 10) + .5
    body.append(f'<path d="M{f(xd)} 6v24" stroke="#3d444d"/>')
    px, bp = xd + 9.5, 19.5
    parts = ("<w:ins>", "BENCHED!", "</w:ins>")
    pw = math.ceil(tw("".join(parts), S) + 18)
    body.append(f'<rect x="{f(px + .5)}" y="8.5" width="{pw - 1}" height="19" rx="3" fill="#0c2d6b" stroke="#1f6feb"/>')
    x = px + 9
    for s in parts:
        bold = s == "BENCHED!"
        body.append(text(x, bp, s, blue, S, bold, "" if bold else dim))
        if bold:
            body.append(rules(blue, [(x, bp + 2, tw(s, S)), (x, bp + 4, tw(s, S))]))
        x += tw(s, S)
    W = px + pw + 6
    return svg(W, 36, f"<w:del>chill</w:del> <w:ins>neurotic</w:ins>_docx_bench | <w:ins>BENCHED!</w:ins>",
               [frame(math.ceil(W), 36, 4, "#161b22", "#3d444d")] + body)


BENCHED = [
    ("benched-shield.svg", benched_shield, "Classic 20px shield: slate label, Word-blue `BENCHED!` with white double underline."),
    ("benched-inline-light.svg", lambda: benched_inline("light"), "28px paper card: red-struck `chill` → blue double-underlined `neurotic`_docx_bench, blue `BENCHED!` pill."),
    ("benched-inline-dark.svg", lambda: benched_inline("dark"), "Same inline swap on a GitHub-dark card (`#161b22`), coral deletion, sky-blue insertion."),
    ("benched-legal.svg", benched_legal, "Court blackline: double change bars, `§`, double-struck `chill`, green double-underlined `BENCHED!`."),
    ("benched-wml.svg", benched_wml, "36px two-line WordprocessingML: `<w:del>chill</w:del>` / `<w:ins>neurotic</w:ins>_docx_bench`."),
    ("benched-pill.svg", benched_pill, "Minimal 20px pill: white `neurotic_docx_bench`, blue rounded `BENCHED!` end."),
]


# awards ----------------------------------------------------------------------
AWARDS = [  # (n, slug, full category, short label)
    (1, "pdf-conversion", "Best DOCX→PDF conversion", "Best PDF conversion"),
    (2, "js-redline", "Best redline, JS/TS", "Best JS/TS redline"),
    (3, "browser-conversion", "Best in-browser conversion, JS/TS", "Best browser conversion"),
    (4, "browser-redline", "Best in-browser redline", "Best browser redline"),
    (5, "python", "Best Python", "Best Python"),
    (6, "rust", "Best native Rust", "Best Rust"),
    (7, "wasm-pdf", "Best WASM conversion", "Best WASM PDF"),
    (8, "node-pdf", "Best Node conversion, JS/TS", "Best Node PDF"),
    (9, "node-redline", "Best Node redline, JS/TS", "Best Node redline"),
    (10, "wasm-redline", "Best WASM redline", "Best WASM redline"),
]

TROPHY = (
    '<g fill="#3d2a00">'
    '<path d="M12 9h12v5.5a6 6 0 0 1-12 0z"/>'
    '<path d="M16.5 20h3v4h-3z"/>'
    '<path d="M13 24h10a1 1 0 0 1 1 1v2H12v-2a1 1 0 0 1 1-1z"/>'
    '</g>'
    '<path d="M12 11H9.5v1.5a3.5 3.5 0 0 0 3.2 3.5M24 11h2.5v1.5a3.5 3.5 0 0 1-3.2 3.5" '
    'stroke="#3d2a00" stroke-width="1.5" fill="none"/>'
)


def star_path(cx, cy, R=6.0, r=2.9):
    pts = []
    for k in range(10):
        a = math.radians(-90 + 36 * k)
        rad = R if k % 2 == 0 else r
        pts.append(f"{f(cx + rad * math.cos(a))} {f(cy + rad * math.sin(a))}")
    return "M" + "L".join(pts) + "z"


def award_width(label: str, name: str):
    mid = math.ceil(20 + max(tw("nominee" + label), tw(f"{BENCH} · {EDITION}", 9)))
    right = math.ceil(24 + 6.6 * max(len(name), 6))
    return 36, mid, right


def award(n: int, name: str = PLACEHOLDER, label: str | None = None) -> str:
    _, _, full, default_label = AWARDS[n - 1]
    label = label or default_label  # e.g. "Best Python redline" when an award is given per track
    full = full if label == default_label else label
    if len(name) > MAX_NAME:
        print(f"warning: name {name!r} is {len(name)} chars (> {MAX_NAME}); badge will be wider", file=sys.stderr)
    left, mid, right = award_width(label, name)
    W, b1, b2 = left + mid + right, 15.5, 29.5
    x = left + 10
    body = [
        seg(0, 0, W, 36, "#fffbea", rl=4, rr=4),
        seg(0, 0, left, 36, GOLD_MED, rl=4),
        seg(left + mid, 0, right, 36, "#1f2328", rr=4),
        TROPHY,
        f'<path d="{star_path(18, 13.6, 2.6, 1.2)}" fill="{GOLD_MED}"/>',
        text(x, b1, "nominee", RED),
        rules(RED, [(x - 1, b1 - 3, tw("nominee") + 2)]),
    ]
    x += tw("nominee")  # no space: the deletion runs straight into the insertion, as in a Word redline
    # Only the first word ("Best") is the insertion: blue and underlined; the rest of the label is unchanged text.
    head, _, rest = label.partition(" ")
    body += [text(x, b1, head, BLUE, bold=True), rules(BLUE, [(x, b1 + 2, tw(head))])]
    if rest:
        body.append(text(x + tw(head + " "), b1, rest, GOLD_DK, bold=True))
    body += [
             text(left + 10, b2, f"{BENCH} · {EDITION}", "#57606a", 9)]
    xw = left + mid + (right - tw(name)) / 2
    body.append(text(xw, 22, name, GOLD, bold=True, extra=' id="winner"'))
    body.append(f'<rect x=".5" y=".5" width="{W - 1}" height="35" rx="3.5" fill="none" stroke="#d4a72c"/>')
    return svg(W, 36, f"{BENCH} {EDITION} award: {full} — {name}", body)


def award_file(n: int) -> str:
    return f"award-{n:02d}-{AWARDS[n - 1][1]}.svg"


# stars -----------------------------------------------------------------------
TRACKS = {"pdf": "DOCX→PDF", "redline": "Redline"}


def stars(track: str, n: int) -> str:
    assert track in TRACKS and 1 <= n <= 3
    t, b = TRACKS[track], 13.5
    lw = tw(f"{BENCH} · {t}")
    wl, wr = math.ceil(lw + 16), 70
    x = (wl - lw) / 2
    body = [seg(0, 0, wl, 20, SLATE, rl=3), seg(wl, 0, wr, 20, NAVY, rr=3),
            text(x, b, BENCH, "#fff"),
            # separator drawn as a dot: SVG collapses leading/trailing spaces inside <text>
            f'<circle cx="{f(x + tw(BENCH) + 1.5 * CW[11])}" cy="10" r="1.1" fill="#adbac7"/>']
    x += tw(f"{BENCH} · ")
    body += [text(x, b, t, GOLD, bold=True), rules(GOLD, [(x, b + 2, tw(t)), (x, b + 4, tw(t))])]
    cx0 = wl + (wr - 36) / 2  # three stars, 18 apart, each 16 wide: large enough to read at badge size
    full = "".join(star_path(cx0 + 18 * i, 10.9, 8.0, 3.6) for i in range(n))
    empty = "".join(star_path(cx0 + 18 * i, 10.9, 7.3, 3.2) for i in range(n, 3))
    body.append(f'<path d="{full}" fill="{GOLD}"/>')
    if empty:  # an outline in full colour: an empty star must still be seen
        body.append(f'<path d="{empty}" fill="none" stroke="{GOLD}" stroke-width="1.3" stroke-linejoin="round"/>')
    glyphs = "★" * n + "☆" * (3 - n)
    return svg(wl + wr, 20, f"{BENCH} · {t}: {glyphs} ({n} of 3 stars)", body)


def stars_file(track: str, n: int) -> str:
    return f"stars-{track}-{n}.svg"


# preview + README ------------------------------------------------------------
def all_entries():
    out = [("Benched (participant)", [(fn, d) for fn, _, d in BENCHED])]
    out.append((f"Awards ({EDITION}, gold)", [(award_file(n), f"Award {n}: {full} (`{lab}`); winner text `#winner`.")
                                         for n, _, full, lab in AWARDS]))
    out.append(("Star ratings", [(stars_file(t, n), f"{TRACKS[t]} track, {n} of 3 stars.")
                                 for t in ("pdf", "redline") for n in (3, 2, 1)]))
    return out


def preview_html():
    import urllib.parse
    rows = []
    for title, items in all_entries():
        rows.append(f"<h2>{escape(title)}</h2>")
        for fn, desc in items:
            rows.append(f'<div class="row"><div class="meta"><code>{fn}</code><span>{escape(desc.replace("`", ""))}</span></div>'
                        f'<div class="s light"><img src="{fn}" alt=""></div><div class="s dark"><img src="{fn}" alt=""></div></div>')
    rows.append("<h2>Width check: 22-character winner names (inline data URIs, not files)</h2>")
    for n, name in ((1, "@scope/docx-redline-js"), (3, "WWWWWWWWWWWWWWWWWWWWWW"), (5, "python-docx-redlines")):
        uri = "data:image/svg+xml;charset=utf-8," + urllib.parse.quote(award(n, name))
        rows.append(f'<div class="row"><div class="meta"><code>award {n} · {escape(name)}</code><span>{len(name)} chars</span></div>'
                    f'<div class="s light"><img src="{uri}" alt=""></div><div class="s dark"><img src="{uri}" alt=""></div></div>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>neurotic_docx_bench — v2 badges</title>
<style>
body{{font:14px -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif;margin:24px;background:#f6f8fa;color:#1f2328}}
h1{{font-size:20px;margin:0 0 4px}} h2{{font-size:15px;margin:28px 0 8px;padding-bottom:4px;border-bottom:1px solid #d0d7de}}
p{{color:#57606a;margin:0 0 8px}}
.row{{display:grid;grid-template-columns:260px 1fr 1fr;gap:8px;margin:6px 0;align-items:stretch}}
.meta{{display:flex;flex-direction:column;justify-content:center;font-size:12px;color:#57606a}}
.meta code{{color:#1f2328;font-size:12px}}
.s{{display:flex;align-items:center;padding:10px 14px;border-radius:6px;border:1px solid #d0d7de}}
.light{{background:#ffffff}} .dark{{background:#0d1117;border-color:#30363d}}
img{{display:block}}
</style></head><body>
<h1>neurotic_docx_bench — v2 badges</h1>
<p>Generated by <code>make_badges.py</code>. Left column: GitHub light (#ffffff); right column: GitHub dark (#0d1117).</p>
{chr(10).join(rows)}
</body></html>
"""


def readme():
    lines = [
        "# neurotic_docx_bench — v2 badges",
        "",
        f"Polished badge set for [`neurotic_docx_bench`]({SITE}). Every file here is generated by "
        "[`make_badges.py`](make_badges.py) (python3, stdlib only) — edit the script, not the SVGs. "
        "Open [`preview.html`](preview.html) to see each badge on GitHub light (`#ffffff`) and dark (`#0d1117`).",
        "",
        "Design rules: monospace text locked with `textLength` (11px → 6.6px/char) so nothing clips; "
        "20px single-line shields, 28px/36px cards; 1px strike and double-underline strokes on whole pixels; "
        "3px radius (shields, inner pills), 4px (cards), 10px (pill); every SVG has `<title>` + `aria-label`, "
        "no external fonts or images.",
        "",
        "## Generator",
        "",
        "```sh",
        "python3 make_badges.py                         # regenerate everything (awards show WINNER)",
        'python3 make_badges.py award 2 "docxodus" -o award-02-js-redline.svg',
        'python3 make_badges.py awards "docxodus" -d out/   # all ten awards for one name',
        "python3 make_badges.py stars redline 3 -o stars-redline-3.svg",
        "python3 make_badges.py list                    # award numbers and labels",
        "```",
        "",
        "Award width (names up to 22 chars are the design target; longer names widen the badge and warn):",
        "",
        "```text",
        "n      = max(len(name), 6)",
        "right  = ceil(24 + 6.6 * n)                                  # winner segment",
        'middle = ceil(20 + max(6.6 * (8 + len(label)), 5.4 * 29))    # "nominee <label>" / "neurotic_docx_bench · 2026-12"',
        "width  = 36 + middle + right                                 # 36 = trophy medallion",
        "```",
        "",
        "The winner name lives in `<text id=\"winner\">`; always re-render through the script so `textLength` "
        "and the segment width follow the name.",
        "",
    ]
    for title, items in all_entries():
        lines += [f"## {title}", "", "| File | Description | Markdown |", "| --- | --- | --- |"]
        for fn, desc in items:
            md = f"[![{BENCH}]({RAW}{fn})]({SITE})"
            cell = desc.replace("|", "\\|")
            lines.append(f"| [`{fn}`]({fn}) | {cell} | `{md}` |")
        lines.append("")
    lines += ["Star tiers are all positive: 1★ means *benched and ranked*, not a failure.", ""]
    return "\n".join(lines)


# CLI -------------------------------------------------------------------------
def write(path, content):
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def regenerate_all(outdir=HERE):
    files = []
    for fn, fnc, _ in BENCHED:
        write(os.path.join(outdir, fn), fnc()); files.append(fn)
    for n, *_ in AWARDS:
        write(os.path.join(outdir, award_file(n)), award(n)); files.append(award_file(n))
    for t in TRACKS:
        for n in (3, 2, 1):
            write(os.path.join(outdir, stars_file(t, n)), stars(t, n)); files.append(stars_file(t, n))
    write(os.path.join(outdir, "preview.html"), preview_html())
    write(os.path.join(outdir, "README.md"), readme())
    print(f"wrote {len(files)} SVGs + preview.html + README.md to {outdir}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd")
    a = sub.add_parser("award", help="render one award badge")
    a.add_argument("n", type=int, choices=range(1, 11), metavar="N")
    a.add_argument("name")
    a.add_argument("-o", "--out")
    a.add_argument("--label", help="replace the short label (e.g. 'Best Python redline' for a per-track award)")
    aa = sub.add_parser("awards", help="render all ten awards for one name")
    aa.add_argument("name")
    aa.add_argument("-d", "--dir", default=".")
    s = sub.add_parser("stars", help="render one star badge")
    s.add_argument("track", choices=sorted(TRACKS))
    s.add_argument("n", type=int, choices=(1, 2, 3))
    s.add_argument("-o", "--out")
    sub.add_parser("list", help="list award categories")
    args = p.parse_args(argv)

    if args.cmd is None:
        regenerate_all()
    elif args.cmd == "list":
        for n, slug, full, lab in AWARDS:
            print(f"{n:2d}  {award_file(n):34s} {full}  ({lab})")
    elif args.cmd in ("award", "stars"):
        out = award(args.n, args.name, args.label) if args.cmd == "award" else stars(args.track, args.n)
        if args.out:
            write(args.out, out)
        else:
            sys.stdout.write(out)
    elif args.cmd == "awards":
        os.makedirs(args.dir, exist_ok=True)
        for n, *_ in AWARDS:
            write(os.path.join(args.dir, award_file(n)), award(n, args.name))
        print(f"wrote 10 awards for {args.name!r} to {args.dir}")


if __name__ == "__main__":
    main()
