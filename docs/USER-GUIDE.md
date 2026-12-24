# User guide

## First run

Launch **Deskprint** from your app menu (or `deskprint-gui`). The
onboarding wizard asks three things:

1. **Snapshot folder** — default `~/deskprint-snapshot`.
2. **Where snapshots go** — create a private GitHub repo (recommended,
   uses your `gh` login), use an existing remote, or stay local-only.
3. **Auto-snapshot** — every 6 hours by default.

It then takes your first snapshot. Headless equivalent:
`deskprint setup`.

```mermaid
flowchart LR
    A["Launch app"] --> B["Pick folder"]
    B --> C{"Remote?"}
    C -->|"create private"| D["gh repo create --private"]
    C -->|"existing"| E["git remote add"]
    C -->|"local"| F["no remote"]
    D --> G["Schedule timer"]
    E --> G
    F --> G
    G --> H["First snapshot + push"]
```

## Day to day

- The headline tells you the state: **backed up** (green) or
  **changes since last snapshot** (amber, with drift count).
- **Capture now** (Ctrl+K) snapshots immediately; the checkbox controls
  pushing. The tray icon offers the same without opening the window.
- **Timeline** lists snapshots with size/configs/packages. Search
  (Ctrl+F) filters by date, hash or note. **Pin** marks important
  snapshots; **notes** annotate them ("before KDE upgrade").
- Detail panel: size, capture time, package breakdown, storage bar,
  and change chips vs the previous snapshot.
- **What changed?** shows drift; **Verify** checks integrity;
  **Changes vs previous** diffs packages/services/files.

## Settings

| Section | Settings |
|---|---|
| Sync | git remote, auto-snapshot interval (off–daily), push by default |
| Capture | desktop screenshot, curated `/etc`, plasmoid code, size-warning threshold, extra paths |
| Notifications & app | notify after snapshot, tray at login, accent colour |

Every setting is honoured by the engine and editable headless:
`deskprint config accent blue`.

## Restoring on a new machine

```bash
git clone git@github.com:you/deskprint-snapshot.git
git clone https://github.com/Ekonop/deskprint && cd deskprint && ./install.sh
deskprint restore            # dry-run plan first
deskprint restore --apply    # install packages, restore config, enable services
```

Then follow the printed manual steps (a few `/etc` copies, re-login,
browser/app sign-ins). Your documents and keys are yours to restore
from your file backup — Deskprint rebuilds the *desktop*, not your data.

## Troubleshooting

- `deskprint doctor` — checks git, onboarding, repo, remote privacy,
  timer and GUI; fix whatever it flags.
- Push refused → your remote is public. Make it private; snapshots
  contain config and must never be public.
- No tray icon → your desktop needs a StatusNotifier host (KDE has one
  built in).
