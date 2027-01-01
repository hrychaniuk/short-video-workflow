import contextlib
import io
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import short
import pipeline as pipe
import quality as qa
import usage
from tests import support
from PIL import Image


class Workflow(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.shot = short.load(short.ROOT / "tests/fixtures/clip.json")
        del self.shot["elements"]
        for folder in ("styles", "workflow", "docs", "models", "library"):
            # A working copy can hold private references. Tests create their own.
            shutil.copytree(short.ROOT / folder, root / folder, ignore=shutil.ignore_patterns("private"))
        shutil.copy(short.ROOT / "config.json", root)
        switch = patch.object(short, "ROOT", root)
        switch.start()
        self.addCleanup(switch.stop)
        self.folder = root / "episodes/test"
        short.new(self.folder, "A to B", "ink", overrides={"duration": {"block": [1, 20]}}, image_review="agent")
        support.without_tables(self.folder)
        self.state = short.load(self.folder / "state.json")
        self.style = short.load(self.folder / "style.json")
        def render_version(folder, state, target, inputs):
            record = state["renders"].get(target, {})
            qa.require(record.get("inputs") == inputs, "Missing or stale " + target)
            return record
        renderer = patch.object(pipe, "render_version", render_version)
        renderer.start()
        self.addCleanup(renderer.stop)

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
        self.assertNotRegex(image.lower(), r"\bparticles\b")
        self.assertIn("NEW: Fresh fine particles", video)
        self.assertNotIn(self.shot["map"]["A"], video)
        self.assertNotIn("CHANGING:", video)

    def test_approval(self):
        def build():
            return short.build(self.shot, self.style, self.state, folder=self.folder)
        with self.assertRaises(ValueError):
            build()
        self.setup_export()
        self.assertIn("v02.png", build())
        saved = self.state["approvals"].pop("s01-start")
        with self.assertRaises(ValueError):
            build()
        self.state["approvals"]["s01-start"] = saved
        self.shot["transient_plan"] = "Cut before particles fades."
        self.shot["end_image"] = True
        with self.assertRaises(ValueError):
            build()

    def test_trim(self):
        self.assertEqual(short.validate([self.shot], self.state), 5)

    def test_bad_shots(self):
        for prop, value in (("seconds", 5), ("trim", 6), ("map", {}), ("start", "continue"),
                            ("captions", [{"from":0, "to":1, "text":"слово " * 9}])):
            with self.subTest(prop), self.assertRaises(ValueError):
                short.validate([{**self.shot, prop: value}], self.state)
        with self.assertRaises(ValueError):
            short.validate([self.shot, self.shot], self.state)

    def test_continuation_after_particles(self):
        with self.assertRaises(ValueError):
            short.validate([self.shot, dict(self.shot, id="s02", start="continue")], self.state)

    def test_resume(self):
        for step in short.STEPS:
            with self.subTest(step), contextlib.redirect_stdout(io.StringIO()) as stream:
                short.context(self.folder, self.state, step)
                self.assertIn("# STEP", stream.getvalue())
        self.setup_export()
        short.save(self.folder / "review.json", {})
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(self.folder, self.state)
            self.assertIn("Inspect the file only", stream.getvalue())
            self.assertIn("STEP 4. IMAGES", stream.getvalue())
            self.assertNotIn("STEP 1. REALITY", stream.getvalue())

    def setup_export(self):
        path = "media/s01-start-v02.png"
        Image.new("RGB", (720, 1280), "blue").save(self.folder / path)
        shutil.copy(short.ROOT / "docs/review.json", self.folder)
        for name in ("facts.md", "board.md", "concepts.md"):
            (self.folder / name).write_text("A moves toward B.")
        self.shot["video_prompt"] = "prompts/s01-video-v01.txt"
        self.prompt = self.folder / self.shot["video_prompt"]
        self.prompt.write_text(short.build(self.shot, self.style, self.state, True).split("\nVIDEO\n")[1])
        self.accept([self.shot])

    def decide(self, target, shots, actor="user"):
        pipe.accept(short.ROOT, self.folder, shots, self.state, target, actor, "Test decision")

    def board(self, shots):
        self.decide("story", shots)
        support.review_plan(short.ROOT, self.folder, shots, self.state)
        self.decide("board", shots)
        return pipe.verify_plan(short.ROOT, self.folder, shots, self.state)

    def stamp(self, shots, slot, report):
        sh = pipe.by_slot(shots, slot)
        cards = pipe.bindings(short.ROOT, self.folder, shots, self.state)
        if not pipe.current(self.folder, slot):
            shutil.copy(self.folder / "media/s01-start-v02.png", self.folder / f"media/{slot}-v02.png")
        version = pipe.version_info(self.folder, sh, slot, self.state, cards)
        report["frames"][slot].update(version)
        support.mark(self.folder, sh, slot, self.state, report["frames"][slot])
        support.save_request(self.folder, sh, slot, self.state, cards, version["path"])
        short.save(self.folder / "review.json", report)

    def fake_render(self, shots, target="draft"):
        folder = self.folder
        cards = pipe.verify_plan(short.ROOT, folder, shots, self.state)
        inputs = pipe.render_input(short.ROOT, folder, shots, self.state, cards, target)
        record = dict(inputs=inputs, path="exports/test-" + target + "-v01.mp4", sha256="fixture")
        self.state["renders"][target] = record
        report = short.load(folder / "review.json")
        report[target] = dict(reviewer="self", verdict="pass", sha256=record["sha256"],
                              answers={k: dict(answer="yes", seen="Fixture checked") for k in pipe.RENDER_CHECKS})
        short.save(folder / "review.json", report)
        self.decide(target, shots)

    def accept(self, shots):
        short.save(self.folder / "shots.json", shots)
        self.board(shots)
        for sh in shots:
            for slot in short.slots(sh):
                report = short.load(self.folder / "review.json")
                if slot not in report["frames"]:
                    raise ValueError(slot + " requires review")
                self.stamp(shots, slot, report)
                short.approve(self.folder, shots, self.state, slot, f"media/{slot}-v02.png", "user", "yes")
        self.fake_render(shots)

    def record_review(self):
        short.review(self.folder, [self.shot], self.state)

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
                short.context(self.folder, self.state, step)
                self.assertNotIn("footprint", stream.getvalue())
        short.save(self.folder / "shots.json", [self.shot, dict(self.shot, topic="architecture", id="s02")])
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(self.folder, self.state, "images")
        self.assertEqual(stream.getvalue().count("## Construction footprint"), 1)

    def test_offline_architecture_reading(self):
        expected = {
            "facts": {"drawing-qa", "visualization-rendering"},
            "concepts": {"visualization-rendering"},
            "board": {"drawing-qa", "visualization-rendering", "render-prompt"},
            "masters": {"visualization-rendering", "render-prompt", "render-critique-before-client"},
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
                short.context(self.folder, dict(self.state, topic="architecture"), step)
                output = stream.getvalue()
                self.assertEqual({k for k, v in markers.items() if v in output}, expected[step])
                self.assertNotIn("Hide it", output)
                self.assertNotIn("Optional bounded component picker", output)
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(self.folder, dict(self.state, topic="architecture"), "images")
            self.assertIn("architectural credibility", stream.getvalue())

    def test_changed_skill_blocks_only_affected_context(self):
        directory = short.ROOT / "workflow/topics/architecture/vendor"
        prompt = directory / "architect/skills/render-prompt/SKILL.md"
        prompt.write_text("changed")
        with contextlib.redirect_stdout(io.StringIO()) as stream:
            short.context(self.folder, self.state, "images")
            self.assertNotIn("Required architecture reading", stream.getvalue())
            short.context(self.folder, dict(self.state, topic="architecture"), "facts")
            with self.assertRaisesRegex(ValueError, "Unverified local skill"):
                short.context(self.folder, dict(self.state, topic="architecture"), "board")

    def test_mixed_architecture_review(self):
        self.setup_export()
        shots = [self.shot, dict(self.shot, id="s02", topic="architecture", uses=[], views={}, no_subject="Standalone structure")]
        report = short.load(self.folder / "review.json")
        frame = report["frames"]["s01-start"]
        note = dict(frame, reference="Elevation A", geometry="Two marks match",
                    critique="Consistent shadows")
        for invalid in ("Looks fine", dict(note, verdict="blocked"), dict(note, geometry=" "),
                        dict(note, reference=""), dict(note, critique="")):
            with self.subTest(note=invalid), self.assertRaisesRegex(ValueError, "s02-start"):
                short.inspect_note(shots[1], "s02-start", self.state, invalid)
        report["frames"]["s02-start"] = note
        short.save(self.folder / "review.json", report)
        self.accept(shots)
        short.review(self.folder, shots, self.state)
        with short.ZipFile(short.pack(self.folder, shots, self.state)) as archive:
            self.assertEqual(len(archive.namelist()), 5)
        report = short.load(self.folder / "review.json")
        report["frames"]["s02-start"]["verdict"] = "blocked"
        short.save(self.folder / "review.json", report)
        with self.assertRaisesRegex(ValueError, "s02-start"):
            short.pack(self.folder, shots, self.state)

    def test_topic_scope_and_legacy(self):
        # The same stage name can have a different meaning in another topic.
        self.shot.update(stage="foundation", frame="A neutral label.")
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
        self.shot["move"] = dict(kind="orbit", direction="left around the wall",
                                 coverage="visible-only", basis="Front photo", target="the rear")
        with self.assertRaisesRegex(ValueError, "unsupported view"):
            short.validate([self.shot], self.state)
        self.shot["move"].update(coverage="multi-view", basis="Matched model renders")
        self.shot["camera"] = qa.camera(self.shot)
        short.validate([self.shot], self.state)
        for line in ("Camera circles the block", "Pan 180 degrees", "Fly behind the block"):
            self.shot["camera"] = line
            with self.assertRaisesRegex(ValueError, "camera"):
                short.validate([self.shot], self.state)

    def test_review_required_and_invalidated(self):
        self.setup_export()
        with self.assertRaisesRegex(ValueError, "visual review"):
            short.pack(self.folder, [self.shot], self.state)
        self.record_review()
        image = self.folder / self.state["approved"]["s01-start"]
        Image.new("RGB", (720, 1280), "red").save(image)
        with self.assertRaisesRegex(ValueError, "stale"):
            short.pack(self.folder, [self.shot], self.state)
        with self.assertRaisesRegex(ValueError, "stale"):
            short.build(self.shot, self.style, self.state, folder=self.folder)
        self.accept([self.shot])
        self.record_review()
        self.prompt.write_text(self.prompt.read_text() + "\n")
        with self.assertRaisesRegex(ValueError, "stale"):
            short.pack(self.folder, [self.shot], self.state)
        for line in ("CAMERA: Orbit around block", "CAMERA: Locked.", "CAMERA: Locked.\nEND: Wrong"):
            self.prompt.write_text(line)
            with self.assertRaisesRegex(ValueError, "ALERT"):
                self.record_review()

    def test_end_review_and_board_revision(self):
        self.setup_export()
        self.shot["transient_plan"] = "Cut before particles fades."
        self.shot["end_image"] = True
        with self.assertRaisesRegex(ValueError, "s01-end"):
            self.accept([self.shot])
        report = short.load(self.folder / "review.json")
        report["frames"]["s01-end"] = report["frames"]["s01-start"]
        short.save(self.folder / "review.json", report)
        with self.assertRaisesRegex(ValueError, "identical"):
            self.accept([self.shot])
        self.shot["end"] = "A turns."
        with self.assertRaisesRegex(ValueError, "STALE_REVIEW"):
            short.pack(self.folder, [self.shot], self.state)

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
            self.assertIn("trim 1 s", archive.read("START.md").decode())
            self.assertEqual(archive.read("s01-motion.txt"), self.prompt.read_bytes())

    def test_author_accepted_frames_are_packed_without_image_reviews(self):
        self.state["image_review"] = "author"
        self.setup_export()
        report = short.load(self.folder / "review.json")
        report.update(frames={})
        report.pop("continuity", None)
        short.save(self.folder / "review.json", report)
        self.record_review()
        with short.ZipFile(short.pack(self.folder, [self.shot], self.state)) as archive:
            self.assertEqual(set(archive.namelist()), {"START.md", "s01-start.png", "s01-motion.txt"})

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
        for field, value in [("story", {}), ("draft", {}), ("approved", {})]:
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
        brief = self.shot["captions"][0]["text"]
        self.assertRegex(brief, r"[\u0400-\u04ff]")
        other = self.folder.parent / "localized"
        short.new(other, brief, "ink")
        self.assertEqual(short.read(other / "idea.md").strip(), brief)
        text = short.build(self.shot, self.style, self.state, draft=True)
        self.assertNotRegex(text, r"[\u0400-\u04ff]")
        self.setup_export()
        self.record_review()
        with short.ZipFile(short.pack(self.folder, [self.shot], self.state)) as archive:
            self.assertNotIn(brief, archive.read("START.md").decode())

    def test_generation_modes(self):
        for mode, allowed in (("guided", set()), ("assisted", {"frame"}),
                              ("autonomous", {"board", "frame"})):
            for stage in ("board", "frame"):
                state = dict(mode=mode)
                self.assertEqual(qa.decision(state, stage, "user", "yes")["by"], "user")
                if stage in allowed:
                    self.assertEqual(qa.decision(state, stage, "agent", "Reviewed")["by"], "agent")
                else:
                    with self.assertRaises(ValueError):
                        qa.decision(state, stage, "agent", "Reviewed")

    def test_invalid_media(self):
        file = self.folder / "media/bad.png"
        file.write_bytes(b"\x89PNG\r\n\x1a\n")
        with self.assertRaises(ValueError):
            qa.decode(file)
        for size in ((1, 1), (1280, 720), (360, 640)):
            Image.new("RGB", size).save(file)
            with self.assertRaises(ValueError):
                qa.decode(file)

    def test_real_formats(self):
        for ext in ("jpg", "png", "webp"):
            path = self.folder / ("media/test." + ext)
            Image.new("RGB", (720, 1280)).save(path)
            self.assertTrue(qa.decode(path))

    def test_visual_severity(self):
        note = short.load(short.ROOT / "docs/review.json")["frames"]["s01-start"]
        for invalid in ("x", "FAIL: three dots", {}, dict(note, verdict="blocked")):
            with self.assertRaises(ValueError):
                short.inspect_note(self.shot, "s01-start", self.state, invalid)
        for q, level in self.shot["checks"].items():
            for answer in ("no", "unsure"):
                row = note["answers"][q]
                row.update(answer=answer, accepted_reason="Small difference in line texture")
                if level == "cosmetic":
                    short.inspect_note(self.shot, "s01-start", self.state, note)
                    row.pop("accepted_reason")
                    with self.assertRaises(ValueError):
                        short.inspect_note(self.shot, "s01-start", self.state, note)
                else:
                    with self.assertRaises(ValueError):
                        short.inspect_note(self.shot, "s01-start", self.state, note)
                row.update(answer="yes")

    def test_blocked_creative(self):
        self.setup_export()
        path = self.folder / "creative.json"
        data = short.load(path)
        data["answers"]["motion"]["answer"] = "no"
        short.save(path, data)
        with self.assertRaisesRegex(ValueError, "motion"):
            self.decide("board", [self.shot])

    def test_stage_and_issues(self):
        self.setup_export()
        for state in (dict(self.state, story={}), dict(self.state, board={}), dict(self.state, draft={})):
            with self.assertRaises(ValueError):
                short.review(self.folder, [self.shot], state)

    def test_stale_inputs(self):
        self.setup_export()
        self.record_review()
        for name in ("facts.md", "concepts.md"):
            path = self.folder / name
            original = path.read_text()
            path.write_text(original + "\n")
            with self.assertRaisesRegex(ValueError, "stale"):
                short.pack(self.folder, [self.shot], self.state)
            path.write_text(original)
        (self.folder / "facts.md").write_text("# Verdict\n")
        with self.assertRaisesRegex(ValueError, "Empty"):
            self.record_review()

    def test_refs(self):
        def resolve():
            return qa.references(short.ROOT, self.folder, [self.shot])
        self.shot.update(uses=["a"])
        short.save(self.folder / "refs.json", {"a":dict(role="motion",description="A moves")})
        self.assertIn("moves", resolve()["a"]["description"])
        self.shot.update(uses=["missing"], views={}, no_subject="Source lookup only")
        with self.assertRaisesRegex(ValueError, "UNKNOWN_REF"):
            resolve()
        card = {"role": "geometry", "description": "Two blue shapes"}
        short.save(self.folder / "refs.json", {"missing":card})
        with self.assertRaisesRegex(ValueError, "NO_REF"):
            resolve()
        card.update(path="media/geometry.png")
        short.save(self.folder / "refs.json", {"missing":card})
        Image.new("RGB", (320, 200)).save(self.folder / card["path"])
        self.assertTrue(resolve()["missing"]["sha256"])

    def test_plan_checks(self):
        with self.assertRaisesRegex(ValueError, "Expected 30"):
            short.validate([self.shot], dict(self.state, duration=30))
        for change in (dict(captions=[{"from":0,"to":1,"text":""}]), dict(captions=[{"from":0,"to":1,"text":"ABC"}]), dict(risk="high"), dict(checks={})):
            with self.assertRaises(ValueError):
                short.validate([dict(self.shot, **change)], self.state)
        short.validate([dict(self.shot, captions=[])], self.state)
        with self.assertRaisesRegex(ValueError, "(?s)s01.*s02"):
            short.validate([dict(self.shot, captions=None), dict(self.shot, id="s02", trim=40)], self.state)

    def test_continuity(self):
        self.setup_export()
        report = short.load(self.folder / "review.json")
        for broken in ("x", dict(report["continuity"], verdict="blocked")):
            short.save(self.folder / "review.json", dict(report, continuity=broken))
            with self.assertRaisesRegex(ValueError, "continuity"):
                self.record_review()

    def test_wrong_motion(self):
        self.setup_export()
        good = self.prompt.read_text()
        for text in (good.replace("Fresh fine particles", "Blue bricks"), good + "\nNEW: More particles",
                     good + "\n" + self.shot["captions"][0]["text"], good.replace("END:", "WHEN:"), good + "\nOrbit the block."):
            self.prompt.write_text(text)
            with self.assertRaises(ValueError):
                self.record_review()

    def test_usage_measurement_and_privacy(self):
        def read(percent):
            return {"accountId":"private", "rateLimitsByLimitId":{"codex":{
                "primary":{"usedPercent":percent, "windowDurationMins":300, "resetsAt":1900000000},
                "secondary":{"usedPercent":12, "windowDurationMins":10080, "resetsAt":1901000000}}}}
        usage.track(self.folder, "before", "a", read(18))
        line = usage.track(self.folder, "after", "a", read(20), 325)
        self.assertIn("+2 pp", line)
        self.assertIn("80% left", line)
        self.assertIn("7d no visible change", line)
        self.assertNotIn("private", (self.folder / "usage.json").read_text())
        for phase in ("before", "after"):
            with self.assertRaises(ValueError):
                usage.track(self.folder, phase, "a", read(25))
        usage.track(self.folder, "before", "b", {})
        line = usage.track(self.folder, "after", "b", {}, outcome="failed")
        self.assertIn("tokens unavailable", line)
        self.assertIn("limits unavailable", line)
        self.assertIn("325 measured tokens across 1/2", usage.track(self.folder, "summary", None, {}))
        self.setup_export()
        self.record_review()
        with short.ZipFile(short.pack(self.folder, [self.shot], self.state)) as archive:
            self.assertNotIn("usage.json", archive.namelist())

    def test_usage_windows(self):
        for index, (a, b, reset) in enumerate([(0, 25, 2000000000), (30, 5, 1900000000), (0, 20, None)]):
            key = "try-" + str(index)
            raw = {"rateLimits":{"primary":{"windowDurationMins":1440,"usedPercent":a,"resetsAt":1900000000}}}
            usage.track(self.folder, "before", key, raw)
            raw["rateLimits"]["primary"].update(usedPercent=b, resetsAt=reset)
            line = usage.track(self.folder, "after", key, raw)
            self.assertIn("24h change unavailable", line)
        self.assertFalse(usage.windows({"rateLimits":{"primary":{"usedPercent":None,"windowDurationMins":300}}}))

    def shape(self):
        # Synthetic files test the gate, not the appearance of generated objects.
        self.setup_export()
        refs = short.load(Path(__file__).parent / "tests/fixtures/shape.json")
        refs["shape"]["basis"] = "exact"
        for name, view in refs["shape"]["views"].items():
            view.update(surfaces=[name], source="verified-model")
        for view in refs["shape"]["views"].values():
            view.update(verdict="pass", seen="Test fixture inspected")
        for name in ("a-sheet.png", "section.png"):
            Image.new("RGB", (300, 100)).save(self.folder / "media" / name)
        shots = [dict(self.shot, id=f"s{i:02}", uses=["shape"], views={"shape":dict(complexity="complex", change="none", route=[dict(view=view, surfaces=[view])])})
                 for i, view in enumerate(("top", "side-section", "front"), 1)]
        for shot, framing in zip(shots, ("wide", "medium", "close")):
            shot["framing"] = framing
        short.save(self.folder / "refs.json", refs)
        return shots, refs

    def test_locked_cameras_still_need_all_views(self):
        shots, refs = self.shape()
        for missing in ("front", "top", "side-section"):
            short.save(self.folder / "refs.json", refs)
            from copy import deepcopy
            broken = deepcopy(shots)
            for sh in broken:
                if sh["views"]["shape"]["route"][0]["view"] == missing:
                    sh.pop("views")
            with self.assertRaisesRegex(ValueError, "MISSING_VIEW"):
                self.board(broken)
        short.save(self.folder / "refs.json", {"shape":{"role":"subject","description":"Blue block"}})
        with self.assertRaisesRegex(ValueError, "MISSING_VIEW"):
            self.board(shots)

    def test_cutaway_and_missing_part(self):
        shots, refs = self.shape()
        section = refs["shape"]["views"]["side-section"]
        for field in ("section", "evidence", "seen"):
            value = section.pop(field)
            short.save(self.folder / "refs.json", refs)
            with self.assertRaises(ValueError):
                self.board(shots)
            section[field] = value
        refs["shape"]["views"]["front"]["visible"].pop("tabs")
        short.save(self.folder / "refs.json", refs)
        with self.assertRaisesRegex(ValueError, "PART_COVERAGE"):
            self.board(shots)

    def test_master_packet_and_stale_master(self):
        shots, refs = self.shape()
        self.board(shots)
        top, side, front = [short.prepare(self.folder, shots, self.state, s["id"]+"-start") for s in shots]
        self.assertEqual(len(top["attach"]), 2)
        self.assertEqual(len(side["attach"]), 3)
        self.assertNotIn("core", front["compare"]["shape"])
        self.assertIn("core", side["compare"]["shape"])
        self.assertIn("Two front arcs", front["identity"])
        self.assertNotIn("Four equal rings", front["identity"])
        Image.new("RGB", (300,100), "red").save(self.folder / "media/a-sheet.png")
        old = self.state["prepared"]["s01-start"]
        short.prepare(self.folder, shots, self.state, "s01-start")
        self.assertNotEqual(old, self.state["prepared"]["s01-start"])

    def test_front_tab_defect_blocks_approval(self):
        shots, refs = self.shape()
        self.board(shots)
        shutil.copy(self.folder / "media/s01-start-v02.png", self.folder / "media/s03-start-v02.png")
        def accept():
            short.approve(self.folder, shots, self.state, "s03-start", "media/s03-start-v02.png", "user", "yes")
        with self.assertRaisesRegex(ValueError, "prepare"):
            accept()
        packet = short.prepare(self.folder, shots, self.state, "s03-start")
        answers = {q:dict(answer="yes", seen="Fixture OK") for q in packet["checks"]}
        tab = next(q for q in answers if "tabs" in q)
        answers[tab] = dict(answer="no", seen="Right tab missing")
        note = dict(verdict="pass", reviewer="self", answers=answers)
        self.stamp(shots, "s03-start", {"frames":{"s03-start":note}})
        with self.assertRaisesRegex(ValueError, "tabs"):
            accept()
        answers[tab] = dict(answer="yes", seen="Both tabs present")
        self.stamp(shots, "s03-start", {"frames":{"s03-start":note}})
        accept()

    def test_reuse_private_sheet_across_shots(self):
        shots, refs = self.shape()
        path = short.ROOT / "library/private"
        path.mkdir()
        for view in refs["shape"]["views"].values():
            view["path"] = "library/private/a-sheet.png"
            if "evidence" in view:
                view["evidence"] = "library/private/section.png"
        for name in ("a-sheet.png", "section.png"):
            shutil.copy(self.folder / "media" / name, path / name)
        short.save(path / "shape.json", refs)
        short.save(self.folder / "refs.json", {})
        self.board(shots)
        report = short.load(self.folder / "review.json")
        for sh in shots:
            key = sh["id"] + "-start"
            packet = short.prepare(self.folder, shots, self.state, key)
            self.assertIn("library/private/a-sheet.png", packet["attach"])
            report["frames"][key] = dict(verdict="pass", reviewer="self", answers={
                q: dict(answer="yes", seen="Test fixture") for q in packet["checks"]})
            self.stamp(shots, key, report)
            short.approve(self.folder, shots, self.state, key, f"media/{key}-v02.png", "user", "yes")
        self.fake_render(shots)
        short.review(self.folder, shots, self.state)
        with short.ZipFile(short.pack(self.folder, shots, self.state)) as archive:
            self.assertFalse(any("sheet" in name or "diagram" in name for name in archive.namelist()))

    def turning_subject(self):
        self.setup_export()
        cards = short.load(short.ROOT / "docs/subject.json")
        for view in cards["subject-01"]["views"].values():
            view.update(seen="Synthetic coverage test", verdict="pass")
        Image.new("RGB", (420, 180)).save(self.folder / "media/subject-sheet.png")
        short.save(self.folder / "refs.json", cards)
        route = [{"view":name, "surfaces":[surface]}
                 for name, surface in zip("abc", ("front", "side", "rear"))]
        self.shot.update(uses=["subject-01"], end_image=True,
                         views={"subject-01":dict(complexity="complex", change="turn", route=route)})
        self.shot["map"].update(D="", B="The object turns in place.")
        self.shot["places"] = [dict(item="subject-01", to="Turned around its own axis at the center")]
        return cards, self.shot["views"]["subject-01"]

    def test_one_complex_subject_needs_master_even_when_locked(self):
        cards, plan = self.turning_subject()
        plan.update(change="none", route=[])
        with self.assertRaisesRegex(ValueError, "MISSING_VIEW"):
            self.board([self.shot])
        plan.update(complexity="simple", reason="Attempt to skip")
        with self.assertRaisesRegex(ValueError, "MASTER_REQUIRED"):
            self.board([self.shot])

    def test_rotation_needs_intermediate_and_rear_evidence(self):
        cards, plan = self.turning_subject()
        del self.shot["end_image"]
        self.board([self.shot])
        self.assertEqual(list(pipe.slots(self.shot)), ["s01-start"])
        for index in (1, 2):
            point = plan["route"][index]
            original = point["view"]
            point["view"] = "a"
            with self.assertRaisesRegex(ValueError, "UNCOVERED_SURFACE"):
                self.board([self.shot])
            point["view"] = original
        plan["route"].pop(1)
        with self.assertRaisesRegex(ValueError, "INCOMPLETE_ROUTE"):
            self.board([self.shot])

    def test_uncertain_side_is_not_proof(self):
        cards, plan = self.turning_subject()
        cards["subject-01"]["views"]["c"]["source"] = "designed"
        short.save(self.folder / "refs.json", cards)
        with self.assertRaisesRegex(ValueError, "UNKNOWN_GEOMETRY"):
            self.board([self.shot])
        cards["subject-01"]["basis"] = "original"
        short.save(self.folder / "refs.json", cards)
        self.board([self.shot])

    def test_slot_specific_projection(self):
        self.turning_subject()
        self.board([self.shot])
        first = short.prepare(self.folder, [self.shot], self.state, "s01-start")
        self.assertEqual(len(first["routes"]["subject-01"]), 3)
        self.assertNotIn("panel", first["compare"]["subject-01"])
        note = dict(verdict="pass", reviewer="self", answers={
            q: dict(answer="yes", seen="Test fixture") for q in first["checks"]})
        self.stamp([self.shot], "s01-start", {"frames":{"s01-start":note}})
        short.approve(self.folder, [self.shot], self.state, "s01-start", "media/s01-start-v02.png", "user", "yes")
        last = short.prepare(self.folder, [self.shot], self.state, "s01-end")
        self.assertIn("panel", last["compare"]["subject-01"])
        self.assertIn("media/s01-start-v02.png", last["attach"])

    def test_subject_specific_parts_follow_the_card(self):
        cards, plan = self.turning_subject()
        obj = cards["subject-01"]
        for key in ("seam", "fastener", "joint"):
            obj["parts"][key] = "Specific shape and position"
            for view in obj["views"].values():
                view["visible"][key] = "A visible feature unique to this object"
        short.save(self.folder / "refs.json", cards)
        self.board([self.shot])
        first = short.prepare(self.folder, [self.shot], self.state, "s01-start")
        for part in ("seam", "fastener", "joint"):
            self.assertTrue(any(part in question for question in first["checks"]))

    def test_caption_fonts_for_all_themes(self):
        for file in (short.ROOT / "styles").glob("*.json"):
            with self.subTest(style=file.stem):
                target = self.folder.parent / ("preview-" + file.stem)
                short.new(target, "Test", file.stem, video_style="ink")
                config = short.load(file)["typography"]
                self.assertEqual(short.load(target / "typography/preset.json"), config)
                self.assertEqual(short.load(target / "style.json")["typography"], config)
                self.assertEqual((target / "typography" / config["file"]).read_bytes(),
                                 (file.parent / "fonts" / file.stem / config["file"]).read_bytes())
                prompt = short.build(self.shot, short.load(target / "style.json"), self.state, True)
                self.assertNotIn(config["family"], prompt)

    def test_caption_font_is_frozen_and_checked(self):
        self.setup_export()
        self.record_review()
        name = self.style["typography"]["file"]
        (short.ROOT / "styles/fonts/ink" / name).write_bytes(b"changed")
        with short.ZipFile(short.pack(self.folder, [self.shot], self.state)) as archive:
            self.assertNotIn("typography/" + name, archive.namelist())
        (self.folder / "typography" / name).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "Caption font changed"):
            short.pack(self.folder, [self.shot], self.state)

    def test_captionless_handoff(self):
        self.shot.update(captions=[])
        self.setup_export()
        self.record_review()
        with short.ZipFile(short.pack(self.folder, [self.shot], self.state)) as archive:
            self.assertFalse(any(name.startswith("typography/") for name in archive.namelist()))

    def test_correction_budget_survives_resume(self):
        base = "master-01-v01"
        for i in (1, 2):
            key = f"master-01-v0{i+1}"
            msg = usage.track(self.folder, "before", key, {}, repair_of=base)
            self.assertIn(f"{i}/2", msg)
            with self.assertRaisesRegex(ValueError, "pending correction"):
                usage.track(self.folder, "before", "duplicate", {}, repair_of=base)
            usage.track(self.folder, "after", key, {}, outcome="failed")
        with self.assertRaisesRegex(ValueError, "Repair limit"):
            usage.track(self.folder, "before", "attempt-four", {}, repair_of=base)
        with self.assertRaisesRegex(ValueError, "original attempt"):
            usage.track(self.folder, "before", "attempt-five", {}, repair_of=key)
        self.assertEqual(len(short.load(self.folder / "usage.json")), 2)
        self.assertIn("1/2", usage.track(self.folder, "before", "other-v02", {}, repair_of="other-v01"))

    def test_correction_does_not_approve_the_result(self):
        usage.track(self.folder, "before", "s01-start-v02", {}, repair_of="s01-start-v01")
        usage.track(self.folder, "after", "s01-start-v02", {})
        self.assertFalse(short.load(self.folder / "state.json")["approved"])
        with self.assertRaisesRegex(ValueError, "user approval required"):
            qa.decision(dict(self.state, mode="guided"), "frame", "agent", "Corrected the reported issue")

    def test_frozen_config_and_sources(self):
        import settings
        target = self.folder.parent / "wide"
        short.new(target, "A", mode="guided", overrides={
            "output": {"width": 1920, "height": 1080}, "defaults": {"mode": "autonomous"},
            "corrections": {"max_per_item": 0}})
        short.save(short.ROOT / "config.json", {})
        state = settings.episode(target)
        self.assertEqual(state["mode"], "guided")
        self.assertIn('defaults.mode = "guided"  [--mode]', list(settings.describe(state)))
        self.assertEqual(state["origins"]["output.width"], "episode")
        self.assertEqual(state["origins"]["output.fps"], "config.json")
        self.assertIn("16:9", short.build(self.shot, self.style, state, True))
        with self.assertRaisesRegex(ValueError, "Separate caption preset"):
            settings.check_canvas(state["config"], self.style["typography"])
        file = target / "media/wide.png"
        Image.new("RGB", (1280, 720)).save(file)
        self.assertTrue(qa.decode(file))
        with self.assertRaisesRegex(ValueError, "Repair limit"):
            usage.track(target, "before", "a2", {}, repair_of="a1")

    def test_config_errors(self):
        for value in ({"typo": 1}, {"output": {"fp": 1}}, {"output": {"fps": True}},
                      {"duration": {"block": [5, 1]}}, {"safe_area": {"top": 1}}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                short.new(self.folder.parent / "bad", "A", overrides=value)

    def test_legacy_episode_preserved(self):
        import settings
        path = self.folder / "state.json"
        short.save(path, {"step": "facts"})
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "Legacy episode"):
            settings.episode(self.folder)
        self.assertEqual(before, path.read_bytes())
