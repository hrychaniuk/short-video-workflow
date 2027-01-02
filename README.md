# From an idea to a finished MP4

**The output is a finished MP4.** Review the whole edit with motion, captions and available sound before ordering external clips. Remotion assembles both the preview and the full-resolution export locally.

[Technical setup](docs/technical.md)

## Start in chat

Open this repository root in Codex or Claude Code. Describe an idea, attach a reference or ask to start a short. If the topic is missing, the agent asks one short question. It checks facts, proposes a story and shows a timed board. The agent handles commands.

To resume, open the same local checkout and name the episode. The agent checks repository freshness and reads the next action from files and decisions. Each episode keeps its own configuration, theme and caption font.

| Mode | Your decisions |
|---|---|
| Guided, default | Every acceptance, including each image and clip |
| Assisted | Story, board, every image, draft and final |
| Autonomous | Every image, actual blockers and actions requiring explicit permission |

You judge every image. The agent shows it and waits, without spending usage on its own inspection. Ask for a check when you want one. A rejected image is drawn again from the original references, never over the old picture. Your remark goes into the plan first, so it survives every later redraw. Elsewhere, pointing out a defect requests a focused repair within the configured budget, and accepted elements stay intact. At the limit it continues independent work and returns with a specific alternative. Inspection-only requests never initiate drawing.

## How shots become a video

Your reference images set the look of the whole video. The references lead and the brief only adds to them. The agent reads all of them once at the start, says what each one is (a photo, a drawing, a painting) and what the look takes from it, and shows you that summary for a yes before anything is drawn. It never attaches them again after the storyboard sketch. Before board approval it draws a sheet of rough sketches covering every shot. Every shot also gets a short table of its elements with direction, risk and safeguard. The code sets the risk from the type of movement. Any plan change needs a new approval. The approved sketch stays while the plan shows the same shots, so a correction to one frame never redraws it. Each approved panel then guides the scale, light and energy of its clean frame without being copied. Each new image is shown beside its panel with the element table of its shot and the files that were attached. As soon as an image exists the code measures where it is calm, and the captions later sit there instead of on the subject.

Every clip needs an event, something that ends the shot in another state than it began. Flowing water or rising steam alone does not pass. The storyboard marks how much happens in each shot, 🟢 a lot, 🟡 moderate or 🔴 little, names the event and the base camera move with its reason, and counts the start and end frames to draw.

With the sketch the agent shows what each shot depicts, its angle, where moving items end, anything that was simplified and why, who makes it, and total shots and screen seconds per tool. With zero Flow clips, the warning comes first.

| What the viewer sees | Who makes it |
|---|---|
| Physical movement in a setting, including mechanisms | Flow |
| A stationary subject seen from changing viewpoints | Flow |
| Gentle camera movement over a still picture | Remotion |
| Exact quantities, comparisons or internal structure | Remotion with a coded diagram or still illustration |
| Captions, overlays, audio, editing and export | Remotion |

Objects you mark exact at the storyboard keep a reference library of views and parts. The others are drawn from the plan and the sketch. Flow usually needs one complete starting image in context. Add an end image for a precise final position or a wide camera move. A small orbit of up to 20 degrees needs nothing extra. Any other camera move that brings something new into view needs proof: reference views of the subject, a drawn end image, or a line that tells you what Flow will invent beyond the frame edge. Each clip prompt lists the action in timed steps, what must stay the same and the final hold. Physical motion of photographic parts belongs in Flow.

The mandatory draft marks placeholders for pending clips. The agent checks both the draft and the final before approval, repairs technical defects and reviews each changed export.

```mermaid
flowchart TD
    I[Brief] --> F[Verify facts and choose a story]
    F --> S{Story accepted?}
    S -- Revise --> F
    S -- Yes --> B[Time each idea and plan shots]
    B --> T{What does the viewer see?}
    T -- Physical action or viewpoint change --> C[Flow clip with a full start image]
    T -- Gentle motion over a still --> A[Remotion still]
    T -- Numbers or structure --> G[Remotion diagram]
    A --> SK[Sketch every shot on one sheet]
    G --> SK
    C --> SK
    SK --> P{Sketch and board accepted?}
    P -- Revise affected shots --> B
    P -- Yes --> M[Check needed views and transparent layers]
    M --> Q{Generated frames needed?}
    Q -- Yes --> X[Prepare references and generate one version]
    X --> R{Inspection passed?}
    R -- Repair within budget --> X
    R -- Limit reached --> L[Continue independent shots then resolve blocker]
    L --> B
    R -- Yes --> Y[Accept frame]
    Y --> Q
    Q -- No --> W[Resolve episode scenes and audio]
    W --> D[Remotion draft with marked placeholders]
    D --> DI{Draft inspection passed?}
    DI -- Blocked --> DF[Agent fixes draft inputs]
    DF --> D
    DI -- Yes --> V{Timing and story accepted?}
    V -- Revise --> B
    V -- Yes --> K{Missing original clips?}
    K -- Yes --> Z[Manual generator package]
    Z --> O[Check metadata and inspect six frames]
    O -- Reject --> K
    O -- Accept --> K
    K -- No --> H[Remotion final with verified assets]
    H --> FI{Final inspection passed?}
    FI -- Blocked --> FF[Agent fixes final inputs]
    FF --> H
    FI -- Yes --> U{Final accepted?}
    U -- Revise --> B
    U -- Yes --> E[Deliver versioned MP4]
```

## Requirements and handoff

Use local file access, Python and Node.js with the [project dependencies](docs/technical.md). Fact checks require search. Generated stills require an available image tool. For external clips the agent prepares a ZIP of approved frames and English prompts. Return the results from Flow or another generator to the local episode. There is no automatic clip ordering.

The agent reports measured usage after each generation and discloses missing readings. Account-wide changes can include other work. At 20% left of the daily or 5-hour limit the chat saves its work and asks whether to wait for the reset or to continue. Say "continue" and it works on until that limit resets. A long chat uses the limit faster, so start each new stage in a new chat and write "Continue ID". Keep local backups. Versioned exports live in `episodes/ID/exports/`. Earlier episode schemas remain untouched.
