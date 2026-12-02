// react-docxodus-viewer 0.8.0 (with docxodus 17.1.0): the package's DocumentViewer with its
// default settings (conversion worker on, default ViewerSettings, default toolbar), its own
// stylesheet, and the runtime copied into ./docxodus/ (copy-runtime.mjs). One capture setting:
// defaultZoom 1 (the default is 0.8) so the laid-out page boxes are the document's page size.
// No fonts are added (the package documents none).
//
// Readiness contract for run_editor_lane.py:
//   window.__editorReady === true  → onPaginationComplete fired, page boxes (#pagination-container > .page-box) laid
//                                    out, page count + text stable, fonts settled, print CSS in
//   window.__editorError           → onError, or the viewer's own .rdv-message--error text
import { createElement, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { DocumentViewer } from "react-docxodus-viewer";
import "react-docxodus-viewer/styles.css";
import { deepQueryAll, settleAndPrepare } from "../../shared/capture.js";

const PAGE = "#pagination-container > .page-box[data-page-number]";
const WASM = new URL("docxodus/wasm/", window.location.href).href;
// ?variant=markup (lane docxodus-viewer-0.8.0): ViewerSettings renderTrackedChanges: true and
// commentMode: "margin" (the viewer's comment modes are disabled|endnote|inline|margin; margin is
// Word's balloon layout and what the bench asks of @docxodus/export, --comments margin). No query
// (lane docxodus-viewer-0.8.0-default): DEFAULT_SETTINGS (renderTrackedChanges false, comments disabled).
const MARKUP = new URLSearchParams(location.search).get("variant") === "markup";
window.__editorReady = false;
window.__editorError = "";
let generation = 0;

const fail = (where, e) => {
  const msg = (e && e.message) || String(e);
  if (!window.__editorError) window.__editorError = `${where}: ${msg}`.slice(0, 600);
  console.error("[harness]", where, e);
};

// The viewer reports some runtime failures only in its DOM; mirror them into the error flag.
setInterval(() => {
  if (window.__editorError || window.__editorReady) return;
  const el = deepQueryAll(".rdv-message--error")[0];
  const text = el && el.textContent && el.textContent.trim();
  if (text) fail("viewer", text);
}, 200);

function Harness() {
  const [file, setFile] = useState(null);
  useEffect(() => {
    const input = document.getElementById("fileInput");
    const onChange = (ev) => {
      const f = ev.target.files?.[0];
      if (!f) return;
      generation += 1;
      window.__editorReady = false;
      window.__editorError = "";
      setFile(f);
    };
    input.addEventListener("change", onChange);
    return () => input.removeEventListener("change", onChange);
  }, []);
  return createElement(DocumentViewer, {
    file,
    wasmBasePath: WASM,
    defaultZoom: 1,
    ...(MARKUP ? { defaultSettings: { renderTrackedChanges: true, commentMode: "margin" } } : {}),
    onError: (e) => fail("onError", e),
    onPaginationComplete: () => {
      const g = generation;
      settleAndPrepare(PAGE).then(
        () => { if (g === generation && !window.__editorError) window.__editorReady = true; },
        (e) => fail("settle", e),
      );
    },
  });
}

createRoot(document.getElementById("root")).render(createElement(Harness));
window.__harnessInit = true;
