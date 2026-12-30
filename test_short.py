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
        short.new(self.folder, "Test", "ink")
        self.state = short.load(self.folder / "state.json")
        self.style = short.load(self.folder / "style.json")

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            short.new(self.folder, "Another idea", "gouache")

    def test_invalid_slug(self):
        with self.assertRaises(ValueError):
            short.slug("../outside")

    def test_frozen_look(self):
        short.save(short.ROOT / "styles/ink.json", {})
        self.assertEqual(self.style, short.load(self.folder / "style.json"))

    def test_two_looks(self):
        path = self.folder.parent / "other"
        short.new(path, "Test", "gouache")
        result = short.build(self.shot, short.load(path / "style.json"), self.state, True)
        self.assertNotIn("cream paper", result)
        self.assertIn("gouache", result)
        path = self.folder.parent / "mix"
        short.new(path, "Test", "ink", "gouache")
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
                            ("caption", "word " * 9)):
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
            self.assertIn("Inspect the image only", stream.getvalue())
            self.assertIn("STEP 4. IMAGES", stream.getvalue())
            self.assertNotIn("STEP 1. REALITY", stream.getvalue())

    def setup_export(self):
        # Header fixture only. The packer is not a visual quality check.
        path = "media/s01-start-v02.png"
        (self.folder / path).write_bytes(b"\x89PNG\r\n\x1a\n")
        self.state["approved"]["s01-start"] = path
        self.shot["video_prompt"] = "prompts/s01-video-v01.txt"
        (self.folder / self.shot["video_prompt"]).write_text("CAMERA: Locked.")

    def record_review(self):
        short.review(self.folder, [self.shot], self.state,
                     {"s01-start": "One cup indoors behind closed glass."},
                     "Rain stays outside throughout.")

    def test_topic_context(self):
        path = self.folder.parent / "model"
        short.new(path, "Model", "gouache", topic="architecture")
        state = short.load(path / "state.json")
        self.assertEqual(state["topic"], "architecture")
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(path, state)
        self.assertIn("## Construction footprint", stream.getvalue())
        for step in short.STEPS:
            with self.subTest(step), contextlib.redirect_stdout(io.StringIO()) as stream:
                short.context(self.folder, dict(self.state, step=step))
                self.assertNotIn("footprint", stream.getvalue())
        short.save(self.folder / "shots.json", [self.shot, dict(self.shot, topic="architecture", id="s02")])
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(self.folder, dict(self.state, step="images"))
        self.assertEqual(stream.getvalue().count("## Construction footprint"), 1)

    def test_offline_architecture_reading(self):
        expected = {
            "facts": {"drawing-qa", "visualization-rendering"},
            "concepts": {"visualization-rendering"},
            "board": {"drawing-qa", "visualization-rendering", "render-prompt"},
            "images": {"visualization-rendering", "render-prompt", "render-critique-before-client"},
            "video": {"visualization-rendering", "render-critique-before-client"},
            "fix": {"drawing-qa", "visualization-rendering", "render-prompt",
                    "render-critique-before-client"},
        }
        markers = {"drawing-qa": "plan/elevation/section consistency",
                   "visualization-rendering": "Use staged previews",
                   "render-prompt": "Holding the same building across views",
                   "render-critique-before-client": "architectural credibility"}
        for step in short.STEPS:
            with self.subTest(step), contextlib.redirect_stdout(io.StringIO()) as stream:
                short.context(self.folder, dict(self.state, topic="architecture", step=step))
                output = stream.getvalue()
                self.assertEqual({k for k, v in markers.items() if v in output}, expected[step])
                self.assertNotIn("Hide it", output)
                self.assertNotIn("Optional bounded component picker", output)
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(self.folder, dict(self.state, topic="architecture", check_due=True))
            self.assertIn("architectural credibility", stream.getvalue())

    def test_changed_skill_blocks_only_affected_context(self):
        directory = short.ROOT / "workflow/topics/architecture/vendor"
        prompt = directory / "architect/skills/render-prompt/SKILL.md"
        prompt.write_text("changed")
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(self.folder, dict(self.state, step="images"))
            self.assertNotIn("Required architecture reading", stream.getvalue())
            short.context(self.folder, dict(self.state, topic="architecture", step="facts"))
            with self.assertRaisesRegex(ValueError, "Unverified local skill"):
                short.context(self.folder, dict(self.state, topic="architecture", step="board"))

    def test_mixed_architecture_review(self):
        self.setup_export()
        shots = [self.shot, dict(self.shot, id="s02", topic="architecture")]
        self.state["approved"]["s02-start"] = self.state["approved"]["s01-start"]
        note = dict(reference="Elevation A", geometry="Two roof windows match",
                    critique="The eaves cast consistent shadows", verdict="pass")
        for invalid in ("Looks fine", dict(note, verdict="blocked"), dict(note, geometry=" "),
                        dict(note, reference=""), dict(note, critique="")):
            with self.subTest(note=invalid), self.assertRaisesRegex(ValueError, "s02-start"):
                short.review(self.folder, shots, self.state,
                             {"s01-start": "Dry cup", "s02-start": invalid}, "Same window")
        short.review(self.folder, shots, self.state,
                     {"s01-start": "Dry cup", "s02-start": note}, "Same window")
        with short.ZipFile(short.pack(self.folder, shots, self.state)) as archive:
            self.assertEqual(len(archive.namelist()), 5)
        short.save(self.folder / "review.json", {
            "frames": {"s01-start": "Dry cup", "s02-start": dict(note, verdict="blocked")},
            "continuity": "Same window"})
        with self.assertRaisesRegex(ValueError, "review.json changed"):
            short.pack(self.folder, shots, self.state)
        self.state["visual_review"]["frames"]["s02-start"] = "Old review"
        with self.assertRaisesRegex(ValueError, "s02-start"):
            short.pack(self.folder, shots, self.state)

    def test_topic_scope_and_legacy(self):
        # The same stage name can have a different meaning in another topic.
        self.shot.update(stage="foundation", frame="A makeup brush applies foundation.")
        short.validate([self.shot], self.state)
        specialist = dict(self.state, topic="architecture")
        with self.assertRaisesRegex(ValueError, "unknown footprint"):
            short.validate([self.shot], specialist)
        short.validate([dict(self.shot, topic="general")], specialist)
        del self.state["topic"]
        with self.assertRaisesRegex(ValueError, "unknown footprint"):
            short.validate([self.shot], self.state)
        short.validate([dict(self.shot, stage="other")], self.state)

    def test_unknown_topic(self):
        with self.assertRaisesRegex(ValueError, "Unknown topic"):
            short.validate([dict(self.shot, topic="../other")], self.state)
        with self.assertRaisesRegex(ValueError, "Unknown topic"):
            short.new(self.folder.parent / "bad", "Test", "ink", topic="typo")

    def test_topic_change_requires_review(self):
        self.setup_export()
        self.record_review()
        self.state["topic"] = "architecture"
        with self.assertRaisesRegex(ValueError, "stale"):
            short.pack(self.folder, [self.shot], self.state)

    def test_foundation_requires_verified_footprint(self):
        self.shot["topic"] = "architecture"
        self.shot.update(stage="foundation", footprint=dict(
            source="perspective", reference="Front image", comparison="Looks similar"))
        with self.assertRaisesRegex(ValueError, "unknown footprint"):
            short.validate([self.shot], self.state)
        self.shot["footprint"] = dict(source="plan", reference="plan-v1",
                                      comparison="Offset wings meet at the recessed link")
        short.validate([self.shot], self.state)

    def test_view_coverage(self):
        self.shot["camera"] = "Orbit 6 degrees"
        for mode in (None, "visible-only"):
            self.shot["view_evidence"] = dict(camera=self.shot["camera"], coverage=mode,
                                               basis="Front photo")
            with self.assertRaisesRegex(ValueError, "ALERT"):
                short.validate([self.shot], self.state)
        self.shot["view_evidence"].update(coverage="multi-view", basis="Matched model renders")
        short.validate([self.shot], self.state)
        self.shot["camera"] = "Orbit 180 degrees"
        with self.assertRaisesRegex(ValueError, "ALERT"):
            short.validate([self.shot], self.state)

    def test_review_required_and_invalidated(self):
        self.setup_export()
        with self.assertRaisesRegex(ValueError, "visual review"):
            short.pack(self.folder, [self.shot], self.state)
        with self.assertRaisesRegex(ValueError, "s01-start"):
            short.review(self.folder, [self.shot], self.state, {}, "Checked")
        self.record_review()
        for path in (self.state["approved"]["s01-start"], self.shot["video_prompt"]):
            with (self.folder / path).open("ab") as stream:
                stream.write(b"\nchanged")
            with self.assertRaisesRegex(ValueError, "stale"):
                short.pack(self.folder, [self.shot], self.state)
            self.record_review()
        (self.folder / self.shot["video_prompt"]).write_text("CAMERA: Orbit around house")
        with self.assertRaisesRegex(ValueError, "ALERT"):
            self.record_review()

    def test_end_review_and_board_revision(self):
        self.setup_export()
        self.shot["end_image"] = True
        self.state["approved"]["s01-end"] = self.state["approved"]["s01-start"]
        with self.assertRaisesRegex(ValueError, "s01-end"):
            self.record_review()
        self.shot["end_image"] = False
        self.record_review()
        self.shot["end"] = "Cup tips over."
        with self.assertRaisesRegex(ValueError, "stale"):
            short.pack(self.folder, [self.shot], short.load(self.folder / "state.json"))

    def test_export_files_and_versioning(self):
        self.setup_export()
        (self.folder / "media/rejected.png").write_bytes(b"rejected")
        self.record_review()
        one = short.pack(self.folder, [self.shot], self.state)
        two = short.pack(self.folder, [self.shot], self.state)
        self.assertNotEqual(one, two)
        with short.ZipFile(one) as archive:
            self.assertIsNone(archive.testzip())
            self.assertEqual(set(archive.namelist()), {"START.md", "s01-start.png", "s01-motion.txt"})
            self.assertIn("5 s after editing", archive.read("START.md").decode())
            self.assertEqual(archive.read("s01-motion.txt"), b"CAMERA: Locked.")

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

    def test_production_language(self):
        root = Path(__file__).resolve().parent
        for name in ("AGENTS.md", "CLAUDE.md", "short.py"):
            self.assertNotRegex(short.read(root / name), r"[\u0400-\u04ff]")
        for directory in ("workflow", "styles", "library", ".claude/skills"):
            for path in (root / directory).rglob("*"):
                if path.suffix in (".md", ".json"):
                    with self.subTest(path=path):
                        self.assertNotRegex(short.read(path), r"[\u0400-\u04ff]")
        brief = self.shot["caption"]
        self.assertRegex(brief, r"[\u0400-\u04ff]")
        other = self.folder.parent / "localized"
        short.new(other, brief, "ink")
        self.assertEqual(short.read(other / "idea.md").strip(), brief)
        text = short.build(self.shot, self.style, self.state, draft=True)
        self.assertNotRegex(text, r"[\u0400-\u04ff]")
        self.setup_export()
        self.record_review()
        with short.ZipFile(short.pack(self.folder, [self.shot], self.state)) as archive:
            self.assertIn("Caption — " + brief, archive.read("START.md").decode())
