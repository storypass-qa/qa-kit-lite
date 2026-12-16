# qa-xray-tests — test cases and Xray

A plugin for **Claude Code** and the **Claude app**. 3 phases, each stopping for your approval:

| Command | Phase |
|---|---|
| "create tests for PROJ-100" | **1** — reads the Story → designs tests (Happy/Error/Business/Edge/Permission/Data), an `AC` column + a check of ACs without tests → a CSV file, nothing written to Jira yet |
| "import tests to xray" (or send your CSV) | **2** — checks the CSV → Test Set/Plan + folders → creates tests with Xray Steps, labels, priority; re-runs create no duplicates, everything is read back to verify |
| "create test execution" | **3** — checks the BA question gate → creates the Execution (Round/Environment/Version/Assignee), attaches the Test Plan, links the Story, adds the tests |
| "add tests for PROJ-100" | The Story changed / the BA settled / more tests needed → update · new · obsolete, updating the Execution in use |

Built in: **Regression yes/no** criteria (default yes, `no` needs a reason), check type labels `qa-func/qa-data/qa-api/qa-ui/qa-manual` (can be turned off), the `waiting-ba` / `waiting-ba-blocking` labels for tests written per the working assumption (Blocking questions), the standard link structure (tests aren't linked one by one to the Story).

Runs on its own. With the `qa-story-review` plugin installed, Phase 1 uses the Story review result and what the BA settled. Jira + Xray Cloud and Server/DC.

Install (Claude Code, from GitHub):
```
claude plugin marketplace add storypass-qa/qa-kit-lite
claude plugin install qa-xray-tests@qa-story-xray-marketplace
```
The Claude app: install it from the Claude plugin directory. The full guide: `GUIDE.md` (in the repo root).

## Data and network

- The skills' Python scripts only connect to **your own Jira** (the base URL in `qa-config.json`, Jira REST API) and, for Xray Cloud, **Xray's API** (`xray.cloud.getxray.app` or its `us.`/`eu.`/`au.` regional host). Nothing else.
- Credentials come from `qa-config.json` or environment variables (`JIRA_TOKEN`, `JIRA_TOKEN_FILE`, `JIRA_EMAIL`, `JIRA_USER`, `JIRA_AUTH`, `JIRA_BASE`, `XRAY_CLIENT_ID`, `XRAY_CLIENT_SECRET`, …) on your machine. Claude asks for the token during setup and doesn't save it.
- Nothing is sent to StoryPass: no telemetry, no analytics, no licence check. Results are files in your working folder (`qa/<STORY>/`).
- Comments, issues and Xray tests are only written to Jira/Xray **after you approve** them in the chat.


Requirements: a paid Claude plan, Python 3.8+ (Claude Code — runs natively on Windows, no WSL needed), a Jira token allowed to create issues; Xray Cloud also needs an API key (Client ID + Secret). No token yet: Level 0 — write tests and export a file to import yourself with the Xray Test Case Importer.

Published by StoryPass (https://storypass-qa.com/en/) · support: team@storypass-qa.com · the free trial of qa-kit — the Full kit: https://storypass-qa.com/en/buy/ · Licence: see `LICENSE`
