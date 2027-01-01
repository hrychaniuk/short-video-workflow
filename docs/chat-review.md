# Does this process suit educational Shorts?

Separate analysis of v0.2 · 26 December 2026. Sources without a publication date were checked that day.

**Yes, for preparing the frames of a short explanation.** The most valuable result is that the author starts with a vague thought and leaves with a checked story and a package for animation. The previous version required an already worded topic and did not check that images existed at handoff. Both limits of the process are now described explicitly. The quality of individual generations depends on the tool available in the chat.

## Comparison

| Practice and source | What is known | What to do here |
|---|---|---|
| [Jenny Hoyos, YouTube interview, 28 January 2025](https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/) | The creator treats a short as a mini story and gives special weight to the first second. | Check the first frame on a phone without sound. The giant ears of the shadow should raise a question at once. This is a creator's advice. No universal one-second limit is established. |
| [Kurzgesagt on its own process](https://kurzgesagt.org/what-we-do?visit=videos) | The team researches a topic, consults experts, prepares sources and shortens the script in several passes. | For 24 seconds take one claim, the condition that makes it true and a way to show the consequence. Keep the sources. An agent's web search alone is not an expert review. |
| [Charline Prat and COMBO, Google Flow Sessions, 23 April 2026](https://blog.google/innovation-and-ai/models-and-research/google-labs/flow-sessions-artists-lessons/) | Artists built reference libraries to keep textures, characters and the world consistent. | After the first approved frame show the next ones beside the master. The shape of the hare belongs to the object, ink or gouache to the style. |
| [Runway on organizing shots](https://help.runwayml.com/hc/en-us/articles/26871350018835-How-to-create-longer-videos-and-films) | A storyboard shot can match one generation. Camera, light and action are set in advance. | Keep "one shot, one clip". If a movement is too complex, show two positions with a cut. |
| [Runway Agent](https://help.runwayml.com/hc/en-us/articles/51601639579667-Creating-with-Runway-Agent) | Already supports conversation, storyboards, character sheets and generation approval settings. | Give the author a short conversation and clear decision points. Check the visible result, because an agent's plan does not guarantee an accurate image. |
| [Google Flow Agent](https://support.google.com/flow/answer/17093911?hl=en) and [the update of 15 December 2026](https://blog.google/innovation-and-ai/models-and-research/google-labs/google-flow-agent-preview/) | Flow has conversation and planning. An extended multi-step mode is announced in early access for some Ultra users on a computer. | If only occasional frames in Flow are needed, try its own chat first. A separate project is most useful for a series, where checked facts, object cards, edit history and results from different generators add up. |

This compares published processes and features. There is no data that v0.2 is already faster, cheaper or brings more views. Individual techniques come from long educational films and art projects, whose production scale differs from the work of one author.

## What changed after the review of v0.1

| Situation | Risk in v0.1 | Expected behavior in v0.2 |
|---|---|---|
| "I want a video" with no topic | Premature check of a claim that does not exist | One short question, no empty folder created |
| "My only wish is gouache" | Style is easily confused with the idea | Remember the technique and ask for the topic |
| "Shadow", "water", a photo | Search is too broad | Two or three concrete questions for the viewer |
| A full story with an ending | The plot is chosen again | Check, then plan shots |
| The author gave no length | One 8-second shot instead of a series | About 24 s for a video, 8 s for a single clip |
| The author writes "next" after an unchecked image | Unneeded generation | Only check the result |
| No access to a generator | Text is easily taken for finished frames | Name the limitation and hand over a request for an external generator |
| The approval is saved but the file is lost | The prompt can be built even without a frame | Stop the full archive and explain what must be returned |

## Where it works

[Codex reads AGENTS.md](https://developers.openai.com/codex/guides/agents-md) on the path from the project root to the working folder. Start a new chat in the project folder itself. Claude Code [connects the rules through CLAUDE.md](https://code.claude.com/docs/en/memory). No separate command is needed. Connected [GitHub in regular ChatGPT](https://help.openai.com/en/articles/11145903-connecting-github-to-chatgpt) gives search and reading. The connection alone does not guarantee that rules are loaded, local tools run or frames are saved.

The model leads the dialogue by instructions. Saved files allow work to resume, but media outside Git must be moved separately. If a chat can only show an image without saving it, the author has to hand over the file for packaging. The chat does not work in the background while the author is away.

## How to test it on your own series

Start a new session with "I want a video". Test three inputs: no topic, one word and a finished story. Then take at least one video as far as opening the archive in your editor. Halfway through, open a new chat and check whether it found the last approved frame.

Record the number of repeated questions, time to the first usable image, generations per approved shot and handoff errors. For comparison make the same short scene in Flow Agent and through this project with identical references and attempt limits. Choose the process by time to usable frames and the number of content errors. Judge separately whether earlier materials could be used in the next episode.

[Sample flow](../README.md) · [Earlier research](research-v21.md) · [Technical reference](technical.md)
