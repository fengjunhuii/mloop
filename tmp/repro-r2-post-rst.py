"""Reproduce the r2 smoke failure: POST 405 responses lost to an RST race.

Run 173546 r2 basis: tests/test_dashboard.py::test_error_paths_404_400_405 lost
the POST 405 to ConnectionAbortedError (WinError 10053) - the server closed the
socket without reading the request body, so Windows sent RST and the client
lost the already-sent response. Modes:

  fast  urllib loop, no artificial delays - the benign case (body coalesces
        with headers into the server's first buffered read, so close() sees an
        empty receive queue and sends FIN, not RST).
  split raw socket: headers sent, small delay, then body; response read after
        another delay. The body segment lands after the server parsed the
        headers and stays unread in the kernel queue -> RST on close -> the
        client loses the response. This creates the race window that full-suite
        CPU contention opened intermittently; it is deterministic here.

Exit 1 if any 405 response is lost. Usage:
  python tmp/repro-r2-post-rst.py fast [N]
  python tmp/repro-r2-post-rst.py split [N]
"""

import http.client
import socket
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mloop.dashboard import BoardServer  # noqa: E402


def fast_loop(base: str, n: int) -> tuple[int, int]:
    ok = lost = 0
    for i in range(n):
        req = urllib.request.Request(f"{base}/api/goals/x", method="POST", data=b"{}")
        try:
            urllib.request.urlopen(req, timeout=10)
            print(f"#{i}: UNEXPECTED 2xx")
            lost += 1
        except urllib.error.HTTPError as error:
            if error.code != 405:
                print(f"#{i}: WRONG STATUS {error.code}")
                lost += 1
            else:
                ok += 1
        except Exception as error:  # noqa: BLE001 - classify and keep going
            lost += 1
            print(f"#{i}: LOST {type(error).__name__}: {error}")
    return ok, lost


def split_send(base: str, n: int) -> tuple[int, int]:
    host = "127.0.0.1"
    port = int(base.rsplit(":", 1)[1])
    ok = lost = 0
    for i in range(n):
        try:
            with socket.create_connection((host, port), timeout=10) as sock:
                head = (
                    b"POST /api/goals/x HTTP/1.0\r\nHost: " + base.encode() + b"\r\n"
                    b"Content-Length: 2\r\n\r\n"
                )
                sock.sendall(head)
                time.sleep(0.01)
                sock.sendall(b"{}")
                time.sleep(0.02)
                data = sock.recv(4096)
            if b" 405 " in data:
                ok += 1
            else:
                lost += 1
                print(f"#{i}: LOST/WRONG reply={data[:60]!r}")
        except OSError as error:
            lost += 1
            print(f"#{i}: LOST {type(error).__name__}: {error}")
    return ok, lost


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else "fast"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 100
    with tempfile.TemporaryDirectory() as td:
        server = BoardServer(Path(td), 0)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{port}"
        if mode == "fast":
            ok, lost = fast_loop(base, n)
        elif mode == "split":
            ok, lost = split_send(base, n)
        else:
            print(f"unknown mode: {mode}")
            return 2
        server.shutdown()
        server.server_close()
    print(f"mode={mode} n={n} ok={ok} lost={lost}")
    return 1 if lost else 0


if __name__ == "__main__":
    raise SystemExit(main())
