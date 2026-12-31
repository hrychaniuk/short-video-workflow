import subprocess
import tempfile
import unittest
from pathlib import Path

from startup import refresh


class Startup(unittest.TestCase):
    def git(self, cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, text=True, capture_output=True).stdout.strip()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.source = root / "source"
        self.local = root / "local"
        self.git(root, "init", "-b", "main", "source")
        self.commit(self.source, "rules", "first")
        self.git(root, "clone", str(self.source), "local")

    def commit(self, repo, path, value):
        (repo / path).write_text(value)
        self.git(repo, "add", path)
        self.git(repo, "-c", "user.name=Fixture", "-c", "user.email=local@example.test",
                 "-c", "commit.gpgSign=false", "commit", "-m", value)

    def test_current_check_and_fast_forward(self):
        self.assertTrue(refresh(self.local).startswith("CURRENT"))
        self.commit(self.source, "rules", "second")
        self.assertTrue(refresh(self.local, check_only=True).startswith("BEHIND"))
        self.assertEqual((self.local / "rules").read_text(), "first")
        self.assertTrue(refresh(self.local).startswith("UPDATED"))
        self.assertEqual((self.local / "rules").read_text(), "second")
        self.assertTrue(refresh(self.local).startswith("CURRENT"))

    def test_preserve_changes(self):
        self.commit(self.source, "rules", "second")
        (self.local / "rules").write_text("draft")
        self.assertIn("local changes", refresh(self.local))
        self.assertEqual((self.local / "rules").read_text(), "draft")

    def test_no_branch_switch(self):
        self.git(self.local, "switch", "-c", "draft")
        self.commit(self.source, "rules", "second")
        self.assertIn("outside main", refresh(self.local))
        self.assertEqual((self.local / "rules").read_text(), "first")

    def test_no_history_rewrite(self):
        self.commit(self.local, "mine", "work")
        head = self.git(self.local, "rev-parse", "HEAD")
        self.assertIn("1 ahead, 0 behind", refresh(self.local))
        self.commit(self.source, "rules", "second")
        self.assertIn("1 ahead, 1 behind", refresh(self.local))
        self.assertEqual(self.git(self.local, "rev-parse", "HEAD"), head)

    def test_ignored_collision(self):
        (self.local / ".git/info/exclude").write_text("private\n")
        (self.local / "private").write_text("personal draft")
        self.commit(self.source, "private", "remote")
        self.assertIn("fast-forward failed", refresh(self.local))
        self.assertEqual((self.local / "private").read_text(), "personal draft")

    def test_offline_and_zip(self):
        self.commit(self.source, "rules", "second")
        self.git(self.local, "remote", "set-url", "origin", str(self.source.parent / "absent"))
        self.assertIn("UNVERIFIED", refresh(self.local))
        self.assertIn("UNVERIFIED", refresh(self.local.parent))
        self.assertEqual((self.local / "rules").read_text(), "first")
