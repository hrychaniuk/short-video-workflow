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

Run `python3 short.py new ID "Brief"`. Optional arguments include --config PATH for a partial JSON override, --style, --video-style, --topic, --mode, --model, --genre and --duration. Root config.json is the baseline, episode values override it, then explicit flags win. Unknown configuration fields are errors. Use duration.default and duration.single_clip as planning targets. Only an explicit --duration imposes an exact total. Pick the matching typography preset for the output aspect before using captions. Coordinates scale proportionally within one aspect ratio.

`python3 short.py config ID` shows the frozen values and sources. Schema 2 stores them in state.json beside recorded decisions. Only the CLI writes this file. Editing global config.json cannot change an existing episode. Pre-schema-2 episodes fail closed. For a schema 2 board missing shows or reason, next returns write_board with affected IDs and fields. Fill those fields and the medium answer in place. Backfilled shots require accept_board again. Story and unchanged image approvals remain valid. Keep all local episode assets and versions under episodes/ID/. Use a new ID for new work. Promote generic components only after reuse across two different episodes.

## Action contract

Run `python3 short.py next ID` after every action. It reads files without advancing a cursor. `status ID` provides a Ukrainian summary and `context ID` loads stage and topic guidance. The first unmet condition wins. A user action means show the result, ask one question and stop. The agent transcribes the creator's actual reply. Code cannot prove the words are authentic. Agent decisions require a rationale. Reviewer identity is also a declaration.

Commands below follow `python3 short.py`. Use the active episode ID, actual slot and actual paths. Never interpolate user prose into shell source.

| Action | Required work |
|---|---|
| write_story | Complete facts.md and the selected story in concepts.md. Use workflow/facts.md and workflow/concepts.md. |
| accept_story | Record `accept ID story --by user --words "Actual reply"` or an authorized agent decision. |
| write_board | Plan in board.md, write the one ordered list in shots.json, and assess all questions in creative.json per [the review example](creative.json). |
| accept_board | `accept ID board --by user --words "Actual reply"` updates only pending shots. Show the Ukrainian table and totals from status. The next JSON lists warning first for zero clips. Count each shot once by on_screen, including replays. Board validation precedes reference production. |
| make_reference | Complete refs.json, inspect actual evidence, then run `check ID`. This also checks media and layers. |
| generate_image | `prepare ID s01-start` resolves files, visible parts and questions. Attach them. Follow workflow/usage.md for every call. Save an unused version such as media/s01-start-v01.png. |
| inspect_image | Inspect actual pixels per workflow/reviewer.md. Write the version fields returned by next (path, plan, sha256) into review.json frames[SLOT] alongside reviewer, verdict and answers. Use [review.json](review.json) for answer structure. Preserve other slots. |
| reject_image or reject_clip | `reject ID SLOT FILE --reason "Observed defect"`. Repair directly within budget. Keep the old version. |
| accept_image or accept_clip | `approve ID SLOT FILE --by agent --words "Evidence and rationale"`. Guided requires the real user decision. FILE is relative to the episode directory. |
| write_scene | Add an episode-local default export in scenes/NAME.tsx. Read the scene contract below. |
| render_draft | `draft ID` compiles the edit and renders a scaled version with clearly marked stand-ins for external clips. |
| inspect_draft or inspect_final | Watch the exact export. Save a review under draft or final in review.json following [the inspection instructions](../workflow/video.md). |
| fix_draft or fix_final | The agent repairs the source of blocked results and follows next through the affected stages. Count consecutive blocked versions separately for draft and final. After the original plus corrections.max_per_item repairs, next returns blocked with the latest review for the author. A passing review resets the streak. |
| accept_draft | After a passing review record `accept ID draft --by user --words "Actual reply"` when approved. |
| make_clip | For each pending original use `build ID s01`. Save the exact VIDEO body under prompts/ and its path in video_prompt. Inspect the sequence and add continuity to review.json. Run `review ID` and `pack ID`. The ZIP includes only outstanding original clip inputs. The external generator sees frames and motion prompts. Save returned clips as clips/s01-clip-v01.mp4. |
| inspect_clip | Run `sheet ID s01-clip`. Inspect the file and the six samples. Record the same version fields and reviewer evidence in review.json clips[SLOT] for identity and motion. Reject failed preflight explicitly. |
| render_final | `final ID` requires fresh approvals and all original clips. Placeholders are forbidden. |
| accept_final or done | After a passing review record `accept ID final --by user --words "Actual reply"` when appropriate. At done deliver the verified file and `usage ID` summary. |
| blocked | Explain the exhausted item and propose a specific change to its plan. Independent items are processed first. |

The configured correction budget counts repairs after the original. Use the same --repair-of base for usage reports. The highest numeric version is current. A rejected version cannot be reapproved. Slots are SHOT-start, SHOT-end and SHOT-clip. Critical or major uncertainty blocks approval. Keep self and independent distinct.

## Shot contract

Follow [the medium matrix](../workflow/board.md). Every shot needs shows and reason. real_motion requires clip. real_still allows still or clip. diagram allows graphic or still for exact numbers, comparisons or structure. Physical movement of a real subject in its setting belongs to Flow. The critical medium answer in creative.json must quote the actual brief from idea.md and cite existing shot IDs.

Use [a graphic](shot.json) or [an original clip](../tests/fixtures/clip.json) as a field example. The clip example belongs in a larger block. A minimal still follows.

```json
{
  "id":"s01", "kind":"still", "block":"a", "on_screen":8, "captions":[],
  "shows":"real_still", "reason":"A slow push reveals the stationary disc texture.",
  "frame":"A blue disc centered on a plain field.", "light":"day",
  "uses":[], "no_subject":"Simple isolated mark with no recurring identity.",
  "checks":{"Exactly one disc?":"critical"}, "motion":{"kind":"zoom","amount":0.08}
}
```

Keep each block contiguous and inside duration.block. Each positive on_screen maps to a whole number of output frames. Captions are ordered local from/to seconds with Ukrainian text. Pillow wraps words using the frozen TTF, box_px and max_lines. Use [] for silence. Stills support zoom, push, pan or drift with optional amount and direction left or right. All shots support cut, fade or page-flip, and overlays with scene, props and optional from/to seconds.

Only original clips use the generator model lengths and camera rules. Supply the full A-D map and destination. Omit end_image or set it false by default. Use true only for a precise endpoint. Omitted playback runs from trim to seconds. Explicit playback uses ordered objects like `{"from":0.5,"to":3.5,"rate":1,"reverse":false}`. The sum of source intervals divided by their rates must equal on_screen. Set reversible true on the original only after verifying that the action is reversible. Never reverse smoke, liquids or dust. Reuse an earlier original via source with its ID and the desired playback. The source supplies the frames and clip.

## Remotion contract

The Python builder writes build/entry.tsx, build/timeline.json and a fresh build/public/ containing only selected inputs and the frozen font. Remotion reads the timeline. The generated registry imports episode scenes. The schema and calculateMetadata drive the composition. Use `npx remotion studio episodes/ID/build/entry.tsx --public-dir=episodes/ID/build/public` for a prepared build. Never hand-edit build files. Outputs are exports/ID-draft-vNN.mp4 and exports/ID-final-vNN.mp4. Earlier exports stay intact.

A custom scene default-exports a React component accepting SceneProps from ../../../remotion/schema. It receives timeline, shot, props and normalized progress. Use frame-derived motion. All graphics use the safe area as their coordinate system. Compare takes left/right objects with label and nonnegative value. Label takes x, y, text. Counter takes x, y, from, to. Arrow takes from and to pixel pairs. LineChart takes points as pixel pairs. The episode typography supplies the palette and font. A local style.texture path can supply a repeatable background. Existing themes without a texture asset use their background color.

Reserve LayerRig and custom scenes for diagrams and collage. Never simulate real motion by animating photographic cutouts. LayerRig uses layers as an array of IDs. A refs.json layer entry is `{"role":"layer","path":"media/a.png","anchor":[100,120],"pivot":[20,30]}`. Anchor is the destination in the safe area. Pivot is the local pixel in the PNG. Use props.transforms keyed by layer ID with move [dx,dy] and rotate in degrees. Check actual geometry and shadow direction visually. The validator checks alpha, nonempty content and transparent corners.

Optional audio lives in audio/ as voice-BLOCK.wav, music.* and sfx-SHOT.*. Levels and clip audio come from the snapshot. The voice must fit its block. Timing and validation use the local Remotion ffprobe. Reverse playback uses frame indices and muted video.

## What changes invalidate

Story approval covers the idea, facts and selected story. Shot decisions cover ordered shot content except the generated prompt path. A title edit changes board and render decisions without invalidating the underlying image. Image evidence is bound to its plan, visible reference files and file digest. Replacing an approved file requires fresh inspection. A clip depends on its source keyframes and movement. Draft inputs exclude returned clips. Final inputs include accepted clip digests. Both renders cover the visual plan, settings, scene code, references and audio. Each stage requires a passing inspection of the current export SHA-256 before acceptance. A changed file invalidates that inspection. Visual sequence review protects the manual ZIP. Store usage and private production inputs locally.

## Object continuity in every scene

Use [the master workflow](../workflow/masters.md) and the [generic subject card](subject.json). Each subject in uses gets an entry in views. This is independent of move.kind. Example for an object turning in front of a locked camera:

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

Give each input one role. Geometry, pose, style and explicitly required entries need a local image. Text-only subject and motion cards may describe creative details. Keep episode-specific references in media/. Reuse existing private cards when appropriate. A style profile's optional anchor follows the same paths. Paths starting library/ resolve from the repo root. Source references, usage.json and reviews stay out of the ZIP. Back up the ignored local files separately.

## Topic checks

Follow [topic selection](../workflow/topics/README.md). Set --topic architecture or a shot's topic when relevant. The context includes only the required sections of the [pinned documents](../workflow/topics/architecture/vendor/README.md). Preserve the general fields and add the [architecture evidence](../workflow/topics/architecture/guide.md). Never infer hidden geometry from a perspective image.

## Caption typography

Each styles/ID.json has a typography block. Keep one unmodified, redistributable static TTF with its matching OFL.txt in styles/fonts/ID/. Record the source, SHA-256, family and face as reported by Pillow. Verify the Ukrainian alphabet and punctuation before accepting a new font. Keep the existing face on every shot and revision. For a mixed style use the still profile's typography. Override only on request.

The episode freezes the selected font, license and preset. Both new and check require box_px to fit within safe_area on the preset canvas, rounding boundaries to whole pixels. Remotion loads the frozen font and uses the preset for the caption panel. Never rasterize captions into generated frames.
