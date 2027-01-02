"""Derive the next action from episode files. Only explicit decisions write state."""
import json
import re
from pathlib import Path

from PIL import Image

import captions
import continuity
import elements
import measure
import quality as qa
from quality import require, read_json
from board import frames, validate, view
import settings
from workflow import topics


def save(path, data):
    require(not path.is_symlink(), f"Invalid output {path}")
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8")


def fingerprint(*values):
    return qa.digest(json.dumps(values, sort_keys=True, allow_nan=False).encode())


def file_hash(folder, name):
    return qa.digest(qa.local(folder, name).read_bytes())


def story_hash(folder):
    files = ["idea.md", "facts.md", "concepts.md"]
    for name in files:
        lines = qa.local(folder, name).read_text(encoding="utf8").splitlines()
        require(any(line.strip() and not line.lstrip().startswith("#") for line in lines), f"Empty {name}")
    return fingerprint(*(file_hash(folder, name) for name in files))


def planned(shot, state=None):
    """The motion prompt path is written after approval. A table added to an older episode reopens nothing."""
    skip = {"video_prompt"} if state is None or settings.element_tables(state) else {"video_prompt", "elements"}
    if state is not None and settings.living(state):
        # A remark about the drawing of one frame reopens that frame, never the board.
        skip = skip | {"fixes"}
    return {k: v for k, v in shot.items() if k not in skip}


def plan_digest(shots, state=None):
    """The whole ordered plan."""
    return fingerprint([planned(shot, state) for shot in shots])


def plan_hashes(folder, shots, state):
    validate(shots, state, folder)
    creative = read_json(folder, "creative.json")
    extra = ((plan_digest(shots, state), {shot["id"]: view(shot, shots) for shot in shots})
             if settings.strict(state) else ())
    qa.assess_creative(creative, qa.local(folder, "idea.md").read_text(encoding="utf8"), shots, *extra)
    hashes = {}
    for index, shot in enumerate(shots):
        key = shot["id"]
        prefix = (index, state["topic"], state["mode"])
        content = planned(shot, state)
        hashes[key] = fingerprint(*prefix, content)
    return hashes


SHEET_SHOTS = 6


def sketch_sheets(folder, shots):
    """Name the next version of each storyboard sheet, up to six shots per sheet."""
    for number, first in enumerate(range(0, len(shots), SHEET_SHOTS), 1):
        slot = f"sheet-{number:02}"
        yield dict(slot=slot, path=next_path(folder, "sketches", slot, ".png"),
                   shots=[shot["id"] for shot in shots[first:first+SHEET_SHOTS]])


def record_sketch(root, folder, shots, state, keep=None):
    """Bind sheets to this exact plan. Keep holds the author's words for reusing an approved sheet."""
    require(settings.strict(state), "This episode started before storyboard sketches")
    require(state.get("story", {}).get("sha256") == story_hash(folder), "Accept story first")
    check_look(root, folder, state)
    require(look_approved(folder, state), "The author approves the look before any sketch. Run next")
    plan_hashes(folder, shots, state)
    plan = plan_digest(shots, state)
    used = state.setdefault("sketches_used", {})
    kept = None
    if keep is not None:
        if not qa.detail(keep):
            require(settings.living(state), "Record the author's words about keeping the sketch")
            keep = "The plan changed and shows the same shots"
        # The sheet the author has seen, even when a newer file was drawn and set aside.
        kept = bound_sketch(folder, shots, state)
        require(kept, "Keep only an approved sheet with the same shots" if not settings.living(state) else
                "Nothing to keep: no sheet is bound to these shots. Draw the sketch")
        rows = {tuple(row["shots"]): row for row in kept["sheets"]}
    sheets = []
    for sheet in sketch_sheets(folder, shots):
        if kept:
            row = rows[tuple(sheet["shots"])]
            path, pixels = row["path"], row["pixels"]
        else:
            path = latest(folder, "sketches", sheet["slot"], qa.FORMATS)
            require(path, f"Draw {sheet['path']} with {', '.join(sheet['shots'])}")
            pixels = qa.decode(qa.local(folder, path), frame=False)
            require(used.get(pixels) in (None, plan), f"{path} was drawn for another plan. Draw a new sketch")
            if settings.look_first(state):
                check_sketch_request(folder, shots, state, sheet, path)
        require(pixels not in {row["pixels"] for row in sheets}, f"{path} repeats another sheet")
        sheets.append(dict(path=path, sha256=file_hash(folder, path), pixels=pixels, shots=sheet["shots"]))
    panels = kept_panels(folder, shots, kept) if kept else None
    panels = panels or cut_panels(folder, shots, sheets)
    used.update({row["pixels"]: plan for row in sheets})
    state["sketch"] = dict(plan=plan, sheets=sheets, panels=panels, **({"kept": keep} if keep is not None else {}),
                           **({"look": look_hash(folder, state)} if settings.look_first(state) else {}))
    save(folder / "state.json", state)
    return [row["path"] for row in sheets]


def bound_sketch(folder, shots, state):
    """The sketch record to keep when the plan changes and still shows the same shots.

    From rules 5 it is the sheet last bound, which the author has seen even before the first board approval.
    Otherwise, and in older episodes, it is the sheet of the approved board."""
    records = [state.get("board_sketch", {}).get("sketch")]
    if settings.living(state):
        records.insert(0, state.get("sketch"))
    for record in records:
        rows = {tuple(row["shots"]): row for row in (record or {}).get("sheets", [])}
        if settings.look_first(state) and rows and record.get("look") != look_hash(folder, state):
            # The sheet carries the look, so a sheet drawn for another look cannot stay.
            continue
        if rows and all((row := rows.get(tuple(sheet["shots"]))) and (folder / row["path"]).is_file()
                        and file_hash(folder, row["path"]) == row["sha256"]
                        for sheet in sketch_sheets(folder, shots)):
            return record
    return None


def kept_panels(folder, shots, record):
    """The panels already cut from the kept sheet, untouched by the marks of a sheet drawn later."""
    panels = record.get("panels", {})
    whole = all((row := panels.get(shot["id"])) and (folder / row["path"]).is_file()
                and file_hash(folder, row["path"]) == row["sha256"] for shot in shots)
    return {shot["id"]: panels[shot["id"]] for shot in shots} if whole else None


def keepable(folder, shots, state):
    """The bound sheet stays while the plan still has the same shots in the same order."""
    return bool(bound_sketch(folder, shots, state))


def cut_panels(folder, shots, sheets):
    """Cut out one drawn panel for every shot of the video. Boxes come from sketches/panels.json."""
    require((folder / "sketches/panels.json").is_file(), "Mark every panel in sketches/panels.json")
    boxes = read_json(folder, "sketches/panels.json")
    require(isinstance(boxes, dict), "Invalid sketches/panels.json")
    missing = [shot["id"] for shot in shots if shot["id"] not in boxes]
    require(not missing, f"The sketch must show every shot. No panel for {', '.join(missing)}")
    panels = {}
    for sheet in sheets:
        with Image.open(qa.local(folder, sheet["path"])) as source:
            picture = source.convert("RGB")
        areas = {}
        for name in sheet["shots"]:
            x, y, w, h = area = [round(v) for v in measure.box(boxes.get(name), picture.size, f"Panel {name}")]
            clash = next((n for n, other in areas.items() if measure.overlap(area, other)), None)
            require(not clash, f"Panel {name} overlaps {clash}")
            areas[name] = area
            part = picture.crop((x, y, x+w, y+h))
            require(any(low != high for low, high in part.getextrema()), f"Panel {name} is empty. Draw this shot")
            path = f"sketches/panel-{name}-{qa.digest(part.tobytes() + bytes(str(part.size), 'ascii'))[:12]}.png"
            require(not (folder / path).is_symlink(), f"Invalid {path}")
            part.save(folder / path)
            panels[name] = dict(path=path, sha256=file_hash(folder, path))
    return panels


def panel(folder, shot, state):
    """This shot's own panel from the approved sketch, or None before panels existed."""
    row = state.get("panels", {}).get(shot["id"])
    if not row:
        return None
    require(file_hash(folder, row["path"]) == row["sha256"], f"{row['path']} changed. Record the sketch again")
    return row["path"]


LOOK_FIELDS = ("frame", "light", "checks", "views", "uses", "topic", "no_subject", "angle", "framing", "places")


def adopt_panels(shots, state):
    """Use the approved panels. An accepted frame keeps its own while its scene is unchanged."""
    before = state.get("panels", {})
    state["panels"] = {}
    for shot in shots:
        row = state["sketch"].get("panels", {}).get(shot["id"])
        if not row:
            continue
        look = fingerprint({k: shot.get(k) for k in LOOK_FIELDS})
        old = before.get(shot["id"])
        kept = old and old["look"] == look and any(key in state["approved"] for key in slots(shot))
        state["panels"][shot["id"]] = old if kept else dict(row, look=look)


def guide(path):
    return (f"{path} is a rough storyboard panel. Use it only as a guide for subject scale, crop, light and energy. "
            "Draw new finished art. Take shapes from the masters and facts from this request. "
            "Leave out its arrows, numbers and rough strokes. "
            "Match its overall darkness and color strength, never brighter or more saturated.")


def sketch_approved(shots, state, folder=None):
    """With the folder, the sheet must also carry the look the author approved last."""
    record = state.get("sketch")
    return bool(record and record["plan"] == plan_digest(shots, state)
                and state.get("board_sketch", {}).get("sketch") == record
                and (folder is None or not settings.look_first(state)
                     or record.get("look") == look_hash(folder, state)))


def verify_sketch(folder, shots, state):
    record = state.get("sketch", {})
    require(record.get("plan") == plan_digest(shots, state), "STALE_SKETCH: draw the storyboard sheet for the current plan")
    require(not settings.look_first(state) or record.get("look") == look_hash(folder, state),
            "STALE_SKETCH: the look changed after this sheet was drawn. Draw the sheet again from the references")
    for row in record["sheets"]:
        require(file_hash(folder, row["path"]) == row["sha256"], f"{row['path']} changed. Record the sketch again")
    for row in record.get("panels", {}).values():
        require(file_hash(folder, row["path"]) == row["sha256"], f"{row['path']} changed. Record the sketch again")


STYLE_RUN = 5


def phrases(text):
    found = re.findall(r"[^\W_]+", text.lower())
    return [" ".join(found[i:i+STYLE_RUN]) for i in range(len(found)-STYLE_RUN+1)]


KINDS_UK = {"photo": "фото", "drawing": "малюнок", "painting": "живопис", "render": "3D-рендер",
            "collage": "колаж"}


# What a picture of each kind is made of. The request opens with it, so photographs give a photograph.
MEDIUMS = {
    "photo": ("a photograph", "Real materials, real proportions and real-world detail, with the lens, the light "
              "and the grain of the references. Nothing drawn, painted, simplified, smoothed or toy-like."),
    "render": ("a realistic 3D render", "Real materials and proportions with the clean light of the references. "
               "Nothing hand-drawn, flat or toy-like."),
    "drawing": ("a drawing", "The line, the shapes and the flat color of the references. Nothing photographic."),
    "painting": ("a painting", "The brushwork, the shapes and the color of the references. Nothing photographic."),
    "collage": ("a collage", "The cut shapes, the layers and the textures of the references."),
}
REAL = ("photo", "render")


def medium(style, state):
    """What the pictures of the video are made as: the author's choice, else the kind most references have."""
    if style.get("medium"):
        return style["medium"]
    kinds = [style["taken"][row["path"]]["kind"] for row in state.get("references", [])]
    return max(kinds, key=lambda kind: (kinds.count(kind), -kinds.index(kind))) if kinds else None


def look_hash(folder, state):
    """The look as the author approved it: the description and the pictures it was read from."""
    style = read_json(folder, "style.json")
    fields = ("image", "day", "night", "video", "taken", "shared", "spirit", "look_uk", "medium")
    return fingerprint({key: style[key] for key in fields if key in style}, state.get("references", []))


def look_card(folder, state):
    """What the author reads before any picture is drawn: each reference, what is taken from it, and the sum."""
    style = read_json(folder, "style.json")
    rows = [dict(path=row["path"], kind=KINDS_UK[style["taken"][row["path"]]["kind"]],
                 takes=style["taken"][row["path"]]["uk"]) for row in state["references"]]
    return dict(references=rows, summary=style["look_uk"], medium=KINDS_UK[medium(style, state)])


def look_approved(folder, state):
    return (not settings.look_first(state) or not state.get("references")
            or state.get("look", {}).get("sha256") == look_hash(folder, state))


def sketch_request(folder, shots, state, sheet):
    """The whole request for one storyboard sheet. The references lead, the plan says what each panel shows."""
    style = read_json(folder, "style.json")
    rows = {row["id"]: row for row in board_summary(shots, state["config"])["rows"]}
    by_id = {shot["id"]: shot for shot in shots}
    lines = [f"One storyboard sheet with {len(sheet['shots'])} panels in reading order, left to right and top to "
             f"bottom. Every panel has the {settings.ratio(state['config'])} proportions of the final frame and a "
             "thin border."]
    described = " ".join(full(style[name]) for name in ("image", "spirit") if style.get(name))
    made = medium(style, state) if state.get("references") else None
    if made:
        lines.append(f"LOOK: Every panel is {MEDIUMS[made][0]}, like the attached references. {MEDIUMS[made][1]} "
                     "The attached reference images are the only source of the look. Take from them the "
                     "palette, the way color is laid, the shapes, the line, the texture and the amount of detail. "
                     "All of them share: " + "; ".join(qa.clause(line) for line in style["shared"]) + ". " +
                     described + " Never copy their lettering, logos or brand marks. The subjects come from the "
                     "panels below.")
    else:
        lines.append("LOOK: " + described)
    if made in REAL:
        # A photograph cannot be rough: asking for simple shapes turns it into a cartoon.
        lines.append("A sketch only in finish: quick, yet with the full realism of the references. Real objects "
                     "keep their real construction and detail. No picture is less realistic than the references.")
    else:
        lines.append("Rough in form and true in look: simple shapes without fine detail, in the final palette and "
                     "rendering. No picture is more detailed or more realistic than the references.")
    lines.append("PANELS:")
    for number, name in enumerate(sheet["shots"], 1):
        shot = by_id[name]
        seen = view(shot, shots)
        text = f"{number}. {name}: {full(rows[name]['what'])} View: {seen['framing']} framing, {seen['angle']} angle."
        if shot["kind"] == "clip" and "source" not in shot:
            text += " Ends: " + full(shot["end"])
        if shot.get("light") and style.get(shot["light"]):
            text += " Light: " + full(style[shot["light"]])
        if shot.get("fixes"):
            text += " Corrections: " + " ".join(map(full, shot["fixes"]))
        places = captions.planned_places(shot, style["typography"]) if shot["kind"] != "graphic" else []
        if places:
            text += " Calm area for a caption, without the subject: " + " and ".join(places) + "."
        lines.append(text)
    lines.append("Give each moving thing one thin plain arrow in its direction, and each panel a small number. "
                 "No captions, titles or any other text.")
    return "\n".join(lines)


def check_sketch_request(folder, shots, state, sheet, path):
    """The saved request of a drawn sheet: composed by the code and sent with every reference."""
    name = f"prompts/{Path(path).stem}.json"
    require((folder / name).is_file(), f"Save the request sent for {path} as {name}: "
            '{"prompt": "...", "attach": ["..."]}')
    request = read_json(folder, name)
    require(isinstance(request, dict) and qa.detail(request.get("prompt")) and isinstance(request.get("attach"), list)
            and all(isinstance(f, str) for f in request["attach"]), f"{name}: record prompt and attach")
    missing = [row["path"] for row in state.get("references", []) if row["path"] not in request["attach"]]
    require(not missing, f"{path}: NO_REFERENCE drawn without {', '.join(missing)}. The references lead the look, "
            "so every one of them is attached to the sketch request")
    found = own_versions(Path(path).stem, request["attach"])
    require(not found, f"{path}: draw again from the references, not over {', '.join(found)}")
    expected = sketch_request(folder, shots, state, sheet)
    require(" ".join(request["prompt"].split()) == " ".join(expected.split()),
            f"{path}: PROMPT_EDITED the saved request differs from the one next composes. Put a remark about the "
            "look into style.json, about one panel into that shot's fixes, about the content into the plan, "
            "then send the composed request as it is")


def check_look(root, folder, state):
    """With a reference, describe its look afresh instead of inheriting another profile's phrases."""
    source = state.get("reference")
    if not source:
        return
    style = read_json(folder, "style.json")
    require(style.get("anchor") == source["path"] and file_hash(folder, source["path"]) == source["sha256"],
            "Keep the author's reference as the style anchor")
    fields = ("image", "day", "night", "video")
    empty = [key for key in fields if not qa.detail(style.get(key))]
    require(not empty, f"Describe the reference in style.json: {', '.join(empty)}")
    brief = set(phrases(qa.local(folder, "idea.md").read_text(encoding="utf8")))
    for path in sorted((root / "styles").glob("*.json")):
        profile = json.loads(path.read_text(encoding="utf8"))
        borrowed = {phrase for key in fields for phrase in phrases(profile[key])} - brief
        for key in fields:
            copied = next((phrase for phrase in phrases(style[key]) if phrase in borrowed), None)
            require(not copied, f'style.json {key} repeats "{copied}" from {path.stem}. Describe the reference itself')
    if settings.living(state):
        taken = style.get("taken")
        for row in state.get("references", []):
            require(file_hash(folder, row["path"]) == row["sha256"], f"{row['path']} changed. Keep the author's file")
            note = taken.get(row["path"]) if isinstance(taken, dict) else None
            if settings.look_first(state):
                require(isinstance(note, dict) and note.get("kind") in KINDS_UK and qa.english(note.get("takes"))
                        and elements.ukrainian(note.get("uk")),
                        f"Open {row['path']} and describe it in style.json taken as an object: kind "
                        f"({', '.join(KINDS_UK)}), takes in English (palette, shapes, line, texture, amount of detail, "
                        "composition) and uk, one Ukrainian line for the author. Describe what is visible, "
                        "not what the brief says")
            else:
                require(qa.english(note),
                        f"Open {row['path']} and say in style.json taken what the look takes from it, in English")
        if settings.look_first(state):
            shared = style.get("shared")
            require(isinstance(shared, list) and len(shared) >= 3 and all(qa.english(line) for line in shared)
                    and len({elements.plain(line) for line in shared}) == len(shared),
                    "List in style.json shared at least three visible traits that every reference shows, in English. "
                    "Traits of the picture itself, not of its subject: how it is made (lens, grain, brush, line), "
                    "how color is laid, how much detail, how the frame is composed. "
                    "They lead every request. Words about the look in the brief only choose among what the "
                    "references show and never add a look that none of them has")
        if settings.look_first(state) and "medium" in style:
            kinds = [note["kind"] for note in taken.values() if isinstance(note, dict)]
            require(style["medium"] in kinds, "style.json medium is the kind of at least one reference: "
                    + ", ".join(sorted(set(kinds))) + ". Omit it to take the kind most references have")
        require(qa.english(style.get("spirit")),
                "Describe in style.json spirit, in English, the common mood of all the references: "
                "what the pictures feel like and what they never do")
        require(elements.ukrainian(style.get("look_uk")),
                "Sum up the look in style.json look_uk, in Ukrainian, for the author to approve with the storyboard")


def slots(shot):
    if shot["kind"] != "graphic" and "source" not in shot:
        yield shot["id"] + "-start"
        if shot.get("end_image"):
            yield shot["id"] + "-end"


def clip_slots(shots):
    return [sh["id"] + "-clip" for sh in shots if sh["kind"] == "clip" and "source" not in sh]


def latest(folder, directory, slot, suffixes):
    versions = {}
    for path in (folder / directory).glob(slot + "-v*"):
        match = re.fullmatch(re.escape(slot) + r"-v([0-9]{2,})", path.stem)
        if match and path.suffix.lower() in suffixes:
            number = int(match[1])
            require(number not in versions, f"Ambiguous version for {slot}")
            versions[number] = str(path.relative_to(folder))
    return versions[max(versions)] if versions else None


def next_path(folder, directory, slot, suffix):
    last = latest(folder, directory, slot, qa.FORMATS)
    version = int(Path(last).stem.split("-v")[-1]) + 1 if last else 1
    return f"{directory}/{slot}-v{version:02}{suffix}"


def current(folder, key):
    if key.endswith("-clip"):
        return latest(folder, "clips", key, (".mp4", ".mov", ".webm"))
    return latest(folder, "media", key, qa.FORMATS)


def by_slot(shots, key):
    shot = next((s for s in shots if key in slots(s) or key in clip_slots([s])), None)
    require(shot, f"Unknown slot {key}")
    return shot


def media_hash(folder, shot, state, cards, key):
    if key.endswith("-clip"):
        motion = ("seconds", "move", "map", "end", "sound", "camera")
        if settings.motion_detail(state):
            motion += ("beats", "keep", "hold")
        return fingerprint({k: shot.get(k) for k in motion},
                           read_json(folder, "style.json")["video"],
                           [state["approvals"][s]["sha256"] for s in slots(shot)])
    fields = ("frame", "light", "checks", "views", "uses", "topic", "no_subject")
    if settings.strict(state):
        fields += ("angle", "framing", "places")
    view = cards.get("@masters", {}).get(shot["id"], {})
    paths = {path: cards["@files"][path] for route in view.values() for v in route for path in v["files"]}
    refs = {k: cards[k] for k in shot["uses"] if k not in view}
    style = read_json(folder, "style.json")
    end = None
    if key.endswith("-end"):
        end = [shot["end"], shot["map"], state["approvals"].get(shot["id"]+"-start", {}).get("sha256")]
    own = panel(folder, shot, state)
    drawn = [shot.get("fixes"), style.get("spirit")] if settings.living(state) else []
    if settings.look_first(state):
        drawn += [style.get("shared"), style.get("medium")]
    return fingerprint({k: shot.get(k) for k in fields}, view, paths, refs, cards.get("@style"),
                       style["image"], style[shot["light"]], state["config"]["output"], state["topic"], end,
                       *([file_hash(folder, own)] if own else []), *drawn)


def verify_plan(root, folder, shots, state, key=None):
    """With key, a master still missing for another shot does not hold this image back."""
    require(state.get("story", {}).get("sha256") == story_hash(folder), "Missing or stale story")
    for name, digest in plan_hashes(folder, shots, state).items():
        require(state["board"].get(name, {}).get("sha256") == digest, f"{name}: missing or stale plan")
    if settings.strict(state):
        check_look(root, folder, state)
        require(sketch_approved(shots, state, folder), "Missing or stale storyboard sketch approval")
    if key is None or key.endswith("-clip"):
        return bindings(root, folder, shots, state)
    waiting = {}
    cards = bindings(root, folder, shots, state, waiting)
    error = waiting.get(by_slot(shots, key)["id"])
    if error:
        raise error
    return cards


def bindings(root, folder, shots, state, waiting=None):
    """Resolve references and refuse any that is really a frame or a sketch.

    Waiting receives, per shot, the master that is still missing instead of stopping every shot."""
    living = settings.living(state)
    cards = qa.references(root, folder, shots, marked=living, waiting=waiting)
    if living:
        # The author's pictures were read once, at the start. Frames get only what was drawn since.
        cards.pop("@style", None)
        raw = raw_files(state, cards)
    if settings.strict(state):
        for shot in shots:
            for key in slots(shot):
                files = sources(shot, cards, key)
                check_inputs(folder, shot, key, files)
                if living:
                    found = [name for name in files if name in raw]
                    require(not found, f"{key}: RAW_REFERENCE {', '.join(found)} is the author's own picture. "
                            "It guides the look or a master once and is never attached to a frame")
    return cards


def raw_files(state, cards):
    """The author's own pictures: the look references and the raw picture behind each object."""
    found = {row["path"] for row in state.get("references", [])}
    found.update(card["reference"] for card in cards.values()
                 if isinstance(card, dict) and isinstance(card.get("reference"), str))
    return found


def sources(shot, cards, key):
    """The anchor, selected masters and other pictured references for one image slot."""
    masters = cards.get("@masters", {})
    files = [cards["@style"]["path"]] if "@style" in cards else []
    files += continuity.frame_inputs(shot, masters, key)["attach"]
    files += [cards[k]["path"] for k in shot["uses"] if k not in masters.get(shot["id"], {}) and cards[k].get("path")]
    return list(dict.fromkeys(files))


def same_file(a, b):
    return a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()


def check_inputs(folder, shot, key, files, own=None):
    """Another shot's frame or panel carries its composition and defects into this one."""
    scenes = {}
    for path in (folder / "media").glob("s*"):
        match = re.match(r"(s[0-9]{2,})-(start|end|clip|last)\b", path.stem)
        if match and path.is_file():
            scenes[path] = match[1]
    sketches = [p for p in (folder / "sketches").glob("*") if p.is_file()]
    allowed = {shot["id"]}
    if shot.get("start") == "continue" and key.endswith("-start"):
        ids = [s["id"] for s in read_json(folder, "shots.json")]
        allowed.update(ids[max(0, ids.index(shot["id"])-1):ids.index(shot["id"])])
    for name in files:
        if name.startswith("library/"):
            continue
        path = qa.local(folder, name)
        if own and same_file(path, qa.local(folder, own)):
            continue
        require(not any(same_file(path, p) for p in sketches),
                f"{key}: SKETCH_INPUT {name} is a storyboard sketch. Only this shot's own approved panel may guide it")
        owners = {owner for p, owner in scenes.items() if same_file(path, p)}
        require(not owners or owners & allowed,
                f"{key}: FOREIGN_FRAME {name} belongs to {', '.join(sorted(owners))}. Use the anchor and masters")


def check_request(folder, shot, key, state, cards, version):
    """Read the saved generator request for this exact image version."""
    name = f"prompts/{Path(version['path']).stem}.json"
    measure.needed((folder / name).is_file(), f"{key}: save the request actually sent as {name}")
    request = read_json(folder, name)
    require(isinstance(request, dict), f"Invalid {name}")
    if "copy" in request:
        source = qa.local(folder, request["copy"])
        require(request["copy"] in state["approved"].values() and same_file(source, qa.local(folder, version["path"])),
                f"{key}: copy must be the exact bytes of an approved frame")
        return
    files = request.get("attach")
    measure.needed(qa.detail(request.get("prompt")) and isinstance(files, list)
                   and all(isinstance(f, str) for f in files), f"{name}: record prompt and attach")
    own = panel(folder, shot, state)
    check_inputs(folder, shot, key, files, own)
    missing = [f for f in [*sources(shot, cards, key), *([own] if own else [])] if f not in files]
    require(not missing, f"{key}: drawn without {', '.join(missing)}")
    if settings.living(state):
        found = [f for f in files if f in raw_files(state, cards)]
        require(not found, f"{key}: RAW_REFERENCE {', '.join(found)} is the author's own picture. Draw from the masters")
        identity = continuity.frame_inputs(shot, cards.get("@masters", {}), key)["identity"]
        expected = frame_request(folder, shot, state, identity, own, key)
        require(" ".join(request["prompt"].split()) == " ".join(expected.split()),
                f"{key}: PROMPT_EDITED the saved request differs from the one prepare composes. "
                "Put the correction into shots.json, fixes for the drawing and frame, map or end for the content, "
                "then send the composed request as it is")


CLEAN = ("No text, captions, numbers, arrows, logos or watermarks. No speed lines, blur, trails or other signs of "
         "motion. Draw nothing that appears only once the motion starts. Keep the caption area calmer but fully drawn.")


def full(text):
    text = " ".join(text.split())
    return text if text.endswith((".", "!", "?")) else text + "."


def frame_request(folder, shot, state, identity, own, key):
    """The whole image request, built from the plan, so that no correction lives in one prompt only."""
    style = read_json(folder, "style.json")
    end = key.endswith("-end")
    lines = [f"{settings.ratio(state['config'])} frame, " + (
        "the last instant of the shot." if end else "the opening instant of the shot, just before the action.")]
    lines.append("SCENE: " + full(shot["frame"]))
    if end:
        lines.append("NOW: " + full(shot["end"]) +
                     " It continues the attached opening frame: the same place, the same objects, the same light.")
    elif shot.get("places"):
        lines.append("ROOM: keep these places free for what arrives there: " +
                     "; ".join(qa.clause(place["to"]) for place in shot["places"]) + ".")
    if shot.get("fixes"):
        lines.append("CORRECTIONS: " + " ".join(map(full, shot["fixes"])))
    if identity:
        lines.append("SUBJECTS: " + identity)
    if own:
        # The sheet is the only picture drawn from the author's references, so its panel carries their look.
        lines.append("PANEL: " + guide(own) + " Keep its palette, line character and texture.")
    places = captions.planned_places(shot, style["typography"]) if settings.look_first(state) else []
    if places:
        lines.append("CAPTION: leave a calm area " + " and ".join(places) + " of the frame, about a tenth of its "
                     "height and two thirds of its width, free of the subject, of what moves and of fine detail. "
                     "A caption sits there.")
    shared = style.get("shared") if settings.look_first(state) else None
    made = medium(style, state) if shared else None
    lines.append("LOOK: " + (f"{MEDIUMS[made][0].capitalize()}. {MEDIUMS[made][1]} " if made else "")
                 + ("Every picture of this video shares: " + "; ".join(map(qa.clause, shared)) + ". "
                    if shared else "")
                 + " ".join(full(style[name]) for name in ("image", shot["light"], "spirit") if style.get(name)))
    lines.append(CLEAN)
    return "\n".join(lines)


def standard(folder, state, shot):
    """The first approved image sets the palette. Day and night light each keep their own."""
    record = state.get("standards", {}).get(shot["light"])
    if record and (folder / record["path"]).is_file() and file_hash(folder, record["path"]) == record["sha256"]:
        return record
    return None


def set_standard(folder, shots, state, shot, rejected=None):
    """Keep the first approval. After its rejection the next earliest approved image takes over."""
    light = shot["light"]
    records = state.setdefault("standards", {})
    if rejected is not None and records.get(light, {}).get("path") == rejected:
        del records[light]
    if standard(folder, state, shot):
        return
    records.pop(light, None)
    choices = [state["approvals"][key] for sh in shots if sh.get("light") == light
               for key in slots(sh) if key in state["approvals"]]
    for choice in sorted(choices, key=lambda choice: choice["at"]):
        records[light] = {k: choice[k] for k in ("path", "sha256")}
        if standard(folder, state, shot):
            return
    records.pop(light, None)


def check_measures(folder, shot, key, state, cards, version, note):
    check_request(folder, shot, key, state, cards, version)
    own = panel(folder, shot, state)
    if own:
        measure.check_sketch(note, file_hash(folder, own), key)
    image = qa.local(folder, version["path"])
    if key.endswith("-start"):
        measure.check_space(image, shot, note, key)
    first = standard(folder, state, shot)
    if first and first["sha256"] != version["sha256"]:
        measure.check_colors(image, qa.local(folder, first["path"]), first["sha256"], note, key)


def reference_image(folder, shot, key, state, cards):
    first = standard(folder, state, shot)
    return next(iter([*sources(shot, cards, key), *([first["path"]] if first else [])]), None)


def shown_files(folder, shot, key, state, cards, path):
    reference = reference_image(folder, shot, key, state, cards)
    return [name for name in (reference, panel(folder, shot, state), path) if name]


def compare(root, folder, shots, state, key):
    """Write one picture with the reference beside the new image for the author."""
    cards = verify_plan(root, folder, shots, state, key)
    shot = by_slot(shots, key)
    require(key in slots(shot), "Expected image slot")
    path = current(folder, key)
    require(path, f"{key}: file required")
    # Right after the generation: measure where the picture is busy, so that the captions know their place.
    captions.remember_room(folder, key, file_hash(folder, path), read_json(folder, "style.json")["typography"], path)
    name = reference_image(folder, shot, key, state, cards)
    own = panel(folder, shot, state) if settings.strict(state) else None
    require(name or own, "No reference yet. Show the image alone")
    build = folder / "build"
    require(not build.is_symlink(), "Expected local build folder")
    build.mkdir(exist_ok=True)
    dest = build / (Path(path).stem + "-compare.png")
    require(not dest.is_symlink(), "Invalid comparison output")
    measure.beside([*([qa.local(root if name.startswith("library/") else folder, name)] if name else []),
                    *([qa.local(folder, own)] if own else [])], qa.local(folder, path), dest)
    return dest


def prepare(root, folder, shots, state, key):
    cards = verify_plan(root, folder, shots, state, key)
    shot = by_slot(shots, key)
    require(key in slots(shot), "Expected image slot")
    packet = continuity.frame_inputs(shot, cards.get("@masters", {}), key)
    if key.endswith("-end"):
        start = shot["id"] + "-start"
        verify_frame(folder, shot, start, state, cards)
        packet["attach"].insert(0, state["approved"][start])
    if settings.strict(state):
        packet["attach"] = list(dict.fromkeys([*packet["attach"], *sources(shot, cards, key)]))
        own = panel(folder, shot, state)
        if own:
            packet["attach"].append(own)
            packet["guide"] = dict(path=own, sha256=file_hash(folder, own), say=guide(own))
        check_inputs(folder, shot, key, packet["attach"], own)
        packet["request"] = next_path(folder, "media", key, ".json").replace("media/", "prompts/")
        if settings.living(state):
            packet["prompt"] = frame_request(folder, shot, state, packet["identity"], own, key)
            packet["send"] = ("Send prompt exactly as it is and save it with attach at request. To change the picture, "
                              "change shots.json and run prepare again: fixes for the drawing, frame, map or end "
                              "for what the shot shows")
    packet["checks"] = {**qa.questions(shot), **packet["checks"]}
    state["prepared"][key] = media_hash(folder, shot, state, cards, key)
    save(folder / "state.json", state)
    return packet


def inspect_note(shot, key, masters, note):
    extra = continuity.frame_inputs(shot, masters, key)["checks"]
    qa.assess(note, {**qa.questions(shot), **extra}, key)


AUTHOR = {"reviewer": "author"}


def check_pixels(folder, shot, key, state, version):
    """Free local file checks. They read no image into the chat."""
    pixels = qa.decode(qa.local(folder, version["path"]), config=state["config"])
    if key.endswith("-end"):
        start = state["approved"][shot["id"] + "-start"]
        require(qa.decode(qa.local(folder, start), config=state["config"]) != pixels,
                f"{key}: identical start and end pixels")


def evidence(folder, shot, key, state, cards, version, author=None):
    clip = key.endswith("-clip")
    if not clip and (settings.author_images(state) if author is None else author):
        check_pixels(folder, shot, key, state, version)
        if settings.living(state):
            check_request(folder, shot, key, state, cards, version)
        return dict(AUTHOR)
    note = read_json(folder, "review.json").get("clips" if clip else "frames", {}).get(key)
    require(note and all(note.get(k) == v for k, v in version.items()), f"{key}: missing or stale inspection")
    if clip:
        sheet = state.get("sheets", {}).get(key, {})
        require(sheet.get("sha256") == version["sha256"] and sheet.get("plan") == version["plan"]
                and sheet.get("digest") == file_hash(folder, sheet["path"]), f"{key}: inspect the contact sheet")
        qa.assess(note, shot.get("clip_checks", {"identity": "critical", "motion": "critical"}), key)
    else:
        inspect_note(shot, key, cards.get("@masters", {}), note)
        module = topics.MODULES.get(topics.resolve(state, shot))
        if module:
            module.check_review(key, note)
        check_pixels(folder, shot, key, state, version)
        if settings.strict(state):
            check_measures(folder, shot, key, state, cards, version, note)
    return note


def version_info(folder, shot, key, state, cards):
    path = current(folder, key)
    require(path, f"{key}: file required")
    return dict(path=path, sha256=file_hash(folder, path), plan=media_hash(folder, shot, state, cards, key))


def verify_frame(folder, shot, key, state, cards):
    version = version_info(folder, shot, key, state, cards)
    choice = state["approvals"].get(key, {})
    require(state["approved"].get(key) == version["path"] and
            all(choice.get(k) == v for k, v in version.items()), f"{key}: missing or stale approval")
    qa.decision(state, "frame", choice["by"], choice["words"])
    author = choice["evidence"] == AUTHOR
    require(not author or choice["by"] == "user", f"{key}: user approval required")
    require(choice["evidence"] == evidence(folder, shot, key, state, cards, version, author),
            f"{key}: inspection changed")
    return qa.local(folder, version["path"])


def review_slot(root, folder, shots, state, key, path, actor=None, words=None, reason=None):
    cards = verify_plan(root, folder, shots, state, key)
    sh = by_slot(shots, key)
    if key.endswith("-clip"):
        verify_acceptance(root, folder, shots, state, cards, "draft")
    if key.endswith("-end"):
        verify_frame(folder, sh, sh["id"] + "-start", state, cards)
    version = version_info(folder, sh, key, state, cards)
    require(path == version["path"], f"{key}: use latest file {version['path']}")
    rejected = state["rejections"].get(key, [])
    require(not any(r["path"] == path for r in rejected), "Rejected version. Save a new version.")
    if reason is not None:
        require(reason.strip(), "Give a rejection reason")
        state["rejections"].setdefault(key, []).append(dict(version, reason=reason))
        state["approved"].pop(key, None)
        state["approvals"].pop(key, None)
        if settings.strict(state) and not key.endswith("-clip"):
            set_standard(folder, shots, state, sh, rejected=path)
    else:
        author = not key.endswith("-clip") and settings.author_images(state)
        require(not author or actor == "user", f"{key}: the author judges this image")
        if not author and not key.endswith("-clip") and sh["id"] in cards.get("@masters", {}):
            require(state["prepared"].get(key) == version["plan"], f"{key}: prepare the reference packet first")
        note = evidence(folder, sh, key, state, cards, version)
        choice = qa.decision(state, "frame", actor, words)
        if not key.endswith("-clip"):
            # The place for the captions is known from the moment the picture exists.
            captions.remember_room(folder, key, version["sha256"], read_json(folder, "style.json")["typography"], path)
        state["approved"][key] = path
        state["approvals"][key] = dict(choice, **version, evidence=note)
        if settings.strict(state) and not key.endswith("-clip"):
            set_standard(folder, shots, state, sh)
    state["prepared"].pop(key, None)
    save(folder / "state.json", state)


def scene_path(root, folder, name):
    if name in ("LayerRig", "Label", "Arrow", "LineChart", "Counter"):
        return qa.local(root, "remotion/components/Graphics.tsx")
    for base in (folder / "scenes", root / "remotion/components"):
        path = base / (name + ".tsx")
        if path.is_file() and not path.is_symlink() and path.stat().st_size:
            return path
    return None


def render_input(root, folder, shots, state, cards, target):
    """Draft inputs stay stable when real clips arrive. Final includes every accepted clip."""
    assets = {}
    for sh in shots:
        for key in slots(sh):
            verify_frame(folder, sh, key, state, cards)
            assets[key] = state["approvals"][key]["sha256"]
        if sh["kind"] == "graphic":
            scene = scene_path(root, folder, sh["scene"])
            require(scene, f"Missing scene {sh['scene']}")
            assets[sh["scene"]] = qa.digest(scene.read_bytes())
        if target == "final":
            for key in clip_slots([sh]):
                verify_frame(folder, sh, key, state, cards)
                assets[key] = state["approvals"][key]["sha256"]
    for path in sorted((folder / "audio").glob("*")):
        if path.is_file():
            assets["audio/" + path.name] = file_hash(folder, "audio/" + path.name)
    style = read_json(folder, "style.json")
    if style.get("texture"):
        assets["texture"] = file_hash(folder, style["texture"])
    preset = style["typography"]
    if preset.get("looks"):
        assets["captions"] = [captions.busy_boxes(folder, key, preset) for sh in shots for key in slots(sh)]
        # Captions take the calm part of each picture. In the final the stored clip moments count too.
        assets["room"] = [captions.ROOM_VERSION, *(
            captions.kept_room(folder, key, state["approvals"][key]["sha256"])
            for key in (clip_slots(shots) if target == "final" else []))]
    for path in sorted((root / "remotion").rglob("*.ts*")):
        assets[str(path.relative_to(root))] = qa.digest(path.read_bytes())
    return fingerprint(target, state["config"], style, cards, assets,
                       [state["board"][sh["id"]]["sha256"] for sh in shots])


def render_version(folder, state, target, inputs):
    name = latest(folder, "exports", folder.name + "-" + target, (".mp4",))
    record = state["renders"].get(target, {})
    require(name and record.get("path") == name and record.get("inputs") == inputs and
            record.get("sha256") == file_hash(folder, name), f"Missing or stale {target}")
    require(qa.local(folder, name).stat().st_size, "Empty render")
    return record


RENDER_CHECKS = ("brief", "motion", "captions", "overlap")


def render_review(folder, target, record):
    report = read_json(folder, "review.json")
    note = report.get(target) if isinstance(report, dict) else None
    require(isinstance(note, dict) and note.get("sha256") == record["sha256"]
            and note.get("path", record["path"]) == record["path"],
            f"{target}: missing or stale inspection")
    return note


def require_pass(note, target):
    qa.assess(note, {key: "critical" for key in RENDER_CHECKS}, target)


def render_blocked(note):
    answers = note.get("answers")
    return note.get("verdict") == "blocked" or (isinstance(answers, dict) and any(
        isinstance(row, dict) and row.get("answer") in ("no", "unsure") for row in answers.values()))


def prior_blocks(folder, state, target):
    """Fold the outgoing version into the streak once, when a new render replaces it."""
    record = state["renders"].get(target)
    if not record:
        return 0
    count = record.get("prior_blocks", 0)
    try:
        note = render_review(folder, target, record)
        if render_blocked(note):
            return count + 1
        require_pass(note, target)
    except (ValueError, OSError):
        return count
    return 0


def verify_acceptance(root, folder, shots, state, cards, target):
    inputs = render_input(root, folder, shots, state, cards, target)
    record = render_version(folder, state, target, inputs)
    require_pass(render_review(folder, target, record), target)
    require(state.get(target, {}).get("render") == record, f"Accept {target} first")


def unreviewed(folder, shots, refs=None):
    """Drawn master views that still wait for a verdict."""
    refs = read_json(folder, "refs.json") if refs is None else refs
    used = {name for shot in shots for name in shot.get("uses", [])}
    return [view for name, card in refs.items() if name in used and isinstance(card, dict)
            for view in card.get("views", {}).values()
            if isinstance(view, dict) and view.get("verdict") != "pass" and isinstance(view.get("path"), str)
            and (folder / view["path"]).is_file()]


def accept(root, folder, shots, state, target, actor, words):
    choice = qa.decision(state, target, actor, words)
    if target == "masters":
        require(actor == "user" and settings.author_images(state), "masters: user approval required")
        refs = read_json(folder, "refs.json")
        views = unreviewed(folder, shots, refs)
        require(views, "No drawn masters are waiting")
        for row in views:
            row.update(verdict="pass", seen="Author: " + words, reviewer="author")
        save(folder / "refs.json", refs)
        return
    story = story_hash(folder)
    if target == "story":
        state["story"] = dict(choice, sha256=story)
    elif target == "look":
        require(settings.look_first(state) and state.get("references"), "This episode has no look to approve")
        check_look(root, folder, state)
        state["look"] = dict(choice, sha256=look_hash(folder, state))
    elif target == "board":
        require(state.get("story", {}).get("sha256") == story, "Accept story first")
        hashes = plan_hashes(folder, shots, state)
        strict = settings.strict(state)
        if strict:
            check_look(root, folder, state)
            verify_sketch(folder, shots, state)
        seen = {sh["id"]: dict(kind=sh["kind"], move=view(sh, shots)["move"]) if strict else {} for sh in shots}
        state["board"] = {k: state["board"][k] if state["board"].get(k, {}).get("sha256") == value
                          else dict(choice, sha256=value, **seen[k]) for k, value in hashes.items()}
        if strict:
            state["board_sketch"] = dict(choice, sketch=state["sketch"])
            adopt_panels(shots, state)
    else:
        require(target in ("draft", "final"), "Invalid stage")
        cards = verify_plan(root, folder, shots, state)
        if target == "final":
            verify_acceptance(root, folder, shots, state, cards, "draft")
        inputs = render_input(root, folder, shots, state, cards, target)
        record = render_version(folder, state, target, inputs)
        require_pass(render_review(folder, target, record), target)
        state[target] = dict(choice, render=record)
    save(folder / "state.json", state)


def own_versions(key, files):
    """Earlier pictures of the same item. Drawing over them adds one filter on top of another."""
    base = re.sub(r"-v[0-9]+.*$", "", key)
    return [f for f in files if re.fullmatch(re.escape(base) + r"-v[0-9]+.*", Path(f).stem)]


def check_fresh(folder, attempt):
    """Before paying, refuse a request that redraws over its own earlier version."""
    name = f"prompts/{attempt}.json"
    if (folder / name).is_file():
        found = own_versions(attempt, read_json(folder, name).get("attach", []))
        require(not found, f"{attempt}: draw again from the original references, not over {', '.join(found)}")


def check_before(root, folder, state, attempt):
    """Before paying: never redraw over an earlier version, and send a frame request as the plan composed it."""
    check_fresh(folder, attempt)
    key = attempt.rpartition("-v")[0]
    if not settings.living(state) or not (folder / f"prompts/{attempt}.json").is_file():
        return
    shots = read_json(folder, "shots.json")
    shot = next((shot for shot in shots if key in slots(shot)), None)
    if shot:
        cards = bindings(root, folder, shots, state, {})
        check_request(folder, shot, key, state, cards, dict(path=f"media/{attempt}.png"))


def redraw(folder, key, rejected):
    """The author's reason and the last request that started from the original references."""
    if not rejected:
        return {}
    result = dict(reason=rejected[-1]["reason"], reasons=[row["reason"] for row in rejected])
    for row in reversed(rejected):
        name = f"prompts/{Path(row['path']).stem}.json"
        if (folder / name).is_file() and not own_versions(key, read_json(folder, name).get("attach", [])):
            return dict(redraw=dict(result, request=name))
    return dict(redraw=result)


def attached(folder, path):
    """The files that went into the request for this picture, for the author to see."""
    name = f"prompts/{Path(path).stem}.json"
    if not (folder / name).is_file():
        return {}
    request = read_json(folder, name)
    files = request.get("attach") if isinstance(request, dict) else None
    return dict(attached=files) if isinstance(files, list) and all(isinstance(f, str) for f in files) else {}


def slot_action(folder, sh, key, state, cards):
    clip = key.endswith("-clip")
    author = not clip and settings.author_images(state)
    kind = "clip" if clip else "image"
    path = current(folder, key)
    rejected = state["rejections"].get(key, [])
    plan = media_hash(folder, sh, state, cards, key)
    if not path or any(r["path"] == path for r in rejected):
        failures = [r for r in rejected if r["plan"] == plan]
        limit = state["config"]["corrections"]["max_per_item"]
        if len(failures) > limit and not author:
            return "blocked", failures[-1]["reason"], {}
        again = redraw(folder, key, rejected)
        if again and settings.living(state):
            again["redraw"]["plan"] = ("First put the author's remark into shots.json: fixes for the drawing, "
                                       "frame, map, beats and end for what the shot shows. Then run prepare")
        return ("make_clip", "No usable version", {}) if clip else (
            "generate_image", "Redraw now. The rejection already permits it, so ask nothing" if rejected and author
            else "No usable version", again)
    version = version_info(folder, sh, key, state, cards)
    shown = dict(version)
    if author:
        try:
            check_pixels(folder, sh, key, state, version)
        except (ValueError, KeyError, OSError) as error:
            return "reject_image", str(error), version
        try:
            verify_frame(folder, sh, key, state, cards)
            return None
        except (ValueError, KeyError, OSError):
            pass
        if settings.living(state):
            try:
                check_request(folder, sh, key, state, cards, version)
            except measure.Incomplete as error:
                return "save_request", str(error), version
            except (ValueError, KeyError, OSError) as error:
                return "reject_image", str(error), version
        return "accept_image", "Show it to the author without inspecting it", dict(
            version, show=shown_files(folder, sh, key, state, cards, path), **attached(folder, path))
    if not clip and settings.strict(state):
        first = standard(folder, state, sh)
        if first and first["sha256"] != version["sha256"]:
            shown["standard"] = first
        if key.endswith("-start") and sh.get("places"):
            shown["places"] = sh["places"]
        own = panel(folder, sh, state)
        if own:
            shown["sketch"] = dict(path=own, sha256=file_hash(folder, own), questions=measure.SKETCH_QUESTIONS)
    group = "clips" if clip else "frames"
    report = read_json(folder, "review.json") if (folder / "review.json").exists() else {}
    note = report.get(group, {}).get(key) or {}
    if clip and note.get("verdict") != "blocked":
        sheet = state.get("sheets", {}).get(key, {})
        if (sheet.get("sha256") != version["sha256"] or sheet.get("plan") != version["plan"]
                or not (folder / sheet["path"]).is_file()
                or sheet["digest"] != file_hash(folder, sheet["path"])):
            return "inspect_clip", "Run sheet before visual review", version
    if not all(note.get(k) == v for k, v in version.items()):
        return "inspect_" + kind, "Review this exact version", shown
    try:
        evidence(folder, sh, key, state, cards, version)
    except measure.Incomplete as error:
        return "inspect_image", str(error), shown
    except (ValueError, KeyError, TypeError, OSError) as error:
        return "reject_" + kind, str(error), version
    try:
        verify_frame(folder, sh, key, state, cards)
    except (ValueError, KeyError) as error:
        if not clip and settings.strict(state):
            version["show"] = shown_files(folder, sh, key, state, cards, path)
        if not clip and settings.living(state):
            version.update(attached(folder, path))
        return "accept_" + kind, str(error), version
    return None


ANGLES_UK = {"front": "спереду", "three-quarter": "три чверті", "side": "збоку", "rear": "ззаду",
             "low": "знизу", "high": "згори під кутом", "overhead": "прямо згори"}
FRAMINGS_UK = {"wide": "загальний", "medium": "середній", "close": "крупний", "detail": "деталь"}
MOVES_UK = {"locked": "нерухома", "push": "наїзд", "pull": "від’їзд", "pan": "панорама", "tilt": "нахил",
            "track": "проїзд", "orbit": "обліт", "reverse": "зворотний ракурс", "rise": "підйом",
            "zoom": "наближення", "drift": "повільний зсув"}


PROOF_UK = {"visible-only": "усе вже є на стартовому кадрі",
            "end-frame": "кінцеву точку намальовано окремим кадром"}


def camera_proof(shot):
    """Tell the author what stands behind the part of the scene that the camera brings into view."""
    move = shot["move"]
    text = MOVES_UK[move["kind"]]
    if move["kind"] == "orbit":
        text += f" на {move['arc_deg']:g}°"
    if move.get("why"):
        text += " · " + " ".join(move["why"].split())
    if move["kind"] == "locked":
        return text
    proof = move["coverage"]
    if proof == "multi-view":
        plan = shot["views"][move["around"]]
        note = f"еталонні види «{plan.get('name') or move['around']}»: " + ", ".join(
            str(step.get("view")) for step in plan["route"])
        if shot.get("end_image"):
            note += " і кінцевий кадр"
    elif proof == "background":
        note = "⚠️ за краєм кадру Flow домалює сам: " + " ".join(move["enters"].split())
    else:
        note = PROOF_UK[proof]
    return f"{text} · {note}"


def clip_checklist(shot):
    """What the author checks in each returned take: the safeguards approved with the plan."""
    rows = [f"- Перевір у кліпі — {row['name']}: {row['safeguard']}"
            for row in shot.get("elements", []) if row.get("safeguard")]
    if shot.get("fallback"):
        rows.append("- Запасний варіант — " + shot["fallback"])
    return rows


def board_views(shots, state=None):
    """Extra board details for the author, keyed by shot."""
    result = {}
    proven = state is not None and settings.motion_detail(state)
    living = state is not None and settings.living(state)
    for shot in shots:
        seen = view(shot, shots)
        row = dict(view=f"{FRAMINGS_UK[seen['framing']]}, {ANGLES_UK[seen['angle']]}, {MOVES_UK[seen['move']]}")
        row.update({k: shot[k] for k in ("places", "simplified") if shot.get(k)})
        original = shot["kind"] == "clip" and "source" not in shot
        if proven and original and (living or shot["move"]["kind"] != "locked"):
            row["camera"] = camera_proof(shot)
        if living and original:
            row["motion"] = elements.MOTION_UK[elements.motion(shot)]
            row["events"] = [f"{e['item']}: {e['was']} → {e['becomes']}" for e in shot.get("events", [])] or [
                "події немає · " + shot["calm"]]
            row["later"] = elements.staging(shot)["later"]
        if living and list(slots(shot)):
            row["frames"] = "стартовий і кінцевий" if shot.get("end_image") else "лише стартовий"
        if shot.get("elements"):
            row["table"] = elements.describe(shot)
        result[shot["id"]] = row
    return result


def board_summary(shots, config):
    """Count screen time once per shot, including repeated uses of clips."""
    totals = {name: {"shots": 0, "frames": 0} for name in ("Flow", "Remotion")}
    rows = []
    descriptions = {}
    for shot in shots:
        kind = shot["kind"]
        owner = "Flow" if kind == "clip" else "Remotion"
        totals[owner]["shots"] += 1
        totals[owner]["frames"] += frames(shot["on_screen"], config)
        label = owner
        if kind == "graphic":
            label += " · схема кодом"
        elif kind == "still":
            label += " · повільний рух картинки"
        if "source" in shot:
            description = descriptions[shot["source"]]
        elif kind == "clip":
            movement = next(shot["map"][k].strip() for k in "BCD" if shot["map"][k].strip())
            description = f"{shot['frame']} → {movement}"
        elif kind == "graphic":
            description = shot["reason"]
        else:
            description = shot["frame"]
        descriptions[shot["id"]] = description
        rows.append(dict(id=shot["id"], seconds=shot["on_screen"], what=description,
                         who=label, reason=shot["reason"]))
    for counts in totals.values():
        counts["seconds"] = counts.pop("frames") / config["output"]["fps"]
    result = {}
    if not totals["Flow"]["shots"]:
        result["warning"] = "⚠️ 0 кліпів Flow. Усі плани виконує Remotion."
    return dict(result, totals=totals, rows=rows)


WITH_SKETCH = ("Show this whole storyboard from status together with every sketch sheet, "
               "also a redrawn, rejected or kept one. Never show a sheet alone.")


def storyboard(folder, shots, state, sketched=True):
    """What the author reads beside every sketch sheet: shots, views, motion, frames, elements and objects."""
    summary = board_summary(shots, state["config"])
    if settings.strict(state):
        extra = board_views(shots, state)
        if sketched:
            summary["sketches"] = [row["path"] for row in state["sketch"]["sheets"]]
        summary["rows"] = [dict(row, **extra[row["id"]]) for row in summary["rows"]]
        summary["with_sketch"] = WITH_SKETCH
    if settings.element_tables(state):
        summary["subjects"] = elements.subjects(shots, settings.living(state))
    if settings.living(state):
        summary["loose"] = elements.loose(shots)
        summary["images"] = image_counts(shots)
        look = read_json(folder, "style.json").get("look_uk")
        if look:
            summary["look"] = look
    return summary


def image_counts(shots):
    """Pictures the plan will ask for: start frames, end frames and master views of the exact objects."""
    keys = [key for shot in shots for key in slots(shot)]
    masters = {(name, step.get("view")) for shot in shots if shot["kind"] != "graphic" and "source" not in shot
               for name, plan in (shot.get("views") or {}).items() if plan.get("exact")
               for step in plan.get("route", []) if isinstance(step, dict)}
    return dict(start=sum(key.endswith("-start") for key in keys), end=sum(key.endswith("-end") for key in keys),
                masters=len(masters))


def next_action(root, folder, state, shots):
    """Read-only, stable action ordering. Never infer approval from a file alone."""
    strict = settings.strict(state)

    def action(stage, name, reason, files, slot=None, ready=0, total=1, **extra):
        human = name in ("blocked", "ask_reference", "accept_masters") or (
            name == "accept_image" and settings.author_images(state)) or (name.startswith("accept_") and (
            state["mode"] == "guided" or (state["mode"] == "assisted" and
            name in ("accept_story", "accept_look", "accept_board", "accept_draft", "accept_final"))))
        return dict(episode=folder.name, stage=stage, action=name, slot=slot,
                    who="user" if human else "agent", why=reason,
                    read=["workflow/" + f + ".md" for f in files],
                    progress=dict(ready=ready, total=total), **extra)

    try:
        story = story_hash(folder)
    except (ValueError, OSError) as error:
        return action("story", "write_story", str(error), ["facts", "concepts"])
    if state.get("story", {}).get("sha256") != story:
        return action("story", "accept_story", "Story needs approval", ["concepts"])
    if strict:
        try:
            check_look(root, folder, state)
        except (ValueError, TypeError, KeyError, OSError, AttributeError) as error:
            return action("board", "write_style", str(error), ["board"])
        if not look_approved(folder, state):
            return action("board", "accept_look", "Show every reference with what the look takes from it and the "
                          "summary, then ask the author whether this is the look. Nothing is drawn before the yes",
                          ["board"], look=look_card(folder, state))
    try:
        hashes = plan_hashes(folder, shots, state)
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as error:
        return action("board", "write_board", str(error), ["board", "motion"])
    pending = [k for k, v in hashes.items() if state["board"].get(k, {}).get("sha256") != v]
    if strict and not sketch_approved(shots, state, folder):
        try:
            verify_sketch(folder, shots, state)
        except (ValueError, OSError) as error:
            # The author reads the storyboard with every sheet, so it is ready before the sheet is drawn.
            board = storyboard(folder, shots, state, sketched=False)
            if settings.living(state) and keepable(folder, shots, state):
                return {**board, **action(
                    "board", "keep_sketch", "The plan changed and shows the same shots, so the sketch the "
                    "author has seen stays, approved or not. Run sketch ID --keep, then show the sheet with the "
                    "new board. Draw a new sheet only if the author asks for one", ["board"])}
            anchor = read_json(folder, "style.json").get("anchor")
            look = [row["path"] for row in state.get("references", [])] if settings.living(state) else []
            sheets = list(sketch_sheets(folder, shots))
            if settings.look_first(state):
                for sheet in sheets:
                    sheet.update(prompt=sketch_request(folder, shots, state, sheet),
                                 request=f"prompts/{Path(sheet['path']).stem}.json")
                board["send"] = ("Send each sheet's prompt exactly as it is with every file in attach, and save both "
                                 "at request before the call. To change the result change style.json, the plan or a "
                                 "shot's fixes, never the prompt")
            return {**board, **action(
                "board", "make_sketch", str(error), ["board", "usage"],
                sheets=sheets, attach=look or ([anchor] if anchor else []))}
        pending = pending or list(hashes)
    if pending:
        task = action("board", "accept_board", "Review " + ", ".join(pending), ["board"],
                      pending[0], len(hashes)-len(pending), len(hashes))
        return {**storyboard(folder, shots, state), **task}
    def reference(error):
        if strict and isinstance(error, continuity.NeedReference):
            return action("references", "ask_reference", str(error), ["masters"])
        drawn = [view["path"] for view in unreviewed(folder, shots)]
        if settings.author_images(state) and drawn and str(error).startswith("UNREVIEWED_MASTER"):
            return action("references", "accept_masters", "Show the sheet to the author without inspecting it",
                          ["masters"], show=list(dict.fromkeys(drawn)))
        return action("references", "make_reference", str(error), ["masters", "usage"])

    # A master that one shot still lacks holds back that shot only.
    waiting = {}
    try:
        cards = bindings(root, folder, shots, state, waiting if strict else None)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        return reference(error)

    for target in ("draft", "final"):
        images = target == "draft"
        stage = "images" if images else "clips"
        items = [(sh, key) for sh in shots for key in (slots(sh) if images else clip_slots([sh]))]
        blocked = {}
        ready = 0
        for sh, key in items:
            if sh["id"] in blocked or sh["id"] in waiting:
                continue
            result = slot_action(folder, sh, key, state, cards)
            if result is None:
                ready += 1
                continue
            task, reason, extra = result
            if task == "blocked":
                blocked[sh["id"]] = (key, reason)
                continue
            files = ["images", "usage"] if images else ["video"]
            if task == "accept_image" and sh.get("elements"):
                extra = dict(extra, table=elements.describe(sh), ask=elements.ASK)
            if task.startswith("inspect_"):
                files.append("reviewer")
            return action(stage, task, reason, files, key, ready, len(items), **extra)
        if waiting:
            return reference(next(iter(waiting.values())))
        if images:
            for sh in shots:
                if sh["kind"] == "graphic" and not scene_path(root, folder, sh["scene"]):
                    return action("scenes", "write_scene", "Missing scene " + sh["scene"], ["board"], sh["id"])
        if blocked:
            key, why = next(iter(blocked.values()))
            return action(stage, "blocked", why, ["fix"], key, ready, len(items))
        inputs = render_input(root, folder, shots, state, cards, target)
        try:
            record = render_version(folder, state, target, inputs)
        except (ValueError, OSError) as error:
            return action(target, "render_" + target, str(error), ["video"])
        version = dict(path=record["path"], sha256=record["sha256"], checks=RENDER_CHECKS)
        try:
            note = render_review(folder, target, record)
        except (ValueError, OSError) as error:
            return action(target, "inspect_" + target, str(error), ["video"], **version)
        try:
            require_pass(note, target)
        except ValueError as error:
            if render_blocked(note):
                if record.get("prior_blocks", 0) >= state["config"]["corrections"]["max_per_item"]:
                    return action(target, "blocked", "Render correction limit reached", ["fix"],
                                  review=note, **version)
                return action(target, "fix_" + target, "Repair the reviewed defects", ["video", "fix"],
                              review=note, **version)
            return action(target, "inspect_" + target, str(error), ["video"], **version)
        if state.get(target, {}).get("render") != record:
            return action(target, "accept_" + target, "Review " + record["path"], ["video"], path=record["path"])
    return action("done", "done", "Final approved", [], ready=1, path=record["path"])


LABELS = {
    "limit_reached": "Ліміт майже вичерпано: чекати чи продовжити", "accept_masters": "Прийняти аркуш еталонів",
    "write_story": "Заповнити факти й сюжет", "accept_story": "Погодити сюжет",
    "write_style": "Описати вигляд із референсу", "make_sketch": "Намалювати ескіз розкадровки",
    "keep_sketch": "Залишити погоджений ескіз", "save_request": "Зберегти запит кадру",
    "accept_look": "Погодити стиль за референсами",
    "ask_reference": "Попросити референс реального об’єкта",
    "write_board": "Підготувати розкадровку", "accept_board": "Погодити розкадровку",
    "make_reference": "Підготувати еталон або шар", "generate_image": "Створити кадр",
    "inspect_image": "Перевірити кадр", "reject_image": "Відхилити кадр", "accept_image": "Прийняти кадр",
    "write_scene": "Додати сцену", "render_draft": "Зібрати чернетку", "accept_draft": "Погодити чернетку",
    "make_clip": "Підготувати кліп", "inspect_clip": "Перевірити кліп", "reject_clip": "Відхилити кліп",
    "accept_clip": "Прийняти кліп", "render_final": "Зібрати фінал", "accept_final": "Погодити фінал",
    "inspect_draft": "Перевірити чернетку", "fix_draft": "Виправити чернетку",
    "inspect_final": "Перевірити фінал", "fix_final": "Виправити фінал",
    "done": "Готово", "blocked": "Вичерпано правки, потрібне рішення",
}


def pause(task, low, waived=None):
    """Ask the author once the account reserve is reached. Their word to continue leaves only a warning."""
    if waived:
        return dict(task, limit=waived)
    if not low or task["who"] == "user" or task["action"] == "done":
        return task
    return dict(task, action="limit_reached", who="user", resume=task["action"], read=["workflow/usage.md"],
                why=low + ". Чекати оновлення чи працювати далі? Ваше «продовжуй» знімає зупинку")


def status(task):
    p = task["progress"]
    who = "Автор" if task["who"] == "user" else "Агент"
    lines = [task["warning"]] if "warning" in task else []
    if "limit" in task:
        lines.append("⚠️ " + task["limit"])
    if "rows" in task:
        lines.extend(f"{owner} · планів {counts['shots']} · {counts['seconds']:g} с"
                     for owner, counts in task["totals"].items())
        lines.extend("Ескіз · " + path for path in task.get("sketches", []))
        detailed = any("view" in row for row in task["rows"])
        heads = ["План", "Що бачимо", *(["Ракурс", "Де опиниться"] if detailed else []), "Хто робить"]
        lines.extend(["| " + " | ".join(heads) + " |", "|" + "---|" * len(heads)])
        for row in task["rows"]:
            cells = [f"{row['id']} · {row['seconds']:g} с", row["what"]]
            if detailed:
                cells += [row["view"], "; ".join(f"{p['item']} → {p['to']}" for p in row.get("places", [])) or "—"]
            cells = [" ".join(cell.split()).replace("|", r"\|") for cell in [*cells, row["who"]]]
            lines.append("| " + " | ".join(cells) + " |")
        lines.extend(f"⚠️ {row['id']} спрощено · {row['simplified']['removed']} · {row['simplified']['why']}"
                     for row in task["rows"] if row.get("simplified"))
        lines.extend(f"Камера {row['id']} · {row['camera']}" for row in task["rows"] if row.get("camera"))
        cell = lambda value: " ".join(value.split()).replace("|", r"\|")
        if "images" in task:
            lines.extend(["", "Рух і кадри", "", "| План | Рух | Що відбувається | З’явиться лише в русі | Кадри |",
                          "|---|---|---|---|---|"])
            for row in task["rows"]:
                if row.get("frames") or row.get("motion"):
                    cells = [row["id"], row.get("motion", "—"), "; ".join(row.get("events", [])) or "—",
                             ", ".join(row.get("later", [])) or "—", row.get("frames", "—")]
                    lines.append("| " + " | ".join(map(cell, cells)) + " |")
            count = task["images"]
            lines.extend(["", f"Кадрів до малювання · стартових {count['start']} · кінцевих {count['end']} · "
                              f"видів еталонів {count['masters']}"])
            if task.get("look"):
                lines.extend(["", "Стиль · " + cell(task["look"])])
        for row in task["rows"]:
            if row.get("table"):
                lines.extend(elements.lines(row["id"], row["table"]))
        if "images" in task:
            lines.extend(["", "Точні об’єкти з еталоном"])
            lines.extend(f"- {s['name']} · {', '.join(s['shots'])} · сторони: {'; '.join(s['sides'])} · {s['why']}"
                         for s in task.get("subjects", []))
            if not task.get("subjects"):
                lines.append("- немає")
            if task.get("loose"):
                lines.append("Без еталона · " + ", ".join(task["loose"]) +
                             " · скажіть, якщо щось із цього має бути ідеально точним")
        elif task.get("subjects"):
            lines.extend(["", "Складні об’єкти"])
            lines.extend(f"- {s['name']} · {', '.join(s['shots'])} · сторони: {'; '.join(s['sides'])} · {s['why']}"
                         for s in task["subjects"])
        lines.append("")
    if task["action"] == "accept_look":
        lines.extend(["Стиль за референсами", ""])
        lines.extend(f"- {row['path']} · {row['kind']} · {' '.join(row['takes'].split())}"
                     for row in task["look"]["references"])
        lines.extend(["", "Малюємо як · " + task["look"]["medium"],
                      "Разом · " + " ".join(task["look"]["summary"].split()), "",
                      "Чи це той стиль? До вашого «так» нічого не малюється.", ""])
    if task["action"] in ("write_board", "write_style", "make_sketch", "keep_sketch", "save_request",
                          "ask_reference", "limit_reached"):
        lines.append(task["why"])
    if task["action"] in ("accept_image", "accept_masters") and task.get("show"):
        lines.append("Показати поруч · " + " · ".join(task["show"]))
    if task["action"] == "accept_image" and task.get("attached"):
        lines.append("Прикладено до запиту · " + " · ".join(task["attached"]))
    if task["action"] == "accept_image" and task.get("table"):
        lines.extend([*elements.lines(task["slot"], task["table"]), "", task["ask"], ""])
    lines.append("Епізод | Наступна дія | Слот | Хто | Готово на етапі\n"
                 f"{task['episode']} | {LABELS[task['action']]} | {task['slot'] or '—'} | {who} | "
                 f"{p['ready']}/{p['total']}")
    return "\n".join(lines)
