// superdoc 2.37.0 (the browser editor) opened in viewing mode with its default paginated
// layout and its own stylesheet. Font setup: the substitute pack from @superdoc/fonts, the step
// SuperDoc's font guide documents (docs.superdoc.dev/editor/fonts). Telemetry is off (it only
// posts a document-open event; it does not affect rendering).
//
// Readiness contract for run_editor_lane.py:
//   window.__editorReady === true  → onReady fired, pages laid out, page count + text stable,
//                                    document.fonts settled, capture CSS installed
//   window.__editorError           → non-empty string on onException / onContentError / throw
import { SuperDoc } from "superdoc";
import "superdoc/style.css";
import { superdocFonts } from "@superdoc/fonts";
import { settleAndPrepare } from "../../shared/capture.js";

window.__editorReady = false;
window.__editorError = "";
const PAGE = ".superdoc-page";
// ?variant=markup (lane superdoc-editor-2.37.0): show tracked changes as markup and comments, as
// the bench asks every converter (Word's oracle is All Markup). No query (lane
// superdoc-editor-2.37.0-default): viewing mode's own defaults (original document, no comments).
const MARKUP = new URLSearchParams(location.search).get("variant") === "markup";

const fail = (where, e) => {
  const msg = (e && (e.message || e.error?.message)) || String(e);
  if (!window.__editorError) window.__editorError = `${where}: ${msg}`.slice(0, 600);
  console.error("[harness]", where, e);
};

document.getElementById("fileInput").addEventListener("change", (ev) => {
  const file = ev.target.files?.[0];
  if (!file) return;
  window.__editorReady = false;
  window.__editorError = "";
  let ready = false;
  try {
    new SuperDoc({
      selector: "#editor",
      document: file,
      documentMode: "viewing",
      ...(MARKUP ? { viewing: { trackedChanges: "markup", comments: true } } : {}),
      fonts: superdocFonts,
      telemetry: { enabled: false },
      // Every page in the DOM so page.pdf() can print them all; the default (window: 5)
      // only mounts the pages near the viewport. Layout is unchanged.
      layoutEngineOptions: { virtualization: { enabled: false } },
      onReady: () => {
        ready = true;
        settleAndPrepare(PAGE).then(
          () => { if (!window.__editorError) window.__editorReady = true; },
          (e) => fail("settle", e),
        );
      },
      // An exception before onReady that is a store-init (`stage`) or PARSE_ERROR failure is
      // fatal; any other exception (unsupported feature, toolbar, hyperlink, …) is logged and
      // the document proceeds if onReady fires.
      onException: (p) => {
        const fatal = !ready && p && ("stage" in p || p.diagnosticCode === "PARSE_ERROR");
        if (fatal) fail("exception", p.error ?? p);
        else console.warn("[harness] non-fatal exception", p?.diagnosticCode ?? p?.code ?? "", p?.error?.message ?? "");
      },
      onContentError: (p) => fail("content", p?.error ?? p),
    });
  } catch (e) {
    fail("constructor", e);
  }
});
window.__harnessInit = true;
