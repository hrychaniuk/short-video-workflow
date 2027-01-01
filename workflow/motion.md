# Motion direction

Plan the movement after the story is chosen and before composing stills. This is an internal pass within the storyboard stage. It needs no extra user approval. Apply it in every visual style, including AUTO.

## View coverage before proposing motion

For each recurring subject, record a canonical reference, visible faces, fixed proportions, landmark counts and unknown sides. Trace opening, intermediate and final sightlines. A single photograph cannot establish unseen geometry. Even a small orbit can reveal unknown surfaces. Require consistent views covering the entire path or a verified 3D model for an orbit, reverse view or rotation of the subject. A second invented angle does not count. Verify model renders against the master. Check whether each promised manual action can be shown within its time budget.

If unsupported, flag the shot. Obtain the missing master or reference first. If that is impossible choose a verified crop, cut or fixed view and declare it in simplified. A fixed camera has move.kind locked and camera "Locked.". For other moves set move.kind (push, pull, pan, tilt, track, orbit, reverse or rise), direction, target, coverage and basis. Only push, pull, pan and tilt confined to the verified image may use visible-only. All other moves require multi-view coverage. Document actual sources and landmarks throughout. Use the exact camera line computed by quality.camera. Check the declared type against the intended route.

Read workflow/map.md when assigning groups. Start from cuts. A match uses the same file across adjacent shots. A continuation needs the actual last rendered frame and cannot follow D. Trim an initial transient only if necessary.

## Shot planning

1. Write one line per shot in board.md: opening composition → what starts moving and why → route through the scene → final composition and what the viewer learns → transition out. Name the subject, its screen direction and a recognizable landmark that connects the views. Record what stays fixed in world space.
2. Start the first meaningful action or reveal within the first second unless the story needs a deliberate pause. Make the change easy to see on a phone with sound off. A tiny tilt, ambient movement, a slow zoom on an unchanged diagram or a prescribed camera move without a destination is insufficient.
3. Choose one dominant action. A moving subject can carry the shot with the camera locked. A camera move can carry a reveal if it uncovers new information. Describe its path, framing and destination. Use foreground occlusion, a change of scale or a change of viewpoint when motivated. Alternate movement and brief readable arrivals. Vary shot duration with the action.
4. Default to a single complete starting image for each original clip. Describe the destination in every prompt. Add an end image only when precise final placement is essential and the profile supports it. Keep full reference coverage of the route even with one generated frame.
5. When an end image is required, compare both stills at thumbnail size. The audience should be able to tell what changed or was revealed without reading the prompt. Change subject position, physical state, scale or composition substantially. A different color, crop or expression alone rarely tells the whole story.
6. Trace one plausible path from start to finish. Preserve identity, geometry, lighting and spatial relationships as perspective changes. If the transition would require unrelated objects to morph, an impossible camera path or a sudden reversal, use a motivated cut or split at a meaningful intermediate view. Recheck total edited duration and supported clip lengths after splitting.
7. Read the sequence in order. Carry a direction, object or gaze across each cut where possible. Use an exact copy of a boundary image when appropriate. The code stops three identical combinations of angle, framing and camera movement in a row. Redesign the weakest shot.
