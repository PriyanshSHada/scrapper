#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
PREFIX="${PREFIX:-$HOME/.local}"
BINDIR="$PREFIX/bin"
APPDIR="$PREFIX/share/scrapeforge"
VENV="$APPDIR/.venv"

command -v python3 >/dev/null 2>&1 || {
  echo "Python 3.11 or newer is required." >&2
  exit 1
}

python3 - <<'PY'
import sys
if sys.version_info < (3, 11):
    raise SystemExit("Python 3.11 or newer is required.")
PY

mkdir -p "$APPDIR" "$BINDIR" "$PREFIX/share/applications"
rm -rf "$APPDIR/scrapeforge" "$APPDIR/pyproject.toml" "$APPDIR/README.md" "$APPDIR/config.yaml"
mkdir -p "$APPDIR/scrapeforge"
tar -C "$PROJECT_ROOT/scrapeforge" \
  --exclude='./build' --exclude='./dist' --exclude='./data' \
  --exclude='./evidence' --exclude='__pycache__' -cf - . |
  tar -C "$APPDIR/scrapeforge" -xf -
cp "$PROJECT_ROOT/pyproject.toml" "$PROJECT_ROOT/README.md" "$PROJECT_ROOT/config.yaml" "$APPDIR/"

python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install --upgrade pip
"$VENV/bin/python" -m pip install "$APPDIR"
"$VENV/bin/python" -m playwright install chromium

ln -sfn "$VENV/bin/scrapeforge" "$BINDIR/scrapeforge"
ln -sfn "$VENV/bin/scrapeforge-gui" "$BINDIR/scrapeforge-gui"

cat > "$PREFIX/share/applications/scrapeforge.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ScrapeForge
Comment=Web scraping and intelligence framework
Exec=$BINDIR/scrapeforge-gui
Icon=applications-internet
Terminal=false
Categories=Utility;Development;
EOF

chmod +x "$PREFIX/share/applications/scrapeforge.desktop"
echo "ScrapeForge installed. Run: scrapeforge --help"
