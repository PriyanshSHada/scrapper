#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
VERSION="${VERSION:-0.1.0}"
ARCH="${ARCH:-$(dpkg --print-architecture)}"
BUILD_DIR="$(mktemp -d)"
PACKAGE_DIR="$BUILD_DIR/scrapeforge_${VERSION}_${ARCH}"
OUTPUT_DIR="$PROJECT_ROOT/dist/linux"

trap 'rm -rf "$BUILD_DIR"' EXIT
mkdir -p "$PACKAGE_DIR/DEBIAN" "$PACKAGE_DIR/opt/scrapeforge/scrapeforge" \
  "$PACKAGE_DIR/usr/share/applications"

tar -C "$PROJECT_ROOT/scrapeforge" \
  --exclude='./build' --exclude='./dist' --exclude='./data' \
  --exclude='./evidence' --exclude='__pycache__' -cf - . |
  tar -C "$PACKAGE_DIR/opt/scrapeforge/scrapeforge" -xf -
cp "$PROJECT_ROOT/pyproject.toml" "$PROJECT_ROOT/README.md" \
  "$PROJECT_ROOT/config.yaml" "$PACKAGE_DIR/opt/scrapeforge/"

cat > "$PACKAGE_DIR/DEBIAN/control" <<EOF
Package: scrapeforge
Version: $VERSION
Section: utils
Priority: optional
Architecture: $ARCH
Depends: python3 (>= 3.11), python3-venv, python3-pip
Maintainer: ScrapeForge Team
Description: Web scraping and digital forensics framework
EOF

cat > "$PACKAGE_DIR/DEBIAN/postinst" <<'EOF'
#!/bin/bash
set -e
python3 -m venv /opt/scrapeforge/.venv
/opt/scrapeforge/.venv/bin/python -m pip install --upgrade pip
/opt/scrapeforge/.venv/bin/python -m pip install /opt/scrapeforge
/opt/scrapeforge/.venv/bin/python -m playwright install chromium
ln -sfn /opt/scrapeforge/.venv/bin/scrapeforge /usr/bin/scrapeforge
ln -sfn /opt/scrapeforge/.venv/bin/scrapeforge-gui /usr/bin/scrapeforge-gui
EOF
chmod 755 "$PACKAGE_DIR/DEBIAN/postinst"

cat > "$PACKAGE_DIR/DEBIAN/prerm" <<'EOF'
#!/bin/bash
rm -f /usr/bin/scrapeforge /usr/bin/scrapeforge-gui
EOF
chmod 755 "$PACKAGE_DIR/DEBIAN/prerm"

cat > "$PACKAGE_DIR/usr/share/applications/scrapeforge.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=ScrapeForge
Comment=Web scraping and intelligence framework
Exec=/usr/bin/scrapeforge-gui
Icon=applications-internet
Terminal=false
Categories=Utility;Development;
EOF

mkdir -p "$OUTPUT_DIR"
dpkg-deb --build --root-owner-group "$PACKAGE_DIR" \
  "$OUTPUT_DIR/scrapeforge_${VERSION}_${ARCH}.deb"
echo "Linux package created: $OUTPUT_DIR/scrapeforge_${VERSION}_${ARCH}.deb"
