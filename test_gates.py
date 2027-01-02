"""Every global gate must stop the exact failure it was written for."""
import contextlib
import io
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

import board
import captions
import measure
import pipeline as flow
import quality as qa
import settings
import short
import usage
from tests import support


class Gates(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.folder = self.tmp / "episodes/unit"
        short.new(self.folder, "A to B", overrides={"duration": {"block": [1, 60]}}, image_review="agent")
        self.state = settings.episode(self.folder)
        clip = short.load(short.ROOT / "tests/fixtures/clip.json")
        clip["map"] = dict(clip["map"], B="A cup slides to the right edge.", D="")
        clip["elements"] = [dict(name="Тло", group="A", type="static"), dict(name="Камера", group="camera", type="static"),
                            dict(name="Чашка", group="B", type="travel", direction="вправо",
                                 quote="slides to the right edge")]
        clip.update(captions=[], risk="medium", checks={"One cup?": "critical"},
                    places=[dict(item="Cup", to="On the right half of the table")])
        del clip["no_places"]
        support.retell(clip)
        self.shots = [clip, dict(clip, id="s02", framing="close")]

    def task(self):
        return flow.next_action(short.ROOT, self.folder, self.state, self.shots)

    def decide(self, stage):
        flow.accept(short.ROOT, self.folder, self.shots, self.state, stage, "user", "+")

    def story(self):
        for name in ("facts.md", "concepts.md"):
            (self.folder / name).write_text("A to B.")
        self.decide("story")

    def plan(self):
        flow.save(self.folder / "shots.json", self.shots)
        self.story()
        support.review_plan(short.ROOT, self.folder, self.shots, self.state)
        self.decide("board")

    def cards(self):
        return flow.bindings(short.ROOT, self.folder, self.shots, self.state)

    def draw(self, key, color="blue", version=1, extra=()):
        """Save an image with its request and a passing review, then return the task."""
        path = f"media/{key}-v{version:02}.png"
        Image.new("RGB", (720, 1280), color).save(self.folder / path)
        shot = flow.by_slot(self.shots, key)
        cards = self.cards()
        support.save_request(self.folder, shot, key, self.state, cards, path, extra)
        note = dict(flow.version_info(self.folder, shot, key, self.state, cards), verdict="pass", reviewer="self",
                    answers={"One cup?": dict(answer="yes", seen="One cup on the left")})
        self.note(key, support.mark(self.folder, shot, key, self.state, note))
        return self.task()

    def note(self, key, note):
        report = qa.read_json(self.folder, "review.json")
        report["frames"][key] = note
        flow.save(self.folder / "review.json", report)

    def change(self, key, **fields):
        self.note(key, dict(qa.read_json(self.folder, "review.json")["frames"][key], **fields))
        return self.task()

    def approve(self, key, actor="user"):
        flow.review_slot(short.ROOT, self.folder, self.shots, self.state, key,
                         flow.current(self.folder, key), actor, "+")

    def approve_first(self):
        self.plan()
        self.assertEqual(self.draw("s01-start")["action"], "accept_image")
        self.approve("s01-start")

    # Different views

    def test_six_identical_views_stop(self):
        self.story()
        self.shots = [dict(self.shots[0], id=f"s{i:02}") for i in range(1, 7)]
        support.write_creative(self.folder, self.shots)
        task = self.task()
        self.assertEqual(task["action"], "write_board")
        self.assertIn("s01, s02, s03: same front + wide + locked", task["why"])

    def test_four_shots_need_three_combinations(self):
        shots = [dict(self.shots[0], id=f"s{i:02}", framing=framing)
                 for i, framing in enumerate(("wide", "close", "wide", "close"), 1)]
        with self.assertRaisesRegex(ValueError, "Need at least 3"):
            board.validate(shots, self.state)
        board.validate(shots[:3], self.state)
        shots[3]["angle"] = "low"
        board.validate(shots, self.state)

    def test_view_fields_are_required_and_known(self):
        for change, message in ((dict(framing=None), "add framing"), (dict(angle=None), "add angle"),
                                (dict(framing="macro"), "Expected framing"), (dict(angle="odd"), "Expected angle")):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                board.validate([dict(self.shots[0], **change)], self.state)

    def test_dropped_camera_move_must_be_declared(self):
        move = dict(kind="push", direction="inward", target="the cup", basis="Same image", coverage="visible-only",
                    why="Наїзд веде око до чашки.", ends_on="the cup filling the frame",
                    **{"from": "a wide view of the table"})
        moving = dict(self.shots[0], move=move)
        moving["camera"] = qa.camera(moving, True)
        still = moving["elements"]
        moving["elements"] = [dict(row, type="camera_move", direction="вперед до чашки", quote="Push in")
                              if row["group"] == "camera" else row for row in still]
        self.shots = [moving]
        self.plan()
        locked = dict(moving, move={"kind": "locked", "why": "Камера стоїть."}, camera="Locked.", elements=still)
        with self.assertRaisesRegex(ValueError, "SIMPLIFIED"):
            board.validate([locked], self.state)
        self.shots = [dict(locked, simplified=dict(removed="Push toward the cup", why="The cup leaves the frame"))]
        support.review_plan(short.ROOT, self.folder, self.shots, self.state)
        text = flow.status(self.task())
        self.assertIn("s01 спрощено · Push toward the cup · The cup leaves the frame", text)

    def test_missing_side_is_drawn_or_requested(self):
        def resolve(basis):
            item = dict(basis=basis, views={})
            flow.continuity.resolve_view("cup", item, dict(view="rear", surfaces=["rear"]), "s01", None)
        with self.assertRaisesRegex(ValueError, "Draw a designed master"):
            resolve("original")
        with self.assertRaisesRegex(flow.continuity.NeedReference, "Ask the author"):
            resolve("exact")
        self.plan()
        with patch.object(flow, "bindings", side_effect=flow.continuity.NeedReference("MISSING_VIEW cup")):
            task = self.task()
            self.assertEqual((task["action"], task["who"]), ("ask_reference", "user"))

    # Sketch before approval

    def test_sketch_is_bound_to_the_plan(self):
        flow.save(self.folder / "shots.json", self.shots)
        self.story()
        support.write_creative(self.folder, self.shots)
        task = self.task()
        self.assertEqual(task["action"], "make_sketch")
        sheet = task["sheets"][0]
        self.assertEqual((len(task["sheets"]), sheet["slot"], sheet["path"], sheet["shots"], sheet["request"]),
                         (1, "sheet-01", "sketches/sheet-01-v01.png", ["s01", "s02"], "prompts/sheet-01-v01.json"))
        self.assertIn("1. s01:", sheet["prompt"])
        with self.assertRaisesRegex(ValueError, "STALE_SKETCH"):
            self.decide("board")
        support.draw_sketch(self.folder, self.shots)
        flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)
        task = self.task()
        self.assertEqual((task["action"], task["who"]), ("accept_board", "user"))
        self.assertEqual(task["sketches"], ["sketches/sheet-01-v01.png"])
        text = flow.status(task)
        self.assertIn("Ескіз · sketches/sheet-01-v01.png", text)
        self.assertIn("загальний, спереду, нерухома", text)
        self.assertIn("Cup → On the right half of the table", text)
        self.decide("board")
        self.assertEqual(self.task()["action"], "generate_image")

        self.shots[1]["end"] = "The cup stops at the edge."
        support.write_creative(self.folder, self.shots)
        # The same shots: the approved sketch stays and only the board is approved again.
        task = self.task()
        self.assertEqual((task["action"], task["who"]), ("keep_sketch", "agent"))
        with self.assertRaisesRegex(ValueError, "another plan"):
            flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)
        flow.record_sketch(short.ROOT, self.folder, self.shots, self.state, "")
        self.assertEqual(self.task()["action"], "accept_board")
        with self.assertRaisesRegex(ValueError, "stale"):
            flow.verify_plan(short.ROOT, self.folder, self.shots, self.state)
        self.decide("board")
        # Another set of shots needs a new drawing.
        self.shots.append(dict(self.shots[1], id="s03", angle="high"))
        support.write_creative(self.folder, self.shots)
        self.assertEqual(self.task()["action"], "make_sketch")
        support.draw_sketch(self.folder, self.shots)
        flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)
        self.assertEqual(self.task()["action"], "accept_board")

    def test_older_episode_draws_a_new_sketch_after_a_plan_change(self):
        self.state["rules"] = 4
        self.plan()
        self.shots[1]["end"] = "The cup stops at the edge."
        support.write_creative(self.folder, self.shots)
        self.assertEqual(self.task()["action"], "make_sketch")
        with self.assertRaisesRegex(ValueError, "author's words"):
            flow.record_sketch(short.ROOT, self.folder, self.shots, self.state, " ")
        # Before the first approval an older episode has nothing to keep.
        self.state["board_sketch"] = {}
        with self.assertRaisesRegex(ValueError, "only an approved sheet"):
            flow.record_sketch(short.ROOT, self.folder, self.shots, self.state, "Keep it")

    def test_more_than_six_shots_need_more_sheets(self):
        shots = [dict(id=f"s{i:02}") for i in range(1, 9)]
        sheets = list(flow.sketch_sheets(self.folder, shots))
        self.assertEqual([len(s["shots"]) for s in sheets], [6, 2])

    def own(self, index=0):
        return flow.panel(self.folder, self.shots[index], self.state)

    def test_approved_panel_guides_its_own_frame(self):
        self.plan()
        packet = flow.prepare(short.ROOT, self.folder, self.shots, self.state, "s01-start")
        self.assertEqual(packet["attach"][-1], self.own())
        self.assertIn("only as a guide", packet["guide"]["say"])
        task = self.draw("s01-start")
        self.assertEqual(task["action"], "accept_image")
        self.assertEqual(task["show"], [self.own(), "media/s01-start-v01.png"])
        request = qa.read_json(self.folder, "prompts/s01-start-v01.json")
        flow.save(self.folder / "prompts/s01-start-v01.json", dict(request, attach=[]))
        task = self.task()
        self.assertEqual(task["action"], "reject_image")
        self.assertIn("drawn without " + self.own(), task["why"])
        # The request is composed from the plan, so a correction typed into one prompt is refused.
        self.assertEqual(request["prompt"], packet["prompt"])
        flow.save(self.folder / "prompts/s01-start-v01.json", dict(request, prompt="Short correction."))
        task = self.task()
        self.assertEqual(task["action"], "reject_image")
        self.assertIn("PROMPT_EDITED", task["why"])

    def test_frame_that_loses_or_traces_the_sketch_stops(self):
        self.plan()
        self.draw("s01-start")
        good = qa.read_json(self.folder, "review.json")["frames"]["s01-start"]["sketch"]
        for name in measure.SKETCH_QUESTIONS:
            bad = dict(good, **{name: dict(answer="no", seen="The glow is gone")})
            task = self.change("s01-start", sketch=bad)
            self.assertEqual(task["action"], "reject_image")
            self.assertIn("OFF_SKETCH " + name, task["why"])
        for bad in (None, dict(good, panel="old"), dict(good, follows=dict(answer="unsure", seen="Too dark"))):
            task = self.change("s01-start", sketch=bad)
            self.assertEqual(task["action"], "inspect_image")
            self.assertEqual(task["sketch"]["path"], self.own())

    def test_every_panel_is_marked_once(self):
        self.plan()
        path = self.folder / "sketches/panels.json"
        boxes = qa.read_json(self.folder, "sketches/panels.json")
        for change, message in ((dict(boxes, s02=boxes["s01"]), "overlaps s01"), (dict(s01=boxes["s01"]), "every shot. No panel for s02"),
                                (dict(boxes, s02=[70, 30, 10, 30]), "s02 is empty"),
                                (dict(boxes, s02=[40, 0, 400, 70]), "must lie inside")):
            flow.save(path, change)
            with self.assertRaisesRegex(ValueError, message):
                flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)
        path.unlink()
        with self.assertRaisesRegex(ValueError, "Mark every panel"):
            flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)

    def test_changed_panel_stops(self):
        self.plan()
        Image.new("RGB", (40, 70), "red").save(self.folder / self.own())
        with self.assertRaisesRegex(ValueError, "changed"):
            flow.prepare(short.ROOT, self.folder, self.shots, self.state, "s01-start")

    def test_author_can_keep_an_approved_sketch(self):
        self.plan()
        self.shots[1]["end"] = "The cup stops at the edge."
        support.write_creative(self.folder, self.shots)
        keep = lambda words: flow.record_sketch(short.ROOT, self.folder, self.shots, self.state, words)
        keep("This sketch is perfect")
        self.assertEqual(self.state["sketch"]["kept"], "This sketch is perfect")
        self.assertEqual(self.task()["action"], "accept_board")
        self.decide("board")
        self.assertEqual(self.task()["action"], "generate_image")
        # A newer sheet that was drawn and set aside never blocks keeping the approved one.
        approved = self.state["sketch"]["sheets"][0]["path"]
        support.draw_sketch(self.folder, self.shots)
        self.shots[1]["end"] = "The cup rests at the very edge."
        support.write_creative(self.folder, self.shots)
        keep("Keep the old sketch")
        self.assertEqual(self.state["sketch"]["sheets"][0]["path"], approved)
        self.decide("board")
        (self.folder / approved).unlink()
        self.shots[1]["end"] = "The cup rests."
        support.write_creative(self.folder, self.shots)
        with self.assertRaisesRegex(ValueError, "Nothing to keep"):
            keep("Keep the old sketch")

    def test_new_sketch_keeps_an_accepted_unchanged_scene(self):
        self.approve_first()
        first, second = self.own(), self.own(1)
        self.shots[1]["frame"] = "A red cup on a dark table."
        support.review_plan(short.ROOT, self.folder, self.shots, self.state)
        self.decide("board")
        self.assertEqual(self.own(), first)
        self.assertNotEqual(self.own(1), second)
        self.assertEqual(self.task()["slot"], "s02-start")
        self.shots[0]["frame"] = "A red cup on a dark table."
        support.review_plan(short.ROOT, self.folder, self.shots, self.state)
        self.decide("board")
        self.assertNotEqual(self.own(), first)
        self.assertEqual(self.task()["slot"], "s01-start")

    def test_episode_approved_before_panels_continues(self):
        self.plan()
        del self.state["panels"], self.state["sketch"]["panels"]
        self.state["board_sketch"]["sketch"] = dict(self.state["sketch"])
        self.assertEqual(self.draw("s01-start")["action"], "accept_image")
        self.assertIsNone(self.own())

    def test_other_sketches_never_enter_a_clean_frame(self):
        self.plan()
        shutil.copy(self.folder / "sketches/sheet-01-v01.png", self.folder / "media/layout.png")
        for name in ("sketches/sheet-01-v01.png", "media/layout.png", self.own(1)):
            task = self.draw("s01-start", extra=[name])
            self.assertEqual(task["action"], "reject_image")
            self.assertIn("SKETCH_INPUT", task["why"])

    # Room for the action

    def test_places_are_planned(self):
        shot = dict(self.shots[0], places=[])
        with self.assertRaisesRegex(ValueError, "where each moving item ends"):
            board.validate([shot], self.state)
        shot["map"] = dict(shot["map"], B="", D="Drops fall.")
        shot["risk"] = "low"
        shot["elements"] = [*shot["elements"][:2],
                            dict(name="Краплі", group="D", type="fluid", direction="вниз", quote="Drops fall",
                                 absent="Кожна крапля нова, на кадрі їх ще немає.")]
        support.retell(shot)
        with self.assertRaisesRegex(ValueError, "where each new item lands"):
            board.validate([shot], self.state)
        board.validate([dict(shot, no_places="Drops leave the frame")], self.state)

    def test_item_without_room_stops(self):
        self.plan()
        self.assertEqual(self.draw("s01-start")["action"], "accept_image")
        cases = ((dict(box=[0, 0, 300, 300], free=[400, 800, 200, 400]), {}, "needs 300x300"),
                 (dict(box=[0, 0, 100, 100], free=[400, 800, 200, 400]), dict(Face=[550, 900, 100, 100]), "covers Face"))
        for item, keep, message in cases:
            task = self.change("s01-start", space=dict(items=dict(Cup=item), keep=keep))
            self.assertEqual(task["action"], "reject_image")
            self.assertIn("NO_ROOM", task["why"])
            self.assertIn(message, task["why"])
            with self.assertRaisesRegex(ValueError, "NO_ROOM"):
                self.approve("s01-start")

    def test_missing_marks_return_to_inspection(self):
        self.plan()
        self.draw("s01-start")
        for space in (None, dict(items={}, keep={}), dict(items=dict(Cup=dict(box=[0, 0, 10, 10])), keep={}),
                      dict(items=dict(Cup=dict(box=[0, 0, 10, 10], free=[700, 0, 100, 100])), keep={})):
            task = self.change("s01-start", space=space)
            self.assertEqual(task["action"], "inspect_image")
            self.assertEqual(task["places"], self.shots[0]["places"])

    def test_two_items_cannot_share_one_place(self):
        shot = dict(places=[dict(item="Cup"), dict(item="Jug")], views={})
        row = dict(box=[0, 0, 50, 50], free=[100, 100, 60, 60])
        path = self.tmp / "frame.png"
        Image.new("RGB", (300, 300)).save(path)
        with self.assertRaisesRegex(ValueError, "covers Cup"):
            measure.check_space(path, shot, dict(space=dict(items=dict(Cup=row, Jug=row), keep={})), "s01-start")

    # Author approval

    def test_every_image_waits_for_the_author_beside_the_reference(self):
        self.assertEqual(self.state["mode"], "guided")
        self.approve_first()
        task = self.draw("s02-start")
        self.assertEqual((task["action"], task["who"]), ("accept_image", "user"))
        self.assertEqual(task["show"], ["media/s01-start-v01.png", self.own(1), "media/s02-start-v01.png"])
        self.assertIn("Показати поруч", flow.status(task))
        with self.assertRaisesRegex(ValueError, "user approval required"):
            self.approve("s02-start", actor="agent")
        sheet = flow.compare(short.ROOT, self.folder, self.shots, self.state, "s02-start")
        with Image.open(sheet) as image:
            self.assertEqual(image.size, (720*2 + round(40*1280/70) + 32, 1280))

    # Captions

    def setting(self, text, busy=(), **cue):
        preset = qa.read_json(self.folder, "style.json")["typography"]
        return captions.compose(dict(cue, text=text), self.folder, preset, self.state["config"]["safe_area"], busy)

    def test_theme_sets_font_and_frame(self):
        line = self.setting("Вал крутить магніт — народжується струм", accent="струм")
        self.assertEqual(line["lines"], ["Вал крутить магніт —", "народжується", "СТРУМ"])
        small, strong = line["look"]["rows"][0], line["look"]["rows"][-1]
        self.assertEqual((small["family"], strong["family"]), ("PT Serif", "PT Sans Narrow"))
        self.assertTrue(strong["strong"] and strong["size"] > 1.5 * small["size"])
        self.assertEqual(line["look"]["frame"]["fill"], "#EBDDBB")
        self.assertEqual(self.setting("Вал крутить магніт — народжується струм")["lines"],
                         ["Вал крутить магніт —", "народжується струм"])
        self.assertEqual(self.setting("Перший\nдругий рядок")["lines"], ["Перший", "другий рядок"])
        self.assertNotIn("frame", self.setting("Я там жив", look="quiet")["look"])
        for cue, message in ((dict(look="neon"), "Unknown caption look"), (dict(place="left"), "place is one of"),
                             (dict(accent="стру"), "whole words")):
            with self.assertRaisesRegex(ValueError, message):
                self.setting("Тут є струм", **cue)
        with self.assertRaisesRegex(ValueError, "does not fit"):
            self.setting("Електроенергетичний реактор розщеплюватиметься надзвичайно швидко щосекунди", look="title")

    def picture(self, version, color="blue", extra=()):
        """An image with its request and no review at all."""
        path = f"media/s01-start-v{version:02}.png"
        Image.new("RGB", (720, 1280), color).save(self.folder / path)
        shot = self.shots[0]
        support.save_request(self.folder, shot, "s01-start", self.state, self.cards(), path, extra)
        return path

    def test_author_judges_images_without_inspection(self):
        short.new(self.tmp / "episodes/fresh", "A to B")
        self.assertEqual(settings.episode(self.tmp / "episodes/fresh")["image_review"], "author")
        self.state.update(image_review="author", mode="autonomous")
        self.plan()
        path = self.picture(1)
        task = self.task()
        self.assertEqual((task["action"], task["who"]), ("accept_image", "user"))
        self.assertEqual(task["show"], [self.own(), path])
        with self.assertRaisesRegex(ValueError, "author judges"):
            self.approve("s01-start", "agent")
        self.approve("s01-start")
        self.assertEqual(self.task()["slot"], "s02-start")

    def test_rejected_image_is_drawn_fresh(self):
        self.plan()
        self.state["image_review"] = "author"
        self.picture(1)
        for version in (2, 3, 4):
            flow.review_slot(short.ROOT, self.folder, self.shots, self.state, "s01-start",
                             f"media/s01-start-v{version-1:02}.png", reason="Too bright")
            task = self.task()
            self.assertEqual((task["action"], task["who"]), ("generate_image", "agent"))
            self.assertIn("ask nothing", task["why"])
            # A request that redrew over an earlier version is never the starting point.
            self.assertEqual((task["redraw"]["reason"], task["redraw"]["request"]),
                             ("Too bright", "prompts/s01-start-v01.json"))
            self.assertIn("shots.json", task["redraw"]["plan"])
            self.picture(version, extra=["media/s01-start-v01.png"])
        with self.assertRaisesRegex(ValueError, "not over media/s01-start-v01.png"):
            flow.check_fresh(self.folder, "s01-start-v02")
        flow.check_fresh(self.folder, "s01-start-v01")
        self.assertEqual(flow.own_versions("s01-end-v01", ["media/s01-start-v01.png"]), [])
        self.assertEqual(flow.own_versions("masters-v02-fix", ["media/masters-v02-old.png"]), ["media/masters-v02-old.png"])

    def test_author_accepts_the_masters_sheet(self):
        self.plan()
        self.state["image_review"] = "author"
        Image.new("RGB", (720, 1280), "gray").save(self.folder / "media/masters-v01.png")
        view = dict(path="media/masters-v01.png", region="Whole sheet")
        flow.save(self.folder / "refs.json", dict(cup=dict(views=dict(front=view)), spare=dict(views=dict(front=view))))
        shots = [dict(self.shots[0], uses=["cup"])]
        with patch.object(flow, "bindings", side_effect=ValueError("UNREVIEWED_MASTER s01/cup/front")), \
                patch.object(flow, "plan_hashes", return_value={}), \
                patch.object(flow, "sketch_approved", return_value=True):
            task = flow.next_action(short.ROOT, self.folder, self.state, shots)
        self.assertEqual((task["action"], task["who"]), ("accept_masters", "user"))
        self.assertEqual(task["show"], ["media/masters-v01.png"])
        with self.assertRaisesRegex(ValueError, "user approval"):
            flow.accept(short.ROOT, self.folder, shots, dict(self.state, mode="autonomous"), "masters", "agent", "+")
        flow.accept(short.ROOT, self.folder, shots, self.state, "masters", "user", "ok")
        refs = qa.read_json(self.folder, "refs.json")
        self.assertEqual(refs["cup"]["views"]["front"]["verdict"], "pass")
        self.assertNotIn("verdict", refs["spare"]["views"]["front"])

    def test_limit_reserve_asks_and_the_author_may_lift_it(self):
        def reading(used, mins=300, reset=4000000000):
            return dict(rateLimits=dict(primary=dict(usedPercent=used, windowDurationMins=mins, resetsAt=reset)))
        def check(raw):
            return usage.track(self.folder, "check", None, raw)
        agent = dict(episode="x", action="generate_image", who="agent", slot=None, progress=dict(ready=0, total=1))
        self.assertEqual(check({}), "Limits unavailable")
        self.assertEqual(check(reading(79)), "OK")
        self.assertIs(flow.pause(agent, usage.exhausted(self.folder)), agent)
        self.assertIn("20%", check(reading(80)))
        low = usage.exhausted(self.folder)
        paused = flow.pause(agent, low)
        self.assertEqual((paused["action"], paused["who"], paused["resume"]), ("limit_reached", "user", "generate_image"))
        self.assertIn("Ліміт майже вичерпано: чекати чи продовжити", flow.status(paused))
        self.assertIn("Ваше «продовжуй» знімає зупинку", flow.status(paused))
        self.assertEqual(flow.pause(dict(agent, action="done"), low)["action"], "done")
        # Missing telemetry neither clears the stop nor lets a generation through.
        check({})
        with self.assertRaisesRegex(ValueError, "Generation stopped"):
            usage.track(self.folder, "before", "s01-start-v01", {})
        self.assertFalse((self.folder / "usage.json").exists())
        self.assertIsNone(usage.exhausted(self.folder, now=4000000001))
        # The reserve is the author's: their word to continue leaves only a warning until that limit resets.
        with self.assertRaisesRegex(ValueError, "exact words"):
            usage.waive(self.folder, " ")
        self.assertIn("lifted", usage.waive(self.folder, "продовжуй"))
        self.assertIsNone(usage.exhausted(self.folder))
        going = flow.pause(agent, usage.exhausted(self.folder), usage.note(self.folder))
        self.assertEqual((going["action"], going["who"]), ("generate_image", "agent"))
        self.assertIn("⚠️ Лишилося 20% ліміту на 5 год", flow.status(going))
        self.assertIn("Автор дозволив працювати далі", flow.status(going))
        self.assertTrue(check(reading(97)).startswith("OK. Лишилося 3%"))
        self.assertEqual(usage.track(self.folder, "before", "s01-start-v01", reading(97)), "Baseline stored")
        # After the reset the word no longer holds and the next low reading asks again.
        self.assertIsNone(usage.waived(self.folder, now=4000000001))
        (self.folder / usage.WAIVER).unlink()
        (self.folder / "limit.json").unlink()
        self.assertEqual(check(reading(95, mins=10080)), "OK")

    def test_hinted_place_stays_safe_and_clear(self):
        preset = qa.read_json(self.folder, "style.json")["typography"]
        x, y, w, h = captions.zone(preset, self.state["config"]["safe_area"])
        for place in captions.PLACES:
            box = self.setting("Пара розкручує турбіну", place=place)["look"]["box"]
            self.assertTrue(x <= box[0] and y <= box[1] and box[0]+box[2] <= x+w and box[1]+box[3] <= y+h, place)
        hinted = self.setting("Пара", place="bottom-left")["look"]["box"]
        self.assertEqual(self.setting("Пара", place="bottom-left", busy=[[900, 300, 50, 50]])["look"]["box"], hinted)
        moved = self.setting("Пара", place="bottom-left", busy=[hinted])["look"]["box"]
        self.assertEqual(captions.shared(moved, hinted), 0)

    def test_the_caption_takes_the_calm_part_of_the_picture(self):
        preset = qa.read_json(self.folder, "style.json")["typography"]
        width, height = preset["canvas"]
        area = self.state["config"]["safe_area"]
        x, y, w, h = captions.zone(preset, area)
        hinted = self.setting("Пара розкручує турбіну", place="bottom-left")["look"]["box"]

        def picture(name, subject):
            image = Image.new("RGB", (width // 2, height // 2), "#20242c")
            draw = ImageDraw.Draw(image)
            left, top, right, bottom = (round(v / 2) for v in subject)
            for step in range(left, right, 14):
                draw.rectangle([step, top, step + 6, bottom], fill="#e0662c")
            image.save(self.folder / name)
            return captions.measure_room(self.folder / name, preset)

        def placed(room):
            return captions.compose(dict(text="Пара розкручує турбіну", place="bottom-left"), self.folder, preset,
                                    area, (), room)["look"]["box"]

        # The subject lies under the hinted place: the caption moves to the calm part and stays in the safe area.
        low = picture("low.png", [0, hinted[1] - 200, width, hinted[1] + hinted[3] + 200])
        box = placed(low)
        self.assertGreater(captions.cover(hinted, low), 0.4)
        self.assertLess(captions.cover(box, low), captions.CLEAR)
        self.assertTrue(x <= box[0] and y <= box[1] and box[0]+box[2] <= x+w and box[1]+box[3] <= y+h)
        self.assertGreater(captions.cover(box, captions.marked(low, box, 5)), 0.5)
        # A calm hinted place is kept exactly.
        high = picture("high.png", [0, 0, width, y + 100])
        self.assertEqual(placed(high), hinted)
        # A clip is as busy as its busiest moment: six tiles of a contact sheet, the subject in one of them.
        sheet = Image.new("RGB", (width // 2 * 3, height // 2 * 2), "#20242c")
        with Image.open(self.folder / "low.png") as tile:
            sheet.paste(tile, (width // 2 * 2, height // 2))
        sheet.save(self.folder / "sheet.png")
        self.assertEqual(captions.measure_room(self.folder / "sheet.png", preset, tiles=(3, 2)), low)
        # The map is kept per generated file and measured again only for another file.
        kept = captions.remember_room(self.folder, "s01-start", "a" * 64, preset, "low.png")
        self.assertEqual((kept, captions.kept_room(self.folder, "s01-start", "a" * 64)), (low, low))
        self.assertIsNone(captions.kept_room(self.folder, "s01-start", "b" * 64))
        self.assertEqual(captions.shot_room(self.folder, [("s01-start", dict(sha256="a" * 64, path="high.png"))],
                                            preset), low)
        both = captions.shot_room(self.folder, [("s01-start", dict(sha256="a" * 64, path="low.png")),
                                                ("s01-end", dict(sha256="c" * 64, path="high.png"))], preset)
        self.assertGreater(captions.cover([x, y, w, 100], both), 0.4)
        self.assertGreater(captions.cover(hinted, both), 0.4)

    def test_every_generated_image_keeps_its_caption_room(self):
        self.plan()
        self.assertEqual(self.draw("s01-start")["action"], "accept_image")
        self.assertFalse((self.folder / captions.ROOM).exists())
        flow.compare(short.ROOT, self.folder, self.shots, self.state, "s01-start")
        rooms = qa.read_json(self.folder, captions.ROOM)
        self.assertEqual(rooms["s01-start"]["sha256"], flow.file_hash(self.folder, flow.current(self.folder, "s01-start")))
        (self.folder / captions.ROOM).unlink()
        self.approve("s01-start")
        self.assertEqual(list(qa.read_json(self.folder, captions.ROOM)), ["s01-start"])

    def test_reviewed_subjects_push_the_caption_away(self):
        self.approve_first()
        preset = qa.read_json(self.folder, "style.json")["typography"]
        boxes = captions.busy_boxes(self.folder, "s01-start", preset)
        self.assertIn([60, 60, 150, 150], boxes)
        self.assertEqual(captions.busy_boxes(self.folder, "s02-start", preset), [])

    def test_unreadable_or_incomplete_looks_stop(self):
        preset = qa.read_json(self.folder, "style.json")["typography"]
        line = preset["looks"]["line"]
        for change, message in ((dict(color="#EEE6D0"), "contrast"), (dict(font="Other.ttf"), "add its font"),
                                (dict(size_px=20), "at least 40"), (dict(place="up"), "place is one of")):
            with self.assertRaisesRegex(ValueError, message):
                captions.check_looks(dict(preset, looks=dict(line=dict(line, **change))))
        with self.assertRaisesRegex(ValueError, "default look"):
            captions.check_looks(dict(preset, looks=dict(title=line)))

    def test_old_episode_keeps_the_single_panel(self):
        style = qa.read_json(self.folder, "style.json")
        del style["typography"]["looks"], style["typography"]["fonts"]
        flow.save(self.folder / "style.json", style)
        flow.save(self.folder / "typography/preset.json", style["typography"])
        config = self.state["config"]
        face = board.caption_font(self.folder, config)
        self.assertEqual(board.set_caption(dict(text="Титр"), self.folder, config, face), dict(lines=["Титр"]))
        with self.assertRaisesRegex(ValueError, "needs looks"):
            board.set_caption(dict(text="Титр", look="title"), self.folder, config, face)

    # Look

    def reference(self, count=1):
        pictures = []
        for number, color in enumerate(("navy", "teal", "olive")[:count]):
            pictures.append(self.tmp / f"look-{number}.PNG")
            Image.new("RGB", (400, 300), color).save(pictures[-1])
        self.folder = self.tmp / "episodes/look"
        short.new(self.folder, "A to B", reference=pictures if count > 1 else pictures[0],
                  overrides={"duration": {"block": [1, 60]}}, image_review="agent")
        self.state = settings.episode(self.folder)

    def describe(self, **fields):
        style = qa.read_json(self.folder, "style.json")
        style.update(dict(image="Flat navy paper cut-outs.", day="Soft noon sun.", night="One lamp.",
                          video="Paper pieces slide."), **fields)
        flow.save(self.folder / "style.json", style)

    def test_older_reference_stays_the_anchor_of_every_frame(self):
        self.reference()
        support.set_rules(self.folder, 4)
        self.state = settings.episode(self.folder)
        style = qa.read_json(self.folder, "style.json")
        self.assertEqual((style["anchor"], style["image"]), ("media/anchor.png", ""))
        self.story()
        self.assertEqual(self.task()["action"], "write_style")
        self.describe(image="Navy shapes. Three line weights: the heaviest for the outer silhouette.")
        task = self.task()
        self.assertEqual(task["action"], "write_style")
        self.assertIn("from ink", task["why"])
        self.describe(anchor=None)
        self.assertIn("style anchor", self.task()["why"])
        self.describe(anchor="media/anchor.png")
        self.plan()
        packet = flow.prepare(short.ROOT, self.folder, self.shots, self.state, "s01-start")
        self.assertEqual(packet["attach"], ["media/anchor.png", self.own()])
        self.assertEqual(packet["request"], "prompts/s01-start-v01.json")
        self.draw("s01-start")
        flow.save(self.folder / packet["request"], dict(prompt="No anchor", attach=[]))
        task = self.task()
        self.assertEqual(task["action"], "reject_image")
        self.assertIn("drawn without media/anchor.png", task["why"])

    def test_references_are_read_once_and_never_reach_a_frame(self):
        self.reference(3)
        support.set_rules(self.folder, 5)
        self.state = settings.episode(self.folder)
        files = ["media/anchor.png", "media/reference-02.png", "media/reference-03.png"]
        self.assertEqual([row["path"] for row in self.state["references"]], files)
        self.story()
        self.describe()
        # Every reference is opened and described, then the look is summed up for the author.
        for number, name in enumerate(files):
            task = self.task()
            self.assertEqual(task["action"], "write_style")
            self.assertIn(f"Open {name}", task["why"])
            self.describe(taken={path: "Flat shapes with a paper grain." for path in files[:number + 1]})
        self.assertIn("spirit", self.task()["why"])
        self.describe(spirit="Calm and hand-made. Never glossy.")
        self.assertIn("look_uk", self.task()["why"])
        self.describe(look_uk="Пласкі паперові форми, спокійно й рукотворно.")
        flow.save(self.folder / "shots.json", self.shots)
        support.write_creative(self.folder, self.shots)
        # The storyboard sketch is the only request that sees the author's pictures.
        task = self.task()
        self.assertEqual((task["action"], task["attach"]), ("make_sketch", files))
        support.draw_sketch(self.folder, self.shots)
        flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)
        task = self.task()
        self.assertEqual(task["action"], "accept_board")
        self.assertIn("Стиль · Пласкі паперові форми, спокійно й рукотворно.", flow.status(task))
        self.decide("board")
        packet = flow.prepare(short.ROOT, self.folder, self.shots, self.state, "s01-start")
        self.assertEqual(packet["attach"], [self.own()])
        self.assertIn("LOOK: Flat navy paper cut-outs. Soft noon sun. Calm and hand-made. Never glossy.",
                      packet["prompt"])
        task = self.draw("s01-start", extra=["media/reference-02.png"])
        self.assertEqual(task["action"], "reject_image")
        self.assertIn("RAW_REFERENCE media/reference-02.png", task["why"])
        task = self.draw("s01-start", version=2)
        self.assertEqual((task["action"], task["attached"]), ("accept_image", [self.own()]))
        self.assertIn("Прикладено до запиту · " + self.own(), flow.status(task))
        # A look changed later reopens the frame.
        self.describe(spirit="Loud and glossy.")
        with self.assertRaisesRegex(ValueError, "stale|STALE|changed|Missing"):
            self.approve("s01-start")

    def test_references_lead_the_look_and_the_author_approves_it_before_any_sketch(self):
        self.reference(2)
        files = ["media/anchor.png", "media/reference-02.png"]
        self.story()
        self.describe()
        # A loose note loses whether the picture is a photograph or a drawing, so each one is described in full.
        self.describe(taken={files[0]: "Flat shapes with a paper grain."})
        task = self.task()
        self.assertEqual(task["action"], "write_style")
        self.assertIn("Open media/anchor.png and describe it in style.json taken as an object", task["why"])
        notes = {files[0]: dict(kind="drawing", takes="Flat red and cream color fields with fine black contours.",
                                uk="Пласкі червоні й кремові плями з тонким чорним контуром."),
                 files[1]: dict(kind="photo", takes="Deep blue empty sky and one red subject, film grain.",
                                uk="Глибоке синє небо, один червоний об’єкт, зерно плівки.")}
        self.describe(taken=notes)
        self.assertIn("at least three visible traits that every reference shows", self.task()["why"])
        shared = ["Large flat fields of one saturated color", "Wide empty space around one subject",
                  "Two or three colors in a picture"]
        self.describe(shared=shared, spirit="Calm and graphic. Never busy or glossy.",
                      look_uk="Плакатна графіка: великі пласкі плями кольору, багато порожнього простору.")
        # The author reads the analysis and says yes before anything is drawn.
        task = self.task()
        self.assertEqual((task["action"], task["who"]), ("accept_look", "user"))
        text = flow.status(task)
        self.assertIn("- media/anchor.png · малюнок · Пласкі червоні й кремові плями з тонким чорним контуром.", text)
        self.assertIn("- media/reference-02.png · фото · Глибоке синє небо, один червоний об’єкт, зерно плівки.", text)
        self.assertIn("Разом · Плакатна графіка: великі пласкі плями кольору, багато порожнього простору.", text)
        # The first reference is a drawing and the second a photograph: the first one sets what is drawn.
        self.assertIn("Малюємо як · малюнок", text)
        flow.save(self.folder / "shots.json", self.shots)
        support.write_creative(self.folder, self.shots)
        support.draw_sketch(self.folder, self.shots)
        with self.assertRaisesRegex(ValueError, "approves the look before any sketch"):
            flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)
        with self.assertRaisesRegex(ValueError, "user approval required"):
            flow.accept(short.ROOT, self.folder, self.shots, self.state, "look", "agent", "Looks right")
        self.decide("look")
        # The sketch request is composed by the code: the references lead and the brief only fills the panels.
        task = self.task()
        self.assertEqual((task["action"], task["attach"]), ("make_sketch", files))
        sheet = task["sheets"][0]
        self.assertIn("LOOK: Every panel is a drawing, like the attached references.", sheet["prompt"])
        self.assertIn("The attached reference images are the only source of the look.", sheet["prompt"])
        self.assertIn("All of them share: Large flat fields of one saturated color; Wide empty space around one "
                      "subject; Two or three colors in a picture.", sheet["prompt"])
        self.assertIn("No picture is more detailed or more realistic than the references.", sheet["prompt"])
        self.assertEqual(sheet["request"], "prompts/sheet-01-v02.json")
        # The sheet drawn above is v01, and its own request is the one that is checked.
        request = self.folder / "prompts/sheet-01-v01.json"
        record = lambda: flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)
        flow.save(request, dict(prompt=sheet["prompt"], attach=files[:1]))
        with self.assertRaisesRegex(ValueError, "NO_REFERENCE drawn without media/reference-02.png"):
            record()
        flow.save(request, dict(prompt=sheet["prompt"] + " Make it realistic.", attach=files))
        with self.assertRaisesRegex(ValueError, "PROMPT_EDITED"):
            record()
        request.unlink()
        with self.assertRaisesRegex(ValueError, "Save the request sent for sketches/sheet-01-v01.png"):
            record()
        flow.save(request, dict(prompt=sheet["prompt"], attach=files))
        record()
        self.assertEqual(self.task()["action"], "accept_board")
        self.decide("board")
        packet = flow.prepare(short.ROOT, self.folder, self.shots, self.state, "s01-start")
        self.assertEqual(packet["attach"], [self.own()])
        self.assertIn("LOOK: A drawing. The line, the shapes and the flat color of the references. Nothing "
                      "photographic. Every picture of this video shares: Large flat fields of one saturated color; ",
                      packet["prompt"])
        # A remark about the look changes the description, the author approves it again and the sheet is redrawn.
        # Photographs give a photograph: the request never asks for simple shapes then.
        self.describe(medium="painting")
        self.assertIn("medium is the kind of at least one reference: drawing, photo", self.task()["why"])
        self.describe(medium="photo")
        task = self.task()
        self.assertEqual(task["action"], "accept_look")
        self.assertIn("Малюємо як · фото", flow.status(task))
        self.decide("look")
        task = self.task()
        self.assertEqual(task["action"], "make_sketch")
        self.assertIn("the look changed", task["why"])
        prompt = task["sheets"][0]["prompt"]
        self.assertIn("LOOK: Every panel is a photograph, like the attached references. Real materials,", prompt)
        self.assertIn("A sketch only in finish: quick, yet with the full realism of the references.", prompt)
        self.assertNotIn("simple shapes", prompt)
        with self.assertRaisesRegex(ValueError, "Nothing to keep"):
            flow.record_sketch(short.ROOT, self.folder, self.shots, self.state, "")

    def test_bad_reference_creates_nothing(self):
        bad = self.tmp / "bad.png"
        bad.write_text("not an image")
        target = self.tmp / "episodes/bad"
        for path, video in ((bad, None), (self.tmp / "missing.png", None), (bad, "ink")):
            with self.assertRaises(ValueError):
                short.new(target, "A", reference=path, video_style=video)
            self.assertFalse(target.exists())

    def test_frame_of_another_shot_stops(self):
        self.approve_first()
        shutil.copy(self.folder / "media/s01-start-v01.png", self.folder / "media/renamed.png")
        for version, name in enumerate(("media/s01-start-v01.png", "media/renamed.png"), 1):
            task = self.draw("s02-start", "navy", version, extra=[name])
            self.assertEqual(task["action"], "reject_image")
            self.assertIn("FOREIGN_FRAME", task["why"])
            with self.assertRaisesRegex(ValueError, "FOREIGN_FRAME"):
                self.approve("s02-start")

    def test_frame_cannot_hide_among_references(self):
        self.approve_first()
        self.shots[1].update(uses=["pose"], views={})
        flow.save(self.folder / "refs.json", {"pose": dict(role="pose", description="Cup pose", path="media/s01-start-v01.png")})
        with self.assertRaisesRegex(ValueError, "FOREIGN_FRAME"):
            self.cards()

    def test_allowed_frame_inputs(self):
        self.approve_first()
        first = "media/s01-start-v01.png"
        shot = self.shots[1]
        flow.check_inputs(self.folder, self.shots[0], "s01-end", [first])
        flow.check_inputs(self.folder, dict(shot, start="continue"), "s02-start", [first])
        with self.assertRaisesRegex(ValueError, "FOREIGN_FRAME"):
            flow.check_inputs(self.folder, dict(shot, start="continue"), "s02-end", [first])
        self.draw("s02-start")
        flow.save(self.folder / "prompts/s02-start-v01.json", dict(copy=first))
        self.assertEqual(self.task()["action"], "accept_image")
        Image.new("RGB", (720, 1280), "red").save(self.folder / "media/s02-start-v01.png")
        with self.assertRaisesRegex(ValueError, "exact bytes"):
            version = dict(path="media/s02-start-v01.png")
            flow.check_request(self.folder, shot, "s02-start", self.state, self.cards(), version)

    def test_color_drift_stops(self):
        self.approve_first()
        self.assertEqual(self.state["standards"]["day"]["path"], "media/s01-start-v01.png")
        task = self.draw("s02-start", (0, 0, 190))
        self.assertEqual(task["action"], "reject_image")
        self.assertIn("COLOR_DRIFT Delta E above 8", task["why"])
        with self.assertRaisesRegex(ValueError, "COLOR_DRIFT"):
            self.approve("s02-start")
        self.assertEqual(self.draw("s02-start", (0, 0, 250), 2)["action"], "accept_image")

    def test_color_needs_three_to_five_materials(self):
        self.approve_first()
        self.draw("s02-start", (0, 0, 250))
        marks = qa.read_json(self.folder, "review.json")["frames"]["s02-start"]["materials"]
        row = marks["field"]
        for value in (dict(list(marks.items())[:2]), {f"part {i}": row for i in range(6)}):
            task = self.change("s02-start", materials=value)
            self.assertEqual(task["action"], "inspect_image")
            self.assertEqual(task["standard"], self.state["standards"]["day"])

    def test_standard_follows_rejection_and_light(self):
        self.approve_first()
        self.draw("s02-start", (0, 0, 250))
        self.approve("s02-start")
        flow.review_slot(short.ROOT, self.folder, self.shots, self.state, "s01-start",
                         "media/s01-start-v01.png", reason="Author wants a warmer table")
        self.assertEqual(self.state["standards"]["day"]["path"], "media/s02-start-v01.png")
        self.assertIsNone(flow.standard(self.folder, self.state, dict(light="night")))

    def test_delta_matches_known_lab_values(self):
        for rgb, expected in (((255, 255, 255), (100, 0, 0)), ((255, 0, 0), (53.24, 80.09, 67.20)),
                              ((0, 0, 255), (32.30, 79.19, -107.86))):
            for got, want in zip(measure.lab(rgb), expected):
                self.assertAlmostEqual(got, want, delta=0.05)
        self.assertEqual(measure.delta((9, 9, 9), (9, 9, 9)), 0)

    # Plan review

    def test_review_older_than_the_plan_stops(self):
        self.plan()
        self.assertEqual(self.task()["action"], "generate_image")
        self.shots[0]["end"] = "The cup falls."
        task = self.task()
        self.assertEqual(task["action"], "write_board")
        self.assertIn("STALE_REVIEW", task["why"])
        with self.assertRaisesRegex(ValueError, "STALE_REVIEW"):
            self.decide("board")
        self.shots[0].update(end="The disc remains visible.", video_prompt="prompts/s01-video-v01.txt")
        self.assertEqual(self.task()["action"], "generate_image")

    def test_review_must_match_the_plan(self):
        self.story()
        seen = '"A to B" in s01'
        def answer(text=seen, **fields):
            return dict(answer="yes", seen=text, cites={"s01": fields} if fields else {})
        cases = (("opening", answer(), "cite plan fields"),
                 ("opening", answer(angle="low"), "s01.angle is 'front' in the plan"),
                 ("motion", answer(move="orbit"), "s01.move is 'locked' in the plan"),
                 ("motion", answer(angle="front"), "motion: cite move"),
                 ("variety", answer(move="locked"), "variety: cite angle"),
                 ("opening", answer(lens="long"), "has no field lens"),
                 ("opening", answer("A camera orbit reveals the cup", angle="front"), "names move orbit"),
                 ("opening", answer("A low-angle shot of the cup", angle="front"), "names angle low"))
        for name, row, message in cases:
            with self.subTest(message=message):
                support.write_creative(self.folder, self.shots, **{name: row})
                with self.assertRaisesRegex(ValueError, message):
                    flow.plan_hashes(self.folder, self.shots, self.state)
        support.write_creative(self.folder, self.shots, opening=answer(frame="blue disc", **{"map.B": "slides"}))
        flow.plan_hashes(self.folder, self.shots, self.state)

    # Earlier episodes

    def test_earlier_episode_keeps_its_gates(self):
        del self.state["rules"]
        for shot in self.shots:
            del shot["angle"], shot["framing"], shot["places"]
        self.story()
        support.review_plan(short.ROOT, self.folder, self.shots, self.state)
        self.assertEqual(self.task()["action"], "accept_board")
        self.decide("board")
        self.assertEqual(self.task()["action"], "generate_image")
        self.assertNotIn("sketch", self.state)

    def test_cli_creates_and_reports(self):
        picture = self.tmp / "ref.webp"
        Image.new("RGB", (400, 300), "navy").save(picture)
        def run(*args):
            with patch("sys.argv", ["short.py", *args]), contextlib.redirect_stdout(io.StringIO()) as out:
                short.main()
            return out.getvalue()
        with patch.object(short, "ROOT", self.tmp):
            for name in ("styles", "workflow", "models"):
                shutil.copytree(Path(short.__file__).parent / name, self.tmp / name)
            shutil.copy(Path(short.__file__).parent / "config.json", self.tmp)
            run("new", "made", "A to B", "--reference", str(picture))
            self.assertTrue((self.tmp / "episodes/made/media/anchor.webp").is_file())
            self.assertIn("Заповнити факти", run("status", "made"))
            with self.assertRaises(ValueError):
                run("sketch", "made")


if __name__ == "__main__":
    unittest.main()
