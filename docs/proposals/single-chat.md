# Proposal: one chat leads, the rest execute

Status: draft of 1 January 2027. Not approved and not built. The current rules are in [AGENTS.md](../../AGENTS.md) and this file does not change them.

## Why

The author now works in two chats. One plans and reviews, the other draws. The author carries decisions between them by hand. The drawing chat reads the rules, notes and history again each time, even though the prompt is already written.

In one episode the five-hour Codex limit moved roughly like this:

| Spent on | Share of the limit |
|---|---|
| Starting the chat: rules, notes, history | 25% |
| Checking one frame, rejecting it, writing a new prompt | 25% |
| Checking the masters sheet and editing the plan | 13% |
| Four images | 8% |

These are differences between readings before and after each step. The counter may lag, so the numbers are approximate. Automatic image checks have been removed since then.

## Idea

The author writes in one chat only. That chat runs the episode, shows results and asks for decisions. Each image is drawn by a separate short Codex run: one task, a capable model, no history and no project rules. The saving comes from the short context, not from a weak model.

```mermaid
flowchart TD
    A[Author] <--> B[Lead chat]
    B --> C[Code: next action, checks, limit]
    B --> D[Codex run: one image]
    D --> E[New frame version]
    E --> C
    B -. when needed .-> F[Low-cost agent: search, comparison]
    B -. when the author asks .-> G[Frame check]
```

## Who does what

| Work | Done by | Why |
|---|---|---|
| Conversation, facts, story, plans, prompts | Lead chat on a strong model | Mistakes cost the most here |
| Sketches, masters, frames | Codex run on a capable model, see below | It passes the prompt and references to the image tool |
| Searching files, comparing lists | Low-cost agent of the lead chat | Simple work with a clear result |
| File size, risks, directions, approvals, limit | Code | Uses no model limit |
| Frame check | Lead chat, only when the author asks | The author judges images |
| Clips | Flow, by hand | Unchanged |

The lead chat does small tasks of a few commands itself. A separate agent also has to read its task and files, so it costs more on small work.

## Which model draws

Two models take part in every image. The image model draws the pixels. The chat model reads the references, calls the image tool and writes the prompt it receives.

- [OpenAI states](https://developers.openai.com/api/docs/guides/tools-image-generation) for its API that the chat model automatically revises the prompt. Codex may do the same. This would explain why a weak chat model gives worse images, and why extra light and color words can appear.
- The [Codex price table](https://developers.openai.com/codex/pricing) lists GPT-Image-2 apart from the chat models, so a stronger chat model should not change which model draws.
- An image uses [3 to 5 times](https://developers.openai.com/codex/pricing) the limit of a similar turn without one. One failed image costs more than a cheaper chat model is likely to save.
- [OpenAI recommends](https://developers.openai.com/codex/models) Terra for visual work, Sol for everyday work and Luna for clear, repeatable tasks. The author tried Luna for images and the results were poor.

So drawing starts with Terra and is compared with Sol. Luna does not draw. It may search files, compare lists and report status. Story, board and prompts stay on a strong model, because they decide what every image and clip will show.

The run asks for the prompt to be used word for word. If the tool returns the revised prompt, it is saved beside the request so that added words are visible.

## Choosing options

The lead chat asks with a question card instead of free text. Each question has two to four options. The recommended one comes first and is labeled, and the author can always type another answer.

| Question | Options, recommended first |
|---|---|
| Which model draws this stage? | Terra, Sol, both for comparison (two generations) |
| How many frames at a time? | One, or three in parallel once the look is accepted |

- Ask once per stage, before the first generation, never before every frame. Ask again only when the author wants to change or compare something.
- Save the answer in the episode, so a new chat does not repeat the question. An episode without an answer uses the recommended options, which still need the author's yes before the first generation.
- State the number of generations in any option that costs more than one.
- Record the model, effort, time and usage of every version, and show them beside the frame. After a few frames the author can compare models on real results.
- When both models draw, show the two versions side by side under neutral labels and name the models after the choice.
- A question card never replaces the author's yes or no on an image.

Claude Code has such cards now. Codex has a similar tool, but in its regular mode it depends on `default_mode_request_user_input`, which is off and marked as under development in the installed version. If Codex leads, the same questions are asked as short numbered text.

## Drawing in parallel

Once every prompt is approved, frames do not depend on each other and can be drawn at the same time. This saves waiting, not the limit. A shared mistake in style would also repeat in every frame.

1. Draw one or two frames and wait for the author's yes on the look.
2. Draw the remaining frames together, at most three at a time, if the reserve allows it.
3. Show them on one sheet. The author accepts or rejects each one separately.

The story, board and prompts depend on each other, so they stay in one chat.

## How one frame is drawn

1. `next` returns `generate_image`. `prepare` gives the references, the sketch panel and the required guide sentence.
2. The lead chat writes the request and saves it in `prompts/SLOT-vNN.json`.
3. The code checks that the references contain no earlier version of this frame and no frame of another shot, and that more than 20% of the limit is left.
4. The code creates an empty temporary folder and copies only the needed references into it. It holds no rules, history or other episode files.
5. Codex receives the prompt, the references and one task: draw one image with this prompt word for word.
6. The code takes exactly one new file, checks its format and size, and saves it as a new version. It never overwrites a file.
7. Usage goes into `usage.json`, including after a failed attempt.
8. The lead chat shows the reference, the sketch, the new frame and the element table, then waits for the decision.

After a no the same steps run again with the last clean prompt and the one change the author named. The old image is never attached.

## How it could look in code

One new command, for example `short.py draw ID SLOT`, covers steps 3 to 7. The launch follows the one already in [evals/run.py](../../evals/run.py):

```text
codex exec --ephemeral --json --skip-git-repo-check
  --no-read-memories --no-subagents --web-search disabled
  --sandbox workspace-write --model MODEL --effort EFFORT
  --image anchor.png --image masters.png --image panel.png
```

The model and effort come from the author's saved choice, with defaults in the configuration, not in code. The trial compares Terra and Sol.

## Already checked

- Codex ships inside the ChatGPT app and is signed in through ChatGPT. There is no `codex` command in `PATH`, so its path has to be configured.
- The `image_generation` feature is on and marked stable.
- `codex exec` accepts images, a model and an effort level, and can run without history.
- The [Codex documentation](https://developers.openai.com/codex/subagents) allows a model per agent. Some users [report](https://community.openai.com/t/issue-where-chatgpt-codex-sub-agents-inherit-the-parent-model-instead-of-using-the-model-specified-in-the-agent-configuration/1386539) that agents still inherit the model of the main chat. A separate run with `--model` does not depend on that.

## Still unknown

- Whether `codex exec` draws without a person present, and where it saves the file.
- Whether it follows three references as well as a regular chat does.
- How much Terra and Sol differ in image quality and cost.
- How to read the limit percentage without an open chat. `--json` reports tokens, not the percentage.
- Whether Codex rewrites the prompt before drawing and shows the revised text.

## Risks

| Risk | Response |
|---|---|
| The image is worse | Compare with a frame from a regular chat and keep the better way |
| A paid API is used instead of the subscription limit | Remove `OPENAI_API_KEY` from the run and stop if the sign-in is not through ChatGPT |
| The limit burns unattended | One run at a time until the look is accepted, then at most three, the 20% reserve, no automatic retries |
| Two chats write to one episode | Each slot is locked while it is drawn and a second run gets a clear refusal |
| An app update changes the path or options | Check before each run and fall back to a regular chat |
| The lead chat uses more | Start each large stage in a new chat, since the episode state lives in files |

## What stays the same

- The author accepts every image. Work stops after it is shown.
- Paid services, clips and credits need separate permission.
- Facts, story, board and prompts are checked as they are now.
- A regular Codex chat remains the fallback.

## Trial

1. **One frame, two models.** Draw the same frame from one ready prompt through `codex exec` with Terra and with Sol. Record the limit before and after, the time and the tokens.
2. **Comparison.** Put both beside the sketch and a frame made in a regular chat. One pair shows a direction, not proof.
3. **Decision.** Build the command if the image is no worse, the file is saved without manual steps, and the frame including startup costs clearly less than in a regular chat.
4. **One episode.** Finish a whole episode this way before changing the default.

The first step spends the limit, so it needs the author's separate yes.

## Open decisions for the author

- Whether to spend two images on the trial, and on which frame.
- Which chat leads, Claude or Codex. If Codex leads, the design is the same but planning and drawing share one limit.
- Whether to add low-cost agents for small work at once or start with drawing only.
