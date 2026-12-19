# Word for Windows' PDFs of convert_1000

The Windows oracle of edition 2026-12. For each of the 1000 documents of convert_1000, this folder has the document and the PDF that **Microsoft Word for Microsoft 365 on Windows 11** made of it: Word 16.0.20625 in a Parallels VM, exported between 2026-12-12 01:39 and 01:53 UTC. The Mac oracle of the same documents is `../word/`. The scores against both oracles are in `results/edition_2612_winword/REPORT.md` and `results/edition_2612/REPORT.md` of the repository.

- **The documents are the Mac corpus's bytes.** Every docx here has the same path and sha256 as its copy under `../word/`. Only Word's PDF differs.
- **Composition.**
  - 497 of the 1000 are documents listed in `../word/documents.csv`.
  - 503 are Word for Mac compares listed in `../word/comparisons.csv`, which convert_1000 also uses as conversion inputs.
  - The `kind` column of `documents.csv` says which table an id comes from.
- **How each PDF was made.** `scripts/word_windows.py` (`_export_pdf`) drove a fresh hidden Word through COM:
  - Revisions shown inline: All Markup, Final view.
  - Exported with markup, optimised for print ("Best for printing").
  - Settings: the same as the Mac oracle's.
- **What the PDFs show.**
  - No PDF shows "Formatted:" or "Style Definition" balloons.
  - Comments sit in margin balloons, as they do in Word for Mac's PDFs: 121 documents, all in the two `with_comments_*` states.
- **`documents.csv`.** One row per document. Its columns:
  - `id`: the corpus id;
  - `kind`: `document` or `comparison`;
  - `state`;
  - `docx` and `pdf`: paths relative to this folder;
  - `sha256`: of the docx;
  - `producer`: from the PDF's metadata ("Microsoft® Word for Microsoft 365" for all 1000).
- **`MANIFEST.sha256.json`.** The sha256 of every other file here.
- **Getting them.** The fixture set `windows-v1` pins these files to one commit of the dataset. `bench fixtures get windows-v1` downloads them into `corpus/word_windows/` and checks every file's hash.
