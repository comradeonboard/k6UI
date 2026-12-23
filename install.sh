#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="$HOME/.local/bin"

mkdir -p "$BIN_DIR"
chmod +x "$DIR/k6ctl" "$DIR/server.py"
ln -sf "$DIR/k6ctl" "$BIN_DIR/k6ctl"

echo "Installed: $BIN_DIR/k6ctl -> $DIR/k6ctl"

case ":$PATH:" in
  *":$BIN_DIR:"*) ;;
  *) echo "Note: $BIN_DIR is not in your PATH. Add 'export PATH=\"\$HOME/.local/bin:\$PATH\"' to your shell profile." ;;
esac

if command -v k6 >/dev/null 2>&1; then
  echo "k6: $(k6 version)"
else
  echo "k6 was not found on PATH. Install k6 first (see README.md -> Install k6)."
fi

echo
echo "Try it:"
echo "  k6ctl start https://example.com 10 30s"
echo "  k6ctl stop"
echo "  k6ctl ui"
