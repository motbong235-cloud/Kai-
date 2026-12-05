#!/usr/bin/env python3
"""Tiny JLA relay for Termux (stdlib only). Forwards ONLY the two JLA API paths from your phone's IP.
  export RELAY_TOKEN='long-random-secret'      # same value as Render env JLA_RELAY_TOKEN
  python jla_relay.py                          # listens on 0.0.0.0:8787
Then expose it with a tunnel and point the bot's JLA_CREATE_URL / JLA_CHECK_URL to it.
"""
import hmac, json, os, urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.environ.get("RELAY_TOKEN", "")
UPSTREAM = "https://payway.jlastore.com"
ALLOWED = {"/api/create-tran", "/api/check-payment-status"}
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

class H(BaseHTTPRequestHandler):
    def _send(self, code, body):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._send(200, b'{"ok":true,"relay":"jla"}')

    def do_POST(self):
        if not TOKEN or not hmac.compare_digest(self.headers.get("X-Relay-Token", ""), TOKEN):
            return self._send(401, b'{"error":"unauthorized"}')
        if self.path not in ALLOWED:
            return self._send(404, b'{"error":"not allowed"}')
        n = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(min(n, 20000))
        req = urllib.request.Request(UPSTREAM + self.path, data=data, method="POST", headers={
            "Content-Type": "application/json", "Accept": "application/json", "User-Agent": UA,
            "Origin": UPSTREAM, "Referer": UPSTREAM + "/"})
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                code, body = r.status, r.read()
        except urllib.error.HTTPError as e:
            code, body = e.code, e.read()
        except Exception as e:
            code, body = 502, json.dumps({"error": "relay upstream failed", "details": str(e)}).encode()
        self._send(code, body)

    def log_message(self, *a):
        pass

if not TOKEN:
    raise SystemExit("Set RELAY_TOKEN first")
print("JLA relay on :8787")
ThreadingHTTPServer(("0.0.0.0", 8787), H).serve_forever()
