# Agent reference

Python 3.10+ and Pillow. Set up the environment once in a trusted checkout. Activate it in each shell or use the environment's interpreter directly. Keep technical content in English and chat and captions in Ukrainian.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest -q
```

## Session start

Before the production commands or other work, follow AGENTS.md and run `python3 startup.py`. The agent triggers this on new or resumed work. It is not a background service or a Git hook. It uses only Python's standard library and Git. A trusted clone with origin/main is required for automatic updates. Fetching uses noninteractive Git with a timeout. Only a clean main behind its remote can advance by fast-forward. The helper protects ignored files from replacement and never pushes. Use --check-only to compare without applying changes. A ZIP cannot check for updates. After an update, read the current instructions again before running the workflow.

## Local renderer

Use Node.js 24 and npm. Run `npm ci` in the repository root, then `npm run typecheck`. All Remotion packages are pinned together. The first render may download the Remotion browser. Python planning and unit tests work without Node. Integration checks using the TypeScript schema and bundler skip without node_modules. The small render regression test encodes a temporary video when Remotion is installed. Workflow tests use temporary fixtures and substitute media receipts.

## Configuration and episode scope

Run `python3 short.py new ID "Brief"`. Add `--reference FILE [FILE ...]` for the author's look. The first image is copied to media/anchor.* and recorded as anchor in style.json, the others to media/reference-NN.*. All of them are listed in state.json and read once at write_style. The descriptive style fields start empty and the chosen profile keeps only its caption typography, so --video-style cannot be combined with it. Without a reference the style profile applies and the first approved image sets the palette. Other optional arguments include --config PATH for a partial JSON override, --style, --video-style, --topic, --mode, --model, --genre and --duration. Root config.json is the baseline, episode values override it, then explicit flags win. Unknown configuration fields are errors. Use duration.default and duration.single_clip as planning targets. Only an explicit --duration imposes an exact total. Pick the matching typography preset for the output aspect before using captions. Coordinates scale proportionally within one aspect ratio.

`python3 short.py config ID` shows the frozen values and sources. Schema 2 stores them in state.json beside recorded decisions. Only the CLI writes this file. Editing global config.json cannot change an existing episode. Pre-schema-2 episodes fail closed. New episodes record the current rules number in state.json, and each gate applies only from the number that introduced it. Rules 2 added sketches, view variety, places, requests, color checks and dated plan reviews. Rules 3 added element tables. Rules 4 added camera proof and timed beats. Rules 5 added events, the base camera move, masters only for exact objects, look references read once at the start and frame requests composed from the plan. Rules 6 made the references lead the look: each one is described by kind, the shared traits open every request, the author approves the look before any sketch and the code composes the sketch request. Earlier schema 2 episodes have no rules field and keep their original gates and mode. Never add the field by hand. For such a schema 2 board missing shows or reason, next returns write_board with affected IDs and fields. Fill those fields and the medium answer in place. Backfilled shots require accept_board again. Story and unchanged image approvals remain valid. Keep all local episode assets and versions under episodes/ID/. Use a new ID for new work. Promote generic components only after reuse across two different episodes.

## Action contract

Run `python3 short.py next ID` after every action. It reads files without advancing a cursor. `status ID` provides a Ukrainian summary and `context ID` loads stage and topic guidance. The first unmet condition wins. A user action means show the result, ask one question and stop. The agent transcribes the creator's actual reply. Code cannot prove the words are authentic. Agent decisions require a rationale. Reviewer identity is also a declaration.

Commands below follow `python3 short.py`. Use the active episode ID, actual slot and actual paths. Never interpolate user prose into shell source.

| Action | Required work |
|---|---|
| write_story | Complete facts.md and the selected story in concepts.md. Use workflow/facts.md and workflow/concepts.md. |
| accept_story | Record `accept ID story --by user --words "Actual reply"` or an authorized agent decision. |
| write_style | Open every reference named in why. Describe what the look takes from each under taken, the shared look and the author's words in image, day, night and video, the common mood in spirit and a Ukrainian summary for the author in look_uk. A run of five words shared with a file in styles/ is refused unless it comes from idea.md. From rules 6 each taken entry is `{"kind": "photo", "takes": "English", "uk": "Ukrainian"}` with kind photo, drawing, painting, render or collage, and shared lists at least three traits of the picture itself that every reference shows. Optional medium names the kind the video is made as and must be the kind of a reference. Without it the kind most references have applies. The requests open with that kind, so photo references give photographs. The references lead and the brief only adds. |
| accept_look | From rules 6, with references. Show each reference with its kind and Ukrainian line and the summary from look, as status prints them, and ask the author whether this is the look. Nothing is drawn before `accept ID look --by user`. A change of the look fields asks again and the sheet is then redrawn. |
| write_board | Plan in board.md, write the one ordered list in shots.json, and assess all questions in creative.json per [the review example](creative.json). Record plan, the digest named in why, and cites for every answer. |
| make_sketch | Draw every sheet at its path in sheets with the listed shots and attach the files in attach, the author's look references. No later request receives them. Mark each panel as `{"s01":[x,y,width,height]}` in sheet pixels in sketches/panels.json, inside the panel border. Every shot of the video needs its own drawn panel, including graphics and replays. A missing or empty panel stops the sketch. `sketch ID` binds the sheets to the plan digest and cuts the panels out. A sheet drawn for another plan is refused, unless the author wants to keep an already approved sheet: `sketch ID --keep "Actual words"`. Keeping always binds the approved sheet itself, even when a newer one was drawn and set aside. From rules 6 each sheet carries prompt and request: send the prompt unchanged with every file in attach and save `{"prompt", "attach"}` at request before the call. `sketch ID` refuses a missing or edited request (PROMPT_EDITED), one sent without a reference (NO_REFERENCE) and a sheet drawn for another look. |
| make_sketch, keep_sketch, accept_board | All three return the whole storyboard, and status prints it: shots, views, the motion table, frames, camera lines, element tables and objects. Show it with every sheet, also a redrawn or kept one. |
| keep_sketch | The plan changed and still shows the same shots in the same order. From rules 5 this holds before the first board approval too, for the sheet last bound. Run `sketch ID --keep`, then show the board again. Draw a new sheet only if the author asks. |
| accept_board | `accept ID board --by user --words "Actual reply"` requires the recorded sketch and updates only pending shots. Show the files in sketches, then the Ukrainian tables, the motion table, frame totals, style line, camera lines, exact and loose objects, simplifications and totals from status. Any plan change reopens this decision. It reopens the sketch only when the set or order of shots changes. A change of fixes reopens neither. The next JSON lists warning first for zero clips. Count each shot once by on_screen, including replays. Board validation precedes reference production. |
| make_reference | Complete refs.json, inspect actual evidence, then run `check ID`. This also checks media and layers. |
| ask_reference | A real, specific object lacks a needed view. Ask the author for that one reference and add it to refs.json. |
| accept_masters | The sheet is drawn. Show it and stop. Record `accept ID masters --by user --words "Actual reply"`. On a no draw a new sheet from the original references and point refs.json to it. |
| generate_image | `prepare ID s01-start` resolves the masters, visible parts and questions. Attach the files in attach, including the shot's own sketch panel, and send prompt exactly as composed. Older episodes also get the anchor and put guide.say into their own prompt verbatim. Follow workflow/usage.md for every call. After a rejection redraw names the reason and the last clean request to repeat. Save an unused version such as media/s01-start-v01.png and the request actually sent at the returned path, prompts/s01-start-v01.json. |
| inspect_image | Only for episodes created with `new --image-review agent`. By default the author judges images and next goes straight to accept_image. Inspect actual pixels per workflow/reviewer.md. Write the version fields returned by next (path, plan, sha256) into review.json frames[SLOT] alongside reviewer, verdict and answers. Use [review.json](review.json) for answer structure. Add [the measurements](#measured-image-checks) when next returns places or standard. Preserve other slots. |
| save_request | The image exists without the request that produced it. Save the request actually sent at the named path. |
| reject_image or reject_clip | `reject ID SLOT FILE --reason "Observed defect"`. Repair directly within budget. Keep the old version. |
| accept_image or accept_clip | For an image run `compare ID SLOT` and show build/SLOT-vNN-compare.png: reference, sketch panel, new image. Add the element table, the attached files and the question from status. Then `approve ID SLOT FILE --by user --words "Actual reply"`. Guided, the default, requires the real user decision for every image and clip. Use --by agent with a rationale only in a mode that permits it. FILE is relative to the episode directory. |
| write_scene | Add an episode-local default export in scenes/NAME.tsx. Read the scene contract below. |
| render_draft | `draft ID` compiles the edit and renders a scaled version with clearly marked stand-ins for external clips. |
| inspect_draft or inspect_final | Watch the exact export. Save a review under draft or final in review.json following [the inspection instructions](../workflow/video.md). |
| fix_draft or fix_final | The agent repairs the source of blocked results and follows next through the affected stages. Count consecutive blocked versions separately for draft and final. After the original plus corrections.max_per_item repairs, next returns blocked with the latest review for the author. A passing review resets the streak. |
| accept_draft | After a passing review record `accept ID draft --by user --words "Actual reply"` when approved. |
| make_clip | For each pending original use `build ID s01`. Save the exact VIDEO body under prompts/ and its path in video_prompt. START.md in the ZIP lists the safeguards to check in each returned take. With agent image review inspect the sequence and add continuity to review.json. Run `review ID` and `pack ID`. The ZIP includes only outstanding original clip inputs. The external generator sees frames and motion prompts. Save returned clips as clips/s01-clip-v01.mp4. |
| inspect_clip | Run `sheet ID s01-clip`. Inspect the file and the six samples. Record the same version fields and reviewer evidence in review.json clips[SLOT] for identity and motion. Reject failed preflight explicitly. |
| render_final | `final ID` requires fresh approvals and all original clips. Placeholders are forbidden. |
| accept_final or done | After a passing review record `accept ID final --by user --words "Actual reply"` when appropriate. At done deliver the verified file and `usage ID` summary. |
| limit_reached | The account reserve is reached. Everything done is saved. Tell the author what is left, when the limit resets and which action resume names, and ask whether to wait or to continue. The reserve is the author's to waive: on their word run `usage ID continue --words "Actual words"` and work on. next then returns the normal action with a limit warning until those limits reset. Otherwise, after the reset run `usage ID check` with a fresh reading and continue. |
| blocked | Explain the exhausted item and propose a specific change to its plan. Independent items are processed first. |

The configured correction budget counts only repairs the agent starts on its own, after the original. The author's rejections of images are unlimited. Use the same --repair-of base for usage reports. The highest numeric version is current. A rejected version cannot be reapproved. Slots are SHOT-start, SHOT-end and SHOT-clip. Critical or major uncertainty blocks approval. Keep self and independent distinct.

## Shot contract

Follow [the medium matrix](../workflow/board.md). Every shot needs shows and reason. Every original shot also needs angle and framing. real_motion requires clip. real_still allows still or clip. diagram allows graphic or still for exact numbers, comparisons or structure. Physical movement of a real subject in its setting belongs to Flow. The critical medium answer in creative.json must quote the actual brief from idea.md and cite existing shot IDs.

Use [a graphic](shot.json) or [an original clip](../tests/fixtures/clip.json) as a field example. The clip example belongs in a larger block. A minimal still follows.

```json
{
  "id":"s01", "kind":"still", "block":"a", "on_screen":8, "captions":[],
  "shows":"real_still", "reason":"A slow push reveals the stationary disc texture.",
  "angle":"front", "framing":"close",
  "frame":"A blue disc centered on a plain field.", "light":"day",
  "uses":[], "no_subject":"Simple isolated mark with no recurring identity.",
  "checks":{"Exactly one disc?":"critical"}, "motion":{"kind":"zoom","amount":0.08},
  "elements":[{"name":"Диск і тло", "group":"A", "type":"static"},
              {"name":"Камера", "group":"camera", "type":"camera_move", "direction":"вперед, до диска"}]
}
```

Keep each block contiguous and inside duration.block. Each positive on_screen maps to a whole number of output frames. Captions are ordered local from/to seconds with Ukrainian text. Pillow wraps words using the frozen TTF, box_px and max_lines. Use [] for silence. Stills support zoom, push, pan or drift with optional amount and direction left or right. All shots support cut, fade or page-flip, and overlays with scene, props and optional from/to seconds.

Only original clips use the generator model lengths and camera rules. Supply the full A-D map and destination. Omit end_image or set it false by default. Use true only for a precise endpoint. Omitted playback runs from trim to seconds. Explicit playback uses ordered objects like `{"from":0.5,"to":3.5,"rate":1,"reverse":false}`. The sum of source intervals divided by their rates must equal on_screen. Set reversible true on the original only after verifying that the action is reversible. Never reverse smoke, liquids or dust. Reuse an earlier original via source with its ID and the desired playback. The source supplies the frames and clip.

### Camera proof and timed beats

These fields apply to original clips in episodes with rules 4. A moving camera needs proof of what it brings into view. See the coverage table in [the motion rules](../workflow/motion.md). Without the proof next returns write_board with UNSEEN_VIEW.

```json
{
  "uses": ["house"],
  "views": {"house": {"complexity": "complex", "change": "viewpoint", "name": "...", "sides": "...", "why": "...",
            "route": [{"view": "front", "surfaces": ["front"]}, {"view": "corner", "surfaces": ["front", "side"]},
                      {"view": "side", "surfaces": ["side"]}]}},
  "move": {"kind": "orbit", "direction": "left around the house", "target": "the side wall",
           "coverage": "multi-view", "around": "house", "arc_deg": 30, "height": "at eye level",
           "from": "a front view of the house", "ends_on": "the side wall filling the frame",
           "basis": "The master sheet shows the front, the corner and the side."},
  "beats": [{"from": 0, "to": 1, "text": "The camera leaves the front view"},
            {"from": 1, "to": 5, "text": "The camera travels left and the side wall comes into view"},
            {"from": 5, "to": 6, "text": "The camera settles on the side wall"}],
  "keep": ["The house keeps the number and order of its windows"],
  "hold": 1
}
```

- move.why is required in Ukrainian for every original clip, also for a locked camera. It tells the author why this move is the base one for the scene.
- move.coverage is visible-only (push, or an orbit up to 20 degrees), background (pan or tilt, with move.enters in Ukrainian), end-frame (pan, tilt or pull, with end_image true) or multi-view (any move, with move.around). Track, rise and reverse accept only multi-view. An orbit above 20 degrees accepts end-frame or multi-view.
- move.around is a subject ID from uses. Its entry in views needs exact true, change viewpoint and a route of at least three views. The references stage then requires a reviewed master for every view of that route.
- An orbit needs move.arc_deg from 1 to 360. An arc above 90 degrees and every reverse also need end_image true.
- move.from and move.ends_on are required English text. move.height and move.passes are optional. The code builds camera from them, and the board shows the exact expected line when camera differs.
- beats has at least three entries with from, to and English text. Each names a thing from the map or the camera line, and none repeats another. Filler such as "The main action begins" is refused with EMPTY_BEAT. end must not repeat a map sentence.
- events is a list of `{"item":"Вода в баку","was":"бак порожній","becomes":"бак повний"}` in Ukrainian. item is a moving element. Without events the shot needs calm with a Ukrainian reason, and at most one clip of an episode may be calm outside the mood genre.
- fixes is an optional list of English sentences, the author's remarks on how this frame is drawn. It enters the frame request as CORRECTIONS and the frame's hash, and stays out of the plan digest. The first starts at 0, each starts where the previous one ended, and the last ends at seconds.
- keep is a list of English sentences and is required when the shot's risk is high. hold is optional, above 0 and below seconds.
- status prints one camera line per original clip for the author, with the reason from move.why. A background move is marked with a warning and the text of move.enters.
- A change of beats, keep or hold needs a new board approval and a new clip, like any other motion field.

### View, destination and plan review

angle is front, three-quarter, side, rear, low, high or overhead. framing is wide, medium, close or detail. The camera movement is move.kind for a clip, motion for a still and locked for a graphic. A source replay inherits its original. More than two identical combinations in a row stop the board, as do fewer than three combinations across four or more shots.

places is a list like `[{"item":"Cup","to":"On the tray, right of the plate"}]`. It is required whenever group B is filled. When only D is filled, supply places or no_places with a reason. Optional `simplified` is `{"removed":"...","why":"..."}`. It becomes mandatory when an approved clip or camera move is later dropped.

elements lists everything visible in an original clip or still. It is required in new episodes. In older ones it is optional, shows the table and reopens nothing. See [the clip example](../tests/fixtures/clip.json).

```json
{"name":"Колесо з лопатями", "group":"B", "type":"turn_repeated",
 "direction":"за годинниковою стрілкою навколо вала, верхня кромка йде першою",
 "quote":"spins up clockwise about the shaft", "safeguard":"Кількість лопатей лишається сталою"}
```

- group is A, B, C, D or camera. A still uses only A and camera. Every filled map group needs an element, and the camera has exactly one. Group A and a locked camera use type static and need only name, group and type.
- type sets the risk. High: split_merge, turn_repeated, many_contacts, reveal, deform. Medium: turn, travel, camera_move. Low: fluid, smoke, light, sway, static. A multi-view camera is always reveal. Omit risk, or give the same value.
- direction uses вліво, вправо, вгору, вниз, до камери, від камери, назовні or до центру. Turns use за or проти годинникової and навколо. The camera may also use вперед, назад or навколо. Only light and deform may stay на місці.
- quote is copied from the map group or from camera and must carry the same direction in English. Stills need no quote.
- safeguard and fallback are required for high risk, in Ukrainian. Every object in views needs name in Ukrainian. An object with exact true also needs sides and why, and only such objects get masters.
- A fluid or smoke element in group D needs absent, a Ukrainian reason why the start frame does not show it yet. A stream that runs through the whole shot is group C.

creative.json stores plan, the digest of shots.json without video_prompt, and cites like `{"s01":{"angle":"front","move":"push","map.B":"slides"}}` in each answer. angle, framing and move must match exactly. Other text fields accept a quoted part. Explicit mentions of a camera move, angle or framing in seen are checked against the cited shots too.

## Measured image checks

Review records for images carry two measurements. Boxes are [x, y, width, height] in image pixels, at least 8 px per side.

```json
{
  "space": {
    "items": {"Cup": {"box":[80,700,120,150], "free":[420,690,200,190]}},
    "keep": {"hero": [90,200,260,420]}
  },
  "standard": "sha256 returned by next in standard",
  "materials": {
    "paper": {"box":[20,20,60,60], "standard":[20,20,60,60]},
    "table": {"box":[300,900,80,40], "standard":[280,910,80,40]},
    "sleeve": {"box":[120,420,40,40], "standard":[150,400,40,40]}
  }
}
```

space applies to a start image whose shot has places. Each item box must fit inside its free area, and free may not touch keep or the place of another item. Otherwise the frame is rejected with NO_ROOM. materials holds three to five entries. The code averages each pair and compares CIE76 distance in Lab. A value above 8 rejects the frame with COLOR_DRIFT. Incomplete or stale marks return the frame to inspection without spending a correction.

The color standard is the first approved image. Day and night light each keep their own, because the same material legitimately differs between them. Rejecting the standard passes the role to the next earliest approved image, and the remaining images need fresh measurements.

The saved request must include every file listed by prepare. From rules 5 its prompt must equal the one prepare composes (PROMPT_EDITED otherwise), and it must not attach a look reference or the raw picture behind an object (RAW_REFERENCE). `usage ID before ATTEMPT` runs the same check on a request that is already saved. A file that matches a frame of another shot is refused with FOREIGN_FRAME, by content as well as by name. The same shot's start is allowed for its end image, the preceding frame for a continue start, and an approved frame for an exact copy. Whole sketch sheets and panels of other shots are refused with SKETCH_INPUT. The record is a declaration. The code cannot see what an external generator actually received.

Once a sketch is approved, each frame has its own panel as a guide. It sets subject scale, crop, light and energy, never exact lines or shapes. The review adds sketch with the panel sha256 returned by next and two answers:

```json
{"sketch":{"panel":"sha256","follows":{"answer":"yes","seen":"..."},"redrawn":{"answer":"yes","seen":"..."}}}
```

A no in either rejects the frame with OFF_SKETCH: follows when the energy of the panel is lost, redrawn when the frame traces the sketch or keeps its arrows. An accepted frame keeps its panel when a later sketch leaves its scene unchanged. Sketches approved before panels existed have no panel and skip this check.

## Remotion contract

The Python builder writes build/entry.tsx, build/timeline.json and a fresh build/public/ containing only selected inputs and the frozen font. Remotion reads the timeline. The generated registry imports episode scenes. The schema and calculateMetadata drive the composition. Use `npx remotion studio episodes/ID/build/entry.tsx --public-dir=episodes/ID/build/public` for a prepared build. Never hand-edit build files. Outputs are exports/ID-draft-vNN.mp4 and exports/ID-final-vNN.mp4. Earlier exports stay intact.

A custom scene default-exports a React component accepting SceneProps from ../../../remotion/schema. It receives timeline, shot, props and normalized progress. Use frame-derived motion. All graphics use the safe area as their coordinate system. Compare takes left/right objects with label and nonnegative value. Label takes x, y, text. Counter takes x, y, from, to. Arrow takes from and to pixel pairs. LineChart takes points as pixel pairs. The episode typography supplies the palette and font. A local style.texture path can supply a repeatable background. Existing themes without a texture asset use their background color.

Reserve LayerRig and custom scenes for diagrams and collage. Never simulate real motion by animating photographic cutouts. LayerRig uses layers as an array of IDs. A refs.json layer entry is `{"role":"layer","path":"media/a.png","anchor":[100,120],"pivot":[20,30]}`. Anchor is the destination in the safe area. Pivot is the local pixel in the PNG. Use props.transforms keyed by layer ID with move [dx,dy] and rotate in degrees. Check actual geometry and shadow direction visually. The validator checks alpha, nonempty content and transparent corners.

Optional audio lives in audio/ as voice-BLOCK.wav, music.* and sfx-SHOT.*. Levels and clip audio come from the snapshot. The voice must fit its block. Timing and validation use the local Remotion ffprobe. Reverse playback uses frame indices and muted video.

## What changes invalidate

Story approval covers the idea, facts and selected story. Shot decisions cover ordered shot content except the generated prompt path. A title edit changes board and render decisions without invalidating the underlying image. Image evidence is bound to its plan, visible reference files and file digest. Replacing an approved file requires fresh inspection. A clip depends on its source keyframes and movement. Draft inputs exclude returned clips. Final inputs include accepted clip digests. Both renders cover the visual plan, settings, scene code, references and audio. Each stage requires a passing inspection of the current export SHA-256 before acceptance. A changed file invalidates that inspection. Visual sequence review protects the manual ZIP. Store usage and private production inputs locally.

## Object continuity in every scene

Use [the master workflow](../workflow/masters.md) and the [generic subject card](subject.json). Each subject in uses gets an entry in views. From rules 5 only an entry with exact true gets masters, and the other fields of the example are needed only for it. A master missing for one shot does not stop the frames of the others. This is independent of move.kind. Example for an object turning in front of a locked camera:

```json
{
  "uses":["subject-01"],
  "move":{"kind":"locked"},
  "camera":"Locked.",
  "end_image":false,
  "views":{"subject-01":{
    "complexity":"complex",
    "change":"turn",
    "route":[
      {"view":"a","surfaces":["front"]},
      {"view":"b","surfaces":["side"]},
      {"view":"c","surfaces":["rear"]}
    ]
  }}
}
```

Surface and part IDs come from the object. Use change none for a single projection (one route entry), even when the subject travels. For a cut, select the appropriate projection in each shot. For turn, reveal, articulate or viewpoint, cover both endpoints and intermediate reveals with references even when generating only the start. Split unsupported transitions. An object can be complex even if its view never changes. Only a simple, non-recurring subject with unchanged visibility can omit the route, with a reason in the shot.

Exact subjects require observed, verified-model or verified-drawing sources. Only an original design may use designed masters. A view kind can be exterior, interior, detail or cutaway. A cutaway needs section and an evidence image. Optional details map visible part IDs to files. Prepare prints attach, identity, compare, routes and checks for one slot. Include every returned question in review.json. Prepare each slot separately, even for shared frames. A changed master requires new review. The CLI validates declarations and files. The agent must identify actual surfaces, inspect evidence and attach the files.

## Reference lookup

Lookup checks episode refs.json, then library/private/ID.json in the same keyed format, then shared cards by stem under library/characters, library/objects or library/motion. An episode can add or override IDs in refs.json. Context prints only used descriptions and paths. Resolve unknown IDs before drawing.

```json
{
  "hero": {"role":"subject","description":"Blue asymmetric shape","path":"media/master.png","required":true},
  "b": {"role":"subject","description":"One gray disc"}
}
```

Give each input one role. Geometry, pose, style and explicitly required entries need a local image. Text-only subject and motion cards may describe creative details. Keep episode-specific references in media/. Name them so they do not start like a slot, for example cup-sheet.png. Reuse existing private cards when appropriate. A style profile's optional anchor follows the same paths. Paths starting library/ resolve from the repo root. Source references, usage.json and reviews stay out of the ZIP. Back up the ignored local files separately.

## Topic checks

Follow [topic selection](../workflow/topics/README.md). Set --topic architecture or a shot's topic when relevant. The context includes only the required sections of the [pinned documents](../workflow/topics/architecture/vendor/README.md). Preserve the general fields and add the [architecture evidence](../workflow/topics/architecture/guide.md). Never infer hidden geometry from a perspective image.

## Caption typography

Each styles/ID.json has a typography block. Keep one unmodified, redistributable static TTF with its matching OFL.txt in styles/fonts/ID/. Record the source, SHA-256, family and face as reported by Pillow. Verify the Ukrainian alphabet and punctuation before accepting a new font. Keep the existing face on every shot and revision. For a mixed style use the still profile's typography. Override only on request.

The episode freezes the selected font, license and preset. Both new and check require box_px to fit within safe_area on the preset canvas, rounding boundaries to whole pixels. Remotion loads the frozen font and uses the preset for the caption panel. Never rasterize captions into generated frames.

### Caption looks

The theme defines how captions look. typography.looks holds named looks and line is the default. Each look has font, size_px and color for the quiet words, accent_font, accent_px and accent for the key words, align, a default place and either a frame or an outline for type without a frame. caps and accent_caps set uppercase. tilt is up to 3 degrees. A frame has fill, radius_px and pad_px, with optional border, border_px and inset_px, a hard offset shadow with shadow_px, rough_px for a hand-cut edge and grain from 0 to 1 for paper. Extra fonts are listed in typography.fonts with the theme folder in from. A new episode freezes every font with its license. The code refuses unreadable contrast, unknown fonts and text that does not fit. The bundled themes have title for the opening question, line for the explanation, label for a short fact and quiet for a personal or calm moment.

In shots.json a cue may choose `"look":"label"`, a hint `"place":"top-left"` and `"accent":"струм"`, whole words repeated from its text. The accent takes its own large row, so choose the one or two words that carry the meaning. A caption has at most three rows. place is top, middle or bottom with left, center or right, inside the safe area. Hint a place away from the subject and its path. The hint is a wish, the picture decides. Right after every generated image `compare` measures where the picture is busy, in cells of 60 canvas pixels from 0 (calm) to 9 (busy), and keeps that map in room.json under the slot with the file's hash. Approval stores it too, and `sheet` stores the same map for a clip from its six moments. At render the maps of the shot's start and end images, and in the final of its clip, are joined. The code keeps a hinted place that is calm and otherwise slides the caption to the calmest spot near it inside the safe area. The agent never opens the image for this and writes nothing. Marks of a reviewed opening frame are avoided as before. From rules 6 the frame request and the sketch request name the hinted caption area and ask to keep it calm and free of the subject. This placement applies to every episode with caption looks, so an older draft is rendered again. A graphic keeps captions at the bottom. Remotion draws the box, its frame and a short entrance. Lines break by meaning. Episodes without looks keep the single panel. Inspect every cue on the real pictures at phone size.
