"""Shared fixtures that satisfy the production gates with synthetic pictures and reviews."""
import json
from pathlib import Path

from PIL import Image

import board
import pipeline
import quality as qa
import settings
import short

ROOT = Path(__file__).resolve().parent.parent


def write_creative(folder, shots, **answers):
    """Review exactly these shots, citing what each one really contains."""
    doc = json.loads((ROOT / "docs/creative.json").read_text(encoding="utf8"))
    doc["plan"] = pipeline.plan_digest(shots)
    for row in doc["answers"].values():
        row["cites"] = {shots[0]["id"]: board.view(shots[0], shots)}
    doc["answers"].update(answers)
    pipeline.save(folder / "creative.json", doc)
    return doc


def draw_sketch(folder, shots):
    """Draw a distinct stand-in sheet for every group of shots."""
    plan = pipeline.plan_digest(shots)
    paths = []
    for index, sheet in enumerate(pipeline.sketch_sheets(folder, shots)):
        color = tuple(bytes.fromhex(plan[index*6:index*6+6]))
        Image.new("RGB", (90, 160), color).save(folder / sheet["path"])
        paths.append(sheet["path"])
    return paths


def review_plan(root, folder, shots, state):
    if not settings.strict(state):
        pipeline.save(folder / "creative.json", json.loads((ROOT / "docs/creative.json").read_text(encoding="utf8")))
        return
    write_creative(folder, shots)
    if not pipeline.sketch_approved(shots, state):
        draw_sketch(folder, shots)
        pipeline.record_sketch(root, folder, shots, state)


def save_request(folder, shot, key, state, cards, path, extra=()):
    files = pipeline.sources(shot, cards, key)
    if key.endswith("-end"):
        files.insert(0, state["approved"][shot["id"] + "-start"])
    pipeline.save(folder / "prompts" / (Path(path).stem + ".json"),
                  dict(prompt="Synthetic fixture", attach=[*files, *extra]))


def mark(folder, shot, key, state, note):
    """Mark planned places and the materials shared with the color standard."""
    if key.endswith("-start") and shot.get("places"):
        free = [[40 + 200*i, 900, 150, 150] for i in range(len(shot["places"]))]
        note["space"] = dict(items={p["item"]: dict(box=[40, 40, 100, 100], free=area)
                                    for p, area in zip(shot["places"], free)},
                             keep={name: [300, 300, 200, 200] for name in shot.get("views", {})})
    first = pipeline.standard(folder, state, shot)
    if first:
        note.update(standard=first["sha256"], materials={
            name: dict(box=area, standard=area) for name, area in
            (("field", [10, 10, 40, 40]), ("disc", [100, 100, 40, 40]), ("edge", [200, 200, 40, 40]))})
    return note
