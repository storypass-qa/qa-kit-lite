# Xray reference for /qa-xray-tests

## 1. Step → tool command

Every command runs after `cd "$WS"`, tools in `$T` (`references/setup.md` §3; Windows PowerShell/cmd: write commands per §3b); tokens per setup.md §4.

| Step | Job | Command |
|---|---|---|
| 1.1 | Read the Story + links + comments | `jira_rest.py get <STORY> summary description status priority labels issuetype issuelinks attachment comment -o story.json` · `jira_rest.py linked <STORY>` |
| 1.9 / 2.0 | Check the CSV (`--fix` adds the `regression` label to yes rows; prints check type labels, Regression, `Waiting on BA k/N (x%) · Blocking questions m`, tests per `AC`; check type label / `waiting-ba` warnings) — offline | `xray_tests.py validate <csv> [--fix -o <csv>] [--strict]` |
| Level 0 | A file for Xray › Test Case Importer (the user imports it, no token needed) | `xray_tests.py importer-csv <csv> -o <STORY>_xray_importer.csv` |
| 2.0b | Test Set/Plan (reuse or create + `Tests` link → Story), replace placeholders, folders | `xray_tests.py setup --story K --name "<Feature name>" --short "<Short Story name>" --csv in.csv -o out.csv [--set K] [--plan K] [--no-plan] [--dry-run]` |
| 2.0b | Create 1 folder path (every missing level) | `xray_tests.py folders --ensure "/A/B" [--project KEY] [--dry-run]` |
| 2.1–2.7 | Create/edit tests + steps (replaced when different from the CSV) + labels (add only) + priority + folder; obsolete (+`obsolete`, −`regression`); Test Set (→ Done) + Test Plan; `--exec`: add new tests / remove obsolete tests from the Execution; verifies itself at the end | `xray_tests.py import <csv> [-o <csv>_with_keys.csv] [--exec K] [--no-set-done] [--remove-regression-no] [--keys-from <with_keys.csv>] [--no-verify] [--dry-run]` |
| Single steps | For tests that have keys (same CSV, filtered with `--only TC001,PROJ-123`): steps · labels + priority · add to Set/Plan/Execution · folder · read back to check | `xray_tests.py steps <csv> [--only …] [--dry-run]` · `labels <csv> [--only …] [--remove-regression-no] [--dry-run]` · `add <csv> [--exec K] [--targets set,plan,exec] [--no-set-done] [--only …] [--dry-run]` · `folders <csv> [--only …] [--dry-run]` · `verify <csv> [--exec K] [--remove-regression-no] [--only …]` |
| 2.8 | Read everything back (labels, priority, summary, steps, Set/Plan/Execution) | `xray_tests.py verify <csv with_keys> [--exec K]` |
| 2.8 | Check the Test Set | `jira_rest.py xray-tests set K --not-label obsolete` |
| 2.8 | Check steps | `jira_rest.py xray-steps <TEST>` |
| 2.8 | Folder tree + number of tests | `xray_tests.py folders [--project KEY]` or `jira_rest.py xray-folders [KEY]` |
| 3.0 | Execution creation gate: tests waiting on BA / Blocking questions | `xray_tests.py validate <csv with_keys>` (the `Waiting on BA` line) or `jira_rest.py xray-tests set K --label waiting-ba` · `--label waiting-ba-blocking` |
| 3.1–3.4 | Execution + Story link + attach to the Test Plan + add tests (reminds about the gate, not blocking; an Execution with the same name exists → stops, `--force` to create anyway) | `xray_tests.py exec-create --story K --name "…" --short "…" --round "Round 1" [--env …] [--version …] [--assignee me\|<name/email>] [--plan K] [--set K] (--tests-from <csv> \| --tests K1,K2 \| --from-set K) [--dry-run] [--force]` |
| 3.5 | Check the Execution (each test run's status) | `jira_rest.py xray-runs <EXEC> -o runs.json` |
| Single fix | Add/remove tests from a Set/Plan/Execution; attach an Execution to a Plan (reads back to check, exit 1 if missing/left over) | `jira_rest.py xray-add\|xray-remove [set\|plan\|exec\|plan-exec] <KEY> <T…>` (no kind = `exec`) · `jira_rest.py xray-plan-exec <PLAN> <EXEC…>` |
| Single fix | Put tests into a folder (creates the folder if missing) | `jira_rest.py xray-folder "<path>" <T…> [--project KEY]` |
| Single fix | Link | `jira_rest.py link "<jira.link_types.tests>" <INWARD> <STORY>` |
| Single fix | Change status (by name, not id) | `jira_rest.py transitions <K>` → `jira_rest.py transition <K> "<jira.statuses.done>"` |
| Single fix | Labels/fields | `jira_rest.py update <K> body.json` — add only: `{"update": {"labels": [{"add": "regression"}]}}` |
| Add mode | Existing tests (+ steps, the Waiting on BA QA#n numbers, `waiting_ba_blocking`) | `jira_rest.py xray-tests set\|exec <KEY> --steps -o tests.json` |
| Add mode | One test's test run (status, steps in the run) | `jira_rest.py xray-run <EXEC> <TEST>` |
| Lookup | Valid priorities / link types / issue types / statuses | `jira_rest.py priorities` · `link-types` · `project [KEY]` · `statuses [KEY]` |
| Connection | Jira + Xray + issue types | `jira_rest.py check` |

Exit codes of `xray_tests.py`: 0 done (warnings possible) · 1 there is a "⚠️ Needs handling" section — write errors or verify differences (the rest was written) · 2 invalid CSV (`validate`) · 3 stopped to avoid duplicates (a `_with_keys.csv` exists but the original CSV was rerun → run with the `_with_keys` file or `--keys-from`). `jira_rest.py`: 1 = HTTP/network error/missing token, or a test that could not be added/removed.

## 2. CSV → Test issue mapping

| CSV column | Written to | Shown in |
|---|---|---|
| `Summary` | `summary` | Issue title |
| `Precondition` | Start of the Xray step Action: `[Precondition] <…>` + blank line; and the `description`: `*Precondition:* <…>` | The **Action** column of the Execute screen; the issue description |
| `Step` | Xray step Action (after the Precondition) | **Action** column |
| `Data` | Xray step Data | **Data** column |
| `Expect Result` | Xray step Expected Result | **Expected Result** column |
| `Regression?` = no + `Regression note` | Last line of the `description`: `*Regression:* no — <reason>` | Issue description (the only place the reason is kept) |
| `Labels` | `labels` (create: exactly the column; edit: add only) | Labels |
| `Priority` | `priority` | Priority |
| `Test Repository Path` | Test Repository folder | Test Repository |
| `Test Set Key` / `Test Plan Key` | Test added to the Test Set / Test Plan through Xray | Test Set / Test Plan |

Each test = **1 Xray step**. Never put Step/Data/Expected into the `description` — the Execute screen doesn't read the `description`. Xray has no separate Precondition cell on the Execute screen, so it goes at the start of the Action where the tester sees it right away.
Editing a test (`update`): steps identical to the CSV → untouched; different → all deleted and written again → re-runs create no duplicate steps; the tool checks the steps after writing. The `AC` column is only used for the AC coverage check (not written to Jira).

## 3. Xray Server/DC — Screen Scheme (once per project, needs a Jira Admin)

Signs: opening a Test shows *"Xray Custom Fields Not Configured — This section cannot be displayed…"*; steps don't show on the Execute screen even when added through the API; the Execution has no Execute button.

Fix: Jira Administration › Issues › **Issue type screen schemes** › the project's scheme › **Associate an issue type with a screen scheme**, one by one:

| Issue Type | Screen Scheme |
|---|---|
| Test | Default Xray Test Screen Scheme |
| Test Execution | Default Xray Test Execution Screen Scheme |
| Test Plan | Default Xray Test Plan Screen Scheme |
| Test Set | Default Xray Test Set Screen Scheme |
| Pre-Condition | Default Xray Pre-Condition Screen Scheme |

Once per project; after that every Test of the project shows correctly. Xray Cloud has no such step.

## 4. Standard link structure and why tests are not linked to the Story one by one

```
PROJ-101 (Test Set)       →[Tests]→ PROJ-100   see the test cases
PROJ-102 (Test Plan)      →[Tests]→ PROJ-100   see the test cases + pass rate
PROJ-150 (Test Execution) →[Tests]→ PROJ-100   see the results
PROJ-150 ──[attached through Xray, not an issue link]──► PROJ-102
```
- Linking each Test → Story creates dozens of links in the Story's **Issue Links** section (30 tests = 30+ links), hard to read. The Story only needs the 3 links above.
- Don't link Test Set → Test Plan (redundant: the tests are already in both).
- An Execution attached to a Test Plan with an issue link isn't seen by the Test Plan → attach it through Xray (`exec-create --plan` or `jira_rest.py xray-add plan-exec <PLAN> <EXEC>`).

| To see | Go to |
|---|---|
| The Story's test case list | The Test Set or Test Plan in the Story's Issue Links |
| PASS/FAIL per test | Test Execution |
| Overall pass rate | Test Plan (Test Plan Status / Overall Execution Status) |

## 5. Labels and sample JQL

Labels (renamed in `labels.*`):
- Feature label (lowercase, no accents, joined with `-`).
- Check type labels `qa-func` `qa-data` `qa-api` `qa-ui` `qa-manual` (SKILL.md Step 1.5; turned off with `labels.use_type_labels = false`).
- `waiting-ba` (`labels.waiting_ba`): tests written per the QA working assumption, the Expected has a `⚠️ Waiting on BA QA#n — …` line; removed when the BA answers and the test has been fixed.
- `waiting-ba-blocking` (`labels.waiting_ba_blocking`): an open Blocking question — always together with `waiting-ba`; used by the Execution creation gate.
- `regression`: tests in the suite re-run on every build (Step 1.5 criteria, default yes).
- `obsolete`: tests no longer used (not deleted, removed from the running Execution, `regression` removed).

The CSV `Labels` column is comma-separated (the tool also accepts `;`). Create → labels = exactly the Labels column; edit → only **adds** labels, keeps labels others set (e.g. `waiting-ba-blocking` set by `qa-story-review`); obsolete → adds `obsolete`, removes `regression`.

JQL (use `labels =`, not `text ~`; not the normal search box):
```jql
project = PROJ AND issuetype = Test AND labels = "regression"
project = PROJ AND issuetype = Test AND labels = "regression" AND status = "To Do"
project = PROJ AND issuetype = Test AND labels IN ("regression", "revenue")
project = PROJ AND issuetype = Test AND labels = "regression" AND issue in linkedIssues("PROJ-100")
```
Tests of a Test Set / Execution by label — use the tool (works on Cloud and Server; the `testSetTests()`/`testExecutionTests()` JQL is only reliable on Server/DC):
```bash
python3 $T/jira_rest.py xray-tests set PROJ-101 --label waiting-ba    # tests waiting for the BA to answer a review question
python3 $T/jira_rest.py xray-tests set PROJ-101 --label waiting-ba-blocking   # tests depending on an open Blocking question (Execution creation gate)
python3 $T/jira_rest.py xray-tests set PROJ-101 --label qa-manual     # work a person must check (permissions, plans, language…)
python3 $T/jira_rest.py xray-tests exec PROJ-150 --label qa-func      # the behavior part of an Execution
```
Steps too: add `--steps -o tests.json`. The Execution's test run statuses: `python3 $T/jira_rest.py xray-runs PROJ-150`.
Run JQL with the tool: `python3 $T/jira_rest.py search '<JQL>' --fields summary,labels,status --all` (paginates on its own; or `--limit N [--start N]`).

**`no` tests already in Jira** (reviewed when the Story is done, before preparing the regression suite, or when the user asks):
```bash
python3 $T/jira_rest.py xray-tests set PROJ-101 --not-label regression --not-label obsolete
```
(Whole project: `project = PROJ AND issuetype = Test AND labels != "regression" AND labels != "obsolete"`.) The reason is in the `*Regression:* no — …` line of the description; no such line = a test created before the criteria existed, no reason yet → review it per SKILL.md Step 1.5. Re-labelling after the user's OK: only add the label (`jira_rest.py update <T> body.json` with `{"update": {"labels": [{"add": "regression"}]}}`) and delete the `*Regression:* no` line from the description (read the description with `jira_rest.py get <T> description`, write it back with `{"fields": {"description": "<copy without the line>"}}`).

## 6. Test run statuses

| Standard name (tools/skills) | Meaning | Xray Cloud name |
|---|---|---|
| `TODO` | Not run yet (default when added to an Execution) | TO DO |
| `EXECUTING` | Running | EXECUTING |
| `PASS` | Passed | PASSED |
| `FAIL` | Failed | FAILED |
| `BLOCKED` | Blocked by another issue / couldn't be checked (e.g. the part depending on a Blocking question — "Waiting on BA QA#n (Blocking question)") | BLOCKED |
| `ABORTED` | Cancelled / can't be tested (the source + DB lack the test's situation, or the app lacks the feature — the tester writes the reason) | ABORTED |

The tool converts standard ↔ Cloud names; a project with other names → `xray.status_names` (e.g. `{"PASS": "OK"}`).
This skill never writes test run statuses — testers record them in Xray (the Execute screen). A quick look at every test's status in an Execution: `jira_rest.py xray-runs <EXEC>`.

## 7. Common HTTP codes (in the errors the tools print)

| Code | Meaning |
|---|---|
| 200/201/204 | Success |
| 400 | Malformed body, priority/issue type/link type not in the project, a field not on the create-issue screen |
| 401/403 | Wrong token (Cloud: missing `JIRA_EMAIL`, wrong Xray API key) or no permission |
| 404 | Issue/Test Set/Plan doesn't exist, wrong key, or Xray not installed for the project |
| 405 | Wrong HTTP method (a tool bug — tell the tool maintainer) |
| 429 | Too fast — the tool waits for `Retry-After` and retries |
| No code (network error) | The tool retries 3 times; still failing → report it to the user verbatim. A **create** command (POST issue/comment) sent and failed midway → don't resend right away: JQL `project = <KEY> AND created >= -15m` to see whether it was created (the tool only resends a POST by itself when it never connected) |

## 8. A safe first run

Use it when no real `xray_tests.py import` run has succeeded on the project's Jira/Xray yet, or after a big tool update:
1. Read only: `jira_rest.py check`, `jira_rest.py xray-folders [KEY]`, `jira_rest.py search 'project = <KEY> AND issuetype = "<xray.test_set_issue_type>"' --limit 3` → the token is right, the folder tree can be read.
2. `validate` → `import … --dry-run` → read the list of actions.
3. Split **1 row** (keeping `Test ID`) into `one.csv` → `import one.csv` (no `--exec` yet) → verify all ✅; open the test in Xray to see Action/Data/Expected, folder, Test Set.
4. The whole file: `import <csv> --keys-from one_with_keys.csv` (the row already created takes the update path, no duplicates).

Write the result (passed / failing command + the exact error) into the final report and 1 line of the workspace `qa/<STORY>/log.md`; a tool bug (not the project's Jira/Xray configuration) → report it to StoryPass (team@storypass-qa.com).
