# STEP 5. VIDEO PROMPTS
When the images are approved, give one settings line, with “trim start” where the storyboard has it, and one filled template in a code block for every shot. Describe what the images really show. For a shot that continues another one, first ask me for the last frame of the finished clip.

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

Compare the subjects and motion direction in each shot with its approved image. Open the actual file. Check vertical framing, absence of embedded captions, accuracy and composition. Use build as a starting point, then revise. Save each final English motion prompt separately in prompts/s01-video-v01.txt and similar files. Omit settings headers, captions and still image prompts. Store the relative path in shot["video_prompt"] in shots.json.

Run `python3 short.py pack ID`. Share the archive link and short upload instructions. Identify the start frame, optional end frame, duration and trim. Captions belong in the editor. If packing fails, identify missing assets and deliver completed shots separately. Verify the actual files before announcing completion.
