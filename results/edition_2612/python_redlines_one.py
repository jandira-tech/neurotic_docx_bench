"""One python-redlines 3.0.0 compare (JSv4/Python-Redlines: the published .NET engines in wheels).

    results/edition_2612/bin/python-redlines-3.0.0/bin/python -P results/edition_2612/python_redlines_one.py \
        docxodus|ooxmlpowertools BASE NEXT OUT

`docxodus` is DocxodusEngine (Docxodus 17.0.0, DocxDiff, the package's default engine); `ooxmlpowertools`
is XmlPowerToolsEngine (the original Open-XML-PowerTools WmlComparer, deprecated upstream but shipped).
Default settings, author "python-redlines". A non-empty redline is written to OUT; anything else exits 1.
"""
import sys
import warnings

from python_redlines import DocxodusEngine, XmlPowerToolsEngine

engine, base, nxt, out = sys.argv[1:5]
warnings.simplefilter('ignore', DeprecationWarning)
cls = {'docxodus': DocxodusEngine, 'ooxmlpowertools': XmlPowerToolsEngine}[engine]
with open(base, 'rb') as a, open(nxt, 'rb') as b:
    redline, stdout, stderr = cls().run_redline('python-redlines', original=a.read(), modified=b.read())
if not redline:
    sys.exit(f'no redline: {(stderr or stdout or "")[:400]}')
with open(out, 'wb') as fh:
    fh.write(redline)
