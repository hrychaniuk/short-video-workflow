"""A small end-to-end regression test against decoded H.264 frames and AAC samples."""
from array import array
import math
from pathlib import Path
import tempfile
import unittest
import wave

from PIL import Image, ImageChops, ImageStat

import quality
import renderer
import settings
import short


ROOT = short.ROOT


@unittest.skipUnless((ROOT / "node_modules/.bin/remotion").is_file(), "Install node_modules for rendering")
class RenderTest(unittest.TestCase):
    def test_picture_and_looped_audio(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tests") as temp:
            folder = Path(temp)
            # Keep the generated entry at the same depth as episodes/ID/build.
            folder.rmdir()
            short.new(folder, "A to B", overrides={"output": {"width": 216, "height": 384, "fps": 12}}, image_review="agent")
            state = settings.episode(folder)
            (folder/"scenes/Field.tsx").write_text("""
export default ({props,progress}) => <div style={{width:'100%',height:'100%',
  background:progress===1 ? props.last : props.color}}/>;
""")
            base = dict(kind="graphic", shows="diagram", reason="Compare color fields", angle="front",
                        block="a", scene="Field", captions=[], on_screen=3)
            shots = [
                dict(base, id="s01", framing="wide", transition="fade", props=dict(color="#ffc000", last="#ff0000"),
                     captions=[{"from":0,"to":1,"text":"Титр"}],
                     overlays=[dict(scene="Counter",props={"x":24,"y":24,"from":0,"to":88}),
                               dict(scene="Label",props={"x":24,"y":64,"text":"88"})]),
                dict(base, id="s02", framing="medium", transition="fade", props=dict(color="#0000ff",last="#0000ff")),
                dict(base, id="s03", framing="close", transition="page-flip", props=dict(color="#00ff00",last="#00ff00"),
                     on_screen=2),
            ]
            # Separate pure tones make the bed measurable even while the voice track plays.
            rate = 48000
            for name, hz, seconds in [("music",440,1),("voice-a",880,1.5)]:
                with wave.open(str(folder/"audio"/(name+".wav")), "wb") as track:
                    track.setparams((1,2,rate,0,"NONE",""))
                    track.writeframes(array("h",(round(10000*math.sin(math.tau*hz*i/rate))
                                                 for i in range(int(seconds*rate)))).tobytes())
            short.validate(shots,state,folder)
            cards = quality.references(ROOT,folder,shots)
            entry = renderer.build(ROOT,folder,shots,state,cards,"final")
            movie = folder/"test.mp4"
            renderer.remotion(ROOT,"render",entry,"Episode",movie,"--codec=h264","--concurrency=2",
                              "--props="+str(entry.parent/"timeline.json"),
                              "--public-dir="+str(entry.parent/"public"))
            renderer.remotion(ROOT,"ffmpeg","-v","error","-i",movie,"-an","-start_number","0",
                              folder/"frame-%03d.png","-vn","-ac","1","-ar",rate,folder/"mix.wav")

            def frame(i):
                with Image.open(folder/f"frame-{i:03}.png") as image:
                    return image.convert("RGB")

            self.assertEqual(len(list(folder.glob("frame-*.png"))),96)
            self.assertEqual(frame(0).size,(216,384))
            self.assertGreater(frame(0).getpixel((100,110))[0],220)
            # The same clear gap remains with the cue on and off. Check text is visible too.
            for i in (6,26):
                self.assertLess(frame(i).getpixel((100,186))[2],45)
                self.assertGreater(frame(i).getpixel((100,196))[2],170)
            self.assertLess(frame(6).crop((30,202,160,240)).convert("L").getextrema()[0],100)
            self.assertGreater(frame(26).getpixel((100,220))[2],170)

            # Match the animated digits to an independently typeset final number.
            def error(i):
                im = frame(i).convert("L")
                diff = ImageChops.difference(im.crop((23,82,44,98)),im.crop((23,122,44,138)))
                return ImageStat.Stat(diff).mean[0]
            self.assertGreater(error(8),15)
            for i in range(25,36):
                self.assertLess(error(i),10,f"Counter changed at {i}")
            # Only the last frame is red. A genuine crossfade yields purple, not pale blue.
            r,g,b = frame(38).getpixel((110,110))
            self.assertTrue(100<r<155 and g<25 and 100<b<155,(r,g,b))
            flip = frame(74)
            self.assertGreater(flip.getpixel((32,150))[2],215)
            self.assertGreater(flip.getpixel((148,150))[1],215)

            with wave.open(str(folder/"mix.wav"),"rb") as mix:
                samples = array("h",mix.readframes(mix.getnframes()))
            def bed(start):
                section = samples[round(start*rate):round((start+0.25)*rate)]
                self.assertEqual(len(section),rate//4)
                phase = math.tau*440/rate
                return math.hypot(*(sum(v*fn(i*phase) for i,v in enumerate(section)) for fn in (math.sin,math.cos)))
            quiet = bed(0.25)
            self.assertGreater(quiet,1000)
            self.assertAlmostEqual(bed(1.15)/quiet,1,delta=0.15)
            self.assertGreater(bed(2.25)/quiet,1.9)
            self.assertGreater(bed(6.25)/quiet,1.9)
