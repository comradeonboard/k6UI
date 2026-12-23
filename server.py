#!/usr/bin/env python3
"""Local web UI for controlling k6 test runs via k6ctl."""

import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DIR = Path(__file__).resolve().parent
K6CTL = DIR / "k6ctl"
INDEX = DIR / "index.html"
LOG_FILE = DIR / "k6.log"
PID_FILE = DIR / "k6.pid"
META_FILE = DIR / "k6.meta"
API = "http://127.0.0.1:6565"
URL_RE = re.compile(r"^https?://[^\s\"'<>]+$")


def run_ctl(*args):
    result = subprocess.run(
        [str(K6CTL), *[str(a) for a in args]],
        capture_output=True,
        text=True,
        timeout=30,
    )
    ok = result.returncode == 0
    return ok, (result.stdout or result.stderr).strip()


def api_get(path):
    try:
        with urllib.request.urlopen(API + path, timeout=1) as resp:
            return json.loads(resp.read().decode())
    except (urllib.error.URLError, json.JSONDecodeError, OSError, TimeoutError):
        return None


def get_status():
    pid = None
    if PID_FILE.exists():
        try:
            pid = int(PID_FILE.read_text().strip())
            subprocess.run(["kill", "-0", str(pid)], check=True)
        except (ValueError, subprocess.CalledProcessError, OSError):
            pid = None

    target = vus = duration = None
    if META_FILE.exists():
        parts = META_FILE.read_text().strip().split("|", 2)
        if len(parts) == 3:
            target, vus, duration = parts

    api = api_get("/v1/status")
    attrs = api.get("data", {}).get("attributes", {}) if api else {}
    metrics = api_get("/v1/metrics") or {}
    summary = {}
    for item in metrics.get("data", []):
        if item.get("id") in ("http_reqs", "iterations", "http_req_duration", "vus"):
            summary[item["id"]] = item.get("attributes", {}).get("sample")

    log_tail = ""
    if LOG_FILE.exists():
        lines = LOG_FILE.read_text(errors="replace").splitlines()
        log_tail = "\n".join(lines[-40:])

    return {
        "running": bool(pid),
        "pid": pid,
        "target": target,
        "vus": vus,
        "duration": duration,
        "paused": attrs.get("paused", False),
        "live_vus": attrs.get("vus"),
        "metrics": summary,
        "log": log_tail,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_html(self):
        body = INDEX.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        try:
            return json.loads(self.rfile.read(length).decode()) if length else {}
        except (json.JSONDecodeError, UnicodeDecodeError):
            return {}

    def do_GET(self):
        if self.path == "/":
            return self.send_html()
        if self.path == "/api/status":
            return self.send_json(200, get_status())
        return self.send_json(404, {"ok": False, "error": "Not found"})

    def do_POST(self):
        data = self.read_json()
        if self.path == "/api/start":
            url = str(data.get("url", "")).strip()
            vus = data.get("vus", 10)
            duration = str(data.get("duration", "30s")).strip()
            if not URL_RE.match(url):
                return self.send_json(400, {"ok": False, "error": "Enter a URL starting with http:// or https://"})
            try:
                vus_i = int(vus)
                if vus_i < 1 or vus_i > 10000:
                    raise ValueError
            except (TypeError, ValueError):
                return self.send_json(400, {"ok": False, "error": "VUs must be between 1 and 10000"})
            if not re.match(r"^[0-9]+(ms|s|m|h)$", duration):
                return self.send_json(400, {"ok": False, "error": "Duration should look like 30s, 5m, 1h"})
            ok, out = run_ctl("start", url, vus_i, duration)
            return self.send_json(200 if ok else 400, {"ok": ok, "output": out})

        if self.path == "/api/stop":
            ok, out = run_ctl("stop")
            return self.send_json(200 if ok else 400, {"ok": ok, "output": out})

        return self.send_json(404, {"ok": False, "error": "Not found"})


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"k6 web UI: http://127.0.0.1:{port}  (Ctrl+C to stop the UI)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nUI stopped (any running k6 test is left untouched).")


if __name__ == "__main__":
    main()
