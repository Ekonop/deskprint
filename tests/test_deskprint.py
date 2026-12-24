import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import deskprint


class ScrubTest(unittest.TestCase):
    def test_github_token_redacted(self):
        clean, hits = deskprint.scrub("token = ghp_" + "a" * 36)
        self.assertNotIn("ghp_", clean)
        self.assertIn("github-token", hits)

    def test_plain_config_untouched(self):
        clean, hits = deskprint.scrub("[General]\nColorScheme=BreezeDark\n")
        self.assertEqual(hits, [])
        self.assertIn("BreezeDark", clean)


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = Path(self.tmp.name) / "home"
        self.repo = Path(self.tmp.name) / "repo"
        (self.home / ".config/autostart").mkdir(parents=True)
        (self.home / ".config/kdeglobals").write_text("[General]\nX=1\n")
        (self.home / ".bashrc").write_text("export EDITOR=micro\n")
        (self.home / ".config/autostart/tray.desktop").write_text(
            "[Desktop Entry]\nName=My Tray\nExec=my-tray\n")
        # must never be captured: not on the allowlist / secret-looking
        (self.home / ".config/secret-token.txt").write_text("ghp_" + "b" * 36)
        (self.home / "Documents").mkdir()
        (self.home / "Documents/notes.txt").write_text("private")

    def tearDown(self):
        self.tmp.cleanup()

    def test_capture_allowlist_only(self):
        m = deskprint.capture(self.repo, self.home)
        self.assertTrue((self.repo / "home/.config/kdeglobals").is_file())
        self.assertTrue((self.repo / "home/.config/autostart/tray.desktop").is_file())
        self.assertFalse((self.repo / "home/Documents").exists())
        self.assertFalse(any("secret" in str(p) for p in self.repo.rglob("*")))
        manifest = json.loads((self.repo / "manifest.json").read_text())
        self.assertEqual(manifest["tool"], "deskprint")
        self.assertGreaterEqual(m["config_files"], 3)
        autostart = (self.repo / "system/autostart-apps.txt").read_text()
        self.assertIn("My Tray", autostart)

    def test_restore_dry_run_changes_nothing(self):
        deskprint.capture(self.repo, self.home)
        (self.home / ".bashrc").write_text("changed\n")
        deskprint.restore(self.repo, self.home, apply=False)
        self.assertEqual((self.home / ".bashrc").read_text(), "changed\n")

    def test_diff_reports_drift(self):
        deskprint.capture(self.repo, self.home)
        (self.home / ".bashrc").write_text("changed\n")
        import io
        from contextlib import redirect_stdout
        buf = io.StringIO()
        with redirect_stdout(buf):
            deskprint.diff(self.repo, self.home)
        self.assertIn(".bashrc", buf.getvalue())


class MonitorsFactTest(unittest.TestCase):
    def test_missing_monitor_tools_keep_a_placeholder(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            repo = Path(td) / "repo"
            home.mkdir(parents=True)
            with mock.patch.object(deskprint, "run", return_value=""):
                deskprint.capture(repo, home)
            monitors = repo / "system/monitors.txt"
            self.assertTrue(monitors.is_file())
            first = monitors.read_text()
            self.assertIn("no monitor output", first)
            with mock.patch.object(deskprint, "run", return_value=""):
                deskprint.capture(repo, home)
            self.assertTrue(monitors.is_file())
            self.assertEqual(monitors.read_text(), first)


if __name__ == "__main__":
    unittest.main()


class SetupDoctorTest(unittest.TestCase):
    def test_setup_local_and_doctor(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            (home / ".config").mkdir(parents=True)
            (home / ".config/kdeglobals").write_text("[General]\n")
            repo = Path(td) / "snap"
            cfg = deskprint.setup_flow(repo, home, schedule_hours=0)
            self.assertTrue(cfg["onboarded"])
            self.assertTrue((repo / "manifest.json").is_file())
            self.assertEqual(deskprint.load_config(home)["repo"], str(repo))
            # doctor: remote+timer off, so overall False but must not crash
            self.assertFalse(deskprint.doctor(repo, home))

    def test_config_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            deskprint.save_config({"repo": "/x", "onboarded": True}, home)
            self.assertEqual(deskprint.configured_repo(home), Path("/x"))


class ObservabilityTest(unittest.TestCase):
    def test_history_changes_verify(self):
        with tempfile.TemporaryDirectory() as td:
            home = Path(td) / "home"
            (home / ".config").mkdir(parents=True)
            (home / ".config/kdeglobals").write_text("[General]\nA=1\n")
            repo = Path(td) / "snap"
            deskprint.setup_flow(repo, home, schedule_hours=0)
            (home / ".config/kdeglobals").write_text("[General]\nA=2\n")
            deskprint.capture(repo, home)
            deskprint.git(repo, "add", "-A")
            deskprint.git(repo, "commit", "-m", "second")
            hist = deskprint.history(repo)
            self.assertEqual(len(hist), 2)
            self.assertGreater(hist[0]["size_bytes"], 0)
            c = deskprint.changes_between(repo, hist[1]["hash"], hist[0]["hash"])
            self.assertIn("home/.config/kdeglobals", c["files_modified"])
            self.assertTrue(deskprint.verify(repo))
            self.assertIn("git_history", deskprint.storage_breakdown(repo))
