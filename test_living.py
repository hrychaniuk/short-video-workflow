"""Every shot carries an event, the camera has a reason, and a correction reopens only what it touches."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from PIL import Image

import board
import elements
import pipeline as flow
import quality as qa
import settings
import short
from tests import support


class Living(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "episodes/unit"
        short.new(self.folder, "A to B", overrides={"duration": {"block": [1, 60]}})
        self.state = settings.episode(self.folder)
        shot = short.load(short.ROOT / "tests/fixtures/clip.json")
        shot.update(captions=[], frame="A steel tank with one pipe on a grey floor.", checks={"One tank?": "critical"})
        shot["map"] = dict(A="Floor and wall.", B="", C="The tank fills with water up to the rim.",
                           D="Steam rises from the open top.")
        self.water = dict(name="Вода в баку", group="C", type="fluid", direction="вгору", quote="fills with water up")
        self.steam = dict(name="Пара", group="D", type="smoke", direction="вгору", quote="rises from the open top",
                          absent="Пара з’являється, лише коли вода доходить до краю.")
        shot["elements"] = [dict(name="Підлога", group="A", type="static"), self.water, self.steam,
                            dict(name="Камера", group="camera", type="static")]
        shot["beats"] = [{"from": 0, "to": 2, "text": "Water enters the tank from the pipe"},
                         {"from": 2, "to": 4, "text": "The water level climbs past the middle of the tank"},
                         {"from": 4, "to": 6, "text": "Water reaches the rim and steam rises from the top"}]
        shot["events"] = [dict(item="Вода в баку", was="бак порожній", becomes="бак повний до краю")]
        shot["end"] = "The tank stands full to the rim under a thin veil of steam."
        shot["no_places"] = "Water and steam stay inside the tank area."
        self.shot = shot

    def refuse(self, message, **change):
        with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
            board.validate([dict(deepcopy(self.shot), **change)], self.state)

    def orbit(self, arc, coverage, **extra):
        shot = deepcopy(self.shot)
        shot["move"] = dict(kind="orbit", direction="left around the tank", target="its left side", basis="Start image",
                            coverage=coverage, arc_deg=arc, ends_on="the tank slightly turned",
                            why="Легкий обліт показує об’єм бака.", **{"from": "a front view of the tank"})
        shot.update(extra, risk="medium")
        shot["camera"] = qa.camera(shot, True, True)
        shot["elements"][-1] = dict(name="Камера", group="camera", type="camera_move", direction="навколо, вліво",
                                    quote="Orbit left around the tank")
        return shot

    # Something happens

    def test_a_flow_alone_cannot_carry_a_shot(self):
        board.validate([self.shot], self.state)
        self.refuse("NO_EVENT: nothing in this shot changes its state", events=[])
        self.refuse("item is the Ukrainian name of a moving element",
                    events=[dict(item="Підлога", was="суха", becomes="мокра")])
        self.refuse("was and becomes in Ukrainian, and they differ",
                    events=[dict(item="Вода в баку", was="бак повний", becomes="Бак повний.")])
        calm = dict(deepcopy(self.shot), events=[], calm="Тиха пауза перед фіналом.")
        board.validate([calm], self.state)
        self.refuse("calm is only for a shot without events", calm="Тиха пауза.")
        second = dict(deepcopy(calm), id="s02", framing="close")
        with self.assertRaisesRegex(ValueError, "NO_EVENT: s01, s02 have no event. At most 1 clip"):
            board.validate([calm, second], self.state)
        board.validate([calm, second], dict(self.state, genre="mood"))
        board.validate([calm, second], dict(self.state, rules=4))

    def test_motion_level_counts_what_happens_and_never_the_camera(self):
        calm = dict(self.shot, events=[])
        two = dict(self.shot, events=[*self.shot["events"], dict(item="Пара", was="пари немає", becomes="пара над баком")])
        same = dict(self.shot, events=[*self.shot["events"],
                                       dict(self.shot["events"][0], was="бак повний до краю", becomes="вода ллється через край")])
        # One thing changing stays medium under any camera move, and twice the same thing is still one thing.
        self.assertEqual([elements.motion(s) for s in (calm, self.shot, two, self.orbit(10, "visible-only"), same)],
                         ["low", "medium", "high", "medium", "medium"])
        self.assertEqual([elements.MOTION_UK[k] for k in ("low", "medium", "high")],
                         ["🔴 мало", "🟡 помірно", "🟢 багато"])
        self.assertEqual(elements.staging(self.shot), dict(start=["Підлога", "Вода в баку"], later=["Пара"]))

    def test_beats_tell_three_real_steps_and_the_end_is_a_picture(self):
        first, second, third = self.shot["beats"]
        self.refuse("at least three steps", beats=[first, dict(second, to=6)])
        self.refuse('EMPTY_BEAT "The main action begins"', beats=[dict(first, text="The main action begins"), second, third])
        self.refuse("is repeated", beats=[first, dict(second, text=first["text"]), third])
        self.refuse("END_REPEATS_MOTION: end repeats map.C", end="The tank fills with water up to the rim.")

    def test_a_running_stream_is_on_the_start_frame(self):
        steam = {k: v for k, v in self.steam.items() if k != "absent"}
        rows = [steam if row["name"] == "Пара" else row for row in self.shot["elements"]]
        self.refuse("STREAM_ABSENT", elements=rows)
        # A stream that runs through the whole shot is drawn from the first frame, in group C.
        running = dict(steam, group="C")
        shot = deepcopy(self.shot)
        shot["map"].update(C="The tank fills with water up to the rim. Steam rises from the open top.", D="")
        shot["elements"] = [running if row["name"] == "Пара" else row for row in shot["elements"]]
        board.validate([shot], self.state)
        self.assertEqual(elements.staging(shot)["later"], [])

    # Camera

    def test_camera_says_why_and_a_small_orbit_needs_no_extra_picture(self):
        self.refuse("BASE_MOVE", move=dict(kind="locked"))
        self.refuse("BASE_MOVE", move=dict(kind="locked", why="The camera stands still."))
        board.validate([self.orbit(10, "visible-only")], self.state)
        board.validate([self.orbit(qa.SMALL_ARC, "visible-only")], self.state)
        with self.assertRaisesRegex(ValueError, "UNSEEN_VIEW a orbit needs coverage end-frame or multi-view"):
            self.orbit(45, "visible-only")
        with self.assertRaisesRegex(ValueError, "end-frame needs end_image true"):
            self.orbit(45, "end-frame")
        wide = self.orbit(45, "end-frame", end_image=True, transient_plan="Steam thins out before the last frame.")
        board.validate([wide], self.state)
        with self.assertRaisesRegex(ValueError, "UNSEEN_VIEW a orbit needs coverage multi-view"):
            qa.camera(dict(self.orbit(10, "visible-only")), True)

    # Masters and corrections

    def plan(self, shots):
        self.shots = shots
        flow.save(self.folder / "shots.json", shots)
        for name in ("facts.md", "concepts.md"):
            (self.folder / name).write_text("A to B.")
        flow.accept(short.ROOT, self.folder, shots, self.state, "story", "user", "+")
        support.review_plan(short.ROOT, self.folder, shots, self.state)
        flow.accept(short.ROOT, self.folder, shots, self.state, "board", "user", "+")

    def task(self):
        return flow.next_action(short.ROOT, self.folder, self.state, self.shots)

    def draw(self, key, version=1):
        path = f"media/{key}-v{version:02}.png"
        Image.new("RGB", (720, 1280), "blue").save(self.folder / path)
        cards = flow.bindings(short.ROOT, self.folder, self.shots, self.state, {})
        support.save_request(self.folder, flow.by_slot(self.shots, key), key, self.state, cards, path)
        return path

    def test_a_missing_master_holds_back_only_its_own_shot(self):
        flow.save(self.folder / "refs.json", {
            "tank": dict(role="subject", description="A steel tank with one pipe", basis="original"),
            "valve": dict(role="subject", description="A brass valve with a wheel", basis="original")})
        first = dict(self.shot, uses=["tank"], views=dict(tank=dict(name="Бак")))
        first.pop("no_subject")
        second = dict(deepcopy(first), id="s02", framing="close", uses=["valve"], views=dict(valve=dict(
            name="Вентиль", exact=True, sides="спереду", why="Автор хоче точний вентиль.", complexity="complex",
            change="none", route=[dict(view="front", surfaces=["front"])])))
        mixed = dict(deepcopy(second), id="s03", framing="detail", views=dict(valve=dict(name="Вентиль")))
        with self.assertRaisesRegex(ValueError, "EXACT_EVERYWHERE: valve"):
            board.validate([first, second, mixed], self.state)
        self.plan([first, second])
        # The loose tank goes straight to its frame, the exact valve waits for its master.
        task = self.task()
        self.assertEqual((task["action"], task["slot"]), ("generate_image", "s01-start"))
        packet = flow.prepare(short.ROOT, self.folder, self.shots, self.state, "s01-start")
        self.assertEqual(packet["attach"], [flow.panel(self.folder, first, self.state)])
        with self.assertRaises(ValueError):
            flow.prepare(short.ROOT, self.folder, self.shots, self.state, "s02-start")
        self.draw("s01-start")
        self.assertEqual(self.task()["action"], "accept_image")
        flow.review_slot(short.ROOT, self.folder, self.shots, self.state, "s01-start",
                         "media/s01-start-v01.png", "user", "+")
        task = self.task()
        self.assertEqual((task["action"], task["stage"]), ("make_reference", "references"))
        self.assertIn("valve", task["why"])

    def test_the_board_lists_exact_and_loose_objects(self):
        flow.save(self.folder / "refs.json", {
            "tank": dict(role="subject", description="A steel tank with one pipe", basis="original")})
        shot = dict(self.shot, uses=["tank"], views=dict(tank=dict(name="Бак")))
        shot.pop("no_subject")
        self.shots = [shot]
        flow.save(self.folder / "shots.json", self.shots)
        for name in ("facts.md", "concepts.md"):
            (self.folder / name).write_text("A to B.")
        flow.accept(short.ROOT, self.folder, self.shots, self.state, "story", "user", "+")
        support.review_plan(short.ROOT, self.folder, self.shots, self.state)
        text = flow.status(self.task())
        self.assertIn("Точні об’єкти з еталоном\n- немає", text)
        self.assertIn("Без еталона · Бак · скажіть, якщо щось із цього має бути ідеально точним", text)
        self.assertIn("| s01 | 🟡 помірно | Вода в баку: бак порожній → бак повний до краю | Пара | лише стартовий |", text)

    def test_a_drawing_remark_reopens_the_frame_and_not_the_board(self):
        self.plan([self.shot])
        self.draw("s01-start")
        flow.review_slot(short.ROOT, self.folder, self.shots, self.state, "s01-start",
                         "media/s01-start-v01.png", reason="The tank is too small")
        task = self.task()
        self.assertEqual(task["action"], "generate_image")
        self.assertIn("fixes", task["redraw"]["plan"])
        self.refuse("fixes", fixes=["Бак має бути більшим"])
        self.shots[0]["fixes"] = ["The tank fills two thirds of the frame height."]
        flow.save(self.folder / "shots.json", self.shots)
        # The board and its sketch stay approved.
        task = self.task()
        self.assertEqual((task["action"], task["stage"]), ("generate_image", "images"))
        packet = flow.prepare(short.ROOT, self.folder, self.shots, self.state, "s01-start")
        self.assertIn("CORRECTIONS: The tank fills two thirds of the frame height.", packet["prompt"])
        self.assertIn("SCENE: A steel tank with one pipe on a grey floor.", packet["prompt"])
        self.assertNotIn("Steam rises", packet["prompt"])
        self.draw("s01-start", 2)
        self.assertEqual(self.task()["action"], "accept_image")
        # A request typed by hand is caught before it is paid for.
        request = self.folder / "prompts/s01-start-v02.json"
        flow.save(request, dict(qa.read_json(self.folder, "prompts/s01-start-v02.json"), prompt="Make it bigger."))
        with self.assertRaisesRegex(ValueError, "PROMPT_EDITED"):
            flow.check_before(short.ROOT, self.folder, self.state, "s01-start-v02")
        with self.assertRaisesRegex(ValueError, "PROMPT_EDITED"):
            flow.review_slot(short.ROOT, self.folder, self.shots, self.state, "s01-start",
                             "media/s01-start-v02.png", "user", "+")

    def test_the_storyboard_comes_with_every_sketch(self):
        self.shots = [self.shot]
        flow.save(self.folder / "shots.json", self.shots)
        for name in ("facts.md", "concepts.md"):
            (self.folder / name).write_text("A to B.")
        flow.accept(short.ROOT, self.folder, self.shots, self.state, "story", "user", "+")
        support.write_creative(self.folder, self.shots)
        motion = "| s01 | 🟡 помірно | Вода в баку: бак порожній → бак повний до краю | Пара | лише стартовий |"
        camera = "Камера s01 · нерухома · Камера стоїть, щоб око стежило лише за частинками."
        def shown(step):
            task = self.task()
            self.assertEqual(task["action"], step)
            self.assertIn("Never show a sheet alone", task["with_sketch"])
            text = flow.status(task)
            for line in (motion, camera, "| Елемент | Рух і напрямок | Ризик | Страховка |",
                         "Кадрів до малювання · стартових 1 · кінцевих 0 · видів еталонів 0"):
                self.assertIn(line, text)
            return text

        def change(**fields):
            self.shots[0].update(fields)
            flow.save(self.folder / "shots.json", self.shots)
            support.write_creative(self.folder, self.shots)

        def draw():
            support.draw_sketch(self.folder, self.shots)
            flow.record_sketch(short.ROOT, self.folder, self.shots, self.state)

        # Before the first sheet exists.
        self.assertNotIn("Ескіз ·", shown("make_sketch"))
        draw()
        self.assertIn("Ескіз · sketches/sheet-01-v01.png", shown("accept_board"))
        # The author likes the picture and changes the plan before approving anything: the sheet stays.
        change(hold=1)
        shown("keep_sketch")
        flow.record_sketch(short.ROOT, self.folder, self.shots, self.state, "")
        self.assertIn("Ескіз · sketches/sheet-01-v01.png", shown("accept_board"))
        # The author asks for a new drawing: the storyboard comes with the redrawn sheet too.
        draw()
        self.assertIn("Ескіз · sketches/sheet-01-v02.png", shown("accept_board"))
        flow.accept(short.ROOT, self.folder, self.shots, self.state, "board", "user", "+")
        # And with a sheet kept after approval.
        change(end="The tank stands full and the steam has cleared.")
        shown("keep_sketch")
        # Other shots need a new drawing.
        self.shots.append(dict(self.shots[0], id="s02", framing="close"))
        change()
        self.assertEqual(self.task()["action"], "make_sketch")

    def test_a_change_of_content_keeps_the_sketch_and_asks_the_board_again(self):
        self.plan([self.shot])
        self.shots[0]["end"] = "The tank stands full and the steam has cleared."
        flow.save(self.folder / "shots.json", self.shots)
        support.write_creative(self.folder, self.shots)
        self.assertEqual(self.task()["action"], "keep_sketch")
        sheet = self.state["sketch"]["sheets"][0]["path"]
        flow.record_sketch(short.ROOT, self.folder, self.shots, self.state, "")
        self.assertEqual(self.state["sketch"]["sheets"][0]["path"], sheet)
        task = self.task()
        self.assertEqual((task["action"], task["who"]), ("accept_board", "user"))


if __name__ == "__main__":
    unittest.main()
