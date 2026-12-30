"""Local file workflow. No network, API keys or automatic approvals."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from zipfile import ZipFile

from workflow import topics

ROOT = Path(__file__).resolve().parent
STEPS = {
    "facts": (["idea.md"], "facts.md"),
    "concepts": (["idea.md", "facts.md"], "concepts.md"),
    "board": (["idea.md", "facts.md", "concepts.md", "style.json"], "board.md + shots.json"),
    "images": (["facts.md", "board.md", "shots.json", "style.json"], "prompts/ + media/"),
    "video": (["board.md", "shots.json", "style.json"], "prompts/"),
    "fix": (["facts.md", "board.md", "shots.json", "style.json", "attempts.md"], "attempts.md"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def slug(value):
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", value), "ID: a-z, 0-9, _ or -")
    return value


def read(path):
    return path.read_text(encoding="utf8")


def load(path):
    return json.loads(read(path))


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def new(folder, idea, style, video_style=None, topic="general"):
    topics.resolve({"topic": topic})
    require(idea.strip(), "An idea is required")
    look = load(ROOT / "styles" / (slug(style) + ".json"))
    motion = load(ROOT / "styles" / (slug(video_style or style) + ".json"))
    look.update(video=motion["video"], video_style=motion["id"])
    for key in ("image", "day", "night", "video"):
        require(look[key].strip(), f"Empty style field {key}")
    folder.mkdir(parents=True, exist_ok=False)
    for directory in ("media", "prompts"):
        (folder / directory).mkdir()
    save(folder / "style.json", look)
    save(folder / "state.json", dict(step="facts", topic=topic, pending_action="Check the premise",
         target=None, check_due=False, approved={}, needs_review=[], done=False,
         model="Google Flow / Veo 3.1 Lite", lengths=[4, 6, 8]))
    save(folder / "shots.json", [])
    for key, body in {
        "idea": idea,
        "facts": "# Verdict\n\n## Corrections\n\n## Fact sheet\n\n## Surprising fact\n\n## Sources",
        "concepts": "# Concepts\n\n## Selected story",
        "board": "# Main idea\n\n## Continuity details\n\n## Assumptions\n\n## Reviewed",
        "notes": "# Decisions and frame versions\n\n## Latest Drawing block",
        "attempts": "# Attempts\n\n|Shot|Model and mode|Frame|Prompt|Clip|Cost|Issue|Change|Result|\n|---|---|---|---|---|---|---|---|---|"
    }.items():
        (folder / f"{key}.md").write_text(body + "\n", encoding="utf8")


def context(folder, state):
    step = "images" if state["check_due"] else state["step"]
    inputs, output = STEPS[step]
    print(folder, read(folder / "state.json"))
    if state["check_due"]:
        print("Inspect the image only. Do not generate.")
    print(read(ROOT / "workflow/shared.md"), read(ROOT / f"workflow/{step}.md"))
    if step in ("board", "images", "video", "fix"):
        print(read(ROOT / "workflow/motion.md"))
    active = {topics.resolve(state)}
    active.update(topics.resolve(state, shot) for shot in load(folder / "shots.json"))
    for topic in sorted(active - {"general"}):
        directory = ROOT / "workflow/topics" / topic
        print(read(directory / "guide.md"))
        for excerpt in topics.MODULES[topic].excerpts(directory, step):
            print(excerpt)
    for name in ["notes.md", *inputs]:
        print(f"\n--- {name} ---\n{read(folder / name)}")
    if step == "board":
        print("Sample shot:", read(ROOT / "docs/shot.json"))
    print("Write to", output, "and update state.json and notes.md.")


def check_view(shot, camera):
    if re.fullmatch(r"(?:locked|static|fixed)(?: camera)?[.]?", camera.strip(), re.I):
        return
    evidence = shot.get("view_evidence")
    require(isinstance(evidence, dict) and evidence.get("camera") == camera
            and evidence.get("coverage") in ("visible-only", "multi-view")
            and isinstance(evidence.get("basis"), str) and evidence["basis"].strip(),
            f"ALERT {shot['id']}: unverified camera path. Lock camera or document view coverage.")
    if re.search(r"orbit|around|arc\b|360|reverse angle|rear view", camera, re.I):
        require(evidence["coverage"] == "multi-view",
                f"ALERT {shot['id']}: orbit needs matching views or a model. Use a locked detail.")


def validate(shots, state):
    require(isinstance(shots, list) and shots, "Add shots to shots.json")
    ids = set()
    total = 0
    for shot in shots:
        name = shot["id"]
        require(re.fullmatch(r"s[0-9]{2,}", name) and name not in ids, f"Shot ID: {name}")
        require(shot["start"] in ("cut", "continue"), f"{name}: start")
        if shot["start"] == "continue":
            require(ids and not prev["map"]["D"].strip(), f"{name}: invalid continuation")
        ids.add(name)
        require(shot["seconds"] in state["lengths"], f"{name}: unsupported duration for this model")
        require(0 <= shot["trim"] < shot["seconds"], f"{name}: invalid trim")
        total += shot["seconds"] - shot["trim"]
        require(len(shot["caption"].split()) <= 8, f"{name}: caption exceeds 8 words")
        require(shot["light"] in ("day", "night"), f"{name}: invalid lighting")
        require(type(shot["end_image"]) is bool and isinstance(shot["uses"], list), f"{name}: invalid fields")
        for field in ("frame", "end", "camera", "risk", "role"):
            require(shot[field].strip(), f"{name}: {field}")
        topics.validate(shot, state)
        check_view(shot, shot["camera"])
        groups = shot["map"]
        require(set(groups) == set("ABCD") and all(isinstance(x, str) for x in groups.values()),
                f"{name}: expected strings for groups A–D")
        require(any(groups[k].strip() for k in "BCD"), f"{name}: missing action")
        if groups["D"].strip() and shot["end_image"]:
            print(f"Warning — {name}: D may disappear before the end frame")
        prev = shot
    return total


def build(shot, style, state, draft=False):
    name = shot["id"]
    groups = shot["map"]
    start = f"Vertical 9:16. {shot['frame']} No text, signatures or logos. " + style["image"]
    start += " " + style[shot["light"]]
    lines = [style["video"], "CAMERA: " + shot["camera"]]
    for key, label in zip("BCD", ("MOTION", "CHANGING", "NEW")):
        if groups[key].strip():
            lines.append(f"{label}: {groups[key]}")
    lines.append("END: " + shot["end"])
    if shot.get("sound"):
        lines.append("SOUND: " + shot["sound"] + ", ambient only.")
    lines.append("Everything else keeps its place, shape and count.")
    settings = f"{state['model']} · 9:16 · {shot['seconds']} s"
    if shot["trim"]:
        settings += f" · trim start {shot['trim']} s"
    refs = []
    if not draft:
        require(not state["check_due"] and name not in state["needs_review"],
                f"{name}: review required")
        for slot in (["start", "end"] if shot["end_image"] else ["start"]):
            key = name + "-" + slot
            require(state["approved"].get(key), f"Missing approval for {key}")
            refs.append(state["approved"][key])
    else:
        settings = "DRAFT · " + settings
    return "\n".join([settings, *refs, "\nIMAGE", start, "\nVIDEO", *lines])



def asset(folder, rel, directory, suffixes):
    require(isinstance(rel, str) and rel, f"Missing file path in {directory}/")
    path = Path(rel)
    require(not path.is_absolute() and path.parts[:1] == (directory,)
            and ".." not in path.parts, f"Invalid path {rel}")
    file = folder / path
    require(file.resolve().is_relative_to(folder.resolve() / directory)
            and file.is_file() and file.stat().st_size and file.suffix.lower() in suffixes,
            f"Check file {rel}")
    return file


def collect(folder, shots, state):
    """Collect only approved local assets. Visual QA stays with the agent."""
    total = validate(shots, state)
    require(not state["check_due"] and not state["needs_review"], "Review frames first")
    files = []
    guide = [f"# {folder.name} · 9:16 · {total} s after editing", state["model"],
             "Load the frames into the matching slots in the generator. Paste the English motion prompt.",
             "After generation, trim the start as indicated and add captions in the editor."]
    for shot in shots:
        name = shot["id"]
        guide.extend(["", f"## {name} · {shot['seconds']} s · trim {shot['trim']} s"])
        for slot in (["start", "end"] if shot["end_image"] else ["start"]):
            key = name + "-" + slot
            ref = state["approved"].get(key)
            require(ref, f"Missing approval for {key}")
            image = asset(folder, ref, "media", (".png", ".jpg", ".jpeg", ".webp"))
            with image.open("rb") as stream:
                sig = stream.read(12)
            kind = image.suffix.lower()
            valid = {".png": sig.startswith(b"\x89PNG\r\n\x1a\n"),
                     ".jpg": sig.startswith(b"\xff\xd8\xff"),
                     ".jpeg": sig.startswith(b"\xff\xd8\xff"),
                     ".webp": sig[:4] == b"RIFF" and sig[8:] == b"WEBP"}
            require(valid[kind], f"Unknown format {ref}")
            files.append((image, key + kind))
            label = "Start" if slot == "start" else "End"
            guide.append(f"- {label} — {key}{kind}")
        prompt = asset(folder, shot.get("video_prompt"), "prompts", (".txt",))
        require(read(prompt).strip(), f"Empty prompt {name}")
        cameras = re.findall(r"^[ \t]*CAMERA:[ \t]*(.*)$", read(prompt), re.I | re.M)
        require([c.strip() for c in cameras] == [shot["camera"].strip()],
                f"ALERT {name}: include exactly one CAMERA line matching the storyboard")
        files.append((prompt, name + "-motion.txt"))
        guide.extend([f"- Motion — {name}-motion.txt", f"- Caption — {shot['caption']}"])
    return files, guide


def snapshot(shots, files, state):
    return {"topic": topics.resolve(state), "shots": shots, "assets": {
        key: [str(file.name), hashlib.sha256(file.read_bytes()).hexdigest()]
        for file, key in files}}


def check_observations(shots, state, observations):
    for shot in shots:
        module = topics.MODULES.get(topics.resolve(state, shot))
        for role in (["start", "end"] if shot["end_image"] else ["start"]):
            slot = f"{shot['id']}-{role}"
            note = observations.get(slot)
            if module:
                module.check_review(slot, note)
            else:
                require(isinstance(note, str) and note.strip(), f"Missing visual inspection for {slot}")


def review(folder, shots, state, observations, continuity):
    """Record the agent's visual inspection. Never infer quality from file metadata."""
    files, _ = collect(folder, shots, state)
    require(continuity.strip(), "Missing sequence comparison")
    check_observations(shots, state, observations)
    state["visual_review"] = dict(snapshot=snapshot(shots, files, state),
                                  frames=observations, continuity=continuity)
    save(folder / "state.json", state)


def pack(folder, shots, state):
    files, guide = collect(folder, shots, state)
    require(state.get("visual_review", {}).get("snapshot") == snapshot(shots, files, state),
            "ALERT: missing or stale visual review. Inspect all frames and run review.")
    recorded = state["visual_review"]
    check_observations(shots, state, recorded.get("frames", {}))
    report = folder / "review.json"
    if report.exists():
        current = load(report)
        require(all(current.get(k) == recorded.get(k) for k in ("frames", "continuity")),
                "ALERT: review.json changed. Recheck before packing.")
    output = folder / "exports"
    require(not output.is_symlink(), "Check folder exports")
    output.mkdir(exist_ok=True)
    version = 1
    while (target := output / f"{folder.name}-v{version:02}.zip").exists():
        version += 1
    with ZipFile(target, "x") as archive:
        archive.writestr("START.md", "\n".join(guide) + "\n")
        for file, key in files:
            archive.write(file, key)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("styles")
    for cmd in ("new", "context", "check", "build", "review", "pack"):
        p = sub.add_parser(cmd)
        p.add_argument("id", type=slug)
        if cmd == "new":
            p.add_argument("idea")
            p.add_argument("--style", default="ink")
            p.add_argument("--video-style")
            p.add_argument("--topic", choices=topics.CHOICES, default="general")
        if cmd == "build":
            p.add_argument("shot")
            p.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    if args.command == "styles":
        for path in sorted((ROOT / "styles").glob("*.json")):
            print(path.stem, "—", load(path)["image"][:90])
        return
    folder = ROOT / "episodes" / args.id
    require(not folder.is_symlink(), "Expected a regular episode directory")
    if args.command == "new":
        new(folder, args.idea, args.style, args.video_style, args.topic)
        print(folder)
        return
    state = load(folder / "state.json")
    if args.command == "context":
        context(folder, state)
        return
    shots = load(folder / "shots.json")
    if args.command == "review":
        report = load(folder / "review.json")
        review(folder, shots, state, report["frames"], report["continuity"])
        print("Recorded visual review")
        return
    if args.command == "pack":
        print(pack(folder, shots, state))
        return
    total = validate(shots, state)
    if args.command == "check":
        print(f"{len(shots)} shots · edited duration {total} s · review {state['needs_review']}")
        if not 20 <= total <= 30:
            print("Outside the usual 20–30 second range. Check the brief.")
        return
    shot = next((s for s in shots if s["id"] == args.shot), None)
    require(shot, "Unknown shot")
    print(build(shot, load(folder / "style.json"), state, args.draft))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f"Check episode files or arguments — {error}")
