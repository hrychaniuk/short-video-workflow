"""The author's table of visible things, its directions and the risk set by the code."""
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


class Elements(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "episodes/unit"
        short.new(self.folder, "A to B", overrides={"duration": {"block": [1, 60]}})
        self.state = settings.episode(self.folder)
        shot = short.load(short.ROOT / "tests/fixtures/clip.json")
        shot.update(captions=[], risk="high", fallback="Колесо вже крутиться, рухається лише пара.",
                    keep=["The wheel keeps the same number of blades"],
                    checks={"One wheel?": "critical"}, places=[dict(item="Wheel", to="center")])
        del shot["no_places"]
        shot["map"] = dict(A="Casing.", B="The wheel spins up clockwise about the shaft.", C="",
                           D="Steam blasts to the right until the last frame.")
        self.wheel = dict(name="Колесо з лопатями", group="B", type="turn_repeated", quote="spins up clockwise about the shaft",
                          direction="за годинниковою стрілкою навколо вала, верхня кромка першою йде вправо",
                          safeguard="Кількість лопатей лишається сталою")
        self.steam = dict(name="Пара", group="D", type="smoke", direction="вправо", quote="blasts to the right")
        shot["elements"] = [dict(name="Корпус", group="A", type="static"), self.wheel, self.steam,
                            dict(name="Камера", group="camera", type="static")]
        # The wheel's quote must also carry "right" because its leading edge does.
        shot["map"]["B"] = "The wheel spins up clockwise about the shaft, the top edge going right."
        self.wheel["quote"] = shot["map"]["B"]
        self.steam["absent"] = "Струмінь ще не відкрито, на кадрі його немає."
        self.shot = support.retell(shot)

    def refuse(self, message, **change):
        with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
            board.validate([dict(deepcopy(self.shot), **change)], self.state)

    def rows(self, name, **change):
        return [{k: v for k, v in dict(row, **(change if row["name"] == name else {})).items() if v is not None}
                for row in deepcopy(self.shot["elements"])]

    def test_plan_stops(self):
        board.validate([self.shot], self.state)
        self.refuse("list every visible thing", elements=None)
        self.refuse("movement without a direction", elements=self.rows("Пара", direction="рухається швидко"))
        self.refuse("add direction", elements=self.rows("Пара", direction=None))
        self.refuse("clockwise or counterclockwise and its axis", elements=self.rows("Колесо з лопатями", direction="обертається"))
        self.refuse("edge that leads", elements=self.rows("Колесо з лопатями", direction="за годинниковою навколо вала"))
        self.refuse("copied exactly", elements=self.rows("Пара", quote="blasts to the far right"))
        self.refuse("does not say the same direction", elements=self.rows("Пара", direction="вліво"))
        self.refuse("does not say the same direction", elements=self.rows("Пара", quote="until the last frame"))
        self.refuse("does not say the same direction", elements=self.rows(
            "Колесо з лопатями", direction="проти годинникової навколо вала, верхня кромка першою"))
        self.refuse("map.D has no element", elements=[r for r in self.shot["elements"] if r["group"] != "D"])
        self.refuse("camera in one element", elements=[r for r in self.shot["elements"] if r["group"] != "camera"])
        self.refuse("needs a safeguard", elements=self.rows("Колесо з лопатями", safeguard=None))
        self.refuse("Ukrainian fallback", fallback=None)
        self.refuse("carry each safeguard into keep", keep=[])
        self.refuse("risk is high", risk="low")
        self.refuse("group A is static", elements=self.rows("Колесо з лопатями", type="static"))
        self.refuse("expected type", elements=self.rows("Пара", type="other"))

    def test_camera_that_opens_a_new_side_is_high_risk(self):
        move = dict(kind="track", direction="rightward", target="the coupling", basis="Side master", coverage="multi-view",
                    around="wheel", ends_on="the coupling at the right edge", **{"from": "a side view of the wheel"})
        route = [dict(view=name, surfaces=["side"]) for name in ("left", "middle", "right")]
        move["why"] = "Камера їде вздовж колеса до муфти."
        shot = dict(self.shot, move=move, uses=["wheel"], views=dict(wheel=dict(
            complexity="simple", change="viewpoint", route=route, exact=True, name="Колесо турбіни",
            sides="зліва, посередині, справа", why="Лопаті мають лишитися тими самими.")))
        shot["camera"] = qa.camera(shot, True)
        camera = dict(name="Камера", group="camera", type="camera_move", direction="вправо", quote="rightward")
        shot["elements"] = [*self.shot["elements"][:3], camera]
        with self.assertRaisesRegex(ValueError, "type reveal"):
            board.validate([shot], self.state)
        camera.update(type="reveal", safeguard="Є еталон кожного боку")
        board.validate([shot], self.state)

    def test_complex_object_is_explained(self):
        plan = dict(complexity="complex", change="turn", route=[])
        older = dict(self.state, rules=4)
        with self.assertRaisesRegex(ValueError, "name, sides and why"):
            board.validate([dict(self.shot, uses=["wheel"], views=dict(wheel=plan))], older)
        plan.update(name="Колесо турбіни", sides="спереду, збоку", why="Багато однакових лопатей.")
        pair = [dict(self.shot, views=dict(wheel=plan)), dict(self.shot, id="s02", views=dict(wheel=plan))]
        listed = [dict(name="Колесо турбіни", shots=["s01", "s02"], sides=["спереду, збоку"], why="Багато однакових лопатей.")]
        self.assertEqual(elements.subjects(pair), listed)

    def test_only_an_object_the_author_marks_exact_gets_a_master(self):
        plan = dict(complexity="complex", change="turn", route=[])
        self.refuse("name the object in Ukrainian", uses=["wheel"], views=dict(wheel=plan))
        plan["name"] = "Колесо турбіни"
        pair = [dict(self.shot, views=dict(wheel=plan)), dict(self.shot, id="s02", views=dict(wheel=plan))]
        board.validate([dict(self.shot, uses=["wheel"], views=dict(wheel=plan))], self.state)
        self.assertEqual((elements.subjects(pair, True), elements.loose(pair)), ([], ["Колесо турбіни"]))
        plan["exact"] = True
        self.refuse("an exact object needs sides and why", uses=["wheel"], views=dict(wheel=plan))
        plan.update(sides="спереду, збоку", why="Багато однакових лопатей.")
        self.assertEqual((elements.subjects(pair, True), elements.loose(pair)), (
            [dict(name="Колесо турбіни", shots=["s01", "s02"], sides=["спереду, збоку"], why="Багато однакових лопатей.")], []))

    def approve(self):
        for name in ("facts.md", "concepts.md"):
            (self.folder / name).write_text("A to B.")
        flow.accept(short.ROOT, self.folder, [self.shot], self.state, "story", "user", "+")
        support.review_plan(short.ROOT, self.folder, [self.shot], self.state)

    def task(self):
        return flow.next_action(short.ROOT, self.folder, self.state, [self.shot])

    def test_author_sees_the_table_twice(self):
        self.approve()
        task = self.task()
        self.assertEqual(task["action"], "accept_board")
        text = flow.status(task)
        self.assertIn("s01 · ризик 🔴 високий", text)
        self.assertIn("| Елемент | Рух і напрямок | Ризик | Страховка |", text)
        self.assertIn("| Пара | вправо (з’явиться в русі, на кадрі ще немає: Струмінь ще не відкрито, "
                      "на кадрі його немає.) | 🟢 низький · дим або пара | — |", text)
        self.assertIn("| Корпус | нерухоме | 🟢 низький | — |", text)
        self.assertIn("| s01 | 🟡 помірно | Колесо з лопатями: ще на початку шляху → уже в кінці шляху | Пара | "
                      "лише стартовий |", text)
        self.assertIn("Кадрів до малювання · стартових 1 · кінцевих 0 · видів еталонів 0", text)
        self.assertIn("Камера s01 · нерухома · Камера стоїть, щоб око стежило лише за частинками.", text)
        self.assertIn("Запасний варіант: Колесо вже крутиться", text)
        flow.accept(short.ROOT, self.folder, [self.shot], self.state, "board", "user", "+")
        Image.new("RGB", (720, 1280), "blue").save(self.folder / "media/s01-start-v01.png")
        cards = flow.bindings(short.ROOT, self.folder, [self.shot], self.state)
        support.save_request(self.folder, self.shot, "s01-start", self.state, cards, "media/s01-start-v01.png")
        task = self.task()
        self.assertEqual((task["action"], task["ask"]), ("accept_image", elements.ASK))
        self.assertIn("| Колесо з лопатями |", flow.status(task))
        self.assertIn(elements.ASK, flow.status(task))
        # A changed table needs a new decision.
        self.shot["elements"][1]["safeguard"] = "Інша страховка"
        support.write_creative(self.folder, [self.shot])
        self.assertEqual(self.task()["stage"], "board")

    def test_older_episode_may_add_a_table_without_losing_approvals(self):
        support.without_tables(self.folder)
        self.state = settings.episode(self.folder)
        table = self.shot.pop("elements")
        self.shot["risk"] = "medium"
        self.approve()
        flow.accept(short.ROOT, self.folder, [self.shot], self.state, "board", "user", "+")
        before = self.task()
        self.assertEqual(before["action"], "generate_image")
        self.shot["elements"] = table
        self.assertEqual(self.task(), before)
        self.state["board"] = {}
        self.assertIn("| Пара |", flow.status(self.task()))


if __name__ == "__main__":
    unittest.main()
