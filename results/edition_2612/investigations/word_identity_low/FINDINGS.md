# Why Word identity scored below 50

**32 of 1,000 keys fall below 50 under intention to treat (ITT).** Word failed twice on 23 DOCX files. Nine exported successfully and scored below 50. The starter CSV used the raw overall score, which compares only matched pages. It therefore missed four fresh-oracle cases with three oracle pages and six or seven candidate pages. All four candidates match the page count of their archived Word PDF. The fresh DOCX files themselves contain less material.

**This lane measures the reproducibility of the published workflow. It cannot serve as a numerical ceiling on another tool.** The 977 exports averaged 87.06 (median 84.99), or 85.06 averaged over all 1,000 attempts. The benchmark reports 76 exact matches using its threshold of at least 100. Revision colors differ widely even when the same words appear at the same coordinates. Some rows also compare different Word redlines of the same source pair.

## Causes ranked by affected keys

| Count | Primary explanation for an ITT score below 50 |
|---:|---|
| 23 | Word export failed on the initial batch and the retry. Fourteen had corpus oracles and nine had fresh oracles. |
| 4 | A fresh compare produced substantially fewer paragraphs and pages. The page-count penalty moves each below 50. |
| 2 | Other fresh compares differ in markup or layout at the same page count (615a0006cf and aec80553e5). |
| 1 | First-key reuse crossed comparison states, pairing a comments-only fresh oracle with a redline showing insertions and deletions (d5efaa5b6d). |
| 1 | Same-state first-key reuse coincides with a different rendered font and line wrapping (ece1164343). |
| 1 | Re-export of the same corpus DOCX changed page breaks, the filename footer and revision colors (766a042194). |

## How keys and scores were reconciled

For each selected key in set-redline_1000.csv, I joined pool_pairs.csv to gen_pairs.csv by the ordered base and next paths, as measure.py does. All 1,000 joins yielded the generation key in set-redline_1000_pairs.csv. **122 selected keys have a different first key** (104 corpus, 18 fresh). In all 122 the selected and first-key archived compare DOCX differ by SHA-256. In 120 the nominal state matches. The two cross-state IDs are d5efaa5b6d and 30d1cde0ac. This is a calibration bug where the stated expectation is identical compare artifacts. Tool lanes legitimately generate from the same base and next, but inherit the selected oracle’s revision state, colors and compare-run differences. The joins provide no evidence of an unrelated base or next document being substituted.

The saved score JSON, its companion set-redline_1000_word-identity.csv, and measure.py identify 785 corpus and 215 fresh references, with zero intended fresh references falling back. Among scored rows, corpus contributed 2/771 below 50 and fresh 7/206. Fresh selection uses the selected compare ID while generation uses the pair’s first archived DOCX. Even when the keys agree, the regenerated Word compare can differ from the archive.

## The nine scored documents

Scores are the recorded page-fair and raw values. measure.py calls pipeline.overall_from_result, which prefers overall_score_pagefair. Unmatched pages contribute zero weighted by their ink. Pages and whitespace-delimited pdftotext -layout token counts are oracle → candidate. I checked both PDFs against the recorded hashes, rendered page 1 of each with pdftoppm outside the repository, and compared text, PDF font/color runs and the underlying Word markup. Each generated DOCX matched the archive entry for its generation key by SHA-256.

| Selected key | Oracle | Page-fair / raw | Pages | Words | Evidence |
|---|---|---:|---:|---:|---|
| 2a7aebb7ce_1118d92e486cd8c59e3b10ec9f28ef9188ec989b1120da52__vs__196c44dfba_2663487136794495a0c6c3b7f67609c690cfe18469576cbb_redline_766a042194 | corpus | 45.12 / 45.12 | 19 → 19 | 3651 → 3651 | Same archived DOCX. Page 6 begins with “And LIPNEY INVESTMENTS” in the oracle and “Coram” in the export. The filename footer changed and purple revision text became dark red. The same 19 pages conceal substantial page-break drift. |
| 3413da1703_verdana_font_demo_id_paraid_overflow_2__vs__ac4b41aa8e_verdana_font_demo_id_paraid_overflow_redline_d5efaa5b6d | fresh | 46.22 / 46.22 | 1 → 1 | 24 → 23 | State mismatch. The fresh Verdana oracle has two comments and zero insertion/deletion elements. Generated ID 804039550d has two insertions, two deletions and zero comments. |
| 921334044d_double_spacing_bold_demo_id_paraid_overflow__vs__0c49f018d3_eigenpal_docx_editor_suggesting_mixed_edits_redline_615a0006cf | fresh | 46.34 / 46.34 | 5 → 5 | 611 → 616 | Separate compares of Project Charter. Fresh XML has five deletions versus four. The first-page code box starts six points lower in the oracle, and page 3 opens at “readOnly” versus “showToolbar”. Revision color and font runs differ. |
| 970fd9303f_sample_document_word_repair_of_our_output_word_r__vs__e355cec096_small_font_size_demo_id_paraid_overflow_redline_aa31228e52 | fresh | 41.90 / 74.23 | 3 → 7 | 594 → 1177 | Small Font Size Demo / Project Charter. Fresh XML contains 110 paragraphs and 206 deletions versus 218 and 415. Candidate and archived PDF both have seven pages. |
| b27c7b34e9_super_editor__heading_font_46041620__vs__bf50ee8ac4_super_editor__hummingbird_c5e5ac81_redline_ece1164343 | corpus | 45.88 / 45.88 | 1 → 1 | 290 → 290 | Identical extracted words, different wrapping. Oracle uses TimesNewRomanPSMT where the candidate uses HiraMinProN-W3. First-key ID 29eeca5c14 and the selected ID share a state but differ in document.xml and styles.xml. Font substitution versus source styling cannot be isolated. |
| ba3f04f252_sample_document_really_repaired_word_repaired__vs__d93f1dafca_sample_document_word_repair_of_our_output_iter2_redline_713774d8e1 | fresh | 47.73 / 73.02 | 3 → 6 | 577 → 941 | Project Charter. Fresh XML has 108 paragraphs and zero insertions versus 183 and 145. The archived PDF also has six pages. |
| cefef4e4f5_yellow_highlight_demo_id_paraid_overflow__vs__a391978591_yellow_highlight_italic_demo_style_default_missi_redline_aec80553e5 | fresh | 46.07 / 46.07 | 1 → 1 | 28 → 33 | Highlight demo. Fresh XML has zero comment references versus one. Only the candidate shows the gray markup pane and “Commented [AS1]: Commenting on yellow.” |
| d93f1dafca_sample_document_word_repair_of_our_output_iter2__vs__970fd9303f_sample_document_word_repair_of_our_output_word_r_redline_ace788a217 | fresh | 45.89 / 75.50 | 3 → 7 | 577 → 1165 | Project Charter. Fresh XML has 108 paragraphs and zero insertions versus 216 and 63. The archived PDF also has seven pages. |
| f4fa801783_sample_document_really_repaired_word_repaired__vs__451b3b3460_sample_document_word_repair_of_our_output_iter2_redline_72fecbe1f5 | fresh | 48.04 / 70.87 | 3 → 6 | 567 → 926 | Project Charter. Fresh XML has 108 paragraphs and zero insertions versus 183 and 145. The archived PDF also has six pages. |

## The 23 missing exports

word-identity.generate.log records 1,000 DOCX files and exit 0. word_queue.log records 1,000 staged, zero reused, and then 977 exported after the retry. The queue’s process exit 0 describes batch completion. For each key below, I checked that the generated DOCX exists and matches the corpus source by SHA-256, resolved the driver rename in pdf_by_word/manifest.jsonl, and found two failed PDF records and no candidate PDF. The first-pass driver classified all 23 as crashes. Five records explicitly mention the error reporter. The other 18 record a lost connection. Every serial retry returned Word error −609 (“Connection is invalid”). The logs establish the export failure, but do not establish which DOCX feature triggered it.

| Selected key | Generated compare ID | Oracle | First attempt | Retry |
|---|---|---|---|---|
| 051e6da4f6_695660901996dceb7738cd59463a3cf5fba39c900ac811ea__vs__607dfd7780_d35af86412a3069ff85d1f291749e133590999482334275a_redline_4548a5e33f | 4548a5e33f | corpus | Word connection invalid | −609 |
| 1072677c3a_file_6__vs__1b8ec2a8cd_file_7_redline_0b033b1c23 | 0b033b1c23 | fresh | Word connection invalid | −609 |
| 2b4475cba6_0021f639e5dbf6c217c8d81a7ac3374624ff9901a5d4b200__vs__5203829c7a_001cc92b88566d5f930fe57f25813c0bf52a7bdc72c217d0_redline_f5c6518079 | f5c6518079 | corpus | Word connection invalid | −609 |
| 3f91c8f0cd_file_9__vs__e3d833aef0_file_10_redline_581907f19c | 581907f19c | fresh | Word connection invalid | −609 |
| 45c1c5abec_table_vmerge_colspan__vs__a94f4c516b_text_box_redline_e0305725c1 | 54dd9bf0c3 | fresh | Word connection invalid | −609 |
| 4640e71ddd_0062ef190840d69d26aa6ecec30a8cb25f8e1506cee20dac__vs__2e04202552_000e3e7bd2d6215fc7b469cc3e296c1b2a510bc1abc7e0fd_redline_cb9583377c | cb9583377c | corpus | Error reporter appeared | −609 |
| 52220b20c3_00a54bff7e15af78fe7cfc20219c28cb208fde807bd28d44__vs__342f364d46_001342333d45627868f4dc5282abbba4598a91b4a7584b08_redline_d525625b0d | d525625b0d | corpus | Error reporter appeared | −609 |
| 52220b20c3_00a54bff7e15af78fe7cfc20219c28cb208fde807bd28d44__vs__5203829c7a_001cc92b88566d5f930fe57f25813c0bf52a7bdc72c217d0_redline_6de20376e8 | 6de20376e8 | corpus | Error reporter appeared | −609 |
| 628ec1cb76_00a9d81709806bc220522f9b062f226e19ba256e436493b1__vs__2e04202552_000e3e7bd2d6215fc7b469cc3e296c1b2a510bc1abc7e0fd_redline_2c0433bdbc | 2c0433bdbc | corpus | Word connection invalid | −609 |
| 6867e05e76_00b0d42bbea3b9bac7bc95466cf416f6c89a8cda62bbf3d7__vs__1424386e9b_017447de83753a0e3b7afc659df038ef56972925336c6a5b_redline_a20d355157 | a20d355157 | corpus | Word connection invalid | −609 |
| 6e2576a091_docx_lots_of_comments__vs__2c0a2ac35f_double_spacing_bold_demo_id_paraid_overflow_redline_9382e03243 | 9382e03243 | fresh | Word connection invalid | −609 |
| 8441c4ae21_sd_2517_localized_heading_styles__vs__7e685cbab1_super_editor__ooxml_underline_rstyle_linked_comb_redline_f0875f6d19 | 9bd3b882f8 | corpus | Word connection invalid | −609 |
| 87dc2ebfec_00ee07057c69b24e2be4bf1a2684792bf6141fdccc35d075__vs__5203829c7a_001cc92b88566d5f930fe57f25813c0bf52a7bdc72c217d0_redline_143e7a6dc4 | 143e7a6dc4 | corpus | Word connection invalid | −609 |
| 9cef43609a_table_vmerge_colspan__vs__6758689ba7_text_box_redline_42d1acd8a6 | 42d1acd8a6 | corpus | Word connection invalid | −609 |
| acd3595c3a_0032221e68ad2a7986d1fe113eb1d46b5a7d1901b5aa9318__vs__1424386e9b_017447de83753a0e3b7afc659df038ef56972925336c6a5b_redline_bc0135eaa1 | bc0135eaa1 | corpus | Word connection invalid | −609 |
| b175a00954_file_27__vs__f32428a03a_file_28_redline_0f031c23c3 | 0f031c23c3 | fresh | Word connection invalid | −609 |
| b6dd0b6ae8_015a4f5a16a110026418c0a7f5eefa69ce6d5f9bcfc2d955__vs__1424386e9b_017447de83753a0e3b7afc659df038ef56972925336c6a5b_redline_01a43df57c | 01a43df57c | corpus | Word connection invalid | −609 |
| b8783e46c5_file_6__vs__84617b8b4d_file_7_redline_703530e684 | 703530e684 | corpus | Error reporter appeared | −609 |
| bd768e6c17_file_74__vs__8c79860f8d_file_75_redline_3d39f0120d | 3d39f0120d | fresh | Word connection invalid | −609 |
| be5bf990cb_file_16__vs__d6ba4fabd2_file_17_redline_cbf73c2d81 | cbf73c2d81 | fresh | Word connection invalid | −609 |
| cc5f989c56_0090ba7896cba5f43500e77e151ddab12f16b20e3ddf5822__vs__1424386e9b_017447de83753a0e3b7afc659df038ef56972925336c6a5b_redline_067bd871b9 | 067bd871b9 | corpus | Error reporter appeared | −609 |
| df097720f7_file_131__vs__3c60cce945_file_132_redline_4eff11f045 | 4eff11f045 | fresh | Word connection invalid | −609 |
| ec3dd0df69_file_53__vs__94ed0def64_file_54_redline_c2380a4677 | c2380a4677 | fresh | Word connection invalid | −609 |

## Why the median lands near 85

Of the 454 scored rows between 84 and 86 inclusive, **453** have at least one span on page 1 where identical text in the same font at the same origin (rounded to 0.1 pt) has a different PDF text color. Across all 977 exports, 861 have this signature. This is a comparison of PDF objects, independent of raster anti-aliasing. The default scorer assigns 15% to color similarity, which can fall to zero when mean ink-color distance reaches 20. A color change alone is consistent with a score near 85 when layout and ink geometry agree. The span count measures occurrence, not the share of each score attributable to color.

| Selected ID | Oracle | Score | Paired evidence |
|---|---|---:|---|
| 72fbc07de4 | Corpus | 85.00 | Same archived DOCX, all 30 words equal. Page 1 has 413 solid revision-color pixels in each 400-pixel preview, blue (0,120,212) versus purple (177,70,194), with the same white-pixel count. |
| 658abbd1e3 | Corpus | 84.70 | Same 7,353 words across 20 pages. Page 1 has 5,600 green pixels versus 5,600 purple, with matching Arial text origins. |
| edce548700 | Fresh | 85.00 | Same 31 words. The first-page brown revision color changes to red, with 417 solid pixels in each preview. |
| 02514c26c3 | Corpus | 100.00 | All 2,081 words match across ten pages. First-page text positions, dominant red and its pixel count agree. |

The first sample’s oracle was produced by Quartz on macOS 26.5.1 in July, and the candidate by Quartz on macOS 27.2.1 in December. The exact-100 control also crosses Quartz builds (26.6.2 to 27.2.1). PDF metadata identifies the export environment but does not identify the Word build or explain its palette assignment. The low-score evidence supports a filename field, font changes, different comment presence, and changed compare content in specific cases. It does not establish revision timestamp balloons as a general explanation.

Sources are under results/redlines_0929_full (score JSON, selected and generation CSVs, word-identity/docx, word-identity/pdf_by_word/manifest.jsonl and measure.py), results/edition_2612 (gen.sh, logs/word_queue.log, word-identity generation, batch and retry logs), results/compare_regen/out, corpus/word, and src/neurotic_docx_bench/{pipeline,score}.py.
