# Inspect the word-identity calibration lane's 32 documents under 50

Read-only investigation. Write findings ONLY to results/edition_2612/investigations/word_identity_low/FINDINGS.md.
Do not edit any other file, do not open Microsoft Word, do not rerun exports or scoring, do not delete anything.

## Context
word-identity is a calibration lane: for each of 1000 redline pairs it copies Word's OWN compare DOCX
(gen_pairs.csv first key) and exports it through the same Word PDF export + scorer as the tools
(see results/edition_2612/gen.sh, case word-identity). It should score near 100. Result:
results/redlines_0929_full/scores_word-identity_set-redline_1000.json — 977/1000 scored, mean 87.06,
ITT mean 85.06, median 84.99, 32 documents under 50 under ITT (failures = 0), 9 under 50 among scored.
Oracle per pair: "corpus" (corpus/word/*/pdf) or "fresh" (results/compare_regen/out, Word's fresh compare).
Scorer: results/redlines_0929_full/measure.py. Candidate PDFs: results/redlines_0929_full/word-identity/pdf_by_word.
Starter list: low32.csv here (my quick pass found 23 missing + 5 scored <50 = 28; summary says 32 — reconcile).

## Questions
1. Reconcile exactly which 32 keys are under 50 under ITT; split into missing (never exported) vs scored low.
2. For each missing key: why did Word not export it (logs in results/edition_2612/logs/, word_queue.log,
   gen logs; the docx in word-identity/docx)? Is it a Word failure, timeout, a copy error, or a missing file?
3. For each scored-low key: compare oracle PDF vs candidate PDF (page count, text via pdftotext, render a page
   with pdftoppm into a temp dir outside the repo). Is the oracle a different document (wrong key mapping between
   set-redline_1000_pairs.csv and gen_pairs.csv, fresh vs corpus mismatch), a different compare run, fonts, or a scorer artifact?
4. Bigger question: identical inputs give median ~85, only 76 exact 100. Why isn't Word-vs-Word near 100?
   (e.g. oracle PDFs exported at a different time/Word build, dates/fields/revision-author timestamps in the markup
   balloons, anti-aliasing, the "fresh" oracle being a separate compare run). Give evidence from a handful of samples.
5. Conclude: is word-identity a valid ceiling, and is anything in the pipeline (key mapping, oracle choice) a bug
   that also affects the tool lanes? Rank causes by count.
Be concrete: per-key table with cause, plus a short summary at the top.
