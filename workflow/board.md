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

## Planning and approval

- Explain each shot's role in plain English. For an explainer, pose a question and deliver an answer. For a story, mood or experiment, use an appropriate arc or sensory change. Never impose an educational conclusion.
- Write a Ukrainian caption within captions.max_words in a timed captions array or use [] for a deliberate omission. Respect safe_area. Fill the configured output aspect ratio.
- For original clips write frame, camera, map, end and sound in English. Use one dominant action, up to two quiet ones. Risk is low, medium or high. Consider hidden surfaces, count, contacts, deformations, finger work and tight timing. For high risk supply a concrete simpler fallback. Plan one complete opening in its setting. Use end_image only when the exact final position matters. A paired shot containing D requires transient_plan explaining the cut or transition.
- In uses, name only cards or episode references. For each generated frame plan checks before drawing. Use positive yes/no questions about counts, placement, actual motion phase and style, applicable to both endpoints. Mark a factual, identity or physical requirement critical, a material distraction major, a minor finish cosmetic. At least one critical question.
- Review the plan as a viewer before spending a generation. Write creative.json using docs/creative.json as a format example. The critical medium answer must quote the author's exact words on appearance and movement from idea.md and name the shot IDs that fulfill them. If a detail is unspecified, quote the available intent and identify the assumption. Never invent a quote. Give a specific reason for each answer. Do the first two seconds earn attention? Does the story read silently? Are adjacent views varied? Is the destination obvious? Does every shot earn its time? Is there a fresh visual detail? Does the ending fulfil this particular brief? A quiet detail can be the surprise. Revise weak shots and reassess before proceeding.
- For an older schema 2 board fill only missing fields in place, including medium. Preserve story and image approvals. Resubmit affected shots through accept_board with the full breakdown and any zero-clip warning.
- At accept_board show the whole breakdown from next in Ukrainian. Put the zero-clip warning first when present. Give both shot counts and screen seconds, then the table of shot, what we see and who makes it. Use the coded-diagram label from status for graphic shots. Summarize the visible action and reason in plain language. Ask only about pending plans. Record the decision with accept board. Then follow workflow/masters.md for generated subjects and layers.
