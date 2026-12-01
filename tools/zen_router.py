
#!/usr/bin/env python3
"""zen-router — один вход, разные выходы по ключу.

OpenCode умеет один baseURL на провайдера, а multikey меняет только ключ.
Этот прокси читает Authorization, сопоставляет ключ с выходом sing-box
(127.0.0.1:1900N) и туннелирует запрос к opencode.ai через нужный узел.

    python3 tools/zen_router.py            # 127.0.0.1:19000
"""
from __future__ import annotations

import http.client
import json
import pathlib
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UPSTREAM = "opencode.ai"
ROUTER_PORT = 19000
BASE_PORT = 19001

#: Ключ -> порт выхода. Порядок совпадает с порядком ключей в auth.json.
KEYS = [
    "oc_sk_e989c5c28eed_MHWhw1AwgAfo1uuDv4i9edTTiNO5Wtac",
    "oc_sk_d6c58e2efaa2_oxhCZBnjIw5-chPeHu0x3Fh3NRd8gzfY",
    "oc_sk_cfa93b48490d_hUnIJBZ-CSYEIL43ZDwVIX7OySMGddMv",
    "oc_sk_1009ef29210c_Tbq3nRGVzMI6QAha2xn0PeW531FVYnin",
]
#: Выходы подобраны по факту: 19002 (Франкфурт) не отдаёт трафик, 19006 — запас.
PORTS = [19001, 19003, 19004, 19005]
MAP = {k: p for k, p in zip(KEYS, PORTS)}

HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
       "te", "trailers", "transfer-encoding", "upgrade", "content-length"}


def pick_port(header: str) -> int:
    for k, p in MAP.items():
        if k in header:
            return p
    return PORTS[0]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _log(self, note):
        print("%s %s auth=%s -> port=%s" % (
            self.command, self.path[:40],
            (self.headers.get("Authorization") or "")[:12], note), flush=True)

    def _proxy(self):
        auth = self.headers.get("Authorization", "")
        port = pick_port(auth)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else None
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        headers["Host"] = UPSTREAM
        self._log(port)
        conn = None
        try:
            last = None
            for attempt in (0, 1):
                conn = http.client.HTTPSConnection("127.0.0.1", port, timeout=600)
                try:
                    # CONNECT через локальный sing-box к upstream, затем TLS.
                    conn.set_tunnel(UPSTREAM, 443)
                    conn.request(self.command, self.path, body=body, headers=headers)
                    resp = conn.getresponse()
                    break
                except Exception as e:
                    last = e
                    try:
                        conn.close()
                    except Exception:
                        pass
                    conn = None
                    if attempt == 1:
                        raise last
            self.send_response(resp.status)
            for k, v in resp.getheaders():
                if k.lower() in HOP:
                    continue
                self.send_header(k, v)
            self.send_header("Connection", "close")
            self.end_headers()
            while True:
                chunk = resp.read(8192)
                if not chunk:
                    break
                self.wfile.write(chunk)
                self.wfile.flush()
        except Exception as e:
            payload = json.dumps({"error": {"type": "router", "message": str(e)}}).encode()
            self.send_response(502)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(payload)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    do_GET = _proxy
    do_POST = _proxy
    do_PUT = _proxy
    do_DELETE = _proxy
    do_PATCH = _proxy
    do_OPTIONS = _proxy


def main() -> int:
    srv = ThreadingHTTPServer(("127.0.0.1", ROUTER_PORT), Handler)
    print("zen-router on http://127.0.0.1:%d -> %s" % (ROUTER_PORT, UPSTREAM), flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
