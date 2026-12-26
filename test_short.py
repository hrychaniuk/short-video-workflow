import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import short


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.shot = short.load(short.ROOT / "docs/shot.json")
        for folder in ("styles", "workflow", "docs"):
            shutil.copytree(short.ROOT / folder, root / folder)
        switch = patch.object(short, "ROOT", root)
        switch.start()
        self.addCleanup(switch.stop)
        self.folder = root / "episodes/test"
        short.new(self.folder, "Тест", "ink")
        self.state = short.load(self.folder / "state.json")
        self.style = short.load(self.folder / "style.json")

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            short.new(self.folder, "Інша тема", "gouache")

    def test_invalid_slug(self):
        with self.assertRaises(ValueError):
            short.slug("../outside")

    def test_frozen_look(self):
        short.save(short.ROOT / "styles/ink.json", {})
        self.assertEqual(self.style, short.load(self.folder / "style.json"))

    def test_two_looks(self):
        path = self.folder.parent / "other"
        short.new(path, "Тест", "gouache")
        result = short.build(self.shot, short.load(path / "style.json"), self.state, True)
        self.assertNotIn("cream paper", result)
        self.assertIn("gouache", result)
        path = self.folder.parent / "mix"
        short.new(path, "Тест", "ink", "gouache")
        mix = short.load(path / "style.json")
        self.assertEqual(self.style["image"], mix["image"])
        self.assertIn("gouache", mix["video"])

    def test_map(self):
        image, video = short.build(self.shot, self.style, self.state, True).split("\nVIDEO\n")
        self.assertNotRegex(image.lower(), r"\brain\b")
        self.assertIn("NEW: Fresh fine rain", video)
        self.assertNotIn(self.shot["map"]["A"], video)
        self.assertNotIn("CHANGING:", video)

    def test_approval(self):
        def build():
            return short.build(self.shot, self.style, self.state)
        with self.assertRaises(ValueError):
            build()
        self.state["approved"]["s01-start"] = "media/s01-start-v02.png"
        self.assertIn("v02.png", build())
        self.state["needs_review"] = ["s01"]
        with self.assertRaises(ValueError):
            build()
        self.state["needs_review"] = []
        self.shot["end_image"] = True
        with self.assertRaises(ValueError):
            build()

    def test_trim(self):
        self.assertEqual(short.validate([self.shot], self.state), 5)

    def test_bad_shots(self):
        for prop, value in (("seconds", 5), ("trim", 6), ("map", {}), ("start", "continue"),
                            ("caption", "раз " * 9)):
            with self.subTest(prop), self.assertRaises(ValueError):
                short.validate([{**self.shot, prop: value}], self.state)
        with self.assertRaises(ValueError):
            short.validate([self.shot, self.shot], self.state)

    def test_continuation_after_rain(self):
        with self.assertRaises(ValueError):
            short.validate([self.shot, dict(self.shot, id="s02", start="continue")], self.state)

    def test_resume(self):
        for step in short.STEPS:
            with self.subTest(step), contextlib.redirect_stdout(io.StringIO()) as stream:
                short.context(self.folder, dict(self.state, step=step))
                self.assertIn("# STEP", stream.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(self.folder, dict(self.state, check_due=True))
            self.assertIn("Тільки перевірка", stream.getvalue())
            self.assertIn("STEP 4. IMAGES", stream.getvalue())
            self.assertNotIn("STEP 1. REALITY", stream.getvalue())

    def setup_export(self):
        # Header fixture only. The packer is not a visual quality check.
        path = "media/s01-start-v02.png"
        (self.folder / path).write_bytes(b"\x89PNG\r\n\x1a\n")
        self.state["approved"]["s01-start"] = path
        self.shot["video_prompt"] = "prompts/s01-video-v01.txt"
        (self.folder / self.shot["video_prompt"]).write_text("Camera locked.")

    def test_export_files_and_versioning(self):
        self.setup_export()
        (self.folder / "media/rejected.png").write_bytes(b"rejected")
        one = short.pack(self.folder, [self.shot], self.state)
        two = short.pack(self.folder, [self.shot], self.state)
        self.assertNotEqual(one, two)
        with short.ZipFile(one) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {"START.md", "s01-start.png", "s01-motion.txt"})
            self.assertIn("5 с після монтажу", archive.read("START.md").decode())
            self.assertEqual(archive.read("s01-motion.txt"), b"Camera locked.")

    def test_no_false_handoff(self):
        self.setup_export()
        for ref in ("media/missing.png", "media/../idea.md", "/etc/hosts", "media/bad.png"):
            (self.folder / "media/bad.png").write_text("image description")
            self.state["approved"]["s01-start"] = ref
            with self.subTest(ref), self.assertRaises(ValueError):
                short.pack(self.folder, [self.shot], self.state)
        self.assertFalse((self.folder / "exports").exists())

    def test_export_gates(self):
        self.setup_export()
        for field, value in [("check_due", True), ("needs_review", ["s01"]), ("approved", {})]:
            with self.subTest(field), self.assertRaises(ValueError):
                short.pack(self.folder, [self.shot], {**self.state, field: value})
        with self.assertRaises(ValueError):
            short.pack(self.folder, [dict(self.shot, end_image=True)], self.state)
        self.shot.pop("video_prompt")
        with self.assertRaises(ValueError):
            short.pack(self.folder, [self.shot], self.state)
