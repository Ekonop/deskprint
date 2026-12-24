# Development

## Prerequisites (Linux)

- Python 3.10+ (engine, no dependencies)
- Node 20+ and Rust stable (desktop app)
- Arch packages: `webkit2gtk-4.1 gtk3 libayatana-appindicator librsvg`
- Debian/Ubuntu: `libwebkit2gtk-4.1-dev libgtk-3-dev
  libayatana-appindicator3-dev librsvg2-dev`

## Build & run

```bash
./install.sh                 # CLI (+ app if already built)
./install.sh --with-app      # CLI + build & install Tauri app

cd app
npm install
npm run dev                  # frontend dev server (pair with cargo run)
npm run build                # typecheck + production frontend
cd src-tauri && cargo build --release
./target/release/deskprint-app
```

> Note: plain `cargo build` needs the `custom-protocol` feature
> (already the default in `Cargo.toml`) or the app will try to load
> the Vite dev server instead of the embedded frontend.

## Test

```bash
python3 -m unittest discover -s tests   # engine tests
cd app && npm run typecheck             # frontend types
cd app/src-tauri && cargo clippy        # Rust lints
```

```mermaid
flowchart LR
    A["Edit engine / app"] --> B["unittest + typecheck"]
    B --> C["npm run build"]
    C --> D["cargo build --release"]
    D --> E["install + launch + screenshot"]
    E --> F["commit · push · release"]
```

## Conventions

- Engine stays stdlib-only; new capture sources go through the
  allowlist + scrubber.
- Frontend never shells out directly — add a named action to the Rust
  bridge allowlist instead.
- Settings live in `CONFIG_DEFAULTS` (engine) and are mirrored in the
  Settings page; both must change together.
