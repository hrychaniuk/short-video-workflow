"""Isolated schema-2 behavior. No generated media or network."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from PIL import Image

import board
import pipeline as flow
import quality as qa
import settings
import short


class Pipeline(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "episodes/unit"
        short.new(self.folder, "A and B")
        self.state = settings.episode(self.folder)
        self.a = dict(id="s01", kind="still", block="a", on_screen=4, captions=[], frame="Blue disc",
                      light="day", checks={"One disc?":"critical"}, uses=[], no_subject="Simple mark", motion="zoom")
        self.b = dict(self.a, id="s02", frame="Red disc")
        self.graphic = dict(id="s01", kind="graphic", block="a", on_screen=8, captions=[],
                            scene="Example", props={})
        self.shots = [self.a, self.b]

    def task(self):
        return flow.next_action(short.ROOT, self.folder, self.state, self.shots)

    def decide(self, stage):
        flow.accept(short.ROOT, self.folder, self.shots, self.state, stage, "user", "Test decision")

    def plan(self):
        for name in ("facts.md", "concepts.md"):
            (self.folder / name).write_text("A to B.")
        shutil.copy(short.ROOT / "docs/creative.json", self.folder)
        self.decide("story")
        self.decide("board")

    def image(self, key, version=1):
        path = f"media/{key}-v{version:02}.png"
        Image.new("RGB", (720, 1280), "blue").save(self.folder / path)
        return path

    def submit(self, key):
        path = self.image(key)
        task = self.task()
        self.assertEqual(task["action"], "inspect_image")
        report = qa.read_json(self.folder, "review.json")
        report["frames"][key] = dict(verdict="pass", reviewer="self",
            answers={"One disc?":dict(answer="yes", seen="One disc in the center")},
            **{k: task[k] for k in ("path", "plan", "sha256")})
        flow.save(self.folder / "review.json", report)
        self.assertEqual(self.task()["action"], "accept_image")
        flow.review_slot(short.ROOT, self.folder, self.shots, self.state, key, path, "agent", "Verified")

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
        self.assertEqual(self.task()["action"], "accept_board")
        self.decide("board")
        self.assertEqual(self.state["board"]["s02"], keep)
        self.assertEqual(self.task()["action"], "render_draft")
        (self.folder / "facts.md").write_text("Additional fact")
        self.assertEqual(self.task()["action"], "accept_story")
        self.decide("story")
        self.assertEqual(self.task()["action"], "render_draft")
        self.b["frame"] = "Green disc"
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
        repeat = dict(id="s02", kind="clip", block="a", source="s01", on_screen=3, captions=[],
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
