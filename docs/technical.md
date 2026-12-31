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

## Production actions

Pass user text as argument values, never shell source. Examples below show the order of actions. The agent writes each artifact from actual decisions and observations between commands. Do not copy example answers into a real assessment.

1. Start with `python3 short.py new ID "Brief" --mode guided --genre explainer --style ink --model flow --duration 30`. Omit duration if there is no exact target. Genres are explainer, story, mood and experiment. Modes and prompts are defined in [AGENTS.md](../AGENTS.md). Use --video-style to override only the motion introduction, --topic for a specialist default. The episode snapshots style.json and the selected model's constraints. Model files under models/ are planning defaults. A null verified_on means availability must be checked before promising support.
2. Use `python3 short.py status ID` to resume. Update step in state.json as you progress through facts, concepts, board, images, video or fix. Run `python3 short.py context ID` at each transition. Keep pending_action, target, check_due, needs_review and done current. Read older notes directly if the short context omits them. Record open problems in issues, for example `{"status":"blocked","shot":"s02","cause":"Missing elevation","next_action":"Use front crop"}`. Mark resolved after rechecking.
3. Write facts.md, concepts.md, board.md and shots.json. Use [shot.json](shot.json) for each array entry, including checks and move. Use [motion.md](../workflow/motion.md) for camera types. Use `python3 short.py build ID s01 --draft` to preview a prompt before acceptance.
4. Write creative.json following [creative.json](creative.json). All seven questions require a pass with specific observations. Set step to masters and run context. Resolve the inventory, inspect the masters and run `python3 short.py check ID`. Run `python3 short.py direct ID --by user --words "Actual reply"` for guided or assisted, or --by agent with a rationale when autonomous. This records the plan and opens images. Any change to the brief, facts, concept, board, plan, creative review, relevant cards, style or production settings requires renewed review. A changed plan invalidates earlier frame decisions. Existing images may be rechecked and accepted without regenerating.
5. Run `python3 short.py prepare ID s01-start` before each scene generation. Follow [usage.md](../workflow/usage.md) around every actual generator call. The host supplies a filtered reading on stdin. The local CLI cannot fetch account statistics, count hidden tokens or trigger a chat message. Follow [images.md](../workflow/images.md). Record exact requests and reference paths under prompts/. Write each inspected slot in review.json using [review.json](review.json). Keep the exact question keys. Use reviewer independent only for separate review. A self-review must be disclosed. Reviewer labels and user words are agent records, not independently authenticated signatures.
6. After resolving any check_due or needs_review flag, run `python3 short.py approve ID s01-start media/s01-start-v01.png --by user --words "Actual reply"`. Guided mode requires the user's words. Assisted and autonomous allow --by agent with the reason. Retain old versions. A shared cut uses two slots pointing at the same accepted file. Reuse the original acceptance for the same decision. Reinspect a replacement before running approve again.
7. Set step to video. Use `python3 short.py build ID s01` and save only the VIDEO body as prompts/s01-video-v01.txt. Set video_prompt in the shot to that relative path. This path alone may be added after the board decision. Keep the motion fields verbatim. Finish the sequence checks in review.json. Run `python3 short.py review ID` followed by `python3 short.py pack ID`. Share the verified ZIP from exports/ and a usage summary. Store corrected prompts in a new version. Never pack manually.

## Object continuity in every scene

Use [the master workflow](../workflow/masters.md) and the [generic subject card](subject.json). Each subject in uses gets an entry in views. This is independent of move.kind. Example for an object turning in front of a locked camera:

```json
{
  "uses":["subject-01"],
  "move":{"kind":"locked"},
  "camera":"Locked.",
  "end_image":true,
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

Surface and part IDs come from the object. Use change none for a single projection (one route entry), even when the subject travels. For a cut, select the appropriate projection in each shot. For turn, reveal, articulate or viewpoint, plan both endpoints and all intermediate reveals. Split unsupported transitions. An object can be complex even if its view never changes. Only a simple, non-recurring subject with unchanged visibility can omit the route, with a reason as in shot.json.

Exact subjects require observed, verified-model or verified-drawing sources. Only an original design may use designed masters. A view kind can be exterior, interior, detail or cutaway. A cutaway needs section and an evidence image. Optional details map visible part IDs to files. Prepare prints attach, identity, compare, routes and checks for one slot. Include every returned question in review.json. Prepare each slot separately, even for shared frames. A changed master requires new review. The CLI validates declarations and files. The agent must identify actual surfaces, inspect evidence and attach the files.

## Reference lookup

Lookup checks episode refs.json, then library/private/ID.json in the same keyed format, then shared cards by stem under library/characters, library/objects or library/motion. An episode can add or override IDs in refs.json. Context prints only used descriptions and paths. Resolve unknown IDs before drawing.

```json
{
  "hero": {"role":"subject","description":"One blue cup, handle on its right","path":"media/master.png","required":true},
  "table": {"role":"subject","description":"Pale oak with a single dark knot"}
}
```

Give each input one role. Geometry, pose, style and explicitly required entries need a local image. Text-only subject and motion cards may describe creative details. Approved private references can live in library/private/ or episode media/. A style profile's optional anchor follows the same paths. Paths starting library/ resolve from the repo root. Source references, usage.json and reviews stay out of the ZIP. Back up the ignored local files separately.

## Topic checks

Follow [topic selection](../workflow/topics/README.md). Set --topic architecture or a shot's topic when relevant. The context includes only the required sections of the [pinned documents](../workflow/topics/architecture/vendor/README.md). Preserve the general fields and add the [architecture evidence](../workflow/topics/architecture/guide.md). Never infer hidden geometry from a perspective image.

## Earlier episodes

Leave completed episodes and ZIPs untouched. To revise an older episode without approvals, create a fresh ID and copy only the relevant brief, facts, concept, board, style and source assets. Map older camera text to verified move fields and convert risk descriptions into levels and fallbacks. Resolve references and plan checks. Repeat creative and visual review. Never invent authorizations from a legacy path.

## Caption typography

Each styles/ID.json has a typography block. Keep one unmodified, redistributable static TTF with its matching OFL.txt in styles/fonts/ID/. Record the source, SHA-256, family and face as reported by Pillow. Verify the Ukrainian alphabet and punctuation before accepting a new font. Keep the existing face on every shot and revision. For a mixed style use the still profile's typography. Override only on request.

The episode freezes the font, license and preset alongside its style snapshot. The export includes typography/ only for captioned sequences. Scale size_px and box_px from the reference canvas. Coordinates are left, top, width, height in pixels. Use the specified foreground on the background panel. Keep captions centred and break at natural phrases within max_lines. Shorten text that still overflows. The editor applies the preset. No font installation or video rendering occurs during export. Legacy snapshots without typography remain unchanged.
