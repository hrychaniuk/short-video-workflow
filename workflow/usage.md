# Each generation, including edits, retries and failures

The host agent handles sampling and the chat message. The local script only records and compares readings. Run one generation at a time. Name each attempt once, e.g. s02-end-v03.

1. Immediately before calling the generator, read the signed-in Codex host's get_usage_limits tool if available. Pass only the codex bucket's primary and secondary fields (usedPercent, windowDurationMins, resetsAt) as JSON on stdin to `python3 short.py usage ID before ATTEMPT`. Example input:
   `{"rateLimits":{"primary":{"usedPercent":12,"windowDurationMins":300,"resetsAt":1900000000}}}`
2. Immediately after the call, even on failure, take a fresh reading and run `python3 short.py usage ID after ATTEMPT` with that JSON on stdin. Add --outcome failed or cancelled as appropriate. Add --tokens N only for a measured total returned specifically for this generation. Never convert percentages, credits or context length into tokens. Never access credentials, personal logs or other chats. Send {} when a reading is unavailable. Do not retry the generation because metering failed.
3. In the next Ukrainian chat message, before another generation, report this attempt's ID, measured tokens or unavailable, account percentage-point change, remaining percentage and reset in local time for each available window. Immediately after an image-only response, give the report as a short progress update. Label the change as account-wide, potentially rounded, delayed or affected by other work. An unchanged reading means no visible change. A reset or missing baseline means unknown change. Only call a 1440-minute window daily. If no readings exist, say so and proceed. Never ask for manual readings.
4. At handoff use `python3 short.py usage ID` to summarize attempts, measured-token coverage and the latest balance. Never sum account percentages. Keep usage.json private and out of the ZIP.

Never use --repair-of after the author's own rejection: it has no attempt limit. For automatic corrections add `--repair-of BASE` to the before command, where BASE is the original attempt ID for this item. Use the same BASE across corrections and resumed sessions. A completed, explicit new edit requested by the creator can serve as a fresh base. For imported work use a stable asset-version ID. A rejected draft is never a passing approval. A repair-limit refusal stops the generator call, even when telemetry is unavailable.

## Stop at the reserve

Stop the chat when 20% or less is left in any window of a day or shorter, such as the 5-hour window. Weekly windows are reported but never stop the work. Once after each reply take one reading and pass it to `python3 short.py usage ID check`. Skip this when a generation in the same reply already recorded its after reading. Nothing else polls the limit. On a host that lists percentUsed and resetsAt instead, pass the same numbers with windowDurationMins 300 for the 5-hour window and resetsAt in epoch seconds.

A low reading refuses the next generation and next returns limit_reached. Finish saving the current result, say in Ukrainian what is left and when it resets, and end the turn. Never spend paid credits to get past the reserve. When no reading is available say so once and continue. Never invent a reading.

A long chat costs more with every step, because its whole history is read again. Open each image once and do not reread unchanged files. When you stop for the author after a generation, and the chat already holds several generations or earlier stages, add one line: the next step is cheaper in a new chat in the same folder, where the Ukrainian for "continue ID" is enough.
