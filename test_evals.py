"""Offline eval harness tests. Never call a real model."""
import contextlib
import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image
from evals import run as ev

ROOT = ev.ROOT


def review():
    return dict(name="private-example", schema=1, type="reviewer", title="Private label", split="work",
                questions={"Visible?": "critical"}, expected=dict(verdict="pass", answers={"Visible?": "yes"}),
                defects=[], source=dict(episode="sample", file="frame.png", sha256="1"*64),
                confirmed=dict(words="+", date="2027-01-01"))


def plan():
    return dict(name="number-study", schema=1, type="planning", title="Comparison", split="work",
                duration=8, expected=dict(shots=[dict(about=["compare"], shows="diagram", kind="graphic")]),
                source=dict(episode="sample"), confirmed=dict(words="+", date="2027-01-01"))


class Cases(unittest.TestCase):
    def setUp(self):
        capture = contextlib.redirect_stdout(io.StringIO())
        capture.__enter__()
        self.addCleanup(capture.__exit__, None, None, None)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.repo = self.tmp / "project"
        self.base = self.repo / "evals"
        shutil.copytree(ROOT / "evals/schemas", self.base / "schemas")
        self.draft = self.tmp / "draft.json"
        Image.new("RGB", (2, 2)).save(self.tmp / "image.png")
        for f in ev.TEXT:
            (self.tmp / f).write_text("A to B")
        change = patch.multiple(ev, BASE=self.base, ROOT=self.repo, PYTHON=Path(sys.executable))
        change.start()
        self.addCleanup(change.stop)

    def add(self, doc):
        ev.save(self.draft, doc)
        ev.add(self.draft)

    def test_confirmation_coverage_files_and_duplicates(self):
        for doc in (dict(review(), confirmed={}), dict(review(), expected=dict(answers={}, verdict="pass")),
                    dict(plan(), expected={}), dict(review(), name="../bad")):
            with self.assertRaises(ValueError):
                self.add(doc)
        self.assertFalse((self.base / "reviewer").exists())
        self.add(review())
        with self.assertRaises(ValueError):
            self.add(dict(plan(), name="private-example"))
        self.add(plan())
        self.assertEqual(len(ev.cases()), 2)
        (self.base / "planning/number-study/story.md").unlink()
        with self.assertRaisesRegex(ValueError, "story.md"):
            ev.cases()


    def test_all_review_answers(self):
        for want, outcomes in {"yes": ["pass", "alarm", "alarm"], "no": ["miss", "pass", "unsure"],
                               "unsure": ["miss", "alarm", "pass"]}.items():
            expected = dict(verdict="blocked", answers={"Q":want})
            for got, outcome in zip(("yes", "no", "unsure"), outcomes):
                result = dict(verdict="blocked", answers={"Q":dict(answer=got, seen="Visible edge")})
                grade = ev.grade_review(expected, result)
                self.assertEqual(grade["status"] == "pass", outcome in ("pass", "unsure"))
                self.assertEqual(bool(grade["missed"]), outcome == "miss")
                self.assertEqual(bool(grade["false_alarms"]), outcome == "alarm")
                self.assertEqual(ev.summarize([grade])["unsure"], int(outcome == "unsure"))
                result["verdict"] = "pass"
                failed = ev.grade_review(expected, result)
                self.assertEqual(failed["status"], "fail")
                if outcome == "unsure":
                    self.assertEqual(failed["missed"], ["Q"])
                    self.assertEqual(failed["unsure"], 0)

    def test_planning(self):
        expected = dict(clips_min=1, shots=[dict(about=["ride", "drift"], kind="clip", shows="real_motion")],
                        checks_about=[["inside", "edge"]], keep_text=["Author's exact text"])
        shot = dict(id="s01", frame="Drift!", kind="clip", shows="real_motion", checks={"Inside edge?":"critical"},
                    captions=[dict(text="Author's exact text")])
        self.assertEqual(ev.grade_plan(expected, [shot])["status"], "pass")
        for change, reason in [(dict(kind="graphic"), "s02: expected clip, got graphic"),
                               (dict(checks={}), "Missing check"), (dict(captions=[]), "Changed or missing")]:
            first = dict(shot)
            if "kind" not in change:
                first = {}
            grade = ev.grade_plan(expected, [first, dict(shot, id="s02", **change)])
            self.assertIn(reason, " ".join(grade["reasons"]))

    def test_comparisons(self):
        def report(n, passes):
            rows = [dict(status="pass" if i < passes else "fail", missed=[], false_alarms=[]) for i in range(n)]
            return dict(model="same", runs=n, cases={"alpha":dict(digest="equal", attempts=rows)})
        self.assertEqual(ev.compare(report(3, 1), report(3, 3)), "keep")
        self.assertIn("regression", ev.compare(report(3, 3), report(3, 1)))
        for n in (2, 3, 4, 10):
            self.assertIn("no reliable", ev.compare(report(n, n-1), report(n, n)))
            self.assertIn("no reliable", ev.compare(report(n, n), report(n, n-1)))
        self.assertIn("no reliable", ev.compare(report(3, 2), report(3, 2)))
        self.assertIn("tentative", ev.compare(report(1, 0), report(1, 1)))
        other = report(3, 3)
        other["cases"]["extra"] = other["cases"]["alpha"]
        with patch("builtins.print") as output:
            self.assertEqual(ev.compare(report(3, 0), other), "inconclusive")
            self.assertIn("Warning", output.call_args_list[0].args[0])
        self.assertEqual(ev.compare(report(3, 0), dict(report(3, 3), model="other")), "inconclusive")
        self.assertEqual(ev.compare(report(3, 0), dict(report(3, 3), cases={})), "inconclusive")

    def setup_runner(self):
        with patch.object(ev, "ROOT", ROOT):
            files = ev.snapshot(None)[0]
        for name, content in files.items():
            dest = self.repo / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(content)
        (self.repo / "workflow/marker").write_text("old")
        for file in ("CHANGELOG.md", ".agents/skills/evals/SKILL.md", ".claude/skills/evals/SKILL.md",
                     "episodes/private/state.json", "test_evals.py"):
            path = self.repo / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("secret")
        self.add(review())
        self.add(plan())
        self.add(dict(review(), name="hidden-item", split="holdout"))
        ev.git("init", "-q")
        ev.git("add", "-f", ".")
        ev.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "base")
        (self.repo / "workflow/marker").write_text("new")
        (self.repo / "workflow/extra").write_text("untracked")
        fake = self.tmp / "codex"
        fake.write_text("""#!/usr/bin/env python3
from pathlib import Path
import sys, json, shutil, os, time
args=sys.argv
def option(name):
    return args[args.index(name)+1]
prompt = sys.stdin.read()
root=Path.cwd()
assert not root.is_relative_to(Path(__file__).parent/'project')
for item in ('.git','CHANGELOG.md','evals','workflow/extra','test_evals.py','.agents/skills/evals',
             '.claude/skills/evals','episodes/private'):
    assert not Path(item).exists(), item
assert not list(root.rglob('case.json'))
for secret in ('private-example','Private label','hidden-item','number-study'):
    assert secret not in str(root)+str(args)+prompt
assert Path('workflow/marker').read_text() == os.environ['MARKER']
assert all(item in args for item in ('--ephemeral','--json','--skip-git-repo-check','--output-schema'))
assert Path(option('--output-schema')).is_file()
if os.getenv('FAIL')=='timeout':
    time.sleep(10)
if os.getenv('FAIL')=='model':
    sys.exit(3)
if option('--sandbox')=='read-only':
    assert args.index('-') < args.index('--image')
    assert Path(option('--image')).is_file()
    assert not Path("episodes").exists()
    value=dict(verdict="pass", answers={"Visible?":dict(answer="yes",seen="Two edges")})
else:
    assert option('--sandbox')=='workspace-write'
    folder=Path("episodes/sample")
    state=json.loads((folder/'state.json').read_text())
    assert state['mode']=='autonomous' and state['story']['by']=='agent'
    assert (folder/'concepts.md').read_text()=='A to B'
    shutil.copyfile('docs/creative.json',folder/'creative.json')
    (folder/'shots.json').write_text('['+Path('docs/shot.json').read_text()+']')
    value=dict(action='accept_board')
Path(option('-o')).write_text(json.dumps(value))
print(json.dumps(dict(type='turn.completed',usage=dict(input_tokens=3,output_tokens=1))))
""")
        fake.chmod(0o755)
        env = patch.dict(os.environ, PATH=str(self.tmp)+os.pathsep+os.environ["PATH"], MARKER="new", FAIL="")
        env.start()
        self.addCleanup(env.stop)

    def test_isolation_worktree_ref_and_errors(self):
        self.setup_runner()
        from argparse import Namespace
        args = Namespace(kind="all", runs=1, case=None, ref=None, model="test", holdout=False, dry_run=True)
        ev.run(args)
        self.assertFalse((self.base / ".runs").exists())
        args.dry_run = False
        ev.run(args)
        report = ev.read(next((self.base / "results").glob("*.json")))
        self.assertEqual(report["score"], "2/2", report)
        self.assertEqual(report["tokens"]["input_tokens"], 6)
        self.assertNotIn("hidden-item", report["cases"])
        os.environ["MARKER"] = "old"
        args.ref = "HEAD"
        args.kind = "reviewer"
        args.holdout = True
        ev.run(args)
        other = ev.read(next((self.base / "results").glob("*reviewer.json")))
        self.assertEqual(other["score"], "1/1", other)
        self.assertNotEqual(report["rules_sha256"], other["rules_sha256"])
        rows = report["cases"]["private-example"]["attempts"]
        for failure in ("model", "timeout"):
            os.environ["FAIL"] = failure
            with patch.object(ev, "TIMEOUT", 0.3):
                row = ev.attempt(review(), {"0":b"x"}, ev.snapshot("HEAD")[0], None, self.tmp / failure)
            self.assertEqual(row["status"], "error")
            self.assertIn("Timeout" if failure=="timeout" else "exited 3", row["reasons"][0])
            rows.append(row)
        self.assertEqual(ev.summarize(rows)["score"], "1/1")
        self.assertEqual(ev.summarize(rows)["errors"], 2)
