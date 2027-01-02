"""Evidence and local asset checks shared by planning, approval and export."""
import hashlib
import continuity
import settings
import json
import re
from datetime import datetime, timezone
from pathlib import Path

MODES = ("guided", "assisted", "autonomous")
CREATIVE = {
    "opening": "major", "silent_read": "major", "variety": "major", "motion": "major",
    "necessity": "major", "surprise": "major", "ending": "major", "medium": "critical",
}
MOVES = {"push": "Push in", "pull": "Pull back", "pan": "Pan", "tilt": "Tilt",
         "track": "Track", "orbit": "Orbit", "reverse": "Reverse angle", "rise": "Rise"}
FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def detail(value):
    return isinstance(value, str) and len(value.strip()) >= 3


def digest(data):
    return hashlib.sha256(data).hexdigest()


def local(base, name):
    require(isinstance(name, str) and name and not Path(name).is_absolute()
            and ".." not in Path(name).parts, f"Invalid local path {name!r}")
    path = base / name
    require(path.resolve().is_relative_to(base.resolve()) and path.is_file(), f"Missing local file {name}")
    return path


def decode(path, frame=True, config=None):
    try:
        from PIL import Image
    except ImportError as err:
        raise ValueError("Install requirements.txt and use the project environment") from err
    try:
        with Image.open(path) as image:
            require(image.format == FORMATS.get(path.suffix.lower()), f"Wrong format {path.name}")
            require(getattr(image, "n_frames", 1) == 1, f"Expected one still {path.name}")
            w, h = image.size
            if frame:
                if config is None:
                    config = settings.episode(path.parent.parent)["config"]
                output, minimum = config["output"], config["images"]["min_width"]
                require(w >= minimum and abs(output["height"] * w - output["width"] * h) <= output["height"],
                        f"Expected {settings.ratio(config)} and width >={minimum} for {path.name}")
            image.verify()
        with Image.open(path) as image:
            image.load()
            return digest(image.convert("RGBA").tobytes())
    except (OSError, SyntaxError, Image.DecompressionBombError) as err:
        raise ValueError(f"Cannot decode {path.name}") from err


def read_json(folder, name):
    return json.loads(local(folder, name).read_text(encoding="utf8"))


def check_layer(folder, item):
    from PIL import Image
    path = local(folder, item["path"])
    require(path.suffix.lower() == ".png" and item["path"].startswith("media/"), "Expected local layer PNG")
    with Image.open(path) as image:
        require(image.format == "PNG" and "A" in image.getbands(), "Layer needs a real alpha channel")
        alpha = image.getchannel("A")
        w, h = image.size
        require(alpha.getbbox() and all(alpha.getpixel((x, y)) == 0 for x in (0, w-1) for y in (0, h-1)),
                "Layer needs visible content and transparent corners")
        for key in ("anchor", "pivot"):
            point = item.get(key)
            require(isinstance(point, list) and len(point) == 2 and all(settings.number(v) for v in point),
                    f"Expected {key} in pixels")
    return digest(path.read_bytes())


def references(root, folder, shots, strict=True, marked=False, waiting=None):
    """Resolve only requested IDs. Episode-local cards can override shared examples.

    Marked asks for masters only where the author marked a subject exact. Waiting collects, per shot,
    the master that is still missing, so that one shot never holds back the others."""
    manifest = folder / "refs.json"
    records = json.loads(local(folder, "refs.json").read_text(encoding="utf8")) if manifest.exists() else {}
    style = json.loads(local(folder, "style.json").read_text(encoding="utf8"))
    result = {}
    drawn = [dict({"move": {"kind": "locked"}, "end_image": False}, **shot) for shot in shots
             if shot.get("kind") != "graphic" and "source" not in shot]
    layers = {key for shot in shots for key in shot.get("layers", [])}
    subjects = {key for shot in drawn for key in shot["uses"]}
    require(not layers.intersection(subjects), "Layers and subject references need distinct IDs")
    for key in sorted(subjects | layers):
        require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", key), f"Bad reference ID {key}")
        if key in layers:
            item = records.get(key)
            if not strict:
                result[key] = item or "UNKNOWN_REF"
                continue
            require(isinstance(item, dict) and item.get("role") == "layer", f"Missing layer {key}")
            result[key] = dict(item, sha256=check_layer(folder, item))
            continue
        cards = [p for kind in ("objects", "characters", "motion")
                 if (p := root / "library" / kind / (key + ".md")).is_file()]
        item = records.get(key)
        private = root / "library/private" / (key + ".json")
        if item is None and private.is_file():
            saved = local(root / "library/private", private.name)
            item = json.loads(saved.read_text(encoding="utf8"))[key]
        if item is None and len(cards) == 1:
            card = local(root / "library", str(cards[0].relative_to(root / "library")))
            item = {"description": card.read_text(encoding="utf8"), "role": "motion"
                    if card.parent.name == "motion" else "subject"}
        if item is None and not strict:
            result[key] = "UNKNOWN_REF"
            continue
        require(isinstance(item, dict) and detail(item.get("description")), f"UNKNOWN_REF {key}")
        require(item.get("role") in ("style", "pose", "geometry", "subject", "motion"), f"Bad role {key}")
        result[key] = dict(item)
    if drawn and style.get("anchor"):
        result["@style"] = dict(role="style", path=style["anchor"])
    inspected = {}

    def inspect_file(name):
        require(isinstance(name, str) and name.startswith(("media/", "library/")), f"Bad reference path {name}")
        if name not in inspected:
            path = local(root if name.startswith("library/") else folder, name)
            decode(path, frame=False)
            inspected[name] = digest(path.read_bytes())
        return inspected[name]

    if not strict:
        return result
    for key, item in result.items():
        if not isinstance(item, dict):
            continue
        name = item.get("path")
        if name:
            item["sha256"] = inspect_file(name)
        elif not (item["role"] == "subject" and item.get("views")):
            require(not item.get("required") and item["role"] not in ("geometry", "pose", "style"),
                    f"NO_REF {key}")
    masters = continuity.resolve(drawn, result, inspect_file, marked, waiting)
    if masters:
        result["@masters"] = masters
        result["@files"] = inspected
    return result


def english(value):
    return detail(value) and not re.search(r"[\u0400-\u04ff]", value)


def clause(text):
    return text.strip().rstrip(". ")


def camera(shot, detailed=False, gentle=False):
    """The exact camera line. Detailed is for episodes that prove what each move brings into view.

    Gentle lets a small orbit pass on the start image alone and asks a drawn end for a wider one."""
    move = shot.get("move", {})
    kind = move.get("kind")
    if kind == "locked":
        return "Locked."
    require(kind in MOVES, f"{shot['id']}: specify move.kind")
    require(all(detail(move.get(k)) for k in ("direction", "target", "basis")),
            f"{shot['id']}: document direction, target and coverage basis")
    if detailed:
        return camera_route(shot, move, kind, gentle)
    allowed = ("visible-only", "multi-view") if kind in ("push", "pull", "pan", "tilt") else ("multi-view",)
    require(move.get("coverage") in allowed, f"{shot['id']}: unsupported view, need {allowed}")
    return f"{MOVES[kind]} {move['direction']} to {move['target']}."


# What proves the part of the scene that a move brings into view. Only a push stays inside the start image.
PROOF = {
    "push": ("visible-only", "multi-view"),
    "pan": ("background", "end-frame", "multi-view"),
    "tilt": ("background", "end-frame", "multi-view"),
    "pull": ("end-frame",),
    "track": ("multi-view",),
    "rise": ("multi-view",),
    "orbit": ("multi-view",),
    "reverse": ("multi-view",),
}
OPEN_ARC = 90
# Up to this arc an orbit shows almost nothing that the start image lacks.
SMALL_ARC = 20


def camera_route(shot, move, kind, gentle=False):
    """Refuse a move whose destination nobody has seen, then describe the whole route for the generator."""
    name, proof = shot["id"], move.get("coverage")
    allowed, arc = PROOF[kind], move.get("arc_deg")
    if kind == "orbit" and gentle:
        small = settings.number(arc) and 0 < arc <= SMALL_ARC
        allowed = ("visible-only",) if small else ("end-frame", "multi-view")
    require(proof in allowed,
            f"{name}: UNSEEN_VIEW a {kind} needs coverage {' or '.join(allowed)}. Every move except a push"
            + (f" or an orbit of up to {SMALL_ARC} degrees" if gentle else "") + " brings something new into view")
    drawn_end = shot.get("end_image") is True
    if proof == "end-frame":
        require(drawn_end, f"{name}: UNSEEN_VIEW coverage end-frame needs end_image true, so the destination "
                "is drawn and approved. Or plan a push from the wide view and replay it reversed")
    elif proof == "background":
        enters = move.get("enters")
        require(detail(enters) and re.search(r"[а-яіїєґ]", enters, re.I),
                f"{name}: UNSEEN_VIEW say in move.enters, in Ukrainian, what Flow will draw beyond the frame edge")
    elif proof == "multi-view":
        plan = (shot.get("views") or {}).get(move.get("around"))
        route = plan.get("route") if isinstance(plan, dict) else None
        require(move.get("around") in shot.get("uses", []) and isinstance(route, list) and len(route) >= 3
                and plan.get("change") == "viewpoint" and (not gentle or plan.get("exact") is True),
                f"{name}: UNSEEN_VIEW name in move.around the subject from uses whose masters cover the route. "
                "Its views need change viewpoint and at least three master views"
                + (", and the author marks it exact. " if gentle else ". ") +
                "Without them get the reference first or simplify the move")
    line = f"{MOVES[kind]} {clause(move['direction'])} to {clause(move['target'])}"
    if kind == "orbit":
        require(settings.number(arc) and 0 < arc <= 360, f"{name}: give the orbit arc in move.arc_deg, 1 to 360")
        require(arc <= OPEN_ARC or drawn_end,
                f"{name}: UNSEEN_VIEW an orbit above {OPEN_ARC} degrees needs end_image true. "
                "Draw the far view or shorten the arc")
        line += f", an arc of {arc:g} degrees with the subject centered"
    require(kind != "reverse" or drawn_end,
            f"{name}: UNSEEN_VIEW a reverse angle needs end_image true. Draw the opposite view or use a cut")
    for key, lead in (("height", ", "), ("passes", ", passing ")):
        if key in move:
            require(english(move[key]), f"{name}: move.{key} needs English text")
            line += lead + clause(move[key])
    require(english(move.get("from")) and english(move.get("ends_on")),
            f"{name}: describe the opening view in move.from and the final framing in move.ends_on, in English")
    return f"Opens on {clause(move['from'])}. {line}. Ends on {clause(move['ends_on'])}."


def questions(shot):
    planned = shot.get("checks")
    require(isinstance(planned, dict) and planned and
            all(detail(q) and level in ("critical", "major", "cosmetic") for q, level in planned.items())
            and "critical" in planned.values(), f"{shot['id']}: plan critical visual checks")
    return planned


def assess(note, planned, label):
    require(isinstance(note, dict) and note.get("verdict") == "pass", f"{label}: require passing verdict")
    require(note.get("reviewer") in ("independent", "self"), f"{label}: disclose reviewer")
    answers = note.get("answers")
    require(isinstance(answers, dict) and set(answers) == set(planned), f"{label}: answer all planned checks")
    for q, level in planned.items():
        row = answers[q]
        require(isinstance(row, dict) and row.get("answer") in ("yes", "no", "unsure")
                and detail(row.get("seen")), f"{label}: missing evidence for {q}")
        if row["answer"] != "yes":
            require(level == "cosmetic" and detail(row.get("accepted_reason")),
                    f"{label}: unresolved {level} check {q}")


CAMERA_WORDS = "push|pull|pan|tilt|track|orbit|reverse|rise|zoom|drift|lock"
NAMED = {
    "move": (rf"\bcamera\s+({CAMERA_WORDS})\w*", rf"\b({CAMERA_WORDS})\w*[- ](?:shot|camera|move)\b"),
    "angle": (r"\b(front|three-quarter|side|rear|low|high|overhead)[- ](?:angle|view|shot)\b",),
    "framing": (r"\b(wide|medium|close|detail)[- ](?:shot|up|framing|view)\b",),
}


def cited(shot, seen, field):
    """Read a cited field. The effective view also covers stills, graphics and replays."""
    if field in seen:
        return seen[field]
    value = shot
    for part in field.split("."):
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def check_cites(name, row, shots, views):
    """Claims about the plan must match shots.json, both as cited fields and in prose."""
    cites = row.get("cites")
    require(isinstance(cites, dict) and cites and all(isinstance(v, dict) and v for v in cites.values()),
            f"{name}: cite plan fields as cites {{shot: {{field: value}}}}")
    by_id = {shot["id"]: shot for shot in shots}
    for sid, fields in cites.items():
        require(sid in by_id, f"{name}: {sid} is not in shots.json")
        for field, claim in fields.items():
            try:
                actual = cited(by_id[sid], views[sid], field)
            except (KeyError, IndexError, ValueError, TypeError) as error:
                raise ValueError(f"{name}: {sid} has no field {field}") from error
            quoted = (field not in views[sid] and isinstance(actual, str) and detail(claim) and claim in actual)
            require(quoted or (claim == actual and type(claim) is type(actual)),
                    f"{name}: {sid}.{field} is {actual!r} in the plan, the review says {claim!r}")
    for field, patterns in NAMED.items():
        for pattern in patterns:
            for word in re.findall(pattern, row["seen"].lower()):
                word = "locked" if word == "lock" else word
                require(any(views[sid][field] == word for sid in cites),
                        f"{name}: the text names {field} {word}, absent from the cited shots")
    used = {field for fields in cites.values() for field in fields}
    for field in {"variety": ("angle", "move"), "motion": ("move",)}.get(name, ()):
        require(field in used, f"{name}: cite {field}")


def assess_creative(note, brief, shots, plan=None, views=None):
    """Plan is the digest of the reviewed shots. Episodes before rules 2 pass none."""
    require(plan is None or note.get("plan") == plan,
            "STALE_REVIEW: creative.json is older than the plan. Review shots.json again and record plan " + str(plan))
    require("medium" in note.get("answers", {}), "Add answers.medium to creative.json with a brief quote and shot IDs")
    assess(note, CREATIVE, "creative")
    seen = note["answers"]["medium"]["seen"]
    quotes = re.findall(r'"([^"]+)"|«([^»]+)»|“([^”]+)”', seen)
    require(any(q.strip() and q.strip() in brief for match in quotes for q in match),
            "medium: quote the author's words from idea.md")
    ids = set(re.findall(r"\bs[0-9]{2,}\b", seen))
    require(ids and ids <= {sh["id"] for sh in shots}, "medium: name the relevant shot IDs from shots.json")
    if plan is not None:
        for name, row in note["answers"].items():
            check_cites(name, row, shots, views)


def decision(state, stage, actor, words):
    mode = state["mode"]
    human = mode == "guided" or (mode == "assisted" and stage in ("story", "look", "board", "draft", "final"))
    require(mode in MODES and actor in ("user", "agent"), "Unknown mode or actor")
    require(not human or actor == "user", f"{stage}: user approval required")
    require(isinstance(words, str) and words.strip(), "Record exact user words or agent rationale")
    return dict(by=actor, words=words, mode=mode, at=datetime.now(timezone.utc).isoformat())


def compare_prompt(shot, text, expected):
    require(not re.search(r"[\u0400-\u04ff]", text), f"{shot['id']}: English motion prompt required")
    require(text.strip() == expected.strip(),
            f"ALERT {shot['id']}: motion fields differ from plan. Rebuild the prompt.")
