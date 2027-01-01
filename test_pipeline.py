"""Isolated schema-2 behavior. No generated media or network."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import board
import pipeline as flow
import quality as qa
import renderer
import settings
import short
from tests import support


class Pipeline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "episodes/unit"
        short.new(self.folder, "A to B", image_review="agent")
        support.without_tables(self.folder)
        self.state = settings.episode(self.folder)
        self.a = dict(id="s01", kind="still", shows="real_still", reason="Study the color",
                      angle="front", framing="wide", block="a", on_screen=4, captions=[], frame="Blue disc",
                      light="day", checks={"One disc?":"critical"}, uses=[], no_subject="Simple mark", motion="zoom")
        self.b = dict(self.a, id="s02", frame="Red disc")
        self.graphic = dict(id="s01", kind="graphic", block="a", on_screen=8, captions=[],
                            shows="diagram", reason="Compare two sizes", angle="front", framing="wide", scene="Example", props={})
        self.shots = [self.a, self.b]

    def task(self):
        return flow.next_action(short.ROOT, self.folder, self.state, self.shots)

    def decide(self, stage):
        flow.accept(short.ROOT, self.folder, self.shots, self.state, stage, "user", "Test decision")

    def plan(self):
        for name in ("facts.md", "concepts.md"):
            (self.folder / name).write_text("A to B.")
        self.decide("story")
        self.review()
        self.decide("board")

    def review(self):
        support.review_plan(short.ROOT, self.folder, self.shots, self.state)

    def image(self, key, version=1):
        path = f"media/{key}-v{version:02}.png"
        Image.new("RGB", (720, 1280), "blue").save(self.folder / path)
        return path

    def submit(self, key):
        path = self.image(key)
        task = self.task()
        self.assertEqual(task["action"], "inspect_image")
        report = qa.read_json(self.folder, "review.json")
        shot = flow.by_slot(self.shots, key)
        note = dict(verdict="pass", reviewer="self",
            answers={"One disc?":dict(answer="yes", seen="One disc in the center")},
            **{k: task[k] for k in ("path", "plan", "sha256")})
        report["frames"][key] = support.mark(self.folder, shot, key, self.state, note)
        cards = flow.bindings(short.ROOT, self.folder, self.shots, self.state)
        support.save_request(self.folder, shot, key, self.state, cards, path)
        flow.save(self.folder / "review.json", report)
        self.assertEqual(self.task()["action"], "accept_image")
        flow.review_slot(short.ROOT, self.folder, self.shots, self.state, key, path, "user", "+")

    def test_medium_matrix_and_zero_clip_warning(self):
        for scene in ("LayerRig", "Example"):
            with self.assertRaisesRegex(ValueError, "s01: real_motion cannot use graphic"):
                board.validate([dict(self.graphic, shows="real_motion", scene=scene)], self.state)
        self.shots = [self.graphic]
        self.plan()
        self.graphic["props"]["height"] = 120
        self.assertEqual(self.task()["action"], "write_board")
        self.review()
        task = self.task()
        self.assertEqual(task["action"], "accept_board")
        self.assertEqual(next(iter(task)), "warning")
        self.assertTrue(flow.status(task).splitlines()[0].startswith("⚠️ 0 кліпів"))
        self.assertIn("схема кодом", flow.status(task))
        self.assertEqual(task["totals"]["Remotion"], dict(shots=1, seconds=8))
        self.assertEqual(task["totals"]["Flow"], dict(shots=0, seconds=0))
        clip = short.load(short.ROOT / "tests/fixtures/clip.json")
        self.shots = [clip, self.b, dict(self.graphic, id="s03", on_screen=3)]
        self.review()
        task = self.task()
        self.assertNotIn("warning", task)
        self.assertIn(clip["map"]["D"], flow.status(task))
        self.assertEqual(task["totals"]["Flow"], dict(shots=1, seconds=5))
        self.assertEqual(task["totals"]["Remotion"], dict(shots=2, seconds=7))
        self.assertEqual([r["id"] for r in task["rows"]], ["s01", "s02", "s03"])
        clip["shows"] = "diagram"
        self.assertEqual(self.task()["action"], "write_board")

    def test_medium_evidence(self):
        self.plan()
        doc = qa.read_json(self.folder, "creative.json")
        for seen in ('"Invented" s01', '"A to B" s77', '"A to B"', "s01 only"):
            doc["answers"]["medium"]["seen"] = seen
            flow.save(self.folder / "creative.json", doc)
            task = self.task()
            self.assertEqual(task["action"], "write_board")
            self.assertIn("medium", task["why"])

    def old_episode(self):
        """Episodes created before rules 2 have no marker and keep their original gates."""
        del self.state["rules"]
        flow.save(self.folder / "state.json", self.state)
        for shot in self.shots:
            del shot["angle"], shot["framing"]

    def test_schema_two_backfill_reopens_only_board_approval(self):
        self.old_episode()
        self.plan()
        self.submit("s01-start")
        self.submit("s02-start")
        del self.a["shows"], self.a["reason"], self.b["shows"]
        for index, shot in enumerate(self.shots):
            self.state["board"][shot["id"]]["sha256"] = flow.fingerprint(
                index, self.state["topic"], self.state["mode"], shot)
        flow.save(self.folder / "state.json", self.state)
        creative = qa.read_json(self.folder, "creative.json")
        medium = creative["answers"].pop("medium")
        flow.save(self.folder / "creative.json", creative)
        before = {p:p.read_bytes() for p in self.folder.rglob("*") if p.is_file()}
        task = self.task()
        self.assertEqual(task["action"], "write_board")
        self.assertIn("s01: add shows, reason", task["why"])
        self.assertIn("s02: add shows", flow.status(task))
        self.assertEqual(before, {p:p.read_bytes() for p in before})
        self.a.update(shows="real_still", reason="Study the color")
        self.b.update(shows="real_still")
        self.assertIn("medium", self.task()["why"])
        creative["answers"]["medium"] = medium
        flow.save(self.folder / "creative.json", creative)
        task = self.task()
        self.assertEqual(task["action"], "accept_board")
        self.assertTrue(flow.status(task).startswith("⚠️ 0 кліпів"))
        self.assertEqual([row["id"] for row in task["rows"]], ["s01", "s02"])
        before = qa.read_json(self.folder, "state.json")
        self.assertEqual(self.state, before)
        self.decide("board")
        for key in ("story", "approved", "approvals"):
            self.assertEqual(self.state[key], before[key])
        self.assertEqual(self.task()["action"], "render_draft")
        self.a["frame"] = "Green disc"
        self.assertEqual(self.task()["action"], "accept_board")

    def test_safe_area_at_creation_and_validation(self):
        for edge in ("right", "bottom", "top"):
            target = self.folder.parent / edge
            with self.assertRaisesRegex(ValueError, "box_px.*safe_area"):
                short.new(target, "A to B", overrides={"safe_area": {edge: 0.55}})
            self.assertFalse(target.exists())
        self.state["config"]["safe_area"]["right"] = 0.19
        with self.assertRaisesRegex(ValueError, "box_px.*safe_area"):
            board.validate(self.shots, self.state, self.folder)

    def test_render_budget_counts_versions_and_resets_after_pass(self):
        self.shots = [dict(self.graphic, scene="Counter")]
        self.plan()
        revisions = {"draft": 0, "final": 0}

        def render_inputs(root, folder, shots, state, cards, target):
            return revisions[target]

        def encode(root, command, entry, composition, output, *args):
            output.write_bytes(output.name.encode())

        def reviewed(target, verdict):
            revisions[target] += 1
            path = renderer.render(short.ROOT, self.folder, self.shots, self.state, target)
            self.state = settings.episode(self.folder)
            task = self.task()
            self.assertEqual(task["action"], "inspect_" + target)
            report = qa.read_json(self.folder, "review.json")
            answers = {k:dict(answer="yes", seen="Fixture checked") for k in task["checks"]}
            if verdict == "blocked":
                answers["motion"] = dict(answer="no", seen=f"Bad motion in {path.name}")
            report[target] = dict(verdict=verdict, reviewer="self", sha256=task["sha256"],
                                  path=task["path"], answers=answers)
            flow.save(self.folder / "review.json", report)
            return self.task()

        with patch.object(flow, "render_input", render_inputs), \
             patch.object(renderer, "build", return_value=self.folder / "entry.tsx"), \
             patch.object(renderer, "remotion", encode):
            for target in ("draft", "final"):
                self.state["config"]["corrections"]["max_per_item"] = 1
                for _ in range(2):
                    task = reviewed(target, "blocked")
                    self.assertEqual(task["action"], "fix_" + target)
                    self.assertEqual(task["who"], "agent")
                    self.assertEqual(self.task(), task)
                    blocked = reviewed(target, "blocked")
                    self.assertEqual(blocked["action"], "blocked")
                    self.assertEqual(blocked["who"], "user")
                    self.assertIn(Path(blocked["path"]).name, blocked["review"]["answers"]["motion"]["seen"])
                    self.assertEqual(reviewed(target, "pass")["action"], "accept_" + target)
                self.decide(target)

    def test_render_inspection_gates_both_stages(self):
        self.shots = [dict(self.graphic, scene="Counter")]
        self.plan()
        exports = self.folder / "exports"
        exports.mkdir()
        cards = flow.verify_plan(short.ROOT, self.folder, self.shots, self.state)
        for target in ("draft", "final"):
            self.assertEqual(self.task()["action"], "render_" + target)
            path = exports / f"unit-{target}-v01.mp4"
            path.write_bytes(b"mock render")
            record = dict(path=str(path.relative_to(self.folder)), sha256=qa.digest(path.read_bytes()),
                          inputs=flow.render_input(short.ROOT, self.folder, self.shots, self.state, cards, target))
            self.state["renders"][target] = record
            task = self.task()
            self.assertEqual(task["action"], "inspect_" + target)
            self.assertEqual(task["who"], "agent")
            with self.assertRaisesRegex(ValueError, "inspection"):
                self.decide(target)
            report = qa.read_json(self.folder, "review.json")
            note = dict(verdict="blocked", reviewer="self", sha256=task["sha256"],
                        answers={k:dict(answer="yes", seen="Fixture checked") for k in task["checks"]})
            report[target] = note
            note["answers"]["motion"]["answer"] = "no"
            for verdict in ("blocked", "pass"):
                note["verdict"] = verdict
                flow.save(self.folder / "review.json", report)
                self.assertEqual(self.task()["action"], "fix_" + target)
                self.assertEqual(self.task()["who"], "agent")
                with self.assertRaises(ValueError):
                    self.decide(target)
            note["answers"]["motion"]["answer"] = "yes"
            flow.save(self.folder / "review.json", report)
            self.assertEqual(self.task()["action"], "accept_" + target)
            self.assertEqual(self.task()["who"], "user")
            path.write_bytes(b"replaced")
            self.assertEqual(self.task()["action"], "render_" + target)
            with self.assertRaises(ValueError):
                self.decide(target)
            record["sha256"] = qa.digest(path.read_bytes())
            self.assertEqual(self.task()["action"], "inspect_" + target)
            with self.assertRaisesRegex(ValueError, "stale inspection"):
                self.decide(target)
            note["sha256"] = record["sha256"]
            flow.save(self.folder / "review.json", report)
            self.decide(target)
        self.assertEqual(self.task()["action"], "done")
        report["draft"]["verdict"] = "blocked"
        flow.save(self.folder / "review.json", report)
        self.assertEqual(self.task()["action"], "fix_draft")
        with self.assertRaises(ValueError):
            self.decide("final")

    def test_read_only_and_order(self):
        def snapshot():
            return {p.name:(p.stat().st_mtime_ns, p.read_bytes()) for p in self.folder.rglob("*") if p.is_file()}
        before = snapshot()
        self.assertEqual(self.task()["action"], "write_story")
        self.assertEqual(self.task(), self.task())
        self.assertEqual(before, snapshot())
        self.plan()
        self.assertEqual(self.task()["action"], "generate_image")
        self.submit("s01-start")
        self.submit("s02-start")
        before = snapshot()
        self.assertEqual(self.task()["action"], "render_draft")
        self.assertEqual(before, snapshot())
        self.image("s01-start", 100)
        self.image("s01-start", 99)
        self.assertTrue(self.task()["path"].endswith("v100.png"))

    def test_local_invalidation(self):
        self.plan()
        self.submit("s01-start")
        self.submit("s02-start")
        keep = self.state["board"]["s02"].copy()
        self.a["captions"] = [{"from":0,"to":1,"text":"Зміна"}]
        self.assertEqual(self.task()["action"], "write_board")
        self.review()
        self.assertEqual(self.task()["action"], "accept_board")
        self.decide("board")
        self.assertEqual(self.state["board"]["s02"], keep)
        self.assertEqual(self.task()["action"], "render_draft")
        (self.folder / "facts.md").write_text("Additional fact")
        self.assertEqual(self.task()["action"], "accept_story")
        self.decide("story")
        self.assertEqual(self.task()["action"], "render_draft")
        self.b["frame"] = "Green disc"
        self.review()
        self.decide("board")
        self.assertEqual(self.task()["slot"], "s02-start")
        self.assertEqual(self.task()["action"], "inspect_image")
        self.assertEqual(self.task()["progress"]["ready"], 1)
        Image.new("RGB", (720,1280), "red").save(self.folder / self.state["approved"]["s01-start"])
        self.assertEqual(self.task()["slot"], "s01-start")

    def test_rejection_limit_and_independent_shots(self):
        self.plan()
        for i in (1, 2, 3):
            key = "s01-start"
            path = self.image(key, i)
            flow.review_slot(short.ROOT, self.folder, self.shots, self.state, key, path, reason="Wrong shape")
        self.assertEqual(self.task()["slot"], "s02-start")
        self.submit("s02-start")
        self.assertEqual(self.task()["action"], "blocked")
        self.assertEqual(self.task()["who"], "user")
        with self.assertRaises(ValueError):
            self.decide("final")

    def test_graphic_and_layer(self):
        self.shots = [self.graphic]
        self.plan()
        self.assertEqual(self.task()["action"], "write_scene")
        (self.folder / "scenes/Example.tsx").write_text("export default () => null")
        self.assertEqual(self.task()["action"], "render_draft")
        self.graphic["layers"] = ["a"]
        self.review()
        self.decide("board")
        self.assertEqual(self.task()["action"], "make_reference")
        item = dict(role="layer", path="media/part.png", anchor=[2,2], pivot=[1,1])
        flow.save(self.folder / "refs.json", {"a":item})
        for mode, color in [("RGB", "red"), ("RGBA", "blue"), ("RGBA", (0,0,0,0))]:
            Image.new(mode, (4,4), color).save(self.folder / item["path"])
            self.assertEqual(self.task()["action"], "make_reference")
        image = Image.new("RGBA", (4,4))
        image.putpixel((1,1), (255,0,0,255))
        image.save(self.folder / item["path"])
        self.assertEqual(self.task()["action"], "render_draft")

    def test_time_blocks_playback_and_captions(self):
        clip = short.load(short.ROOT / "tests/fixtures/clip.json")
        repeat = dict(id="s02", kind="clip", shows="real_motion", reason="Replay the movement",
                      block="a", source="s01", on_screen=3, captions=[],
                      playback=[{"from":0,"to":6,"rate":2,"reverse":False}])
        self.assertEqual(board.validate([clip, repeat], self.state), 8)
        repeat["playback"][0]["reverse"] = True
        with self.assertRaisesRegex(ValueError, "reversible"):
            board.validate([clip, repeat], self.state)
        clip["reversible"] = True
        board.validate([clip, repeat], self.state)
        for change in (dict(source="s02"), dict(on_screen=4), dict(on_screen=3.01), dict(block="b")):
            with self.assertRaises(ValueError):
                board.validate([clip, dict(repeat, **change)], self.state)
        with self.assertRaisesRegex(ValueError, "contiguous"):
            board.validate([self.a,dict(self.b,block="b"),dict(self.b,id="s03")],self.state)
        for text in ("А " * 9, "Ш" * 80, "А\nБ\nВ"):
            with self.assertRaises(ValueError):
                board.validate([dict(self.graphic, captions=[{"from":0,"to":1,"text":text}])],
                               self.state, self.folder)
