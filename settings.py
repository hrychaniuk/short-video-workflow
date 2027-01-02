"""Resolve once at creation. Never merge a live root file into a running episode."""
import json
import math

FIELDS = {
    "schema": int,
    "output": dict(width=int, height=int, fps=int, codec=str),
    "draft": dict(scale=float, placeholder_label=str),
    "safe_area": dict(top=float, bottom=float, right=float),
    "captions": dict(language=str, max_words=int),
    "duration": dict(default=float, single_clip=float, usual=list, block=list),
    "images": dict(min_width=int),
    "corrections": dict(max_per_item=int),
    "audio": dict(music_db=float, music_under_voice_db=float, clip_audio=bool),
    "defaults": dict(mode=str, style=str, model=str, genre=str, topic=str),
}


# Episodes record the rules they started with. Later gates never reopen earlier work.
RULES = 6


def strict(state):
    return state.get("rules", 1) >= 2


def element_tables(state):
    """Every visible thing is listed before approval. Optional in older episodes."""
    return state.get("rules", 1) >= 3


def motion_detail(state):
    """A camera move proves what it brings into view, and the clip prompt carries timed beats."""
    return state.get("rules", 1) >= 4


def look_first(state):
    """The references lead the look: the author approves their analysis before any sketch, and the code composes the sketch request."""
    return state.get("rules", 1) >= 6


def living(state):
    """Every shot carries an event, the author's references stay at the start, masters follow the author's mark."""
    return state.get("rules", 1) >= 5


def author_images(state):
    """The author judges pictures by default, so no paid inspection runs. Text checks are separate."""
    return strict(state) and state.get("image_review", "author") == "author"


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def merge(target, data, source, origins, fields=FIELDS, prefix=""):
    if not isinstance(data, dict):
        raise ValueError(f"Expected object in {source} at {prefix}")
    for key, value in data.items():
        path = prefix + key
        if key not in fields:
            raise ValueError(f"Unknown configuration field {path}")
        kind = fields[key]
        if isinstance(kind, dict):
            merge(target.setdefault(key, {}), value, source, origins, kind, path + ".")
            continue
        if kind is float:
            valid = number(value)
        elif kind is list:
            valid = (isinstance(value, list) and len(value) == 2 and
                     all(number(n) for n in value) and 0 < value[0] <= value[1])
        else:
            valid = type(value) is kind and (kind is not str or value.strip())
        if not valid:
            raise ValueError(f"Invalid configuration value for {path}")
        target[key] = value
        origins[path] = source


def validate(data):
    merge({}, data, "config", {})
    for group, fields in FIELDS.items():
        if group not in data or (isinstance(fields, dict) and data[group].keys() != fields.keys()):
            raise ValueError(f"Incomplete configuration: {group}")
    out, area = data["output"], data["safe_area"]
    if data["schema"] != 2 or data["captions"]["language"] != "uk":
        raise ValueError("Unsupported schema or caption language")
    if (min(out["width"], out["height"], out["fps"], data["images"]["min_width"],
            data["captions"]["max_words"], data["duration"]["default"], data["duration"]["single_clip"]) <= 0
            or data["corrections"]["max_per_item"] < 0 or not 0 < data["draft"]["scale"] <= 1):
        raise ValueError("Invalid size, duration, frame rate, scale or limit")
    if any(not 0 <= v < 1 for v in area.values()) or area["top"] + area["bottom"] >= 1:
        raise ValueError("Invalid safe area")
    if data["defaults"]["genre"] not in ("explainer", "story", "mood", "experiment"):
        raise ValueError("Invalid genre")
    return data


def resolve(root, overrides=None, **flags):
    data, origins = {}, {}
    merge(data, json.loads((root / "config.json").read_text(encoding="utf8")), "config.json", origins)
    validate(data)
    if overrides is not None:
        merge(data, overrides, "episode", origins)
    for key, value in flags.items():
        if value is not None:
            merge(data, {"defaults": {key: value}}, "--" + key, origins)
    return validate(data), origins


def ratio(config):
    out = config["output"]
    w, h = out["width"], out["height"]
    divisor = math.gcd(w, h)
    return f"{w // divisor}:{h // divisor}"


def episode(folder):
    doc = json.loads((folder / "state.json").read_text(encoding="utf8"))
    if doc.get("schema") != 2:
        raise ValueError("Legacy episode. Schema 2 required. Original preserved. Create a new episode ID.")
    validate(doc["config"])
    return doc


def describe(state):
    for path, source in state["origins"].items():
        value = state["config"]
        for key in path.split("."):
            value = value[key]
        yield f"{path} = {json.dumps(value, ensure_ascii=False)}  [{source}]"


def check_canvas(config, preset):
    w, h = preset["canvas"]
    out = config["output"]
    if w * out["height"] != h * out["width"]:
        raise ValueError(f"Separate caption preset required for {ratio(config)}")
