"""Set captions in the looks of the episode theme. The agent hints a place, the code finds the exact box.

After every generated image the code measures where the picture is busy and keeps that map in room.json.
The caption then takes the calmest spot near the hinted place, so it never covers the subject.
"""
import json
import math
import re

from PIL import Image, ImageChops, ImageFilter, ImageFont, ImageOps

import measure
import quality as qa
from quality import require
import settings

ROWS, COLUMNS = ("top", "middle", "bottom"), ("left", "center", "right")
PLACES = tuple(f"{row}-{column}" for row in ROWS for column in COLUMNS)
LINE_HEIGHT = 1.12
SHORT_WORD = 3
MAX_ROWS = 3
CONTRAST = dict(color=4.5, accent=3)
# The picture is measured in cells of this many canvas pixels, each 0 (calm) to 9 (busy).
CELL = 60
DETAIL = 4
ROOM = "room.json"
ROOM_VERSION = 1
# A hinted place this calm is kept as it is. Moving across the whole safe area costs as much as FAR of cover.
CLEAR = 0.12
FAR = 0.15
STEP = 30


def luminance(color):
    channels = (int(color[i:i+2], 16) / 255 for i in (1, 3, 5))
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels)
    return 0.2126*r + 0.7152*g + 0.0722*b


def contrast(a, b):
    low, high = sorted((luminance(a), luminance(b)))
    return (high + 0.05) / (low + 0.05)


def check_looks(preset):
    """A theme may define any looks. Each one must stay readable and name a font the theme carries."""
    looks = preset.get("looks")
    if looks is None:
        return
    require(isinstance(looks, dict) and "line" in looks, "Caption looks need a default look named line")
    files = {preset["file"], *preset.get("fonts", {})}
    for name, look in looks.items():
        label = f"Caption look {name}"
        require(look.get("font") in files, f"{label}: add its font to the theme")
        require(settings.number(look.get("size_px")) and look["size_px"] >= 40, f"{label}: size_px of at least 40")
        require(look.get("place") in PLACES, f"{label}: place is one of {', '.join(PLACES)}")
        require(look.get("align") in ("left", "center"), f"{label}: align is left or center")
        if "accent_font" in look:
            require(look["accent_font"] in files, f"{label}: add its font to the theme")
        require(settings.number(look.get("accent_px")) and look["accent_px"] >= look["size_px"],
                f"{label}: accent_px is at least size_px")
        require(settings.number(look.get("tilt", 0)) and abs(look.get("tilt", 0)) <= 3, f"{label}: tilt is up to 3 degrees")
        frame = look.get("frame")
        colors = [look.get("color"), look.get("accent"), frame["fill"] if frame else look.get("outline")]
        if frame:
            colors += [frame[key] for key in ("border", "shadow") if key in frame]
            sizes = [frame.get(key, 0) for key in ("radius_px", "border_px", "inset_px", "shadow_px", "rough_px", "grain")]
            require(len(frame["pad_px"]) == 2 and all(settings.number(v) and v >= 0 for v in (*frame["pad_px"], *sizes)),
                    f"{label}: check the frame sizes")
        require(all(isinstance(c, str) and re.fullmatch("#[A-Fa-f0-9]{6}", c) for c in colors), f"{label}: use hex colors")
        for key, least in CONTRAST.items():
            found = contrast(look[key], colors[2])
            require(found >= least, f"{label}: {key} contrast {found:.1f} is below {least}")


def balanced_lines(text, font, width, limit):
    """Break by meaning: even lines, a dash ends its line, short words stay with the next one."""
    if "\n" in text:
        lines = [" ".join(line.split()) for line in text.split("\n")]
        require(all(lines), "Empty caption line")
        require(len(lines) <= limit and max(map(font.getlength, lines)) <= width, "Caption does not fit this look")
        return lines
    words = text.split()
    require(words, "Empty caption line")
    best = None
    for cuts in range(1 << (len(words) - 1)):
        lines = [[words[0]]]
        for i, word in enumerate(words[1:]):
            if cuts >> i & 1:
                lines.append([])
            lines[-1].append(word)
        sizes = [font.getlength(" ".join(row)) for row in lines]
        if len(lines) > limit or max(sizes) > width:
            continue
        ends = [row[-1] for row in lines[:-1]]
        score = (len(lines) * 0.5 + (max(sizes) - min(sizes)) / width
                 + sum(len(w) <= SHORT_WORD and w.isalpha() for w in ends)
                 + sum(row[0] in "—–-" for row in lines[1:]) * 3
                 - sum(w[-1] in "—–,:;" for w in ends) * 0.6)
        if best is None or score < best[0]:
            best = score, [" ".join(row) for row in lines]
    require(best, "Caption does not fit this look. Shorten it or choose a smaller look")
    return best[1]


def split_accent(caption):
    """Words before the accent, the accent and the words after it."""
    words, accent = caption["text"].split(), caption.get("accent")
    if accent is None:
        return [(caption["text"], False)]
    def clean(items):
        return [word.strip("«».,!?:;—") for word in items]
    part = clean(accent.split()) if isinstance(accent, str) else []
    plain = clean(words)
    at = next((i for i in range(len(words)) if part and plain[i:i+len(part)] == part), None)
    require(at is not None, "Caption accent must repeat whole words of its text")
    end = at + len(part)
    pieces = [(words[:at], False), (words[at:end], True), (words[end:], False)]
    return [(" ".join(piece), strong) for piece, strong in pieces if piece]


def set_rows(caption, look, folder, preset, width):
    """The accent gets its own large row. The rest stays quiet around it."""
    def face(name):
        found = preset if name == preset["file"] else preset["fonts"][name]
        return dict(family=found["family"], weight=found["weight"])
    rows = []
    for text, strong in split_accent(caption):
        name = look.get("accent_font", look["font"]) if strong else look["font"]
        caps = look.get("accent_caps" if strong else "caps", False)
        text, size = text.upper() if caps else text, look["accent_px" if strong else "size_px"]
        font = ImageFont.truetype(folder / "typography" / name, size)
        if strong:
            while font.getlength(text) > width and size > look["size_px"]:
                size -= 1
                font = ImageFont.truetype(folder / "typography" / name, size)
            require(font.getlength(text) <= width, "Caption accent does not fit. Choose fewer words")
            lines = [text]
        else:
            lines = balanced_lines(text, font, width, preset["max_lines"])
        rows += [dict(text=line, size=size, height=round(size * (0.98 if caps else LINE_HEIGHT)), strong=strong,
                      width=font.getlength(line), **face(name)) for line in lines]
    require(len(rows) <= MAX_ROWS, f"Caption takes more than {MAX_ROWS} rows. Shorten it")
    return rows


def planned_places(shot, preset):
    """Where the plan hints the captions of a shot, in words for an image request."""
    looks = preset.get("looks") or {}
    rows = {"top": "in the upper part", "middle": "across the middle", "bottom": "just below the middle"}
    columns = {"left": " on the left", "center": "", "right": " on the right"}
    found = []
    for caption in shot.get("captions") or []:
        look = looks.get(caption.get("look", "line"))
        place = caption.get("place", look["place"] if look else None)
        if place in PLACES:
            row, column = place.split("-")
            if rows[row] + columns[column] not in found:
                found.append(rows[row] + columns[column])
    return found


def zone(preset, area):
    """The safe area on the preset canvas, with the theme's own left margin."""
    width, height = preset["canvas"]
    left, top = preset["box_px"][0], round(height * area["top"])
    return [left, top, round(width * (1 - area["right"])) - left, round(height * (1 - area["bottom"])) - top]


def position(place, size, area):
    row, column = place.split("-")
    x, y, w, h = area
    return [x + (w - size[0]) * COLUMNS.index(column) / 2, y + (h - size[1]) * ROWS.index(row) / 2, *size]


def shared(a, b):
    return (max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0])) *
            max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])))


def spread(layer):
    """Stretch a gray layer so that its strongest twentieth reaches white."""
    histogram, seen = layer.histogram(), 0
    top = next(level for level in range(255, -1, -1) if (seen := seen + histogram[level]) * 20 >= sum(histogram))
    scale = 255 / max(top, 24)
    return layer.point(lambda value: min(255, round(value * scale)))


def measure_room(path, preset, tiles=(1, 1)):
    """Where the picture is busy: strong shapes and color that stands out from the rest. Rows of digits 0-9.

    A clip is measured on its contact sheet: every tile is one moment, and a cell is as busy as its busiest moment.
    """
    with Image.open(path) as image:
        picture = image.convert("RGB")
    across, down = tiles
    width, height = picture.width // across, picture.height // down
    maps = [measure_tile(picture.crop((x * width, y * height, (x + 1) * width, (y + 1) * height)), preset)
            for y in range(down) for x in range(across)]
    return ["".join(max(cells) for cells in zip(*rows)) for rows in zip(*maps)]


def measure_tile(picture, preset):
    columns, rows = (math.ceil(side / CELL) for side in preset["canvas"])
    small = picture.resize((columns * DETAIL, rows * DETAIL), Image.LANCZOS)
    edges = small.convert("L").filter(ImageFilter.FIND_EDGES)
    edges = ImageOps.expand(edges.crop((1, 1, small.width - 1, small.height - 1)), 1, 0)
    usual = tuple(sorted(band.tobytes())[small.width * small.height // 2] for band in small.split())
    stands_out = ImageChops.difference(small, Image.new("RGB", small.size, usual)).convert("L")
    busy = ImageChops.lighter(spread(edges), spread(stands_out).point(lambda value: round(value * 0.7)))
    cells = busy.filter(ImageFilter.GaussianBlur(DETAIL / 2)).resize((columns, rows), Image.BOX)
    values = cells.tobytes()
    return ["".join(str(min(9, value * 10 // 256)) for value in values[row * columns:(row + 1) * columns])
            for row in range(rows)]


def rooms(folder):
    record = folder / ROOM
    if record.is_symlink():
        raise ValueError("Expected a local room file")
    return json.loads(record.read_text(encoding="utf8")) if record.is_file() else {}


def kept_room(folder, slot, sha256):
    """The stored map of exactly this file, or nothing."""
    found = rooms(folder).get(slot, {})
    return found["cells"] if found.get("sha256") == sha256 and found.get("version") == ROOM_VERSION else None


def remember_room(folder, slot, sha256, preset, measured, tiles=(1, 1)):
    """Keep the map of one generated picture or clip. Called right after the generation and again at approval.

    slot is the image or clip slot, sha256 the generated file, measured the picture to read: the image itself,
    or the contact sheet of a clip with its tiles.
    """
    if not preset.get("looks"):
        return None
    cells = kept_room(folder, slot, sha256)
    if cells is None:
        cells = measure_room(qa.local(folder, measured), preset, tiles)
        found = rooms(folder)
        found[slot] = dict(sha256=sha256, version=ROOM_VERSION, cells=cells)
        (folder / ROOM).write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return cells


def shot_room(folder, pictures, preset, clip=None):
    """One map for a shot: every approved picture of it counts, the start, the end and the stored clip moments."""
    if not preset.get("looks"):
        return None
    maps = [kept_room(folder, slot, choice["sha256"]) or measure_room(qa.local(folder, choice["path"]), preset)
            for slot, choice in pictures]
    moving = kept_room(folder, *clip) if clip else None
    if moving:
        maps.append(moving)
    if not maps:
        return None
    return ["".join(max(cells) for cells in zip(*rows)) for rows in zip(*maps)]


def marked(room, box, level):
    """The same map with the cells under a box at least this busy."""
    x, y, w, h = box
    rows = range(max(0, int(y // CELL)), min(len(room), math.ceil((y + h) / CELL)))
    columns = range(max(0, int(x // CELL)), min(len(room[0]), math.ceil((x + w) / CELL)))
    return ["".join(max(cell, str(level)) if r in rows and c in columns else cell for c, cell in enumerate(line))
            for r, line in enumerate(room)]


def cover(box, room):
    """How busy the picture is under a box, 0 to 1."""
    x, y, w, h = box
    total = area = 0
    for row in range(max(0, int(y // CELL)), min(len(room), math.ceil((y + h) / CELL))):
        for column in range(max(0, int(x // CELL)), min(len(room[0]), math.ceil((x + w) / CELL))):
            part = shared(box, [column * CELL, row * CELL, CELL, CELL])
            total += part * int(room[row][column])
            area += part
    return total / (9 * area) if area else 0


def best_place(hint, size, area, busy, room=None):
    """Keep the hinted place when it is clear. Otherwise take the calmest spot near it."""
    start = position(hint, size, area)
    reach = math.hypot(area[2], area[3]) or 1
    def cost(box):
        marked = sum(shared(box, other) for other in busy) / (box[2] * box[3])
        return (marked, (cover(box, room) if room else 0) + FAR * math.hypot(box[0]-start[0], box[1]-start[1]) / reach)
    if not any(shared(start, other) for other in busy) and (not room or cover(start, room) <= CLEAR):
        return start
    boxes = [position(place, size, area) for place in PLACES]
    if room:
        # Slide down the three columns in small steps: the calm spot is rarely exactly on a named place.
        tops = range(0, max(1, round(area[3] - size[1]) + 1), STEP)
        boxes += [[position(f"top-{column}", size, area)[0], area[1] + top, *size] for column in COLUMNS for top in tops]
    return min(boxes, key=cost)


def compose(caption, folder, preset, area, busy=(), room=None):
    """Lines, exact box and style of one cue in canvas pixels."""
    looks = preset.get("looks")
    extra = [key for key in ("look", "place", "accent") if key in caption]
    require(looks or not extra, f"Caption {', '.join(extra)} needs looks in the theme")
    name = caption.get("look", "line")
    require(name in looks, f"Unknown caption look {name}. The theme has {', '.join(looks)}")
    look = looks[name]
    place = caption.get("place", look["place"])
    require(place in PLACES, f"Caption place is one of {', '.join(PLACES)}")
    frame = look.get("frame")
    pad_x, pad_y = frame["pad_px"] if frame else (0, 0)
    region = zone(preset, area)
    lean = math.sin(math.radians(abs(look.get("tilt", 0))))
    shadow = frame.get("shadow_px", 0) if frame else 0
    tallest = MAX_ROWS * look["accent_px"] + 2*pad_y
    rows = set_rows(caption, look, folder, preset, region[2] - 2*pad_x - shadow - math.ceil(lean * tallest))
    size = [round(max(row["width"] for row in rows) + 2*pad_x), round(sum(row["height"] for row in rows) + 2*pad_y)]
    # A tilted card and its shadow also stay inside the safe area.
    dx, dy = size[1]*lean/2, size[0]*lean/2
    region = [region[0] + dx, region[1] + dy, region[2] - 2*dx - shadow, region[3] - 2*dy - shadow]
    require(size[0] <= region[2] and size[1] <= region[3], "Caption does not fit the safe area. Shorten it")
    box = best_place(place, size, region, busy, room)
    style = dict(color=look["color"], accent=look["accent"], align=look["align"], tilt=look.get("tilt"),
                 outline=look.get("outline"), frame=frame)
    return dict(lines=[row["text"] for row in rows],
                look=dict(box=box, rows=[{k: v for k, v in row.items() if k != "width"} for row in rows],
                          **{k: v for k, v in style.items() if v is not None}))


def busy_boxes(folder, slot, preset):
    """What the reviewer marked on the opening frame: subjects to keep visible and destinations."""
    report = folder / "review.json"
    if not report.is_file():
        return []
    note = qa.read_json(folder, "review.json").get("frames", {}).get(slot, {})
    if not note.get("space") or not note.get("path"):
        return []
    with Image.open(qa.local(folder, note["path"])) as image:
        scale = preset["canvas"][0] / image.width, preset["canvas"][1] / image.height
        size = image.size
    marks = [*note["space"]["keep"].values()]
    for row in note["space"]["items"].values():
        marks += [row["box"], row["free"]]
    return [[v * scale[i % 2] for i, v in enumerate(measure.box(mark, size, slot))] for mark in marks]
