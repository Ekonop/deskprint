#!/usr/bin/env bash
set -euo pipefail
mkdir -p "$HOME/.local/bin"
install -m 0755 "$(dirname "$0")/deskprint.py" "$HOME/.local/bin/deskprint"
echo "Installed: ~/.local/bin/deskprint"
echo "Next: create a PRIVATE GitHub repo, then:"
echo "  deskprint init --remote git@github.com:YOU/deskprint-snapshot.git"
echo "  deskprint capture --push"
