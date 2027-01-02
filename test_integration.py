"""Exercise the production contract in a temporary directory, without encoding video."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

import pipeline as flow
import quality as qa
import renderer
import settings
import short
from tests import support

ROOT = short.ROOT
HAS_NODE = (ROOT / "node_modules/.bin/remotion").is_file() and shutil.which("node")


class Integration(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "episodes/unit"
        short.new(self.folder, "A to B", mode="autonomous", duration=12, image_review="agent")
        self.state = settings.episode(self.folder)
        shared = dict(block="a", on_screen=3, captions=[])
        first = dict(shared, id="s01", kind="still", motion="pan", angle="front", framing="wide",
                     shows="real_still", reason="Pan over a static surface", uses=[], no_subject="Flat field",
                     frame="Blue field", light="day", checks={"Blue field?":"critical"},
                     elements=[dict(name="Поле", group="A", type="static"),
                               dict(name="Камера", group="camera", type="camera_move", direction="вправо")])
        second = short.load(ROOT / "tests/fixtures/clip.json")
        second.update(id="s02", angle="high", trim=3, on_screen=3, captions=[{"from":0,"to":3,"text":"Зміна"}],
                      overlays=[dict(scene="Counter",props=dict(x=0,y=0,**{"from":0,"to":1}))])
        third = dict(shared, id="s03", kind="graphic", scene="Compare",
                     shows="diagram", reason="Compare exact values", angle="front", framing="close",
                     props=dict(left=dict(label="A",value=40),right=dict(label="B",value=80)))
        self.shots = [first, second, third, dict(third, id="s04", scene="Example", props={})]
        self.mock_clip = None

    def task(self):
        return flow.next_action(ROOT, self.folder, self.state, qa.read_json(self.folder, "shots.json"))

    def assert_task(self, name):
        result = self.task()
        self.assertEqual(result["action"], name, result)
        self.assertEqual(result["who"], "agent")
        return result

    def accept(self, stage):
        self.assert_task("accept_" + stage)
        flow.accept(ROOT, self.folder, self.shots, self.state, stage, "agent", "Fixture checked")

    def inspect(self, kind):
        task = self.assert_task("inspect_" + kind)
        slot = task["slot"]
        report = qa.read_json(self.folder,"review.json")
        checks = ({"identity":"critical","motion":"critical"} if kind == "clip"
                  else flow.by_slot(self.shots, slot)["checks"])
        note = dict(reviewer="self", verdict="pass", **{k:task[k] for k in ("path","plan","sha256")},
                    answers={k:dict(answer="yes",seen="Unit fixture") for k in checks})
        if kind == "image":
            shot = flow.by_slot(self.shots, slot)
            support.mark(self.folder, shot, slot, self.state, note)
            cards = flow.bindings(ROOT, self.folder, self.shots, self.state)
            support.save_request(self.folder, shot, slot, self.state, cards, task["path"])
        report["clips" if kind=="clip" else "frames"][slot] = note
        flow.save(self.folder / "review.json", report)
        self.assert_task("accept_" + kind)
        flow.review_slot(ROOT,self.folder,self.shots,self.state,slot,task["path"],"agent","Fixture checked")

    def plan(self):
        self.assert_task("write_story")
        for name in ("facts.md","concepts.md"):
            (self.folder/name).write_text("A to B")
        self.accept("story")
        self.assert_task("write_board")
        flow.save(self.folder/"shots.json",self.shots)
        support.write_creative(self.folder, self.shots)
        self.assertEqual([s["shots"] for s in self.assert_task("make_sketch")["sheets"]], [["s01","s02","s03","s04"]])
        support.draw_sketch(self.folder, self.shots)
        flow.record_sketch(ROOT, self.folder, self.shots, self.state)
        self.accept("board")
        for _ in range(2):
            slot = self.assert_task("generate_image")["slot"]
            flow.prepare(ROOT,self.folder,self.shots,self.state,slot)
            Image.new("RGB",(720,1280),"blue").save(self.folder/f"media/{slot}-v01.png")
            self.inspect("image")
        self.assert_task("write_scene")
        (self.folder/"scenes/Example.tsx").write_text("export default () => null;")
        self.assert_task("render_draft")

    def build(self, target):
        self.assert_task("render_" + target)
        cards = flow.verify_plan(ROOT,self.folder,self.shots,self.state)
        entry = renderer.build(ROOT,self.folder,self.shots,self.state,cards,target)
        self.assertIn('import Scene0 from "../scenes/Example"',entry.read_text())
        data = qa.read_json(self.folder,"build/timeline.json")
        self.assertEqual(data["frames"],12*data["fps"])
        self.assertEqual([row["start"] for row in data["shots"]], [0,90,180,270])
        # A renderer receipt is a test double, never a playable file.
        receipt = self.folder / (target+".fixture")
        receipt.write_text("test receipt")
        self.state["renders"][target] = dict(
            inputs=flow.render_input(ROOT,self.folder,self.shots,self.state,cards,target),
            path=receipt.name,sha256=qa.digest(receipt.read_bytes()))
        task = self.assert_task("inspect_" + target)
        report = qa.read_json(self.folder, "review.json")
        report[target] = dict(reviewer="self", verdict="pass", path=task["path"], sha256=task["sha256"],
                              answers={k: dict(answer="yes", seen="Fixture checked") for k in task["checks"]})
        flow.save(self.folder / "review.json", report)
        self.accept(target)
        return data

    def test_full_path_without_encoding(self):
        self.plan()
        real_latest = flow.latest
        def lookup(folder, directory, key, suffixes):
            if directory == "exports":
                return self.state["renders"].get(key.split("-")[-1],{}).get("path")
            if directory == "clips":
                return self.mock_clip
            return real_latest(folder,directory,key,suffixes)
        with patch.object(flow,"latest",lookup), patch.object(renderer,"verify_clip",return_value=6):
            with self.assertRaisesRegex(ValueError,"render_draft"):
                renderer.render(ROOT,self.folder,self.shots,self.state,"final")
            draft = self.build("draft")
            self.assertIn("placeholder", draft["shots"][1])
            self.assert_task("make_clip")
            # The handoff accepts only the prompt that build prints, with its timed beats.
            clip = self.shots[1]
            clip["video_prompt"] = "prompts/s02-video-v01.txt"
            video = short.build(clip, short.load(self.folder/"style.json"), self.state, True).split("\nVIDEO\n")[1]
            (self.folder/clip["video_prompt"]).write_text(video)
            self.assertIn("TIMING: 0 to 1 s: The first particles enter at the top.", video)
            files, guide = short.collect(self.folder, self.shots, self.state)
            self.assertIn("s02-motion.txt", [name for _, name in files])
            self.assertTrue(any("delete the SOUND line" in line for line in guide))
            (self.folder/clip["video_prompt"]).write_text(video.replace("TIMING:", "ORDER:"))
            with self.assertRaisesRegex(ValueError, "Rebuild the prompt"):
                short.collect(self.folder, self.shots, self.state)
            self.mock_clip = "clips/s02-clip-v01.fixture"
            (self.folder/self.mock_clip).write_text("stub")
            task = self.assert_task("inspect_clip")
            self.state["sheets"] = {task["slot"]:dict(sha256=task["sha256"],plan=task["plan"],
                path=self.mock_clip,digest=task["sha256"])}
            self.inspect("clip")
            final = self.build("final")
            self.assertNotIn("placeholder",final["shots"][1])
            self.assertEqual(final["shots"][1]["playback"][0]["first"],90)
            for a,b in zip(draft["shots"],final["shots"]):
                for field in ("frames","start","captions","overlays","props","layers"):
                    self.assertEqual(a[field],b[field])
            self.assert_task("done")
            (self.folder/"final.fixture").write_text("replacement")
            self.assert_task("render_final")

    def test_audio_and_clip_preflight(self):
        info = {"format":{"format_name":"mov,mp4"}, "streams":[dict(
            codec_type="video",width=1080,height=1920,duration="5")]}
        with patch.object(renderer,"probe",return_value=info), patch.object(qa, "local", return_value=Path("stub")):
            with self.assertRaisesRegex(ValueError,"5 s available, 6 s required"):
                renderer.verify_clip(ROOT,self.folder,self.shots,self.state,"s02-clip","sample.mp4")
        (self.folder/"audio/voice-a.wav").write_text("stub")
        info["streams"] = [dict(codec_type="audio",duration="12.25")]
        with patch.object(renderer,"probe",return_value=info):
            with self.assertRaisesRegex(ValueError,"12.25 s exceeds block 12 s"):
                renderer.audio_tracks(ROOT,self.folder,self.state["config"],[],{"a":[0,360]},360,lambda p:p.name)

    @unittest.skipUnless(HAS_NODE,"Install node_modules for Remotion checks")
    def test_remotion_timeline_and_reverse_indices(self):
        self.plan()
        cards = qa.references(ROOT, self.folder, self.shots)
        data = renderer.timeline(ROOT,self.folder,self.shots,self.state,cards,"draft",lambda path:path.name)
        script = """
import {timelineSchema} from './remotion/schema.ts';
import {reverseFrame} from './remotion/components/playback.ts';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const t = timelineSchema.parse(JSON.parse(fs.readFileSync(0,'utf8')));
assert.equal(timelineSchema.safeParse({...t,target:'final'}).success,false);
assert.deepEqual([0,1,2,3].map(f=>reverseFrame({first:12,last:15,rate:1},f)),[15,14,13,12]);
"""
        result = subprocess.run(["node","--experimental-strip-types","--input-type=module","-e",script],
                                cwd=ROOT,input=json.dumps(data),capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    @unittest.skipUnless(HAS_NODE,"Install node_modules for bundle checks")
    def test_bundle_without_render(self):
        self.plan()
        with tempfile.TemporaryDirectory(dir=ROOT/"tests") as d:
            tmp = Path(d)
            shutil.copytree(self.folder,tmp,dirs_exist_ok=True)
            cards = qa.references(ROOT,tmp,self.shots)
            entry = renderer.build(ROOT,tmp,self.shots,self.state,cards,"draft")
            script = """
require('@remotion/bundler').bundle({
  entryPoint:process.argv[1],publicDir:process.argv[2],outDir:process.argv[3],
});
"""
            result = subprocess.run(["node","-e",script,str(entry),str(entry.parent/"public"),str(tmp/"bundle")],
                                    cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue((tmp/"bundle/index.html").exists())
