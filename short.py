"""Local file workflow. No network, API keys or automatic approvals."""
import argparse
import sys
import quality as qa
import settings
import usage
import continuity
import typography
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
    "masters": (["facts.md", "board.md", "shots.json", "style.json"], "refs.json"),
    "images": (["facts.md", "board.md", "shots.json", "style.json"], "prompts/ + media/"),
    "video": (["facts.md", "board.md", "shots.json", "style.json", "attempts.md"], "prompts/"),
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


def new(folder, idea, style=None, video_style=None, topic=None, mode=None, model=None,
        duration=None, genre=None, overrides=None):
    config, origins = settings.resolve(ROOT, overrides, style=style, topic=topic, mode=mode, model=model, genre=genre)
    defaults = config["defaults"]
    style, topic, mode, model, genre = (defaults[k] for k in ("style", "topic", "mode", "model", "genre"))
    topics.resolve({"topic": topic})
    require(idea.strip(), "An idea is required")
    look = load(ROOT / "styles" / (slug(style) + ".json"))
    motion = load(ROOT / "styles" / (slug(video_style or style) + ".json"))
    look.update(video=motion["video"], video_style=motion["id"])
    for key in ("image", "day", "night", "video"):
        require(look[key].strip(), f"Empty style field {key}")
    assets = typography.check(ROOT / "styles/fonts" / slug(style), look["typography"])
    profile = load(ROOT / "models" / (slug(model) + ".json"))
    require(mode in qa.MODES and (duration is None or duration > 0), "Check mode and duration")
    folder.mkdir(parents=True, exist_ok=False)
    for directory in ("media", "prompts"):
        (folder / directory).mkdir()
    typography.freeze(folder, look["typography"], assets)
    save(folder / "style.json", look)
    save(folder / "state.json", dict(schema=config["schema"], config=config, origins=origins, step="facts", topic=topic, pending_action="Check the premise",
         target=None, check_due=False, approved={}, needs_review=[], done=False,
         model=profile["model"], lengths=profile["lengths"], end_frame=profile["end_frame"],
         profile=model, mode=mode, genre=genre, duration=duration, approvals={}, issues=[]))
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
    print(folder, {key: state.get(key) for key in ("step", "mode", "genre", "topic", "model",
          "duration", "lengths", "end_frame", "pending_action", "target", "approved", "needs_review", "issues")})
    if state["check_due"]:
        print("Inspect the image only. Do not generate.")
    print(read(ROOT / f"workflow/{step}.md"))
    if step == "board":
        print(read(ROOT / "workflow/motion.md"), read(ROOT / "workflow/map.md"))
    if step in ("images", "video", "fix"):
        print(read(ROOT / "workflow/map.md"))
    if step in ("masters", "images", "fix"):
        print(read(ROOT / "workflow/usage.md"))
    if step in ("board", "masters", "images", "video", "fix"):
        cards = qa.references(ROOT, folder, load(folder / "shots.json"), strict=False)
        if step in ("images", "video"):
            cards = {k: (v["description"] if isinstance(v, dict) and "views" in v else v)
                     for k, v in cards.items()}
        print("References", cards)
    active = {topics.resolve(state)}
    active.update(topics.resolve(state, shot) for shot in load(folder / "shots.json"))
    for topic in sorted(active - {"general"}):
        directory = ROOT / "workflow/topics" / topic
        print(read(directory / "guide.md"))
        for excerpt in topics.MODULES[topic].excerpts(directory, "images" if step == "masters" else step):
            print(excerpt)
    for name in ["notes.md", *inputs]:
        body = read(folder / name)
        if name == "notes.md":
            body = body[-1600:]
        print(f"\n--- {name} ---\n{body}")
    if step == "board":
        print("Sample shot:", read(ROOT / "docs/shot.json"))
    print("Write to", output, "and update state.json and notes.md.")


def check_view(shot, camera):
    line = qa.camera(shot)
    require(camera == line, f"{shot['id']}: camera must match move: {line}")


def validate(shots, state):
    require(isinstance(shots, list) and shots, "Add shots to shots.json")
    ids, problems, total = set(), [], 0
    for index, shot in enumerate(shots):
        name = shot.get("id", index + 1) if isinstance(shot, dict) else index + 1
        try:
            check_shot(shot, state, ids, shots[index - 1] if index else None)
            ids.add(name)
            total += shot["seconds"] - shot["trim"]
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            problems.append(f"{name}: {error}")
    require(not problems, "\n".join(problems))
    require(set(state["needs_review"]) <= ids, "Unknown shot in needs_review")
    if state.get("duration") is not None:
        require(total == state["duration"], f"Expected {state['duration']} s, got {total} s")
    return total


def check_shot(shot, state, ids, prev):
    name = shot["id"]
    require(re.fullmatch(r"s[0-9]{2,}", name) and name not in ids, f"Shot ID: {name}")
    require(shot["start"] in ("cut", "continue"), f"{name}: start")
    if shot["start"] == "continue":
        require(prev and not prev["map"]["D"].strip(), f"{name}: invalid continuation")
    require(shot["seconds"] in state["lengths"], f"{name}: unsupported duration for this model")
    require(0 <= shot["trim"] < shot["seconds"], f"{name}: invalid trim")
    caption = shot["caption"]
    require(isinstance(caption, str) and len(caption.split()) <= state["config"]["captions"]["max_words"] and
            (re.search(r"[\u0400-\u04ff]", caption) or (caption == "" and shot.get("silent") is True)),
            f"{name}: expected Ukrainian caption within the configured word limit or explicit silent shot")
    require(shot["risk"] in ("low", "medium", "high"), f"{name}: invalid risk")
    if shot["risk"] == "high":
        require(qa.detail(shot.get("fallback")), f"{name}: missing fallback")
    qa.questions(shot)
    if shot["end_image"]:
        require(state.get("end_frame") is True, f"{name}: unsupported end frame")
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
        require(qa.detail(shot.get("transient_plan")), f"{name}: explain transient handling at the end")


def motion_lines(shot, style):
    groups = shot["map"]
    lines = [style["video"], "CAMERA: " + shot["camera"]]
    for key, label in zip("BCD", ("MOTION", "CHANGING", "NEW")):
        if groups[key].strip():
            lines.append(f"{label}: {groups[key]}")
    lines.append("END: " + shot["end"])
    if shot.get("sound"):
        lines.append("SOUND: " + shot["sound"] + ", ambient only.")
    lines.append("Preserve physical continuity as the framing changes.")
    return lines


def build(shot, style, state, draft=False, folder=None):
    name = shot["id"]
    ratio = settings.ratio(state["config"])
    start = f"{ratio}. {shot['frame']} No text, signatures or logos. " + style["image"]
    start += " " + style[shot["light"]]
    lines = motion_lines(shot, style)
    header = f"{state['model']} · {ratio} · {shot['seconds']} s"
    if shot["trim"]:
        header += f" · trim start {shot['trim']} s"
    refs = []
    if not draft:
        require(not state["check_due"] and name not in state["needs_review"],
                f"{name}: review required")
        for slot in (["start", "end"] if shot["end_image"] else ["start"]):
            key = name + "-" + slot
            require(folder is not None, "Pass the episode folder to verify the accepted files")
            verify_frame(folder, shot, key, state)
            refs.append(state["approved"][key])
    else:
        header = "DRAFT · " + header
    return "\n".join([header, *refs, "\nIMAGE", start, "\nVIDEO", *lines])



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


def verify_plan(folder, shots, state):
    choice = state.get("direction", {})
    cards = qa.references(ROOT, folder, shots)
    require(choice.get("sha256") == qa.plan_digest(ROOT, folder, shots, state, cards),
            "Missing or stale creative review. Recheck the plan.")
    qa.decision(state, "board", choice["by"], choice["words"])
    require(state.get("masters", {}) == cards.get("@masters", {}), "Master selection changed")


def direct(folder, shots, state, actor, words):
    validate(shots, state)
    choice = qa.decision(state, "board", actor, words)
    cards = qa.references(ROOT, folder, shots)
    choice["sha256"] = qa.plan_digest(ROOT, folder, shots, state, cards)
    state["masters"] = cards.get("@masters", {})
    if choice["sha256"] != state.get("direction", {}).get("sha256"):
        state.update(approvals={}, approved={}, prepared={})
    state.update(direction=choice, step="images", done=False, pending_action="Prepare next frame")
    state.pop("visual_review", None)
    save(folder / "state.json", state)


def slots(shot):
    for role in (["start", "end"] if shot["end_image"] else ["start"]):
        yield shot["id"] + "-" + role


def prepare(folder, shots, state, key):
    verify_plan(folder, shots, state)
    shot = next((sh for sh in shots if key in slots(sh)), None)
    require(shot, f"Unknown frame {key}")
    require(not state["check_due"] and state["step"] == "images", "Finish inspection or plan first")
    packet = continuity.frame_inputs(shot, state["masters"], key)
    if key.endswith("-end"):
        start = shot["id"] + "-start"
        verify_frame(folder, shot, start, state)
        packet["attach"].insert(0, state["approved"][start])
    packet["checks"] = {**qa.questions(shot), **packet["checks"]}
    state.setdefault("prepared", {})[key] = state["direction"]["sha256"]
    save(folder / "state.json", state)
    return packet


def inspect_note(shot, key, state, note):
    extra = continuity.frame_inputs(shot, state.get("masters", {}), key)["checks"]
    qa.assess(note, {**qa.questions(shot), **extra}, key)
    module = topics.MODULES.get(topics.resolve(state, shot))
    if module:
        module.check_review(key, note)


def approve(folder, shots, state, key, path, actor, words):
    verify_plan(folder, shots, state)
    shot = next((x for x in shots if key in slots(x)), None)
    require(shot, f"Unknown frame {key}")
    require(not state["check_due"] and shot["id"] not in state["needs_review"],
            f"{key}: inspect and resolve outstanding flags first")
    if shot["id"] in state["masters"]:
        require(state.get("prepared", {}).get(key) == state["direction"]["sha256"],
                f"{key}: prepare the reference packet first")
    image = asset(folder, path, "media", tuple(qa.FORMATS))
    qa.decode(image, config=state["config"])
    evidence = load(folder / "review.json")["frames"].get(key)
    inspect_note(shot, key, state, evidence)
    choice = qa.decision(state, "frame", actor, words)
    choice.update(path=path, sha256=qa.digest(image.read_bytes()), plan=state["direction"]["sha256"],
                  evidence=evidence)
    state.get("prepared", {}).pop(key, None)
    state["approved"][key] = path
    state["approvals"][key] = choice
    state.pop("visual_review", None)
    state["done"] = False
    save(folder / "state.json", state)


def verify_frame(folder, shot, key, state):
    path = state["approved"].get(key)
    choice = state.get("approvals", {}).get(key, {})
    require(choice and choice["path"] == path and choice["plan"] == state["direction"]["sha256"],
            f"{key}: missing or stale approval")
    qa.decision(state, "frame", choice["by"], choice["words"])
    image = asset(folder, path, "media", tuple(qa.FORMATS))
    require(choice["sha256"] == qa.digest(image.read_bytes()), f"{key}: stale approval, file changed")
    note = load(folder / "review.json")["frames"].get(key)
    inspect_note(shot, key, state, note)
    require(choice["evidence"] == note, f"{key}: inspection changed, reapprove")
    return image


def collect(folder, shots, state):
    total = validate(shots, state)
    require(state["step"] == "video", "Complete production before export")
    require(not state["check_due"] and not state["needs_review"], "Review frames first")
    require(not any(x["status"] == "blocked" for x in state["issues"]), "Resolve blocked issues")
    verify_plan(folder, shots, state)
    style = load(folder / "style.json")
    files = []
    ratio = settings.ratio(state["config"])
    guide = [f"# {folder.name} · {ratio} · {total} s after editing", state["model"],
             "Load the indicated frames and paste the English motion prompt. Trim and add captions in editing."]
    for shot in shots:
        name = shot["id"]
        guide.extend(["", f"## {name} · {shot['seconds']} s · trim {shot['trim']} s"])
        seen = set()
        for key in slots(shot):
            image = verify_frame(folder, shot, key, state)
            pixels = qa.decode(image, config=state["config"])
            require(pixels not in seen, f"{name}: identical start and end pixels")
            seen.add(pixels)
            filename = key + image.suffix.lower()
            files.append((image, filename))
            guide.append(f"- {key.split('-')[-1].title()} — {filename}")
        prompt = asset(folder, shot.get("video_prompt"), "prompts", (".txt",))
        qa.compare_prompt(shot, read(prompt), "\n".join(motion_lines(shot, style)))
        files.append((prompt, name + "-motion.txt"))
        guide.extend([f"- Motion — {name}-motion.txt", f"- Caption — {shot['caption']}"])
    if any(shot["caption"] for shot in shots) and "typography" in style:
        settings.check_canvas(state["config"], style["typography"])
        resources, hint = typography.handoff(folder, style["typography"])
        files.extend(resources)
        guide.insert(3, hint)
    return files, guide


def snapshot(files, state):
    return {"plan": state["direction"]["sha256"], "assets": {
        key: [str(file.name), qa.digest(file.read_bytes())] for file, key in files}}


def inspect_sequence(folder, shots, state):
    report = load(folder / "review.json")
    require(set(report["frames"]) == {k for shot in shots for k in slots(shot)},
            "Review exactly the required frame slots")
    qa.assess(report["continuity"], {"identity": "critical", "route": "critical",
              "sequence": "major"}, "continuity")
    return report


def review(folder, shots, state):
    files, _ = collect(folder, shots, state)
    report = inspect_sequence(folder, shots, state)
    state["visual_review"] = dict(snapshot=snapshot(files, state), report=report)
    save(folder / "state.json", state)


def pack(folder, shots, state):
    files, guide = collect(folder, shots, state)
    recorded = state.get("visual_review", {})
    require(recorded.get("snapshot") == snapshot(files, state), "Missing or stale visual review")
    require(recorded["report"] == inspect_sequence(folder, shots, state), "review.json changed")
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
    for cmd in ("new", "config", "context", "check", "direct", "prepare", "approve", "build", "review", "pack", "usage", "status"):
        p = sub.add_parser(cmd)
        p.add_argument("id", type=slug)
        if cmd == "new":
            p.add_argument("idea")
            p.add_argument("--config", type=Path)
            p.add_argument("--style")
            p.add_argument("--video-style")
            p.add_argument("--topic", choices=topics.CHOICES)
            p.add_argument("--mode", choices=qa.MODES)
            p.add_argument("--genre", choices=["explainer", "story", "mood", "experiment"])
            p.add_argument("--duration", type=int)
            p.add_argument("--model", type=slug)
        if cmd in ("approve", "prepare"):
            p.add_argument("slot")
        if cmd == "approve":
            p.add_argument("path")
        if cmd in ("direct", "approve"):
            p.add_argument("--by", choices=["agent", "user"], required=True)
            p.add_argument("--words", required=True)
        if cmd == "usage":
            p.add_argument("phase", nargs="?", choices=["before", "after", "summary"], default="summary")
            p.add_argument("attempt", nargs="?")
            p.add_argument("--tokens", type=int)
            p.add_argument("--repair-of", metavar="BASE")
            p.add_argument("--outcome", choices=["ok", "failed", "cancelled"], default="ok")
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
        new(folder, args.idea, args.style, args.video_style, args.topic, args.mode, args.model, args.duration, args.genre,
            load(args.config) if args.config else None)
        print(folder)
        return
    state = settings.episode(folder)
    if args.command == "config":
        print(*settings.describe(state), sep="\n")
        return
    if args.command == "usage":
        raw = {} if args.phase == "summary" else json.load(sys.stdin)
        print(usage.track(folder, args.phase, args.attempt, raw, args.tokens, args.outcome, args.repair_of))
        return
    if args.command == "status":
        print({key: state.get(key) for key in ("step", "mode", "pending_action", "needs_review", "issues")})
        return
    if args.command == "context":
        context(folder, state)
        return
    shots = load(folder / "shots.json")
    if args.command != "check" and "approvals" not in state:
        raise ValueError("Legacy episode. Preserve the original and follow docs/technical.md before exporting.")
    if args.command == "direct":
        direct(folder, shots, state, args.by, args.words)
        return
    if args.command == "prepare":
        print(json.dumps(prepare(folder, shots, state, args.slot), indent=2))
        return
    if args.command == "approve":
        approve(folder, shots, state, args.slot, args.path, args.by, args.words)
        return
    if args.command == "review":
        review(folder, shots, state)
        print("Recorded visual review")
        return
    if args.command == "pack":
        print(pack(folder, shots, state))
        return
    total = validate(shots, state)
    if args.command == "check":
        qa.references(ROOT, folder, shots)
        print(f"{len(shots)} shots · edited duration {total} s · review {state['needs_review']}")
        low, high = state["config"]["duration"]["usual"]
        if not low <= total <= high:
            print(f"Outside the usual {low}–{high} second range. Check the brief.")
        return
    shot = next((s for s in shots if s["id"] == args.shot), None)
    require(shot, "Unknown shot")
    if not args.draft:
        verify_plan(folder, shots, state)
    print(build(shot, load(folder / "style.json"), state, args.draft, folder))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f"Check episode files or arguments — {error}")
