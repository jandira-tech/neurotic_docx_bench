"""Use the edition's stdio MCP client for one call, with the disposable workspace as root."""

import json
import runpy
import sys
from pathlib import Path


def main(args: list[str]) -> None:
    driver, name, parameters, *server_argv = args
    server_type = runpy.run_path(driver)["Server"]
    server = server_type(server_argv, cwd=str(Path.cwd()))
    try:
        server.call(name, json.loads(parameters), timeout=300)
    finally:
        server.close()


if __name__ == "__main__":
    main(sys.argv[1:])
