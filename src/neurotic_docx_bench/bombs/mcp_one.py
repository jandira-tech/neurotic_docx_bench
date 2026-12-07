"""Use the edition's stdio MCP client for one call, with the disposable workspace as root.

MCP_SAVE_BLOB=<path>: the tool returns its file as an embedded resource blob (weavon mcp) instead of writing one;
save that blob at <path>, relative to the workspace (the edition client's save_blob).
"""

import json
import os
import runpy
import sys
from pathlib import Path


def main(args: list[str]) -> None:
    driver, name, parameters, *server_argv = args
    client = runpy.run_path(driver)
    server = client["Server"](server_argv, cwd=str(Path.cwd()))
    try:
        result = server.call(name, json.loads(parameters), timeout=300)
        if blob_out := os.environ.get("MCP_SAVE_BLOB"):
            client["save_blob"](result, Path(blob_out))
    finally:
        server.close()


if __name__ == "__main__":
    main(sys.argv[1:])
