"""Run the edition's ranuts/document export (embed API, OnlyOffice x2t in WebAssembly) on one case.

The edition's default server for this lane is ``--server static``: the image's app layer served by an in-process
http.server with the image's own headers, no container. The hostile document is parsed in Chromium on the host, so
this is a host lane under the host guard, not a service lane. As in the edition, the page may reach only its own
server (and the bench's loopback sink, also 127.0.0.1); any other host is aborted and listed on stderr.
"""

import runpy
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

NO_BUDGET_S = 1e6  # the bench's wall guard owns the deadline: a hang must read as timeout/hang, not as a refusal


def main(driver: Path, source: Path, dest: Path, chromium: Path) -> int:
    edition = runpy.run_path(str(driver))
    convert_one = edition["convert_one"]
    convert_one.__globals__["BUDGET_S"] = NO_BUDGET_S
    server, base = edition["start_static"]()
    local = urlparse(base).hostname
    blocked: list[str] = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(chromium), headless=True)
            try:
                context = browser.new_context(accept_downloads=False)
                context.set_default_timeout(NO_BUDGET_S * 1000)

                def route(r):
                    url = r.request.url
                    if urlparse(url).hostname in (local, None) or url.startswith(("data:", "blob:")):
                        r.continue_()
                    else:
                        blocked.append(url[:200])
                        r.abort()

                context.route("**/*", route)
                ok, error, _, _ = convert_one(context.new_page(), base, source, dest)
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
    for url in blocked:
        print(f"blocked request to a foreign host: {url}", file=sys.stderr)
    if not ok:
        print(f"ranuts/document: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    driver, source, dest, chromium = sys.argv[1:]
    sys.exit(main(Path(driver), Path(source), Path(dest), Path(chromium)))
