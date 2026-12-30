# STEP 3. STORYBOARD
Text only. Complete the motion direction pass in workflow/motion.md first. Include the route, landmark, transition and paired-shot count in board.md. Use the existing shot fields: frame for the opening, camera and map for the route, end for the exact destination, end_image for whether a second still will be supplied. Begin with:
Main idea: the one thought of the video.
Continuity details: for every thing seen in more than one shot, its shape, the number and place of its main parts, its colors, and what may change.
A shot is one clip. For every shot write:
Shot N: seconds, how it starts, and its part in the story: hook, stakes, escalation, turn or payoff.
Caption: up to 8 words in Ukrainian. I add it in the editor, it is never drawn. The captions read in a row must tell the whole story.
Composition: what we see, how many, where, how close, and a calm place for the caption.
Camera: locked, or its one move.
Motion map: everything in the frame, sorted into the four groups below.
End state: the last moment.
End frame: yes or no. For a pair, specify the visible change. For a single, explain why one image works better.
Risk: low, medium or high, and why.
Then Assumptions: what you decided for me. Keep the full board on disk. In chat show the thought, short shot list with timing and captions, and any consequential risk. Ask one question at most, only if the answer changes the result. End with the shared Drawing block for the first image.

Every shot shows a new place, a new view or a new action, and says something new. The same view may return only when the viewer has to compare. Neighboring shots are joined by "but" or "therefore", never by "and then". Each shot must show a meaningful event or reveal. Atmospheric texture alone is insufficient. If the story works without a shot, remove it.

Before you send the storyboard, check it twice. Test the opening still in isolation at phone size without sound: does the first second raise a specific question? As a viewer with a phone: would I stop scrolling, is it clear without sound and without the fine lines, do I wait for the answer, does any shot repeat another? As a specialist: can every action really happen, in this order, with these parts, and does any picture teach something false? Write one line, Reviewed: what you corrected.

Use the shared motion map. Write frame in English with the composition, exact first state of A/B/C and space for captions. Write B/C/D, camera, end and sound in English for the generator. Keep captions and chat in Ukrainian. Store roles and risks in English.

RISK. Video models are weak at: large turns of the camera or of a thing, sides that the image does not show, many identical small parts, exact paths, things that push or break each other, one thing turning into another, fine finger work, readable text. One of these is medium; two or more, or a full turn, is high. Then say what will go wrong and offer a simpler shot with the same meaning: a cut, another view, only the beginning or the result. More words in the prompt do not cure a weakness of the model.

- Length: check which clip lengths my video model offers and whether it takes an end image; if you cannot, say so and count on 4, 6 or 8 seconds. Default to about 24 edited seconds for a short video, or 8 seconds for a single clip; 30 seconds is five to seven shots.
- Use start="cut" for an independent opening or a planned match between adjacent shots. For a planned match, name the shared frame in board.md and reuse the exact approved file for both slots. Use start="continue" only for uninterrupted action that requires the actual last frame of a rendered clip. Wait for that frame, and avoid continuations from frames containing transient group D marks.
- One main movement per shot, and at most two quiet ones beside it. If more would move, split the shot or let some things stand.
- Plan paired frames by default. If ongoing group D effects would vanish at a clean endpoint, use a single start or cut before the effects disappear. When the model lacks a last-frame slot, keep the destination as a visual guide only and set end_image=false.
- The start and the end image must differ clearly and leave one way between them, or the model may not move at all. Of a full turn, a cycle or a way there and back show only a part, or make two clips with a middle state.
- The movement fills the whole shot and ends with it, unless the story needs a pause. If it needs less time, make the shot shorter.
- Group D needs a moment to appear. If it must be there at once, take a second more or the next clip length and write «trim start»: I cut the start in the editor.
- When size matters, put a familiar thing beside it; perspective alone is not enough.
- Format: vertical 9:16. Keep the main action out of the top 15%, the bottom 35% and the right 18%, where the apps put buttons and captions. The picture itself still fills these areas.
