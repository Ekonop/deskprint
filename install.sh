#!/usr/bin/env bash
# Deskprint installer: CLI engine always; desktop app when possible.
#   ./install.sh              CLI + Tauri app if already built, else QML GUI
#   ./install.sh --with-app   also build the Tauri app (needs node + cargo)
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/deskprint/gui" \
         "$HOME/.local/share/applications" \
         "$HOME/.local/share/icons/hicolor/512x512/apps"
install -m 0755 "$SRC/deskprint.py" "$HOME/.local/bin/deskprint"
install -m 0644 "$SRC/deskprint.py" "$HOME/.local/share/deskprint/deskprint.py"
echo "Installed: ~/.local/bin/deskprint (CLI)"

if [ "${1:-}" = "--with-app" ]; then
  echo "Building Tauri desktop app (npm + cargo)…"
  (cd "$SRC/app" && npm install && npm run build)
  (cd "$SRC/app/src-tauri" && cargo build --release)
fi

TAURI_BIN="$SRC/app/src-tauri/target/release/deskprint-app"
if [ -x "$TAURI_BIN" ]; then
  install -m 0755 "$TAURI_BIN" "$HOME/.local/bin/deskprint-gui"
  for sz in 32 64 128 256 512; do
    mkdir -p "$HOME/.local/share/icons/hicolor/${sz}x${sz}/apps"
    install -m 0644 "$SRC/app/src-tauri/icons/${sz}x${sz}.png" \
            "$HOME/.local/share/icons/hicolor/${sz}x${sz}/apps/deskprint.png"
  done
  mkdir -p "$HOME/.local/share/icons/hicolor/scalable/apps"
  install -m 0644 "$SRC/assets/deskprint.svg" \
          "$HOME/.local/share/icons/hicolor/scalable/apps/deskprint.svg"
  cat > "$HOME/.local/share/applications/deskprint.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Deskprint
Comment=Snapshot your desktop to git and rebuild it anywhere
Exec=deskprint-gui
Icon=deskprint
Categories=Utility;System;
Keywords=backup;snapshot;dotfiles;kde;restore;
DESKTOP
  echo "Installed: ~/.local/bin/deskprint-gui (Tauri desktop app + tray)"
elif python3 -c "import PyQt6" 2>/dev/null; then
  install -m 0755 "$SRC/gui/deskprint-gui.py" "$HOME/.local/bin/deskprint-gui"
  install -m 0644 "$SRC/gui/Main.qml" "$HOME/.local/share/deskprint/gui/Main.qml"
  install -m 0644 "$SRC/gui/deskprint.desktop" \
          "$HOME/.local/share/applications/deskprint.desktop"
  echo "Installed: ~/.local/bin/deskprint-gui (legacy QML GUI; build the Tauri app with ./install.sh --with-app)"
else
  echo "No GUI installed. Build the desktop app: ./install.sh --with-app"
fi

# Inter Variable for the GUI (optional, non-fatal if offline)
if ! fc-list 2>/dev/null | grep -qi "Inter"; then
  mkdir -p "$HOME/.local/share/fonts"
  if curl -fsSL -o "$HOME/.local/share/fonts/InterVariable.ttf" \
      https://github.com/rsms/inter/raw/master/docs/font-files/InterVariable.ttf; then
    fc-cache -f "$HOME/.local/share/fonts" >/dev/null 2>&1 || true
    echo "Installed Inter Variable font for the GUI."
  fi
fi
echo "Next: run the onboarding wizard —"
echo "  deskprint-gui    (or headless: deskprint setup)"
