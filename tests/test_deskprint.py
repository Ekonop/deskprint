import json
import sys
import tempfile
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
