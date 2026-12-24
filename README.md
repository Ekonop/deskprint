# deskprint

**A Time-Machine-style picture of your Linux desktop, kept in git.**

Not a file backup. deskprint captures how your machine is *put together* —
so if the laptop dies, a fresh install becomes your desktop again in one
command instead of a weekend of remembering.

## What a snapshot contains

- **Packages** — pacman (native + AUR/foreign), apt, dnf, Flatpak, Snap,
  pipx, cargo, npm globals (whatever your system has)
- **KDE/Plasma config** — panels & widgets (`plasma-...-appletsrc`, so your
  system-tray layout comes back), KWin rules, global shortcuts, power,
  lock screen, Dolphin, Spectacle, colour schemes, plasmoids, KWin scripts
- **Tray & autostart apps** — autostart entries, custom `.desktop` files,
  and the list of currently-registered StatusNotifier tray items
- **Services** — your systemd user unit files + which user/system services
  are enabled
- **Shell & terminals** — bash/zsh/fish, tmux, gitconfig, Konsole/Alacritty/Kitty
- **System picture** — curated `/etc` files (pacman.conf, mkinitcpio, udev
  rules, sysctl…), kernel cmdline, monitors, hardware, fonts, wallpaper path
- Optional `--screenshot` saves a literal picture of the desktop

Deliberately **not** included: documents, photos, projects, browser
profiles, SSH/GPG keys, KDE Wallet. Capture is allowlist-based and
secret-scanned (tokens are redacted, secret-looking files skipped).
Pair deskprint with restic/borg for your actual files.

## Install & first run

```bash
git clone https://github.com/Ekonop/deskprint
cd deskprint && ./install.sh
deskprint-gui        # first launch opens the onboarding wizard
# …or headless:
deskprint setup      # interactive: folder → GitHub → schedule → first snapshot
```

Onboarding (GUI wizard or `deskprint setup`) asks four things: snapshot
folder, where snapshots go (**create a private GitHub repo for me** via
`gh`, paste an existing remote, or local-only), auto-snapshot interval,
and whether to take the first snapshot immediately. Answers land in
`~/.config/deskprint/config.json`; change them anytime in the GUI
Settings dialog, `deskprint config <key> <value>`, or by re-running setup.

Non-interactive / scripted setup:

```bash
deskprint setup --yes --create-github deskprint-snapshot --schedule-hours 6
deskprint setup --yes --remote git@github.com:you/deskprint-snapshot.git
deskprint doctor     # health check: git, config, remote privacy, timer, GUI
```

## Usage

```bash
deskprint capture --push   # snapshot + commit + tag + push
deskprint status           # last snapshot, remote, drift
deskprint diff             # what changed since the snapshot
deskprint restore          # dry-run rebuild plan (--apply to do it)
deskprint history          # timeline with snapshot sizes + storage breakdown
deskprint changes          # package/service/file diff between snapshots
deskprint verify           # fsck + manifest + secret-scan integrity check
```

Every capture is a commit + `snapshot-YYYYMMDD-HHMMSS` tag, so the repo
*is* the timeline — `git log` is your Time Machine browser, and checking
out an old tag restores that era's desktop.

## Rebuilding on a fresh install

```bash
git clone git@github.com:you/deskprint-snapshot.git ~/deskprint-snapshot
deskprint restore            # dry-run plan, changes nothing
deskprint restore --apply    # packages → config → services, with prompts
```

Restore backs up any config it overwrites, never auto-applies `/etc`
(it prints the exact `sudo cp` commands for review), and ends with the
short manual list: re-login, keys and browser sign-ins from your
password manager.

## Observability

Every snapshot records its size and capture time. The GUI timeline shows
size/configs/packages per snapshot, the detail panel diffs against the
previous snapshot (packages ±, files changed, services ±), stat chips
track snapshot size and history-on-disk, and **Verify** / **Export
report** give integrity checks and a shareable markdown report.

## Desktop app (Tauri 2 + Rust + React/TypeScript)

The GUI in `app/` is a Tauri 2 shell: Rust backend (allowlisted bridge to
the engine CLI, tray icon, close-to-tray) + React/TypeScript frontend.
The legacy PyQt6/QML GUI in `gui/` is kept for reference.

Linux build:

```bash
# deps (Arch): webkit2gtk-4.1 gtk3 libayatana-appindicator librsvg
cd app
npm install
npm run build
cd src-tauri && cargo build --release
./target/release/deskprint-app
```

## Safety

- **Keep the snapshot repo private.** deskprint checks GitHub visibility
  (via `gh`) and refuses to push to a public repo unless `--allow-public`.
- Extra paths can be added in `~/.config/deskprint/extra-paths.txt`
  (one `$HOME`-relative path per line) — they still go through secret
  scrubbing and size caps.

## GUI + tray

`deskprint-gui` is a KDE-native (Kirigami) window over the same engine:
snapshot timeline, capture-now with drift indicator, "what changed?",
restore plan/apply with confirm dialog, auto-snapshot toggle, and a
system-tray icon (warning state when drift piles up; closing the window
hides to tray). Package restore opens a terminal so sudo prompts are
visible. Needs PyQt6; the CLI has no dependencies beyond Python + git.

## Requirements

Python 3.9+, git. GUI additionally needs PyQt6 + Kirigami. Best on KDE
Plasma + Arch-family (where it was born), works anywhere with graceful
degradation.

MIT licensed.
