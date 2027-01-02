# Changelog

## The motion mark counts what happens, not the camera

- 🟢 now needs two or more different things that change in the shot. One thing changing is 🟡 whatever the camera does. Before, one event with any camera move, even a push-in, was already marked 🟢.

## Photo references give photographs

- The sketch request asked for simple shapes without fine detail whatever the references were, so photographs came back as a simplified render. The request now opens with what the references are, a photograph, a render, a drawing, a painting or a collage, and for photographs and renders it asks for a quick picture with their full realism.
- Frame requests open with the same kind. The look summary the author approves shows it.

## Captions sit on the calm part of the picture

- Until now a caption stood at the place written in the plan, whatever the picture showed, so it often covered the subject. Now the code measures every generated image right after the generation and keeps a map of where it is busy.
- At render the caption keeps its planned place when the picture is calm there and otherwise moves to the calmest spot near it, always inside the safe area. A shot with a start and an end image counts both, and the final also counts six moments of the clip.
- Nothing changes for the author and the agent does not open the images for it. Every episode with caption looks gets this, so an older draft is rendered again.
- In new episodes (rules 6) the frame and sketch requests name the caption area and ask to keep it calm.

## References lead the look, and the usage reserve can be waived

- The author's references are the main source of the look and the brief only adds to it. Each reference is described as what it is, a photo, a drawing, a painting, a render or a collage, with what the look takes from it, and the traits all of them share open every request. A word of the brief can choose among what the pictures show but cannot add a look that none of them has.
- The author reads that analysis and says yes before any sketch is drawn. A later remark about the look changes the description, asks again and redraws the sheet.
- The code now composes the storyboard sketch request. It must be sent unchanged with every reference attached and saved beside the sheet, otherwise the sheet is refused. Frame requests open with the shared traits too.
- These gates apply to new episodes (rules 6). Earlier episodes keep their rules.
- The 20% usage reserve is no longer a hard stop. The agent warns once and asks. The author's word to continue, recorded with `usage ID continue`, lets the work run until that limit resets, with a warning line in the status. This applies to every episode.

## The storyboard comes with every sketch

- Every time a sketch sheet is shown, the first one, a redrawn one or a kept one, the whole storyboard is shown with it: every shot, the motion and events, the camera with its reason, the frames and the element tables. A sheet is never shown alone.
- The storyboard is printed already at the step that draws the sketch, so the author can read it before the sheet exists.
- A sketch the author has seen stays when the plan changes before the first approval, as it already did after it. The author then approves the sheet and the new storyboard together.

## Events, base camera moves and references read once

- Every clip needs an event: something ends the shot in another state than it began. Flowing water, rising steam or a glow alone no longer passes. One calm clip per episode is allowed with a reason.
- The storyboard shows how much happens in each shot, 🟢 a lot, 🟡 moderate or 🔴 little, the event itself, what appears only in motion, and whether the shot needs a start frame or a start and an end frame, with totals.
- Each scene states its base camera move and why, a fixed camera included. An orbit of up to 20 degrees needs no extra picture. A wider one needs a drawn end frame or master views.
- The action has at least three steps that name real things, and the ending describes the final picture instead of repeating the motion.
- A stream that runs through the whole shot is drawn on the start frame. Only what enters later is left for the video.
- Masters are drawn only for objects the author marks exact at the storyboard. A missing master holds back its own shot, not the whole episode.
- All look references are read once at the start and summed up for the author. After the storyboard sketch they are never attached again. Frames are drawn from the masters, the sketch panel and the described look. A raw reference in a frame request is refused.
- The frame request is composed from the plan. A correction goes into the plan, so it survives every redraw. The author sees which files were attached to each frame.
- A correction to one frame no longer redraws the storyboard sketch. The approved sketch stays while the plan shows the same shots, and an unused newer sheet no longer blocks keeping it.
- Risk is marked 🟢 low, 🟡 medium, 🔴 high.
- Episodes created earlier keep their gates.

## Timed clip prompts and proven camera moves

- The clip prompt now lists the action in timed steps from the first second to the last, what must stay the same and the still ending. The camera line names the opening view, the move and the final framing.
- The code composes the prompt from the plan. A hand-edited prompt does not pass the handoff.
- A camera move must prove what it brings into view. An orbit, reverse angle, rise or track needs reference views of a named subject. A pull back needs a drawn end frame. A pan or tilt needs an end frame, reference views, or a line telling the author what Flow will invent beyond the edge.
- An orbit states its arc. Above 90 degrees it also needs a drawn end frame.
- Before approval the author sees what stands behind every moving camera. The list of complex objects is printed again.
- A high-risk shot carries its safeguards into the prompt. START.md in the ZIP lists them as checks for each returned take.
- Episodes created earlier keep their gates and their shorter prompts.

## Element table for the plan

- Before approval every shot shows what moves, which way, the risk and the safeguard. The same table appears beside the finished frame.
- The code sets the risk from the type of movement. High risk needs a safeguard and a fallback.
- Movement without a direction does not pass. The direction in the table must also be in the motion description that becomes the Flow prompt.
- Complex objects list the shots they appear in, the sides they need and why.
- In older episodes the table is optional and reopens no approvals.
- Clips are packed for Flow without rechecking images the author already accepted.

## The author judges images

- By default the chat does not inspect images. It draws, shows the result and waits for the author, so the limit goes to drawing. A frame is checked when the author asks.
- After a rejection the image is drawn again from the original references with the same prompt. A request that draws over an earlier version does not run.
- The author's rejection itself permits a new attempt. The attempt limit applies only to corrections the agent starts on its own.
- Frame color and darkness must stay close to the sketch. Words that strengthen light or color are not added to the request.
- Facts, story, board, captions and prompts are checked as before.

## Stop at the usage reserve

- When 20% of the daily or five-hour limit is left, no new generation starts. The chat saves its work and stops until the reset.
- One cheap check after each reply is enough. Without limit data the chat says so.
- "Continue ID" is enough in any chat. The agent reads the notes, saves files and records usage itself.

## The theme sets the caption look

- Each theme has several caption looks: for a title, an explanation, a short fact and a quiet moment. A look sets the font, frame, color and accent.
- The agent picks a look and hints at the place. The code puts the caption in the safe area and moves it away from important objects marked during the frame check.
- The key word stands in its own large row. Frames have paper, a rough edge and a hard shadow in the style of the theme.
- The author first sees captions in the draft, not on the sketch.
- Lines break by meaning. Unreadable contrast stops the work. Older episodes keep their panel.

## Approved sketch as a guide

- The sketch shows every scene of the video at once. The code refuses it if a panel is missing or empty.
- The generator sees the sketch panel of its own shot. Scale, crop, light and energy come from it, while the art is drawn anew.
- A frame that lost the energy of the sketch or copied it with its arrows is rejected. The author sees the reference, panel and new frame side by side.
- An approved sketch can be kept after a plan change with the author's words. Whole sheets and panels of other shots remain forbidden in requests.

## Sketch, room for the action and one look

- Before board approval the agent draws a sheet with sketches of every shot. The sheet is bound to the plan. After a change a new sketch and a new "+" are needed.
- Every shot has an angle and a framing. More than two identical combinations in a row stop the board. A simplified camera move or action is shown to the author with its reason.
- For moving items the plan names the final place. The code rejects a frame where an item lacks room or would cover a character.
- `new --reference` makes the author's picture the model for the look. Frames of other shots and sketches are forbidden in requests. A color difference above Delta E 8 from the first approved image blocks the frame.
- A plan review is valid only for the plan it checked and cites its fields.
- The default mode is Guided. Episodes created earlier keep their own rules.

## Schema 2 · Remotion

- Frozen episode configuration, caption and format checks. Older episodes are protected from automatic migration.
- The next step is derived from files. Separate decisions for the story, shots, frames, clips and exports. The default mode is Assisted.
- next, accept and reject replace the manual stage field and the shared plan fingerprint. An approved frame survives a caption change.
- Remotion assembles the local draft and final. The ZIP is used for missing clips. Added transparent layers, overlays, clip reuse and audio checks.

## 0.5.2 · Corrections without another permission

- Rejecting a master or frame during generation starts a targeted correction in every mode. A question about a possible error starts only a check.
- The attempt log limits automatic corrections to two per original. Guided mode leaves the final creative decision to the author.

## 0.5.1 · Version check

- At the start and after resuming, the agent checks whether main is current. If a clean copy can be updated safely, it updates it and rereads the rules. If there is no network or local changes prevent the update, the agent says so.

## 0.5 · Typography

- Five themes gained fonts with Ukrainian letters and caption settings. New episodes keep a copy of the chosen font. Archives with captions contain the font, its license and editing settings.

## 0.4 · Masters before scenes

- Before generating scenes the agent collects the needed views and compares components. For any complex object, even in a single scene, the opening view, intermediate reveals and final view are checked regardless of camera movement. Visible parts are checked separately.
- For approval the agent sends one short question, showing the scope of generation and what stays fixed.

## 0.3 · Direction, review and accounting

- Added three working modes, a review of the idea before drawing and separate reviewing with explicit labeling of self-review.
- A choice is bound to a file and plan. Cards, views, duration, image and motion are checked before export. Older episodes need a new check before a new export.
- After each generation the agent shows available changes in the account limits. Measured tokens are recorded separately. Video materials and the log stay local.

## Earlier changes

- Added four local skills for architectural scenes from Gridline, Gaia Computer Technologies and Constructelligence. The agent receives the relevant excerpts at each stage. Export requires links to the sample, a geometry comparison, an image assessment and a positive verdict for every architectural frame.

- Shared checks of views and frame sequence apply to every topic. Architectural rules moved to workflow/topics/architecture so they do not affect other subjects.
- A topic can be set for the video or a single shot. Tests check topic separation, compatibility with older episodes and a repeated review after a topic change. The agent judges the visual accuracy of generated frames.

## 0.2.1 · 2026-12-26

- English instructions, templates, technical messages and library cards. Conversation and captions stay in Ukrainian.
- Added an English README with a diagram. The original v21 and the research are kept.
- Added a test of language separation in requests, the original idea and the final package.

## 0.2 · 2026-12-26

- The chat guides from an empty request, a topic, a photo or a finished story. The target is 24 s for a regular video and 8 s for a single clip.
- The README has a diagram, a sample dialogue and the frame handoff. Commands moved to [the reference](docs/technical.md).
- Added a completeness check and a local ZIP of approved frames, motion and captions.
- [Separate analysis of the niche](docs/chat-review.md). Code checks do not replace trial production.

## 0.1 · 2026-12-26

- The starting version is BASE PROMPT v21. Six steps, the commands, the A–D map and the approval cycle are kept.
- Separate styles, video state, request building, plan checks and library samples.
- Checked with local tests. The effect on cost and the share of successful generations is not yet known.

## Template for the next check

Date and commit · one changed rule · what should improve · model and mode · references · result before and after on three scenes · price · keep or roll back.
