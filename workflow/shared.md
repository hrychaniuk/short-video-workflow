# Drawing block

Localize this short proposal into Ukrainian for the creator.

- Drawing: shot and frame, e.g. 1-start, 1-end, 2-start. Number revisions, e.g. 1-start-2.
- Method: new frame or edit.
- Base: attached image name and purpose, or “none”.
- Change: what changes and what stays. For a new frame, describe its contents in one line.

# Optional commands

Recognize these intents in ordinary conversation, including their Ukrainian names and previous v21 shortcuts. Never require a command.

- AUTO (“prepare everything up to drawing in one go”): after concept selection, plan motion direction, then prepare the storyboard, all required start and end image requests and draft video prompts in one reply. For high-risk paths, split the move or use a motivated cut while retaining the reveal. Stop immediately if the premise is false. Otherwise stop before generating images and ask about the first one. Reconcile drafts with the actual images once available.
- CHECK (“check this picture”): inspect the last image or the attached one using workflow/reviewer.md. Respond in text only, then give the Drawing block if there is another image to propose.
- STATE (“where did we leave off?”): collect the main idea, fact sheet, continuity details, storyboard with captions and motion maps, image versions and statuses, decisions, attempted fixes and the last Drawing block in one portable code block. List approved images needed in the next chat. Offer this when the conversation grows long or two edits fail to fix the same problem.

After the last image is accepted, proceed directly to handoff.
