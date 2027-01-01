"""The author's table of everything visible in a shot. The type of movement sets the risk."""
import re

from quality import detail, require

TYPES = {
    "split_merge": ("high", "поділ або злиття"),
    "turn_repeated": ("high", "обертання однакових деталей"),
    "many_contacts": ("high", "багато зіткнень"),
    "reveal": ("high", "відкривається новий бік"),
    "deform": ("high", "зміна форми"),
    "turn": ("medium", "обертання"),
    "travel": ("medium", "рух предмета"),
    "camera_move": ("medium", "рух камери"),
    "fluid": ("low", "рідина"),
    "smoke": ("low", "дим або пара"),
    "light": ("low", "світло"),
    "sway": ("low", "погойдування"),
    "static": ("low", "нерухоме"),
}
LEVELS = ("low", "medium", "high")
LEVELS_UK = dict(low="низький", medium="середній", high="високий")
ASK = "Чи всі елементи на місці, чи немає зайвих і чи є куди рухатися в указаному напрямку?"

# Each Ukrainian direction and the English words that carry it into the motion prompt.
DIRECTIONS = {
    r"вліво|ліворуч": r"\bleft",
    r"вправо|праворуч": r"\bright",
    r"[ув]гору": r"\b(up|upper|upward|upwards|top|ris|rose|climb|ascend|lift)",
    r"[ув]низ": r"\b(down|lower|bottom|fall|drop|sink|descend)",
    r"проти годинникової": r"\b(counter|anti)-?clockwise",
    r"(?<!проти )(?<!\w)за годинниковою": r"\bclockwise",
    r"до камери": r"\b(camera|viewer|toward|forward|closer|near)",
    r"від камери": r"\b(camera|viewer|away|back|recede|into the distance)",
    r"назовні|в усі боки": None,
    r"до центру|всередину": None,
}
CAMERA_ONLY = r"вперед|назад|навколо"
TURNS = ("turn", "turn_repeated")
IN_PLACE = ("light", "deform")


def ukrainian(value):
    return detail(value) and bool(re.search(r"[а-яіїєґ]", value, re.I))


def plain(text):
    return " ".join(text.split()).casefold()


def needed(shot):
    """Replays repeat their source and a coded graphic is exact, so neither needs a table."""
    return shot["kind"] in ("clip", "still") and "source" not in shot


def risk(shot):
    return max((TYPES[row["type"]][0] for row in shot["elements"]), key=LEVELS.index)


def check_heading(row, label):
    """The direction is what the viewer sees on screen, and the motion map must say the same."""
    heading, kind = row.get("direction"), row["type"]
    require(ukrainian(heading), f"{label}: add direction as seen on screen")
    found = [pattern for pattern in DIRECTIONS if re.search(pattern, heading, re.I)]
    if kind in TURNS:
        require(re.search("годинников", heading, re.I) and re.search("навколо", heading, re.I),
                f"{label}: a turn needs clockwise or counterclockwise and its axis in direction")
        require(kind != "turn_repeated" or re.search("перш|кромк", heading, re.I),
                f"{label}: name the edge that leads in direction")
    else:
        require(found or (row["group"] == "camera" and re.search(CAMERA_ONLY, heading, re.I))
                or (kind in IN_PLACE and "на місці" in heading.casefold()),
                f"{label}: movement without a direction. Say where it goes on screen")
    return found


def check_quote(row, source, found, label):
    quote = row.get("quote")
    require(detail(quote) and plain(quote) in plain(source), f"{label}: quote must be copied exactly from the plan")
    for pattern in found:
        english = DIRECTIONS[pattern]
        require(not english or re.search(english, quote, re.I),
                f"{label}: the quote does not say the same direction. Add it to the map and quote that part")


def check(shot, full=True):
    """Full also binds the plan's risk and fallback, which an older approved plan cannot change."""
    rows, clip = shot.get("elements"), shot["kind"] == "clip"
    require(isinstance(rows, list) and rows and all(isinstance(r, dict) for r in rows),
            "list every visible thing in elements")
    groups = {k: text for k, text in shot["map"].items() if text.strip()} if clip else {}
    move = shot["move"] if clip else shot["motion"]
    locked = isinstance(move, dict) and move.get("kind") == "locked"
    allowed = set("ABCD") | {"camera"} if clip else {"A", "camera"}
    for row in rows:
        label = str(row.get("name"))
        require(ukrainian(row.get("name")), f"{label}: name each element in Ukrainian")
        require(row.get("group") in allowed, f"{label}: expected group {', '.join(sorted(allowed))}")
        require(row.get("type") in TYPES, f"{label}: expected type {', '.join(TYPES)}")
        group, kind = row["group"], row["type"]
        if group == "camera":
            expected = ("static",) if locked else ("reveal",) if clip and move.get("coverage") == "multi-view" else (
                "camera_move", "reveal")
            require(kind in expected, f"{label}: this camera needs type {' or '.join(expected)}")
        else:
            require((kind == "static") == (group == "A"), f"{label}: group A is static and every other group moves")
            require(kind != "camera_move", f"{label}: camera_move belongs to group camera")
            require(not clip or group in groups, f"{label}: map.{group} is empty")
        if kind != "static":
            found = check_heading(row, label)
            if clip:
                check_quote(row, shot["camera"] if group == "camera" else groups[group], found, label)
        require("safeguard" not in row or ukrainian(row["safeguard"]), f"{label}: write safeguard in Ukrainian")
        require(TYPES[kind][0] != "high" or row.get("safeguard"), f"{label}: high risk needs a safeguard")
    require(len({plain(r["name"]) for r in rows}) == len(rows), "name each element once")
    have = [row["group"] for row in rows]
    lost = [group for group in groups if group not in have]
    require(not lost, f"map.{', map.'.join(lost)} has no element")
    require(have.count("camera") == 1, "describe the camera in one element")
    if not full:
        return
    level = risk(shot)
    require(shot.get("risk", level) == level, f"risk is {level}, set by the element types")
    require(level != "high" or ukrainian(shot.get("fallback")), "high risk needs a Ukrainian fallback")


def check_subjects(shot):
    for key, plan in (shot.get("views") or {}).items():
        if isinstance(plan, dict) and plan.get("complexity") == "complex":
            require(all(ukrainian(plan.get(k)) for k in ("name", "sides", "why")),
                    f"{key}: a complex object needs name, sides and why in Ukrainian")


def table(shot):
    """Four short columns. Still things share one row."""
    rows = []
    still = [r["name"] for r in shot["elements"] if r["group"] == "A"]
    for row in shot["elements"]:
        if row["group"] == "A":
            continue
        level, label = TYPES[row["type"]]
        motion = "на місці" if row["type"] == "static" else row["direction"]
        if row["group"] == "D":
            motion += " (з’явиться в русі, на кадрі ще немає)"
        rows.append([row["name"], motion, f"{LEVELS_UK[level]} · {label}", row.get("safeguard", "—")])
    if still:
        rows.append([", ".join(still), "нерухоме", LEVELS_UK["low"], "—"])
    return rows


def describe(shot):
    level = risk(shot)
    result = dict(risk=LEVELS_UK[level], elements=table(shot))
    return dict(result, fallback=shot["fallback"]) if level == "high" and shot.get("fallback") else result


def subjects(shots):
    """Complex objects with every shot that shows them."""
    found = {}
    for shot in shots:
        for key, plan in (shot.get("views") or {}).items():
            if plan.get("complexity") == "complex" and plan.get("name"):
                row = found.setdefault(key, dict(name=plan["name"], shots=[], sides=[], why=plan["why"]))
                row["shots"].append(shot["id"])
                if plan["sides"] not in row["sides"]:
                    row["sides"].append(plan["sides"])
    return list(found.values())


def lines(name, info):
    cell = lambda value: " ".join(value.split()).replace("|", r"\|")
    result = ["", f"{name} · ризик {info['risk']}", "", "| Елемент | Рух і напрямок | Ризик | Страховка |", "|---|---|---|---|"]
    result.extend("| " + " | ".join(map(cell, row)) + " |" for row in info["elements"])
    if info.get("fallback"):
        result.extend(["", "Запасний варіант: " + info["fallback"]])
    return result
