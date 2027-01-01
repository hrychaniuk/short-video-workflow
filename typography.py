"""Freeze the selected caption face for editing. Never rasterize text into a keyframe."""
from pathlib import Path
import json
import re
import shutil

from PIL import ImageFont

import captions
from quality import digest, local, require

# Ukrainian alphabet plus typographic apostrophe, quotation marks and em dash.
ALPHABET = ("\u0410\u0411\u0412\u0413\u0490\u0414\u0415\u0404\u0416\u0417\u0418"
            "\u0406\u0407\u0419\u041a\u041b\u041c\u041d\u041e\u041f\u0420\u0421"
            "\u0422\u0423\u0424\u0425\u0426\u0427\u0428\u0429\u042c\u042e\u042f")


def check_safe_area(preset, area):
    """Compare pixel edges on the preset canvas, before proportional scaling."""
    width, height = preset["canvas"]
    x, y, w, h = preset["box_px"]
    require(w > 0 and h > 0 and x >= 0 and y >= round(height * area["top"])
            and x + w <= round(width * (1 - area["right"]))
            and y + h <= round(height * (1 - area["bottom"])),
            "Caption box_px must fit inside safe_area")


def check_face(base, name, settings, license_name="OFL.txt"):
    """Verify one redistributable font with its license."""
    require(Path(name).name == name and name.lower().endswith(".ttf"), "Expected a TTF filename")
    file = local(base, name)
    license_file = local(base, license_name)
    require("SIL OPEN FONT LICENSE" in license_file.read_text(encoding="utf-8-sig").upper(),
            "Missing OFL notice")
    require(digest(file.read_bytes()) == settings["sha256"], "Caption font changed")
    font = ImageFont.truetype(file, 48)
    require(font.getname() == (settings["family"], settings["face"]), "Wrong font face")
    missing = bytes(font.getmask(chr(0x378)))
    require(all(bytes(font.getmask(c)) != missing for c in ALPHABET + ALPHABET.lower() + "’«»—"),
            "Incomplete Ukrainian glyph coverage")
    return file, license_file


def check(base, settings, frozen=False):
    """Return every font and license of the theme as (file, name inside the episode)."""
    files = [(path, path.name) for path in check_face(base, settings["file"], settings)]
    require(all(re.fullmatch("#[A-Fa-f0-9]{6}", settings[c]) for c in ("foreground", "background")),
            "Invalid caption palette")
    for name, face in settings.get("fonts", {}).items():
        source = face["from"]
        require(re.fullmatch(r"[a-z0-9][a-z0-9-]*", source) and name != settings["file"], "Invalid theme font")
        license_name = f"OFL-{source}.txt"
        found = (check_face(base, name, face, license_name) if frozen
                 else check_face(base.parent / source, name, face))
        files += zip(found, (name, license_name))
    captions.check_looks(settings)
    return list(dict((name, (path, name)) for path, name in files).values())


def freeze(folder, settings, assets):
    target = folder / "typography"
    target.mkdir()
    for file, name in assets:
        shutil.copyfile(file, target / name)
    (target / "preset.json").write_text(json.dumps(settings, indent=2) + "\n", encoding="utf8")


def handoff(folder, settings):
    target = folder / "typography"
    require(not target.is_symlink(), "Expected a local typography folder")
    preset = local(target, "preset.json")
    require(json.loads(preset.read_text(encoding="utf8")) == settings, "Caption preset changed")
    files = [*(path for path, _ in check(target, settings, frozen=True)), preset]
    hint = (f"Use typography/{settings['file']} for captions in the editor. "
            f"{settings['family']} {settings['face']}, {settings['size_px']} px at 1080 x 1920. "
            f"Text {settings['foreground']} on {settings['background']}. "
            f"See typography/preset.json for placement.")
    return [(file, "typography/" + file.name) for file in files], hint
