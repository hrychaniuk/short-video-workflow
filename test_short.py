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
