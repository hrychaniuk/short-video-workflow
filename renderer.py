"""Build a private, deterministic Remotion timeline. No external generation."""
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile

import board
import captions
import pipeline as flow
import quality as qa
from quality import require
import typography


# Room for the draft label of a clip, in canvas pixels.
LABEL = (280, 110)


def remotion(root, *args):
    require((root / "node_modules/.bin/remotion").is_file(), "Install locked dependencies with npm ci")
    command = ["npx", "--no-install", "remotion", *map(str, args)]
    result = subprocess.run(command, cwd=root, text=True, capture_output=True, shell=False)
    require(result.returncode == 0, (result.stderr or result.stdout or "Remotion failed")[-2000:])
    return result.stdout


def probe(root, path):
    return json.loads(remotion(root, "ffprobe", "-v", "error", "-show_streams", "-show_format",
                               "-of", "json", path))


def duration(info, stream):
    value = stream.get("duration") or info["format"]["duration"]
    seconds = float(value)
    require(math.isfinite(seconds) and seconds > 0, "Expected positive media duration")
    return seconds


def verify_clip(root, folder, shots, state, key, path):
    source = flow.by_slot(shots, key)
    require(key in flow.clip_slots(shots), "Expected original clip slot")
    info = probe(root, qa.local(folder, path))
    stream = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    formats = set(info["format"]["format_name"].split(","))
    allowed = {".mp4": "mp4", ".webm":"webm", ".mov":"mov"}
    require(stream and allowed.get(Path(path).suffix.lower()) in formats, f"{key}: unsupported clip format")
    config = state["config"]
    out = config["output"]
    w, h = stream["width"], stream["height"]
    require(w >= config["images"]["min_width"] and abs(w*out["height"] - h*out["width"]) <= out["height"],
            f"{key}: wrong clip dimensions {w}x{h}")
    seconds = duration(info, stream)
    needed = max(span["to"] for sh in shots if sh.get("source", sh["id"]) == source["id"]
                 for span in board.playback(sh, source))
    require(seconds >= needed, f"{key}: {seconds:g} s available, {needed:g} s required")
    return seconds


def sheet(root, folder, shots, state, key):
    task = flow.next_action(root, folder, state, shots)
    require(task["action"] == "inspect_clip" and key == task["slot"], "Inspect the pending clip only")
    seconds = verify_clip(root, folder, shots, state, key, task["path"])
    out = state["config"]["output"]
    fps = out["fps"]
    build = folder / "build"
    require(not build.is_symlink(), "Expected local build folder")
    build.mkdir(exist_ok=True)
    dest = build / (Path(task["path"]).stem + "-sheet.png")
    with tempfile.TemporaryDirectory(dir=build) as tmp:
        work = Path(tmp)
        public = work / "public"
        public.mkdir()
        file = qa.local(folder, task["path"])
        shutil.copyfile(file, public / file.name)
        props = dict(src=file.name, frames=math.ceil(seconds*fps))
        entry = work / "sheet.tsx"
        entry.write_text('import {Composition,registerRoot} from "remotion";\n'
                         'import {ClipSheet} from "../../../../remotion/ClipSheet";\n'
                         'registerRoot(()=> <Composition id="ClipSheet" component={ClipSheet} '
                         f'width={{{out["width"]*3}}} height={{{out["height"]*2}}} fps={{{fps}}} '
                         'durationInFrames={1} defaultProps={' + json.dumps(props) + '}/>);\n')
        remotion(root, "still", entry, "ClipSheet", work / "sheet.png", "--public-dir="+str(public))
        (work / "sheet.png").replace(dest)
    require(task["sha256"] == flow.file_hash(folder, task["path"]), "Clip changed during inspection")
    # The six moments of the sheet show where the clip is busy, so the final captions stay off the moving subject.
    captions.remember_room(folder, key, task["sha256"], qa.read_json(folder, "style.json")["typography"],
                           str(dest.relative_to(folder)), tiles=(3, 2))
    state.setdefault("sheets", {})[key] = dict(sha256=task["sha256"], plan=task["plan"],
        path=str(dest.relative_to(folder)), digest=qa.digest(dest.read_bytes()))
    flow.save(folder / "state.json", state)
    return dest


def spans(shot, source, fps):
    cursor, elapsed = 0, 0
    for item in board.playback(shot, source):
        elapsed += (board.time(item["to"])-board.time(item["from"]))/board.time(item["rate"])
        end = round(elapsed*fps)
        first, last = round(item["from"]*fps), round(item["to"]*fps)-1
        require(end > cursor and last >= first, "Playback segment shorter than one frame")
        yield dict(start=cursor, frames=end-cursor, first=first, last=last,
                   rate=item["rate"], reverse=item["reverse"])
        cursor = end


def timed(item, fps, length):
    start = round(item.get("from", 0)*fps)
    stop = round(item["to"]*fps) if "to" in item else length
    require(0 <= start < stop <= length, "Invalid overlay or caption timing")
    return dict(start=start, frames=stop-start)


def audio_tracks(root, folder, config, rows, blocks, total, publish):
    fps = config["output"]["fps"]
    levels = config["audio"]
    tracks = []
    def add(stem, start, length, voice=False, music=False):
        paths = [p for p in (folder / "audio").glob(stem + ".*") if p.is_file()
                 and p.suffix.lower() in ((".wav",) if voice else (".wav",".mp3",".m4a",".ogg",".aac",".flac"))]
        require(len(paths) <= 1, f"Ambiguous audio {stem}")
        if not paths:
            return
        path = qa.local(folder, "audio/" + paths[0].name)
        info = probe(root, path)
        stream = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
        require(stream, f"Invalid audio {path.name}")
        seconds = duration(info, stream)
        if voice:
            require(seconds <= length/fps, f"{stem}: voice {seconds:g} s exceeds block {length/fps:g} s")
        row = dict(src=publish(path), start=start, frames=length if music else min(length, math.ceil(seconds*fps)),
                   voice=voice, volume=1)
        if music:
            row.update(volume=10**(levels["music_db"]/20), under=10**(levels["music_under_voice_db"]/20))
        tracks.append(row)
    for key, (start, length) in blocks.items():
        add("voice-"+key, start, length, voice=True)
    for row in rows:
        add("sfx-"+row["id"], row["start"], row["frames"])
    add("music", 0, total, music=True)
    return tracks


def timeline(root, folder, shots, state, cards, target, publish):
    config = state["config"]
    out = config["output"]
    fps = out["fps"]
    style = qa.read_json(folder, "style.json")
    preset = style["typography"]
    files, _ = typography.handoff(folder, preset)
    faces = [dict(family=face["family"], weight=face["weight"], file=publish(qa.local(folder, "typography/" + name)))
             for name, face in preset.get("fonts", {}).items()]
    theme = dict(typography=dict(preset, file=publish(files[0][0])), fonts=faces)
    if style.get("texture"):
        theme["texture"] = publish(qa.local(folder, style["texture"]))
    face = board.caption_font(folder, config) if any(s["captions"] for s in shots) else None
    rows, blocks, originals = [], {}, {}
    cursor = 0
    for sh in shots:
        name, block = sh["id"], sh["block"]
        length = board.frames(sh["on_screen"], config)
        blocks.setdefault(block, [cursor, 0])[1] += length
        motion = sh.get("motion", "zoom")
        busy = (captions.busy_boxes(folder, sh.get("source", name) + "-start", preset)
                if preset.get("looks") and sh["kind"] != "graphic" else [])
        room = None
        if sh["kind"] != "graphic":
            first = originals[sh["source"]] if "source" in sh else sh
            moving = first["id"] + "-clip"
            room = captions.shot_room(
                folder, [(key, state["approvals"][key]) for key in flow.slots(first) if key in state["approvals"]],
                preset, (moving, state["approvals"][moving]["sha256"])
                if sh["kind"] == "clip" and target == "final" and moving in state["approvals"] else None)
            if room and sh["kind"] == "clip" and target == "draft":
                # The draft label of a clip stands in the top right corner of the safe area. It counts as
                # half busy: a caption avoids it where it can but never covers the subject to do so.
                wide, high = preset["canvas"]
                room = captions.marked(room, [wide * (1 - config["safe_area"]["right"]) - LABEL[0],
                                              high * config["safe_area"]["top"], *LABEL], 5)
        row = dict(id=name, start=cursor, frames=length, kind=sh["kind"], props=sh.get("props", {}),
                   transition=sh.get("transition","cut"), layers=[], playback=[],
                   motion=motion if isinstance(motion,dict) else {"kind":motion},
                   captions=[dict(**timed(c,fps,length), **board.set_caption(c, folder, config, face, busy, room))
                             for c in sh["captions"]],
                   overlays=[dict(**timed(o,fps,length), scene=o["scene"], props=o["props"])
                             for o in sh.get("overlays",[])])
        if sh["kind"] == "graphic":
            row["scene"] = sh["scene"]
            for key in sh.get("layers", []):
                item = cards[key]
                row["layers"].append(dict(id=key,src=publish(qa.local(folder,item["path"])),
                                          anchor=item["anchor"],pivot=item["pivot"]))
        else:
            source = originals[sh["source"]] if "source" in sh else sh
            slot = source["id"]+"-clip"
            if sh["kind"] == "clip" and target == "final":
                clip = flow.verify_frame(folder, source, slot, state, cards)
                if "source" not in sh:
                    verify_clip(root, folder, shots, state, slot, state["approved"][slot])
                row.update(src=publish(clip), playback=list(spans(sh,source,fps)))
            else:
                image = flow.verify_frame(folder, source, source["id"]+"-start", state, cards)
                row.update(kind="still",src=publish(image))
                if sh["kind"] == "clip":
                    require(target == "draft", "Placeholder forbidden in final")
                    row["placeholder"] = config["draft"]["placeholder_label"]
        originals[name] = sh
        rows.append(row)
        cursor += length
    audio = audio_tracks(root, folder, config, rows, blocks, cursor, publish)
    return dict(width=out["width"], height=out["height"], fps=fps, frames=cursor, target=target,
                safe=config["safe_area"], style=theme, shots=rows, clipAudio=config["audio"]["clip_audio"], audio=audio)


def build(root, folder, shots, state, cards, target):
    build_dir = folder / "build"
    require(not build_dir.is_symlink(), "Expected local build folder")
    build_dir.mkdir(exist_ok=True)
    public = build_dir / "public"
    require(not public.is_symlink(), "Expected local public folder")
    with tempfile.TemporaryDirectory(dir=build_dir) as tmp:
        stage = Path(tmp) / "public"
        stage.mkdir()
        def publish(path):
            require(path.is_file() and path.stat().st_size, f"Missing file {path.name}")
            name = qa.digest(path.read_bytes()) + path.suffix.lower()
            if not (stage / name).exists():
                shutil.copyfile(path, stage / name)
            return name
        data = timeline(root, folder, shots, state, cards, target, publish)
        if public.exists():
            public.rename(Path(tmp) / "previous")
        stage.rename(public)
    flow.save(build_dir / "timeline.json", data)
    entry = build_dir / "entry.tsx"
    require(not entry.is_symlink(), "Expected a regular entry file")
    names = sorted({s["scene"] for s in shots if s["kind"]=="graphic" and
                    (folder / "scenes" / (s["scene"]+".tsx")).is_file()})
    imports = [f'import Scene{i} from "../scenes/{name}";' for i,name in enumerate(names)]
    registry = ", ".join(f"{name}:Scene{i}" for i,name in enumerate(names))
    entry.write_text('\n'.join(['import {registerRoot} from "remotion";\nimport {episodeRoot} from "../../../remotion/Episode";',
                                'import data from "./timeline.json";', *imports,
                                'registerRoot(episodeRoot(data, {' + registry + '}));', '']),encoding="utf8")
    return entry


def render(root, folder, shots, state, target):
    task = flow.next_action(root, folder, state, shots)
    require(task["action"] == "render_"+target, "Complete the next action first: "+task["action"])
    cards = flow.verify_plan(root,folder,shots,state)
    inputs = flow.render_input(root,folder,shots,state,cards,target)
    entry = build(root,folder,shots,state,cards,target)
    exports = folder / "exports"
    require(not exports.is_symlink(), "Expected local exports")
    exports.mkdir(exist_ok=True)
    stem = folder.name+"-"+target
    last = flow.latest(folder,"exports",stem,(".mp4",))
    version = int(Path(last).stem.split("-v")[-1])+1 if last else 1
    dest = exports / f"{stem}-v{version:02}.mp4"
    require(not dest.is_symlink() and not dest.exists(), "Export already exists")
    args = ["--props="+str(entry.parent/"timeline.json"), "--public-dir="+str(entry.parent/"public"),
            "--codec="+state["config"]["output"]["codec"]]
    if target == "draft":
        args.append("--scale="+str(state["config"]["draft"]["scale"]))
    with tempfile.TemporaryDirectory(dir=exports) as tmp:
        output = Path(tmp) / dest.name
        remotion(root, "render", entry, "Episode", output, *args)
        require(output.is_file() and output.stat().st_size, "No output returned")
        require(not dest.exists(), "Export already exists")
        output.rename(dest)
    state["renders"][target] = dict(inputs=inputs, path=str(dest.relative_to(folder)),
                                    sha256=qa.digest(dest.read_bytes()),
                                    prior_blocks=flow.prior_blocks(folder, state, target))
    flow.save(folder / "state.json", state)
    return dest
