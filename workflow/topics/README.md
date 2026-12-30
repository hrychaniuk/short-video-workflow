# Selecting a topic

Choose by the subject whose accuracy matters. Ignore incidental objects, style examples and words used in another sense. Use the shared workflow for every topic.

- `general` (default) covers every subject without a matching specialist guide. Identify subject-specific facts and failure modes in the fact sheet.
- `architecture` covers building design, architectural models and construction sequences. The [architecture guide](architecture/guide.md) applies the [four offline skills](architecture/vendor/README.md) by stage. A building in the background of a weather story does not trigger this topic.

Select the episode default with `--topic NAME` on creation or set `topic` in state.json when the subject becomes clear. For a mixed story, override `topic` only on the relevant shots in shots.json. Use `general` for an unrelated shot in a specialist episode. Read the matching guide before planning those shots, even when shots.json is still empty. Rerun context after changes. Recheck affected frames and their dependents when the topic changes.

To add a topic, create a directory here with guide.md and a Python module exposing `validate(shot)`, `excerpts(directory, step)` and `check_review(slot, note)`. The second yields required reading and may return an empty tuple. The third validates the evidence recorded for each frame. Register the module in MODULES, document its scope above and test both selected and unrelated shots. Keep shared rules in the common workflow and visual treatments in styles/.
