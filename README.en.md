# From an idea to a finished MP4

**The output is a finished MP4.** Review the whole edit with motion, captions and available sound before ordering external clips. Remotion assembles both the preview and the full-resolution export locally.

[Українська версія](README.md) · [Technical setup](docs/technical.md)

## Start in chat

Open this repository root in Codex or Claude Code. Describe an idea, attach a reference or ask to start a short. If the topic is missing, the agent asks one short question. It checks facts, proposes a story and shows a timed board. The agent handles commands.

To resume, open the same local checkout and name the episode. The agent checks repository freshness and reads the next action from files and decisions. Each episode keeps its own configuration, theme and caption font.

| Mode | Your decisions |
|---|---|
| Assisted, default | Story, board, draft and final |
| Guided | Every acceptance, including inspected images and clips |
| Autonomous | Only actual blockers and actions requiring explicit permission |

Pointing out a defect requests a focused repair within the configured budget. The agent keeps accepted elements intact. At the limit it continues independent work and returns with a specific alternative. Inspection-only requests never initiate drawing.

## How shots become a video

- **Still** uses a single approved frame with gentle camera motion. Complex or recurring subjects require verified views of all visible parts.
- **Graphic** uses data, overlays, an episode scene or movable transparent layers. It can work without generated frames.
- **Clip** needs realistic environmental change or a new view. A marked preview stands in until draft approval. Reuse an existing clip with another segment or speed when appropriate.

```mermaid
flowchart TD
    I[Brief] --> F[Verify facts and choose a story]
    F --> S{Story accepted?}
    S -- Revise --> F
    S -- Yes --> B[Time each idea and plan shots]
    B --> T{Can Remotion handle it?}
    T -- Still motion --> A[Still and motion]
    T -- Data or layers --> G[Graphic and props]
    T -- Realistic change --> C[Clip with a reason and keyframes]
    A --> P{Board accepted?}
    G --> P
    C --> P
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
    D --> V{Timing and story accepted?}
    V -- Revise --> B
    V -- Yes --> K{Missing original clips?}
    K -- Yes --> Z[Manual generator package]
    Z --> O[Check metadata and inspect six frames]
    O -- Reject --> K
    O -- Accept --> K
    K -- No --> H[Remotion final with verified assets]
    H --> U{Final accepted?}
    U -- Revise --> B
    U -- Yes --> E[Deliver versioned MP4]
```

## Requirements and handoff

Use local file access, Python and Node.js with the [project dependencies](docs/technical.md). Fact checks require search. Generated stills require an available image tool. For external clips the agent prepares a ZIP of approved frames and English prompts. Return the results from Flow or another generator to the local episode. There is no automatic clip ordering.

The agent reports measured usage after each generation and discloses missing readings. Account-wide changes can include other work. Keep local backups. Versioned exports live in `episodes/ID/exports/`. Earlier episode schemas remain untouched.
