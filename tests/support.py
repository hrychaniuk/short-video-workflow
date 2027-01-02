"""Shared fixtures that satisfy the production gates with synthetic pictures and reviews."""
import json
from pathlib import Path

from PIL import Image, ImageDraw

import board
import measure
import pipeline
import quality as qa
import settings
import short

ROOT = Path(__file__).resolve().parent.parent


def set_rules(folder, rules):
    """An episode that started under an earlier set of rules."""
    state = pipeline.read_json(folder, "state.json")
    state["rules"] = rules
    pipeline.save(folder / "state.json", state)


def without_tables(folder):
    """Return the episode to the rules before element tables, which these suites cover."""
    state = pipeline.read_json(folder, "state.json")
    state["rules"] = 2
    pipeline.save(folder / "state.json", state)


def retell(shot):
    """Retell the shot after a test changed its action: three beats, one event and the reason for the camera."""
    action = " ".join(shot["map"][key].strip() for key in "BCD" if shot["map"][key].strip())
    last = shot["seconds"]
    shot["beats"] = [dict({"from": a, "to": b}, text=f"{lead}: {action}")
                     for lead, a, b in (("It sets off", 0, 1), ("It travels on", 1, last - 1), ("It arrives", last - 1, last))]
    moving = [row["name"] for row in shot["elements"] if row["group"] in ("B", "C", "D")]
    shot["events"] = [dict(item=moving[0], was="ще на початку шляху", becomes="уже в кінці шляху")]
    shot.pop("calm", None)
    shot["move"] = dict({"why": "Так дію видно найкраще."}, **shot["move"])
    return shot


def write_creative(folder, shots, **answers):
    """Review exactly these shots, citing what each one really contains."""
    doc = json.loads((ROOT / "docs/creative.json").read_text(encoding="utf8"))
    doc["plan"] = pipeline.plan_digest(shots, pipeline.read_json(folder, "state.json"))
    for row in doc["answers"].values():
        row["cites"] = {shots[0]["id"]: board.view(shots[0], shots)}
    doc["answers"].update(answers)
    pipeline.save(folder / "creative.json", doc)
    return doc


def draw_sketch(folder, shots):
    """Draw a distinct stand-in sheet with one marked panel per shot."""
    plan = pipeline.plan_digest(shots, pipeline.read_json(folder, "state.json"))
    paths, boxes = [], {}
    for index, sheet in enumerate(pipeline.sketch_sheets(folder, shots)):
        color = tuple(bytes.fromhex(plan[index*6:index*6+6]))
        picture = Image.new("RGB", (40 * len(sheet["shots"]), 70), color)
        for i, name in enumerate(sheet["shots"]):
            boxes[name] = [40*i, 0, 40, 70]
            ImageDraw.Draw(picture).rectangle([40*i + 5, 5, 40*i + 10 + 3*i, 20], fill="white")
        picture.save(folder / sheet["path"])
        paths.append(sheet["path"])
        state = pipeline.read_json(folder, "state.json")
        if settings.look_first(state):
            pipeline.save(folder / f"prompts/{Path(sheet['path']).stem}.json", dict(
                prompt=pipeline.sketch_request(folder, shots, state, sheet),
                attach=[row["path"] for row in state.get("references", [])]))
    pipeline.save(folder / "sketches/panels.json", boxes)
    return paths


def review_plan(root, folder, shots, state):
    if not settings.strict(state):
        pipeline.save(folder / "creative.json", json.loads((ROOT / "docs/creative.json").read_text(encoding="utf8")))
        return
    write_creative(folder, shots)
    if not pipeline.sketch_approved(shots, state, folder):
        draw_sketch(folder, shots)
        pipeline.record_sketch(root, folder, shots, state)


def save_request(folder, shot, key, state, cards, path, extra=()):
    files = pipeline.sources(shot, cards, key)
    if key.endswith("-end"):
        files.insert(0, state["approved"][shot["id"] + "-start"])
    own = pipeline.panel(folder, shot, state)
    prompt = "Synthetic fixture"
    if own:
        files.append(own)
        prompt += " " + pipeline.guide(own)
    if settings.living(state):
        identity = pipeline.continuity.frame_inputs(shot, cards.get("@masters", {}), key)["identity"]
        prompt = pipeline.frame_request(folder, shot, state, identity, own, key)
    pipeline.save(folder / "prompts" / (Path(path).stem + ".json"), dict(prompt=prompt, attach=[*files, *extra]))


def mark(folder, shot, key, state, note):
    """Mark planned places and the materials shared with the color standard."""
    if key.endswith("-start") and shot.get("places"):
        free = [[40 + 200*i, 900, 150, 150] for i in range(len(shot["places"]))]
        note["space"] = dict(items={p["item"]: dict(box=[40, 40, 100, 100], free=area)
                                    for p, area in zip(shot["places"], free)},
                             keep={name: [300, 300, 200, 200] for name in shot.get("views", {})})
    own = pipeline.panel(folder, shot, state)
    if own:
        note["sketch"] = dict(panel=pipeline.file_hash(folder, own), **{
            name: dict(answer="yes", seen="Unit fixture") for name in measure.SKETCH_QUESTIONS})
    first = pipeline.standard(folder, state, shot)
    if first:
        note.update(standard=first["sha256"], materials={
            name: dict(box=area, standard=area) for name, area in
            (("field", [10, 10, 40, 40]), ("disc", [100, 100, 40, 40]), ("edge", [200, 200, 40, 40]))})
    return note
