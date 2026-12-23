# k6-UI

A simple controller + local web UI for running [Grafana k6](https://k6.io/) load tests against any website you choose.

Pick a target URL, number of virtual users (VUs), and duration — then start or stop with one command or with buttons in your browser.

## Features

- **One-command start/stop** via `k6ctl`, no test script editing needed
- **Target selection** by URL: `k6ctl start https://example.com 10 5m`
- **Local web UI** with a website input, VUs, duration, Start/Stop buttons, live metrics, and log tail
- **Graceful stop** through the k6 REST API (with a signal fallback)
- **Live status** showing PID, target, requests, iterations, and latency

## Prerequisites

- **k6 v2.x** (`k6 version` to check)
- **bash**, **curl**, and **python3** (standard library only, no pip packages)

## Installation

### 1. Install k6 (if you don't have it already)

**Debian / Ubuntu / Parrot (x86_64) — download the official binary:**

```bash
VERSION=v2.4.0
curl -fL -o /tmp/k6.tar.gz \
  "https://github.com/grafana/k6/releases/download/${VERSION}/k6-${VERSION}-linux-amd64.tar.gz"
tar -xzf /tmp/k6.tar.gz -C /tmp
sudo install -m 755 "/tmp/k6-${VERSION}-linux-amd64/k6" /usr/local/bin/k6
k6 version
```

Or install the `.deb` package from the same release page:

```bash
curl -fL -o /tmp/k6.deb \
  "https://github.com/grafana/k6/releases/download/v2.4.0/k6-v2.4.0-linux-amd64.deb"
sudo apt install /tmp/k6.deb
```

For other platforms, see the [k6 installation docs](https://grafana.com/docs/k6/latest/set-up/install-k6/).

### 2. Install this tool

Clone the repo and run the installer:

```bash
git clone https://github.com/comradeonboard/k6-UI.git
cd k6-UI
./install.sh
```

`install.sh` copies a symlink of `k6ctl` into `~/.local/bin/k6ctl` (and checks that k6 is available). If `~/.local/bin` is not on your `PATH`, add this to `~/.bashrc` or `~/.zshrc`:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Verify:

```bash
k6ctl help
```

**Manual alternative** (no installer):

```bash
chmod +x k6ctl server.py
ln -s "$(pwd)/k6ctl" "$HOME/.local/bin/k6ctl"
```

## Usage

### Command line

```bash
# Start a test: URL [VUs] [duration]  (defaults: 10 VUs, 30s)
k6ctl start https://example.com
k6ctl start https://example.com 20 2m

# Stop the running test
k6ctl stop

# Show running status, target, and live k6 API status
k6ctl status

# Show the last lines of the k6 log (or pass a line count)
k6ctl log
k6ctl log 50

# Show all commands
k6ctl help
```

The test ends automatically when its duration is up; `k6ctl stop` is for stopping it early.

### Web UI

```bash
k6ctl ui            # starts on http://127.0.0.1:8080
k6ctl ui 9000       # custom port
```

Open `http://127.0.0.1:8080` in your browser, enter a **Target website**, **Virtual users**, and **Duration**, then click **Start test** or **Stop test**. The page refreshes every 1.5s with live request/iteration counts, average latency, and the k6 log tail.

Press `Ctrl+C` in the terminal to close the UI server; any running k6 test is left untouched.

## How it works

```
Browser (index.html)  ──HTTP JSON──►  server.py (127.0.0.1:8080)
                                           │ subprocess
                                           ▼
Terminal: k6ctl  ─────────────────────►  k6ctl start <url> <vus> <duration>
                                           │
                                           ├─ writes k6.pid / k6.meta / k6.log
                                           └─ launches k6 run -a 127.0.0.1:6565
                                                 -e TARGET=... -e VUS=... -e DURATION=...
                                                      │
                                    ┌─────────────────┴─────────────────┐
                                    │ HTTP requests to target website   │
                                    │ k6 REST API (:6565) for control   │
                                    └───────────────────────────────────┘
```

1. **`k6ctl start`** validates the URL/VUs/duration, then launches `k6 run` in the background with the REST API enabled on `127.0.0.1:6565`. It saves the process ID (`k6.pid`), the selected settings (`k6.meta`), and redirects output to `k6.log`.
2. **Target selection** works through environment variables (`-e TARGET=...`, `-e VUS=...`, `-e DURATION=...`) read by `loadtest.js`. Each virtual user repeatedly calls `http.get(__ENV.TARGET)` and checks that the status is `< 400`.
3. **`k6ctl stop`** sends `PATCH http://127.0.0.1:6565/v1/status` with `{"data":{"type":"status","id":"default","attributes":{"stopped":true}}}`, which tells k6 to stop gracefully and print its summary. If the API isn't reachable, it falls back to `kill -INT <pid>`.
4. **`k6ctl status`** checks the PID file and queries `/v1/status`, so it reflects whether the run is still alive.
5. **`server.py`** is a small Python standard-library HTTP server bound to `127.0.0.1` only. It serves `index.html`, exposes `/api/start`, `/api/stop`, and `/api/status`, calls `k6ctl` via `subprocess` (no shell), and reads `/v1/metrics` from k6 for the live stats.

## Project structure

| File | Purpose |
|---|---|
| `k6ctl` | Bash CLI controller (start / stop / status / log / ui) |
| `loadtest.js` | k6 test script that reads `TARGET`, `VUS`, `DURATION` |
| `server.py` | Local JSON API + static file server for the web UI |
| `index.html` | Web UI page |
| `install.sh` | Symlinks `k6ctl` into `~/.local/bin` |

## Notes & limitations

- In k6 v2.x, the REST API server is **off by default**, so `-a 127.0.0.1:6565` is required for remote stop/status. The old `k6 pause` / `k6 resume` CLI commands were removed, and k6 v2.4.0 does not support live pause or VU changes after a test starts — hence only start/stop/status.
- Only one test is managed at a time; `k6ctl start` asks you to run `k6ctl stop` first if one is active.
- The web UI binds to `127.0.0.1` (localhost only) and is not intended to be exposed to the internet.
- **Only load-test websites you own or have explicit permission to test.** Sending traffic to third-party sites without authorization may be illegal and can disrupt their services.

## License

MIT
