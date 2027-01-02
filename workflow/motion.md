# Motion direction

Plan the movement after the story is chosen and before composing stills. This is an internal pass within the storyboard stage. It needs no extra user approval. Apply it in every visual style, including AUTO.

## View coverage before proposing motion

For each recurring subject, record a canonical reference, visible faces, fixed proportions, landmark counts and unknown sides. Trace opening, intermediate and final sightlines. A single photograph cannot establish unseen geometry. Even a small orbit can reveal unknown surfaces. Require consistent views covering the entire path or a verified 3D model for an orbit, reverse view or rotation of the subject. A second invented angle does not count. Verify model renders against the master. Check whether each promised manual action can be shown within its time budget.

If unsupported, flag the shot. Obtain the missing master or reference first. If that is impossible choose a verified crop, cut or fixed view and declare it in simplified. A fixed camera has move.kind locked and camera "Locked.". For other moves set move.kind (push, pull, pan, tilt, track, orbit, reverse or rise), direction, target, coverage, basis, from and ends_on. Document actual sources and landmarks throughout. Use the exact camera line that next prints. Check the declared type against the intended route.

## The base move of a scene

The camera does not have to move in every shot. For each scene decide which move is its base one, the move that shows this subject and this action best, and write the reason in move.why in Ukrainian. A fixed camera is a choice with a reason too. The author sees every camera line at the storyboard and approves it only there.

| The scene | Base move |
|---|---|
| A building, machine or other solid object standing still | A small orbit of 5 to 15 degrees, so the volume reads |
| A flow of water, steam, traffic or a crowd | A slow move against the flow, so it passes the camera faster |
| A mechanism at work | A slow push toward the part that acts |
| A process that spreads or grows | A slow pull, with a drawn end frame, so the whole result is seen |
| One small event that the eye must not lose | Locked |
| A tall or long subject | A tilt or pan along it, with the far end drawn or named |

These are starting points, not rules. Two shots in a row rarely share the same move. A move never replaces the event of the shot, see workflow/board.md.

Every move except a push or a small orbit brings something new into view. The generator invents whatever nobody has drawn. State in move.coverage what proves the new part, and the code refuses a move without it:

| coverage | Allowed for | What must exist |
|---|---|---|
| visible-only | push, orbit up to 20 degrees | Nothing. The move stays inside the start image. |
| background | pan, tilt | move.enters, one Ukrainian line for the author: what the generator will draw beyond the frame edge. Use it only for more of the same surroundings, never for a part of a subject. |
| end-frame | pan, tilt, pull, orbit above 20 degrees | end_image true. The destination is drawn and approved. A pull always needs it. Otherwise plan a push from the wide view and replay it reversed when the action is reversible. |
| multi-view | track, rise, orbit, reverse, also push, pan and tilt | move.around names the subject in uses that the camera travels around, along or over. Its views need change viewpoint and a route of at least three reviewed master views, and the author has marked the subject exact. |

An orbit states move.arc_deg. Up to 20 degrees it needs no extra picture. Above that it needs a drawn end frame or the master views of an exact subject. Above 90 degrees, and for every reverse, draw the end image in any case. The 20 degree limit comes from practitioner reports, not from our own clips, so log the result in attempts.md. In episodes before rules 5 every orbit needs master views. Never drop a subject from uses or call it absent to pass this check. A real building, vehicle or device is a subject, and its unseen side needs a reference from the author.

Read workflow/map.md when assigning groups. Start from cuts. A match uses the same file across adjacent shots. A continuation needs the actual last rendered frame and cannot follow D. Trim an initial transient only if necessary.

## Shot planning

1. Write one line per shot in board.md: opening composition → what starts moving and why → route through the scene → final composition and what the viewer learns → transition out. Name the subject, its screen direction and a recognizable landmark that connects the views. Record what stays fixed in world space.
2. Start the first meaningful action or reveal within the first second unless the story needs a deliberate pause. Make the change easy to see on a phone with sound off. A tiny tilt, ambient movement, a slow zoom on an unchanged diagram or a prescribed camera move without a destination is insufficient.
3. Choose one dominant action that ends in a changed state, the event of the shot. Then choose the base camera move for the scene. A camera move can carry a reveal if it uncovers new information, but it never stands in for the event. Describe its path, framing and destination. Use foreground occlusion, a change of scale or a change of viewpoint when motivated. Alternate movement and brief readable arrivals. Vary shot duration with the action.
4. Default to a single complete starting image for each original clip. Describe the destination in every prompt. Add an end image only when precise final placement is essential and the profile supports it. Keep full reference coverage of the route even with one generated frame.
5. When an end image is required, compare both stills at thumbnail size. The audience should be able to tell what changed or was revealed without reading the prompt. Change subject position, physical state, scale or composition substantially. A different color, crop or expression alone rarely tells the whole story.
6. Trace one plausible path from start to finish. Preserve identity, geometry, lighting and spatial relationships as perspective changes. If the transition would require unrelated objects to morph, an impossible camera path or a sudden reversal, use a motivated cut or split at a meaningful intermediate view. Recheck total edited duration and supported clip lengths after splitting.
7. Read the sequence in order. Carry a direction, object or gaze across each cut where possible. Use an exact copy of a boundary image when appropriate. The code stops three identical combinations of angle, framing and camera movement in a row. Redesign the weakest shot.
