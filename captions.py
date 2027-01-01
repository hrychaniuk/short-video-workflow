"""Set captions in the looks of the episode theme. The agent hints a place, the code finds the exact box."""
import math
import re

from PIL import Image, ImageFont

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


def best_place(hint, size, area, busy):
    """Keep the hinted place when it is clear. Otherwise take the nearest place that covers the least."""
    start = position(hint, size, area)
    def cost(place):
        box = position(place, size, area)
        return sum(shared(box, other) for other in busy), abs(box[0]-start[0]) + abs(box[1]-start[1])
    return position(min(PLACES, key=cost), size, area)


def compose(caption, folder, preset, area, busy=()):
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
    box = best_place(place, size, region, busy)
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
