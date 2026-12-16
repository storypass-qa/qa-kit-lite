# qa-story-review — review Jira Stories before writing tests

A plugin for **Claude Code** and the **Claude app**. Chat in plain English, e.g. **"review PROJ-100"**: Claude reads the Story, Figma and reference sources (pages publishing figures, attachments, business docs, API docs), finds vague/contradictory points about numbers, missing-data states and behavior; writes questions numbered `QA#n` with the QA working assumption and who to ask (BA · PO · BE · FE · Design); **you approve** before it comments on the Story, tagging the right person per role.

| Command | Job |
|---|---|
| "review PROJ-100" | Reviews the Story, posts questions after approval; the Story is edited → reviews a new round |
| "BA answered PROJ-100" — or paste the answers into the chat | Settles the answers (1 comment for the whole round), fixes tests waiting on the BA in Xray (if any), reports tests to re-run, writes `decisions.md` |
| "ask the BA more on PROJ-100: …" | Adds questions when testing turns up doubts |

Results: a comment on Jira + `qa/<STORY>/story-review.md` (questions, evidence, **Clear points** for writing tests), `story-review.json`, `decisions.md`.

Runs on its own. With the `qa-xray-tests` plugin installed, writing tests uses the Story review result automatically. Jira Cloud and Server/DC; Xray (Cloud/Server) only needed when you want tests waiting on the BA fixed automatically.

Install (Claude Code, from GitHub):
```
claude plugin marketplace add storypass-qa/qa-kit-lite
claude plugin install qa-story-review@qa-story-xray-marketplace
```
The Claude app: install it from the Claude plugin directory. The full guide: `GUIDE.md` (in the repo root).

## Data and network

- The skills' Python scripts only connect to **your own Jira** (the base URL in `qa-config.json`, Jira REST API) and, for Xray Cloud, **Xray's API** (`xray.cloud.getxray.app` or its `us.`/`eu.`/`au.` regional host). Nothing else.
- Credentials come from `qa-config.json` or environment variables (`JIRA_TOKEN`, `JIRA_TOKEN_FILE`, `JIRA_EMAIL`, `JIRA_USER`, `JIRA_AUTH`, `JIRA_BASE`, `XRAY_CLIENT_ID`, `XRAY_CLIENT_SECRET`, …) on your machine. Claude asks for the token during setup and doesn't save it.
- Nothing is sent to StoryPass: no telemetry, no analytics, no licence check. Results are files in your working folder (`qa/<STORY>/`).
- Comments, issues and Xray tests are only written to Jira/Xray **after you approve** them in the chat.


Requirements: a paid Claude plan, Python 3.8+ (Claude Code — runs natively on Windows, no WSL needed), a Jira token allowed to comment (no token yet: Level 0 — Claude sends the comment for you to paste). Optional: a Figma connection, a display standards file.

Published by StoryPass (https://storypass-qa.com/en/) · support: team@storypass-qa.com · the free trial of qa-kit — the Full kit: https://storypass-qa.com/en/buy/ · Licence: see `LICENSE`
