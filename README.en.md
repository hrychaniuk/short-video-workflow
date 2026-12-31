# From an idea to frames for a short video

[Українська версія](README.md)

Open this folder as a project in Codex or Claude Code and type **“I want to make a short video.”** Start with a word, a photo or a complete story. The chat will guide you through the next decision. It speaks Ukrainian by default.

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
| “Take me through it” (Guided, default) | Facts, concept, board and individual frames. |
| “Agree on the story and board, then take over” (Assisted) | Concept and board. |
| “Do the whole thing without my input” (Autonomous) | Only when a specific path genuinely needs your intervention. |

Delegating a single choice covers that decision only. “Prepare everything up to drawing” still stops before generation.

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
    F -->|Yes| G["Accept board according to mode"]
    G --> H["Read current limits"]
    H --> I["Generate one frame or edit"]
    I --> J["Report usage for this attempt"]
    J --> K{"Visual review and frame decision"}
    K -->|Correct| H
    K -->|Blocked| L["Save issue and work on independent shots"]
    L -->|Resolved| H
    K -->|Accepted| M{"More frames?"}
    M -->|Yes| H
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

## Example conversation, translated

> **You** · I want to make a video, but I have no topic yet.
>
> **Chat** · What should we show? Name a topic, send a photo or ask me to suggest ideas.
>
> **You** · Something about light.
>
> **Chat** · 1. How can a tiny figure cast a giant shadow? 2. Why does a spoon look bent in water? 3. Why does a football player have a second shadow? I’d choose the first because the scale difference is clear without sound. Which do you prefer?
>
> **You** · The first. Use a paper rabbit. You choose the story.
>
> **Chat** · With a small fixed light source and a fixed wall, the shadow grows as the rabbit moves closer to the light. The rabbit stays the same size. [How shadows form](https://www.scienceworld.ca/resource/light-and-shadows/) · [What determines shadow size](https://www.pa.uky.edu/sciworks/courses/light/sh3.htm). Shall we present this as a trick with a reveal?
>
> **You** · Yes, and keep hands out of frame.
>
> **Chat** · Four 6-second shots. Vertical, ink on cream paper. The rabbit stands on a sliding base.

| Shot | What the viewer sees | Caption in translation |
|---|---|---|
| 1 | A giant shadow of two ears. The camera reveals a tiny figure. | Where did that giant come from? |
| 2 | Side view of the stationary lamp and wall. The base slides toward the wall. The shadow shrinks. | Same rabbit. Smaller shadow. |
| 3 | Same angle. The rabbit approaches the lamp and the shadow grows. | Closer to the light, bigger shadow. |
| 4 | Back to the opening view. The rabbit slides out of the beam. | Distance was the trick. |

> **Chat** · First frame. Two long ears cast a huge shadow on the wall. A small paper rabbit sits near the lower edge of the action area. No hands or text. Shall I draw it?
>
> **You** · Yes.
>
> *The chat displays and checks the actual image here.*
>
> **You** · Shorten the ears. Keep everything else.
>
> **Chat** · I’ll shorten both ears and adjust the shadow to match. The lighting, angle and base size will stay the same. Does that work?

This example illustrates the conversation and storyboard. If the generator gets the relationship between distance and shadow size wrong, cut between two approved positions.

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

[Creator comparison in Ukrainian](docs/chat-review.md) · [Change log](CHANGELOG.md)
