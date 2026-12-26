"""Local file workflow. No network, API keys or automatic approvals."""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile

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
    require(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", value), "ID: a-z, 0-9, _ або -")
    return value


def read(path):
    return path.read_text(encoding="utf8")


def load(path):
    return json.loads(read(path))


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf8")


def new(folder, idea, style, video_style=None):
    require(idea.strip(), "Потрібна ідея")
    look = load(ROOT / "styles" / (slug(style) + ".json"))
    motion = load(ROOT / "styles" / (slug(video_style or style) + ".json"))
    look.update(video=motion["video"], video_style=motion["id"])
    for key in ("image", "day", "night", "video"):
        require(look[key].strip(), f"Порожнє поле стилю {key}")
    folder.mkdir(parents=True, exist_ok=False)
    for directory in ("media", "prompts"):
        (folder / directory).mkdir()
    save(folder / "style.json", look)
    save(folder / "state.json", dict(step="facts", pending_action="Перевірити ідею",
         target=None, check_due=False, approved={}, needs_review=[], done=False,
         model="Google Flow / Veo 3.1 Lite", lengths=[4, 6, 8]))
    save(folder / "shots.json", [])
    for key, body in {
        "idea": idea,
        "facts": "# Вердикт\n\n## Що виправити\n\n## Паспорт\n\n## Найцікавіше\n\n## Джерела",
        "concepts": "# Варіанти\n\n## Обрана історія",
        "board": "# Думка\n\n## Сталі ознаки\n\n## Припущення\n\n## Перевірено",
        "notes": "# Рішення і версії кадрів\n\n## Останній блок Малюю",
        "attempts": "# Спроби\n\n|План|Модель і режим|Кадр|Промпт|Кліп|Ціна|Проблема|Зміна|Результат|\n|---|---|---|---|---|---|---|---|---|"
    }.items():
        (folder / f"{key}.md").write_text(body + "\n", encoding="utf8")


def context(folder, state):
    step = "images" if state["check_due"] else state["step"]
    inputs, output = STEPS[step]
    print(folder, read(folder / "state.json"))
    if state["check_due"]:
        print("Тільки перевірка зображення. Не генерувати.")
    print(read(ROOT / "workflow/shared.md"), read(ROOT / f"workflow/{step}.md"))
    if step in ("board", "images", "video", "fix"):
        print(read(ROOT / "workflow/motion.md"))
    for name in ["notes.md", *inputs]:
        print(f"\n--- {name} ---\n{read(folder / name)}")
    if step == "board":
        print("Формат одного плану:", read(ROOT / "docs/shot.json"))
    print("Записати у", output, "і оновити state.json та notes.md.")


def validate(shots, state):
    require(isinstance(shots, list) and shots, "Додай плани до shots.json")
    ids = set()
    total = 0
    for shot in shots:
        name = shot["id"]
        require(re.fullmatch(r"s[0-9]{2,}", name) and name not in ids, f"ID плану: {name}")
        require(shot["start"] in ("cut", "continue"), f"{name}: start")
        if shot["start"] == "continue":
            require(ids and not prev["map"]["D"].strip(), f"{name}: неможливе продовження")
        ids.add(name)
        require(shot["seconds"] in state["lengths"], f"{name}: тривалість для цієї моделі")
        require(0 <= shot["trim"] < shot["seconds"], f"{name}: зріз")
        total += shot["seconds"] - shot["trim"]
        require(len(shot["caption"].split()) <= 8, f"{name}: титр довший за 8 слів")
        require(shot["light"] in ("day", "night"), f"{name}: світло")
        require(type(shot["end_image"]) is bool and isinstance(shot["uses"], list), f"{name}: поля")
        for field in ("frame", "end", "camera", "risk", "role"):
            require(shot[field].strip(), f"{name}: {field}")
        groups = shot["map"]
        require(set(groups) == set("ABCD") and all(isinstance(x, str) for x in groups.values()),
                f"{name}: потрібні рядки A–D")
        require(any(groups[k].strip() for k in "BCD"), f"{name}: немає дії")
        if groups["D"].strip() and shot["end_image"]:
            print(f"Увага — {name}: D може зникнути перед кінцевим кадром")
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
    settings = f"{state['model']} · 9:16 · {shot['seconds']} с"
    if shot["trim"]:
        settings += f" · зрізати початок {shot['trim']} с"
    refs = []
    if not draft:
        require(not state["check_due"] and name not in state["needs_review"],
                f"{name}: потрібна перевірка")
        for slot in (["start", "end"] if shot["end_image"] else ["start"]):
            key = name + "-" + slot
            require(state["approved"].get(key), f"Немає погодження {key}")
            refs.append(state["approved"][key])
    else:
        settings = "ЧЕРНЕТКА · " + settings
    return "\n".join([settings, *refs, "\nIMAGE", start, "\nVIDEO", *lines])



def asset(folder, rel, directory, suffixes):
    require(isinstance(rel, str) and rel, f"Бракує шляху до файла у {directory}/")
    path = Path(rel)
    require(not path.is_absolute() and path.parts[:1] == (directory,)
            and ".." not in path.parts, f"Неприпустимий шлях {rel}")
    file = folder / path
    require(file.resolve().is_relative_to(folder.resolve() / directory)
            and file.is_file() and file.stat().st_size and file.suffix.lower() in suffixes,
            f"Перевір файл {rel}")
    return file


def pack(folder, shots, state):
    """Collect only approved local assets. Visual QA stays with the agent."""
    total = validate(shots, state)
    require(not state["check_due"] and not state["needs_review"], "Спочатку перевір кадри")
    files = []
    guide = [f"# {folder.name} · 9:16 · {total} с після монтажу", state["model"],
             "Завантаж кадри у відповідні слоти генератора. Скопіюй англійський текст руху.",
             "Після генерації обріж початок за вказівкою і додай титри в редакторі."]
    for shot in shots:
        name = shot["id"]
        guide.extend(["", f"## {name} · {shot['seconds']} с · зрізати {shot['trim']} с"])
        for slot in (["start", "end"] if shot["end_image"] else ["start"]):
            key = name + "-" + slot
            ref = state["approved"].get(key)
            require(ref, f"Немає погодження {key}")
            image = asset(folder, ref, "media", (".png", ".jpg", ".jpeg", ".webp"))
            with image.open("rb") as stream:
                sig = stream.read(12)
            kind = image.suffix.lower()
            valid = {".png": sig.startswith(b"\x89PNG\r\n\x1a\n"),
                     ".jpg": sig.startswith(b"\xff\xd8\xff"),
                     ".jpeg": sig.startswith(b"\xff\xd8\xff"),
                     ".webp": sig[:4] == b"RIFF" and sig[8:] == b"WEBP"}
            require(valid[kind], f"Невідомий формат {ref}")
            files.append((image, key + kind))
            label = "Старт" if slot == "start" else "Кінець"
            guide.append(f"- {label} — {key}{kind}")
        prompt = asset(folder, shot.get("video_prompt"), "prompts", (".txt",))
        require(read(prompt).strip(), f"Порожній промпт {name}")
        files.append((prompt, name + "-motion.txt"))
        guide.extend([f"- Рух — {name}-motion.txt", f"- Титр — {shot['caption']}"])
    output = folder / "exports"
    require(not output.is_symlink(), "Перевір папку exports")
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
    for cmd in ("new", "context", "check", "build", "pack"):
        p = sub.add_parser(cmd)
        p.add_argument("id", type=slug)
        if cmd == "new":
            p.add_argument("idea")
            p.add_argument("--style", default="ink")
            p.add_argument("--video-style")
        if cmd == "build":
            p.add_argument("shot")
            p.add_argument("--draft", action="store_true")
    args = parser.parse_args()
    if args.command == "styles":
        for path in sorted((ROOT / "styles").glob("*.json")):
            print(path.stem, "—", load(path)["image"][:90])
        return
    folder = ROOT / "episodes" / args.id
    require(not folder.is_symlink(), "Потрібна звичайна папка ролика")
    if args.command == "new":
        new(folder, args.idea, args.style, args.video_style)
        print(folder)
        return
    state = load(folder / "state.json")
    if args.command == "context":
        context(folder, state)
        return
    shots = load(folder / "shots.json")
    if args.command == "pack":
        print(pack(folder, shots, state))
        return
    total = validate(shots, state)
    if args.command == "check":
        print(f"{len(shots)} планів · монтаж {total} с · перегляд {state['needs_review']}")
        if not 20 <= total <= 30:
            print("Поза типовим діапазоном серії 20–30 с. Звір із задумом.")
        return
    shot = next((s for s in shots if s["id"] == args.shot), None)
    require(shot, "Немає такого плану")
    print(build(shot, load(folder / "style.json"), state, args.draft))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f"Перевір файли ролика або параметри — {error}")
