# STEP 5. VIDEO PROMPTS
After draft acceptance, give one settings line, with “trim start” where the storyboard has it, and one filled template in a code block for each missing original clip. Describe what the images really show. For a shot that continues another one, first ask me for the last frame of the finished clip.

Template. Replace the angle brackets and drop a line that has nothing to say:

<video from the selected style snapshot>
CAMERA: <locked, or opening view, direction of travel, landmark passed and final framing>.
MOTION: <group B: what moves, what drives it, which way, how far, in what order>.
CHANGING: <group C, each thing by name: how its surface or shape keeps changing, from the first second to the last>.
NEW: <group D, each thing by name: how it looks, where it starts, which way it goes, where it ends, and that new ones keep coming until the last frame. Then anything that appears later, and when>.
END: <precise destination, matching the end image when supplied>.
SOUND: <one or two quiet sounds that fit the scene>, ambient only.
Preserve physical continuity as the framing changes.

- For a paired shot, inspect both actual files. Describe how the camera and subject travel between them. State what is revealed and what naturally leaves the view. Start the action promptly and finish at the planned destination. Remove generic freeze instructions that conflict with the move.
- For a single, specify a visible endpoint in the prompt. When splitting a difficult move, write one prompt per segment. For a shared image, tell the creator to load the same file as the end of one clip and the start of the next. Check the rendered join for pauses or drift.
- Every thing from groups B, C and D is named here. Compare the prompt with the motion map before you send it.
- Do not describe the look of what is already in the image, and do not list group A. Name a still thing only if a draft shows it moving by mistake.
- Say what happens, not what must not happen. Give seconds only when timing matters.
- Be as short as the shot allows, usually 50 to 140 words.

## Handoff

Compare the subjects and motion direction in each shot with its approved image. Open the actual file. Check configured framing, absence of embedded captions, accuracy and composition. Use build after inspection. Save each final English motion prompt separately in prompts/s01-video-v01.txt and similar files. Omit settings headers, captions and still image prompts. Store the relative path in shot["video_prompt"] in shots.json.

Review the complete ordered sequence side by side, including first versus last and every shared boundary. Open each full file again. Check proportions, material changes, missing or premature parts, direction of forces, supported camera views and the exact CAMERA line against the board. Alert on contradictions and block affected shots. Recheck after any edit. Never package a failed sequence as separate shots.

Use docs/review.json as the schema. Add a continuity verdict with reviewer and answers for identity, route and sequence. Record specific evidence. Take the motion prompt from the VIDEO section of build exactly, omitting settings and image instructions. If directions need revision, correct the underlying shot, revisit accept board and recheck affected decisions.

Run review, then pack. On failure keep the package blocked. Share the verified archive link, settings, trim and upload instructions with the usage summary. Remotion applies captions on the timeline. No account records, source photos or internal reviews in the bundle.

Use clips/SLOT-vNN.mp4, where SLOT includes the -clip suffix. Run short.py sheet ID SLOT for metadata validation and the six-frame contact sheet. Inspect the actual clip and sheet against identity and motion. Write review.json clips entries with path, sha256 and plan from inspect_clip, reviewer, verdict and answers. The ZIP is only a manual generator input. Never include fonts, captions or source references. After approval run next. Deliver only an accepted final render.

For render_draft or render_final run the corresponding short.py draft or final command. Check the entire edit for safe placement, timing, transitions, audio and continuity before acceptance. A draft uses marked temporary shots. A final must contain none. Do not order clips before draft acceptance. For make_clip package only missing originals and request the result from the external generator. Never submit to a paid service without explicit authorization.
