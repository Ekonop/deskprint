# Deskprint design language

One identity everywhere: the white outline camera glyph (see
`assets/deskprint.svg`) on a near-black rounded square, violet lens
ring. The same mark is the app icon, tray icon, sidebar logo, favicon,
README banner and GitHub social image.

## Principles

- **Linear-dark minimalism** — deep blue-black surfaces, hairline
  borders, one accent gradient used sparingly (primary action,
  selection, toggles).
- **Apple discipline** — consistent spacing scale, restrained type,
  nothing decorative that doesn't inform.
- **Raycast interactions** — keyboard first (Ctrl+K capture, Ctrl+R
  refresh, Ctrl+, settings, Ctrl+F search, Esc closes), instant
  feedback, small motion with a single easing curve.

## Tokens

| Token | Value | Use |
|---|---|---|
| `--bg` | `#080a0f` | app background (with faint accent glows) |
| `--panel` | `#0e1219` | sidebar |
| `--card` | `#121826` | cards, timeline items |
| `--line` | `#1e2739` | borders |
| `--ink` | `#eef1f8` | primary text |
| `--ink-dim` | `#9aa5bc` | secondary text |
| `--ink-faint` | `#5f6b84` | labels, hints |
| accent | `#6e7bff → #9d6bff` | gradient (user-switchable: blue/green/orange/pink) |
| `--green` / `--amber` | `#34d399` / `#f5a623` | backed-up / drift states |
| radius | 14px cards, 10px controls | |
| font | Inter Variable | UI; JetBrains Mono for log/paths |
| motion | 150–180ms `cubic-bezier(.22,1,.36,1)` | hover, toggles, pulse |

## Icon

`assets/deskprint.svg` is the source of truth. PNG sizes in
`app/src-tauri/icons/` and the monochrome tray variant
(`assets/deskprint-tray.svg`) derive from it. Never recolour the glyph
per surface; the tray uses the white-on-transparent variant so it sits
naturally in the panel.

## GitHub presence

README hero uses `assets/banner.png` (same palette/type). Badges use
the accent violet. Repo description and topics mirror the tagline:
"desktop, remembered".
