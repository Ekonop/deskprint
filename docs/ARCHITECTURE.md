# Architecture

Deskprint is three layers with a deliberately boring boundary between
them: everything goes through the engine CLI.

```mermaid
flowchart TB
    subgraph Frontend["app/src — React + TypeScript"]
        UI["Timeline · Settings · Onboarding"]
    end
    subgraph Backend["app/src-tauri — Rust (Tauri 2)"]
        Bridge["Allowlisted command bridge"]
        Tray["Tray icon · close-to-tray"]
    end
    subgraph Engine["deskprint.py — Python stdlib"]
        Capture["capture"]
        Restore["restore"]
        Observe["history · changes · verify · doctor"]
        Config["config · setup · schedule"]
    end
    Snapshot[("Snapshot repo (git)<br/>manifest.json · home/ · packages/<br/>services/ · system/ · etc/")]
    UI -->|"invoke()"| Bridge
    Bridge -->|"exec deskprint …"| Engine
    Capture --> Snapshot
    Restore --> Snapshot
    Observe --> Snapshot
```

## Why this shape

- **Engine first.** The Python engine is dependency-free and fully
  usable headless (servers, SSH, cron). The GUI is a client, never the
  source of truth.
- **Allowlisted bridge.** The Rust backend exposes named operations
  (`capture`, `verify`, `pin`, …), not arbitrary shell. A compromised
  webview still can't run arbitrary commands.
- **Git as storage.** Snapshots are commits; pins are tags; notes are
  git notes. History, diff and sync come free and are inspectable with
  plain git.

## Capture sequence

```mermaid
sequenceDiagram
    participant U as User / timer
    participant E as Engine
    participant FS as Filesystem
    participant G as Snapshot repo
    participant R as Private remote
    U->>E: deskprint capture --push
    E->>FS: read allowlisted config (scrub secrets)
    E->>FS: list packages / services / tray items
    E->>G: write manifest.json + mirror files
    E->>G: git commit + tag snapshot-YYYYMMDD-HHMMSS
    E->>R: check visibility (gh) — refuse if public
    E->>R: git push (with tags)
    E-->>U: notify-send summary
```

## Restore flow

```mermaid
flowchart TD
    A["deskprint restore"] --> B["Dry-run plan:<br/>missing packages, drifted config"]
    B --> C{"--apply?"}
    C -->|no| D["Print plan, change nothing"]
    C -->|yes| E["Install packages<br/>(pacman / yay / flatpak / apt)"]
    E --> F["Restore config<br/>(backup overwritten files)"]
    F --> G["Enable user services"]
    G --> H["Print manual steps:<br/>/etc sudo cp, re-login, sign-ins"]
```

## Settings flow

```mermaid
flowchart LR
    UI["Settings page"] -->|"save_settings"| Rust["Rust backend"]
    Rust --> File["~/.config/deskprint/config.json"]
    Rust -->|"schedule / tray_autostart"| Engine["Engine CLI"]
    Engine --> Timer["systemd user timer"]
    File --> Engine
    Engine -->|"honoured on capture"| Capture["screenshot · /etc · plasmoids<br/>size warning · notifications"]
```

## Repository layout

```
deskprint.py        engine + CLI (stdlib only)
app/                Tauri 2 desktop app
  src/              React + TypeScript frontend
  src-tauri/        Rust backend
gui/                legacy PyQt6/QML GUI (reference)
tests/              engine tests (unittest)
docs/               this documentation
install.sh          CLI + app installer
```
