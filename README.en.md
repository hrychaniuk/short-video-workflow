# From an idea to frames for a short video

[Українська версія](README.md)

Open this folder as a project in Codex or Claude Code and type **“I want to make a short video.”** Start with a word, a photo or a complete story. The chat will guide you through the next decision. It speaks Ukrainian by default.

When starting or resuming work, the agent checks GitHub. If the clean local main branch is behind, it fast-forwards and rereads the rules. Open the cloned repository root containing AGENTS.md. A ZIP works offline without automatic updates.

You receive approved vertical images, one English motion prompt per shot, timing and Ukrainian captions for editing. Take the bundle to Google Flow or another image-to-video service.

> The chat needs image generation and file access to deliver actual frames. Fact-checking requires web search. If something is unavailable, the chat will explain what is ready and what is missing.

## Ways to start

| What you say | What the chat does |
|---|---|
| “I want to make a video.” | Asks one question about the topic. |
| “No idea yet. Suggest something.” | Offers three ideas that work without sound. |
| “Something about light, in gouache.” | Remembers the style and suggests different stories about light. |
| “How can a small figure cast a huge shadow?” | Checks the explanation and proposes a visual demonstration. |
| “Here’s a photo. Keep this exact lamp.” | Treats the lamp as a subject reference. You can choose the illustration style separately. |
| “I already have a story and an ending…” | Checks the facts and skips concept selection. |
| “Let’s continue yesterday’s video.” | Restores the last decision or offers a choice of unfinished topics. |

Reply with a number, a sentence or “you decide.” The defaults are **about 24 seconds, 9:16 and ink on cream paper**. A single standalone clip defaults to 8 seconds.

## Choose how much to direct

| Say | When the chat pauses |
|---|---|
| “Take me through it” (Guided, default) | Facts, concept, board and acceptance of technically reviewed frames. |
| “Agree on the story and board, then take over” (Assisted) | Concept and board. |
| “Do the whole thing without my input” (Autonomous) | Only when a specific path genuinely needs your intervention. |

Delegating a single choice covers that decision only. “Prepare everything up to drawing” still stops before generation.

**“This part is wrong”** requests a corrected version immediately, including on reference sheets. The chat preserves other details and makes up to two automatic corrections per original attempt. After two failures it proposes a different approach.

**“Is this part wrong?”** requests inspection only.

## How the conversation works

Before drawing, the chat tests whether the opening works, the story reads silently and motion has a destination. A mood piece can end with a change of feeling. An independent reviewer inspects the images when the host permits it. Otherwise the chat explicitly labels a self-review.

```mermaid
flowchart TD
    A["Brief, mode, target length and style"] --> B{"Enough information?"}
    B -->|No| C["One question or a delegated choice"]
    C --> A
    B -->|Yes| D["Check facts and select a story"]
    D --> E["Plan references, timing and motion"]
    E --> F{"Creative review passes?"}
    F -->|Revise| E
    F -->|Yes| R["Classify all subjects and trace visible surfaces"]
    R --> S{"All required views reviewed?"}
    S -->|Missing| T["Reuse or prepare only missing masters"]
    T --> S
    S -->|Ready| G["Lock board and masters according to mode"]
    G --> U["Prepare exact references and checks for this frame"]
    U --> H["Read current limits"]
    H --> I["Generate one frame or edit"]
    I --> J["Report usage for this attempt"]
    J --> K{"Visual review and frame decision"}
    K -->|Correct| U
    K -->|Blocked| L["Save issue and work on independent shots"]
    L -->|Resolved| H
    K -->|Accepted| M{"More frames?"}
    M -->|Yes| U
    M -->|No| N["Check motion prompts and sequence"]
    N --> O{"Files and decisions valid?"}
    O -->|Revise| E
    O -->|Yes| P["Frame bundle and usage summary"]
    P --> Q["Animate in Flow or another generator"]
```

## Usage after each generation

After each attempt, including revisions, the chat compares available account readings. The numbers below illustrate the format.

> Frame 2 · attempt 1. Five-hour usage went from 18% to 20% (+2 pp), 80% left. Weekly 67% left, no visible change. Exact tokens unavailable.

Concurrent activity, rounding and delays affect account-wide changes. A reset invalidates the difference. Daily usage requires an actual 24-hour window. Tokens require a direct count for that generation. Missing telemetry never blocks work. History stays local.

**Continuations.** A shot that continues an unfinished movement needs the actual last frame of the previous clip. The chat delivers the available shots and identifies the missing frame. Independent cuts can all be prepared before the first Flow generation.

## Before the first scene

For each complex or recurring subject, the chat identifies its defining features, connections and proportions. It tracks the surfaces revealed by moving the object, moving the camera or cutting to another view. This applies even to one shot.

> 🎯 The turn reveals the reverse side.<br>
> ⚠️ The supplied photo only shows the front.<br>
> 👉 Limit the turn or add a rear view?

One inspected sheet may cover multiple angles. A surface that will remain hidden needs no separate image.

## Direct the work in plain language

- “Gouache this time” changes the new episode’s style independently of the subject reference.
- “Prepare everything up to drawing in one go” produces a storyboard and draft prompts after story selection, then pauses before the first image.
- “Check this picture” requests an inspection without regenerating.
- “Keep it” accepts the image. After the final approval, the chat prepares the bundle.
- “The shadow doesn’t move in the clip” starts a diagnosis with one proposed change at a time.

## Take the bundle to your generator

Open **START.md** in the archive. For each shot, choose the start frame, add the end frame if specified and supported, then paste the motion prompt. Trim and add captions in your editor.

| File | Purpose |
|---|---|
| `s01-start.png` | First frame of shot one |
| `s01-end.png` | Exact end pose, only if needed |
| `s01-motion.txt` | English motion prompt |

Image extensions follow the original files. Name a different generator before the storyboard stage if you want the chat to check its supported durations and end frames.

### Captions

Each style sets the caption typeface and colours for the episode. The archive includes the font, licence and editing preset under `typography/` when the episode has captions. Apply them in your editor. Frames for Flow remain free of text.

[Creator comparison in Ukrainian](docs/chat-review.md) · [Change log](CHANGELOG.md)
