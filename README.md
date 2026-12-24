# Deskprint

<p align="center"><img src="assets/banner.png" alt="Deskprint — desktop, remembered" /></p>

<p align="center">
  <img src="https://img.shields.io/badge/platform-Linux-6e7bff" alt="Linux" />
  <img src="https://img.shields.io/badge/app-Tauri%202%20%2B%20Rust%20%2B%20React%2FTS-9d6bff" alt="Tauri 2 + Rust + React/TS" />
  <img src="https://img.shields.io/badge/engine-Python%20stdlib-38c8d8" alt="Python stdlib engine" />
  <img src="https://img.shields.io/badge/license-MIT-34d399" alt="MIT" />
</p>

**Snapshot your Linux desktop to git — and rebuild it anywhere.**

Deskprint takes a Time-Machine-style picture of your machine: installed
packages, KDE/Plasma config, tray & autostart apps, systemd services,
shell/editor config and curated `/etc` files. Each snapshot is a git
commit + tag in a **private** repo. If your laptop dies, clone the repo
on the new machine and run one restore command.

It deliberately does **not** back up documents, browser profiles or
keys — it captures *how your desktop was set up*, in ~1–2 MB.

```mermaid
flowchart LR
    subgraph Machine["Your machine"]
        Engine["deskprint engine<br/>(Python, stdlib only)"]
        App["Desktop app<br/>Tauri 2 + Rust + React/TS"]
        Timer["systemd user timer<br/>every 6h"]
    end
    Repo[("Private git repo<br/>deskprint-snapshot")]
    New["New machine"]
    App -->|"allowlisted commands"| Engine
    Timer --> Engine
    Engine -->|"capture: commit + tag + push"| Repo
    Repo -->|"clone"| New
    New -->|"deskprint restore --apply"| Engine
```

## Quick start

```bash
git clone https://github.com/Ekonop/deskprint
cd deskprint
./install.sh --with-app   # CLI + Tauri desktop app (needs node + cargo)
deskprint-gui             # onboarding wizard → first snapshot
```

Headless instead:

```bash
./install.sh
deskprint setup           # folder → private GitHub repo → schedule → snapshot
deskprint doctor          # verify everything is green
```

## What a snapshot contains

| Area | Captured |
|---|---|
| Packages | pacman native + AUR, apt, dnf, Flatpak (+remotes), snap, pipx, cargo, npm globals |
| Desktop | KDE/Plasma config, plasmoids, KWin rules, shortcuts, wallpaper path, monitors |
| Tray & autostart | autostart entries, custom `.desktop` files, registered StatusNotifier items |
| Services | systemd user unit files + enabled user/system services |
| Shell & tools | shell, terminal and editor config |
| System | curated `/etc`, kernel cmdline, hardware summary, fonts |
| Meta | `manifest.json` (counts, size, capture time, warnings), `RESTORE.md` |

Capture is **allowlist-based** and **secret-scrubbed** (API keys, tokens,
private keys are redacted). Deskprint refuses to push to a public
GitHub repo.

## Commands

```bash
deskprint capture [--push] [--screenshot]   # take a snapshot
deskprint history                           # timeline with sizes + storage
deskprint changes [--from REF --to REF]     # package/service/file diff
deskprint diff                              # drift vs last snapshot
deskprint verify                            # fsck + manifest + secret scan
deskprint restore                           # dry-run rebuild plan
deskprint restore --apply                   # actually rebuild
deskprint schedule --hours 6                # auto-snapshot timer
deskprint config [key [value]]              # typed settings
deskprint doctor                            # health check
deskprint pin <ref> / note <ref> <text>     # mark / annotate snapshots
```

## Documentation

- [User guide](docs/USER-GUIDE.md) — onboarding, settings, restore walkthrough
- [Architecture](docs/ARCHITECTURE.md) — engine, app, data flow, security model
- [Development](docs/DEVELOPMENT.md) — build, test, release
- [Design language](docs/DESIGN.md) — tokens, icon, motion
- [Changelog](CHANGELOG.md)

## Safety

- Allowlist capture: documents, browser profiles, SSH/GPG keys and
  KDE Wallet are never read.
- Secret scrubbing on every captured file; `verify` re-scans.
- Push refuses public GitHub repos (override: `--allow-public`).
- Restore is dry-run by default, backs up anything it overwrites, and
  never auto-applies `/etc` (it prints the `sudo cp` commands instead).

MIT © Vansh Pratap Singh
