"""A camera move proves what it brings into view, and the clip prompt carries the timed action."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import board
import pipeline as flow
import quality as qa
import settings
import short
from tests import support


class Motion(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "episodes/unit"
        short.new(self.folder, "A to B", overrides={"duration": {"block": [1, 60]}})
        self.state = settings.episode(self.folder)
        self.style = short.load(self.folder / "style.json")
        shot = short.load(short.ROOT / "tests/fixtures/clip.json")
        shot.update(captions=[], frame="A two-storey house seen from the front in a garden.")
        shot.pop("risk")
        self.shot = shot
        self.house = dict(complexity="complex", change="viewpoint", exact=True, name="Будинок", sides="фасад, бік, тил",
                          why="Вікна й дах різні з кожного боку.",
                          route=[dict(view=name, surfaces=[name]) for name in ("front", "side", "rear")])

    def moving(self, kind, coverage, direction="left around the house", target="the rear facade",
               heading="навколо, вліво", type="camera_move", **extra):
        """A shot whose camera line is exactly what the code computes for this move."""
        shot = deepcopy(self.shot)
        plan = {k: extra.pop(k) for k in ("uses", "views", "end_image", "transient_plan") if k in extra}
        shot.update(plan)
        move = dict(dict(kind=kind, coverage=coverage, direction=direction, target=target,
                         basis="Fixture", ends_on="the rear facade filling the frame", why="Так видно весь будинок.",
                         **{"from": "a front view of the house"}), **extra)
        # A value of None removes the field.
        shot["move"] = {k: v for k, v in move.items() if v is not None}
        shot["camera"] = qa.camera(shot, True)
        shot["elements"][-1] = dict(name="Камера", group="camera", type=type, direction=heading,
                                    quote=f"{qa.MOVES[kind]} {direction}", safeguard="Будинок лишається тим самим")
        if type == "reveal":
            shot.update(fallback="Нерухомий фасад", keep=["The house keeps its windows and roof"])
        return shot

    def refuse(self, message, *args, **extra):
        with self.subTest(message=message, args=args), self.assertRaisesRegex(ValueError, message):
            board.validate([self.moving(*args, **extra)], self.state)

    def covered(self, **extra):
        return dict(dict(uses=["house"], views=dict(house=self.house), around="house", type="reveal"), **extra)

    def test_a_move_around_an_unseen_side_stops(self):
        # Declaring the coverage is not enough: the subject must be named and its masters must cover the route.
        for kind in ("orbit", "reverse", "rise", "track"):
            self.refuse("UNSEEN_VIEW name in move.around", kind, "multi-view", type="reveal", arc_deg=30)
            self.refuse("UNSEEN_VIEW a " + kind, kind, "visible-only")
        self.refuse("UNSEEN_VIEW name in move.around", "orbit", "multi-view", arc_deg=30,
                    **self.covered(around="garden"))
        short_route = dict(self.house, route=self.house["route"][:2])
        self.refuse("at least three master views", "orbit", "multi-view", arc_deg=30,
                    **self.covered(views=dict(house=short_route)))
        fixed = dict(self.house, change="none")
        self.refuse("change viewpoint", "orbit", "multi-view", arc_deg=30, **self.covered(views=dict(house=fixed)))

    def test_covered_orbit_passes_and_wide_arc_needs_the_far_view(self):
        board.validate([self.moving("orbit", "multi-view", arc_deg=30, **self.covered())], self.state)
        self.refuse("move.arc_deg", "orbit", "multi-view", **self.covered())
        self.refuse("above 90 degrees needs end_image", "orbit", "multi-view", arc_deg=180, **self.covered())
        wide = self.moving("orbit", "multi-view", arc_deg=180, end_image=True,
                           transient_plan="Particles stop before the last frame.", **self.covered())
        board.validate([wide], self.state)
        self.refuse("reverse angle needs end_image", "reverse", "multi-view", **self.covered())

    def test_pull_and_pan_show_what_enters_the_frame(self):
        right = dict(direction="rightward past the house", target="the neighbouring yard", heading="вправо")
        back = dict(direction="back from the house", target="a wide view of the street", heading="назад")
        self.refuse("UNSEEN_VIEW a pull needs coverage end-frame", "pull", "visible-only", **back)
        self.refuse("end-frame needs end_image true", "pull", "end-frame", **back)
        ending = dict(end_image=True, transient_plan="Particles stop before the last frame.")
        board.validate([self.moving("pull", "end-frame", **back, **ending)], self.state)
        self.refuse("UNSEEN_VIEW a pan needs coverage", "pan", "visible-only", **right)
        self.refuse("move.enters, in Ukrainian", "pan", "background", **right)
        self.refuse("move.enters, in Ukrainian", "pan", "background", enters="More of the same hedge", **right)
        board.validate([self.moving("pan", "background", enters="ще той самий живопліт", **right)], self.state)
        board.validate([self.moving("pan", "end-frame", **right, **ending)], self.state)
        board.validate([self.moving("push", "visible-only", direction="straight", target="the front door",
                                    heading="вперед")], self.state)

    def test_camera_line_describes_the_whole_route(self):
        shot = self.moving("orbit", "multi-view", arc_deg=30, height="at eye level", passes="the garden gate",
                           **self.covered())
        self.assertEqual(shot["camera"], "Opens on a front view of the house. Orbit left around the house to the rear "
                         "facade, an arc of 30 degrees with the subject centered, at eye level, passing the garden gate. "
                         "Ends on the rear facade filling the frame.")
        with self.assertRaisesRegex(ValueError, "Set camera to: Opens on"):
            board.validate([dict(shot, camera="Orbit left around the house to the rear facade.")], self.state)
        self.refuse("move.from and the final framing in move.ends_on", "push", "visible-only", ends_on=None)
        self.refuse("move.height needs English", "push", "visible-only", height="на рівні очей")

    def test_beats_cover_the_clip(self):
        def refuse(message, **change):
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                board.validate([dict(self.shot, **change)], self.state)
        board.validate([self.shot], self.state)
        first, second, third = self.shot["beats"]
        refuse("at least two timed steps", beats=None)
        refuse("at least two timed steps", beats=[first])
        refuse("from and to in seconds", beats=[first, dict(text="Particles keep crossing"), third])
        refuse("without gaps", beats=[first, dict(second, **{"from": 2}), third])
        refuse("without gaps", beats=[dict(first, **{"from": 0.5}), second, third])
        refuse("must end at 6 s", beats=[first, second, dict(third, to=5)])
        refuse("English text", beats=[first, dict(second, text="Частинки летять далі"), third])
        refuse("list of English sentences", keep=["Диск лишається синім"])
        refuse("still seconds at the end", hold=6)
        board.validate([dict(self.shot, keep=["The disc stays blue"], hold=1)], self.state)

    def test_prompt_carries_timing_invariants_and_hold(self):
        shot = dict(self.shot, keep=["The disc stays blue"], hold=1, sound="Soft hiss.")
        video = short.build(shot, self.style, self.state, True).split("\nVIDEO\n")[1].splitlines()
        self.assertEqual(video[1:], [
            "CAMERA: Locked. The framing and focal length stay fixed for the whole shot.",
            "NEW: Fresh fine particles enter at the top and exit at the bottom.",
            "TIMING: 0 to 1 s: The first particles enter at the top. "
            "1 to 4 s: Particles keep crossing the field and exit at the bottom. "
            "4 to 6 s: The stream of particles thickens across the whole field.",
            "KEEP: The disc stays blue. Everything not named here stays in place and keeps its shape.",
            "END: The disc remains visible. The camera and everything that moved then hold still for the last 1 s.",
            "SOUND: Soft hiss, ambient only."])
        moving = self.moving("push", "visible-only", direction="straight", target="the front door", heading="вперед")
        video = short.build(moving, self.style, self.state, True)
        self.assertIn("CAMERA: Opens on a front view of the house. Push in straight to the front door.", video)
        self.assertTrue(video.endswith("Preserve physical continuity as the framing changes."))

    def test_older_episode_keeps_its_gates_and_short_prompt(self):
        support.without_tables(self.folder)
        state = settings.episode(self.folder)
        state["rules"] = 3
        shot = dict(self.shot, risk="low")
        del shot["beats"]
        board.validate([shot], state)
        video = short.build(shot, self.style, state, True).split("\nVIDEO\n")[1].splitlines()
        self.assertEqual(video[1:], ["CAMERA: Locked.",
                                     "NEW: Fresh fine particles enter at the top and exit at the bottom.",
                                     "END: The disc remains visible.",
                                     "Preserve physical continuity as the framing changes."])
        self.assertEqual(qa.camera(dict(shot, move=dict(kind="orbit", direction="left", target="the rear",
                                                       basis="Model renders", coverage="multi-view"))),
                         "Orbit left to the rear.")

    def test_author_sees_what_stands_behind_each_move(self):
        for name in ("facts.md", "concepts.md"):
            (self.folder / name).write_text("A to B.")
        flow.accept(short.ROOT, self.folder, [self.shot], self.state, "story", "user", "+")
        orbit = self.moving("orbit", "multi-view", arc_deg=30, **self.covered())
        pan = dict(self.moving("pan", "background", enters="ще той самий живопліт", direction="rightward",
                               target="the neighbouring yard", heading="вправо"), id="s02", framing="close")
        shots = [orbit, pan]
        support.review_plan(short.ROOT, self.folder, shots, self.state)
        task = flow.next_action(short.ROOT, self.folder, self.state, shots)
        self.assertEqual(task["action"], "accept_board")
        text = flow.status(task)
        self.assertIn("Камера s01 · обліт на 30° · Так видно весь будинок. · "
                      "еталонні види «Будинок»: front, side, rear", text)
        self.assertIn("Камера s02 · панорама · Так видно весь будинок. · "
                      "⚠️ за краєм кадру Flow домалює сам: ще той самий живопліт", text)
        self.assertIn("- Будинок · s01 · сторони: фасад, бік, тил · Вікна й дах різні з кожного боку.", text)
        self.assertEqual(flow.clip_checklist(orbit), [
            "- Перевір у кліпі — Камера: Будинок лишається тим самим", "- Запасний варіант — Нерухомий фасад"])

    def test_new_prompt_fields_reopen_the_clip(self):
        cards = {}
        self.state["approvals"] = {"s01-start": dict(sha256="a")}
        before = flow.media_hash(self.folder, self.shot, self.state, cards, "s01-clip")
        changed = dict(self.shot, hold=1)
        self.assertNotEqual(before, flow.media_hash(self.folder, changed, self.state, cards, "s01-clip"))
        older = dict(self.state, rules=3)
        self.assertEqual(flow.media_hash(self.folder, self.shot, older, cards, "s01-clip"),
                         flow.media_hash(self.folder, changed, older, cards, "s01-clip"))


if __name__ == "__main__":
    unittest.main()
