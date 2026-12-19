"""Windows copy of results/edition_2612/mcp_client.py (docs/WINCONVERT.md), two changes: the convert output
is named from the set's `stem` column (the VM mirror renames inputs to in/NNNN.docx, so the docx stem no longer
names the document; `stem` is the same <state>__<docx stem> the Mac copy builds), and --limit N (a trial).

A minimal MCP stdio client for the edition's MCP lanes: the server is the tool under test.

    uv run python results/edition_2612/mcp_client.py tools -- <server argv...>
    uv run python results/edition_2612/mcp_client.py redline --lane L --tool T --args JSON \
        --manifest results/redlines_0929_full/set-redline_1000_pairs.csv -- <server argv...>
    uv run python results/edition_2612/mcp_client.py convert --lane L --tool T --args JSON -- <server argv...>

One server process for the whole lane (as an agent host keeps one), newline-delimited JSON-RPC 2.0
over its stdin/stdout, `initialize` then `notifications/initialized`, then one `tools/call` per
document. ``--args`` is the tool's argument object with ``{base}``, ``{next}``, ``{out}`` (redline)
or ``{input}``, ``{out}`` (convert) placeholders, all absolute paths; each server writes the file
itself, as it would for an agent. A call that answers ``isError`` or writes nothing is a
generate failure, recorded like the other generators' (``generate_failures.json`` and
``generate_timings.json`` beside ``docx/`` or ``pdf/``) — never retried, never aborting the lane.
A call that outlasts ``--timeout`` restarts the server (counted in the failures).
"""

from __future__ import annotations

import argparse
import base64
import csv
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

PROTOCOL = '2025-06-18'


class Server:
    def __init__(self, argv: list[str], cwd: str | None = None) -> None:
        self.argv, self.cwd = argv, cwd
        self.next_id = 0
        self.start()

    def start(self) -> None:
        self.proc = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=open(os.devnull, 'w') if not os.environ.get('MCP_STDERR') else None,
                                     text=True, bufsize=1, cwd=self.cwd)
        # each server process gets its own queue: a reader thread of a server that was replaced
        # must not drop its end-of-stream marker into the new one's
        self.lines: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._pump, args=(self.proc, self.lines), daemon=True).start()
        init = self.request('initialize', {
            'protocolVersion': PROTOCOL, 'capabilities': {},
            'clientInfo': {'name': 'neurotic-docx-bench', 'version': '1'}}, timeout=120)
        self.info = init.get('result', {}).get('serverInfo', {})
        self.notify('notifications/initialized')

    @staticmethod
    def _pump(proc: subprocess.Popen, lines: queue.Queue) -> None:
        for line in proc.stdout:  # type: ignore[union-attr]
            lines.put(line)
        lines.put(None)

    def notify(self, method: str, params: dict | None = None) -> None:
        self._send({'jsonrpc': '2.0', 'method': method, **({'params': params} if params else {})})

    def _send(self, msg: dict) -> None:
        self.proc.stdin.write(json.dumps(msg) + '\n')  # type: ignore[union-attr]
        self.proc.stdin.flush()  # type: ignore[union-attr]

    def request(self, method: str, params: dict, timeout: float) -> dict:
        self.next_id += 1
        rid = self.next_id
        self._send({'jsonrpc': '2.0', 'id': rid, 'method': method, 'params': params})
        deadline = time.monotonic() + timeout
        while True:
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError(f'{method}: no answer in {timeout:.0f} s')
            try:
                line = self.lines.get(timeout=left)
            except queue.Empty:
                continue
            if line is None:
                raise RuntimeError(f'server exited (rc {self.proc.poll()})')
            line = line.strip()
            if not line.startswith('{'):
                continue
            try:  # a server's own log line on stdout is not a message: the MCP SDK clients report it and read on
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(msg, dict):
                continue
            if msg.get('id') == rid and ('result' in msg or 'error' in msg):
                return msg

    def call(self, tool: str, args: dict, timeout: float) -> dict:
        msg = self.request('tools/call', {'name': tool, 'arguments': args}, timeout)
        if 'error' in msg:
            raise RuntimeError(f'JSON-RPC error {msg["error"].get("code")}: {msg["error"].get("message")}')
        result = msg['result']
        if result.get('isError'):
            text = ' '.join(c.get('text', '') for c in result.get('content', []) if c.get('type') == 'text')
            raise RuntimeError(f'tool error: {text[:500]}')
        return result

    def restart(self) -> None:
        self.close()
        self.start()

    def close(self) -> None:
        try:
            self.proc.stdin.close()  # type: ignore[union-attr]
            self.proc.wait(timeout=5)
        except Exception:
            self.proc.kill()


def fill(template: str, **values: str) -> dict:
    text = template
    for key, value in values.items():
        text = text.replace('{' + key + '}', json.dumps(value)[1:-1])
    return json.loads(text)


def save_blob(result: dict, out: Path) -> None:
    """Write the first embedded resource blob of a tool result (servers that return the file, e.g. weavon mcp)."""
    for c in result.get('content', []):
        blob = (c.get('resource') or {}).get('blob') if c.get('type') == 'resource' else None
        if blob:
            out.write_bytes(base64.b64decode(blob))
            return


def run(server: Server, jobs: list[tuple[str, dict, Path]], tool: str, out_dir: Path, timeout: float,
        blob: bool = False) -> None:
    failures, timings = [], {}
    for i, (doc, args, out) in enumerate(jobs, 1):
        if out.is_file() and out.stat().st_size > 0:
            continue
        t0 = time.perf_counter()
        try:
            result = server.call(tool, args, timeout)
            if blob:
                save_blob(result, out)
            if not out.is_file() or out.stat().st_size == 0:
                raise RuntimeError(f'the server answered but wrote nothing at {out}')
            timings[doc] = time.perf_counter() - t0
        except TimeoutError as e:
            failures.append({'doc': doc, 'stage': 'generate', 'error': str(e)})
            server.restart()
        except Exception as e:  # noqa: BLE001 - a tool error is the document's result, not the lane's
            failures.append({'doc': doc, 'stage': 'generate', 'error': str(e)[:600]})
            if server.proc.poll() is not None:
                server.restart()
        if i % 50 == 0:
            print(f'{i}/{len(jobs)} done, {len(failures)} failed', flush=True)
    run_dir = out_dir.parent
    (run_dir / 'generate_failures.json').write_text(json.dumps(failures, indent=2))
    (run_dir / 'generate_timings.json').write_text(json.dumps(timings))
    print(f'wrote {len(jobs) - len(failures)} of {len(jobs)}; {len(failures)} failed; server {server.info}')


def main() -> None:
    argv = sys.argv[1:]
    if '--' not in argv:
        sys.exit('usage: mcp_client.py MODE [options] -- <server argv>')
    split = argv.index('--')
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['tools', 'redline', 'convert'])
    ap.add_argument('--lane')
    ap.add_argument('--tool')
    ap.add_argument('--args', help='argument object template (JSON)')
    ap.add_argument('--manifest', default='results/redlines_0929_full/set-redline_1000_pairs.csv')
    ap.add_argument('--convert-set', default='results/sets/convert_1000.csv')
    ap.add_argument('--source-dir', default='corpus/word')
    ap.add_argument('--timeout', type=float, default=300)
    ap.add_argument('--cwd')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--relative', action='store_true',
                    help='send paths relative to the bench root (servers that refuse absolute paths, e.g. jubarte mcp)')
    ap.add_argument('--save-blob', action='store_true',
                    help='the tool returns the file as an embedded resource blob instead of writing {out}: save it there')
    opts = ap.parse_args(argv[:split])
    server = Server(argv[split + 1:], cwd=opts.cwd)
    try:
        if opts.mode == 'tools':
            tools = server.request('tools/list', {}, timeout=60)['result']['tools']
            print(json.dumps({'server': server.info, 'tools': tools}, indent=1))
            return
        root = Path.cwd()

        def p(path: Path) -> str:
            # jubarte's MCP server refuses a relative path with backslashes as unsafe (PATH_REFUSED, 2026-12-16);
            # Windows takes forward slashes, so a relative path is sent in POSIX form
            return path.relative_to(root).as_posix() if opts.relative else str(path)

        if opts.mode == 'redline':
            out_dir = root / 'results/redlines_0929_full' / opts.lane / 'docx'
            out_dir.mkdir(parents=True, exist_ok=True)
            with open(opts.manifest) as fh:
                rows = list(csv.DictReader(fh))
            jobs = []
            for r in rows:
                out = out_dir / f'{r["key"]}_{opts.lane}.docx'
                base = root / opts.source_dir / f'{r["base"]}.docx'
                nxt = root / opts.source_dir / f'{r["next"]}.docx'
                jobs.append((r['key'], fill(opts.args, base=p(base), next=p(nxt), out=p(out)), out))
        else:
            out_dir = root / 'results/edition_2612/work/convert' / opts.lane / 'pdf'
            out_dir.mkdir(parents=True, exist_ok=True)
            with open(opts.convert_set) as fh:
                rows = list(csv.DictReader(fh))
            if opts.limit:
                rows = rows[:opts.limit]
            jobs = []
            for r in rows:
                out = out_dir / f'{r["stem"]}.pdf'
                jobs.append((r['stem'], fill(opts.args, input=p(root / r['docx']), out=p(out)), out))
        run(server, jobs, opts.tool, out_dir, opts.timeout, opts.save_blob)
    finally:
        server.close()


if __name__ == '__main__':
    main()
