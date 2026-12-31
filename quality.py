"""Evidence and local asset checks shared by planning, approval and export."""
import hashlib
import continuity
import settings
import json
import re
from datetime import datetime, timezone
from pathlib import Path

MODES = ("guided", "assisted", "autonomous")
CREATIVE = ("opening", "silent_read", "variety", "motion", "necessity", "surprise", "ending")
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


def references(root, folder, shots, strict=True):
    """Resolve only requested IDs. Episode-local cards can override shared examples."""
    manifest = folder / "refs.json"
    records = json.loads(local(folder, "refs.json").read_text(encoding="utf8")) if manifest.exists() else {}
    style = json.loads(local(folder, "style.json").read_text(encoding="utf8"))
    result = {}
    for key in sorted({item for shot in shots for item in shot["uses"]}):
        require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", key), f"Bad reference ID {key}")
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
    if style.get("anchor"):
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
    masters = continuity.resolve(shots, result, inspect_file)
    if masters:
        result["@masters"] = masters
        result["@files"] = inspected
    return result


def camera(shot):
    move = shot.get("move", {})
    kind = move.get("kind")
    if kind == "locked":
        return "Locked."
    require(kind in MOVES, f"{shot['id']}: specify move.kind")
    require(all(detail(move.get(k)) for k in ("direction", "target", "basis")),
            f"{shot['id']}: document direction, target and coverage basis")
    allowed = ("visible-only", "multi-view") if kind in ("push", "pull", "pan", "tilt") else ("multi-view",)
    require(move.get("coverage") in allowed, f"{shot['id']}: unsupported view, need {allowed}")
    return f"{MOVES[kind]} {move['direction']} to {move['target']}."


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


def decision(state, stage, actor, words):
    mode = state["mode"]
    human = mode == "guided" or (mode == "assisted" and stage == "board")
    require(mode in MODES and actor in ("user", "agent"), "Unknown mode or actor")
    require(not human or actor == "user", f"{stage}: user approval required")
    require(isinstance(words, str) and words.strip(), "Record exact user words or agent rationale")
    return dict(by=actor, words=words, mode=mode, at=datetime.now(timezone.utc).isoformat())


def plan_digest(root, folder, shots, state, cards=None):
    files = {}
    for name in ("idea.md", "facts.md", "concepts.md", "board.md", "style.json", "creative.json"):
        body = local(folder, name).read_bytes()
        if name == "idea.md":
            require(body.strip(), "Empty idea.md")
        elif name.endswith(".md"):
            require(any(detail(line) for line in body.decode().splitlines() if not line.lstrip().startswith("#")),
                    f"Empty {name}")
        files[name] = digest(body)
    creative = json.loads((folder / "creative.json").read_text(encoding="utf8"))
    assess(creative, {k: "major" for k in CREATIVE}, "creative")
    config = {k: state.get(k) for k in ("mode", "topic", "model", "lengths", "duration", "end_frame", "genre")}
    content = [{k: v for k, v in shot.items() if k != "video_prompt"} for shot in shots]
    payload = [config, files, content, references(root, folder, shots) if cards is None else cards]
    return digest(json.dumps(payload, sort_keys=True).encode())


def compare_prompt(shot, text, expected):
    require(not re.search(r"[\u0400-\u04ff]", text), f"{shot['id']}: English motion prompt required")
    require(text.strip() == expected.strip(),
            f"ALERT {shot['id']}: motion fields differ from plan. Rebuild the prompt.")
