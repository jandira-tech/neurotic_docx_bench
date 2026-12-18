"""PyMuPDF Office 2.2 (PyPI ``pymupdf-office``, formerly PyMuPDF Pro) DOCX to PDF, one document per call:
``pymupdf_office_one.py <src.docx> <dest.pdf>``. Runs in its own venv (bin/pymupdf-office-2.2) so its MuPDF never
replaces the scorer's. Its README's call: ``pymupdf.office.unlock()`` (no key: restricted mode), then the export
function of the renamed module, ``pymupdf.office.to_pdf(input_path, output_path)`` (the 1.28 ``office_to_pdf`` is gone in 2.2).
``PYMUPDFOFFICE_LICENSE_KEY`` (or the old ``PYMUPDFPRO_LICENSE_KEY``) unlocks it fully when set; this edition has none.
"""
import os
import sys

import pymupdf.office

pymupdf.office.unlock(os.environ.get("PYMUPDFOFFICE_LICENSE_KEY") or os.environ.get("PYMUPDFPRO_LICENSE_KEY") or None)
pymupdf.office.to_pdf(sys.argv[1], sys.argv[2])
