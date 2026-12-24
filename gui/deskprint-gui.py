#!/usr/bin/env python3
"""deskprint GUI — Kirigami window + system tray on top of the deskprint engine."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
import threading
from contextlib import redirect_stdout
from pathlib import Path

for cand in (Path(__file__).resolve().parent.parent,
             Path(sys.argv[0]).resolve().parent.parent / "share/deskprint",
             Path.home() / ".local/share/deskprint",
             Path.home() / "Projects/deskprint"):
    if (cand / "deskprint.py").is_file():
        sys.path.insert(0, str(cand))
        break
import deskprint as engine  # noqa: E402

from PyQt6.QtCore import QObject, QUrl, pyqtProperty, pyqtSignal, pyqtSlot  # noqa: E402
from PyQt6.QtGui import QAction, QIcon  # noqa: E402
from PyQt6.QtQml import QQmlApplicationEngine  # noqa: E402
from PyQt6.QtWidgets import QApplication, QMenu, QSystemTrayIcon  # noqa: E402

REPO = engine.configured_repo()
HOME = Path.home()


def git_out(*args):
    return engine.git(REPO, *args).stdout.strip()


class Backend(QObject):
    changed = pyqtSignal()
    logChanged = pyqtSignal()
    busyChanged = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._status = "Loading…"
        self._drift = ""
        self._remote = ""
        self._timeline = []
        self._detail = "Select a snapshot to see its details."
        self._log = ""
        self._busy = False
        self._schedule = False
        self._has_drift = False
        self._headline = "Checking your desktop…"
        self._subline = ""
        self._machine = ""
        self._stats = []
        cfg = engine.load_config()
        # Adopt a pre-existing setup (snapshot but no config) instead of
        # forcing onboarding on someone already protected.
        if not cfg.get("onboarded") and (REPO / "manifest.json").is_file():
            engine.save_config({"repo": str(REPO), "remote": "",
                                "schedule_hours": 6,
                                "push_after_capture": False,
                                "onboarded": True})
            cfg = engine.load_config()
        self._needs_setup = not cfg.get("onboarded")
        self._cfg_remote = cfg.get("remote", "")
        self._push_default = bool(cfg.get("push_after_capture", True))

    # -- properties -------------------------------------------------------
    @pyqtProperty(str, notify=changed)
    def status(self):
        return self._status

    @pyqtProperty(str, notify=changed)
    def drift(self):
        return self._drift

    @pyqtProperty(str, notify=changed)
    def remote(self):
        return self._remote

    @pyqtProperty("QVariantList", notify=changed)
    def timeline(self):
        return self._timeline

    @pyqtProperty(str, notify=changed)
    def detail(self):
        return self._detail

    @pyqtProperty(str, notify=changed)
    def headline(self):
        return self._headline

    @pyqtProperty(str, notify=changed)
    def subline(self):
        return self._subline

    @pyqtProperty(str, notify=changed)
    def machine(self):
        return self._machine

    @pyqtProperty("QVariantList", notify=changed)
    def stats(self):
        return self._stats

    @pyqtProperty(bool, notify=changed)
    def inSync(self):
        return not self._has_drift

    @pyqtProperty(bool, notify=changed)
    def needsSetup(self):
        return self._needs_setup

    @pyqtProperty(str, notify=changed)
    def cfgRemote(self):
        return self._cfg_remote

    @pyqtProperty(bool, notify=changed)
    def pushDefault(self):
        return self._push_default

    @pyqtProperty(str, notify=changed)
    def defaultRepo(self):
        return str(REPO)

    @pyqtProperty(bool, notify=changed)
    def scheduleEnabled(self):
        return self._schedule

    @pyqtProperty(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @pyqtProperty(str, notify=logChanged)
    def log(self):
        return self._log

    # -- helpers ----------------------------------------------------------
    def _set_busy(self, value):
        self._busy = value
        self.busyChanged.emit()

    def _append_log(self, text):
        self._log = (self._log + text.rstrip() + "\n")[-8000:]
        self.logChanged.emit()

    def _run_async(self, fn, done_msg=""):
        if self._busy:
            return
        self._set_busy(True)

        def work():
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    fn()
                out = buf.getvalue()
            except SystemExit as e:
                out = buf.getvalue() + f"\n{e}"
            except Exception as e:  # keep GUI alive, show the error
                out = buf.getvalue() + f"\nError: {e}"
            self._append_log(out or done_msg)
            self._set_busy(False)
            self.refresh()

        threading.Thread(target=work, daemon=True).start()

    # -- slots ------------------------------------------------------------
    @pyqtSlot()
    def refresh(self):
        manifest = REPO / "manifest.json"
        if manifest.is_file():
            m = json.loads(manifest.read_text())
            pkgs = sum(v for k, v in m["packages"].items()
                       if not k.endswith("remotes.txt"))
            self._status = (f"{m['hostname']} · {m['distro']}\n"
                            f"Last snapshot {m['captured_at'][:16].replace('T', ' ')} UTC · "
                            f"{m['config_files']} config files · {pkgs} packages · "
                            f"{m['user_services']} user services")
            self._machine = f"{m['hostname']}\n{m['distro']}"
            self._subline = (f"Last snapshot {m['captured_at'][:16].replace('T', ' ')} UTC"
                             f" · kernel {m['kernel']}")
            self._stats = [
                {"label": "config files", "value": str(m["config_files"])},
                {"label": "packages", "value": str(pkgs)},
                {"label": "user services", "value": str(m["user_services"])},
                {"label": "snapshots", "value": "—"},
            ]
        else:
            self._status = "No snapshot yet — hit Capture now."
            self._headline = "No snapshot yet"
            self._subline = "Capture your first desktop picture."
        remote = git_out("remote", "get-url", "origin") if (REPO / ".git").exists() else ""
        self._remote = f"Remote: {remote}" if remote else \
            "Remote: none — snapshots are local only (set a private repo!)"
        self._schedule = engine.run(
            ["systemctl", "--user", "is-enabled", "deskprint.timer"]) == "enabled"
        self._timeline = []
        if (REPO / ".git").exists():
            for line in git_out("log", "--pretty=format:%h%x09%ad%x09%s",
                                "--date=format:%Y-%m-%d %H:%M", "-30").splitlines():
                parts = line.split("\t")
                if len(parts) == 3:
                    self._timeline.append({"hash": parts[0], "date": parts[1],
                                           "title": parts[2]})
        if self._stats:
            self._stats[3]["value"] = str(len(self._timeline))
        self.changed.emit()
        if self._timeline:
            self.selectSnapshot(0)
        self._compute_drift_async()

    def _compute_drift_async(self):
        def work():
            if not (REPO / "manifest.json").is_file():
                return
            buf = io.StringIO()
            try:
                with redirect_stdout(buf):
                    engine.diff(REPO, HOME)
                lines = [l for l in buf.getvalue().splitlines() if l.strip()]
                self._has_drift = any(
                    l.startswith(("  +", "  -")) or
                    (l.startswith("Config drift:") and
                     not l.startswith("Config drift: 0"))
                    for l in lines)
                if self._has_drift:
                    summary = "; ".join(
                        l for l in lines if not l.startswith("  "))[:120]
                    self._drift = f"Drift vs snapshot: {summary}"
                    self._headline = "Changes since last snapshot"
                else:
                    self._drift = "In sync with the latest snapshot ✓"
                    self._headline = "Your desktop is backed up"
            except Exception:
                self._drift = ""
            self.changed.emit()
            if hasattr(self, "tray"):
                self.tray.setToolTip(f"Deskprint — {self._drift or self._status}")
                self.tray.setIcon(QIcon.fromTheme(
                    "dialog-warning" if self._has_drift else "camera-photo"))

        threading.Thread(target=work, daemon=True).start()

    @pyqtSlot(bool)
    def capture(self, push):
        def fn():
            engine.ensure_repo(REPO)
            m = engine.capture(REPO, HOME)
            print(f"Captured {m['config_files']} config files, "
                  f"packages {m['packages']}")
            for w in m["warnings"]:
                print("!", w)
            if push:
                engine.push(REPO)
            else:
                # commit locally so the timeline grows even without a remote
                engine.git(REPO, "add", "-A")
                if engine.git(REPO, "diff", "--cached", "--quiet").returncode != 0:
                    from datetime import datetime
                    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
                    engine.git(REPO, "commit", "-m", f"deskprint snapshot {ts}")
                    engine.git(REPO, "tag", f"snapshot-{ts}")
                    print(f"Committed snapshot-{ts} (local)")
        self._run_async(fn)

    @pyqtSlot()
    def showDiff(self):
        self._run_async(lambda: engine.diff(REPO, HOME))

    @pyqtSlot()
    def restorePlan(self):
        self._run_async(lambda: engine.restore(REPO, HOME, apply=False))

    @pyqtSlot(bool, bool)
    def restoreApply(self, packages, configs):
        """Config/service restore runs in-process; package installs need sudo,
        so those go to a terminal where the user can type their password."""
        if packages:
            cmd = "deskprint restore --apply --yes" + \
                  ("" if configs else " --packages-only")
            term = next((t for t in ("konsole", "alacritty", "kitty", "xterm")
                         if engine.have(t)), None)
            if term:
                args = [term, "-e", "bash", "-lc", f"{cmd}; echo; read -p 'Done — Enter to close'"]
                subprocess.Popen(args)
                self._append_log(f"Restore launched in {term} (sudo prompt there).")
                return
        self._run_async(lambda: engine.restore(
            REPO, HOME, apply=True, yes=True, configs_only=True))

    @pyqtSlot(bool)
    def toggleSchedule(self, on):
        def fn():
            if on:
                engine.schedule(HOME, 6, REPO)
            else:
                subprocess.run(["systemctl", "--user", "disable", "--now",
                                "deskprint.timer"])
                print("Auto-snapshot disabled.")
        self._run_async(fn)

    @pyqtSlot(str, str, str, bool)
    def runSetup(self, repo_path, mode, value, schedule_on):
        """Onboarding wizard finish. mode: create | remote | local."""
        def fn():
            global REPO
            REPO = Path(repo_path).expanduser() if repo_path else REPO
            engine.setup_flow(
                REPO, HOME,
                remote=value if mode == "remote" else "",
                create_github=(value or "deskprint-snapshot")
                if mode == "create" else "",
                schedule_hours=6 if schedule_on else 0,
                capture_now=True, push_after=True)
            self._needs_setup = False
            cfg = engine.load_config()
            self._cfg_remote = cfg.get("remote", "")
            self._push_default = bool(cfg.get("push_after_capture", True))
            self.changed.emit()
        self._run_async(fn)

    @pyqtSlot(str, bool, bool)
    def saveSettings(self, remote, schedule_on, push_default):
        def fn():
            cfg = engine.load_config()
            cfg.update({"repo": str(REPO), "remote": remote,
                        "schedule_hours": 6 if schedule_on else 0,
                        "push_after_capture": push_default,
                        "onboarded": True})
            engine.save_config(cfg)
            if remote:
                engine.ensure_repo(REPO, remote)
                print(f"Remote set: {remote}")
            if schedule_on:
                engine.schedule(HOME, 6, REPO)
            else:
                subprocess.run(["systemctl", "--user", "disable", "--now",
                                "deskprint.timer"], capture_output=True)
                print("Auto-snapshot off.")
            self._cfg_remote = remote
            self._push_default = push_default
            print("Settings saved.")
        self._run_async(fn)

    @pyqtSlot()
    def runDoctor(self):
        self._run_async(lambda: engine.doctor(REPO, HOME))

    @pyqtSlot(int)
    def selectSnapshot(self, index):
        if not (0 <= index < len(self._timeline)):
            return
        h = self._timeline[index]["hash"]
        raw = git_out("show", f"{h}:manifest.json")
        try:
            m = json.loads(raw)
            pkgs = ", ".join(f"{k.replace('.txt','')} {v}"
                             for k, v in m["packages"].items())
            self._detail = (f"{m['hostname']} · {m['distro']} · kernel {m['kernel']}\n"
                            f"Captured {m['captured_at']}\n"
                            f"{m['config_files']} config files · {pkgs}\n"
                            f"{m['user_services']} user services · "
                            f"{m['system_services']} system services")
        except Exception:
            self._detail = git_out("show", "--stat", "--oneline", h)[:600]
        self.changed.emit()


def main():
    smoke = "--smoke-test" in sys.argv
    app = QApplication(sys.argv)
    app.setApplicationName("Deskprint")
    app.setOrganizationName("deskprint")
    app.setQuitOnLastWindowClosed(False)

    backend = Backend()
    qml_engine = QQmlApplicationEngine()
    qml_engine.rootContext().setContextProperty("backend", backend)
    qml_path = Path(__file__).resolve().parent / "Main.qml"
    if not qml_path.is_file():
        qml_path = (Path(sys.argv[0]).resolve().parent.parent
                    / "share/deskprint/gui/Main.qml")
    if not qml_path.is_file():
        qml_path = HOME / ".local/share/deskprint/gui/Main.qml"
    qml_engine.load(QUrl.fromLocalFile(str(qml_path)))
    if not qml_engine.rootObjects():
        print("Failed to load QML", file=sys.stderr)
        return 1
    window = qml_engine.rootObjects()[0]

    tray = QSystemTrayIcon(QIcon.fromTheme("camera-photo"), app)
    tray.setToolTip("Deskprint")
    menu = QMenu()
    act_open = QAction("Open Deskprint", menu)
    act_open.triggered.connect(lambda: (window.show(), window.raise_()))
    act_capture = QAction("Capture snapshot now", menu)
    act_capture.triggered.connect(lambda: backend.capture(False))
    act_quit = QAction("Quit", menu)
    act_quit.triggered.connect(app.quit)
    menu.addActions([act_open, act_capture])
    menu.addSeparator()
    menu.addAction(act_quit)
    tray.setContextMenu(menu)
    tray.activated.connect(
        lambda reason: (window.show(), window.raise_())
        if reason == QSystemTrayIcon.ActivationReason.Trigger else None)
    tray.show()
    backend.tray = tray

    backend.refresh()
    render_to = ""
    if "--render-to" in sys.argv:
        render_to = sys.argv[sys.argv.index("--render-to") + 1]
    if render_to:
        from PyQt6.QtCore import QTimer
        window.show()
        def grab():
            img = window.grabWindow()
            img.save(render_to)
            print(f"RENDERED {render_to} {img.width()}x{img.height()}")
            app.quit()
        QTimer.singleShot(2500, grab)
    if smoke:
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(2500, lambda: (
            print(f"SMOKE OK timeline={len(backend._timeline)} "
                  f"status={backend._status.splitlines()[0] if backend._status else ''}"),
            app.quit()))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
