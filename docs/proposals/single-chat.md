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

The author writes in one chat only. That chat runs the episode, shows results and asks for decisions. Each image is drawn by a separate short Codex run: one task, a low-cost model, no history and no project rules.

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
| Sketches, masters, frames | Codex run on a low-cost model | The prompt and references are ready |
| Searching files, comparing lists | Low-cost agent of the lead chat | Simple work with a clear result |
| File size, risks, directions, approvals, limit | Code | Uses no model limit |
| Frame check | Lead chat, only when the author asks | The author judges images |
| Clips | Flow, by hand | Unchanged |

The lead chat does small tasks of a few commands itself. A separate agent also has to read its task and files, so it costs more on small work.

## How one frame is drawn

1. `next` returns `generate_image`. `prepare` gives the references, the sketch panel and the required guide sentence.
2. The lead chat writes the request and saves it in `prompts/SLOT-vNN.json`.
3. The code checks that the references contain no earlier version of this frame and no frame of another shot, and that more than 20% of the limit is left.
4. The code creates an empty temporary folder and copies only the needed references into it. It holds no rules, history or other episode files.
5. Codex receives the prompt, the references and one task: draw one image exactly as requested.
6. The code takes exactly one new file, checks its format and size, and saves it as a new version. It never overwrites a file.
7. Usage goes into `usage.json`, including after a failed attempt.
8. The lead chat shows the reference, the sketch, the new frame and the element table, then waits for the decision.

After a no the same steps run again with the last clean prompt and the one change the author named. The old image is never attached.

## How it could look in code

One new command, for example `short.py draw ID SLOT`, covers steps 3 to 7. The launch follows the one already in [evals/run.py](../../evals/run.py):

```text
codex exec --ephemeral --json --skip-git-repo-check
  --no-read-memories --no-subagents --web-search disabled
  --sandbox workspace-write --model MODEL --effort low
  --image anchor.png --image masters.png --image panel.png
```

The model and effort belong in the configuration, not in code. The model is chosen after the trial.

## Already checked

- Codex ships inside the ChatGPT app and is signed in through ChatGPT. There is no `codex` command in `PATH`, so its path has to be configured.
- The `image_generation` feature is on and marked stable.
- `codex exec` accepts images, a model and an effort level, and can run without history.
- The [Codex documentation](https://developers.openai.com/codex/subagents) allows a model per agent. Some users [report](https://community.openai.com/t/issue-where-chatgpt-codex-sub-agents-inherit-the-parent-model-instead-of-using-the-model-specified-in-the-agent-configuration/1386539) that agents still inherit the model of the main chat. A separate run with `--model` does not depend on that.

## Still unknown

- Whether `codex exec` draws without a person present, and where it saves the file.
- Whether it follows three references as well as a regular chat does.
- Whether the cost of the image itself depends on the chosen chat model.
- How to read the limit percentage without an open chat. `--json` reports tokens, not the percentage.
- Whether a low-cost model rewrites the prompt before drawing.

## Risks

| Risk | Response |
|---|---|
| The image is worse | Compare with a frame from a regular chat and keep the better way |
| A paid API is used instead of the subscription limit | Remove `OPENAI_API_KEY` from the run and stop if the sign-in is not through ChatGPT |
| The limit burns unattended | One run at a time, the 20% reserve, no automatic retries |
| Two chats write to one episode | Drawing locks the episode and a second run gets a clear refusal |
| An app update changes the path or options | Check before each run and fall back to a regular chat |
| The lead chat uses more | Start each large stage in a new chat, since the episode state lives in files |

## What stays the same

- The author accepts every image. Work stops after it is shown.
- Paid services, clips and credits need separate permission.
- Facts, story, board and prompts are checked as they are now.
- A regular Codex chat remains the fallback.

## Trial

1. **One image.** Draw one frame from a ready prompt through `codex exec`. Record the limit before and after, the time and the tokens.
2. **Comparison.** Put it beside the sketch and a frame made in a regular chat.
3. **Decision.** Build the command if the image is no worse, the file is saved without manual steps, and the frame including startup costs clearly less than in a regular chat.
4. **One episode.** Finish a whole episode this way before changing the default.

The first step spends the limit, so it needs the author's separate yes.

## Open decisions for the author

- Whether to try one frame, and which one.
- Which chat leads, Claude or Codex. If Codex leads, the design is the same but planning and drawing share one limit.
- Whether to add low-cost agents for small work at once or start with drawing only.
