# qa-kit Lite 1.3.1 install and user guide (English edition)

Published by **StoryPass** · https://storypass-qa.com/en/ · support: team@storypass-qa.com

qa-kit Lite is the free trial of qa-kit (the `qa-story-xray` package), with **2 independent plugins** for Claude, one skill each:

| Plugin / skill | What it does | Needs |
|---|---|---|
| **`qa-story-review`** | Reviews a Jira Story **before tests are written**: Story ↔ Figma ↔ data source/docs, finds vague and contradictory points; comments numbered questions for the BA/dev; when the BA answers, settles them, fixes the tests "waiting on the BA", records the decisions | Jira (Cloud or Server/DC). Xray only when you want the skill to fix tests waiting on the BA |
| **`qa-xray-tests`** | Designs test cases from a Story into a CSV file, imports them into **Xray** (Test Set, Test Plan, folders, steps), creates the **Test Execution**, adds tests when the Story changes | Jira + Xray (Cloud or Server/DC) |

Install either one or both. Each skill runs on its own. With both installed they connect by themselves: `qa-xray-tests` reads `qa-story-review`'s result to write tests matching what the BA settled, and marks tests depending on unanswered questions.

You just chat in plain English (e.g. **"review PROJ-100"**, **"create tests for PROJ-100"**) and approve the results. Claude **writes nothing to Jira before you agree**.

Runs on **Windows, macOS and Linux** (natively on Windows, no WSL needed). No Jira token yet? You can start right away at **Level 0** (section 1).

Read sections 1 → 3 to install; section 4 (qa-story-review) and section 5 (qa-xray-tests) for each skill; section 6 when using both. Want the whole QA cycle (data reconciliation, API testing, Chrome runs, Figma comparison, Sub-Bugs, go-live, automation) → section **10. Upgrade to the qa-kit Full kit**. Support, terms → section **11**. Already using an older version → section **12**.

---

## 1. What you need

| Item | Notes |
|---|---|
| A paid Claude plan (Pro, Max, Team or Enterprise) | Plugins are only on paid plans |
| **Claude Code** *or* the **Claude app** (desktop/web) | Jira only reachable through a company VPN → use Claude Code (runs on your computer). Jira Cloud → both work |
| Python 3.8 or later on the computer (with Claude Code) | The tools only use the standard library, nothing else to install; they run natively on **Windows (PowerShell, cmd, Git Bash — no WSL needed)**, macOS, Linux. Check: Windows `python --version` (or `py -3 --version`), macOS/Linux `python3 --version`. Not on Windows yet: install it from python.org (tick **Add python.exe to PATH**) or `winget install Python.Python.3.12`. The Claude app without a linked computer uses the sandbox's Python, nothing to install |
| A Jira token | **Cloud:** email + API token (id.atlassian.com › Security › API tokens). **Server/DC:** Personal Access Token (avatar › Profile › Personal Access Tokens). No token yet → **Level 0** still works (below the table) |
| Jira permissions | `qa-story-review`: view Stories, comment. `qa-xray-tests`: create/edit Test, Test Set, Test Plan, Test Execution issues; edit the Test Repository |
| Xray (for `qa-xray-tests`) | Xray enabled for the project (issue types Test, Test Set, Test Plan, Test Execution). **Xray Cloud** also needs a **Client ID + Client Secret** (Jira › Apps › Xray › Settings › API Keys — usually created by an admin). Xray Server/DC uses the Jira token |
| Figma (optional, for `qa-story-review`) | Connect Figma in Claude (Claude Code: `claude mcp add --transport http figma https://mcp.figma.com/mcp`; the Claude app: Settings › Connectors). View/Collab seats only get a few calls a month → you can send **exported PNGs** instead of links |

### Usage levels — no token is no blocker

| Level | Needs | Can do |
|---|---|---|
| **0** | A paid Claude plan + Claude Code or the Claude app (no token yet) | `qa-story-review`: the full review from Story content you paste (or a Word/PDF export from Jira, screenshots), Figma links/images, attachments → Claude sends the comment for **you to paste** into Jira. `qa-xray-tests`: test cases in a CSV + a file to **import yourself** with Xray › Test Case Importer, plus the steps to create the Test Set/Test Execution in the Xray UI |
| **1** | + a Jira token (Xray Cloud also Client ID/Secret) | Claude reads the Story, posts comments tagging people, edits tests waiting on the BA, imports tests, creates Test Sets/Plans/Executions by itself |

Got a token midway: give it to the session; Claude carries on with the Jira-writing step using the files already made, nothing is redone.

---

## 2. Install the plugins

The zip contains: `qa-story-review.plugin`, `qa-xray-tests.plugin` (for the Claude app), the 2 plugin folders + `.claude-plugin/marketplace.json` (for Claude Code), `GUIDE.md`, `README.md`.

### 2A. Claude Code

**Fastest (from GitHub):** `claude plugin marketplace add storypass-qa/qa-kit-lite`, then the 2 `install` lines in step 3. Steps 2 and 3's local folder are only for the zip download.

1. Install Claude Code (if needed): macOS/Linux `curl -fsSL https://claude.ai/install.sh | bash` · Windows (PowerShell) `irm https://claude.ai/install.ps1 | iex`, then run `claude` to log in. Git for Windows is optional: with it Claude runs commands in Git Bash, without it in PowerShell — both work.
2. Unzip → you get a `qa-story-xray` folder. Put it in a fixed place, e.g. `~/tools/qa-story-xray` (Windows: `C:\Users\<name>\tools\qa-story-xray`) (don't delete or rename it after installing — Claude Code reads the plugins straight from here).
3. In a terminal, add the marketplace then install the plugins you need:
   ```bash
   claude plugin marketplace add ~/tools/qa-story-xray
   claude plugin install qa-story-review@qa-story-xray-marketplace     # Story review
   claude plugin install qa-xray-tests@qa-story-xray-marketplace       # test cases + Xray
   ```
   Windows: `claude plugin marketplace add C:/Users/<name>/tools/qa-story-xray` (the 2 `install` lines stay the same).
   Only need 1 skill → only run the matching `install` line. Only for 1 repo/project: add `--scope project` when installing, run it inside that folder.
4. Check: `claude plugin list` shows the plugins `… enabled`. In a Claude Code session, typing `/qa-` shows the skills (usually with the plugin name, e.g. `/qa-story-review:qa-story-review`). You can also just talk naturally.
5. Reopen Claude Code after installing.

### 2B. The Claude app (desktop or web)

1. **Customize** (left sidebar) › **Plugins** › **Add** › upload `qa-story-review.plugin` and/or `qa-xray-tests.plugin`. Turn the plugins on.
2. Type `/` or click `+` in the chat box to see the skills; or talk naturally.
3. The skills' tools run in Claude's sandbox and can call Jira/Xray **exposed to the Internet** (Jira Cloud, Xray Cloud). Jira only reachable through a VPN → use Claude Code, or the desktop app linked to a computer that can run commands.
4. Not linked to a computer: better use a **Project** on claude.ai to keep the results (the first-time setup will ask), or Claude sends you the files to download.

### 2C. Sharing with colleagues and teams

- Send the download page link **https://storypass-qa.com/en/get-started-lite/** — everyone downloads the latest version and follows 2A or 2B. Or send the official GitHub repo `storypass-qa/qa-kit-lite`. Don't re-publish copies of the files (other public repos, Google Drive links open to everyone, public chat groups).
- Claude Code, central updates inside a company: put the content of the `qa-story-xray` folder (keeping `.claude-plugin/marketplace.json` at the root) into a private internal Git repo; everyone runs `claude plugin marketplace add <org>/<repo>` then `install` as above. Releasing a new version: bump `version` in `<plugin>/.claude-plugin/plugin.json`; everyone runs `claude plugin marketplace update qa-story-xray-marketplace` then `claude plugin update <plugin>@qa-story-xray-marketplace`.
- The Claude app Team/Enterprise: an Owner/Admin distributes it in Organization settings › Plugins & skills.

### When the computer already has another QA skill set

If another QA skill set that also understands "review PROJ-100" or "create tests for PROJ-100" is installed (or one that has skills with the same names), Claude may pick the wrong one. To avoid that: only enable 1 set while working (`claude plugin disable <name>@<marketplace>` / turn it off in Customize › Plugins), or call the skill by name with `/` + the skill name.

The **qa-kit Full kit** already installed: the Full kit has these 2 skills (same names) — uninstall Lite, see section 10.

---

## 3. First-time setup (automatic, once per project)

There's no separate setup step. The first time you send a message (e.g. "review PROJ-100"), if Claude can't find the `qa-config.json` config file, it asks you in **1 message**:

- The Jira URL (e.g. `https://yourcompany.atlassian.net` or `https://jira.yourcompany.com`) and the **project key** (e.g. `PROJ`).
- The **working folder** on the computer (default `~/QA/<project key>`, Windows `C:\Users\<name>\QA\<project key>`) — where `qa-config.json`, CSV files and reports go.
- Where results are kept: on the computer (default) or a claude.ai **Project** (when using the app not linked to a computer).
- (`qa-story-review`) Whether Figma is used; whether there's a **display standards** file (a `.md` file defining units, date/number formats, legends… — Claude reviews against it).
- (`qa-xray-tests`) Xray Cloud or Server/DC; whether to use **check type labels** (section 5.4).
- The Jira **token** (and the Xray Cloud API key) — only used in the session's commands, **never saved to any file**. None yet → answer "no token yet" and Claude works at Level 0 (section 1).

Then Claude creates `<working folder>/qa-config.json`, checks the connection (once there's a token), fills in issue type names, Xray link names (and for `qa-xray-tests`: valid priorities, the Done status)… then reports a summary. The two plugins **share** this file: whichever runs first creates it, the other only adds what's missing or still empty.

The main keys in `qa-config.json` (editable by hand, keys starting with `_` are notes):

| Key | Meaning |
|---|---|
| `jira.deployment`, `jira.base_url`, `jira.project_key` | Jira Cloud/Server, address, project |
| `jira.story_issue_types`, `jira.bug_issue_types` | Story and Bug issue type names (e.g. `["Bug", "Defect"]`) |
| `jira.link_types.tests` | The Xray link name connecting Test Sets/Plans/Executions with the Story (usually `Tests`) |
| `jira.valid_priorities`, `jira.statuses.done` | The project's valid priorities; the done status name |
| `jira.sprint_field` | (Optional) the sprint field, to suggest the Version when creating an Execution |
| `xray.deployment`, `xray.cloud_region`, `xray.*_issue_type` | Xray Cloud/Server, the Cloud region (`global`/`us`/`eu`/`au`), Xray issue type names |
| `labels.use_type_labels`, `labels.type_labels` | Turn on/off and rename the check type labels |
| `labels.waiting_ba`, `labels.regression`, `labels.obsolete` | Names of the waiting-on-BA label (`waiting-ba`), regression, retired tests |
| `storage.mode` | `local` (kept on the computer) or `project` (kept in a claude.ai Project) |
| `figma.enabled`, `standards.display_rules` | Use Figma; the display standards file path |

Several projects → one working folder per project; give the path or open Claude Code in that folder.

**Tokens:** each session Claude asks once and only sets them inline in commands. With Claude Code, to avoid typing them again: **you** can `export JIRA_TOKEN=...` (Cloud also `JIRA_EMAIL`; Xray Cloud also `XRAY_CLIENT_ID`, `XRAY_CLIENT_SECRET`) in the terminal before opening Claude Code — preferably from a password manager/keychain rather than writing them straight into a shell config file. Windows: Settings › System › About › **Advanced system settings** › **Environment Variables** › *User variables* › **New** (name `JIRA_TOKEN`, value the token), then reopen the terminal/Claude Code.

---

## 4. The `qa-story-review` skill — review a Story before writing tests

### 4.1 When to use it

- A Story just moved to QA, **before writing test cases**.
- The Story was edited (ACs added/removed/changed) → review a new round.
- The BA answered the questions → settle.
- While testing you find doubts (numbers differ from the source, the API doc differs from the Story, the UI differs from Figma and it's unclear which is right) → ask the BA more.

Goal: catch requirement problems while fixing them is cheap, so tests don't have to be rewritten.

### 4.2 Commands

| You say | Claude does |
|---|---|
| "review PROJ-100" | **REVIEW**: reads the Story + comments, Figma, reference sources → writes questions → you approve → comments on the Story |
| "BA answered PROJ-100" / "settle the review of PROJ-100" — or paste the answers straight into the chat (e.g. "QA#2: use USD millions") | **SETTLE**: matches answers with questions (a multi-part question is settled part by part), fixes tests waiting on the BA, lists tests to re-run → you approve → 1 settle comment for the whole round |
| "ask the BA more on PROJ-100: <doubt>" | **ASK MORE**: turns doubts into numbered follow-up questions, posted after you approve |

### 4.3 How REVIEW works

1. **Reads the Story** (description, AC, comments, attachments, Reporter/Assignee). Things someone already answered in comments → recorded, never asked again. **Readiness gate:** the Story has no AC, or no AC can be checked (only "displays correctly", "same as Figma") → Claude reports "Story not ready for QA: missing …" and stops; say "go ahead anyway" to continue.
2. **Figma:** the Figma links in the Story's comments/description. At most 1 structure read + 2 images per review (saves quota). Exported PNGs available (you sent them, or attached to the Story) → uses the images, 0 Figma calls. No Figma → still reviews the rest.
3. **Reference sources** (read-only): pages publishing figures, attachments (.csv/.xlsx/.pdf/.docx), business docs, API docs. Pages needing login → Claude asks you to export a file or paste the content.
4. **Reviews** against a checklist, building a *Story says / Figma draws / Source has* table per block:
   - **Numbers & units:** axis/tooltip/table units, metric names, periods (cumulative or per period, the default period, enough history for 1Y/3Y/5Y), formulas (YoY, shares, Top N, "Others"), rounding, dimensions the source doesn't have.
   - **Missing states:** no data, negative/0/null values, fewer than N items, unpublished periods, loading errors, states Figma doesn't draw, limits by plan/permission.
   - **Behavior:** control defaults, which control changes which block, legends, tooltips, Export, link buttons, whether selectors keep the tab/period, forms (required fields, limits, save/cancel).
   - **Display standards** (with a file): units, date formats by frequency, number formats, legends following tab/currency.
5. Each point becomes 1 question `QA#n`, with **verbatim evidence**, a **QA working assumption** (Story ↔ Figma differ → follow Figma for now) and **who to ask** (BA · PO · BE · FE · Design). A question with several parts that can be answered separately → 1 question with parts `a`, `b`… 3 levels:
   - **Blocking** — the Expected can't be written yet → posted.
   - **Unclear** — can be written but one reading must be chosen → posted.
   - **Suggestion** — typos, wording → only reported to you, not posted.
6. **You approve once:** Claude sends the list `QA#1, QA#2…` with the working assumptions and who will be tagged per role (a role with no known person yet → Claude asks you for the username once). You reply "OK", or edit: *"drop QA#3, move S1 to Unclear, edit QA#2: …, QA#4 also ask BE"*.
7. **Posts** 1 comment on the Story, questions grouped by role, tagging the right person for each role (right Cloud/Server syntax; old reviews without roles → tag the Reporter + Assignee), then saves the report. Level 0 (no token yet): Claude sends the comment (for Jira Cloud also a plain-text version) for you to paste and @-mention people yourself; say "pasted" and Claude records it and saves the report.

A reviewed Story edited afterwards → send "review PROJ-100" again: Claude reviews a **new round**, only the changed part, question numbers continue, and records the ACs added/edited/removed (to update the tests). Claude knows whether the Story really changed from a **content hash** (summary + description + AC) — a new comment alone doesn't open a new round.

### 4.4 How SETTLE works

1. Reads the new comments since the last questions (and the parts of the Story the BA edited), plus the answers you paste into the chat (no need to wait for the BA to comment on Jira). Matches answers with each `QA#n` (parts: `QA#3b`); answers without numbers → matched by content, asking you when unsure.
2. Each question/part: ✅ settled · ⏳ still open · 🆕 a new question raised. Every question settled in the round → **1** settle comment.
3. **If the Story already has tests in Xray:**
   - Tests **waiting on the BA** (the `waiting-ba` label, Blocking questions also `waiting-ba-blocking`; an Expected line `⚠️ Waiting on BA QA#n`): the answer matches the working assumption → only the waiting line is removed; it differs → Summary/Step/Expected edited. The tool computes the labels from the questions still open: none open → both removed; only Unclear questions open → `waiting-ba` kept. Tests of unanswered parts are not edited.
   - Tests already run in an Execution whose Expected changes → listed as **tests to re-run** (Claude never changes test run statuses itself).
   - Open bugs based on the old reading → suggests 1 short comment on the bug (never closes bugs itself).
4. **You approve once**, then Claude edits the tests, posts the settle comment, records the settled points in `decisions.md`. Level 0: paste the BA's answers into the chat; Claude sends the settle comment and a test edit table (before → after) for you to apply in Jira/Xray.

### 4.5 Where results are kept

| File (in `<working folder>/qa/<STORY>/` or the Project) | Content |
|---|---|
| `story-review.md` | The readable report: questions, evidence, answers, **Clear points** (input for writing tests), changed ACs, tests to re-run |
| `story-review.json` | The machine-readable copy (for settling later rounds, and for `qa-xray-tests`) |
| `decisions.md` | Points the BA/PO settled (date, topic, decision, who decided, affected tests) |
| `log.md` | A log of each review/settle |

### 4.6 Tips

- Put the Figma link in a **comment** on the Story (or the description) — Claude finds it. Out of Figma calls → export each frame as PNG, send them in the chat.
- A shared display standards file for the app → declare it once (`standards.display_rules`), every review checks against it.
- Write tests right after posting questions, no need to wait for the BA: write per the **QA working assumption**, mark `⚠️ Waiting on BA QA#n` + the `waiting-ba` label (Blocking questions also `waiting-ba-blocking`); when the BA answers, SETTLE fixes exactly those tests.
- Stories without numbers (forms, processes, permissions) can still be reviewed — focus on missing states and behavior.

---

## 5. The `qa-xray-tests` skill — test cases and Xray

### 5.1 When to use it

A Story needs test cases managed in Xray; or a test case CSV file needs to go into Xray; or a Test Execution is needed for a test round; or the Story changed after tests exist.

### 5.2 Three phases — each stops for your approval

| You say | Phase | Writes to Jira? |
|---|---|---|
| "create tests for PROJ-100" | **1 — Create tests:** reads the Story (+ the Story review result, settled decisions if any) → designs tests (an `AC` column, checks which ACs have no test yet) → a CSV file sent for your review | No |
| "import tests to xray" (or send your own CSV) | **2 — Import:** checks the CSV → Test Set/Test Plan (reused if the Story already has them) + folders → creates tests with steps, labels, priority → adds them to the Test Set/Plan → reads everything back to verify → sends the CSV with Issue Keys | Yes |
| "create test execution" | **3 — Execute:** checks the **Execution creation gate** (a Blocking question still open, or ≥ 30% of tests waiting on the BA with Unclear questions left → suggests waiting for the BA; say "create it now" to create it anyway) → asks Round / Environment / Version / Assignee → creates the Execution, attaches it to the Test Plan, links the Story, adds the tests | Yes |
| "add tests for PROJ-100" | **Add:** edits/adds/removes tests when the Story changes, when the BA settles questions, or when more tests are needed | Yes (after approval) |

**Phase 1 writes nothing to Jira** — Test Sets/Plans/folders are only created at the start of Phase 2, after you approve the CSV. Dropping/editing the CSV leaves no junk in Jira.

**No token yet (Level 0):** Phase 1 is complete as usual. Say "import tests to xray" and Claude checks the CSV, then exports `<STORY>_xray_importer.csv` for you to import in **Xray › Test Case Importer** (with the delimiter settings and column mapping written out), plus the steps to create the Test Set/Test Execution in the Xray UI. Once you have a token → tests imported by hand aren't duplicated (Claude fills in their Issue Keys before importing the rest).

### 5.3 How test cases are written

- Coverage per AC: **Happy Path** · **Error/Validation** · **Business Rules** · **Edge Cases** · **Permission/Security** · **Data Model** (types that don't apply are skipped, never padded).
- Each test: Summary `[<Block>] <behavior>`, Precondition, numbered Steps, Data, **an Expected split into assertions** (`- …`), Priority (from the project's valid list).
- The `AC` column: the ACs the test covers (`AC3`, `AC3, AC5`) — Claude checks which ACs have no test before sending the CSV.
- Tests depending on unanswered questions → written per the working assumption, with an Expected line `⚠️ Waiting on BA QA#n — …` (no Story review yet: `⚠️ Needs BA confirmation — …`) + the `waiting-ba` label (Blocking questions also `waiting-ba-blocking`); the stop report lists the points to ask the BA.
- Test Repository folders per feature/block, e.g. `/Revenue report/Monthly revenue chart`, `/Revenue report/Permissions`.

### 5.4 Labels

| Label | Meaning |
|---|---|
| Feature label (e.g. `revenue`) | Groups tests by area; existing labels are reused |
| **Check type labels** `qa-func` · `qa-data` · `qa-api` · `qa-ui` · `qa-manual` | Which kinds of assertions a test has: behavior (tabs, filters, tooltips, Export…) · numbers · API · UI vs Figma · things a person must check (permissions, plans, login, other devices). 1 test can have several. Used to split work and filter tests. Turn off: `labels.use_type_labels = false` |
| `regression` | The test belongs to the suite **re-run on every build** (manually or by automation) — see 5.5 |
| `waiting-ba` | The test is written per the working assumption, waiting for the BA's answer |
| `waiting-ba-blocking` | The test depends on an open **Blocking** question (always together with `waiting-ba`) — that part can't be checked yet; used by the Execution creation gate |
| `obsolete` | The test is no longer used (not deleted, removed from the running Execution, the `regression` label removed) |

### 5.5 The `Regression?` column — choosing yes/no

- **Default `yes`.** Never choose by Priority, by check layer, or by whether the page exists yet.
- **`no` only when** (the reason must go into the `Regression note` column): a one-time check (backfill, reconciling the source file of one period, a job's first run) · needs conditions that can't be reproduced on every build (quota per IP, other devices, account plans not available yet) · a first-time-only Figma comparison · non-deterministic LLM output · duplicate/`obsolete` tests.
- Not sure → `yes`. Share of `no` > 20% → the tool warns (usually choosing by Priority).
- The `no` reason is kept at the end of the test's description (`*Regression:* no — …`) so later reviews know why.

### 5.6 The CSV file

File name: `<STORY>_test_cases.csv` (after import: `<STORY>_test_cases_with_keys.csv`), in `<working folder>/runs/<STORY>/`. Columns:

```
Test ID, Issue Key, AC, Summary, Precondition, Step, Data, Expect Result, Priority, Labels,
Regression?, Regression note, Test Repository Path, Test Set Key, Test Plan Key [, Action]
```

- `Test ID` = `TC001`, `TC002`…; `Issue Key` empty when creating (the tool fills it in after import).
- `Labels` comma-separated; `Regression?` = yes means the `regression` label (the tool adds it when checking).
- `Test Set Key` / `Test Plan Key`: the real key, or `<TEST_SET_KEY>` / `<TEST_PLAN_KEY>` for the tool to create them on import.
- `Action` (add mode only): `new` · `update` (needs the Issue Key) · `obsolete` (needs the Issue Key).
- Opens in Excel/Google Sheets for editing (multi-line cells stay intact). Prepare a CSV with exactly these columns yourself, then say "import tests to xray" — no Phase 1 needed.

### 5.7 Safe imports

- The CSV is checked before any issue is created; errors remain → stop, no import.
- **Steps live in Xray Steps** (readable on the Execute screen), the Precondition goes at the start of the Action; the description only holds the Precondition.
- Issue Keys are written into the `_with_keys.csv` file **right after each test** → an import failing midway is re-run with this file, **no duplicates** (re-run with the original CSV by mistake → the tool stops, no duplicates). Connection lost while creating → the tool stops right away and prints a JQL query to check the tests just created.
- At the end of the run the tool **reads back** labels, priority, summary, steps and the Test Set/Plan/Execution members against the CSV; differences → a "Needs handling" section with single commands that fix exactly that spot (`steps`, `labels`, `add`, `folders`, `verify`).
- The first import on the project's Jira/Xray → a 1-row trial run first, then the whole file.
- Editing tests: steps replaced only when they differ from the CSV, labels only added (keeps labels others set).
- After adding tests, **the Test Set is moved to the done status** (usually `Done`) to mark the test set as settled. Don't want it → say "don't move the Test Set to Done".
- Standard links: Test Set, Test Plan, Execution linked with `Tests` → Story; the Execution attached to the Test Plan **through Xray**; **never** each test → Story, never Test Set → Test Plan.

### 5.8 Adding tests when the Story changes

Say "add tests for PROJ-100" (or "BA settled QA#3, fix the tests waiting on the BA", "add a test to PROJ-100: <description>"). Claude learns what changed from: the new Story review round (with `qa-story-review`), or your description, or by comparing the current Story with the existing tests itself. Then:

1. Writes an add CSV: `update` (edited tests, complete new steps), `new` (added tests), `obsolete` (tests of removed parts) → **you approve**.
2. Imports together with the Execution in use: new tests are added to the Execution, `obsolete` tests removed from it (issues not deleted).
3. Reports tests already run whose Expected changed → need re-running.

> **Xray note:** test runs already in an Execution **keep the old steps** (Xray copies the steps when the run is created). By default they're left as is, testers follow the Test's new version; to clean up, *reset* the run in Xray yourself (the run's result is deleted). Claude never resets runs.

### 5.9 Xray Server/DC: the "Xray Custom Fields Not Configured" error

Opening a Test shows this line, or steps don't appear on the Execute screen → the project hasn't mapped the Xray Screen Schemes. Ask a Jira Admin (once per project): Administration › Issues › **Issue type screen schemes** › the project's scheme › **Associate an issue type with a screen scheme**: Test → *Default Xray Test Screen Scheme*; Test Execution → *Default Xray Test Execution Screen Scheme*; Test Plan → *Default Xray Test Plan Screen Scheme*; Test Set → *Default Xray Test Set Screen Scheme*; Pre-Condition → *Default Xray Pre-Condition Screen Scheme*. Then re-run the import with the `_with_keys.csv` file. Xray Cloud has no such step.

---

## 6. Using the 2 skills together

```
"review PROJ-100"                → questions QA#1..QA#n on the Story, tagging the right person per role (you approve)
"create tests for PROJ-100"      → CSV: written from Clear points + working assumptions, tests waiting on the BA labelled waiting-ba (Blocking questions: + waiting-ba-blocking)
"import tests to xray"           → Test Set/Plan/folders/tests in Xray
"create test execution"          → checks the BA question gate → Execution Round 1 → testers run it in Xray
"BA answered PROJ-100"           → (or paste the answers into the chat) settle, fix tests waiting on the BA, report tests to re-run
The Story is edited later:
"review PROJ-100"                → new round: ACs added/edited/removed + new questions
"add tests for PROJ-100"         → update/new/obsolete per the new round, the Execution updated
```

The two skills exchange data through files in `qa/<STORY>/` (`story-review.json`, `decisions.md`) — nothing else to do.

---

## 7. Security and principles

- **Nothing written to Jira before you approve** (comments, creating/editing tests, Test Sets/Plans/Executions).
- Tokens are only set in the session's commands, **never** written to files, reports, Projects, memory; never printed on screen.
- Source pages are read-only: Claude never logs in for you, never fills forms, never downloads files from source pages.
- No changes to Story, bug or test run statuses; no issues deleted (retired tests → the `obsolete` label). The only exception: the Test Set moving to Done after import (section 5.7).
- Every write goes through the REST tools inside the plugin (works with Jira/Xray Cloud and Server/DC), never through Claude's Jira connector (the connector is only for reading, if present).

---

## 8. Troubleshooting

| Problem | Do |
|---|---|
| Claude doesn't recognize the command / uses another skill | Call it by name with `/` + the skill name; turn off other QA skill sets with overlapping commands (section 2) |
| "qa-config.json not found" | Give the working folder path, or let Claude do the first-time setup (section 3) |
| 401 / 403 | Wrong token, missing `JIRA_EMAIL` (Cloud), or missing comment/create-issue permissions |
| Xray Cloud authentication error | Check the Client ID/Secret and the region (`xray.cloud_region`) |
| Jira unreachable from the Claude app | Jira behind a VPN → use Claude Code on your computer |
| Invalid priority (400) | Claude looks up the priorities again and fixes `jira.valid_priorities` |
| Import stopped midway | Say "run the import again" — Claude uses the `_with_keys.csv` file, no duplicates |
| Steps don't show on Execute (Server/DC) | Section 5.9 |
| People tags in the comment show as raw text | Wrong Cloud/Server syntax → check `jira.deployment` |
| Out of Figma calls / permission error | Send exported PNGs of the frames in the chat |
| No Jira token yet | Use Level 0 (section 1): Claude reviews, writes tests and exports files for you to paste the comment / import yourself |
| Windows: typing `python3` opens the Microsoft Store | Normal — Claude uses `python` or `py -3`. To turn it off: Settings › Apps › Advanced app settings › App execution aliases › turn off `python3.exe` |
| Windows: `python` isn't recognized | Install Python from python.org, tick **Add python.exe to PATH**, then reopen the terminal/Claude app |

---

## 9. Updating and uninstalling

- **Claude Code:** delete the unzipped folder (e.g. `~/tools/qa-story-xray`), unzip the new version into **exactly that path** (delete then unzip, never copy over it), then:
  ```bash
  claude plugin marketplace update qa-story-xray-marketplace
  claude plugin update qa-story-review@qa-story-xray-marketplace
  claude plugin update qa-xray-tests@qa-story-xray-marketplace
  ```
  and reopen Claude Code. Uninstall: `claude plugin uninstall <plugin>@qa-story-xray-marketplace`.
- **The Claude app:** upload the new `.plugin` files (replacing the old ones), or remove them in Customize › Plugins.
- Project data (`qa-config.json`, `qa/`, `runs/`) lives in the working folder, unaffected by updating/uninstalling the plugins.
- New versions: listed at https://storypass-qa.com/en/changelog/, downloaded at https://storypass-qa.com/en/get-started-lite/.
- **From 1.3.0 to 1.3.1:** update as above (delete the old folder then unzip, don't copy over it). The old `qa-config.json` keeps working; new optional key `standards.data_rules`.
- **From 1.2.1 to 1.3.0:** update as above (delete the old folder then unzip, don't copy over it). The old `qa-config.json` keeps working; the new keys are all optional: `design.dir` (folder holding the final HTML, default `design`), `code_repo` (read the code to ask questions when a Story is missing AC), `jira.attachments_download` (set `false` when your company's Jira blocks attachment downloads).
- **From 1.2.0 to 1.2.1:** update as above; nothing to change.
- **From 1.1.0 to 1.2.0:** update as above. The old `qa-config.json` keeps working; to give the Blocking-question label a name other than the default, add `labels.waiting_ba_blocking` (default `waiting-ba-blocking`). Reviews already posted keep their `#n` numbering; new reviews use `QA#n`. The desktop app linked to a computer: Claude copies the new tools into `<working folder>/.qa-tools/` by itself when it sees a different version.
- **From 1.0.2 to 1.1.0:** update as above. No need to edit `qa-config.json`; data in `qa/`, `runs/` carries on. The desktop app linked to a computer: Claude copies the new tools into `<working folder>/.qa-tools/` by itself when the version differs. Windows setups using WSL/Git Bash keep working; to use PowerShell directly, install Python for Windows (section 1).
- **Moving over from the Vietnamese edition of Lite:** the plugin names are the same, so only keep one installed — delete the old folder, unzip this one into the same path, run the update commands above (the Claude app: remove the old plugins, upload these). Labels and Expected lines the Vietnamese edition already wrote into Jira stay in Vietnamese and aren't read by the English edition.

---

## 10. Upgrade to the qa-kit Full kit

Lite covers what happens **before testing**: Story review, writing and importing tests. The **qa-kit Full kit** runs a Story's whole QA cycle from one chat message **"test PROJ-100"**: adding data reconciliation File ↔ DB ↔ UI, API testing, functional runs in Chrome, UI vs Figma comparison, grouping bugs into Sub-Bugs, retest, the pre-release check (staging smoke test, regression, other-page scan), the post-release check on production, Playwright automation, staging and production health checks every morning.

- Lite vs the Full kit: https://storypass-qa.com/en/get-started-lite/#upgrade
- Price and ordering: https://storypass-qa.com/en/buy/

### Moving from Lite to the Full kit

The Full kit has the `qa-story-review` and `qa-xray-tests` skills with the same names as Lite, so uninstall Lite first:

1. **Uninstall the 2 Lite plugins.** Claude Code:
   ```bash
   claude plugin uninstall qa-story-review@qa-story-xray-marketplace
   claude plugin uninstall qa-xray-tests@qa-story-xray-marketplace
   claude plugin marketplace remove qa-story-xray-marketplace   # optional
   ```
   The Claude app: remove the 2 plugins in Customize › Plugins.
2. **Install the Full kit** per the `GUIDE.md` that comes with the Full kit package (section 3).
3. **Keep your working folder** (`qa-config.json`, `qa/`, `runs/`). Run `/qa-setup` in that folder and choose **edit this config** to add what the Full kit needs (DB, Chrome, team chat…).

Tests already imported into Xray and comments on Jira stay as they are.

---

## 11. Support and terms

**Support:** email **team@storypass-qa.com**. Lite is free, so it's supported when possible, without the response time commitment of the paid plan. When reporting a problem, include:
- the command you sent and a screenshot/error message (hide tokens, passwords, internal addresses before sending);
- how you run it: Claude Code, the desktop app linked to your computer, or the web app; the operating system (Windows/macOS/Linux);
- the Jira and Xray you use: Cloud or Server/DC;
- the plugin version (Claude Code: `claude plugin list`).

**Terms** (details: https://storypass-qa.com/en/terms/):
- Free, with no time limit; for personal work and for your job at your company, including the whole team using it.
- You may edit the skills and config for your own needs.
- No reselling, no re-publishing copies of the files. To recommend it: send the link https://storypass-qa.com/en/get-started-lite/ or the official repo `storypass-qa/qa-kit-lite`.

**Feedback:** email team@storypass-qa.com — what was useful, what wasn't right. With your OK, StoryPass would like to quote 1–2 sentences (first name and role only) on the home page.

---

## 12. What's new

**1.3.1, English edition** — same changes as Lite 1.3.1 in Vietnamese:
- **Data-rules tests (optional):** set `standards.data_rules` (your team's data-rules catalog file) → when a Story adds a table/job/API, `qa-xray-tests` writes extra `[Data Rules RTxx]` tests (Step 1.5b). BE settles an exception → add a `Data Rules RTxx: …` line to `decisions.md` and say "add tests for PROJ-100".
- **Safer edits to tests waiting on the BA:** `update-tests` (SETTLE in `qa-story-review`) adds the new steps first, then removes the old ones and reads back; if a test fails it stops and prints Written / Failed / Not written, and the settle comment is not posted while any test is still unwritten.
- Updating from 1.3.0: section 9.

**1.3.0, English edition** — same changes as Lite 1.3.0 in Vietnamese:
- **Design source: Figma or final HTML.** When a Story has no Figma but the team has finalized the UI as an HTML/prototype → review and write tests against it (0 Figma calls). Both exist → Claude proposes one source, asks you 1 question, and records the choice in `decisions.md` so it isn't asked again.
- **Display standards only fill the gaps:** when the Story or design clearly states how to display something → follow it, no question, no list of deviations from the standards; only what neither says follows the standards.
- **A Story missing AC that you still want to go ahead with:** every place QA would have to guess becomes an Unclear question for the BA/PO (no AC written into the Story by QA); code is read only to ask questions. BA/Dev can't answer in time → say "settle per code QA#…" to settle on the code's behavior, clearly marked as not yet confirmed by the PO/BA.
- **Attachments:** existing files are used before downloading; Jira returns a login/2-step verification page instead of the file → stop, try no other route, ask you to send the file in the chat.
- **Test cases:** the missing `qa-data` label warning only fires when the Expected asserts figures (totals, values, comparisons), so fewer false warnings.
- Updating from 1.2.1: section 9 — the old config keeps working, the new keys are all optional.

**1.2.1, English edition**
- Fixed 5 error messages in `review_tool.py` that still contained a Vietnamese word. Skills and usage are unchanged.
- Updating from 1.2.0: section 9 — no config changes needed.

**1.2.0, English edition** — same changes as Lite 1.2.0 in Vietnamese:
- **Story review:** an "is the Story ready to test" gate before reviewing; questions numbered `QA#n` (never clashing with the Story's item/AC numbers), tagging the right person per role (BA · PO · BE · FE · Design); multi-part questions settled part by part; knows whether the Story really changed from a content hash.
- **Quick settle:** paste the BA's answers into the chat and they're settled right away, no waiting for a Jira comment; 1 settle comment for the whole round; the waiting-on-BA labels are recomputed by the tool, plus a new `waiting-ba-blocking` label for tests depending on a Blocking question.
- **Test cases:** an `AC` column + a check of which ACs have no test yet; chart/table Expected written as concrete expected strings per the display standards (if any).
- **Sturdier Xray imports:** re-runs create no duplicates (blocked even when the original CSV is used by mistake), everything is read back to verify after the import, single commands fix exactly the failing spot, a 1-row trial run the first time; `obsolete` also removes the `regression` label.
- **Test Execution creation gate:** a Blocking question still open or too many tests waiting on the BA → suggests waiting for the BA's answers before creating it (say "create it now" to create it anyway).
- Updating from 1.1.0: section 9 — no config changes needed.

**1.1.0, English edition** — same changes as Lite 1.1.0 in Vietnamese:
- **Runs natively on Windows:** no WSL or Git Bash needed — the skills' commands work in PowerShell, cmd, Git Bash, macOS and Linux. The tools print non-ASCII text correctly on Windows, read config files saved by Notepad, and pick `python`/`py -3` when `python3` is the Microsoft Store shortcut.
- **Level 0 — no token is no blocker** (section 1): review a Story from content you paste, and Claude sends the comment for you to paste; write tests and export a file for Xray › Test Case Importer to import yourself. With a token, Claude does the Jira-writing steps as before.
- Updating from 1.0.2: section 9 — no config changes needed.

**1.0.2, English edition** — the first English release of qa-kit Lite, with the same skills and tools as Lite 1.0.2 in Vietnamese. Questions, comments, test cases and reports are written in English. The `story-review.md` report ends with 1 line introducing the Full kit, and the report after creating a Test Execution has a similar line; nothing extra is written to Jira.
