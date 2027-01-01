"""Measure the boxes a reviewer marks. The reviewer locates, the code decides."""
from PIL import Image, ImageStat

from quality import detail, require
import settings

MAX_DELTA = 8
MATERIALS = (3, 5)
MIN_SIDE = 8


class Incomplete(ValueError):
    """The review lacks a measurement. The image itself may still be fine."""


def needed(ok, message):
    if not ok:
        raise Incomplete(message)


def box(value, size, label):
    needed(isinstance(value, list) and len(value) == 4 and all(settings.number(v) for v in value),
           f"{label}: mark [x, y, width, height] in image pixels")
    x, y, w, h = value
    needed(min(w, h) >= MIN_SIDE and x >= 0 and y >= 0 and x + w <= size[0] and y + h <= size[1],
           f"{label}: box must lie inside the {size[0]}x{size[1]} image, at least {MIN_SIDE} px per side")
    return value


def overlap(a, b):
    return (min(a[0] + a[2], b[0] + b[2]) > max(a[0], b[0]) and
            min(a[1] + a[3], b[1] + b[3]) > max(a[1], b[1]))


def check_space(path, shot, note, key):
    """Every arriving or travelling item needs a free, unobstructed destination on the start image."""
    places = shot.get("places", [])
    if not places:
        return
    marks = note.get("space")
    needed(isinstance(marks, dict) and isinstance(marks.get("items"), dict)
           and isinstance(marks.get("keep"), dict), f"{key}: mark space.items and space.keep")
    names = [place["item"] for place in places]
    needed(set(marks["items"]) == set(names), f"{key}: mark every planned item in space.items: {', '.join(names)}")
    subjects = set(shot.get("views", {})) - set(names)
    needed(subjects <= set(marks["keep"]), f"{key}: mark every subject in space.keep: {', '.join(sorted(subjects))}")
    with Image.open(path) as image:
        size = image.size
    keep = {name: box(value, size, f"{key} keep {name}") for name, value in marks["keep"].items()}
    taken = {}
    for name in names:
        row = marks["items"][name]
        needed(isinstance(row, dict), f"{key} {name}: mark box and free")
        item = box(row.get("box"), size, f"{key} {name} box")
        free = box(row.get("free"), size, f"{key} {name} free")
        require(item[2] <= free[2] and item[3] <= free[3],
                f"{key}: NO_ROOM {name} needs {item[2]:g}x{item[3]:g} px, free space is {free[2]:g}x{free[3]:g} px")
        for other, area in {**keep, **taken}.items():
            require(not overlap(free, area), f"{key}: NO_ROOM the place for {name} covers {other}")
        taken[name] = free


def lab(rgb):
    """sRGB 0-255 to CIE L*a*b*, D65."""
    r, g, b = ((v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in (c / 255 for c in rgb))
    xyz = ((0.4124564*r + 0.3575761*g + 0.1804375*b) / 0.95047,
           0.2126729*r + 0.7151522*g + 0.0721750*b,
           (0.0193339*r + 0.1191920*g + 0.9503041*b) / 1.08883)
    x, y, z = (v ** (1/3) if v > 216/24389 else (24389/27 * v + 16) / 116 for v in xyz)
    return 116*y - 16, 500*(x - y), 200*(y - z)


def delta(a, b):
    """CIE76 distance between two sRGB colors."""
    return sum((p - q) ** 2 for p, q in zip(lab(a), lab(b))) ** 0.5


def average(image, area):
    x, y, w, h = area
    return ImageStat.Stat(image.crop((round(x), round(y), round(x + w), round(y + h)))).mean


def check_colors(path, standard, sha256, note, key):
    """Compare the same materials with the first approved image."""
    low, high = MATERIALS
    marks = note.get("materials")
    needed(note.get("standard") == sha256 and isinstance(marks, dict) and low <= len(marks) <= high
           and all(detail(name) for name in marks),
           f"{key}: mark {low} to {high} shared materials against the color standard {standard.name}")
    with Image.open(path) as image, Image.open(standard) as reference:
        image, reference = image.convert("RGB"), reference.convert("RGB")
        off = []
        for name, row in marks.items():
            needed(isinstance(row, dict), f"{key} {name}: mark box and standard")
            a = average(image, box(row.get("box"), image.size, f"{key} {name} box"))
            b = average(reference, box(row.get("standard"), reference.size, f"{key} {name} standard"))
            distance = delta(a, b)
            if distance > MAX_DELTA:
                off.append(f"{name} {distance:.1f}")
    require(not off, f"{key}: COLOR_DRIFT Delta E above {MAX_DELTA} for {', '.join(off)}")


SKETCH_QUESTIONS = {
    "follows": "Does the frame keep the subject scale, crop, light and energy of the sketch panel?",
    "redrawn": "Is it finished new art without the sketch's arrows, numbers and rough strokes?",
}


def check_sketch(note, sha256, key):
    """The approved panel guides the frame. Losing its energy and tracing it are both defects."""
    row = note.get("sketch")
    needed(isinstance(row, dict) and row.get("panel") == sha256, f"{key}: compare with the sketch panel in sketch.panel")
    for name, question in SKETCH_QUESTIONS.items():
        answer = row.get(name)
        needed(isinstance(answer, dict) and answer.get("answer") in ("yes", "no") and detail(answer.get("seen")),
               f"{key}: answer sketch.{name} yes or no with visible evidence. {question}")
        require(answer["answer"] == "yes", f"{key}: OFF_SKETCH {name}: {answer['seen']}")


def beside(references, path, dest):
    """Place the references on the left and the new image on the right at one height."""
    with Image.open(path) as image:
        row = [image.convert("RGB")]
    height = row[0].height
    for reference in reversed(references):
        with Image.open(reference) as image:
            row.insert(0, image.convert("RGB").resize((max(1, round(image.width * height / image.height)), height)))
    gap = max(8, height // 80)
    sheet = Image.new("RGB", (sum(p.width for p in row) + gap * (len(row) - 1), height), "white")
    x = 0
    for picture in row:
        sheet.paste(picture, (x, 0))
        x += picture.width + gap
    sheet.save(dest)
