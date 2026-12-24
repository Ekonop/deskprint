#!/usr/bin/env bash
set -euo pipefail
SRC="$(dirname "$0")"
mkdir -p "$HOME/.local/bin" "$HOME/.local/share/deskprint/gui" \
         "$HOME/.local/share/applications"
install -m 0755 "$SRC/deskprint.py" "$HOME/.local/bin/deskprint"
install -m 0644 "$SRC/deskprint.py" "$HOME/.local/share/deskprint/deskprint.py"
echo "Installed: ~/.local/bin/deskprint (CLI)"
if python3 -c "import PyQt6" 2>/dev/null; then
  install -m 0755 "$SRC/gui/deskprint-gui.py" "$HOME/.local/bin/deskprint-gui"
  install -m 0644 "$SRC/gui/Main.qml" "$HOME/.local/share/deskprint/gui/Main.qml"
  install -m 0644 "$SRC/gui/deskprint.desktop" \
          "$HOME/.local/share/applications/deskprint.desktop"
  echo "Installed: ~/.local/bin/deskprint-gui (KDE GUI + tray)"
else
  echo "PyQt6 not found — GUI skipped (install python-pyqt6 for the GUI)."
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
