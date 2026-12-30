# Architecture

Apply only to architectural shots. Keep the shared fact, camera, inspection and handoff checks.

## Required reading by stage

Read and apply the excerpts printed by `short.py context ID` before acting. If an excerpt is missing, damaged or truncated, stop the affected step and restore or read the verified local copy. The [source list](vendor/README.md) links each file to its exact upstream commit, author and license. Use these as professional checklists. They do not certify construction safety or authorize tools, software installation or a new provider.

- [Gridline Drawing QA](vendor/Gridline/skills/drawing-qa/SKILL.md) — facts, board and fixes. Match plan, elevation and section revisions, scale and landmarks. Log blockers with their sheet or image, location, impact and correction in notes.md. If there are no drawings, mark unsupported features UNKNOWN.
- [Gridline Visualization & Rendering](vendor/Gridline/skills/visualization-rendering/SKILL.md) — every stage. Record verified views, unknowns and illustrative assumptions in facts.md. In board.md list the camera path, visible landmarks, material finish and light direction. Check silhouettes and openings before detailing.
- [Architect Render Prompt](vendor/architect/skills/render-prompt/SKILL.md) — board, images and fixes. Specify material, lighting, camera and scale within the selected style. Use a matched geometry reference for each viewpoint. A seed or style image cannot establish hidden geometry.
- [Constructelligence Render Critique](vendor/construction-agent-skills/skills/render-critique-before-client/SKILL.md) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)) — images, video and fixes. Inspect actual pixels, rank issues by impact, state a correction and identify details to preserve. Never conceal a known defect behind blur, atmosphere or a crop.

## Before planning views

Separate subject references from style examples. Record visible elevations, relative dimensions, roof directions, openings and unknown surfaces in the continuity notes. Do not infer hidden elevations from an attractive render. For an unsupported orbit, alert the creator and offer a fixed facade view plus close-ups. For construction, separate visible facts from the assumed structural system and check the order of operations.

## Construction footprint

Before any overhead site view, gravel, formwork, reinforcement, pour, waterproofing or first course that reveals the outline, set "stage" to "foundation" in that shot. Require a dimensioned or otherwise verified plan or verified model. A perspective facade, even an approved one, cannot establish hidden corners. Record footprint.source ("plan" or "verified-model"), footprint.reference (actual file or drawing ID) and footprint.comparison (specific matches). Use one reference across all stages.

Trace each supported wall down to the base. Compare corner order, wing lengths, widths and offsets, connector position, recesses and any specified slab extensions in the same projection. Distinguish terrace from load-bearing footprint. Reject an invented centered T for offset wings. Repeat against each generated image. If unknown or inconsistent, alert and invalidate all dependent views back to the first mismatch. Offer macro shots of one verified edge without showing the full outline. Never label a wide shot as a detail to bypass this check.

## After every generation

Compare the actual image with the master, plan if applicable and preceding valid stage. Count openings per elevation and skylights per slope. Compare rooflines, wing proportions, joints and offsets using shared landmarks. Check that insulation and cladding preserve the structure. Verify the location of forms, reinforcement and the receiving surface for a pour. Reject a foundation pour inside already erected walls, a changed wing width during insulation or extra roof windows. Review the same constraints across the ordered sequence before delivery.

## Review record

For each architectural slot in review.json, replace the shared example's string with an object. Keep the shared continuity field. Example for a limited view with a supported composition:

```json
{
  "frames": {
    "s01-start": {
      "reference": "East elevation E-02 revision B and master-v03.png",
      "geometry": "Both eaves align with E-02. The near slope has two skylights above four glazing panels.",
      "critique": "Vertical mullions stay straight. Shadows fall left consistently. Preserve the recessed entrance.",
      "verdict": "pass"
    }
  },
  "continuity": "The front view stays fixed. The undocumented rear remains outside the shot."
}
```

Use actual reference names and observed details. Record a failed or uncertain result with verdict `blocked`. Immediately alert the creator, log the problem and recheck affected shots before changing that verdict. Only `pass` permits handoff. The CLI checks the record. Visual judgment remains the agent's responsibility.
