// docx-preview 0.4.1 (github.com/VolodymyrBaydalka/docxjs) through its documented renderAsync.
// Options, all documented in its README; everything else is the package default:
//   renderChanges: true, renderComments: true  -> tracked changes and comments shown (Word's oracle is
//                                                 All Markup; both are flagged experimental upstream)
//   ignoreLastRenderedPageBreak: false         -> the README's own advice "if page breaking is crucial":
//                                                 docx-preview has no layout-time pagination and breaks
//                                                 pages only at explicit breaks, section changes and,
//                                                 with this, Word's saved lastRenderedPageBreak marks.
// Each page is a <section class="docx"> of the document's page size (taller when its content
// overflows, as docx-preview lays it out); the capture prints each as one PDF page of its own size.
// Fonts: the document's embedded fonts (docx-preview loads them); others fall back to the browser's.
import { renderAsync } from "docx-preview";
import { settleAndPrepare } from "../../shared/capture.js";

window.__editorReady = false;
window.__editorError = "";
const host = document.getElementById("host");
const fail = (where, e) => {
  const msg = (e && e.message) || String(e);
  if (!window.__editorError) window.__editorError = `${where}: ${msg}`.slice(0, 600);
  console.error("[harness]", where, e);
};

document.getElementById("fileInput").addEventListener("change", async (ev) => {
  const file = ev.target.files?.[0];
  if (!file) return;
  window.__editorReady = false;
  window.__editorError = "";
  try {
    const buf = await file.arrayBuffer();
    await renderAsync(buf, host, null, {
      renderChanges: true,
      renderComments: true,
      ignoreLastRenderedPageBreak: false,
    });
    await settleAndPrepare("section.docx");
    if (!window.__editorError) window.__editorReady = true;
  } catch (e) {
    fail("renderAsync", e);
  }
});
window.__harnessInit = true;
