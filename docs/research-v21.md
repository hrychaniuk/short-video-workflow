# From BASE PROMPT v21 to a working video folder

Research and structure design · 26 December 2026

For documentation and repositories without a publication date the viewing date is given, 26 December 2026. Prices come from public tables. Your account and the actual quality of generations were not checked.

## Conclusion in five sentences

It is worth starting a private Git repository and keeping the six stages of v21. One command that reads the current state of a video and opens the instructions for the needed stage is enough to start. Each video should have its own choice of style, list of approved frames and exact prompts of specific attempts. The most time can be saved when an edit shows which shots must be reviewed and which frame to continue from. I would postpone automating paid generations until five videos show where time and credits are actually lost.

## 1. What to borrow

**Practitioner experience** · all three repositories were viewed on 26 December 2026. They are examples of processes, and their results are not independently verified.

- [0xadvait/ai-video-pipeline](https://github.com/0xadvait/ai-video-pipeline#what-didnt-work-and-what-i-learned). In a project with 28 panels a text description did not hold the head shape and limb thickness. The author says a character sheet as an input image fixed the problem. When a text ban on a shadow did not work, the author changed the video model. The conclusion for v21 is to record failed attempts with the model, and before changing the model to check whether the shot can be simplified.
- [hamlog-ai/ai-drama-pipeline](https://github.com/hamlog-ai/ai-drama-pipeline/blob/main/skills/ai-character-drama/SKILL.md). Keeps state in project.json, links characters, props and locations to shots and checks the result before assembly. For a short video a uses field in the shot is enough. When the pump handle changes, you find every shot with pump-01.
- [exiao/video-skills](https://github.com/exiao/video-skills). Character creation, storyboarding and result checks are split into separate instructions. For the last two projects I found no reliable public comparison of what was dropped and how much it saved.

**What studies showed**

- [AI Chains, 17 March 2022](https://arxiv.org/abs/2110.01691). In a study with 20 participants, chains with accessible intermediate results improved task quality and user control.
- [Decomposed Prompting, 11 April 2023](https://arxiv.org/abs/2210.02406). On a number of reasoning tasks with GPT-3, splitting into subtasks beat earlier methods. [Lost in the Middle, 20 November 2023](https://arxiv.org/abs/2307.03172) recorded a dependence on the position of information in a long context during retrieval and question answering.
- None of these works establishes a limit of 3,371 words or the advantage of six commands for Flow. In v21 you already split the work between replies. What needs testing is the effect of a smaller context and recorded decisions.
- [Anthropic, 19 December 2024](https://www.anthropic.com/engineering/building-effective-agents) recommends sequential calls for clear subtasks with intermediate checks and warns about added latency. [The Claude Code documentation](https://code.claude.com/docs/en/skills) confirms that the full body of a skill is loaded when used. Simply splitting into files does not help if the agent reads them all at once.

## 2. Weak spots of v21 itself

| Where the error appears | How to fix it |
|---|---|
| Each step reads only the previous file | Step 4 needs the passport, constant features, the specific shot, the style and approved references. Step 5 also needs the actual image. Define inputs explicitly. |
| The conditional command "ok" depends on the latest replies | Record pending_action, target and check_due. If the image is not checked yet, "ok" starts only the check. A new chat reads the state before any action. |
| The style is hardcoded in the intro, STYLE, LIGHT, the video template and the check | Keep geometry, proportions, the text ban and group D in the shared rules. Take the technique, light and first video sentence from the chosen style. |
| After an edit the passport and frames can contradict each other | Mark dependent shots needs_review. Do not send the old frame to Flow before review. Do not redraw automatically. |
| The first frame of a series can lock an error into all the next ones | Approve the style and object separately. For a new angle take the best approved view of the object. For a correction take the exact version being corrected. |
| Step 3 refers to step 4, and continuing from step 4 waits for step 5 | Move the "Drawing" format to the shared rules. Block only the continuation until the real last frame of the finished clip arrives. With D present keep the v21 rule about the cut. |
| A 6-second clip gives 5 seconds after trimming the first second | Count generation and edit durations separately. 4 × 6 s minus two trims of 1 s gives 22 s. Keep the v21 default of 8 s for a request without a duration. For a series set 20–30 s explicitly. |
| One failure is random, two corrections supposedly prove a model limit | Keep the limit as a rule for saving. Mark the cause as a hypothesis if there is no control repeat. |

## 3. What keeps the look between shots

My order of trials for a series of 4–6 shots is as follows.

1. **A short passport** with the number of parts, attachment points and allowed changes. Text gives criteria for checking but holds the silhouette weakly.
2. **One approved frame** for a similar angle. For an end frame edit the start frame. For a new shot return to the best approved original so small deviations do not add up.
3. **A sheet of angles** only if a profile, back or section is really needed. First compare the angles with each other. For one angle try a separate crop so the grid or duplicates do not enter the frame.
4. **Several references** when their roles differ. For example, a photo of a real pump for construction and a drawing for technique. Add one at a time. [MultiBind, preprint of 23 March 2026](https://arxiv.org/abs/2603.21937) describes the transfer of attributes between objects. This does not prove that one picture is always better.
5. **Fine-tuning** is worth considering for the hero of many episodes after tests on new angles. [DreamBooth, 15 March 2023](https://arxiv.org/abs/2208.12242) demonstrates personalization from a few photos. It needs a compatible model for training and use, a proper dataset and a repeated check. There is no reason to expect exact reproduction of teeth or hinges. For critical geometry an approved drawing or a fixed angle is better.

## 4. Generators and price

I found no public independent test on your technical illustrations, angle changes and the A–D motion map. Below are candidates for a test. The price is for one attempt. Data checked on 26 December 2026.

| Tool | References and mode | Price |
|---|---|---|
| [Nano Banana 3 in Flow](https://support.google.com/flow/answer/16352836?hl=en) | Up to 14 images. Take 1–2 for the first test | [0 credits per image](https://support.google.com/flow/answer/16729550?hl=en). Up to 20 / 150 / 600 1K generations a day for free / Plus or Pro / Ultra |
| [Runway Gen-4 Image](https://help.runwayml.com/hc/en-us/articles/40042718905875-Creating-with-Gen-4-Image-References) | Up to 3 active references | [API](https://docs.dev.runwayml.com/guides/pricing/), $0.05 for 720p or $0.08 for 1080p |
| [Veo 3.1 Lite in Flow](https://support.google.com/flow/answer/16352836?hl=en) | 9:16, start or start and end, 4/6/8 s. The separate Ingredients mode is 8 s only | [720p](https://support.google.com/flow/answer/16526234?hl=en), 10 credits, 5 on Ultra in regular mode |
| [Omni Flash 1.2 in Flow](https://support.google.com/flow/answer/16352836?hl=en) | 9:16, Frames or Ingredients, 3–10 s, up to 15 s with a subscription. Frames in the web version | [For the first 10 s](https://support.google.com/flow/answer/16526234?hl=en), 1 credit/s at 360p or 3 at 720p, then 2 or 6 for each extra second |
| [Seedance 2.5 Flash through Runway](https://docs.dev.runwayml.com/assets/inputs/) | Up to 10 images, 5 videos, 5 audio files. 4–30 s, 720×1280 available | [API](https://docs.dev.runwayml.com/guides/pricing/), $0.20/s at 720p plus $0.10/s of input video, photos at no extra charge |

The exact number of attachments for Ingredients in Flow could not be confirmed for either model. [Google Cloud for Veo 3.1](https://docs.cloud.google.com/gemini/platform/models/video/generate-videos-from-references) describes 1–3 subject images, but that is a different surface and model. I do not carry this limit over to Flow. Before spending, check the mode, model, number of variants and price in Flow itself.

**Budget example.** Four shots of 6 seconds, one result each, no repeats. Veo Lite with a start frame costs 40 credits, or 20 on Ultra. Omni costs 24 at 360p or 72 at 720p. Seedance with images at 720p costs $4.80. If every shot has to be made twice, the sums double. Flow credits have no single dollar price for all subscriptions.

## 5. Where to keep the result

- Keep text, settings, exact prompts, approval marks and small previews in Git. Originals and clips on a private disk need a backup. A link to a generation in an account may stop working.
- Inside a video's folder use media/s03-start-v02.png and media/s03-take-03.mp4. Record separately which version is approved. Never assume the latest is the best.
- Git LFS is needed when originals must be restored with a specific commit on another machine. [GitHub Docs](https://docs.github.com/en/billing/concepts/product-billing/git-lfs) lists 10 GiB of storage and bandwidth each for Free and Pro. Every new version of a binary file adds its full size.
- Reuse neutral rain, a background or a close shot of a mechanism if the style, light, angle, direction of movement and permissions match. Otherwise take the recipe. Keep a successful clip as evidence, and a short example or still for telling failures. Search by tags with git grep -in rain or git grep -in pump-01.

## 6. Order of adoption

**Videos 1–5.** One folder per video, one entry point, six instructions, styles kept separately. Python handles automatic checks. The agent checks facts and visible details. A person approves the passport, story and frames, runs Flow and edits. Examples are [a heroine](../library/characters/olena.md), [an object](../library/objects/cup-01.md) and [a recipe](../library/motion/rain.md). The tree and commands are in [the technical reference](technical.md).

**After 5.** Count the time per approved shot, the share accepted in 1–2 attempts, credits per second of the final edit and factual errors. Move into the library what was needed twice. If moving files takes much time, add import, previews and size checks. If the bottleneck is failed geometry, improve control of the first frame.

**After 20.** If needed add an API adapter with a price estimate in advance, a budget limit, a log of task IDs and protection from double payment. MCP is justified when several clients need the same search or launch. First check that the API offers the needed model and mode at an acceptable separate price. If bookkeeping takes longer than reuse saves, remove unused fields and keep plain files.

**How to test changes.** Fix three tasks: rain by a window (D), a lever on an axis (B) and one heroine with a cup from two angles. Compare v21 and the modular version on the same model with the same references and budget. Alternate the order and judge without the names of the variants. First check for missed rules in the text, then make two attempts each if needed. If both the style and the model changed, the effect of one rule cannot be determined. Five videos give a direction, not a statistical guarantee. One rule change is one commit with its result in the log. To roll back use git revert.
