# STEP 3. STORYBOARD AND CREATIVE REVIEW

Whenever any storyboard sketch is shown, including a regenerated or rejected version, show the complete storyboard alongside it: every shot, all element movements and destinations, every camera move and reason, motion levels, frame counts and exact objects. Never show the sketch alone.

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

With the author's references (`new --reference FILE [FILE ...]`), next returns write_style before planning. Open every reference once, now. In style.json write under taken, per file path, what the look takes from that picture. Then describe what they share, together with the author's own words, in image, day, night and video, and the common mood in spirit: what the pictures feel like and what they never do. Sum it up in look_uk, one or two Ukrainian sentences that the author approves with the storyboard. Never borrow wording from another style profile. The selected profile only supplies caption typography.

The references lead the look and the brief only adds to it. Describe what is visible in the pictures, not what the brief calls the style. From rules 6:

- taken holds an object per file: kind (photo, drawing, painting, render or collage), takes in English (palette, how color is laid, shapes, line, texture, amount of detail, composition) and uk, one Ukrainian line for the author.
- shared lists at least three visible traits that every reference shows, in English. They open the look of the sketch request and of every frame request. image, spirit and look_uk are written from taken and shared.
- Words about the look in the brief, such as "realistic" or "unrealistic", only choose among what the references show. They never add a look that none of the pictures has. When the brief and the pictures disagree, the pictures win and you say so to the author.
- next then returns accept_look. Show every reference with its kind and Ukrainian line and the summary, exactly as status prints them, ask whether this is the look and stop. Nothing is drawn before the yes. Record it with `accept ID look`. Any later change of these fields asks again.
- A remark of the author about the look of a sketch or a frame goes into style.json, never into a request. After the new yes the sheet is drawn again from the references, because a sheet carries the look it was drawn with.

This is the only time the author's pictures are read. They are attached to the storyboard sketch request and to nothing after it: no master and no frame ever receives them. From then on the look travels as the text of style.json and through the pictures drawn since, which are the approved sketch panel and the masters. Episodes created before rules 5 keep the single anchor that prepare lists for every frame.

## Different shots

Give every original shot an angle (front, three-quarter, side, rear, low, high, overhead) and a framing (wide, medium, close, detail). Use the first four when the camera is level with the subject. A replay through source inherits both. The code combines angle, framing and camera movement. At most two identical combinations may follow one another, and a plan of four or more shots needs at least three different ones.

If the needed angle of an invented or stylized object is missing, plan a master with that angle. For a real, specific object ask the author for a reference. Never lock the camera or reduce the action to avoid the gap. If a simplification is truly necessary, record simplified with removed and why, written in Ukrainian for the author. Keep shot IDs stable so the code can notice a dropped move.

## Something happens

Every original clip needs an event: a thing that ends the shot in another state than it began. Something arrives, fills, opens, breaks, lights up, stops, joins or comes apart. Water that keeps flowing, steam that keeps rising, a glow or a wheel that keeps turning is a backdrop. It never carries a shot alone, and the code refuses such a plan with NO_EVENT.

Write events as a list of `{"item", "was", "becomes"}` in Ukrainian for the author. item is the name of a moving element from elements. was and becomes are the two states, and they differ. A shot that must stay quiet has no events and says why in calm, in Ukrainian. At most one clip of an episode may be calm, except in the mood genre.

The code shows the author how much happens in each shot: red 🔴 for no event, yellow 🟡 for one event under a fixed camera, green 🟢 for two events or an event with a moving camera. Aim for green and yellow. Plan the event first, then the camera in workflow/motion.md.

## Room for the action

In places list every item that appears or moves, each with item and to, its exact destination in the frame. Group B always needs places. For group D list what lands and stays, or explain no_places when everything leaves the frame. Compose the opening so the destination is free and nobody's face, hands or an important detail is behind it.

## Elements

For every original clip and still list everything visible in elements: objects, their moving parts, background, light and camera. Still things may share one entry. The author approves this table, so write name, direction and safeguard in short Ukrainian. Fields and accepted words are in docs/technical.md.

- direction is what the viewer sees on screen. A turn states clockwise or counterclockwise, its axis and, for repeated parts, the edge that leads.
- quote copies the part of map (or camera) that describes this movement with the same direction. If the map lacks the direction, add it there first, because the map becomes the Flow prompt.
- type names the hardest thing that happens, never a milder one. The code turns it into the risk, and the shot takes the highest. High risk needs a safeguard for the element and a simpler fallback for the shot.
- A stream that runs through the whole shot, such as water in a pipe or steam above a pot, belongs to group C and is drawn on the start frame. Group D is only for what enters once the motion starts. A fluid or smoke element in D says why it is not there yet in absent, in Ukrainian. Two shots of one process then show it the same way.
- Give every object in views a Ukrainian name. Set exact true only for an object the author asked to keep exact, and add sides and why for it. Only exact objects get masters. The storyboard lists them, lists the others as drawn without a master, and the author may mark any of those exact before approving. An object is exact in every shot that shows it or in none.

## Planning and approval

- Explain each shot's role in plain English. For an explainer, pose a question and deliver an answer. For a story, mood or experiment, use an appropriate arc or sensory change. Never impose an educational conclusion.
- Write a Ukrainian caption within captions.max_words in a timed captions array or use [] for a deliberate omission. Choose its look from the theme and hint its place away from the subject and its path, varying both with a reason. Respect safe_area. Fill the configured output aspect ratio.
- For original clips write frame, camera, map, beats, keep, end and sound in English, and hold where the cut needs a still ending. beats has at least three steps: how the action starts, how it develops, its result. Each names a thing from the map. end describes the final picture, where each thing rests and what has changed, never the motion again. move.why says in Ukrainian why this camera move is the base one for the scene, or why the camera stands still. Follow the field notes in workflow/video.md. Use one dominant action, up to two quiet ones. Consider hidden surfaces, count, contacts, deformations, finger work and tight timing. Plan one complete opening in its setting. Use end_image only when the exact final position matters. A paired shot containing D requires transient_plan explaining the cut or transition.
- In uses, name only cards or episode references. For each generated frame plan checks before drawing. Use positive yes/no questions about counts, placement, actual motion phase and style, applicable to both endpoints. Mark a factual, identity or physical requirement critical, a material distraction major, a minor finish cosmetic. At least one critical question.
- Review the plan as a viewer before spending a generation. Write creative.json using docs/creative.json as a format example. Set plan to the digest next names. It covers shots.json without video_prompt, and any other plan change makes the review stale. Reread the changed plan before recording a new digest. In cites give each answer the shot IDs and the exact plan fields it relies on. Cite angle and move for variety and move for motion. Use move for the effective camera movement and a dotted path such as map.B for nested fields. A quoted part of a long text field is enough. Never claim an angle or camera move that the cited shots do not have. The critical medium answer must quote the author's exact words on appearance and movement from idea.md and name the shot IDs that fulfill them. If a detail is unspecified, quote the available intent and identify the assumption. Never invent a quote. Give a specific reason for each answer. Do the first two seconds earn attention? Does the story read silently? Are adjacent views really different? Is the destination obvious? Does every shot earn its time? Is there a fresh visual detail? Does the ending fulfil this particular brief? A quiet detail can be the surprise. Revise weak shots and reassess before proceeding.
- Episodes created before these rules (no rules field in state.json) keep their original gates. Never migrate them. For such a schema 2 board fill only missing fields in place, including medium. Preserve story and image approvals. Resubmit affected shots through accept_board with the full breakdown and any zero-clip warning.
- At make_sketch draw one sheet with every shot in order, up to six shots per sheet. Use sketches that are rough in form and true in look: the palette, line character and texture of the attached references. From rules 5 the sheet is the only picture drawn from those references, and every frame takes its look from its own panel and from style.json. Each panel shows the angle, scale, main action and where it ends. Every moving element gets one thin plain arrow in its direction, without arcs, rings or extra shapes that could be mistaken for objects. Numbers and arrows are allowed only here. Never draw or overlay captions on a sketch: the author first sees them in the draft. From rules 6 the code composes the request: send each sheet's prompt from next exactly as it is, with every file in attach, and save both as `{"prompt": "...", "attach": ["..."]}` at the sheet's request path before the call. `sketch ID` refuses a sheet whose saved request is missing, edited (PROMPT_EDITED) or sent without a reference (NO_REFERENCE). To change the result change style.json, the plan or a shot's fixes, never the prompt. Save at the paths in sheets, compare every panel with shots.json, correct mismatches, then run sketch. This is a generation, so follow workflow/usage.md. Every shot of the whole video gets a fully drawn panel now, never only the first one. Mark the panel boxes in sketches/panels.json. After approval each panel guides its own clean frame, so draw the real scale, crop, light and energy in it. A plan change with the same shots in the same order keeps the sheet the author has already seen, before the first approval as well as after it: next returns keep_sketch, run `sketch ID --keep` and show the sheet with the new board. A correction to one frame or one shot never redraws the sheet. Draw a new sheet only when shots are added, removed or reordered, or when the author asks for one. In episodes before rules 5 keeping needs the author's words: `sketch ID --keep "Actual words"`.
- A remark about how one frame is drawn goes into that shot's fixes, a list of English sentences. It reopens only that frame. A remark about what the shot shows goes into frame, map, beats, end or events and needs the board again. Never type a correction into an image request.
- At accept_board show the sketch sheets first, then the whole breakdown from next in Ukrainian. Include, exactly as status prints them: the motion table with the level of motion, the event, what appears only in motion and which frames each shot needs, the totals of start frames, end frames and master views, the style line, the camera line of every shot with its reason, the element table of every shot, and the exact objects with the ones drawn without a master. A camera line marked with a warning names what the generator will invent beyond the frame edge, so read it out. State every simplification with its reason. Put the zero-clip warning first when present. Give both shot counts and screen seconds, then the table of shot, what we see and who makes it. Use the coded-diagram label from status for graphic shots. Summarize the visible action and reason in plain language. Ask about the whole sheet. Record the decision with accept board. Then follow workflow/masters.md for generated subjects and layers.
