"""Local file workflow. No network, API keys or automatic approvals."""
import argparse
import sys
import quality as qa
import settings
import usage
import pipeline
import renderer
from pipeline import slots, verify_frame, save
from board import validate
import typography
import json
import re
from pathlib import Path
import shutil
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


def new(folder, idea, style=None, video_style=None, topic=None, mode=None, model=None,
        duration=None, genre=None, overrides=None, reference=None, image_review="author"):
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
    pictures = [] if reference is None else list(reference) if isinstance(reference, (list, tuple)) else [reference]
    copies = []
    if pictures:
        require(video_style is None, "Choose --reference or --video-style. The reference sets the whole look")
        for number, picture in enumerate(pictures, 1):
            require(picture.is_file() and picture.suffix.lower() in qa.FORMATS,
                    "Expected a PNG, JPEG or WEBP reference image")
            qa.decode(picture, frame=False)
            name = "anchor" if number == 1 else f"reference-{number:02}"
            copies.append((picture, f"media/{name}{picture.suffix.lower()}"))
        anchor = copies[0][1]
        # The profile only lends its caption typography. The agent describes the look from every reference.
        look.update(id="reference", video_style="reference", anchor=anchor, image="", day="", night="", video="",
                    taken={}, shared=[], spirit="", look_uk="")
    typography.check_safe_area(look["typography"], config["safe_area"])
    assets = typography.check(ROOT / "styles/fonts" / slug(style), look["typography"])
    profile = load(ROOT / "models" / (slug(model) + ".json"))
    require(mode in qa.MODES and (duration is None or duration > 0), "Check mode and duration")
    folder.mkdir(parents=True, exist_ok=False)
    for directory in ("media", "sketches", "prompts", "clips", "audio", "scenes"):
        (folder / directory).mkdir()
    source = {}
    if copies:
        for picture, name in copies:
            shutil.copyfile(picture, folder / name)
        rows = [dict(path=name, sha256=pipeline.file_hash(folder, name)) for _, name in copies]
        source = {"reference": rows[0], "references": rows}
    typography.freeze(folder, look["typography"], assets)
    save(folder / "style.json", look)
    save(folder / "state.json", dict(schema=config["schema"], rules=settings.RULES, image_review=image_review, config=config, origins=origins, **source,
         model=profile["model"], lengths=profile["lengths"], end_frame=profile["end_frame"],
         profile=model, mode=mode, genre=genre, topic=topic, duration=duration,
         board={}, prepared={}, approvals={}, approved={}, rejections={}, renders={}))
    save(folder / "refs.json", {})
    save(folder / "review.json", {"frames": {}, "clips": {}})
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


def context(folder, state, step=None):
    task = pipeline.next_action(ROOT, folder, state, load(folder / "shots.json"))
    if step is None:
        step = {"story": "facts", "references": "masters", "images": "images",
                "board": "board", "scenes": "board"}.get(task["stage"], "video")
    inputs, output = STEPS[step]
    print(task)
    print(*settings.describe(state), sep="\n")
    if task["action"].startswith("inspect_"):
        print("Inspect the file only. Do not generate.")
    for file in task["read"]:
        if file != f"workflow/{step}.md":
            print(read(ROOT / file))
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
    print("Write to", output, "and run next again.")


def sentence(text):
    text = text.strip()
    return text if text.endswith((".", "!", "?")) else text + "."


def motion_lines(shot, style, state=None):
    """The exact generator prompt. Older episodes keep the short form their prompts were saved in."""
    groups = shot["map"]
    detailed = state is not None and settings.motion_detail(state)
    locked = shot.get("move", {}).get("kind") == "locked"
    camera = shot["camera"]
    if detailed and locked:
        camera += " The framing and focal length stay fixed for the whole shot."
    lines = [style["video"], "CAMERA: " + camera]
    for key, label in zip("BCD", ("MOTION", "CHANGING", "NEW")):
        if groups[key].strip():
            lines.append(f"{label}: {groups[key]}")
    if not detailed:
        lines.append("END: " + shot["end"])
        if shot.get("sound"):
            lines.append("SOUND: " + shot["sound"] + ", ambient only.")
        lines.append("Preserve physical continuity as the framing changes.")
        return lines
    lines.append("TIMING: " + " ".join(
        f"{beat['from']:g} to {beat['to']:g} s: {sentence(beat['text'])}" for beat in shot["beats"]))
    lines.append("KEEP: " + " ".join([*map(sentence, shot.get("keep", [])),
                                      "Everything not named here stays in place and keeps its shape."]))
    end = "END: " + sentence(shot["end"])
    if shot.get("hold"):
        end += f" The camera and everything that moved then hold still for the last {shot['hold']:g} s."
    lines.append(end)
    if shot.get("sound"):
        lines.append("SOUND: " + qa.clause(shot["sound"]) + ", ambient only.")
    if not locked:
        lines.append("Preserve physical continuity as the framing changes.")
    return lines


def build(shot, style, state, draft=False, folder=None):
    ratio = settings.ratio(state["config"])
    start = f"{ratio}. {shot['frame']} No text, signatures or logos. " + style["image"]
    start += " " + style[shot["light"]]
    if shot["kind"] == "still":
        if not draft:
            require(folder is not None, "Episode folder required")
            shots = load(folder / "shots.json")
            cards = pipeline.verify_plan(ROOT, folder, shots, state)
            require(shot in shots, "Shot differs from board")
            verify_frame(folder, shot, shot["id"]+"-start", state, cards)
        return start
    lines = motion_lines(shot, style, state)
    header = f"{state['model']} · {ratio} · {shot['seconds']} s"
    if shot["trim"]:
        header += f" · trim start {shot['trim']} s"
    refs = []
    if not draft:
        require(folder is not None, "Episode folder required")
        shots = load(folder / "shots.json")
        cards = pipeline.verify_plan(ROOT, folder, shots, state)
        require(shot in shots, "Shot differs from board")
        for key in slots(shot):
            verify_frame(folder, shot, key, state, cards)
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


def inspect_note(shot, key, state, note):
    pipeline.inspect_note(shot, key, {}, note)
    module = topics.MODULES.get(topics.resolve(state, shot))
    if module:
        module.check_review(key, note)


def prepare(folder, shots, state, key):
    return pipeline.prepare(ROOT, folder, shots, state, key)


def approve(folder, shots, state, key, path, actor, words):
    pipeline.review_slot(ROOT, folder, shots, state, key, path, actor, words)


def collect(folder, shots, state):
    cards = pipeline.verify_plan(ROOT, folder, shots, state)
    pipeline.verify_acceptance(ROOT, folder, shots, state, cards, "draft")
    style = load(folder / "style.json")
    files = []
    guide = [f"# {folder.name} · {settings.ratio(state['config'])}", state["model"],
             "Load the indicated frames and paste the English motion prompt."]
    detailed = settings.motion_detail(state)
    if detailed:
        guide.append("If the generator refuses a clip because of its audio, delete the SOUND line and generate again.")
    for shot in shots:
        name = shot["id"]
        if not pipeline.clip_slots([shot]):
            continue
        pending = pipeline.slot_action(folder, shot, name + "-clip", state, cards)
        if not pending or pending[0] != "make_clip":
            continue
        guide.extend(["", f"## {name} · {shot['seconds']} s · trim {shot['trim']} s"])
        for key in slots(shot):
            image = verify_frame(folder, shot, key, state, cards)
            filename = key + image.suffix.lower()
            files.append((image, filename))
            guide.append(f"- {key.split('-')[-1].title()} — {filename}")
        prompt = asset(folder, shot.get("video_prompt"), "prompts", (".txt",))
        qa.compare_prompt(shot, read(prompt), "\n".join(motion_lines(shot, style, state)))
        files.append((prompt, name + "-motion.txt"))
        guide.append(f"- Motion — {name}-motion.txt")
        if detailed:
            guide.extend(pipeline.clip_checklist(shot))
    require(files, "No outstanding clips to package")
    return files, guide


def snapshot(files, state):
    return {"plan": state["draft"]["render"]["sha256"], "assets": {
        key: [str(file.name), qa.digest(file.read_bytes())] for file, key in files}}


def inspect_sequence(folder, shots, state):
    report = load(folder / "review.json")
    if settings.author_images(state):
        # The author accepted every frame and the assembled draft, so no image inspection is repeated here.
        return report
    require(set(report["frames"]) >= {k for shot in shots for k in slots(shot)},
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
    for cmd in ("new", "config", "context", "check", "next", "accept", "sketch", "prepare", "compare", "approve", "reject", "build", "draft", "final", "sheet", "review", "pack", "usage", "status"):
        p = sub.add_parser(cmd)
        p.add_argument("id", type=slug)
        if cmd == "new":
            p.add_argument("idea")
            p.add_argument("--config", type=Path)
            p.add_argument("--reference", type=Path, metavar="FILE", nargs="+",
                           help="The author's look references, read once at the start")
            p.add_argument("--style")
            p.add_argument("--video-style")
            p.add_argument("--topic", choices=topics.CHOICES)
            p.add_argument("--mode", choices=qa.MODES)
            p.add_argument("--genre", choices=["explainer", "story", "mood", "experiment"])
            p.add_argument("--duration", type=float)
            p.add_argument("--model", type=slug)
            p.add_argument("--image-review", choices=["author", "agent"], default="author")
        if cmd == "accept":
            p.add_argument("target", choices=["story", "look", "board", "masters", "draft", "final"])
        if cmd in ("approve", "prepare", "compare", "reject", "sheet"):
            p.add_argument("slot")
        if cmd in ("approve", "reject"):
            p.add_argument("path")
        if cmd == "reject":
            p.add_argument("--reason", required=True)
        if cmd == "sketch":
            p.add_argument("--keep", metavar="WORDS", nargs="?", const="",
                           help="Reuse the approved sheet. Older episodes need the author's words")
        if cmd in ("accept", "approve"):
            p.add_argument("--by", choices=["agent", "user"], required=True)
            p.add_argument("--words", required=True)
        if cmd == "usage":
            p.add_argument("phase", nargs="?", choices=["before", "after", "check", "summary", "continue"],
                           default="summary")
            p.add_argument("--words", help="With continue: the author's own words that lift the reserve")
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
            load(args.config) if args.config else None, args.reference, args.image_review)
        print(folder)
        return
    state = settings.episode(folder)
    if args.command == "config":
        print(*settings.describe(state), sep="\n")
        return
    if args.command == "usage":
        if args.phase == "continue":
            print(usage.waive(folder, args.words))
            return
        if args.phase == "before" and args.attempt:
            pipeline.check_before(ROOT, folder, state, args.attempt)
        raw = {} if args.phase == "summary" else json.load(sys.stdin)
        print(usage.track(folder, args.phase, args.attempt, raw, args.tokens, args.outcome, args.repair_of))
        return
    try:
        shots = qa.read_json(folder, "shots.json")
    except (OSError, ValueError):
        if args.command not in ("next", "status"):
            raise
        shots = []
    if args.command in ("next", "status"):
        task = pipeline.pause(pipeline.next_action(ROOT, folder, state, shots), usage.exhausted(folder),
                              usage.note(folder))
        if args.command == "status":
            print(pipeline.status(task))
        else:
            print(json.dumps(task, ensure_ascii=False, indent=None if "warning" in task else 2))
        return
    if args.command == "context":
        context(folder, state)
        return
    if args.command == "accept":
        pipeline.accept(ROOT, folder, shots, state, args.target, args.by, args.words)
        return
    if args.command == "reject":
        pipeline.review_slot(ROOT, folder, shots, state, args.slot, args.path, reason=args.reason)
        return
    if args.command == "sketch":
        print(*pipeline.record_sketch(ROOT, folder, shots, state, args.keep), sep="\n")
        return
    if args.command == "compare":
        print(pipeline.compare(ROOT, folder, shots, state, args.slot))
        return
    if args.command == "prepare":
        print(json.dumps(prepare(folder, shots, state, args.slot), indent=2))
        return
    if args.command == "approve":
        approve(folder, shots, state, args.slot, args.path, args.by, args.words)
        return
    if args.command in ("draft", "final"):
        print(renderer.render(ROOT, folder, shots, state, args.command))
        return
    if args.command == "sheet":
        print(renderer.sheet(ROOT, folder, shots, state, args.slot))
        return
    if args.command == "review":
        review(folder, shots, state)
        print("Recorded visual review")
        return
    if args.command == "pack":
        print(pack(folder, shots, state))
        return
    total = validate(shots, state, folder)
    if args.command == "check":
        pipeline.plan_hashes(folder, shots, state)
        pipeline.bindings(ROOT, folder, shots, state)
        print(f"{len(shots)} shots · duration {total:g} s")
        low, high = state["config"]["duration"]["usual"]
        if not low <= total <= high:
            print(f"Outside the usual {low}–{high} second range. Check the brief.")
        return
    shot = next((s for s in shots if s["id"] == args.shot), None)
    require(shot, "Unknown shot")
    require(shot["kind"] != "graphic" and "source" not in shot, "No prompt for this shot")
    print(build(shot, load(folder / "style.json"), state, args.draft, folder))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f"Check episode files or arguments — {error}")
