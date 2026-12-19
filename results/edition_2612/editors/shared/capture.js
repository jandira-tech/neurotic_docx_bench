// Shared capture helper for the edition_2612 browser-editor lanes.
//
// It never touches the editor's options or its screen layout. It only (1) waits until the
// editor's laid-out pages hold still, and (2) installs @media print rules so that
// page.pdf(print_background=True, prefer_css_page_size=True) prints each laid-out page box
// as one PDF page of that box's own size:
//   * every page element gets `break-after: page` and a named @page whose size is the
//     page's own CSS-pixel box (so A4, Letter, landscape and mixed-size documents print at
//     their laid-out size, not on Letter paper);
//   * the page elements' ancestors are flattened to plain blocks with no clipping, padding,
//     gaps, transforms or scroll boxes, and every ancestor-level sibling that contains no page
//     (toolbars, rulers, sidebars, overlays) is display:none in print only.
// Page selectors may sit inside open shadow roots; the print rules go into every root on the way.

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

/** querySelectorAll that also descends into open shadow roots. */
export function deepQueryAll(selector, root = document) {
  const out = [...root.querySelectorAll(selector)];
  const walker = (node) => {
    for (const el of node.querySelectorAll("*")) {
      if (el.shadowRoot) {
        out.push(...el.shadowRoot.querySelectorAll(selector));
        walker(el.shadowRoot);
      }
    }
  };
  walker(root);
  return out;
}

const parentAcross = (el) => el.parentElement || (el.parentNode && el.parentNode.host) || null;

function snapshot(selector) {
  const pages = deepQueryAll(selector);
  let text = 0;
  let media = 0;
  for (const p of pages) {
    text += (p.innerText || p.textContent || "").trim().length;
    media += p.querySelectorAll("img, svg, canvas, table, video").length;
  }
  return { pages, key: `${pages.length}|${text}|${media}`, text, media };
}

/**
 * Wait for pages to exist, then for the page count + text length + media count to hold
 * still for `stableMs` with document.fonts settled; then install the print rules.
 * Resolves with {pages, hasContent}; rejects on `maxMs` (the runner's own 120 s cap is the
 * real limit; this one only turns a stuck layout into a named error).
 */
export async function settleAndPrepare(selector, { stableMs = 1000, tickMs = 200, maxMs = 115000 } = {}) {
  const t0 = performance.now();
  let lastKey = "";
  let since = performance.now();
  for (;;) {
    if (performance.now() - t0 > maxMs) {
      const s = snapshot(selector);
      throw new Error(`layout never settled (${s.pages.length} page(s))`);
    }
    await sleep(tickMs);
    const s = snapshot(selector);
    if (s.pages.length === 0) { lastKey = ""; since = performance.now(); continue; }
    if (s.key !== lastKey) { lastKey = s.key; since = performance.now(); continue; }
    if (document.fonts && document.fonts.status !== "loaded") { since = performance.now(); continue; }
    if (performance.now() - since < stableMs) continue;
    // Two animation frames so the last layout pass has painted.
    await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
    const fin = snapshot(selector);
    if (fin.key !== lastKey) { lastKey = fin.key; since = performance.now(); continue; }
    installPrintRules(fin.pages);
    window.__editorPageCount = fin.pages.length;
    window.__editorHasContent = fin.text > 0 || fin.media > 0;
    return { pages: fin.pages.length, hasContent: window.__editorHasContent };
  }
}

export function installPrintRules(pages) {
  const roots = new Set([document]);
  const ancestors = new Set();
  for (const p of pages) {
    p.setAttribute("data-cap-page", "");
    let n = parentAcross(p);
    while (n && n !== document.documentElement) {
      if (ancestors.has(n)) break;
      ancestors.add(n);
      n = parentAcross(n);
    }
    let r = p.getRootNode();
    while (r && r !== document) { roots.add(r); r = r.host ? r.host.getRootNode() : null; }
  }
  const pageSet = new Set(pages);
  for (const a of ancestors) {
    a.setAttribute("data-cap-anc", "");
    const kids = [...a.children];
    if (a.shadowRoot) kids.push(...a.shadowRoot.children);
    for (const k of kids) {
      if (!ancestors.has(k) && !pageSet.has(k) && k.tagName !== "STYLE" && k.tagName !== "LINK") {
        k.setAttribute("data-cap-hide", "");
      }
    }
  }
  // One named @page per distinct page-box size (CSS px, from the laid-out box).
  const sizes = new Map();
  pages.forEach((p, i) => {
    const w = p.offsetWidth || p.getBoundingClientRect().width;
    const h = p.offsetHeight || p.getBoundingClientRect().height;
    const name = `cap${Math.round(w * 100)}x${Math.round(h * 100)}`;
    sizes.set(name, [w, h]);
    p.setAttribute("data-cap-size", name);
    if (i === pages.length - 1) p.setAttribute("data-cap-last", "");
  });
  const named = [...sizes].map(([n, [w, h]]) =>
    `@page ${n} { size: ${w.toFixed(3)}px ${h.toFixed(3)}px; margin: 0; }\n` +
    `[data-cap-size="${n}"] { page: ${n} !important; }`).join("\n");
  const css = `
@media print {
  @page { margin: 0; }
  ${named}
  html, body { margin: 0 !important; padding: 0 !important; background: #fff !important;
    height: auto !important; overflow: visible !important; }
  [data-cap-hide] { display: none !important; }
  [data-cap-anc] { display: block !important; position: static !important; overflow: visible !important;
    height: auto !important; min-height: 0 !important; max-height: none !important;
    width: auto !important; min-width: 0 !important; max-width: none !important;
    margin: 0 !important; padding: 0 !important; border: 0 !important; gap: 0 !important;
    transform: none !important; contain: none !important; box-shadow: none !important;
    background: transparent !important; content-visibility: visible !important; }
  [data-cap-page] { position: relative !important; top: auto !important; left: auto !important;
    right: auto !important; bottom: auto !important; margin: 0 !important; box-shadow: none !important;
    transform: none !important; float: none !important; break-inside: avoid; break-after: page;
    overflow: hidden !important; content-visibility: visible !important; }
  [data-cap-last] { break-after: auto; }
}`;
  for (const r of roots) {
    const st = document.createElement("style");
    st.setAttribute("data-cap-style", "");
    st.textContent = css;
    (r === document ? document.head : r).appendChild(st);
  }
}
