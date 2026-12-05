#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_HOME="${XDG_DATA_HOME:-$HOME/.local/share}"
APP_DIR="$DATA_HOME/applications"
ICON_DIR="$DATA_HOME/icons/hicolor/scalable/apps"

mkdir -p "$APP_DIR" "$ICON_DIR"
rm -f "$APP_DIR/io.github.keymacro.Fedora.desktop"

cp "$SCRIPT_DIR/data/io.github.tuberken.KeyMacro.svg" "$ICON_DIR/io.github.tuberken.KeyMacro.svg"

cat > "$APP_DIR/io.github.tuberken.KeyMacro.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=KeyMacro
Comment=Keyboard and mouse macro tool with randomized delays
Exec=/usr/bin/python3 $SCRIPT_DIR/main.py
Path=$SCRIPT_DIR
Icon=io.github.tuberken.KeyMacro
Terminal=false
Categories=Utility;GTK;
StartupNotify=true
StartupWMClass=io.github.tuberken.KeyMacro
EOF

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "$APP_DIR" || true
fi

echo "Installed KeyMacro desktop entry to $APP_DIR/io.github.tuberken.KeyMacro.desktop"
