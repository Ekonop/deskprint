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
echo "Next: create a PRIVATE GitHub repo, then:"
echo "  deskprint init --remote git@github.com:YOU/deskprint-snapshot.git"
echo "  deskprint capture --push"
