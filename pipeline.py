"""Derive the next action from episode files. Only explicit decisions write state."""
import json
import re
from pathlib import Path

import continuity
import quality as qa
from quality import require, read_json
from board import frames, validate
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


def plan_hashes(folder, shots, state):
    validate(shots, state, folder)
    creative = read_json(folder, "creative.json")
    qa.assess_creative(creative, qa.local(folder, "idea.md").read_text(encoding="utf8"), shots)
    hashes = {}
    for index, shot in enumerate(shots):
        key = shot["id"]
        prefix = (index, state["topic"], state["mode"])
        content = {k: v for k, v in shot.items() if k != "video_prompt"}
        hashes[key] = fingerprint(*prefix, content)
    return hashes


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
        return fingerprint({k: shot.get(k) for k in ("seconds", "move", "map", "end", "sound", "camera")},
                           read_json(folder, "style.json")["video"],
                           [state["approvals"][s]["sha256"] for s in slots(shot)])
    fields = ("frame", "light", "checks", "views", "uses", "topic", "no_subject")
    view = cards.get("@masters", {}).get(shot["id"], {})
    paths = {path: cards["@files"][path] for route in view.values() for v in route for path in v["files"]}
    refs = {k: cards[k] for k in shot["uses"] if k not in view}
    style = read_json(folder, "style.json")
    end = None
    if key.endswith("-end"):
        end = [shot["end"], shot["map"], state["approvals"].get(shot["id"]+"-start", {}).get("sha256")]
    return fingerprint({k: shot.get(k) for k in fields}, view, paths, refs, cards.get("@style"),
                       style["image"], style[shot["light"]], state["config"]["output"], state["topic"], end)


def verify_plan(root, folder, shots, state):
    require(state.get("story", {}).get("sha256") == story_hash(folder), "Missing or stale story")
    for name, digest in plan_hashes(folder, shots, state).items():
        require(state["board"].get(name, {}).get("sha256") == digest, f"{name}: missing or stale plan")
    return qa.references(root, folder, shots)


def prepare(root, folder, shots, state, key):
    cards = verify_plan(root, folder, shots, state)
    shot = by_slot(shots, key)
    require(key in slots(shot), "Expected image slot")
    packet = continuity.frame_inputs(shot, cards.get("@masters", {}), key)
    if key.endswith("-end"):
        start = shot["id"] + "-start"
        verify_frame(folder, shot, start, state, cards)
        packet["attach"].insert(0, state["approved"][start])
    packet["checks"] = {**qa.questions(shot), **packet["checks"]}
    state["prepared"][key] = media_hash(folder, shot, state, cards, key)
    save(folder / "state.json", state)
    return packet


def inspect_note(shot, key, masters, note):
    extra = continuity.frame_inputs(shot, masters, key)["checks"]
    qa.assess(note, {**qa.questions(shot), **extra}, key)


def evidence(folder, shot, key, state, cards, version):
    clip = key.endswith("-clip")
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
        image = qa.local(folder, version["path"])
        pixels = qa.decode(image, config=state["config"])
        if key.endswith("-end"):
            start = state["approved"][shot["id"] + "-start"]
            require(qa.decode(qa.local(folder, start), config=state["config"]) != pixels,
                    f"{key}: identical start and end pixels")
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
    require(choice["evidence"] == evidence(folder, shot, key, state, cards, version),
            f"{key}: inspection changed")
    return qa.local(folder, version["path"])


def review_slot(root, folder, shots, state, key, path, actor=None, words=None, reason=None):
    cards = verify_plan(root, folder, shots, state)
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
    else:
        if not key.endswith("-clip") and sh["id"] in cards.get("@masters", {}):
            require(state["prepared"].get(key) == version["plan"], f"{key}: prepare the reference packet first")
        note = evidence(folder, sh, key, state, cards, version)
        choice = qa.decision(state, "frame", actor, words)
        state["approved"][key] = path
        state["approvals"][key] = dict(choice, **version, evidence=note)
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


def accept(root, folder, shots, state, target, actor, words):
    choice = qa.decision(state, target, actor, words)
    story = story_hash(folder)
    if target == "story":
        state["story"] = dict(choice, sha256=story)
    elif target == "board":
        require(state.get("story", {}).get("sha256") == story, "Accept story first")
        hashes = plan_hashes(folder, shots, state)
        state["board"] = {k: state["board"][k] if state["board"].get(k, {}).get("sha256") == value
                          else dict(choice, sha256=value) for k, value in hashes.items()}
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


def slot_action(folder, sh, key, state, cards):
    clip = key.endswith("-clip")
    kind = "clip" if clip else "image"
    path = current(folder, key)
    rejected = state["rejections"].get(key, [])
    plan = media_hash(folder, sh, state, cards, key)
    if not path or any(r["path"] == path for r in rejected):
        failures = [r for r in rejected if r["plan"] == plan]
        limit = state["config"]["corrections"]["max_per_item"]
        if len(failures) > limit:
            return "blocked", failures[-1]["reason"], {}
        return ("make_clip" if clip else "generate_image"), "No usable version", {}
    version = version_info(folder, sh, key, state, cards)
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
        return "inspect_" + kind, "Review this exact version", version
    try:
        evidence(folder, sh, key, state, cards, version)
    except (ValueError, KeyError, TypeError, OSError) as error:
        return "reject_" + kind, str(error), version
    try:
        verify_frame(folder, sh, key, state, cards)
    except (ValueError, KeyError) as error:
        return "accept_" + kind, str(error), version
    return None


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


def next_action(root, folder, state, shots):
    """Read-only, stable action ordering. Never infer approval from a file alone."""
    def action(stage, name, reason, files, slot=None, ready=0, total=1, **extra):
        human = name == "blocked" or (name.startswith("accept_") and (
            state["mode"] == "guided" or (state["mode"] == "assisted" and
            name in ("accept_story", "accept_board", "accept_draft", "accept_final"))))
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
    try:
        hashes = plan_hashes(folder, shots, state)
    except (ValueError, TypeError, KeyError, OSError, AttributeError) as error:
        return action("board", "write_board", str(error), ["board", "motion"])
    pending = [k for k, v in hashes.items() if state["board"].get(k, {}).get("sha256") != v]
    if pending:
        summary = board_summary(shots, state["config"])
        task = action("board", "accept_board", "Review " + ", ".join(pending), ["board"],
                      pending[0], len(hashes)-len(pending), len(hashes))
        return {**summary, **task}
    try:
        cards = qa.references(root, folder, shots)
    except (ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        return action("references", "make_reference", str(error), ["masters", "usage"])

    for target in ("draft", "final"):
        images = target == "draft"
        stage = "images" if images else "clips"
        items = [(sh, key) for sh in shots for key in (slots(sh) if images else clip_slots([sh]))]
        blocked = {}
        ready = 0
        for sh, key in items:
            if sh["id"] in blocked:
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
            if task.startswith("inspect_"):
                files.append("reviewer")
            return action(stage, task, reason, files, key, ready, len(items), **extra)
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
    "write_story": "Заповнити факти й сюжет", "accept_story": "Погодити сюжет",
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


def status(task):
    p = task["progress"]
    who = "Автор" if task["who"] == "user" else "Агент"
    lines = [task["warning"]] if "warning" in task else []
    if task["action"] == "accept_board":
        lines.extend(f"{owner} · планів {counts['shots']} · {counts['seconds']:g} с"
                     for owner, counts in task["totals"].items())
        lines.extend(["| План | Що бачимо | Хто робить |", "|---|---|---|"])
        for row in task["rows"]:
            what = " ".join(row["what"].split()).replace("|", r"\|")
            lines.append(f"| {row['id']} · {row['seconds']:g} с | {what} | {row['who']} |")
        lines.append("")
    if task["action"] == "write_board":
        lines.append(task["why"])
    lines.append("Епізод | Наступна дія | Слот | Хто | Готово на етапі\n"
                 f"{task['episode']} | {LABELS[task['action']]} | {task['slot'] or '—'} | {who} | "
                 f"{p['ready']}/{p['total']}")
    return "\n".join(lines)
