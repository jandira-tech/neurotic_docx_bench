"""Run the edition's existing editor page renderer on one verified control."""

import runpy
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def main(driver: Path, name: str, source: Path, dest: Path, chromium: Path) -> None:
    edition = runpy.run_path(str(driver))
    config = edition["LANES"][name]
    dist = driver.parent / config["dir"] / "dist"
    if not (dist / "index.html").is_file():
        raise FileNotFoundError(f"edition editor build missing: {dist}")
    server, url = edition["start_server"](dist)
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(chromium))
            try:
                page = browser.new_page()
                if config["query"]:
                    url += "?" + config["query"]
                ok, reason, _ = edition["render_one"](page, url, source, dest, config["page_selector"])
                if not ok:
                    raise RuntimeError(reason)
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    driver, name, source, dest, chromium = sys.argv[1:]
    main(Path(driver), name, Path(source), Path(dest), Path(chromium))
