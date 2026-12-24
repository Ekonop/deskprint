#!/usr/bin/env python3
"""deskprint — a Time-Machine-style *picture* of your Linux desktop, in git.

Not a file backup. deskprint captures how your machine is put together:
installed packages, KDE/Plasma config, system-tray & autostart apps,
systemd user services, shell/terminal config, curated /etc files, fonts,
monitors and hardware notes — then commits that snapshot to a (private)
git repo, e.g. on GitHub. On a fresh install, `deskprint restore`
rebuilds the desktop from the snapshot.

Your documents, photos and project files are deliberately NOT included.
Pair this with a real backup (restic/borg) for those.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

VERSION = "0.4.1"
DEFAULT_REPO = Path.home() / "deskprint-snapshot"
MAX_FILE_BYTES = 2 * 1024 * 1024          # skip anything bigger (not config)
MAX_DIR_BYTES = 10 * 1024 * 1024          # cap for copied directories

# ---------------------------------------------------------------- allowlists
# Only these paths (relative to $HOME) are ever captured. An allowlist, not a
# denylist: unknown config dirs may hold tokens, so they stay out by default.
HOME_FILES = [
    ".bashrc", ".bash_profile", ".profile", ".zshrc", ".zprofile",
    ".tmux.conf", ".gitconfig", ".gtkrc-2.0",
    ".config/fish/config.fish",
    # KDE / Plasma
    ".config/kdeglobals", ".config/kwinrc", ".config/kwinrulesrc",
    ".config/kglobalshortcutsrc", ".config/khotkeysrc",
    ".config/plasma-org.kde.plasma.desktop-appletsrc",
    ".config/plasmashellrc", ".config/plasmarc", ".config/plasmanotifyrc",
    ".config/kcminputrc", ".config/kscreenlockerrc", ".config/ksmserverrc",
    ".config/ksplashrc", ".config/powerdevilrc",
    ".config/powermanagementprofilesrc", ".config/kded5rc", ".config/kded6rc",
    ".config/dolphinrc", ".config/arkrc", ".config/spectaclerc",
    ".config/systemmonitorrc", ".config/konsolerc", ".config/katerc",
    ".config/gwenviewrc", ".config/bluedevilglobalrc", ".config/ktimezonedrc",
    ".config/plasma-localerc", ".config/kwinoutputconfig.json",
    ".config/libinput-gestures.conf", ".config/mimeapps.list",
    ".config/user-dirs.dirs", ".config/baloofilerc",
    # terminals / editors / misc
    ".config/alacritty/alacritty.toml", ".config/alacritty/alacritty.yml",
    ".config/kitty/kitty.conf", ".config/micro/settings.json",
    ".config/fontconfig/fonts.conf",
    ".config/gtk-3.0/settings.ini", ".config/gtk-4.0/settings.ini",
]
HOME_DIRS = [  # (path, allowed suffixes or None for all small text files)
    (".config/autostart", {".desktop"}),
    (".config/systemd/user", {".service", ".timer", ".socket", ".path", ".target"}),
    (".config/fish/conf.d", {".fish"}),
    (".local/share/applications", {".desktop"}),
    (".local/share/konsole", {".profile", ".colorscheme"}),
    (".local/share/color-schemes", {".colors"}),
    (".local/share/kwin/scripts", None),
    (".local/share/plasma/plasmoids", None),
]
ETC_FILES = [
    "pacman.conf", "mkinitcpio.conf", "hostname", "locale.conf",
    "vconsole.conf", "environment", "fstab", "crypttab",
]
ETC_DIRS = ["sysctl.d", "modprobe.d", "udev/rules.d", "pacman.d/hooks"]
SECRET_NAME_RE = re.compile(
    r"(token|secret|credential|passwd|password|kwallet|\.pem$|\.key$|id_rsa|id_ed25519)", re.I)
SECRET_PATTERNS = [
    (re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"), "github-token"),
    (re.compile(r"github_pat_[A-Za-z0-9_]{20,}"), "github-token"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "api-key"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "aws-key"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private-key"),
    (re.compile(r"(?i)\b(password|passwd|api[_-]?key|auth[_-]?token)\s*[:=]\s*\S+"), "credential-assignment"),
]


def run(cmd, timeout=20):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.stdout.strip() if p.returncode == 0 else ""
    except Exception:
        return ""


def have(cmd):
    return shutil.which(cmd) is not None


def scrub(text: str):
    """Redact secret-looking values. Returns (clean_text, [pattern names])."""
    hits = []
    for pat, name in SECRET_PATTERNS:
        if pat.search(text):
            hits.append(name)
            text = pat.sub(f"[REDACTED:{name}]", text)
    return text, hits


def is_text(data: bytes) -> bool:
    return b"\x00" not in data[:8192]


# ------------------------------------------------------------------ capture
def package_lists():
    """{filename: [lines]} for every package manager present."""
    out = {}
    if have("pacman"):
        out["pacman-native.txt"] = run(["pacman", "-Qqen"]).splitlines()
        out["pacman-foreign.txt"] = run(["pacman", "-Qqem"]).splitlines()  # AUR etc.
    if have("apt-mark"):
        out["apt-manual.txt"] = run(["apt-mark", "showmanual"]).splitlines()
    if have("dnf"):
        out["dnf-user.txt"] = run(
            ["dnf", "repoquery", "--userinstalled", "--qf", "%{name}"]).splitlines()
    if have("flatpak"):
        out["flatpak.txt"] = run(
            ["flatpak", "list", "--app", "--columns=application"]).splitlines()
        out["flatpak-remotes.txt"] = run(
            ["flatpak", "remotes", "--columns=name,url"]).splitlines()
    if have("snap"):
        out["snap.txt"] = [l.split()[0] for l in
                           run(["snap", "list"]).splitlines()[1:] if l.split()]
    if have("pipx"):
        try:
            data = json.loads(run(["pipx", "list", "--json"]) or "{}")
            out["pipx.txt"] = sorted(data.get("venvs", {}).keys())
        except Exception:
            pass
    if have("cargo"):
        out["cargo.txt"] = [l.split()[0] for l in
                            run(["cargo", "install", "--list"]).splitlines()
                            if l and not l.startswith(" ")]
    if have("npm"):
        try:
            data = json.loads(run(["npm", "ls", "-g", "--depth=0", "--json"]) or "{}")
            out["npm-global.txt"] = sorted(data.get("dependencies", {}).keys())
        except Exception:
            pass
    return {k: sorted(set(v)) for k, v in out.items() if v}


def enabled_units(scope):
    txt = run(["systemctl", scope, "list-unit-files", "--state=enabled",
               "--no-pager", "--no-legend"]) if have("systemctl") else ""
    return sorted({l.split()[0] for l in txt.splitlines() if l.split()})


def tray_items():
    """Currently registered StatusNotifier (system tray) items, if reachable."""
    for cmd in (["busctl", "--user", "get-property", "org.kde.StatusNotifierWatcher",
                 "/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher",
                 "RegisteredStatusNotifierItems"],
                ["qdbus6", "org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher",
                 "org.kde.StatusNotifierWatcher.RegisteredStatusNotifierItems"],
                ["qdbus", "org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher",
                 "org.kde.StatusNotifierWatcher.RegisteredStatusNotifierItems"]):
        if have(cmd[0]):
            txt = run(cmd, timeout=8)
            items = re.findall(r"[\w.-]+/StatusNotifierItem", txt)
            if items:
                return sorted(set(items))
    return []


def autostart_apps(home: Path):
    apps = []
    d = home / ".config/autostart"
    if d.is_dir():
        for f in sorted(d.glob("*.desktop")):
            name = exec_ = ""
            for line in f.read_text(errors="replace").splitlines():
                if line.startswith("Name=") and not name:
                    name = line[5:]
                if line.startswith("Exec=") and not exec_:
                    exec_ = line[5:]
            apps.append(f"{f.name}\t{name}\t{exec_}")
    return apps


def copy_capture(src: Path, dest: Path, warnings: list, label: str,
                 quiet_skip=False) -> bool:
    """Copy one file into the snapshot, scrubbing secrets. True if captured."""
    if SECRET_NAME_RE.search(src.name):
        warnings.append(f"skipped (secret-looking name): {label}")
        return False
    try:
        data = src.read_bytes()
    except OSError:
        return False
    if len(data) > MAX_FILE_BYTES or not is_text(data):
        if not quiet_skip:
            warnings.append(f"skipped (binary/large): {label}")
        return False
    text, hits = scrub(data.decode("utf-8", errors="replace"))
    if hits:
        warnings.append(f"redacted {','.join(hits)} in {label}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text)
    return True


def extra_paths(home: Path):
    f = home / ".config/deskprint/extra-paths.txt"
    if not f.is_file():
        return []
    return [l.strip() for l in f.read_text().splitlines()
            if l.strip() and not l.startswith("#")]


def capture(repo: Path, home: Path, screenshot=False) -> dict:
    import time as _time
    _t0 = _time.time()
    repo.mkdir(parents=True, exist_ok=True)
    warnings, captured, skipped_binary = [], [], 0
    # fresh snapshot tree each time (git history is the timeline)
    for sub in ("home", "etc", "packages", "services", "system"):
        shutil.rmtree(repo / sub, ignore_errors=True)

    for rel in HOME_FILES + extra_paths(home):
        src = home / rel
        if src.is_file() and copy_capture(src, repo / "home" / rel, warnings, rel):
            captured.append(rel)
    cfg = load_config(home)
    for rel, suffixes in HOME_DIRS:
        if rel.endswith("plasmoids") and not cfg.get("include_plasmoids", True):
            continue
        src_dir = home / rel
        if not src_dir.is_dir():
            continue
        total = 0
        for src in sorted(src_dir.rglob("*")):
            if not src.is_file() or ".git" in src.parts:
                continue
            if suffixes and src.suffix not in suffixes:
                continue
            total += src.stat().st_size
            if total > MAX_DIR_BYTES:
                warnings.append(f"truncated large dir: {rel}")
                break
            r = str(src.relative_to(home))
            if copy_capture(src, repo / "home" / r, warnings, r, quiet_skip=True):
                captured.append(r)
            else:
                skipped_binary += 1

    etc = Path("/etc")
    for name in (ETC_FILES if cfg.get("include_etc", True) else []):
        if (etc / name).is_file():
            copy_capture(etc / name, repo / "etc" / name, warnings, f"/etc/{name}")
    for d in (ETC_DIRS if cfg.get("include_etc", True) else []):
        if (etc / d).is_dir():
            for src in sorted((etc / d).iterdir()):
                if src.is_file():
                    copy_capture(src, repo / "etc" / d / src.name, warnings,
                                 f"/etc/{d}/{src.name}")

    pkgs = package_lists()
    for name, lines in pkgs.items():
        (repo / "packages").mkdir(exist_ok=True)
        (repo / "packages" / name).write_text("\n".join(lines) + "\n")

    (repo / "services").mkdir(exist_ok=True)
    user_units, system_units = enabled_units("--user"), enabled_units("--system")
    (repo / "services/user-enabled.txt").write_text("\n".join(user_units) + "\n")
    (repo / "services/system-enabled.txt").write_text("\n".join(system_units) + "\n")

    sysd = repo / "system"; sysd.mkdir(exist_ok=True)
    osrel = {}
    if Path("/etc/os-release").is_file():
        for line in Path("/etc/os-release").read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                osrel[k] = v.strip('"')
    applets = home / ".config/plasma-org.kde.plasma.desktop-appletsrc"
    wallpaper = ""
    if applets.is_file():
        m = re.findall(r"^Image=(.+)$", applets.read_text(errors="replace"), re.M)
        wallpaper = m[0] if m else ""
    plasmoids = sorted(p.name for p in
                       (home / ".local/share/plasma/plasmoids").glob("*")) \
        if (home / ".local/share/plasma/plasmoids").is_dir() else []
    facts = {
        "os-release.txt": "\n".join(f"{k}={v}" for k, v in sorted(osrel.items())),
        "kernel.txt": platform.release(),
        "cmdline.txt": Path("/proc/cmdline").read_text().strip()
                       if Path("/proc/cmdline").exists() else "",
        "shell.txt": os.environ.get("SHELL", ""),
        "groups.txt": run(["id", "-nG"]),
        "timezone.txt": run(["timedatectl", "show", "-p", "Timezone", "--value"]),
        "locale.txt": run(["locale"]),
        "monitors.txt": (run(["kscreen-doctor", "-o"]) or run(["xrandr", "--query"])
                         or "(no monitor output: kscreen-doctor and xrandr unavailable)"),
        "hardware.txt": "\n".join(filter(None, [run(["lspci"]), run(["lsusb"])])),
        "fonts.txt": "\n".join(sorted(set(
            run(["fc-list", ":", "family"]).splitlines()))) if have("fc-list") else "",
        "tray-items.txt": "\n".join(tray_items()),
        "autostart-apps.txt": "\n".join(autostart_apps(home)),
        "plasmoids.txt": "\n".join(plasmoids),
        "wallpaper.txt": wallpaper,
        "desktop.txt": "\n".join(f"{k}={os.environ.get(k,'')}" for k in
                                 ("XDG_CURRENT_DESKTOP", "XDG_SESSION_TYPE",
                                  "DESKTOP_SESSION")),
    }
    for name, text in facts.items():
        if text:
            clean, hits = scrub(text)
            if hits:
                warnings.append(f"redacted {','.join(hits)} in system/{name}")
            (sysd / name).write_text(clean + "\n")

    if screenshot or cfg.get("capture_screenshot"):
        shot = repo / "desktop.png"
        for cmd in (["spectacle", "-b", "-n", "-o", str(shot)],
                    ["grim", str(shot)], ["scrot", str(shot)]):
            if have(cmd[0]) and subprocess.run(cmd).returncode == 0 and shot.exists():
                warnings.append("desktop.png included — check it shows nothing private")
                break

    if skipped_binary:
        warnings.append(f"skipped {skipped_binary} binary/large files in "
                        "widget/script dirs (previews, fonts, .so, locales)")
    size_bytes = sum(f.stat().st_size for sub in ("home", "etc", "packages",
                     "services", "system") if (repo / sub).is_dir()
                     for f in (repo / sub).rglob("*") if f.is_file())
    manifest = {
        "tool": "deskprint", "version": VERSION,
        "size_bytes": size_bytes,
        "capture_seconds": round(_time.time() - _t0, 2),
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "hostname": socket.gethostname(),
        "distro": osrel.get("PRETTY_NAME", platform.system()),
        "kernel": platform.release(),
        "desktop": os.environ.get("XDG_CURRENT_DESKTOP", ""),
        "packages": {k: len(v) for k, v in pkgs.items()},
        "user_services": len(user_units), "system_services": len(system_units),
        "config_files": len(captured), "warnings": warnings,
    }
    warn_mb = cfg.get("size_warn_mb") or 0
    if warn_mb and size_bytes > warn_mb * 1024 * 1024:
        manifest["warnings"].append(
            f"snapshot is {human_size(size_bytes)} — over your {warn_mb} MB "
            "warning threshold (check plasmoids/extra paths)")
    (repo / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if cfg.get("notify_on_capture"):
        notify("Desktop snapshot captured",
               f"{manifest['config_files']} config files · "
               f"{human_size(size_bytes)}")
    (repo / "RESTORE.md").write_text(restore_doc(manifest))
    return manifest


def restore_doc(m):
    pkgs = ", ".join(f"{k} ({v})" for k, v in m["packages"].items()) or "none"
    return f"""# Deskprint snapshot — {m['hostname']}

Captured {m['captured_at']} · {m['distro']} · kernel {m['kernel']} · {m['desktop']}

- Packages: {pkgs}
- Config files: {m['config_files']} · user services: {m['user_services']} · system services: {m['system_services']}

## Rebuild this desktop on a fresh install

```bash
git clone <this-repo> ~/deskprint-snapshot
cd ~/deskprint-snapshot   # or install deskprint first
deskprint restore         # dry-run: shows the full plan, changes nothing
deskprint restore --apply # install packages, restore config, enable services
```

Then log out and back in. Still manual by design: SSH/GPG keys, browser
sign-ins, KDE Wallet, and anything in `etc/` (reviewed, never auto-applied).
"""


# ---------------------------------------------------------------------- git
def git(repo: Path, *args, check=False):
    p = subprocess.run(["git", "-C", str(repo), *args],
                       capture_output=True, text=True)
    if check and p.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed:\n{p.stderr.strip()}")
    return p


def ensure_repo(repo: Path, remote=""):
    repo.mkdir(parents=True, exist_ok=True)
    if not (repo / ".git").exists():
        git(repo, "init", "-b", "main", check=True)
        (repo / ".gitignore").write_text("*.log\n")
    # Fresh machines may have no git identity — commits must not silently fail.
    if git(repo, "config", "user.email").returncode != 0:
        git(repo, "config", "user.name", "Deskprint")
        git(repo, "config", "user.email", "deskprint@localhost")
    if remote:
        if git(repo, "remote", "get-url", "origin").returncode == 0:
            git(repo, "remote", "set-url", "origin", remote)
        else:
            git(repo, "remote", "add", "origin", remote)


def remote_is_public(repo: Path):
    """True/False if GitHub visibility is knowable via gh, else None."""
    url = git(repo, "remote", "get-url", "origin").stdout.strip()
    m = re.search(r"github\.com[:/]([^/]+/[^/.]+)", url)
    if not m or not have("gh"):
        return None
    out = run(["gh", "repo", "view", m.group(1), "--json", "visibility",
               "-q", ".visibility"])
    return {"PUBLIC": True, "PRIVATE": False}.get(out.strip().upper())


def push(repo: Path, allow_public=False):
    ensure_repo(repo)
    git(repo, "add", "-A", check=True)
    if git(repo, "diff", "--cached", "--quiet").returncode == 0:
        print("No changes since last snapshot.")
    else:
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        git(repo, "commit", "-m", f"deskprint snapshot {ts}", check=True)
        git(repo, "tag", f"snapshot-{ts}")
        print(f"Committed snapshot-{ts}")
    if git(repo, "remote", "get-url", "origin").returncode != 0:
        print("No git remote set — snapshot is local only.\n"
              "Create a PRIVATE repo, then: deskprint init --remote <url>")
        return
    if remote_is_public(repo) and not allow_public:
        raise SystemExit(
            "REFUSING to push: the GitHub repo is PUBLIC. A desktop snapshot "
            "reveals your software, paths and habits.\nMake it private, or "
            "re-run with --allow-public if you really mean it.")
    git(repo, "push", "-u", "origin", "HEAD", "--tags", check=True)
    print("Pushed to origin (with snapshot tag).")


# ------------------------------------------------------------------ restore
def read_list(path: Path):
    return [l.strip() for l in path.read_text().splitlines() if l.strip()] \
        if path.is_file() else []


def restore(repo: Path, home: Path, apply=False, yes=False,
            packages_only=False, configs_only=False):
    if not (repo / "manifest.json").is_file():
        raise SystemExit(f"No snapshot in {repo} — run `deskprint capture` first.")
    m = json.loads((repo / "manifest.json").read_text())
    print(f"Snapshot: {m['hostname']} · {m['distro']} · {m['captured_at']}")
    print("MODE:", "APPLY (changes will be made)" if apply else "dry-run (nothing changes)")

    def confirm(what):
        return yes or input(f"{what} [y/N] ").strip().lower() in ("y", "yes")

    if not configs_only:
        native = read_list(repo / "packages/pacman-native.txt")
        foreign = read_list(repo / "packages/pacman-foreign.txt")
        if native and have("pacman"):
            missing = [p for p in native
                       if subprocess.run(["pacman", "-Qq", p],
                                         capture_output=True).returncode != 0]
            print(f"\nPackages: {len(native)} native ({len(missing)} missing), "
                  f"{len(foreign)} AUR/foreign")
            if apply and missing and confirm(f"Install {len(missing)} native packages with pacman?"):
                subprocess.run(["sudo", "pacman", "-S", "--needed", *missing])
            helper = next((h for h in ("yay", "paru") if have(h)), None)
            if foreign:
                if helper:
                    print(f"AUR via {helper}: {' '.join(foreign[:8])}…")
                    if apply and confirm(f"Install {len(foreign)} AUR packages with {helper}?"):
                        subprocess.run([helper, "-S", "--needed", *foreign])
                else:
                    print("No AUR helper found; install yay/paru, then:\n  yay -S --needed "
                          + " ".join(foreign))
        apt = read_list(repo / "packages/apt-manual.txt")
        if apt and have("apt-get"):
            print(f"\nAPT packages: {len(apt)}")
            if apply and confirm("Install APT packages?"):
                subprocess.run(["sudo", "apt-get", "install", "-y", *apt])
        flat = read_list(repo / "packages/flatpak.txt")
        if flat:
            print(f"Flatpak apps: {', '.join(flat)}")
            if apply and have("flatpak") and confirm("Install Flatpak apps from Flathub?"):
                subprocess.run(["flatpak", "install", "-y", "flathub", *flat])

    if not packages_only:
        src_root = repo / "home"
        files = sorted(p for p in src_root.rglob("*") if p.is_file()) \
            if src_root.is_dir() else []
        changed = [p for p in files
                   if not (home / p.relative_to(src_root)).is_file()
                   or hashlib.sha256(p.read_bytes()).hexdigest() !=
                   hashlib.sha256((home / p.relative_to(src_root)).read_bytes()).hexdigest()]
        print(f"\nConfig files: {len(files)} in snapshot, {len(changed)} differ from this machine")
        for p in changed[:15]:
            print(f"  ~/{p.relative_to(src_root)}")
        if len(changed) > 15:
            print(f"  … and {len(changed) - 15} more")
        if apply and changed and confirm("Restore config files (current ones are backed up first)?"):
            backup = home / ".local/share/deskprint" / \
                ("pre-restore-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
            for p in changed:
                dest = home / p.relative_to(src_root)
                if dest.is_file():
                    b = backup / p.relative_to(src_root)
                    b.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(dest, b)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dest)
            print(f"Restored {len(changed)} files. Previous versions in {backup}")
        units = read_list(repo / "services/user-enabled.txt")
        print(f"User services to enable: {len(units)}")
        if apply and units and confirm("Enable those user services?"):
            run(["systemctl", "--user", "daemon-reload"])
            for u in units:
                subprocess.run(["systemctl", "--user", "enable", u],
                               capture_output=True)
    etc_files = sorted(p for p in (repo / "etc").rglob("*") if p.is_file()) \
        if (repo / "etc").is_dir() else []
    if etc_files:
        print(f"\n/etc files ({len(etc_files)}) are never auto-applied — review and copy manually:")
        for p in etc_files:
            print(f"  sudo cp {p} /etc/{p.relative_to(repo / 'etc')}")
    print("\nManual afterwards: log out/in, restore SSH/GPG keys + browser "
          "sign-ins from your password manager, set wallpaper if its path moved.")


# ------------------------------------------------------------- observability
def human_size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


def tree_size(repo: Path, ref: str) -> int:
    """Total bytes of files in a snapshot commit."""
    out = git(repo, "ls-tree", "-r", "-l", ref).stdout
    total = 0
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[3].isdigit():
            total += int(parts[3])
    return total


def manifest_at(repo: Path, ref: str):
    raw = git(repo, "show", f"{ref}:manifest.json").stdout
    try:
        return json.loads(raw)
    except Exception:
        return {}


def history(repo: Path, limit=50):
    """Snapshot timeline with size + manifest summary per commit."""
    if not (repo / ".git").exists():
        return []
    rows = []
    pins = pinned_hashes(repo)
    log = git(repo, "log", f"-{limit}",
              "--pretty=format:%h%x09%ad%x09%s",
              "--date=format:%Y-%m-%d %H:%M").stdout
    for line in log.splitlines():
        parts = line.split("\t")
        if len(parts) != 3:
            continue
        h, date, title = parts
        m = manifest_at(repo, h)
        rows.append({
            "hash": h, "date": date, "title": title,
            "size_bytes": m.get("size_bytes") or tree_size(repo, h),
            "config_files": m.get("config_files", 0),
            "packages": sum(v for k, v in m.get("packages", {}).items()
                            if not k.endswith("remotes.txt")),
            "capture_seconds": m.get("capture_seconds"),
            "warnings": len(m.get("warnings", [])),
            "pinned": h in pins,
            "note": snapshot_note(repo, h),
        })
    return rows


def _list_at(repo: Path, ref: str, path: str):
    raw = git(repo, "show", f"{ref}:{path}").stdout
    return {l.strip() for l in raw.splitlines() if l.strip()}


def changes_between(repo: Path, older: str, newer: str):
    """Structured diff between two snapshots: packages, services, files."""
    result = {"packages_added": [], "packages_removed": [],
              "services_added": [], "services_removed": [],
              "files_added": [], "files_modified": [], "files_deleted": []}
    pkg_files = git(repo, "ls-tree", "-r", "--name-only", newer,
                    "packages/").stdout.splitlines()
    for pf in pkg_files:
        if pf.endswith("remotes.txt"):
            continue
        a, b = _list_at(repo, older, pf), _list_at(repo, newer, pf)
        result["packages_added"] += sorted(b - a)
        result["packages_removed"] += sorted(a - b)
    for sf, key in (("services/user-enabled.txt", "services"),):
        a, b = _list_at(repo, older, sf), _list_at(repo, newer, sf)
        result[f"{key}_added"] = sorted(b - a)
        result[f"{key}_removed"] = sorted(a - b)
    diff = git(repo, "diff", "--name-status", older, newer).stdout
    for line in diff.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        status, path = parts[0], parts[-1]
        if path in ("manifest.json", "RESTORE.md"):
            continue
        bucket = {"A": "files_added", "M": "files_modified",
                  "D": "files_deleted"}.get(status[0])
        if bucket:
            result[bucket].append(path)
    return result


def print_changes(repo: Path, older: str, newer: str):
    c = changes_between(repo, older, newer)
    print(f"Changes {older} → {newer}")
    for key, label in (("packages_added", "+ packages"),
                       ("packages_removed", "- packages"),
                       ("services_added", "+ services"),
                       ("services_removed", "- services")):
        if c[key]:
            print(f"{label} ({len(c[key])}): {', '.join(c[key][:20])}"
                  + (" …" if len(c[key]) > 20 else ""))
    for key, label in (("files_added", "added"), ("files_modified", "modified"),
                       ("files_deleted", "deleted")):
        if c[key]:
            print(f"Files {label}: {len(c[key])}")
            for f in c[key][:15]:
                print(f"  {f}")
    if not any(c.values()):
        print("No differences.")
    return c


def storage_breakdown(repo: Path):
    out = {}
    for sub in ("home", "etc", "packages", "services", "system"):
        d = repo / sub
        out[sub] = sum(f.stat().st_size for f in d.rglob("*") if f.is_file()) \
            if d.is_dir() else 0
    git_dir = repo / ".git"
    out["git_history"] = sum(f.stat().st_size for f in git_dir.rglob("*")
                             if f.is_file()) if git_dir.is_dir() else 0
    return out


def verify(repo: Path):
    """Integrity check: git fsck, manifest sanity, secret scan of snapshot."""
    ok = True
    fsck = git(repo, "fsck", "--no-progress")
    print(("✓" if fsck.returncode == 0 else "✗") + " git object integrity (fsck)")
    ok &= fsck.returncode == 0
    m = {}
    try:
        m = json.loads((repo / "manifest.json").read_text())
        print(f"✓ manifest parses — {m.get('config_files')} config files, "
              f"{human_size(m.get('size_bytes', 0))}")
    except Exception as e:
        print(f"✗ manifest broken: {e}")
        ok = False
    leaked = []
    for sub in ("home", "etc", "system"):
        d = repo / sub
        if not d.is_dir():
            continue
        for f in d.rglob("*"):
            if f.is_file() and f.stat().st_size < MAX_FILE_BYTES:
                _, hits = scrub(f.read_text(errors="replace"))
                # redacted markers are fine; raw hits mean a leak
                if hits and "[REDACTED" not in f.read_text(errors="replace"):
                    leaked.append(str(f.relative_to(repo)))
    print(("✓" if not leaked else "✗") +
          f" secret scan ({len(leaked)} leaks)"
          + (": " + ", ".join(leaked[:5]) if leaked else ""))
    ok &= not leaked
    hist = history(repo, limit=1)
    if hist:
        print(f"✓ latest snapshot {hist[0]['hash']} · "
              f"{human_size(hist[0]['size_bytes'])} · {hist[0]['date']}")
    return ok


# ------------------------------------------------------------------- config
def config_path(home=None):
    return (home or Path.home()) / ".config/deskprint/config.json"


CONFIG_DEFAULTS = {
    "repo": "", "remote": "", "schedule_hours": 6,
    "push_after_capture": True, "onboarded": False,
    "capture_screenshot": False,      # include desktop.png in snapshots
    "include_etc": True,              # curated /etc files
    "include_plasmoids": True,        # widget code under ~/.local/share/plasma
    "notify_on_capture": True,        # desktop notification after auto-capture
    "notify_on_drift": False,         # tray warning already covers this
    "size_warn_mb": 25,               # warn if a snapshot exceeds this
    "accent": "violet",               # violet | blue | green | orange | pink
    "tray_autostart": False,          # start GUI+tray at login
}


def load_config(home=None):
    cfg = dict(CONFIG_DEFAULTS)
    f = config_path(home)
    if f.is_file():
        try:
            cfg.update(json.loads(f.read_text()))
        except Exception:
            pass
    return cfg


def notify(title, body):
    if have("notify-send"):
        subprocess.run(["notify-send", "-a", "Deskprint", title, body],
                       capture_output=True)


def set_tray_autostart(home: Path, on: bool):
    f = home / ".config/autostart/deskprint-gui.desktop"
    if on:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("[Desktop Entry]\nType=Application\nName=Deskprint\n"
                     "Exec=deskprint-gui\nIcon=deskprint\n"
                     "X-GNOME-Autostart-enabled=true\n")
    elif f.exists():
        f.unlink()


def save_config(cfg, home=None):
    f = config_path(home)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(cfg, indent=2) + "\n")
    return f


def configured_repo(home=None):
    cfg = load_config(home)
    return Path(cfg["repo"]).expanduser() if cfg.get("repo") else DEFAULT_REPO


def github_user():
    return run(["gh", "api", "user", "-q", ".login"]) if have("gh") else ""


def setup_flow(repo: Path, home: Path, remote="", create_github="",
               schedule_hours=6, capture_now=True, push_after=True):
    """The onboarding pipeline, shared by `deskprint setup` and the GUI wizard."""
    repo = Path(repo).expanduser()
    ensure_repo(repo)
    print(f"Snapshot repo: {repo}")
    if create_github:
        if not have("gh"):
            raise SystemExit("GitHub CLI (gh) not found — install it and run "
                             "`gh auth login`, or pass an existing remote URL.")
        user = github_user()
        if not user:
            raise SystemExit("gh is not logged in — run `gh auth login` first.")
        name = create_github.strip().split("/")[-1]
        r = subprocess.run(["gh", "repo", "create", name, "--private",
                            "--description",
                            "Deskprint desktop snapshots (private)"],
                           capture_output=True, text=True)
        if r.returncode == 0:
            print(f"Created private GitHub repo {user}/{name}")
        else:
            print(f"GitHub repo {user}/{name} may already exist — reusing it.")
        remote = f"git@github.com:{user}/{name}.git"
    if remote:
        ensure_repo(repo, remote)
        print(f"Remote: {remote}")
        if remote_is_public(repo):
            print("WARNING: that repo is PUBLIC. Snapshots reveal your "
                  "software and habits — make it private.")
    else:
        print("No remote — snapshots stay on this machine only. "
              "Add one later in Settings or `deskprint setup`.")
    cfg = {"repo": str(repo), "remote": remote,
           "schedule_hours": schedule_hours,
           "push_after_capture": bool(push_after and remote),
           "onboarded": True}
    save_config(cfg, home)
    print(f"Config saved: {config_path(home)}")
    if schedule_hours:
        schedule(home, schedule_hours, repo)
    if capture_now:
        m = capture(repo, home)
        print(f"First snapshot: {m['config_files']} config files, "
              f"packages {m['packages']}")
        if remote and push_after:
            push(repo)
        else:
            git(repo, "add", "-A")
            if git(repo, "diff", "--cached", "--quiet").returncode != 0:
                ts = datetime.now().strftime("%Y%m%d-%H%M%S")
                git(repo, "commit", "-m", f"deskprint snapshot {ts}", check=True)
                git(repo, "tag", f"snapshot-{ts}")
                print(f"Committed snapshot-{ts} (local)")
    print("Deskprint is set up. Run `deskprint doctor` anytime to verify.")
    return cfg


def doctor(repo: Path, home: Path):
    checks = []
    def add(ok, label, detail=""):
        checks.append((bool(ok), label, detail))
    add(have("git"), "git installed", run(["git", "--version"]))
    cfg = load_config(home)
    add(cfg.get("onboarded"), "onboarding complete",
        str(config_path(home)) if cfg else "run: deskprint setup")
    add((repo / ".git").exists(), "snapshot repo exists", str(repo))
    add((repo / "manifest.json").is_file(), "at least one snapshot",
        "run: deskprint capture" if not (repo / "manifest.json").is_file() else "")
    remote = git(repo, "remote", "get-url", "origin").stdout.strip() \
        if (repo / ".git").exists() else ""
    add(remote, "git remote set", remote or "snapshots are local only")
    if remote:
        pub = remote_is_public(repo)
        add(pub is not True, "remote repo is private",
            "PUBLIC — fix this!" if pub else "private or unverifiable")
    timer = run(["systemctl", "--user", "is-enabled", "deskprint.timer"])
    add(timer == "enabled", "auto-snapshot timer",
        timer or "off — enable in Settings or `deskprint schedule`")
    try:
        import PyQt6  # noqa
        add(True, "GUI available (PyQt6)")
    except Exception:
        add(False, "GUI available (PyQt6)", "CLI only until python-pyqt6 is installed")
    for ok, label, detail in checks:
        print(f"{'✓' if ok else '✗'} {label}" + (f" — {detail}" if detail else ""))
    return all(ok for ok, _, _ in checks)


def interactive_setup(home: Path):
    print("Deskprint setup — 4 questions, then your desktop is protected.\n")
    repo = input(f"1) Snapshot folder [{DEFAULT_REPO}]: ").strip() or str(DEFAULT_REPO)
    print("2) Where should snapshots be pushed?")
    print("   [1] Create a new PRIVATE GitHub repo for me (needs gh, logged in)")
    print("   [2] I already have a repo — I'll paste its URL")
    print("   [3] Local only for now")
    choice = input("   Choice [1]: ").strip() or "1"
    remote, create = "", ""
    if choice == "1":
        create = input("   Repo name [deskprint-snapshot]: ").strip() or "deskprint-snapshot"
    elif choice == "2":
        remote = input("   Remote URL (git@github.com:you/repo.git): ").strip()
    hours = input("3) Auto-snapshot every N hours (0 = off) [6]: ").strip() or "6"
    first = (input("4) Take the first snapshot now? [Y/n]: ").strip().lower()
             not in ("n", "no"))
    setup_flow(Path(repo), home, remote=remote, create_github=create,
               schedule_hours=int(hours), capture_now=first)


# --------------------------------------------------------------------- misc
def diff(repo: Path, home: Path):
    if not (repo / "manifest.json").is_file():
        raise SystemExit(f"No snapshot in {repo} yet.")
    now = package_lists()
    for name, lines in sorted(now.items()):
        old = set(read_list(repo / "packages" / name))
        added, removed = sorted(set(lines) - old), sorted(old - set(lines))
        if added or removed:
            print(f"{name}: +{len(added)} -{len(removed)}")
            for p in added:
                print(f"  + {p}")
            for p in removed:
                print(f"  - {p}")
    src_root = repo / "home"
    drift = []
    if src_root.is_dir():
        for p in sorted(src_root.rglob("*")):
            if p.is_file():
                cur = home / p.relative_to(src_root)
                if not cur.is_file() or cur.read_bytes() != p.read_bytes():
                    drift.append(str(p.relative_to(src_root)))
    print(f"Config drift: {len(drift)} file(s) differ from snapshot")
    for d in drift[:20]:
        print(f"  ~/{d}")


def schedule(home: Path, hours: int, repo: Path):
    unit_dir = home / ".config/systemd/user"
    unit_dir.mkdir(parents=True, exist_ok=True)
    exe = shutil.which("deskprint") or f"{sys.executable} {Path(__file__).resolve()}"
    (unit_dir / "deskprint.service").write_text(
        "[Unit]\nDescription=Deskprint desktop snapshot\nAfter=network-online.target\n\n"
        f"[Service]\nType=oneshot\nExecStart={exe} capture --repo {repo} --push\n")
    (unit_dir / "deskprint.timer").write_text(
        f"[Unit]\nDescription=Deskprint every {hours}h\n\n[Timer]\nOnBootSec=10min\n"
        f"OnUnitActiveSec={hours}h\nPersistent=true\nRandomizedDelaySec=10min\n\n"
        "[Install]\nWantedBy=timers.target\n")
    run(["systemctl", "--user", "daemon-reload"])
    subprocess.run(["systemctl", "--user", "enable", "--now", "deskprint.timer"])
    print(f"Scheduled: snapshot + push every {hours}h (systemd user timer).")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="deskprint", description=__doc__.splitlines()[0])
    ap.add_argument("--version", action="version", version=f"deskprint {VERSION}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "capture", "push", "restore", "diff", "status", "schedule", "setup", "doctor", "config", "history", "changes", "verify", "gui-data", "pin", "note"):
        p = sub.add_parser(name)
        p.add_argument("--repo", type=Path, default=None)
        if name == "init":
            p.add_argument("--remote", default="")
        if name == "capture":
            p.add_argument("--push", action="store_true")
            p.add_argument("--screenshot", action="store_true",
                           help="also save desktop.png (check it before pushing!)")
            p.add_argument("--allow-public", action="store_true")
        if name == "push":
            p.add_argument("--allow-public", action="store_true")
        if name == "restore":
            p.add_argument("--apply", action="store_true")
            p.add_argument("--yes", action="store_true")
            p.add_argument("--packages-only", action="store_true")
            p.add_argument("--configs-only", action="store_true")
        if name == "schedule":
            p.add_argument("--hours", type=int, default=6)
        if name == "setup":
            p.add_argument("--remote", default="")
            p.add_argument("--create-github", default="",
                           help="create a private GitHub repo with this name")
            p.add_argument("--schedule-hours", type=int, default=6)
            p.add_argument("--no-capture", action="store_true")
            p.add_argument("--yes", action="store_true",
                           help="non-interactive (use flags/defaults)")
        if name in ("pin", "note"):
            p.add_argument("ref")
            if name == "note":
                p.add_argument("text", nargs="*", default=[])
        if name == "changes":
            p.add_argument("--from", dest="from_ref", default="HEAD~1")
            p.add_argument("--to", dest="to_ref", default="HEAD")
        if name == "config":
            p.add_argument("key", nargs="?", default="")
            p.add_argument("value", nargs="?", default="")
    args = ap.parse_args(argv)
    home = Path.home()
    repo = args.repo.expanduser() if args.repo else configured_repo(home)

    if args.cmd == "init":
        ensure_repo(repo, args.remote)
        print(f"Snapshot repo ready at {repo}"
              + (f" → {args.remote}" if args.remote else " (local only)"))
        print("Tip: keep the GitHub repo PRIVATE. Then: deskprint capture --push")
    elif args.cmd == "capture":
        ensure_repo(repo)
        m = capture(repo, home, screenshot=args.screenshot)
        print(f"Captured {m['hostname']}: {m['config_files']} config files, "
              f"packages {m['packages']}, {m['user_services']} user services")
        for w in m["warnings"]:
            print(f"  ! {w}")
        if args.push:
            push(repo, allow_public=args.allow_public)
    elif args.cmd == "push":
        push(repo, allow_public=args.allow_public)
    elif args.cmd == "restore":
        restore(repo, home, apply=args.apply, yes=args.yes,
                packages_only=args.packages_only, configs_only=args.configs_only)
    elif args.cmd == "diff":
        diff(repo, home)
    elif args.cmd == "status":
        if (repo / "manifest.json").is_file():
            m = json.loads((repo / "manifest.json").read_text())
            print(f"Last snapshot: {m['captured_at']} on {m['hostname']} "
                  f"({m['config_files']} config files, packages {m['packages']})")
            print("Remote:", git(repo, "remote", "get-url", "origin").stdout.strip()
                  or "(none — local only)")
            dirty = git(repo, "status", "--porcelain").stdout.strip()
            print("Uncommitted changes:", len(dirty.splitlines()) if dirty else 0)
        else:
            print(f"No snapshot yet in {repo}. Run: deskprint capture")
    elif args.cmd == "schedule":
        schedule(home, args.hours, repo)
    elif args.cmd == "setup":
        if args.yes or args.remote or args.create_github:
            setup_flow(repo, home, remote=args.remote,
                       create_github=args.create_github,
                       schedule_hours=args.schedule_hours,
                       capture_now=not args.no_capture)
        else:
            interactive_setup(home)
    elif args.cmd == "gui-data":
        cfg = load_config(home)
        manifest = {}
        if (repo / "manifest.json").is_file():
            manifest = json.loads((repo / "manifest.json").read_text())
        drift = 0
        snap_home = repo / "home"
        if manifest and snap_home.is_dir():
            import hashlib
            for f in snap_home.rglob("*"):
                if not f.is_file():
                    continue
                live = home / f.relative_to(snap_home)
                if not live.is_file() or hashlib.md5(
                        f.read_bytes()).hexdigest() != hashlib.md5(
                        live.read_bytes()).hexdigest():
                    drift += 1
        extra = home / ".config/deskprint/extra-paths.txt"
        print(json.dumps({
            "config": cfg, "manifest": manifest,
            "history": history(repo, limit=50),
            "storage": storage_breakdown(repo),
            "drift": drift, "next_run": next_scheduled_run(),
            "extra_paths": extra.read_text() if extra.is_file() else "",
            "repo": str(repo),
            "latest_changes": _changes_summary(repo),
        }))
    elif args.cmd == "pin":
        print("pinned" if toggle_pin(repo, args.ref) else "unpinned")
    elif args.cmd == "note":
        set_snapshot_note(repo, args.ref, " ".join(args.text))
        print("note saved")
    elif args.cmd == "history":
        for r in history(repo):
            print(f"{r['date']}  {r['hash']}  {human_size(r['size_bytes']):>9}  "
                  f"{r['config_files']} configs  {r['packages']} pkgs  {r['title']}")
        bd = storage_breakdown(repo)
        print("Storage: " + " · ".join(f"{k} {human_size(v)}"
                                       for k, v in bd.items() if v))
    elif args.cmd == "changes":
        print_changes(repo, args.from_ref, args.to_ref)
    elif args.cmd == "verify":
        raise SystemExit(0 if verify(repo) else 1)
    elif args.cmd == "doctor":
        raise SystemExit(0 if doctor(repo, home) else 1)
    elif args.cmd == "config":
        cfg = load_config(home)
        if args.key and args.value:
            if args.key not in CONFIG_DEFAULTS:
                raise SystemExit(f"Unknown setting '{args.key}'. Known: "
                                 + ", ".join(CONFIG_DEFAULTS))
            default = CONFIG_DEFAULTS[args.key]
            value = args.value
            if isinstance(default, bool):
                value = value.lower() in ("1", "true", "yes", "on")
            elif isinstance(default, int):
                value = int(value)
            cfg[args.key] = value
            save_config(cfg, home)
            if args.key == "tray_autostart":
                set_tray_autostart(home, value)
            print(f"{args.key} = {value}")
        elif args.key:
            print(cfg.get(args.key, ""))
        else:
            for k, v in cfg.items():
                mark = "" if v != CONFIG_DEFAULTS.get(k) else "  (default)"
                print(f"{k} = {v}{mark}")


# ---------------------------------------------------------- pro: pins/notes
def pinned_hashes(repo: Path):
    out = git(repo, "tag", "-l", "pin-*").stdout.splitlines()
    result = set()
    for tag in out:
        h = git(repo, "rev-parse", "--short", tag).stdout.strip()
        if h:
            result.add(h)
    return result


def toggle_pin(repo: Path, ref: str):
    full = git(repo, "rev-parse", ref).stdout.strip()
    tag = f"pin-{full[:12]}"
    if git(repo, "rev-parse", "-q", "--verify", f"refs/tags/{tag}").returncode == 0:
        git(repo, "tag", "-d", tag)
        return False
    git(repo, "tag", tag, ref, check=True)
    return True


def snapshot_note(repo: Path, ref: str):
    return git(repo, "notes", "show", ref).stdout.strip()


def set_snapshot_note(repo: Path, ref: str, text: str):
    if text.strip():
        git(repo, "notes", "add", "-f", "-m", text.strip(), ref, check=True)
    else:
        git(repo, "notes", "remove", ref)


def next_scheduled_run():
    out = run(["systemctl", "--user", "list-timers", "deskprint.timer",
               "--no-legend", "--no-pager"])
    parts = out.split()
    return " ".join(parts[:4]) if len(parts) >= 4 else ""

def _changes_summary(repo):
    try:
        if len(history(repo, limit=2)) < 2:
            return {}
        c = changes_between(repo, "HEAD~1", "HEAD")
        return {k: (v[:8] if isinstance(v, list) else v) for k, v in c.items()}
    except Exception:
        return {}

if __name__ == "__main__":
    main()




