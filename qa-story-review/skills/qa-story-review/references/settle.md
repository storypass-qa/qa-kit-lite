# SETTLE mode — matching answers, editing tests waiting on the BA

_Read with: SKILL.md (Preparation, the `review.json` schema, Principles). Used when the user says "BA answered PROJ-100", "settle the review PROJ-100", or pastes the BA/PO/Dev answers into the chat._

Every answer of one round (Jira comments + pasted in the chat) → **1** settle comment + **1** run of `update-tests`. Nothing written to Jira before C4.

## C1 — Load and read the answers

- `review.json`: the `$R` copy, or the workspace `qa/<STORY>/story-review.json` (copied to `$R`). None → tell the user there's no review of this Story yet, suggest `review <STORY>`.
- **Answers the user pasted in the chat:** SETTLE input right away, no waiting for a Jira comment; the source is written as `pasted by the user in chat <YYYY-MM-DD hh:mm>` (message time). Still read Jira as below so no other answer is missed.
- `python3 $T/jira_rest.py get <STORY> description updated issuelinks subtasks comment -o $R/story.json` (or the Jira MCP).
- Take the comments **after** the last review comment (`review.json › comments[-1].date` vs each comment's `created`).
- Has the Story been edited: fetch `$R/issue.json` the same way as when the hash was written (SKILL.md › Preparation step 5) → `python3 $T/review_tool.py story-hash $R/issue.json --check $R/review.json`:
  - exit 3 → read the edited part too. The change is only answers to the questions → write the hash again at C5 step 5; other changes (AC added/edited beyond the questions) → do **not** write the hash, tell the user a new REVIEW round is needed.
  - exit 4 → compare `updated` with `story_snapshot.updated` as before.

## C2 — Match answers to questions

- `QA#n` or `#n` written (parts: `QA#3b`, `QA#3 (b)`) → match directly.
- Without numbers → match by content. Not sure → put it in the approval message for the user to choose.
- Every answer of the round goes into `$R/answers.json`:
  ```json
  {"source": "pasted by the user in chat 2026-01-15 15:20",
   "answers": [{"ref": "QA#1", "answer": "Use source A, settled at 17:00", "answered_by": "<username> (BE)"},
               {"ref": "QA#2a", "answer": "The tooltip has no % line", "answered_by": "<username> (BA)", "changes_tests": true},
               {"ref": "QA#4", "status": "open", "note": "BE: waiting for Design to draw the error state"}]}
  ```
  - Clear answer → `answer` (summary, with a short verbatim quote), `answered_by` (username + role).
  - Answer differs from `assume` → add `"changes_tests": true`.
  - "Later", "don't know yet" → `"status": "open"` + `note`.
  - A question with `parts`: answer per part (`QA#2a`); 1 answer for the whole question → `"all_parts": true`. A partial answer → that part is settled, the question stays open with the remaining parts.
  - A question replaced by another one → `"status": "dropped"` + `answer` (e.g. "replaced by QA#16").
  - Answers from 2 sources (Jira comments + pasted in the chat) → 2 files, each with its own `source`.
- An answer that raises a new issue → add a new item (`round` + 1, with `ask`) → `number` → `validate` (done **before** `resolve`; the new question goes into the 🆕 section of the settle comment).
- The BA edited the Story instead of answering → counts as an answer, quote the edited part; update `story_snapshot`.
- **User clearly says "settle by code"** (BA/Dev didn't answer in time): each `answer` = the code behavior (file + line), `answered_by` = `QA by code <commit> (user assigned dd/mm)`, `source` = `code <commit> + user settled in chat dd/mm hh:mm`; `changes_tests` as usual. The C4 approval message reminds in 1 sentence: tests written from code only catch regressions, not wrong requirements — PO/BA should still confirm afterwards. User only says "proceed anyway"/"continue" → **not** this command.
- Answers clarifying anything else → add to `facts`.
- Settle (the file copy command follows the session's shell — setup.md §3b):
  ```bash
  python3 -c "import shutil; shutil.copy('$R/review.json', '$R/review.before.json')"
  python3 $T/review_tool.py resolve $R/review.json $R/answers.json -o $R/followup.txt      # [--source "…"] [--dry-run]
  ```
  Two answer files → run them one after the other; the `followup.txt` of the last run has every question/part not announced yet. The command only writes local files; ERROR → nothing written, fix `answers.json`. The user edits at C4 → copy `review.before.json` back, edit `answers.json`, run again.

## C3 — Affected tests and bugs (only when the project uses Xray and the Story already has tests)

1. **The Story's Test Set:** `python3 $T/jira_rest.py linked <STORY>` → the Test Sets / Test Plans / Test Executions / Bugs attached to the Story. Several Test Sets → join them with commas. No Test Set although the user says tests exist → ask the user for the Test Set key. The project doesn't use Xray (`linked` has no Test Set) → skip steps 2–4, list the questions with `changes_tests` in the final report for testers to fix the tests themselves.
2. Tests waiting on the BA (labels `labels.waiting_ba` / `labels.waiting_ba_blocking`, default `waiting-ba` / `waiting-ba-blocking`; steps, the question numbers mentioned `refs`, parts `part_refs`; reads both `Waiting on BA #n` of old reviews and `Waiting on BA QA#n`):
   ```bash
   python3 $T/review_tool.py pending-tests <TESTSET>[,<TESTSET>] -o $R/pending.json
   ```
3. For tests whose `refs`/`part_refs` include a question/part just settled:
   - The answer **matches** `assume` → only delete the "⚠️ Waiting on BA QA#n…" line of that question/part.
   - Settled-by-code answer (`answered_by` contains "QA by code") → replace the line "⚠️ Waiting on BA QA#n…" with the source line `(by code <commit>, not yet confirmed by PO/BA — QA#n)` (same whether it matches `assume` or not), so the test doesn't look approved by BA.
   - The answer **differs** → edit the Summary/Step/Expected per the answer.
   - A part still open (a `parts` question just partly answered) → do **not** edit that part, keep the Waiting on BA line (the tool blocks it: `❌ … this question/part is still open`).
   - Write `$R/edits.json` with the test's **full steps** (`update-tests` adds the new steps first, then deletes the old ones; `--dry-run` needs a token) + `resolves`:
     ```json
     [{"key": "PROJ-121", "summary": "…", "steps": [{"step": "…", "data": "…", "result": "…"}], "resolves": ["QA#3", "QA#5a"]}]
     ```
   - Labels are never written by hand: `update-tests --review` computes them — a Blocking question still open → `waiting-ba` + `waiting-ba-blocking`; only Unclear questions open → `waiting-ba`, `waiting-ba-blocking` removed; no open question/part left → both removed.
   - A test with a waiting-on-BA label but empty `refs` (written before any review, the Expected says `⚠️ Needs BA confirmation — …`) → match it with the question just settled by content; it matches → edit as above.
   - A test without a waiting-on-BA label whose Expected states exactly the point just settled differently from `assume` (search by content: `jira_rest.py xray-tests set <TESTSET> --steps -o $R/set-tests.json`) → edit as above.
4. **Tests already run on the old reading.** The Story has an Execution (in `linked`; several → the latest not Done, say which one was picked) → `python3 $T/jira_rest.py xray-runs <EXEC> -o $R/runs-<EXEC>.json`. Tests whose Expected changes (the answer **differs** from `assume`) and whose test run already has a result (not `TODO`) → write the root-level `rerun_tests` entry in `review.json`:
   ```json
   "rerun_tests": [{"test": "PROJ-121", "refs": [3], "reason": "QA#3 changes the unit from millions → billions", "exec": "PROJ-150",
                    "run_status": "PASS", "date": "2026-01-20", "done": false}]
   ```
   The answer is the same as `assume` → don't add it (the old result is still correct). The skill **never** changes test run statuses — testers re-run per the new Expected and update Xray.
   **Steps in test runs keep the old version:** editing a Test doesn't change the steps of test runs already in an Execution (Xray copies the steps when the run is created). Default *leave it* (testers follow the Test's new version); to *reset the run* the user does it in Xray (the run's result is deleted).
5. **Open bugs based on the old reading.** The Story's bugs that aren't Done (in `linked`, Bug group; or search further):
   ```bash
   python3 $T/jira_rest.py search '(parent = <STORY> OR issue in linkedIssues(<STORY>)) AND issuetype in ("<jira.bug_issue_types>") AND statusCategory != Done' \
     --fields summary,status,description -o $R/bugs.json
   ```
   For each question just settled **differently** from `assume`: a bug reporting exactly the point the BA just settled that, under the new answer, **is no longer a bug** (or is a bug in a different way) → suggest 1 short comment on that bug: `Per BA answer QA#n on <STORY>: <1-sentence answer> → <suggestion: close / rewrite the description / keep>`. Never change its status, never edit the bug description.

No tests yet → skip C3. `facts` + `answer` are used when writing tests.

## C4 — One approval

Preview (only writes files in `$R`, nothing written to Jira yet):
```bash
python3 $T/review_tool.py update-tests $R/edits.json --review $R/review.json --pending $R/pending.json --sync-labels --dry-run
```

Send 1 message, with:
- Table: `QA#n` (part `QA#na`) → answer → source (Jira comment / pasted by the user in chat dd/mm hh:mm / code <commit> + user settled dd/mm) → conclusion (✅ settled / ⏳ still open — remaining parts / 🆕 new question).
- Tests to edit: `PROJ-121` Expected before → after, 1 line per test; labels to add/remove; tests of open parts unchanged.
- Tests to re-run (`rerun_tests`): `PROJ-121` — currently `PASS` in `PROJ-150` — reason.
- Suggested bug comments (C3 step 5): `PROJ-210` — 1-line content.
- The `followup.txt` content printed by `resolve` — **1** comment for every question/part settled in the round, with the ⏳ still open and 🆕 new question sections.
- The Jira token (and the Xray Cloud API key when editing tests on Xray Cloud), if missing.

Question: *"Edit the tests, post the settle comment (and the bug comments) as above? Write which items to drop, if any."*

## C5 — Write (after the user agrees)

1. **Edit the tests — 1 run for every test of the round** (`--sync-labels` also cleans the labels of tests whose Expected needs no edit, e.g. tests attached to an ASK MORE question just settled):
   ```bash
   python3 $T/review_tool.py update-tests $R/edits.json --review $R/review.json --pending $R/pending.json --sync-labels
   ```
   Exit 2 = some test was edited per a question/part still open → that test is not written, list it; other errors (exit 1) → list them for the user to fix by hand, still do the later steps. Check 1 edited test: `jira_rest.py xray-steps <T>` → the new steps, no settled "Waiting on BA QA#n" line left; `jira_rest.py get <T> labels` → labels exactly as in the preview.
2. `python3 $T/review_tool.py post <STORY> $R/followup.txt --review $R/review.json --kind followup` (marks the questions/parts in the ✅ section `announced`, the 🆕 questions `posted`).
3. Comments on the bugs the user chose: write `$R/bug-<KEY>.txt` → `python3 $T/jira_rest.py comment <KEY> $R/bug-<KEY>.txt`.
4. Append the questions just settled to the workspace `qa/<STORY>/decisions.md` (date · topic · BA answer QA#n · who settled — a settled-by-code answer is written as `QA by code <commit>, user assigned dd/mm — not yet confirmed by PO/BA` · source: Jira comment / pasted by the user in chat · affected tests; the newest line on the same topic wins; no file yet → create it from `templates/decisions.example.md`). Tests with old run steps (C3 step 4) → 1 line in the **Test notes** section.
5. The Story changed only because of the answers (C1) → `story-hash $R/issue.json --update $R/review.json`. `md` again → write the workspace `qa/<STORY>/story-review.md` (with the **Tests to re-run** section from `rerun_tests`) + `qa/<STORY>/story-review.json`. Append 1 line to the workspace `qa/<STORY>/log.md`: settle date · settled / still open · tests edited · tests to re-run.
6. Final report: settled a · still open b (including questions with unanswered parts) · new questions c · tests edited d · tests to re-run e (list) · bugs commented f.

A tester finishes re-running a test in `rerun_tests` (the user says so) → set `done: true` + `done_date` in the workspace `story-review.json`, `md` again.

## C — Level 0 (no token)

No token, no Jira MCP (setup.md › Usage levels): SETTLE still works with the answers the user pastes into the chat.
- C1: skip reading Jira and `story-hash`; the answers + any Story parts the BA edited = what the user pasted (write `source` as in C1).
- C2: as usual (`resolve` only writes local files).
- C3: Xray cannot be read. The Story already has tests (the user confirms) → use the CSV from `qa-xray-tests` in `<WS>/runs/<STORY>/` (`<STORY>_test_cases_with_keys.csv`, otherwise `<STORY>_test_cases.csv`), or ask the user to paste/export the tests with a waiting-on-BA label. Write `$R/edits.json` as in C3 step 3 → `python3 $T/review_tool.py update-tests $R/edits.json --dry-run` (no token needed) → send the user the edit table (test · Summary/Step/Expected before → after · labels) to edit in Xray themselves.
- C5: send `followup.txt` for the user to paste (as in SKILL.md › R6 — Level 0) → `python3 $T/review_tool.py posted $R/followup.txt --review $R/review.json --kind followup --note "pasted by hand YYYY-MM-DD"` (marks `announced`/`posted` like `post`) → C5 steps 4–6 as usual (the final report says "pasted by the user, tests edited by hand").

## SETTLE-specific issues

| Situation | Do |
|---|---|
| `resolve` ERROR | Nothing written; fix `answers.json` (wrong ref, a question with parts lacking `all_parts`, missing `answer`) then run again |
| `update-tests` exit 2 | A test edited per a question/part still open — drop it from `edits.json` or wait for the answer; the other tests were written |
| `update-tests` fails (exit 1) | The tool stops at the first failing test and prints Written / Failed / Not written. Fix the cause (or the user fixes the failing test by hand) then run again for Failed + Not written **before** C5; don't post the settling comment while tests remain Not written |
| `pending-tests` / `update-tests` Xray errors (401, authenticate) | Xray Cloud: check `XRAY_CLIENT_ID`/`XRAY_CLIENT_SECRET`, `xray.cloud_region`; Server/DC: check the Xray add-on (`jira_rest.py check`) |
