# Motion direction

Plan the movement after the story is chosen and before composing stills. This is an internal pass within the storyboard stage. It needs no extra user approval. Apply it in every visual style, including AUTO.

## View coverage before proposing motion

For each recurring subject, record a canonical reference, visible faces, fixed proportions, landmark counts and unknown sides. Trace opening, intermediate and final sightlines. A single photograph cannot establish unseen geometry. Even a small orbit can reveal unknown surfaces. Require consistent views covering the entire path or a verified 3D model for an orbit, reverse view or rotation of the subject. A second invented angle does not count. Verify model renders against the master. Check whether each promised manual action can be shown within its time budget.

If unsupported, alert immediately before generating. Offer a locked shot of the visible face, a cut to a verified detail or an in-frame crop. Never promise a safe angle based on degrees alone. Record any revised path. Use "Locked." for a fixed camera. Other paths require view_evidence in shots.json with camera copied exactly, coverage ("visible-only" for a move within verified pixels or "multi-view" for supported changes of viewpoint), and basis identifying sources and landmarks. Run check before drawing.

## Shot planning

1. Write one line per shot in board.md: opening composition → what starts moving and why → route through the scene → final composition and what the viewer learns → transition out. Name the subject, its screen direction and a recognizable landmark that connects the views. Record what stays fixed in world space.
2. Start the first meaningful action or reveal within the first second unless the story needs a deliberate pause. Make the change easy to see on a phone with sound off. A tiny tilt, ambient movement, a slow zoom on an unchanged diagram or a prescribed camera move without a destination is insufficient.
3. Choose one dominant action. A moving subject can carry the shot with the camera locked. A camera move can carry a reveal if it uncovers new information. Describe its path, framing and destination. Use foreground occlusion, a change of scale or a change of viewpoint when motivated. Alternate movement and brief readable arrivals. Vary shot duration with the action.
4. Default to two visibly distinct keyframes for most shots. Aim for roughly 70–80% across a multi-shot sequence. Use the closest useful whole-shot count, e.g. four of five. This is a planning target, never a quota. A single start is appropriate for meaningful continuous action, cycles, transients or a generator without end-frame support. Record a short reason for each single and still describe its final state.
5. Compare the two planned stills at thumbnail size. The audience should be able to tell what changed or was revealed without reading the prompt. Change subject position, physical state, scale or composition substantially. A different color, crop or expression alone rarely tells the whole story.
6. Trace one plausible path from start to finish. Preserve identity, geometry, lighting and spatial relationships as perspective changes. If the transition would require unrelated objects to morph, an impossible camera path or a sudden reversal, use a motivated cut or split at a meaningful intermediate view. Recheck total edited duration and supported clip lengths after splitting.
7. Read the sequence in order. Carry a direction, object or gaze across each cut where possible. Reuse matching boundary images when appropriate. Flag a run of repetitive shots and redesign the weakest one before drawing.

# THE MOTION MAP. Nothing in the frame stays without a group; similar things and the background may share one entry. Imagine the thing now and one second later:
A. Static: nothing has changed. It is drawn, and the video prompt does not list it.
B. Moves as a unit: the same shape in another place or at another angle. Draw it once per keyframe, in its actual position at that instant.
C. Changes in place: the same place, but its shape or surface keeps changing. Draw the correct stable state at each endpoint. Describe the change between them in the video prompt.
D. Fast and transient: every mark is new, because it is fast, small, or lives for a moment. It is never drawn, neither in the start nor in the end image. Only the video prompt creates it.
C or D? If the scene loses its shape or light without the thing, its main body is C, and only the separate marks it throws off are D. If the scene stays the same without it, all of it is D.
A thing with moving parts gets one entry for the whole and one for each part: what it is joined to, where it turns, which way it can go. Parts driven by one cause count as one movement.
For everything in B, C and D write what drives it, where it starts, which way it goes, along what, where it ends, and whether it lasts for the whole shot.
Never draw a sign of motion for any group: no speed lines, blur, ripples, splashes, trails or flying bits. What is drawn becomes part of the picture: in the video it freezes or trembles, and a second, moving copy appears on top.
