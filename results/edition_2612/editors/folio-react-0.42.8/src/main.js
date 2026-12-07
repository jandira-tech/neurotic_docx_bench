// @stll/folio-react 0.42.8 (with @stll/folio-core 0.89.0) mounted through its documented
// imperative entry, renderAsync, as a read-only viewer (readOnly + mode "viewing"); every other
// option is the package default. Stylesheet: @stll/folio-react/editor.css, which @imports the
// package's own document fonts (@stll/folio-fonts, a dependency) — no other fonts.
//
// Readiness contract for run_editor_lane.py:
//   window.__editorReady === true  → .layout-page boxes laid out, page
//                                    count + text stable, document.fonts settled, print CSS in
//   window.__editorError           → non-empty string when renderAsync rejects / onError fires
import { renderAsync } from "@stll/folio-react";
import "@stll/folio-react/editor.css";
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
    // renderAsync resolves on the editor's first onChange, which a read-only viewer does not
    // emit for an untouched document; its rejection (parse/mount error) is the error signal,
    // and readiness is the laid-out pages holding still.
    renderAsync(buf, host, {
      accessibleName: "Document",
      readOnly: true,
      mode: "viewing",
      onError: (e) => fail("onError", e),
    }).catch((e) => fail("renderAsync", e));
    await settleAndPrepare(".layout-page");
    if (!window.__editorError) window.__editorReady = true;
  } catch (e) {
    fail("renderAsync", e);
  }
});
window.__harnessInit = true;
