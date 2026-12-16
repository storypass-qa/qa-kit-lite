#!/usr/bin/env python3
"""xray_tests.py — creates/edits Xray test cases from CSV and creates Test Executions. Works with Xray Server/DC and Xray Cloud.
Replaces the long curl snippets in the /qa-xray-tests skill. Standard library only.

Standard CSV (qa-xray-tests › Phase 1), columns:
  Test ID, Issue Key, Summary, Precondition, Step, Data, Expect Result, Priority, Labels, Regression?, Regression note,
  Test Repository Path, Test Set Key, Test Plan Key [, Action] [, AC]   (Action: new | update | obsolete — add mode)
  ("Expected Result" is read as "Expect Result")

  python3 xray_tests.py validate <csv> [--fix -o fixed.csv] [--strict]
        # Step 2.0: columns, one project, Summary (≤ 255), valid Priority, Issue Key/Action (no duplicate keys), labels without
        #   spaces, Test Repository Path starting with '/', check type labels, Regression? ↔ label. Warnings (not blocking):
        #   Expected mentions format/color/unit but lacks the UI label; asserts numbers (total, value, matches DB/API, A ≥ B,
        #   calculation; %/YoY/Top N/total/value only when in the same clause as a comparison) but lacks the DATA label — skips URLs,
        #   `code`, text in quotes (chart/block names), "≥ 2 funds" is a count (when check type labels are used);
        #   "Waiting on BA …" ↔ the waiting-on-BA labels (labels.waiting_ba / labels.waiting_ba_blocking); share of tests waiting on the BA (Execution gate); AC column coverage
  python3 xray_tests.py setup --story PROJ-100 --name "<Feature name>" --short "<Short Story name>" --csv in.csv -o out.csv
        [--set PROJ-101] [--plan PROJ-102] [--no-plan] [--dry-run]
        # Step 2.0b: Story has no Test Set/Plan → create + link "Tests" to the Story; replace the placeholders <TEST_SET_KEY>/<TEST_PLAN_KEY>;
        #            create missing Test Repository folders (no duplicates)
  python3 xray_tests.py import <csv> [-o <csv>_with_keys.csv] [--exec PROJ-150] [--no-set-done] [--remove-regression-no]
        [--keys-from <with_keys.csv>] [--no-verify] [--force-new] [--dry-run]
        # Steps 2.1–2.7: creates new tests (with steps, labels, priority, folder), edits tests with an Issue Key (steps replaced only when they differ from the CSV),
        #   obsolete (+ obsolete label, regression label removed); labels are only ever added (never overwrites labels other skills set);
        #   writes the Issue Key into the -o file RIGHT after each test → rerunning with that file creates no duplicates; rerunning with the original CSV when
        #   the -o file / <csv>_with_keys.csv already has keys for those very rows (or another *_with_keys.csv in the same folder has the same
        #   Test ID + Summary), or the row's Test Set already has a test with the same Summary → stops, exit 3 (use that file, --keys-from
        #   to merge keys by Test ID, or --force-new if you are sure to create new ones);
        #   connection lost / 401 / 403 while creating → stops right away (check Jira whether it was created);
        #   adds to the Test Set (then moves the Test Set to Done if possible) + Test Plan;
        #   --exec: adds new tests to the Execution in use, removes obsolete tests from it (add mode);
        #   --remove-regression-no: an edited row with Regression? = no → removes the regression label (when the user agrees);
        #   verifies itself at the end of the pass (reads back labels/priority/summary/steps + Set/Plan/Execution members); --dry-run prints every action
  python3 xray_tests.py steps  <csv> [--only TC001,PROJ-123] [--dry-run]                      # replaces steps (only when they differ from the CSV)
  python3 xray_tests.py labels <csv> [--only …] [--remove-regression-no] [--dry-run]          # labels (add only) + priority
  python3 xray_tests.py add    <csv> [--exec PROJ-150] [--targets set,plan,exec] [--no-set-done] [--only …] [--dry-run]
  python3 xray_tests.py verify <csv> [--exec PROJ-150] [--remove-regression-no] [--only …]    # reads back, exit 1 if it differs from the CSV
  python3 xray_tests.py exec-create --story PROJ-100 --name "<Feature name>" --short "<Short Story name>" --round "Round 1"
        [--env Staging] [--version "Sprint 10"] [--assignee me|<name/email>] [--plan PROJ-102] [--set PROJ-101]
        (--tests-from <csv> | --tests K1,K2 | --from-set PROJ-101) [--dry-run]
        # Phase 3: creates the Test Execution, links "Tests" → Story, attaches it to the Test Plan, adds the tests; reminds about the Execution creation gate while
        #   tests still have a Blocking question (labels.waiting_ba_blocking) or ≥ 30% of tests are waiting on BA (not blocking)
  python3 xray_tests.py folders [<csv>] [--project KEY] [--ensure "/A/B/C"] [--only …] [--dry-run]
        # no csv/--ensure: prints the Test Repository tree; --ensure: creates every missing level; <csv>: creates folders + assigns tests with keys
  python3 xray_tests.py importer-csv <csv> -o <STORY>_xray_importer.csv
        # Level 0 (no token yet): turn the standard CSV into a file to import YOURSELF via Xray › Test Case Importer (no Jira call)

Exit: 0 done · 1 errors while writing/verifying · 2 invalid CSV (validate) · 3 stopped to avoid duplicates (a _with_keys file exists).
Env: JIRA_TOKEN (+ JIRA_EMAIL for Cloud); Xray Cloud also needs XRAY_CLIENT_ID, XRAY_CLIENT_SECRET.
"""
import argparse, csv, glob, io, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qak_common as Q  # noqa: E402

HEADERS = ["Test ID", "Issue Key", "Summary", "Precondition", "Step", "Data", "Expect Result", "Priority", "Labels",
           "Regression?", "Regression note", "Test Repository Path", "Test Set Key", "Test Plan Key"]
REQUIRED = ["Summary", "Precondition", "Step", "Data", "Expect Result", "Priority", "Labels", "Regression?",
            "Test Repository Path", "Test Set Key", "Test Plan Key"]
PH_SET, PH_PLAN = "<TEST_SET_KEY>", "<TEST_PLAN_KEY>"
ALIASES = {"Expected Result": "Expect Result", "Expected": "Expect Result"}
# Check type label hints by Expected — warning only, not blocking
UI_HINTS = [(r"(?<!\w)format(?:ted|ting)?(?!\w)", "format"), (r"(?<!\w)colou?rs?(?!\w)", "color"), (r"(?<!\w)fonts?(?!\w)|typeface", "font"),
            (r"(?<!\w)bold(?!\w)", "bold"), (r"(?<!\w)italic(?!\w)", "italic"),
            (r"date format", "date format"), (r"(?<!\w)units?(?!\w)", "unit"), (r"abbreviat", "abbreviation"),
            (r"(?-i:\d\s?(?:K|M|B|T|Mil|Bil|Million|Billion)(?![A-Za-z]))", "number suffix"),
            (r"decimal places?|thousands? separator", "decimal places"), (r"(?<!\w)\d+\s?px(?!\w)", "px"),
            (r"#[0-9A-Fa-f]{6}(?![0-9A-Za-z])", "color code"), (r"spacing|align(?:ed)? (?:left|right|center)|(?:left|right|center)[- ]aligned", "alignment")]
# DATA owner (since 2.0.0): only warn when Expected ASSERTS figures. Strip URLs, paths, `code`, text in quotes (chart/block
# names) before checking. STRONG phrases (total, value, figures, matches DB/API, A ≥ B, conversion, "= a / b") → warn; WEAK words
# (%/YoY/Top N/total/value — often in chart names) warn only when the SAME clause has a comparison or a numeric assertion. Clause = split by
# newline ; • · — and the sentence-ending period. "≥ 2 funds" / ">= 3 countries" counts items (behavior), not a numeric comparison.
DATA_STRONG = [(r"(?<!\w)total(?!\w)(?!\s+(?:overview|summary|result)(?!\w))", "total"), (r"value(?!\s+default)", "value"),
               (r"figures", "figures"),
               (r"(?:matches|equals)(?:\s+the)?\s*(?:DB|API|file|source|database|response|data)|=\s*(?:DB|API|source|database)(?!\w)", "matches DB/API"),
               (r"[A-Za-z)]\s*(?:≥|≤|>=|<=)\s*[A-Za-z(]", "≥/≤ constraint"), (r"conversion", "conversion"),
               (r"(?<![=<>!])=(?!\s*⟦)[^=\n;⟦]*?\s[×*/+−]\s", "calculation")]
DATA_WEAK = [(r"%", "%"), (r"(?<![A-Za-z])YoY(?![A-Za-z])", "YoY"), (r"(?<![A-Za-z])Top\s*\d+", "Top N"),
             (r"(?<![A-Za-z])(?:total|value)(?![A-Za-z])", "total/value")]
DATA_SIGNAL = [(r"≠|!=|(?:[≥≤]|[<>]=)(?!\s*\d+\s+[^\W\d_])|(?<![<>!=])=(?![=\s]*⟦)", "comparison"),
               (r"matches|margin of error|rounding|formula|difference|cumulative", "numeric assertion"),
               (r"(?:highest|lowest|largest|smallest)|ordered by|(?:descending|ascending)\s+by", "order by value")]
DATA_SKIP = [r"(?:https?://|www\.)\S+", r"(?<![\w.])/[\w\-./~?=&%#]+", r"`[^`\n]*`", r'"[^"\n]{0,120}"', r"“[^”\n]{0,120}”",
             r"‘[^’\n]{0,120}’", r"«[^»\n]{0,120}»", r"(?<!\w)'[^'\n]{1,80}'(?!\w)", r"(?i:\b(?:url|link|href)\s*=)"]
WAITING_BA_RX = re.compile(r"Waiting on BA\s+((?:(?:QA)?\s*#\s*\d+[a-z]?(?!\w)[\s,;/&]*(?:and\s+)?)+)")   # "Waiting on BA #3", "Waiting on BA QA#3, QA#5", part "QA#3b"
TAG_RX = re.compile(r"(QA)?\s*#\s*(\d+)([a-z]?)(?!\w)")


def data_hint(text):
    """First numeric assertion in Expected (short name for the warning) or None — see the DATA_STRONG comment."""
    t = text or ""
    for rx in DATA_SKIP:
        t = re.sub(rx, " ⟦⟧ ", t)
    for rx, n in DATA_STRONG:
        if re.search(rx, t, re.I):
            return n
    for c in re.split(r"\n|;|•|·|\s[—–]\s|(?<=[^\d\s])\.(?=\s|$)", t):
        w = next((n for rx, n in DATA_WEAK if re.search(rx, c, re.I)), None)
        s = w and next((n for rx, n in DATA_SIGNAL if re.search(rx, c, re.I)), None)
        if s:
            return f"{w} + {s}"
    return None


def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        rows = [{k: (v if v is not None else "") for k, v in r.items() if k is not None} for r in csv.DictReader(f)]
    if not rows:
        sys.exit(f"❌ {p} is empty")
    for old, new in ALIASES.items():
        if old in rows[0] and new not in rows[0]:
            for r in rows:
                r[new] = r.pop(old, "")
    return rows


def waiting_ba_tags(text):
    """Question numbers as written in Expected: 'QA#2', part 'QA#3b', '#3' (old review). In order of appearance, no duplicates."""
    out = []
    for m in WAITING_BA_RX.finditer(text or ""):
        for qa, n, part in TAG_RX.findall(m.group(1)):
            t = f"{qa}#{n}{part}"
            if t not in out:
                out.append(t)
    return out


def norm_path(p):
    segs = [x.strip() for x in (p or "").split("/") if x.strip()]
    return "/" + "/".join(segs) if segs else ""


def write_csv(p, rows):
    cols = list(HEADERS)
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, quoting=csv.QUOTE_ALL, extrasaction="ignore")
    w.writeheader()
    w.writerows(rows)
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(buf.getvalue())


def labels_of(r):
    return [x.strip() for x in re.split(r"[,;]", r.get("Labels", "")) if x.strip()]


def act(r):
    return (r.get("Action") or "").strip().lower()


# ---------------- validate ----------------
def validate(rows, fix=False, strict=False):
    errors, warns, fixed = [], [], []
    use_types = Q.cfg("labels.use_type_labels", True) is not False
    owners = set(Q.owner_labels().values())
    reg = Q.label("regression", "regression")
    valid_pr = set(Q.cfg("jira.valid_priorities", []) or [])
    for col in REQUIRED:
        if col not in rows[0]:
            errors.append(f"❌ Required column missing: {col}")
    projects = set()
    for r in rows:
        for c in ("Test Set Key", "Test Plan Key", "Issue Key"):
            v = (r.get(c) or "").strip()
            if v and not v.startswith("<"):
                projects.add(v.split("-")[0])
    if len(projects) > 1:
        errors.append(f"❌ CSV has several different projects: {sorted(projects)}")
    seen_ids, seen_keys = {}, {}
    lab = Q.owner_labels()
    wait, chan = Q.label("waiting_ba", "waiting-ba"), Q.label("waiting_ba_blocking", "waiting-ba-blocking")
    for i, r in enumerate(rows, 1):
        tid = r.get("Test ID") or f"row {i}"
        raw_id = (r.get("Test ID") or "").strip()
        if raw_id in seen_ids:
            errors.append(f"❌ {tid}: Test ID duplicates row {seen_ids[raw_id]}")
        seen_ids.setdefault(raw_id, i)
        kk = (r.get("Issue Key") or "").strip()
        if kk and kk in seen_keys:
            errors.append(f"❌ {tid}: Issue Key {kk} duplicates {seen_keys[kk]}")
        if kk:
            seen_keys.setdefault(kk, tid)
        if (r.get("Action") or "").strip().lower() == "new" and kk:
            warns.append(f"ℹ️ {tid}: Action new but it already has Issue Key {kk} → takes the edit path (not created again)")
        sp = [l for l in labels_of(r) if re.search(r"\s", l)]
        if sp:
            errors.append(f"❌ {tid}: label contains spaces {sp} (Jira does not accept it)")
        if not raw_id or not raw_id.startswith("TC"):
            (errors if strict else warns).append(f"{'❌' if strict else '⚠️'} row {i}: Test ID '{raw_id}' should look like TC001")
        if not (r.get("Summary") or "").strip():
            errors.append(f"❌ {tid}: empty Summary")
        elif len((r.get("Summary") or "").strip()) > 255:
            errors.append(f"❌ {tid}: Summary is {len(r['Summary'].strip())} characters long (> 255)")
        p = (r.get("Priority") or "").strip()
        if p and valid_pr and p not in valid_pr:
            errors.append(f"❌ {tid}: invalid Priority '{p}' — use: {sorted(valid_pr)}")
        k = (r.get("Issue Key") or "").strip()
        if k and not Q.KEY_RE.match(k):
            errors.append(f"❌ {tid}: malformed Issue Key '{k}'")
        a = act(r)
        if a and a not in ("new", "update", "obsolete"):
            errors.append(f"❌ {tid}: Action '{a}' — use new/update/obsolete")
        if a in ("update", "obsolete") and not k:
            errors.append(f"❌ {tid}: Action {a} needs an Issue Key")
        if a == "obsolete":
            continue
        labs = labels_of(r)
        if use_types and not owners & set(labs):
            (errors if strict else warns).append(f"{'❌' if strict else '⚠️'} {tid}: no check type label yet ({', '.join(sorted(owners))})")
        path = (r.get("Test Repository Path") or "").strip()
        if path and not path.startswith("/"):
            errors.append(f"❌ {tid}: Test Repository Path '{path}' must start with /")
        exp = r.get("Expect Result") or ""
        if not exp.strip():
            warns.append(f"⚠️ {tid}: Expect Result is empty")
        for own, what in ((("UI", "format/color/unit"), ("DATA", "numeric assertion/total/%/value")) if use_types else ()):
            if lab[own] not in labs:
                hit = (next((n for rx, n in UI_HINTS if re.search(rx, exp, re.I)), None) if own == "UI" else data_hint(exp))
                if hit:
                    warns.append(f"⚠️ {tid}: Expected has '{hit}' ({what}) but lacks the label {lab[own]}")
        refs = waiting_ba_tags(exp)
        if chan in labs and wait not in labs:
            warns.append(f"⚠️ {tid}: has {chan} but lacks {wait} (a Blocking question gets both labels)")
        if (wait in labs or chan in labs) and not refs:
            warns.append(f"⚠️ {tid}: label {wait} but Expected has no '⚠️ Waiting on BA QA#n — …' line")
        if refs and wait not in labs:
            warns.append(f"⚠️ {tid}: Expected has 'Waiting on BA {', '.join(refs)}' but lacks the label {wait}")
        rg = (r.get("Regression?") or "").strip().lower()
        if rg not in ("yes", "no"):
            errors.append(f"❌ {tid}: Regression? = '{r.get('Regression?')}' — must be yes/no (default yes)")
        elif rg == "yes" and reg not in labs:
            if fix:
                r["Labels"] = ",".join(labs + [reg])
                fixed.append(tid)
            else:
                errors.append(f"❌ {tid}: Regression? = yes but Labels lack '{reg}' (run again with --fix)")
        elif rg == "no" and reg in labs:
            errors.append(f"❌ {tid}: Regression? = no but Labels have '{reg}' — pick one")
        elif rg == "no" and not (r.get("Regression note") or "").strip():
            errors.append(f"❌ {tid}: Regression? = no without a reason (Regression note column)")
    return errors, warns, fixed, projects


def gate_report(rows):
    """Share of tests waiting on BA + Blocking questions (Execution creation gate) and AC column coverage."""
    wait, chan = Q.label("waiting_ba", "waiting-ba"), Q.label("waiting_ba_blocking", "waiting-ba-blocking")
    live = [r for r in rows if act(r) != "obsolete"]
    if not live:
        return
    cb = [r for r in live if wait in labels_of(r)]
    ch = [r for r in live if chan in labels_of(r)]
    refs = sorted({t for r in live for t in waiting_ba_tags(r.get("Expect Result"))},
                  key=lambda t: (int(TAG_RX.match(t).group(2)), t) if TAG_RX.match(t) else (10 ** 9, t))
    if cb or ch or refs:
        print(f"Waiting on BA: {len(cb)}/{len(live)} tests ({100 * len(cb) / len(live):.0f}%) · Blocking questions ({chan}): {len(ch)}"
              + (f" · questions {', '.join(refs)}" if refs else "")
              + " — create the Execution once no Blocking question is left and (every Unclear question is answered or tests waiting on BA < 30%)")
    if "AC" in rows[0]:
        acs = {}
        for r in live:
            acs.setdefault((r.get("AC") or "").strip() or "(empty)", []).append(r.get("Test ID"))
        print("AC: " + " · ".join(f"{k} {len(v)}" for k, v in sorted(acs.items())))


def cmd_validate(a):
    rows = read_csv(a.csv)
    errors, warns, fixed, projects = validate(rows, a.fix, a.strict)
    for w in warns:
        print(w)
    if fixed:
        print(f"ℹ️ Added the regression label to {', '.join(fixed)} (Regression? = yes)")
    live = [r for r in rows if act(r) != "obsolete"]
    nos = [r for r in live if (r.get("Regression?") or "").strip().lower() == "no"]
    cnt = {}
    for r in live:
        for l in labels_of(r):
            if l in Q.owner_labels().values():
                cnt[l] = cnt.get(l, 0) + 1
    print(f"Test: {len(rows)} (new {sum(1 for r in rows if not (r.get('Issue Key') or '').strip())} · "
          f"update {sum(1 for r in rows if act(r) == 'update')} · obsolete {sum(1 for r in rows if act(r) == 'obsolete')})")
    if Q.cfg("labels.use_type_labels", True) is not False:
        print("Check type labels: " + (" · ".join(f"{k} {v}" for k, v in sorted(cnt.items())) or "—"))
    print(f"Regression: yes {len(live) - len(nos)} · no {len(nos)}" + (" — all yes" if not nos else ""))
    for r in nos:
        print(f"  no · {r.get('Test ID')} {(r.get('Summary') or '')[:70]} — {r.get('Regression note', '')}")
    if live and len(nos) / len(live) > 0.2:
        print("⚠️ Share of 'no' > 20% — review it (usually caused by choosing by Priority)")
    gate_report(rows)
    if errors:
        print("\n".join(errors))
        print("\n⛔ STOP — fix the CSV before importing")
        sys.exit(2)
    if a.fix and a.output:
        write_csv(a.output, rows)
        print(f"✅ Saved {a.output}")
    print(f"✅ Validate pass — {len(rows)} rows, project: {sorted(projects) or '(no key yet)'}")


# ---------------- setup (2.0b) ----------------
def linked_containers(j, story):
    """Test Sets / Test Plans / Test Executions linked to the Story (keys, newest last)."""
    L = j.linked(story)
    return {k: [r["key"] for r in L[k]] for k in ("set", "plan", "exec")}


def create_container(j, kind, story, name, short, dry):
    project = Q.project_key() or story.split("-")[0]
    it = {"set": Q.cfg("xray.test_set_issue_type", "Test Set"), "plan": Q.cfg("xray.test_plan_issue_type", "Test Plan")}[kind]
    summary = f"[{name}] {it} - {short}"
    if dry:
        print(f"[dry-run] create {it}: {summary} + link Tests → {story}")
        return f"<{kind.upper()}-NEW>"
    key = j.create({"project": {"key": project}, "issuetype": {"name": it}, "summary": summary})["key"]
    lt = Q.cfg("jira.link_types.tests", "Tests")
    try:
        j.link(lt, key, story)
    except Q.JiraError as e:
        print(f"⚠️ {key}: could not link '{lt}' → {story}: {e}")
    print(f"✅ {it} {key}: {summary}")
    return key


def cmd_setup(a):
    rows = read_csv(a.csv)
    j = Q.Jira()
    x = Q.make_xray(j)
    have = linked_containers(j, a.story)
    need_set = any((r.get("Test Set Key") or "").strip() == PH_SET for r in rows)
    need_plan = any((r.get("Test Plan Key") or "").strip() == PH_PLAN for r in rows) and not a.no_plan
    for kind, flag in (("set", a.set), ("plan", a.plan)):
        if not flag and len(have[kind]) > 1:
            sys.exit(f"❌ The Story has several {kind}s ({', '.join(have[kind])}) — pick one with --{kind} <KEY>")
    ts = a.set or (have["set"][0] if have["set"] else None)
    tp = a.plan or (have["plan"][0] if have["plan"] else None)
    if need_set and not ts:
        ts = create_container(j, "set", a.story, a.name, a.short, a.dry_run)
    elif ts:
        print(f"ℹ️ Reusing Test Set {ts}")
    if need_plan and not tp:
        tp = create_container(j, "plan", a.story, a.name, a.short, a.dry_run)
    elif tp:
        print(f"ℹ️ Reusing Test Plan {tp}")
    for r in rows:
        if (r.get("Test Set Key") or "").strip() == PH_SET:
            r["Test Set Key"] = ts or ""
        if (r.get("Test Plan Key") or "").strip() == PH_PLAN:
            r["Test Plan Key"] = "" if a.no_plan else (tp or "")
    project = Q.project_key() or a.story.split("-")[0]
    paths = sorted({(r.get("Test Repository Path") or "").strip() for r in rows if (r.get("Test Repository Path") or "").strip()})
    for p in paths:
        if a.dry_run:
            print(f"[dry-run] folder {p}")
            continue
        try:
            x.ensure_folder(project, p)
            print(f"✅ folder {p}")
        except Q.JiraError as e:
            print(f"⚠️ folder {p}: {e}")
    if not a.dry_run:
        write_csv(a.output, rows)
        print(f"✅ Saved {a.output} (Test Set {ts or '—'}, Test Plan {tp or '—'})")


# ---------------- importer-csv (Level 0 — no token) ----------------
IMPORTER_COLS = ["Test ID", "Summary", "Test Type", "Priority", "Labels", "Description", "Action", "Data",
                 "Expected Result", "Test Repository Path"]


def cmd_importer_csv(a):
    """Standard CSV → CSV for the Xray Test Case Importer (the user imports it in the Xray UI). No token needed.
    One row per test (1 step: Action = [Precondition] + Step, the same way the tool imports)."""
    rows = read_csv(a.csv)
    errors, warns, _, _ = validate(rows, False, False)
    for w in warns:
        print(w)
    if errors:
        print("\n".join(errors))
        sys.exit("⛔ Fix the CSV first (validate), then run again")
    out, skip = [], []
    for r in rows:
        if act(r) == "obsolete" or (r.get("Issue Key") or "").strip():
            skip.append(r.get("Test ID") or r.get("Issue Key"))
            continue
        st = steps_of(r)[0]
        out.append({"Test ID": r.get("Test ID", ""), "Summary": r.get("Summary", ""), "Test Type": "Manual",
                    "Priority": r.get("Priority", ""), "Labels": ";".join(labels_of(r)), "Description": wiki_desc(r),
                    "Action": st["action"], "Data": st["data"], "Expected Result": st["result"],
                    "Test Repository Path": r.get("Test Repository Path", "")})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=IMPORTER_COLS, quoting=csv.QUOTE_ALL)
    w.writeheader()
    w.writerows(out)
    with open(a.output, "w", encoding="utf-8-sig", newline="") as f:     # BOM: Excel/Xray read non-ASCII text correctly
        f.write(buf.getvalue())
    print(f"✅ {a.output}: {len(out)} new test(s)" + (f" · skipped {len(skip)} row(s) with a key/obsolete (edit them in Jira): "
                                                         f"{', '.join(skip)}" if skip else ""))
    print("Manual import: Jira › Xray › Test Case Importer › CSV › pick the file · Delimiter ',' · List value delimiter ';' · "
          "Encoding UTF-8 → map columns: Test ID → Test ID · Summary · Test Type · Priority · Labels · Description · "
          "Action/Data/Expected Result → test step · Test Repository Path → folder (if Xray offers it). "
          "After the import: add the tests to the Test Set/Test Plan in the Xray UI.")


# ---------------- import (2.1–2.7) ----------------
def wiki_desc(r):
    pre = (r.get("Precondition") or "").strip()
    out = [f"*Precondition:* {pre}"] if pre else []
    if (r.get("Regression?") or "").strip().lower() == "no":
        out.append(f"*Regression:* no — {(r.get('Regression note') or '').strip()}")
    return "\n".join(out)


def steps_of(r):
    pre = (r.get("Precondition") or "").strip()
    action = (f"[Precondition] {pre}\n\n" if pre else "") + (r.get("Step") or "")
    return [{"action": action, "data": r.get("Data") or "", "result": r.get("Expect Result") or ""}]


def _norm(v):
    return re.sub(r"\s+", " ", (v or "").replace("\r\n", "\n")).strip()


def same_steps(cur, want):
    return len(cur or []) == len(want) and all(_norm(c.get(k)) == _norm(w.get(k)) for c, w in zip(cur, want)
                                               for k in ("action", "data", "result"))


def ikey(r):
    return (r.get("Issue Key") or "").strip()


def label_ops(r, remove_reg_no=False):
    """Labels are always update.add (never overwrites labels other skills set); obsolete → + obsolete, − regression."""
    reg, ob = Q.label("regression", "regression"), Q.label("obsolete", "obsolete")
    if act(r) == "obsolete":
        return [{"add": ob}, {"remove": reg}]
    ops = [{"add": l} for l in labels_of(r)]
    if remove_reg_no and (r.get("Regression?") or "").strip().lower() == "no":
        ops.append({"remove": reg})
    return ops


def ops_text(ops):
    return " ".join(("+" + o["add"]) if "add" in o else ("−" + o["remove"]) for o in ops)


def pick(rows, only):
    if not only:
        return rows
    want = {x.strip() for x in only.split(",") if x.strip()}
    return [r for r in rows if (r.get("Test ID") or "").strip() in want or ikey(r) in want]


def keyed(rows):
    out = []
    for r in rows:
        if ikey(r):
            out.append(r)
        else:
            print(f"⚠️ {r.get('Test ID')}: no Issue Key yet → skipped (run import first)")
    return out


def do_steps(x, r, key, dry, bad):
    if dry:
        print(f"[dry-run] {r.get('Test ID')} {key}: read steps → replace {len(steps_of(r))} steps if they differ from the CSV")
        return "dry"
    want = steps_of(r)
    cur = x.steps(key)
    if cur is None:                                                   # read error → not edited (avoids mixing old/new steps)
        bad.append(f"{r.get('Test ID')} {key}: could not read the current steps → steps not edited")
        return "❌"
    if same_steps(cur, want):
        return "="
    b = x.set_steps(key, want)
    bad += b
    return "❌" if b else "✅"


def do_labels(j, r, key, remove_reg_no, dry, bad, prio=True):
    body = {"update": {"labels": label_ops(r, remove_reg_no)}}
    p = (r.get("Priority") or "").strip()
    if prio and p and act(r) != "obsolete":
        body["fields"] = {"priority": {"name": p}}
    if dry:
        print(f"[dry-run] {r.get('Test ID')} {key}: labels {ops_text(body['update']['labels'])}" + (f" · priority {p}" if "fields" in body else ""))
        return "dry"
    try:
        j.update(key, body)
        return "✅"
    except Q.JiraError as e:
        bad.append(f"{r.get('Test ID')} {key}: labels/priority {e}")
        return "❌"


def set_done(j, ts):
    done_name = Q.cfg("jira.statuses.done", "Done")
    try:
        st = (j.get_issue(ts, "status")["fields"]["status"] or {}).get("name", "")
        if st.lower() != done_name.lower():
            j.transition(ts, done_name)
            print(f"✅ Test Set {ts} → {done_name}")
    except Q.JiraError as e:
        print(f"⚠️ Test Set {ts}: not moved to {done_name} ({str(e)[:120]})")


def step_add(j, x, rows, targets, exec_key=None, exec_new=None, no_set_done=False, dry=False, bad=None):
    """Test Set (→ Done) · Test Plan · Execution. exec_new = tests to add to the Execution (default: every test still in use that is not in it yet);
    obsolete tests in the Execution are removed."""
    bad = bad if bad is not None else []
    live = [r for r in rows if act(r) != "obsolete" and ikey(r)]
    obs = [ikey(r) for r in rows if act(r) == "obsolete" and ikey(r)]
    for kind, col in (("set", "Test Set Key"), ("plan", "Test Plan Key")):
        if kind not in targets:
            continue
        groups = {}
        for r in live:
            v = (r.get(col) or "").strip()
            if v and not v.startswith("<"):
                groups.setdefault(v, []).append(ikey(r))
        for k, ks in groups.items():
            if dry:
                print(f"[dry-run] {'Test Set' if kind == 'set' else 'Test Plan'} {k}: add {len(ks)} tests"
                      + (" → move to Done" if kind == "set" and not no_set_done else ""))
                continue
            b, notes = x.edit_checked(kind, k, ks)                    # add then read the list back
            bad += b
            print(("❌ " if b else "✅ ") + f"{'Test Set' if kind == 'set' else 'Test Plan'} {k}: {len(ks)} test"
                  + (f" (Xray reported: {'; '.join(notes)} — read-back shows all of them)" if notes else ""))
            if kind == "set" and not b and not no_set_done:
                set_done(j, k)
    if "exec" in targets and exec_key:
        have = None if dry else x.members("exec", exec_key)
        add = list(exec_new) if exec_new is not None else [ikey(r) for r in live]
        add = [k for k in dict.fromkeys(add) if have is None or k not in have]
        rm = [k for k in obs if have is None or k in have]
        if dry:
            print(f"[dry-run] Execution {exec_key}: +{len(add)} test" + (f" −{len(rm)} obsolete" if rm else ""))
            return bad
        b1, n1 = x.edit_checked("exec", exec_key, add)
        b2, n2 = x.edit_checked("exec", exec_key, rm, add=False)
        bad += b1 + b2
        print(("❌ " if b1 or b2 else "✅ ") + f"Execution {exec_key}: +{len(add)} −{len(rm)}"
              + (f" (Xray reported: {'; '.join(n1 + n2)} — read-back shows it is right)" if n1 + n2 else ""))
    return bad


def step_folders(x, project, rows, dry, bad):
    by = {}
    for r in rows:
        p = norm_path(r.get("Test Repository Path"))
        if p and ikey(r) and act(r) != "obsolete":
            by.setdefault(p, []).append(ikey(r))
    for p, ks in by.items():
        if dry:
            print(f"[dry-run] folder {p} (creates the missing levels): +{len(ks)} tests")
            continue
        b = x.add_to_folder(project, p, ks)
        bad += b
        print(("❌ " if b else "✅ ") + f"folder {p}: {len(ks)} test")


def verify(j, x, rows, exec_keys=None, exec_key=None, remove_reg_no=False):
    """Reads back labels/priority/summary/steps of each test + Test Set/Plan/Execution members. Returns the list of differences."""
    bad = []
    reg, ob = Q.label("regression", "regression"), Q.label("obsolete", "obsolete")
    keys = [ikey(r) for r in rows if ikey(r)]
    iss = {}
    for i in range(0, len(keys), 50):
        chunk = keys[i:i + 50]
        for it in j.search("key in (" + ",".join(chunk) + ")", fields="labels,priority,summary", max_results=len(chunk)):
            iss[it["key"]] = it.get("fields") or {}
    live = [r for r in rows if ikey(r) and act(r) != "obsolete"]
    steps = x.steps_many([ikey(r) for r in live]) if live else {}
    for r in rows:
        k = ikey(r)
        if not k:
            continue
        f, why = iss.get(k), []
        if f is None:
            why.append("could not read the issue")
        else:
            labs = f.get("labels") or []
            if act(r) == "obsolete":
                why += (["missing label " + ob] if ob not in labs else []) + (["still has label " + reg] if reg in labs else [])
            else:
                miss = [l for l in labels_of(r) if l not in labs]
                if miss:
                    why.append(f"missing labels {miss}")
                if remove_reg_no and (r.get("Regression?") or "").strip().lower() == "no" and reg in labs:
                    why.append("still has label " + reg)
                p = (r.get("Priority") or "").strip()
                if p and (f.get("priority") or {}).get("name") != p:
                    why.append(f"priority {(f.get('priority') or {}).get('name')} ≠ {p}")
                if _norm(f.get("summary")) != _norm(r.get("Summary")):
                    why.append("summary differs from the CSV")
                if not same_steps(steps.get(k), steps_of(r)):
                    why.append("could not read the steps" if steps.get(k) is None else f"steps differ from the CSV ({len(steps.get(k))} steps)")
        if why:
            bad.append(f"verify {r.get('Test ID')} {k}: " + "; ".join(why))
    for kind, col in (("set", "Test Set Key"), ("plan", "Test Plan Key")):
        groups = {}
        for r in live:
            v = (r.get(col) or "").strip()
            if v and not v.startswith("<"):
                groups.setdefault(v, []).append(ikey(r))
        for k, ks in groups.items():
            have = x.members(kind, k)
            if have is None:
                print(f"⚠️ verify {k}: could not read the test list")
                continue
            miss = [t for t in ks if t not in have]
            if miss:
                bad.append(f"verify {'Test Set' if kind == 'set' else 'Test Plan'} {k}: missing {miss}")
    if exec_key:
        have = x.members("exec", exec_key)
        if have is None:
            print(f"⚠️ verify Execution {exec_key}: could not read the test list")
        else:
            want = list(exec_keys) if exec_keys is not None else [ikey(r) for r in live]
            miss = [t for t in want if t not in have]
            left = [ikey(r) for r in rows if act(r) == "obsolete" and ikey(r) in have]
            if miss:
                bad.append(f"verify Execution {exec_key}: missing {miss}")
            if left:
                bad.append(f"verify Execution {exec_key}: obsolete tests still in the Execution {left}")
    print(f"— Verify: {len(keys)} tests · " + ("✅ matches the CSV" if not bad else f"❌ {len(bad)} differences"))
    return bad


def merge_keys(rows, path):
    """--keys-from: merge Issue Keys by Test ID from the _with_keys file of an earlier pass."""
    m, dup = {}, set()
    for r in read_csv(path):
        k, t = ikey(r), (r.get("Test ID") or "").strip()
        if k and t:
            if t in m and m[t] != k:
                dup.add(t)
            m[t] = k
    tids = [(r.get("Test ID") or "").strip() for r in rows if (r.get("Test ID") or "").strip()]
    dup |= {t for t in tids if tids.count(t) > 1}
    if dup:
        sys.exit(f"❌ --keys-from: duplicate Test IDs {sorted(dup)} → cannot merge safely")
    n = 0
    for r in rows:
        if not ikey(r) and (r.get("Test ID") or "").strip() in m:
            r["Issue Key"] = m[r["Test ID"].strip()]
            n += 1
    print(f"ℹ️ --keys-from {path}: merged {n} Issue Keys by Test ID")


def _keyed_rows(path):
    try:
        with open(path, encoding="utf-8-sig", newline="") as f:
            return [r for r in csv.DictReader(f) if (r.get("Issue Key") or "").strip() and (r.get("Test ID") or "").strip()]
    except (OSError, csv.Error, UnicodeDecodeError):
        return []


def guard_dup(rows, src, out):
    """Blocks duplicates: an earlier import pass wrote keys for rows that have no key in the CSV being run. Checks the -o file, <csv>_with_keys.csv
    (matching Test ID) and every other *_with_keys.csv in the same folder (matching Test ID + Summary)."""
    news = [r for r in rows if not ikey(r) and act(r) != "obsolete" and (r.get("Test ID") or "").strip()]
    if not news:
        return
    srcp = os.path.abspath(src)
    files = [(os.path.abspath(f), False) for f in dict.fromkeys([out, with_keys_path(src)])]
    seen = {f for f, _ in files}
    files += [(os.path.abspath(f), True) for f in sorted(glob.glob(os.path.join(os.path.dirname(srcp), "*_with_keys.csv")))
              if os.path.abspath(f) not in seen]
    for f, need_summary in files:
        if f == srcp or not os.path.exists(f):
            continue
        prev = {r["Test ID"].strip(): r for r in _keyed_rows(f)}
        risky = [f"{r['Test ID'].strip()} → {ikey(prev[r['Test ID'].strip()])}" for r in news if r["Test ID"].strip() in prev
                 and (not need_summary or _norm(prev[r["Test ID"].strip()].get("Summary")) == _norm(r.get("Summary")))]
        if risky:
            name = os.path.relpath(f)
            print(f"⛔ {name} already has Issue Keys for {len(risky)} rows that this CSV lacks ({', '.join(risky[:8])}"
                  f"{'…' if len(risky) > 8 else ''}) — an earlier import pass created them. Rerun with that very file (import {name}), "
                  f"or add --keys-from {name} to merge keys by Test ID. Continuing with the original file would create duplicate tests "
                  "(sure you want new ones: --force-new).")
            sys.exit(3)


def guard_set_summary(x, rows):
    """Before creating: a test with the same Summary already in the row's Test Set (ignoring tests labeled obsolete) → stop (exit 3) to ask the user."""
    news = [r for r in rows if not ikey(r) and act(r) != "obsolete"]
    ob = Q.label("obsolete", "obsolete")
    hits = []
    for ts in sorted({(r.get("Test Set Key") or "").strip() for r in news} - {""}):
        try:
            have = {}
            for i in x.set_tests(ts, ("summary", "labels")):
                if ob in ((i.get("fields") or {}).get("labels") or []):
                    continue
                have.setdefault(_norm((i.get("fields") or {}).get("summary")), i.get("key"))
        except Q.JiraError as e:
            print(f"⚠️ Could not read Test Set {ts} to check for duplicate Summaries: {str(e)[:150]}")
            continue
        hits += [f"{r.get('Test ID')} \"{(r.get('Summary') or '')[:60]}\" ↔ {have[_norm(r.get('Summary'))]} ({ts})"
                 for r in news if (r.get("Test Set Key") or "").strip() == ts and _norm(r.get("Summary")) in have]
    if hits:
        print(f"⛔ {len(hits)} rows have no Issue Key yet but the Test Set already has tests with the same Summary — maybe created in an earlier pass:\n  "
              + "\n  ".join(hits[:15]) + ("\n  …" if len(hits) > 15 else "")
              + "\nFill the Issue Keys into the CSV (or --keys-from <_with_keys file>) then rerun; sure you want new ones: --force-new.")
        sys.exit(3)


def with_keys_path(p):
    root, ext = os.path.splitext(p)
    return p if root.endswith("_with_keys") else f"{root}_with_keys{ext or '.csv'}"


def cmd_import(a):
    rows = read_csv(a.csv)
    out = a.output or with_keys_path(a.csv)
    if a.keys_from:
        merge_keys(rows, a.keys_from)
    elif a.force_new:
        print("⚠️ --force-new: duplicate checks skipped (old _with_keys file, Summary in the Test Set) — rows without a key will be created")
    else:
        guard_dup(rows, a.csv, out)
    errors, warns, _, _ = validate(rows, fix=True)
    if errors:
        print("\n".join(errors))
        sys.exit("⛔ The CSV is not valid yet — run validate, fix it, then import again")
    for r in rows:
        for c in ("Test Set Key", "Test Plan Key"):
            if (r.get(c) or "").strip().startswith("<"):
                sys.exit(f"❌ {r.get('Test ID')}: {c} still has a placeholder — run 'setup' first")
    bad = []
    if a.dry_run:
        if not a.force_new and any(not ikey(r) and act(r) != "obsolete" and (r.get("Test Set Key") or "").strip() for r in rows):
            try:                                                      # read only: warn early if the real pass would stop (exit 3)
                guard_set_summary(Q.make_xray(Q.Jira()), rows)
            except (Q.JiraError, SystemExit) as e:
                if getattr(e, "code", None) == 3:
                    raise
                print(f"[dry-run] could not check duplicate Summaries in the Test Set ({str(e)[:120]}) — the real pass will check")
        print(f"[dry-run] would write {out} right after each test is created and at the end of the pass")
        for r in rows:
            k = ikey(r)
            what = ("obsolete " + k) if act(r) == "obsolete" else (f"edit {k} (summary, description)" if k else "create a new Test (summary, description, steps)")
            print(f"[dry-run] {r.get('Test ID')}: {what} · labels {ops_text(label_ops(r, a.remove_regression_no))}"
                  + (f" · priority {r.get('Priority')}" if (r.get("Priority") or "").strip() and act(r) != "obsolete" else "")
                  + (f" · folder {norm_path(r.get('Test Repository Path'))}" if act(r) != "obsolete" and (r.get("Test Repository Path") or "").strip() else "")
                  + f" · set {r.get('Test Set Key') or '—'} · plan {r.get('Test Plan Key') or '—'}")
            if k and act(r) != "obsolete":
                print(f"[dry-run] {r.get('Test ID')} {k}: read steps → replace if they differ from the CSV")
        step_add(None, None, rows, ("set", "plan", "exec"), a.exec, [ikey(r) for r in rows if act(r) == "new" and ikey(r)] + ["<new test>"],
                 a.no_set_done, True, bad)
        print("[dry-run] verify: read back labels/priority/summary/steps + Set/Plan/Execution members")
        return
    j = Q.Jira()
    x = Q.make_xray(j)
    project = Q.project_key() or next((ikey(r).split("-")[0] for r in rows if ikey(r)), None)
    if not project:
        sys.exit("❌ jira.project_key missing in qa-config.json")
    created, updated, obsolete, stop = [], [], [], False
    if not a.force_new:
        guard_set_summary(x, rows)
    write_csv(out, rows)
    for r in rows:
        tid, key, labs = r.get("Test ID"), ikey(r), labels_of(r)
        prio = (r.get("Priority") or "").strip() or None
        path = norm_path(r.get("Test Repository Path")) or None
        try:
            if act(r) == "obsolete":
                do_labels(j, r, key, False, False, bad, prio=False)
                obsolete.append(key)
                print(f"✅ {tid} {key}: + label obsolete, − regression")
                continue
            if key:                                                   # edit an existing test: summary, description, steps (when different), labels (add only), priority
                j.update(key, {"fields": {"summary": r["Summary"], "description": wiki_desc(r)}})
                st = do_steps(x, r, key, False, bad)
                do_labels(j, r, key, a.remove_regression_no, False, bad)
                if path:
                    bad += x.add_to_folder(project, path, [key])
                updated.append(key)
                print(f"✅ {tid} {key}: edited" + (" (steps unchanged)" if st == "=" else ""))
                continue
            key, b = x.create_test(project, r["Summary"], wiki_desc(r), steps_of(r), labs, prio, path)
            r["Issue Key"] = key                                      # writes the key RIGHT after creating → a rerun creates no duplicates
            created.append(key)
            write_csv(out, rows)
            bad += b
            if x.kind == "cloud" and (labs or prio):               # createTest may drop labels/priority → write them again
                try:
                    j.update(key, {"fields": {**({"labels": labs} if labs else {}), **({"priority": {"name": prio}} if prio else {})}})
                except Q.JiraError as e:
                    bad.append(f"{tid} {key}: created but writing labels/priority failed — {e}")
            print(f"✅ {tid} → {key}")
        except Q.JiraError as e:
            bad.append(f"{tid}: {e}")
            print(f"❌ {tid}: {e}")
            if not key and re.search(r"HTTP (None|401|403)\b", str(e)):
                print("⛔ Stopped: " + ("connection lost while creating — check Jira whether the test was created (JQL: project = "
                                    f"{project} AND issuetype = Test AND created >= -15m) then merge the key into {out}"
                                    if "HTTP None" in str(e) else "token/permissions not enough"))
                stop = True
                break
    write_csv(out, rows)
    keys_live = [ikey(r) for r in rows if act(r) != "obsolete" and ikey(r)]
    if not stop:
        new_keys = list(dict.fromkeys(created + [ikey(r) for r in rows if act(r) == "new" and ikey(r)]))
        step_add(j, x, rows, ("set", "plan", "exec"), a.exec, new_keys, a.no_set_done, False, bad)
        if not a.no_verify:
            bad += verify(j, x, rows, new_keys, a.exec, a.remove_regression_no)
    print(f"\nCreated {len(created)} · edited {len(updated)} · obsolete {len(obsolete)} · tests in use {len(keys_live)}")
    if created:
        print(f"New keys: {created[0]} → {created[-1]}")
    print(f"CSV with Issue Keys: {out}")
    if bad:
        print("\n⚠️ Needs handling:\n" + "\n".join(f"- {b}" for b in bad))
        sys.exit(1)


def run_single(a, fn):
    """Single commands (steps / labels / add / verify / folders <csv>): the CSV must be valid, only rows with an Issue Key (filtered by --only)."""
    rows = read_csv(a.csv)
    errors, _, _, _ = validate(rows, fix=True)
    if errors:
        print("\n".join(errors))
        sys.exit("⛔ The CSV is not valid yet — run validate")
    sel = keyed(pick(rows, a.only))
    dry = getattr(a, "dry_run", False)
    j = None if dry else Q.Jira()
    x = None if dry else Q.make_xray(j)
    bad = fn(j, x, sel, dry) or []
    if bad:
        print("\n⚠️ Needs handling:\n" + "\n".join(f"- {b}" for b in bad))
        sys.exit(1)


def cmd_steps(a):
    def fn(j, x, sel, dry):
        bad = []
        for r in sel:
            if act(r) != "obsolete":
                st = do_steps(x, r, ikey(r), dry, bad)
                if not dry:
                    print(f"{st} {r.get('Test ID')} {ikey(r)}: steps" + (" (same as the CSV, unchanged)" if st == "=" else ""))
        return bad
    run_single(a, fn)


def cmd_labels(a):
    def fn(j, x, sel, dry):
        bad = []
        for r in sel:
            st = do_labels(j, r, ikey(r), a.remove_regression_no, dry, bad)
            if not dry:
                print(f"{st} {r.get('Test ID')} {ikey(r)}: labels {ops_text(label_ops(r, a.remove_regression_no))}")
        return bad
    run_single(a, fn)


def cmd_add(a):
    targets = tuple(t.strip() for t in a.targets.split(",") if t.strip())
    run_single(a, lambda j, x, sel, dry: step_add(j, x, sel, targets, a.exec, None, a.no_set_done, dry, []))


def cmd_verify(a):
    a.dry_run = False
    run_single(a, lambda j, x, sel, dry: verify(j, x, sel, None, a.exec, a.remove_regression_no))


# ---------------- exec-create (Phase 3) ----------------
def cmd_exec_create(a):
    j = Q.Jira(need_auth=not a.dry_run)
    labs = {}                                                         # labels of each test (for the Execution creation gate reminder)
    if a.tests:
        tests = [t.strip() for t in a.tests.split(",") if t.strip()]
    elif a.tests_from:
        rows = [r for r in read_csv(a.tests_from) if (r.get("Issue Key") or "").strip() and act(r) != "obsolete"]
        tests = [r["Issue Key"].strip() for r in rows]
        labs = {r["Issue Key"].strip(): labels_of(r) for r in rows}
    elif a.from_set:
        ob = Q.label("obsolete", "obsolete")
        iss = [i for i in Q.make_xray(j).set_tests(a.from_set, ("summary", "labels")) if ob not in (i["fields"].get("labels") or [])]
        tests = [i["key"] for i in iss]
        labs = {i["key"]: i["fields"].get("labels") or [] for i in iss}
    else:
        sys.exit("❌ Needs --tests, --tests-from or --from-set")
    if labs:
        wait, chan = Q.label("waiting_ba", "waiting-ba"), Q.label("waiting_ba_blocking", "waiting-ba-blocking")
        nc = sum(1 for v in labs.values() if chan in v)
        nw = sum(1 for v in labs.values() if wait in v)
        if nc or (tests and nw / len(tests) >= 0.3):
            print(f"⚠️ Execution creation gate: {nc} tests still have a Blocking question ({chan}) · {nw}/{len(tests)} tests waiting on BA ({wait}) — better wait for the BA "
                  "to answer first (no Blocking question left and tests waiting on BA < 30%); if the user says create it now, create it")
    project = Q.project_key() or a.story.split("-")[0]
    story = j.get_issue(a.story, "summary") if not a.dry_run else {"fields": {"summary": "(dry-run)"}}
    it = Q.cfg("xray.test_execution_issue_type", "Test Execution")
    summary = f"[{a.name}] {it} {a.round} - {a.short}"
    desc = "\n".join(x for x in [
        f"*Story:* {a.story} — {story['fields'].get('summary', '')}",
        f"*Test Plan:* {a.plan}" if a.plan else "", f"*Test Set:* {a.set}" if a.set else "",
        f"*Round:* {a.round}", f"*Environment:* {a.env}" if a.env else "", f"*Version:* {a.version}" if a.version else "",
        f"*Assignee:* {a.assignee}" if a.assignee else "", f"*Total tests:* {len(tests)}"] if x)
    if a.dry_run:
        print(f"[dry-run] {summary}\n{desc}\n→ {len(tests)} test: {', '.join(tests[:10])}{'…' if len(tests) > 10 else ''}")
        return
    for ex in j.linked(a.story)["exec"]:
        if ex["summary"].strip() == summary.strip() and not a.force:
            sys.exit(f"❌ {ex['key']} with the same name '{summary}' is already linked to {a.story} — reuse that Execution, change --round, or add --force")
    fields = {"project": {"key": project}, "issuetype": {"name": it}, "summary": summary, "description": desc}
    if a.assignee:
        if a.assignee == "me":
            me = j.myself()
            fields["assignee"] = {"accountId": me["accountId"]} if j.cloud else {"name": me["name"]}
        else:
            us = j.find_users(a.assignee)
            if us:
                fields["assignee"] = {"accountId": us[0]["accountId"]} if j.cloud else {"name": us[0]["name"]}
            else:
                print(f"⚠️ User '{a.assignee}' not found — assignee skipped")
    key = j.create(fields)["key"]
    print(f"✅ {it} {key}: {summary}")
    x = Q.make_xray(j)
    bad = []
    lt = Q.cfg("jira.link_types.tests", "Tests")
    try:
        j.link(lt, key, a.story)
        print(f"✅ {key} {lt} {a.story}")
    except Q.JiraError as e:
        bad.append(f"link {lt} → {a.story}: {e}")
    if a.plan:
        b, _ = x.edit_checked("plan-exec", a.plan, [key])
        bad += b
        print(("❌ " if b else "✅ ") + f"Test Plan {a.plan} ← {key}")
    errs = []
    for i in range(0, len(tests), 50):
        errs += x.add_tests("exec", key, tests[i:i + 50])
    have = x.members("exec", key)                                     # read back: Xray Server may return 200 with errors
    if have is None:
        bad += errs + [f"could not read back the test list of {key} — check on Xray"]
        print(f"❔ {len(tests)} tests → {key} (not checked yet)")
    else:
        miss = [t for t in tests if t not in have]
        if miss:
            bad += [f"{key}: {len(miss)} tests missing after adding: {', '.join(miss)}"] + errs
        elif errs:
            print("ℹ️ Xray reported: " + "; ".join(errs) + " — read-back shows all of them")
        print(("❌ " if miss else "✅ ") + f"{len(tests) - len(miss)}/{len(tests)} test → {key}")
    print(json.dumps({"test_execution_key": key, "tests": len(tests)}, ensure_ascii=False))
    if bad:
        print("\n⚠️ Needs handling:\n" + "\n".join(f"- {b}" for b in bad))
        sys.exit(1)


def cmd_folders(a):
    project = a.project or Q.project_key()
    if a.csv:                                                         # create folders (every level) + assign tests with keys per the CSV
        def fn(j, x, sel, dry):
            bad = []
            step_folders(x, project, sel, dry, bad)
            return bad
        return run_single(a, fn)
    if a.ensure:
        path = norm_path(a.ensure)
        if a.dry_run:
            print(f"[dry-run] create the missing levels of {path} in {project}")
            return
        fid = Q.make_xray(Q.Jira()).ensure_folder(project, path)
        print(f"✅ {path}\t{fid}")
        return
    j = Q.Jira()
    for f in Q.make_xray(j).folder_tree(project):
        print(f"{f.get('path')}\t{f.get('tests', '')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    sp = ap.add_subparsers(dest="cmd", required=True)
    v = sp.add_parser("validate"); v.add_argument("csv"); v.add_argument("--fix", action="store_true"); v.add_argument("-o", "--output")
    v.add_argument("--strict", action="store_true", help="Malformed Test IDs / missing check type labels are errors (default: warnings only)")
    s = sp.add_parser("setup"); s.add_argument("--story", required=True); s.add_argument("--name", required=True)
    s.add_argument("--short", required=True); s.add_argument("--csv", required=True); s.add_argument("-o", "--output", required=True)
    s.add_argument("--set"); s.add_argument("--plan"); s.add_argument("--no-plan", action="store_true"); s.add_argument("--dry-run", action="store_true")
    i = sp.add_parser("import"); i.add_argument("csv"); i.add_argument("-o", "--output", help="default <csv>_with_keys.csv")
    i.add_argument("--exec"); i.add_argument("--no-set-done", action="store_true"); i.add_argument("--dry-run", action="store_true")
    i.add_argument("--remove-regression-no", action="store_true", help="an edited row with Regression? = no → remove the regression label")
    i.add_argument("--keys-from", help="merge Issue Keys by Test ID from the _with_keys file of an earlier pass")
    i.add_argument("--no-verify", action="store_true", help="skip the read-back at the end of the pass")
    i.add_argument("--force-new", action="store_true", help="skip duplicate checks (old _with_keys file, Summary in the Test Set) — create new ones")
    for name in ("steps", "labels", "add", "verify"):
        q = sp.add_parser(name); q.add_argument("csv"); q.add_argument("--only", help="Test IDs or Issue Keys, comma-separated")
        if name != "verify":
            q.add_argument("--dry-run", action="store_true")
        if name in ("labels", "verify"):
            q.add_argument("--remove-regression-no", action="store_true")
        if name in ("add", "verify"):
            q.add_argument("--exec")
        if name == "add":
            q.add_argument("--targets", default="set,plan,exec"); q.add_argument("--no-set-done", action="store_true")
    e = sp.add_parser("exec-create"); e.add_argument("--story", required=True); e.add_argument("--name", required=True)
    e.add_argument("--short", required=True); e.add_argument("--round", required=True); e.add_argument("--env"); e.add_argument("--version")
    e.add_argument("--assignee"); e.add_argument("--plan"); e.add_argument("--set"); e.add_argument("--tests"); e.add_argument("--tests-from")
    e.add_argument("--from-set"); e.add_argument("--dry-run", action="store_true"); e.add_argument("--force", action="store_true")
    f = sp.add_parser("folders"); f.add_argument("csv", nargs="?"); f.add_argument("--project"); f.add_argument("--ensure")
    f.add_argument("--only"); f.add_argument("--dry-run", action="store_true")
    ic = sp.add_parser("importer-csv"); ic.add_argument("csv"); ic.add_argument("-o", "--output", required=True)
    a = ap.parse_args()
    Q.config(a.config)
    try:
        {"validate": cmd_validate, "setup": cmd_setup, "import": cmd_import, "exec-create": cmd_exec_create,
         "folders": cmd_folders, "steps": cmd_steps, "labels": cmd_labels, "add": cmd_add, "verify": cmd_verify,
         "importer-csv": cmd_importer_csv}[a.cmd](a)
    except Q.JiraError as e:
        sys.exit(f"❌ {e}")


if __name__ == "__main__":
    main()
