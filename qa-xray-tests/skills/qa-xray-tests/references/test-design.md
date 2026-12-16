# Test case design and the CSV file (Phase 1)

Read when doing Steps 1.5–1.9 or add mode round 1. Check type labels (`qa-func`, `qa-data`, `qa-api`, `qa-ui`, `qa-manual`): the table in SKILL.md Step 1.5 — split the Expected into assertions, set the label of **every** kind that appears; `labels.use_type_labels = false` → drop these labels.

## 1. Test types to cover

Go through each AC; each AC produces tests of the types below (skip types that don't apply, never write tests just to fill a count).

| Type | Covers | Usual check type labels |
|---|---|---|
| **Happy Path** | The AC's main flow with valid data: defaults when opening the page, main actions, displayed results | `qa-func` + `qa-data` (numbers) + `qa-ui` (labels/formats) |
| **Error/Validation** | Wrong/missing input, API errors, no data → message, empty/N/A state, no crash | `qa-func`, `qa-api` |
| **Business Rules** | Business rules in the AC: how totals/%/growth are computed, Top N ordering, grouping into "Others", unit conversion, latest period | `qa-data` |
| **Edge Cases** | Boundaries: first/last period, January, 0/negative values, very large values (K/M/B suffixes), long strings, data source switch-over, switching tabs keeps/changes the period | `qa-func` + `qa-data` |
| **Permission/Security** | Permissions, plans, login/logout, guests not logged in | `qa-manual` (+ `qa-func`) |
| **Data Model** | Data structure (if the Story has it): required fields, types, constraints, API contract | `qa-api`, `qa-data` |

Writing each test:
- **Summary:** `[<Block/sub-feature>] <behavior to check>` — e.g. `[Monthly revenue chart] Choosing the 3-year period shows 36 months`.
- **Precondition:** the state before acting (logged in with the QA account, the … page open, data for period … available). The tool puts it at the start of the Action with the `[Precondition]` prefix.
- **Step:** numbered steps `1. …\n2. …`, acting on the page's controls (never changing state through URL parameters).
- **Data:** concrete data for the step (period, parameters, JSON payload, the account/plan to use — never a password).
- **Expect Result:** one assertion per line `- …` so testers check each point and check type labels follow each point. State units and date/number formats where relevant — per the Story/design source; where they say nothing, per the project's standards (`standards.display_rules`) if any — as **concrete expected strings** (see below). An open review question → last line `⚠️ Waiting on BA QA#<n> — <QA working assumption>` (§6).
- **AC:** the ACs the test covers (`AC3`, `AC3, AC5`); empty when not tied to any AC.
- **Priority:** by business impact, a value from `jira.valid_priorities`. Priority does **not** decide `Regression?`.

**Expected chart/table** (SKILL.md Step 1.1c): write the exact strings that will be seen on the page, one line per position — never "right format", "as in Figma". Where the Story/design source says nothing, follow the standards' patterns. E.g. (assuming the project's standards say: monthly axis as `MM/YYYY`, tooltip `Month MM/YYYY`, numbers with 1 decimal, `,` decimal separator, with the unit; missing cells `–`):
```
- X axis: month labels "Jan 2025" … "Dec 2025"
- Y axis has the unit line "USD billions"
- Tooltip: date line "Month: Jan 2025"; series line "Revenue: 1,234.5 USD bn"
- Table: number cell "766.2", % cell "2.6%", missing data cell "–"
```
The real forms are taken in this order: `decisions.md`/PO comments → Story/design source → standards file. A standards point marked "not settled yet" → per the file's working assumption. Format assertions → label `qa-ui`; values → `qa-data`; tooltip/legend/table behavior → `qa-func`.

**Data situations that may not exist** (a period with missing figures, a value exactly at the threshold, a period not published yet) or app features that may not exist yet: still write it if the AC requires it; `Data` states the needed condition (e.g. "needs 1 period with no figure in the source"). When run and the source + DB lack that situation → the tester writes "no data: …" on the test run, not a FAIL.

## 2. `Regression?` — examples

Criteria in SKILL.md Step 1.5 (default `yes`). Applied examples:

| Test | Regression? | Regression note |
|---|---|---|
| Choosing the 3-year period, the chart shows 36 months | yes | |
| The group shares add up to 100% | yes | |
| Tooltip shows month/value/growth (Priority Low) | yes | |
| The endpoint returns 400 when the `period` parameter is missing | yes | |
| A test with the `waiting-ba` / `waiting-ba-blocking` label | yes (the Expected is fixed after the BA answers) | |
| 2023–2025 history after the backfill matches the source file | no | one-off check: 2023–2025 history backfill |
| Period Jun 2025 matches the source file attached to the Story | no | one-off check: source file for Jun 2025 |
| A guest over the per-IP quota sees the block screen | no | needs a condition not reproducible on every build: per-IP quota |
| Chart colors/spacing match Figma | no | first-time Figma comparison only |
| The LLM-generated summary has the right tone | no | non-deterministic LLM output |
| Duplicates PROJ-125 | no | duplicate of PROJ-125 |

Signs of choosing wrong: a `no` share > 20%, or `no` concentrated on low-Priority tests.

## 3. Test Repository folder structure

Root = Feature name; level 2 = sub-features / blocks on the page; add separate folders for business rules, permissions, data when there are many tests of that type. At most 3 levels.

```
/Revenue report/Monthly revenue chart
/Revenue report/Top 10 products table
/Revenue report/Filters and periods
/Revenue report/Export
/Revenue report/Business rules
/Revenue report/Permissions
```
Example for an admin feature (API):
```
/Feature management/Add feature
/Feature management/Edit feature
/Feature management/Disable feature
/Feature management/Feature list
/Feature management/Business rules
/Feature management/Data model
```
Folders already in Xray (`python3 $T/xray_tests.py folders`) → reuse the exact names, never near-duplicate names.

## 4. CSV template and columns

```csv
"Test ID","Issue Key","AC","Summary","Precondition","Step","Data","Expect Result","Priority","Labels","Regression?","Regression note","Test Repository Path","Test Set Key","Test Plan Key"
"TC001","","AC1","<summary>","<precondition>","<step>","<data>","<expected>","High","<feature label>,qa-func,regression","yes","","/<Feature name>/<Block>","<TEST_SET_KEY>","<TEST_PLAN_KEY>"
"TC002","","AC3, AC5","<summary>","<precondition>","<step>","<data>","<expected>","Medium","<feature label>,qa-data","no","checked once: 2023–2025 history backfill","/<Feature name>/<Block>","<TEST_SET_KEY>","<TEST_PLAN_KEY>"
```

| Column | Content |
|---|---|
| `Test ID` | `TC001`, `TC002`… unique within the file |
| `Issue Key` | Empty when creating; the key when editing (the tool fills it after import) |
| `AC` | The ACs the test covers, numbered as in the Story (`AC1`, `AC3, AC5`, `3.3 AC4`); empty when not tied to any AC |
| `Summary` | Required |
| `Precondition`, `Step`, `Data`, `Expect Result` | As in §1; cells may span several lines |
| `Priority` | From `jira.valid_priorities` |
| `Labels` | Comma-separated (the tool also reads `;`): feature label + `qa-*` check type labels (if used) + `waiting-ba` / `waiting-ba-blocking` (if any) + `regression` when `Regression?` = yes |
| `Regression?` | `yes` / `no` (default `yes`) |
| `Regression note` | Required when `no`; empty when `yes` |
| `Test Repository Path` | Starts with `/` |
| `Test Set Key`, `Test Plan Key` | The real key if the Story has one; otherwise `<TEST_SET_KEY>` / `<TEST_PLAN_KEY>` |
| `Action` (add mode only) | `new` · `update` (needs Issue Key) · `obsolete` (needs Issue Key, Labels = `obsolete`) |

Label rules:
```
Regression? = yes  →  Labels = "<feature label>,<qa-*…>,regression"
Regression? = no   →  Labels = "<feature label>,<qa-*…>"            + Regression note = "<reason>"
```
E.g. `revenue,qa-func` + yes → `revenue,qa-func,regression` · `revenue,qa-func,qa-data` + no (`one-off check: 2023 backfill`) → stays `revenue,qa-func,qa-data`.

Feature label: lowercase, joined with `-`, ASCII only (e.g. `revenue`, `feature-management`); reuse the feature label already on older tests of the same area.

## 5. Writing the CSV file

Never hand-write the CSV as text. Use Python `csv` with `QUOTE_ALL`:

```python
import csv, io, os
STORY = "PROJ-100"
OUT = os.path.expanduser(f"~/QA/my-project/runs/{STORY}")   # = <WS>/runs/<STORY> (use the real <WS>)
HEADERS = ["Test ID","Issue Key","AC","Summary","Precondition","Step","Data","Expect Result","Priority","Labels",
           "Regression?","Regression note","Test Repository Path","Test Set Key","Test Plan Key"]
rows = [
  ["TC001","","AC1","[Monthly revenue chart] Shows the latest 12 months by default",
   "Logged in with the QA account, the Revenue report page open",
   "1. Open the page\n2. Look at the monthly revenue chart",
   "",
   "- The Monthly tab is selected by default\n- The X axis has 12 months, the last month = the latest period\n- X axis labels like \"Jan 2025\" (per the display standards)",
   "High","revenue,qa-func,qa-data,qa-ui,regression","yes","",
   "/Revenue report/Monthly revenue chart","<TEST_SET_KEY>","<TEST_PLAN_KEY>"],
  # ...
]
buf = io.StringIO()
w = csv.writer(buf, quoting=csv.QUOTE_ALL)
w.writerow(HEADERS); w.writerows(rows)
os.makedirs(OUT, exist_ok=True)
with open(f"{OUT}/{STORY}_test_cases.csv", "w", encoding="utf-8", newline="") as f:
    f.write(buf.getvalue())
```
After writing: `python3 $T/xray_tests.py validate "$OUT/PROJ-100_test_cases.csv"` (SKILL.md Step 1.9). Also check yourself that `Test ID` is never empty/duplicated and the **AC coverage** (the tool already warns about rows without check type labels; `validate` only counts tests per `AC` cell, it doesn't know the Story's ACs):
```python
import csv, collections, re
rows = list(csv.DictReader(open(f"{OUT}/{STORY}_test_cases.csv", encoding="utf-8")))
ids = collections.Counter(r["Test ID"] for r in rows)
print("Bad Test IDs:", [r["Test ID"] for r in rows if not r["Test ID"].startswith("TC")] + [k for k, v in ids.items() if v > 1])
STORY_ACS = ["AC1", "AC2", "AC3"]   # the AC list read in Step 1.1, written exactly as in the AC column
covered = {a.strip() for r in rows if r.get("Action", "") != "obsolete"
           for a in re.split(r"[,;]", r.get("AC", "")) if a.strip()}
missing = [a for a in STORY_ACS if a not in covered]
print("ACs without tests: " + (", ".join(missing) if missing else "none"))
```
An AC without tests → write more tests, or keep it and give the reason in the stop report (e.g. "AC7 — Expected cannot be written yet, waiting on QA#2 (Blocking)").

## 6. Writing "Waiting on BA" tests

Review item `QA#3` (Unclear) still open, `assume` = "Following Figma for now: months without data show a gap":
- Expected: `- Months without data show a gap, no 0 bar drawn\n⚠️ Waiting on BA QA#3 — following Figma for now: months without data are left empty`
- Labels add `waiting-ba`. `Regression?` is still decided by the criteria (usually `yes`).
- Old review (`numbering: "plain"`) → `⚠️ Waiting on BA #3 — …`; the tool reads both forms.
- Questions with parts: a test only depending on part b of `QA#4` → `⚠️ Waiting on BA QA#4b — <assume of part b>`; depending on several questions → `⚠️ Waiting on BA QA#2, QA#5 — …`.
- A **Blocking** question (`blocking`): Labels also get `waiting-ba-blocking` (together with `waiting-ba`) — testers don't check the part depending on that question (leave it BLOCKED "Waiting on BA QA#n (Blocking question)"), the rest is checked as usual. A Blocking item whose `assume` says "stays BLOCKED": Expected per the original requirement + the line `⚠️ Waiting on BA QA#n — Expected can't be written yet, stays BLOCKED`.
- Never remove the labels by hand: `qa-story-review` SETTLE mode (if installed) edits the Expected and recomputes both labels itself (`update-tests --review`); without that plugin → SKILL.md › Add mode.
