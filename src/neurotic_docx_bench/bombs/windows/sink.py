"""Loopback request sink. Counts every TCP connection to the case ports and keeps each request's first line.

Host lanes run it in a thread of the runner. Docker lanes run this file, unchanged, in a sidecar container that
shares the worker's network namespace (``--network container:<worker>``), so loopback inside ``--network none``
reaches it; the sidecar also listens on 445, where a UNC path would go.
"""

import json
import socket
import sys
import threading

PORTS = (47613,)
SIDECAR_PORTS = (47613, 445)
FIRST_LINE = 512


def _serve(listener: socket.socket, port: int, record) -> None:
    while True:
        try:
            conn, _ = listener.accept()
        except OSError:
            return
        with conn:
            conn.settimeout(2)
            data = b""
            try:
                while b"\n" not in data and len(data) < FIRST_LINE:
                    chunk = conn.recv(FIRST_LINE)
                    if not chunk:
                        break
                    data += chunk
                conn.sendall(b"HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            except OSError:
                pass
        record({"port": port, "line": data.split(b"\r\n", 1)[0][:FIRST_LINE].decode("latin-1")})


class Sink:
    """``with Sink() as sink: ...; sink.requests`` — ``sink.error`` is set if a port could not be bound."""

    def __init__(self, ports: tuple[int, ...] = PORTS) -> None:
        self.ports, self.requests, self.error = ports, [], None
        self._listeners: list[socket.socket] = []
        self._lock = threading.Lock()

    def _record(self, row: dict) -> None:
        with self._lock:
            self.requests.append(row)

    def __enter__(self) -> "Sink":
        for port in self.ports:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                s.listen(64)
            except OSError as exc:
                s.close()
                self.error = f"sink could not bind 127.0.0.1:{port}: {exc}"
                continue
            self._listeners.append(s)
            threading.Thread(target=_serve, args=(s, port, self._record), daemon=True).start()
        return self

    def __exit__(self, *exc) -> None:
        for s in self._listeners:
            s.close()

    def snapshot(self) -> list[dict] | None:
        with self._lock:
            return None if self.error and not self._listeners else list(self.requests)


def main() -> None:
    """Sidecar mode: print one JSON line per connection, flushed."""
    def emit(row: dict) -> None:
        print(json.dumps(row), flush=True)

    ports = tuple(int(p) for p in sys.argv[1:]) or SIDECAR_PORTS
    for port in ports:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("127.0.0.1", port))
        s.listen(64)
        threading.Thread(target=_serve, args=(s, port, emit), daemon=True).start()
    print(json.dumps({"ready": ports}), flush=True)
    threading.Event().wait()


if __name__ == "__main__":
    main()
