# STEP 3. STORYBOARD AND CREATIVE REVIEW

Plan from the brief. Record the story, action, continuity, routes, transitions, references and assumptions in board.md. Write the ordered shots in shots.json. Use on_screen in whole output frames and keep each block contiguous within duration.block. Check supported lengths and the requested duration. Plan narration before timing when requested.

## Who makes the shot

Choose what the viewer sees before choosing a tool. Set shows, kind and a concrete reason for every shot, including reused clips. See docs/shot.json and tests/fixtures/clip.json.

| What the viewer sees | shows | kind | Producer |
|---|---|---|---|
| Physical action in a setting, including the motion of a mechanism | real_motion | clip | Flow |
| A fixed subject with gentle camera movement over one picture | real_still | still | Remotion |
| A fixed subject requiring a real change of viewpoint or surroundings | real_still | clip | Flow |
| An isolated explanation of exact numbers, comparisons or construction | diagram | graphic | Remotion, coded diagram |
| A static explanatory drawing with gentle camera movement | diagram | still | Remotion |

Physical motion defaults to Flow even in a stylized illustration. A real object in its environment cannot be a diagram. Explain the exact quantity, comparison or structure in a diagram's reason. Use LayerRig or a custom scene for diagrams and collage only. Never animate photographic parts in code to replace video. Captions, charts, overlays, transitions and editing belong to Remotion regardless of the underlying shot.

For a graphic supply scene, props and optional layers. For a still supply frame, light, uses, checks and motion. Only original clips need a generator plan. Reuse an earlier original via source and playback. Reverse only verified reversible action, never dispersal or fluid flow.

## Look

With an author's reference (`new --reference FILE`), next returns write_style before planning. Open the anchor and describe what is visible in it, together with the author's own words, in the image, day, night and video fields of style.json. Never borrow wording from another style profile. The selected profile only supplies caption typography.

## Different shots

Give every original shot an angle (front, three-quarter, side, rear, low, high, overhead) and a framing (wide, medium, close, detail). Use the first four when the camera is level with the subject. A replay through source inherits both. The code combines angle, framing and camera movement. At most two identical combinations may follow one another, and a plan of four or more shots needs at least three different ones.

If the needed angle of an invented or stylized object is missing, plan a master with that angle. For a real, specific object ask the author for a reference. Never lock the camera or reduce the action to avoid the gap. If a simplification is truly necessary, record simplified with removed and why, written in Ukrainian for the author. Keep shot IDs stable so the code can notice a dropped move.

## Room for the action

In places list every item that appears or moves, each with item and to, its exact destination in the frame. Group B always needs places. For group D list what lands and stays, or explain no_places when everything leaves the frame. Compose the opening so the destination is free and nobody's face, hands or an important detail is behind it.

## Elements

For every original clip and still list everything visible in elements: objects, their moving parts, background, light and camera. Still things may share one entry. The author approves this table, so write name, direction and safeguard in short Ukrainian. Fields and accepted words are in docs/technical.md.

- direction is what the viewer sees on screen. A turn states clockwise or counterclockwise, its axis and, for repeated parts, the edge that leads.
- quote copies the part of map (or camera) that describes this movement with the same direction. If the map lacks the direction, add it there first, because the map becomes the Flow prompt.
- type names the hardest thing that happens, never a milder one. The code turns it into the risk, and the shot takes the highest. High risk needs a safeguard for the element and a simpler fallback for the shot.
- For each complex object give name, sides and why in views, one sentence in Ukrainian.

## Planning and approval

- Explain each shot's role in plain English. For an explainer, pose a question and deliver an answer. For a story, mood or experiment, use an appropriate arc or sensory change. Never impose an educational conclusion.
- Write a Ukrainian caption within captions.max_words in a timed captions array or use [] for a deliberate omission. Choose its look from the theme and hint its place away from the subject and its path, varying both with a reason. Respect safe_area. Fill the configured output aspect ratio.
- For original clips write frame, camera, map, beats, keep, end and sound in English, and hold where the cut needs a still ending. Follow the field notes in workflow/video.md. Use one dominant action, up to two quiet ones. Consider hidden surfaces, count, contacts, deformations, finger work and tight timing. Plan one complete opening in its setting. Use end_image only when the exact final position matters. A paired shot containing D requires transient_plan explaining the cut or transition.
- In uses, name only cards or episode references. For each generated frame plan checks before drawing. Use positive yes/no questions about counts, placement, actual motion phase and style, applicable to both endpoints. Mark a factual, identity or physical requirement critical, a material distraction major, a minor finish cosmetic. At least one critical question.
- Review the plan as a viewer before spending a generation. Write creative.json using docs/creative.json as a format example. Set plan to the digest next names. It covers shots.json without video_prompt, and any other plan change makes the review stale. Reread the changed plan before recording a new digest. In cites give each answer the shot IDs and the exact plan fields it relies on. Cite angle and move for variety and move for motion. Use move for the effective camera movement and a dotted path such as map.B for nested fields. A quoted part of a long text field is enough. Never claim an angle or camera move that the cited shots do not have. The critical medium answer must quote the author's exact words on appearance and movement from idea.md and name the shot IDs that fulfill them. If a detail is unspecified, quote the available intent and identify the assumption. Never invent a quote. Give a specific reason for each answer. Do the first two seconds earn attention? Does the story read silently? Are adjacent views really different? Is the destination obvious? Does every shot earn its time? Is there a fresh visual detail? Does the ending fulfil this particular brief? A quiet detail can be the surprise. Revise weak shots and reassess before proceeding.
- Episodes created before these rules (no rules field in state.json) keep their original gates. Never migrate them. For such a schema 2 board fill only missing fields in place, including medium. Preserve story and image approvals. Resubmit affected shots through accept_board with the full breakdown and any zero-clip warning.
- At make_sketch draw one sheet with every shot in order, up to six shots per sheet. Use rough sketches in the look of the attached anchor. Each panel shows the angle, scale, main action and where it ends. Every moving element gets one thin plain arrow in its direction, without arcs, rings or extra shapes that could be mistaken for objects. Numbers and arrows are allowed only here. Never draw or overlay captions on a sketch: the author first sees them in the draft. Save at the paths in sheets, compare every panel with shots.json, correct mismatches, then run sketch. This is a generation, so follow workflow/usage.md. Every shot of the whole video gets a fully drawn panel now, never only the first one. Mark the panel boxes in sketches/panels.json. After approval each panel guides its own clean frame, so draw the real scale, crop, light and energy in it. If the author likes an approved sheet and only the plan text changed, keep it with sketch --keep and the author's actual words instead of drawing a new one. Keep only when every panel still shows the new plan.
- At accept_board show the sketch sheets first, then the whole breakdown from next in Ukrainian. Include the element table of every shot, the camera line of every moving camera and the list of complex objects exactly as status prints them. A camera line marked with a warning names what the generator will invent beyond the frame edge, so read it out. State every simplification with its reason. Put the zero-clip warning first when present. Give both shot counts and screen seconds, then the table of shot, what we see and who makes it. Use the coded-diagram label from status for graphic shots. Summarize the visible action and reason in plain language. Ask about the whole sheet. Record the decision with accept board. Then follow workflow/masters.md for generated subjects and layers.
