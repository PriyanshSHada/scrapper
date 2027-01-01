#!/usr/bin/env bash
set -euo pipefail

PREFIX="${PREFIX:-$HOME/.local}"
rm -f "$PREFIX/bin/scrapeforge" "$PREFIX/bin/scrapeforge-gui"
rm -f "$PREFIX/share/applications/scrapeforge.desktop"
rm -rf "$PREFIX/share/scrapeforge"
echo "ScrapeForge uninstalled."
