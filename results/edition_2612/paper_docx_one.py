"""One paper-docx compare (PyPI paper-docx 0.2.1, github.com/paper-instruments/paper-docx, MIT).

    results/edition_2612/bin/paper-docx-0.2.1/bin/python -I results/edition_2612/paper_docx_one.py BASE NEXT OUT

The README's call: ``compare(original, revised, author=...)`` from ``docx.package``, then
``result.document.save(out)``. Options: author "Redline" and date 1970-01-01T00:00:00Z (the other lanes'
attribution); granularity "word" (the default; the other choice, "block", replaces whole paragraphs);
``materialize="accept"``: without it an input that carries pending tracked revisions is refused, and the
refusal names this option; accepting them on in-memory copies compares the documents as Word's own
Compare does (as if all tracked changes were accepted). A refusal (``PaperRefusal``) or an empty
redline exits 1 with the tool's message on stderr. paper-docx ships its own ``docx`` package, so it
lives in its own venv (never beside python-docx).
"""
import datetime as dt
import sys

from docx.errors import PaperRefusal
from docx.package import compare

base, nxt, out = sys.argv[1:4]
try:
    result = compare(base, nxt, author='Redline', date=dt.datetime(1970, 1, 1, tzinfo=dt.timezone.utc),
                     granularity='word', materialize='accept')
except PaperRefusal as e:
    sys.exit(f'paper-docx refused: {type(e).__name__}: {str(e)[:600]}')
result.document.save(out)
kinds = sorted({f.kind for f in result.findings})
print(f'revisions {result.revision_count}, findings {len(result.findings)} {kinds}')
