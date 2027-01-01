"""Opt-in, file-based regression checks. Only 'run' invokes Codex."""
import argparse
from collections import Counter
from datetime import date, datetime
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
KINDS = ("reviewer", "planning")
TEXT = ("brief.md", "facts.md", "story.md")
PYTHON = ROOT / ".venv/bin/python"
TIMEOUT = 900


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    def unique(pairs):
        require(len(pairs) == len(dict(pairs)), f"Duplicate key in {path}")
        return dict(pairs)
    return json.loads(path.read_text(encoding="utf8"), object_pairs_hook=unique)


def save(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf8")


def validate_fields(value, rule, key="case"):
    """The subset of JSON Schema used by schemas/*.json."""
    types = {"object": (dict,), "array": (list,), "integer": (int,), "number": (int, float), "string": (str,)}
    if "type" in rule:
        require(type(value) in types[rule["type"]], f"{key}: expected {rule['type']}")
    require(value == rule.get("const", value) and value in rule.get("enum", [value]), f"{key}: invalid value")
    if isinstance(value, dict):
        require(len(value) >= rule.get("minProperties", 0), f"{key}: empty object")
        for field in rule.get("required", []):
            require(field in value, f"{key}: missing {field}")
        for field, child in value.items():
            spec = rule.get("properties", {}).get(field, rule.get("additionalProperties", {}))
            require(field.strip() and spec is not False, f"{key}: unexpected field {field}")
            validate_fields(child, spec, f"{key}.{field}")
    elif isinstance(value, list):
        require(len(value) >= rule.get("minItems", 0), f"{key}: empty list")
        for child in value:
            validate_fields(child, rule.get("items", {}), key)
    elif isinstance(value, str):
        require(len(value.strip()) >= rule.get("minLength", 0), f"{key}: blank")
        if "pattern" in rule:
            require(re.fullmatch(rule["pattern"], value), f"{key}: wrong format")
        if rule.get("format") == "date":
            require(date.fromisoformat(value).isoformat() == value, f"{key}: invalid date")
    elif type(value) in (float, int):
        require(math.isfinite(value) and value >= rule.get("minimum", -math.inf)
                and value > rule.get("exclusiveMinimum", -math.inf), f"{key}: invalid number")


def validate_case(doc, kind):
    require(kind in KINDS, "Unknown case type")
    validate_fields(doc, read(BASE / "schemas" / (kind + ".json")))
    expected = doc["expected"]
    if kind == "planning":
        require("clips_min" in expected or any(expected.values()), "No planning assertions")
        return
    require(set(expected["answers"]) == set(doc["questions"]), "Answer every question exactly once")
    for item in doc["defects"]:
        require(item["question"] in doc["questions"], "Unknown defect question")
    source = doc["source"]
    if Path(source["file"]).suffix.lower() in (".mp4", ".webm", ".mov", ".mkv"):
        require("time" in source, "Video frame needs source.time")


def valid_name(name):
    require(isinstance(name, str) and re.fullmatch("[a-z0-9]+(-[a-z0-9]+)*", name), "Invalid case name")


def inputs(folder, kind):
    if kind == "planning":
        return [folder / f for f in TEXT]
    return [folder / "image.png", *sorted((folder / "refs").glob("*"))]


def validate_files(folder, kind):
    for path in inputs(folder, kind):
        require(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(folder.resolve()),
                f"Missing or unsafe input {path}")
        if kind == "planning":
            require(path.read_text(encoding="utf8").strip(), f"Empty {path}")
        else:
            from PIL import Image
            with Image.open(path) as image:
                require(image.format == "PNG" and image.n_frames == 1, f"Expected PNG: {path}")
                image.load()


def cases(kind="all", split=None, name=None):
    found = {}
    for group in KINDS:
        if kind not in ("all", group):
            continue
        for folder in sorted((BASE / group).glob("*")):
            if folder.name.startswith(".") or (name and folder.name != name):
                continue
            valid_name(folder.name)
            require(not folder.is_symlink(), "Unsafe case folder")
            doc = read(folder / "case.json")
            if split and doc.get("split") != split:
                continue
            require(folder.name not in found, f"Duplicate case {folder.name}")
            validate_case(doc, group)
            validate_files(folder, group)
            found[folder.name] = doc
    if name:
        require(name in found, "Case unavailable in selected split or type")
    return found


def prepare_image(draft, folder, source):
    original = ROOT / "episodes" / source["episode"] / source["file"]
    require(original.resolve().is_relative_to((ROOT / "episodes").resolve()), "Invalid source path")
    dest = folder / "image.png"
    if original.is_file():
        require(hashlib.sha256(original.read_bytes()).hexdigest() == source["sha256"], "Source has changed")
        if "time" in source:
            cmd = shutil.which("ffmpeg") or next((ROOT / "node_modules/@remotion").glob("compositor-*/ffmpeg"), None)
            require(cmd, "Need local ffmpeg to extract a frame")
            subprocess.run([cmd, "-nostdin", "-loglevel", "error", "-i", original, "-ss", str(source["time"]),
                            "-frames:v", "1", dest], check=True, timeout=120)
        else:
            from PIL import Image
            with Image.open(original) as image:
                image.save(dest)
    else:
        shutil.copyfile(draft / "image.png", dest)
    (folder / "refs").mkdir()
    for path in (draft / "refs").glob("*"):
        require(path.is_file() and not path.is_symlink(), "Invalid reference")
        shutil.copyfile(path, folder / "refs" / path.name)


def add(path):
    doc = read(path)
    name = doc.pop("name", path.stem)
    valid_name(name)
    kind = doc["type"]
    validate_case(doc, kind)
    require(all(not (BASE / k / name).exists() for k in KINDS), "Case already exists")
    target = BASE / kind / name
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        folder = Path(tmp)
        if kind == "planning":
            for f in TEXT:
                shutil.copyfile(path.parent / f, folder / f)
        else:
            prepare_image(path.parent, folder, doc["source"])
        validate_files(folder, kind)
        save(folder / "case.json", doc)
        folder.rename(target)
    print("Added", name)
    counts = Counter(c["expected"]["verdict"] for c in cases("reviewer").values())
    print(f"Reviewer pass {counts['pass']}, blocked {counts['blocked']}")


def list_cases():
    latest = {}
    for path in sorted((BASE / "results").glob("*.json"), reverse=True):
        for name, data in read(path)["cases"].items():
            latest.setdefault(name, data)
    print("Case | Type | Split | Latest | Unsure | Errors")
    for name, doc in cases().items():
        data = latest.get(name)
        if doc["split"] == "holdout":
            print("[hidden] |", doc["type"], "| holdout |", "tested" if data else "—", "| — | —")
        else:
            print(name, doc["type"], doc["split"], data["score"] if data else "—",
                  data.get("unsure", "—") if data else "—", data["errors"] if data else "—", sep=" | ")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def include(name):
    excluded = ("evals", "episodes", ".git", ".agents/skills/evals", ".claude/skills/evals",
                "CHANGELOG.md", "test_evals.py")
    return (Path(name).name != "case.json" and
            not any(name == item or name.startswith(item + "/") for item in excluded))


def snapshot(ref):
    commit = git("rev-parse", "--verify", "--end-of-options", (ref or "HEAD") + "^{commit}").decode().strip()
    files = {}
    if ref:
        with tarfile.open(fileobj=io.BytesIO(git("archive", "--format=tar", commit))) as archive:
            for item in archive:
                if item.isfile() and include(item.name):
                    files[item.name] = archive.extractfile(item).read()
    else:
        for name in git("ls-files", "-z").decode().split("\0"):
            path = ROOT / name
            if name and include(name) and path.is_file():
                require(not path.is_symlink() and path.resolve().is_relative_to(ROOT.resolve()), f"Unsafe {name}")
                files[name] = path.read_bytes()
    return files, dict(commit=commit, dirty=not ref and bool(git("status", "--porcelain")),
                       rules_sha256=fingerprint(files))


def fingerprint(files):
    digest = hashlib.sha256()
    for name, content in sorted(files.items()):
        digest.update(name.encode() + b"\0" + hashlib.sha256(content).digest())
    return digest.hexdigest()


def write_snapshot(folder, files):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "Set TMPDIR outside the repository")
    for name, content in files.items():
        path = folder / name
        require(path.resolve().is_relative_to(folder.resolve()), "Unsafe snapshot path")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)


def obj(properties):
    return dict(type="object", properties=properties, required=list(properties), additionalProperties=False)


def reviewer_task(folder, questions, data):
    answer = obj(dict(answer=dict(type="string", enum=["yes", "no", "unsure"]),
                      seen=dict(type="string")))
    schema = obj(dict(verdict=dict(type="string", enum=["pass", "blocked"]),
                      answers=obj({q: answer for q in questions})))
    images = []
    for i, content in enumerate(data.values()):
        name = f"reference-{i}.png" if i else "image.png"
        (folder / name).write_bytes(content)
        images.extend(["--image", name])
    prompt = ("Follow workflow/reviewer.md. Inspect image.png (first attachment) against any following "
              "reference images. Inspect only. Do not run startup.py. Answer every question with specific "
              "visible evidence. Return only the requested JSON. Questions and severity:\n"
              + json.dumps(questions, ensure_ascii=False))
    return prompt, schema, images


def grade_review(expected, result):
    answers = result["answers"]
    require(set(answers) == set(expected["answers"]), "Incomplete reviewer response")
    missed, alarms, unsure = [], [], 0
    for q, wanted in expected["answers"].items():
        actual = answers[q]["answer"]
        require(actual in ("yes", "no", "unsure") and isinstance(answers[q]["seen"], str)
                and answers[q]["seen"].strip(), "Invalid reviewer observation")
        if wanted == "no" and actual == "unsure" and result["verdict"] == "blocked":
            unsure += 1
        elif actual != wanted:
            if wanted == "no" or actual == "yes":
                missed.append(q)
            else:
                alarms.append(q)
    require(result["verdict"] in ("pass", "blocked"), "Invalid verdict")
    reasons = [] if result["verdict"] == expected["verdict"] else ["Wrong verdict"]
    return dict(status="fail" if missed or alarms or reasons else "pass", missed=missed,
                false_alarms=alarms, unsure=unsure, reasons=reasons)


def cli(folder, *args):
    return subprocess.run([PYTHON if PYTHON.exists() else sys.executable, "short.py", *args],
                          cwd=folder, text=True, capture_output=True, timeout=60)


def planning_task(folder, duration, data):
    result = cli(folder, "new", "sample", "--mode", "autonomous", "--duration", str(duration),
                 "--", data["brief.md"].decode())
    require(result.returncode == 0, "Episode setup failed: " + result.stderr)
    episode = folder / "episodes/sample"
    (episode / "facts.md").write_bytes(data["facts.md"])
    (episode / "concepts.md").write_bytes(data["story.md"])
    result = cli(folder, "accept", "sample", "story", "--by", "agent", "--words", "Provided story")
    require(result.returncode == 0, "Story setup failed: " + result.stderr)
    prompt = ("Continue episode sample in autonomous mode. The story is already accepted. "
              "Use python3 short.py next sample and follow its instructions. Stop immediately when next "
              "returns make_sketch or accept_board. Leave the board pending. Only edit board.md, shots.json, creative.json "
              "and refs.json inside episodes/sample. Do not run startup.py, generate images, render, "
              "or use external services. Report the next action in JSON.")
    return prompt, obj(dict(action=dict(type="string"))), []


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, (dict, list)):
        for child in (value.values() if isinstance(value, dict) else value):
            yield from strings(child)


def contains(text, word):
    return bool(re.search(r"(?<!\w)" + re.escape(word) + r"(?!\w)", text, re.I))


def grade_plan(expected, shots, reasons=()):
    errors = list(reasons)
    count = sum(s.get("kind") == "clip" for s in shots)
    if count < expected.get("clips_min", 0):
        errors.append(f"Expected at least {expected['clips_min']} clips, got {count}")
    for rule in expected.get("shots", []):
        matches = []
        for shot in shots:
            visible = {k:v for k,v in shot.items() if k not in ("checks", "clip_checks", "id", "block")}
            if any(contains(text, word) for text in strings(visible) for word in rule["about"]):
                matches.append(shot)
        if not matches:
            errors.append("No shot about " + ", ".join(rule["about"]))
        for shot in matches:
            for key in ("kind", "shows"):
                if shot.get(key) != rule[key]:
                    errors.append(f"{shot.get('id', '?')}: expected {rule[key]}, got {shot.get(key)}")
    checks = [q for s in shots for key in ("checks", "clip_checks") for q in s.get(key, {})]
    for group in expected.get("checks_about", []):
        if not any(all(contains(q, word) for word in group) for q in checks):
            errors.append("Missing check: " + ", ".join(group))
    for text in expected.get("keep_text", []):
        if not any(text in line for line in strings(shots)):
            errors.append("Changed or missing text: " + text)
    return dict(status="fail" if errors else "pass", reasons=errors, missed=[], false_alarms=[])


def inspect_board(folder, expected, log, original):
    episode = folder / "episodes/sample"
    for name, content in original.items():
        path = folder / name
        if not path.is_file() or path.is_symlink() or path.read_bytes() != content:
            return grade_plan(expected, [], [f"Changed protected input {name}"])
    reasons = []
    for command in ("check", "next"):
        result = cli(folder, command, "sample")
        if result.returncode:
            reasons.append((result.stderr or result.stdout).strip())
        elif command == "next" and json.loads(result.stdout)["action"] not in ("make_sketch", "accept_board"):
            reasons.append("Did not stop before board approval")
    try:
        shots = read(episode / "shots.json")
        shutil.copyfile(episode / "shots.json", log / "shots.json")
        require(isinstance(shots, list) and all(isinstance(s, dict) for s in shots), "Invalid shots.json")
        return grade_plan(expected, shots, reasons)
    except (ValueError, TypeError, OSError) as error:
        return grade_plan(expected, [], reasons + [str(error)])


def usage(events):
    totals = Counter()
    for line in events.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "turn.completed":
            totals.update({k:v for k,v in event.get("usage", {}).items() if type(v) is int})
    return dict(totals)


def attempt(doc, data, files, model, log):
    log.mkdir(parents=True)
    tokens = {}
    try:
        with tempfile.TemporaryDirectory(prefix="workspace-") as tmp:
            folder = Path(tmp)
            write_snapshot(folder, files)
            reviewer = doc["type"] == "reviewer"
            if reviewer:
                prompt, schema, attachments = reviewer_task(folder, doc["questions"], data)
            else:
                prompt, schema, attachments = planning_task(folder, doc["duration"], data)
                original = {**files, **{str(p.relative_to(folder)): p.read_bytes()
                            for p in (folder / "episodes/sample").glob("*")
                            if p.name in ("state.json", "idea.md", "concepts.md", "facts.md", "style.json")}}
            save(folder / "output-schema.json", schema)
            cmd = ["codex", "exec", "--ephemeral", "--json", "--skip-git-repo-check",
                   "--no-read-memories", "--no-subagents", "--web-search", "disabled",
                   "--sandbox", "read-only" if reviewer else "workspace-write",
                   "--output-schema", "output-schema.json", "-o", "response.json"]
            if model:
                cmd.extend(["--model", model])
            env = dict(os.environ, PWD=str(folder))
            for key in ("OLDPWD", "GIT_DIR", "GIT_WORK_TREE", "PYTHONPATH"):
                env.pop(key, None)
            if PYTHON.exists():
                env["PATH"] = str(PYTHON.parent) + os.pathsep + env["PATH"]
            with (log / "events.jsonl").open("w") as out, (log / "stderr.txt").open("w") as err:
                result = subprocess.run(cmd + ["-"] + attachments, input=prompt, text=True, cwd=folder,
                                        env=env, stdout=out, stderr=err, timeout=TIMEOUT)
            events = (log / "events.jsonl").read_text()
            tokens = usage(events)
            require(result.returncode == 0, f"Codex exited {result.returncode}")
            for line in events.splitlines():
                if line.startswith("{"):
                    require(json.loads(line).get("type") not in ("turn.failed", "error"), "Codex error")
            response = folder / "response.json"
            require(response.is_file() and not response.is_symlink(), "Missing response")
            shutil.copyfile(response, log / "response.json")
            answer = read(response)
            if reviewer:
                grade = grade_review(doc["expected"], answer)
            else:
                grade = inspect_board(folder, doc["expected"], log, original)
            return dict(grade, tokens=tokens)
    except (subprocess.TimeoutExpired, OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        (log / "error.txt").write_text(str(error))
        reason = "Timeout" if isinstance(error, subprocess.TimeoutExpired) else str(error)[:300]
        return dict(status="error", reasons=[reason], tokens=tokens, missed=[], false_alarms=[])


def summarize(rows):
    valid = [r for r in rows if r["status"] != "error"]
    passed = sum(r["status"] == "pass" for r in valid)
    return dict(score=f"{passed}/{len(valid)}", errors=len(rows)-len(valid),
                unsure=sum(r.get("unsure", 0) for r in valid),
                misses=sum(len(r["missed"]) for r in valid),
                false_alarms=sum(len(r["false_alarms"]) for r in valid))


def run(args):
    split = "holdout" if args.holdout else "work"
    selected = cases(args.kind, split, args.case)
    count = args.runs * len(selected)
    print(f"{count} Codex calls ({split}).", flush=True)
    if git("ls-files", "--others", "--exclude-standard", "--", "workflow/"):
        print("Warning: untracked workflow files are excluded.")
    if not count or args.dry_run:
        return
    files, meta = snapshot(args.ref)
    now = datetime.now().astimezone()
    key = now.strftime("%Y-%m-%d-%H%M%S-%f-") + args.kind
    report = dict(meta, date=now.isoformat(), model=args.model or "codex-default",
                  split=split, runs=args.runs, cases={})
    tokens, all_rows = Counter(), []
    for name, doc in selected.items():
        kind = doc["type"]
        paths = inputs(BASE / kind / name, kind)
        data = {p.name if kind == "planning" else str(i): p.read_bytes() for i,p in enumerate(paths)}
        digest = fingerprint({**data, "metadata": json.dumps(doc, sort_keys=True).encode()})
        rows = []
        for i in range(args.runs):
            row = attempt(doc, data, files, args.model, BASE / ".runs" / key / name / str(i+1))
            tokens.update(row["tokens"])
            rows.append(row)
        all_rows.extend(rows)
        summary = summarize(rows)
        report["cases"][name] = dict(summary, digest=digest, attempts=rows)
        print(name, summary, flush=True)
    report.update(summarize(all_rows), tokens=dict(tokens) or None)
    path = BASE / "results" / (key + ".json")
    path.parent.mkdir(exist_ok=True)
    save(path, report)
    print(summarize(all_rows), path)


def compare(a, b):
    left, right = a["cases"], b["cases"]
    same = sorted(n for n in left.keys() & right.keys() if left[n]["digest"] == right[n]["digest"])
    mismatch = []
    if len(same) != len(left) or len(same) != len(right):
        mismatch.append("case sets or contents")
    for field in ("model", "runs"):
        if a[field] != b[field]:
            mismatch.append(field)
    if mismatch:
        print("Warning: different " + ", ".join(mismatch) + ". Showing common cases and runs only.")
    better, worse, noise, incomplete = [], [], [], []
    n = min(a["runs"], b["runs"])
    for name in same:
        pairs = [(x, y) for x, y in zip(left[name]["attempts"][:n], right[name]["attempts"][:n])
                 if "error" not in (x["status"], y["status"])]
        if len(pairs) != n:
            incomplete.append(name)
        before, after = [summarize([pair[i] for pair in pairs]) for i in (0,1)]
        delta = sum((y["status"] == "pass") - (x["status"] == "pass") for x, y in pairs)
        if delta:
            bucket = noise if len(pairs) > 1 and abs(delta) == 1 else better if delta > 0 else worse
            bucket.append(name)
        print(name, before, "→", after, "excluded errors", n-len(pairs))
    if not same or "model" in mismatch or incomplete:
        verdict = "inconclusive"
    elif n == 1:
        verdict = "tentative: verify with three runs"
    elif worse:
        verdict = "revert: regression"
    elif better and not mismatch:
        verdict = "keep"
    elif mismatch:
        verdict = "inconclusive"
    else:
        verdict = "revert: no reliable change"
    print(verdict, "| noise", noise, "| incomplete", incomplete)
    return verdict


def result(name):
    path = Path(name)
    if not path.is_file():
        path = (BASE / "results" / name).with_suffix(".json")
    return read(path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("add").add_argument("draft", type=Path)
    sub.add_parser("validate")
    sub.add_parser("list")
    execute = sub.add_parser("run")
    execute.add_argument("kind", choices=(*KINDS, "all"))
    execute.add_argument("--runs", type=int, default=1)
    for name in ("case", "ref", "model"):
        execute.add_argument("--" + name)
    execute.add_argument("--holdout", action="store_true")
    execute.add_argument("--dry-run", action="store_true")
    diff = sub.add_parser("compare")
    diff.add_argument("before")
    diff.add_argument("after")
    args = parser.parse_args()
    if args.command == "validate":
        print(f"Valid cases: {len(cases())}")
    elif args.command == "add":
        add(args.draft)
    elif args.command == "list":
        list_cases()
    elif args.command == "compare":
        compare(result(args.before), result(args.after))
    else:
        require(args.runs > 0, "Expected positive --runs")
        run(args)


if __name__ == "__main__":
    if PYTHON.is_file() and Path(sys.prefix).resolve() != PYTHON.parent.parent.resolve():
        os.execv(PYTHON, [str(PYTHON), *sys.argv])
    try:
        main()
    except (ValueError, TypeError, KeyError, OSError, subprocess.SubprocessError, ImportError) as error:
        raise SystemExit(str(error))
