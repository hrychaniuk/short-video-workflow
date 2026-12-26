# Technical reference

Python 3.10+ with the standard library. Run commands at the repository root. The chat follows AGENTS.md. Start a fresh session after changing project instructions if your agent caches them.

## Commands

```sh
python3 short.py styles
python3 short.py new rain-window "Why does a window fog up indoors? 24 seconds" --style ink
python3 short.py context rain-window
```

Skip new if the agent has already created the episode. After the storyboard is populated, run the following as needed.

```sh
python3 short.py check rain-window
python3 short.py build rain-window s01 --draft
python3 short.py build rain-window s01
python3 short.py pack rain-window
```

For a dry run, put the [example shot](shot.json) inside the empty JSON array in shots.json. The example tests formatting and has no verified story or approved image.

- **context** prints shared instructions, the active stage and its inputs. The creator's original language is preserved in the brief.
- **check** validates timing, trims, shot IDs, caption length, motion groups and continuation constraints. It does not inspect pixels.
- **build** prints a suggested start image request and motion prompt. It requires approval records, a completed inspection and no outstanding review for the shot. The agent verifies visible details. End frames are separate edits of approved start frames.
- **--draft** previews prompts before approval and labels them as drafts. It writes no files.
- **pack** creates a versioned ZIP in exports/. Each shot needs a video_prompt path such as prompts/s01-video-v01.txt. All approved images must be local files under media/. The packer checks approval state, the presence of prompts and the file signatures of PNG, JPEG and WebP images. The agent must open each file to review its contents and geometry.

## Styles

The ink profile preserves the original v21 technique. The gouache profile is an alternative for testing. Copy [styles/ink.json](../styles/ink.json) to styles/NAME.json. Change id, image, day, night and video. Optionally set anchor to a versioned reference path relative to the repository root. The agent attaches actual images.

By default, both prompts use the same profile. Override the video introduction with `--video-style NAME` as needed. Mixing techniques can cause visual drift. Choose motion recipes independently.

Each new episode snapshots its settings in style.json. Library updates affect subsequent episodes only. To change an existing episode, agree on new settings and flag dependent shots for review.

## Files

```text
AGENTS.md                       Conversation and approval rules
CLAUDE.md                       Imports the same rules
.claude/skills/short/           Optional Claude Code command
workflow/                       Six stages, shared commands and motion map
styles/                         Still image treatment, light and video introduction
library/characters/             Character traits and reference views
library/objects/                Prop structure and part counts
library/motion/                 Motion recipes and validation status
docs/                           Original prompt, research, example and reference
episodes/ID/                    Created on demand
  idea.md, facts.md             Original brief and fact sheet
  concepts.md, board.md         Story selection and continuity
  shots.json                    Shot data, captions and motion
  state.json, style.json        Resume state and style snapshot
  notes.md, attempts.md         Decisions, drawing proposal and attempts
  prompts/                      Versioned requests and reference lists
  media/                        Local source assets, excluded from Git
  exports/                      Local bundles, excluded from Git
```

In state.json, step is one of facts, concepts, board, images, video or fix. pending_action records the expected response. target identifies a frame. check_due signals an outstanding inspection. done marks delivery. Example approved map: `{"s01-start":"media/s01-start-v02.png"}`. Example needs_review list: `["s02","s04"]`. Verify model and lengths before storyboarding. Defaults target Veo 3.1 Lite in Frames mode.

Use prompts/s01-start-v02.md for still requests and prompts/s01-video-v03.txt for final motion prompts. Keep optional small previews in previews/. Back up media/ independently. Recreate empty directories on first write after cloning.

## Maintenance

```sh
python3 -m unittest -v
git grep -in rain
```

Record the hypothesis, conditions and outcome in the [change log](../CHANGELOG.md). Preserve the archived v21 source. Edit active instructions under workflow/ and styles under styles/. Use the three comparison scenes in the [research plan](research-v21.md).
