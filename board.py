"""Validate the single episode shot list without a renderer."""
from fractions import Fraction
import re

from PIL import ImageFont

import captions
import elements
import quality as qa
from quality import require
import settings
import typography
from workflow import topics


KINDS = {
    "real_motion": ("clip",),
    "real_still": ("still", "clip"),
    "diagram": ("graphic", "still"),
}


ANGLES = ("front", "three-quarter", "side", "rear", "low", "high", "overhead")
FRAMINGS = ("wide", "medium", "close", "detail")
MAX_RUN = 2
CALM_SHOTS = 1


def view(shot, shots):
    """The angle, framing and camera movement actually seen, including replays."""
    if "source" in shot:
        shot = next(s for s in shots if s["id"] == shot["source"])
    move = "locked"
    if shot["kind"] == "clip":
        move = shot["move"]["kind"]
    elif shot["kind"] == "still":
        move = shot["motion"]["kind"] if isinstance(shot["motion"], dict) else shot["motion"]
    return dict(angle=shot["angle"], framing=shot["framing"], move=move)


def check_direction(shot, originals, state):
    """Record the view, each destination and anything cut from the author's intent."""
    if "source" in shot:
        source = originals[shot["source"]]
        require(all(shot.get(k, source[k]) == source[k] for k in ("angle", "framing")),
                "A replay keeps the angle and framing of its source")
    else:
        require(shot["angle"] in ANGLES, "Expected angle: " + ", ".join(ANGLES))
        require(shot["framing"] in FRAMINGS, "Expected framing: " + ", ".join(FRAMINGS))
    cut = shot.get("simplified")
    require(cut is None or (isinstance(cut, dict) and all(qa.detail(cut.get(k)) for k in ("removed", "why"))),
            "simplified needs removed and why")
    before = state.get("board", {}).get(shot["id"], {})
    move = view(shot, [*originals.values(), shot])["move"]
    require(cut or not ((before.get("kind") == "clip" and shot["kind"] != "clip") or
                        (before.get("move", "locked") != "locked" and move == "locked")),
            f"SIMPLIFIED: the approved plan had {before.get('kind')} with {before.get('move')}. "
            "Restore it or tell the author in simplified what was removed and why")
    if shot["kind"] != "clip" or "source" in shot:
        return
    places = shot.get("places", [])
    require(isinstance(places, list) and all(isinstance(p, dict) and qa.detail(p.get("item"))
            and qa.detail(p.get("to")) for p in places), "Each of places needs item and to")
    require(len({p["item"] for p in places}) == len(places), "Name each item in places once")
    if shot["map"]["B"].strip():
        require(places, "State in places where each moving item ends")
    elif shot["map"]["D"].strip():
        require(places or qa.detail(shot.get("no_places")),
                "State in places where each new item lands, or explain no_places")


def check_variety(shots):
    views = [tuple(view(shot, shots).values()) for shot in shots]
    for index in range(MAX_RUN, len(views)):
        run = views[index-MAX_RUN:index+1]
        require(len(set(run)) > 1, ", ".join(s["id"] for s in shots[index-MAX_RUN:index+1]) +
                f": same {' + '.join(run[0])}. Use one combination for at most {MAX_RUN} shots in a row")
    require(len(views) < 4 or len(set(views)) >= 3,
            f"{len(views)} shots use {len(set(views))} combinations of angle, framing and move. Need at least 3")


def time(value):
    require(settings.number(value), "Expected finite seconds")
    return Fraction(str(value))


def frames(value, config):
    count = time(value) * config["output"]["fps"]
    # JSON decimals such as 1/30 may only be representable approximately.
    require(round(count) > 0 and abs(count - round(count)) < Fraction(1, 10**8),
            "on_screen must be positive and give whole frames")
    return round(count)


def playback(shot, original):
    return shot.get("playback", [{"from": shot.get("trim", original["trim"]),
                                  "to": original["seconds"], "rate": 1, "reverse": False}])


def check_playback(shot, original, config):
    spans = playback(shot, original)
    require(isinstance(spans, list) and spans, "Expected playback segments")
    total = 0
    for span in spans:
        a, b, rate = (time(span[key]) for key in ("from", "to", "rate"))
        require(0 <= a < b <= original["seconds"] and rate > 0, "Invalid playback range or rate")
        require(type(span["reverse"]) is bool, "Expected reverse flag")
        if span["reverse"]:
            require(original.get("reversible") is True, "Reverse requires verified reversible motion")
        total += (b - a) / rate
    require(abs(total - time(shot["on_screen"])) * config["output"]["fps"] < Fraction(1, 10**8),
            "Playback duration must match on_screen")


def caption_lines(text, font, preset):
    lines = []
    width = preset["box_px"][2]
    for paragraph in text.split("\n"):
        words = paragraph.split()
        require(words, "Empty caption line")
        line = ""
        for word in words:
            require(font.getlength(word) <= width, "Caption word exceeds box_px")
            candidate = (line + " " + word).strip()
            if font.getlength(candidate) > width:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    require(len(lines) <= preset["max_lines"], "Caption exceeds max_lines in box_px")
    return lines


def set_caption(caption, folder, config, face, busy=(), room=None):
    """Use the theme's looks. Older episodes keep the single caption panel."""
    font, preset = face
    if preset.get("looks") or any(key in caption for key in ("look", "place", "accent")):
        return captions.compose(caption, folder, preset, config["safe_area"], busy, room)
    return dict(lines=caption_lines(caption["text"], font, preset))


def caption_font(folder, config):
    preset = qa.read_json(folder, "style.json")["typography"]
    settings.check_canvas(config, preset)
    files, _ = typography.handoff(folder, preset)
    return ImageFont.truetype(files[0][0], preset["size_px"]), preset


def check_shot(shot, state, previous, originals, face, folder=None):
    config = state["config"]
    name = shot["id"]
    require(re.fullmatch(r"s[0-9]{2,}", name) and name not in originals, "Duplicate or invalid shot ID")
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]*", shot["block"]), "Invalid block")
    length = frames(shot["on_screen"], config)
    require(shot.get("transition", "cut") in ("cut", "fade", "page-flip"), "Invalid transition")
    require(isinstance(shot.get("overlays", []), list) and
            all(isinstance(v, dict) for v in shot.get("overlays", [])), "Invalid overlays")
    for overlay in shot.get("overlays", []):
        require(overlay["scene"] in ("Label", "Arrow", "Counter", "LineChart", "Compare")
                and isinstance(overlay["props"], dict), "Invalid overlay scene or props")
        require(0 <= time(overlay.get("from",0)) < time(overlay.get("to",shot["on_screen"]))
                <= time(shot["on_screen"]), "Invalid overlay timing")
    require(isinstance(shot["captions"], list), "Expected captions array")
    last = 0
    for caption in shot["captions"]:
        a, b = time(caption["from"]), time(caption["to"])
        require(last <= a < b <= time(shot["on_screen"]), "Caption range outside shot or overlapping")
        last = b
        text = caption["text"]
        require(isinstance(text, str) and re.search(r"[А-Яа-яІіЇїЄєҐґ]", text)
                and len(text.split()) <= config["captions"]["max_words"], "Invalid Ukrainian caption or word count")
        if face:
            placed = set_caption(caption, folder, config, face).get("look")
            require(shot["kind"] != "graphic" or not placed or placed["box"][1] >= face[1]["box_px"][1],
                    "A graphic reserves the lower caption area. Use a bottom place and a shorter caption")
    topics.validate(shot, state)
    kind = shot["kind"]
    shows = shot["shows"]
    require(shows in KINDS, "Expected shows: real_motion, real_still or diagram")
    require(kind in KINDS[shows], f"{shows} cannot use {kind}. Choose {' or '.join(KINDS[shows])}")
    require(qa.detail(shot["reason"]), "Explain the medium in reason")
    if kind == "graphic":
        require(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", shot["scene"]) and
                isinstance(shot["props"], dict), "Invalid scene or props")
        layers = shot.get("layers", [])
        require(isinstance(layers, list) and all(isinstance(v, str) for v in layers), "Expected layer IDs")
        return length
    if "source" in shot:
        original = originals.get(shot["source"])
        require(kind == "clip" and original and original["kind"] == "clip" and "source" not in original,
                "Expected an earlier original clip source")
        check_playback(shot, original, config)
        return length
    require(qa.detail(shot["frame"]) and shot["light"] in ("day", "night"), "Invalid frame or light")
    require(isinstance(shot["uses"], list) and all(isinstance(v, str) for v in shot["uses"]), "Invalid uses")
    qa.questions(shot)
    if kind == "still":
        motion = shot["motion"]
        require((motion.get("kind") if isinstance(motion, dict) else motion) in ("pan", "zoom", "push", "drift"),
                "Expected slow pan or zoom motion")
        require(not shot.get("end_image"), "Still requires a single frame")
        return length
    require(shot.get("start", "cut") in ("cut", "continue"), "Invalid start")
    if shot.get("start") == "continue":
        require(previous and previous.get("kind") == "clip" and "source" not in previous
                and not previous["map"]["D"].strip(), "Invalid continuation")
    require(shot["seconds"] in state["lengths"], "Unsupported model duration")
    require(0 <= time(shot["trim"]) < shot["seconds"], "Invalid trim")
    check_playback(shot, shot, config)
    require(settings.element_tables(state) or shot["risk"] in ("low", "medium", "high"), "Invalid risk")
    if shot.get("risk") == "high" and not settings.element_tables(state):
        require(qa.detail(shot.get("fallback")), "Missing fallback")
    end_image = shot.get("end_image", False)
    require(type(end_image) is bool and (not end_image or state["end_frame"]),
            "Unsupported end frame")
    require(qa.detail(shot["end"]), "Missing destination")
    living = settings.living(state)
    expected = qa.camera(shot, settings.motion_detail(state), living)
    require(shot["camera"] == expected, f"Inconsistent camera direction. Set camera to: {expected}")
    groups = shot["map"]
    require(set(groups) == set("ABCD") and all(isinstance(x, str) for x in groups.values()),
            "Expected strings for groups A-D")
    require(any(groups[k].strip() for k in "BCD"), "Missing action")
    if groups["D"].strip() and end_image:
        require(qa.detail(shot.get("transient_plan")), "Explain transient handling at the end")
    if settings.motion_detail(state):
        check_timing(shot, living)
    if living:
        require(elements.ukrainian(shot["move"].get("why")),
                "BASE_MOVE: say in move.why, in Ukrainian for the author, why this camera move is the base one "
                "for this scene, or why the camera stands still here")
        fixes = shot.get("fixes", [])
        require(isinstance(fixes, list) and all(qa.english(line) for line in fixes),
                "fixes is a list of English sentences: the author's remarks about the drawing of this shot")
    return length


# Words that say nothing about a particular shot.
HOLLOW = set("""about action after again already also and are begin begins being both clip continue continues
    does each every final first frame from further goes going happens have into its keep keeps last main more
    moment motion move movement moves next now only over same scene second seconds shot start starts still than
    that the their them then there these they thing things this through time until what when where which while
    whole will with""".split())


def words(text):
    return set(re.findall(r"[a-z]{3,}", text.lower())) - HOLLOW


def check_story(shot):
    """Three steps that each name something from the plan, and an ending that is a picture, not a motion."""
    beats = shot["beats"]
    require(len(beats) >= 3, "Add beats: at least three steps, how the action starts, how it develops and its result")
    plan = " ".join([*(shot["map"][key] for key in "BCD"), shot["camera"]])
    known, seen = words(plan), set()
    for beat in beats:
        text = elements.plain(beat["text"])
        require(words(text) & known,
                f"EMPTY_BEAT \"{beat['text']}\": name a thing from the map and say what it does in that interval")
        require(text not in seen, f"EMPTY_BEAT \"{beat['text']}\" is repeated. Each step says something new")
        seen.add(text)
    end = elements.plain(qa.clause(shot["end"]))
    for key in "BCD":
        motion = elements.plain(shot["map"][key])
        require(not motion or (end not in motion and qa.clause(motion) not in end),
                f"END_REPEATS_MOTION: end repeats map.{key}. Describe the final picture instead: "
                "where each thing rests and what has changed")


def check_timing(shot, living=False):
    """The generator gets the order of the action in seconds, what must stay the same and the final hold."""
    beats = shot.get("beats")
    require(isinstance(beats, list) and len(beats) >= 2 and all(isinstance(beat, dict) for beat in beats),
            "Add beats: at least two timed steps of the action, in seconds of the generated clip")
    cursor = Fraction(0)
    for beat in beats:
        require(settings.number(beat.get("from")) and settings.number(beat.get("to")),
                "Each beat needs from and to in seconds")
        start, stop = time(beat["from"]), time(beat["to"])
        require(start == cursor and start < stop, "Beats start at 0 and follow each other without gaps")
        require(qa.english(beat.get("text")), "Each beat needs English text: which thing does what in that interval")
        cursor = stop
    require(cursor == time(shot["seconds"]), f"Beats must end at {shot['seconds']} s, the length of the clip")
    keep = shot.get("keep", [])
    require(isinstance(keep, list) and all(qa.english(line) for line in keep),
            "keep is a list of English sentences about what stays the same")
    hold = shot.get("hold")
    require(hold is None or (settings.number(hold) and 0 < hold < shot["seconds"]),
            "hold is the number of still seconds at the end of the clip")
    if living:
        check_story(shot)


def validate(shots, state, folder=None):
    require(isinstance(shots, list) and shots, "Add shots to shots.json")
    config = state["config"]
    strict = settings.strict(state)
    missing = []
    for index, shot in enumerate(shots, 1):
        if isinstance(shot, dict):
            required = ("shows", "reason")
            if strict and "source" not in shot:
                required += ("angle", "framing")
            fields = [key for key in required if not shot.get(key)]
            if fields:
                missing.append(f"{shot.get('id', index)}: add {', '.join(fields)}")
    require(not missing, "Update shots.json in place. " + ". ".join(missing))
    if folder:
        typography.check_safe_area(qa.read_json(folder, "style.json")["typography"], config["safe_area"])
    fps = config["output"]["fps"]
    face = caption_font(folder, config) if folder and any(
        isinstance(sh, dict) and sh.get("captions") for sh in shots) else None
    originals, blocks, problems = {}, {}, []
    previous = None
    for index, shot in enumerate(shots):
        name = shot.get("id", index + 1) if isinstance(shot, dict) else index + 1
        try:
            count = check_shot(shot, state, previous, originals, face, folder)
            if strict:
                check_direction(shot, originals, state)
            living = settings.living(state)
            if elements.needed(shot) and (settings.element_tables(state) or "elements" in shot):
                elements.check(shot, settings.element_tables(state), living)
            if settings.element_tables(state):
                elements.check_subjects(shot, living)
            if living and shot["kind"] == "clip" and "source" not in shot:
                elements.check_events(shot)
            if settings.motion_detail(state) and shot["kind"] == "clip" and "source" not in shot:
                require(elements.risk(shot) != "high" or shot.get("keep"),
                        "High risk: carry each safeguard into keep, in English, so that the generator receives it")
            block = shot["block"]
            require(block not in blocks or previous["block"] == block, "Block must be contiguous")
            blocks[block] = blocks.get(block, 0) + count
            originals[name] = shot
            previous = shot
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            problems.append(f"{name}: {error}")
    require(not problems, "\n".join(problems))
    if strict:
        check_variety(shots)
    if settings.living(state) and state.get("genre") != "mood":
        calm = [shot["id"] for shot in shots if shot["kind"] == "clip" and "source" not in shot
                and not shot.get("events")]
        marks = {}
        for shot in shots:
            for key, plan in (shot.get("views") or {}).items():
                marks.setdefault(key, set()).add(isinstance(plan, dict) and plan.get("exact") is True)
        mixed = sorted(key for key, found in marks.items() if len(found) > 1)
        require(not mixed, f"EXACT_EVERYWHERE: {', '.join(mixed)} is exact in one shot and loose in another. "
                "An object the author marked exact is exact in every shot that shows it")
        require(len(calm) <= CALM_SHOTS,
                f"NO_EVENT: {', '.join(calm)} have no event. At most {CALM_SHOTS} clip of an episode may stay calm. "
                "Give the others an event")
    low, high = config["duration"]["block"]
    for key, count in blocks.items():
        require(low * fps <= count <= high * fps, f"{key}: block duration must be {low} to {high} s")
    total = sum(blocks.values())
    if state.get("duration") is not None:
        require(total == frames(state["duration"], config), f"Expected {state['duration']} s, got {total / fps:g} s")
    return total / fps
