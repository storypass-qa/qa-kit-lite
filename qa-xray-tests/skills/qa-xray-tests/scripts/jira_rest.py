#!/usr/bin/env python3
"""jira_rest.py — calls Jira/Xray over REST (Cloud + Server/Data Center). The main path for every WRITE action;
works even when the session has no Jira MCP tool. Standard library only.

  python3 jira_rest.py get <ISSUE> [field ...] [--fields a,b] [--comments] [--expand names|changelog|renderedFields] [-o out]
  python3 jira_rest.py linked <STORY> [--json]                 # Test Set / Test Plan / Execution / Bug attached to the Story
  python3 jira_rest.py search "<JQL>" [--fields a,b] [--max N | --limit N] [--start N] [--all] [-o out]   # automatic paging
  python3 jira_rest.py comment <ISSUE> <file.txt> [--edit <commentId>]        # wiki markup in the file; --edit = edit that comment
  python3 jira_rest.py get-desc <ISSUE> -o cur.txt          # description (wiki) ra file
  python3 jira_rest.py set-desc <ISSUE> new.txt             # writes the description, then reads it back to compare
  python3 jira_rest.py comments <ISSUE> [--id <ID> --save c.txt] [-o comments.json]   # lists / saves one comment
  python3 jira_rest.py edit-comment <ISSUE> <ID> new.txt    # edit 1 comment, then read it back
  python3 jira_rest.py transitions <ISSUE>
  python3 jira_rest.py transition <ISSUE> "<transition name | target status | id>" [--comment "..." | --comment-file f]
                                                      # the comment is written by a separate command AFTER the transition, then read back (the transition screen
                                                      # has no comment field, Jira silently drops a comment sent along); error → exit 4
  python3 jira_rest.py create <payload.json>          # body Jira {"fields": …}
  python3 jira_rest.py update <ISSUE> <body.json>     # PUT /issue (fields / update)
  python3 jira_rest.py link <LinkType> <INWARD> <OUTWARD>       # e.g. link Blocks PROJ-210 PROJ-100 (PROJ-210 blocks PROJ-100)
  python3 jira_rest.py attach <ISSUE> <file> [file...]
  python3 jira_rest.py download <ISSUE> --dest <dir> [--match "*.png"] [--id-prefix]
                                                      # downloads attachments (already present with the same size → skipped); prints each file's id;
                                                      # --id-prefix: saves the name as <id>-<original name>. If a login /
                                                      # two-factor authentication page is received instead of the file (login page marker, or HTML when the file
                                                      # is not .html) → that file is not written, downloading of later files stops, exit 4.
                                                      # A byte count different from Jira's 'size' → that file is not written (exit 1).
                                                      # jira.attachments_download = false → no download, exit 4 (use the file the user provides)
  python3 jira_rest.py myself                         # checks the token
  python3 jira_rest.py user "<name or email>"         # finds a user to mention (Cloud: accountId, Server: name)
  python3 jira_rest.py project [<KEY>]                # the project's issue types (name, id, subtask)
  python3 jira_rest.py issue-types [<KEY>] [-o out.json]   # like project, can write JSON
  python3 jira_rest.py link-types | priorities | statuses [<KEY>]
  python3 jira_rest.py xray-add    [set|plan|exec|plan-exec] <KEY> <TEST|EXEC> [...]   # no kind given = exec
  python3 jira_rest.py xray-remove [set|plan|exec|plan-exec] <KEY> <TEST|EXEC> [...]
                                                      # reads the list back to check; a test that could not be added/removed → exit 1
  python3 jira_rest.py xray-plan-exec <PLAN> <EXEC> [...]   # attaches Executions to a Test Plan (= xray-add plan-exec)
  python3 jira_rest.py plan-done <PLAN> [--done <status>] [--dry-run [--will-done EXEC ...]]
                                                      # every Execution of the Plan is in the Done status (default jira.statuses.done)
                                                      # → move the Plan to Done then read back; if an Execution is not Done → print key +
                                                      # name + status, exit 3, no transition; Plan has no Execution / cannot be
                                                      # read (wrong key·missing permission 403/404 told apart from a temporary Jira error 5xx/429, already
                                                      # retried) → exit 1. --will-done (--dry-run only): treat those Executions as
                                                      # Done (preview before moving the Executions)
  python3 jira_rest.py xray-steps <TEST>              # prints the steps (Action/Data/Expected) of a Test issue
  python3 jira_rest.py xray-tests set|exec <KEY> [--label L] [--not-label L] [--steps] [-o out.json]
                                                      # tests of a Test Set / Execution (Cloud + Server; replaces JQL testSetTests)
                                                      # --steps: include steps + the "Waiting on BA QA#n" numbers + the Blocking-question label (needs -o)
  python3 jira_rest.py xray-runs <EXEC> [-o runs.json]   # test run status (TODO/PASS/FAIL…) + defects of every test in the Execution
  python3 jira_rest.py xray-run <EXEC> <TEST>         # test run: status, defects, comment, steps in the run (checks whether the run keeps old steps)
  python3 jira_rest.py xray-folders [<PROJECT>] [--path "/A/B"] [-o out.json]   # Test Repository tree (--path: only that folder)
  python3 jira_rest.py xray-folder "<path>" <TEST> [...] [--project KEY]   # creates the folder if missing + moves the tests into it
  python3 jira_rest.py xray-folder-create "<path>" [--project KEY]          # creates every missing level (already there → reused)
  python3 jira_rest.py check [--jira-only]            # quick check of the Jira connection (+ Xray, Xray issue types) per qa-config.json

Env: JIRA_TOKEN (+ JIRA_EMAIL for Cloud). Xray Cloud: XRAY_CLIENT_ID, XRAY_CLIENT_SECRET. Tokens are never saved to files.
Env JIRA_TOKEN_FILE=<1-line token file, chmod 600> can replace JIRA_TOKEN (no need to paste the token into a command/chat).
Error 401 → wrong/expired token; 403 → missing permission (or wrong path); can't write the -o file → path error, not a token problem.
Exit: 0 = done · 1 = HTTP/network error/missing token, or a test that could not be added/removed · 2 = wrong syntax
· 3 = plan-done: some Execution is not Done yet (Plan is not moved)
· 4 = transition changed the status but the comment failed (prints the `comment` command to rerun) or the comment was sent but reading back
failed/differs (do NOT write again — avoids duplicates, check with get --comments); the status is not changed a second time
· 4 = download did not get the real file (login/two-factor authentication page, or jira.attachments_download = false) →
use the file the user provides or the copy saved in the workspace; if missing, report the missing input.
"""
import argparse, fnmatch, json, os, re, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qak_common as Q  # noqa: E402

# "Waiting on BA #3", "Waiting on BA QA#3, QA#5", part "QA#3b" (same as qa_runs.py in the Full kit)
WAITING_BA_RX = re.compile(r"Waiting on BA\s+((?:(?:QA)?\s*#\s*\d+[a-z]?(?![^\W\d_])[\s,;/&]*(?:and\s+)?)+)")


def wfile(path, txt):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(txt)
    except OSError as e:
        sys.exit(f"❌ Jira read OK, can't write {path} ({e.strerror or e}): wrong path/permission, not a token error")


def out(obj, path=None):
    if path:
        wfile(path, json.dumps(obj, ensure_ascii=False, indent=1))
        print(f"✅ → {path}")
    else:
        print(json.dumps(obj, ensure_ascii=False, indent=1))


def split_fields(*parts):
    out = []
    for p in parts:
        for x in (p if isinstance(p, list) else [p]):
            for f in str(x or "").split(","):
                if f.strip() and f.strip() not in out:
                    out.append(f.strip())
    return out


def cmd_get(a, j):
    fields = ",".join(split_fields(a.fields, a.fields_opt)) or \
        "summary,description,status,reporter,assignee,issuelinks,subtasks,attachment,labels,updated,priority,issuetype,parent"
    if a.comments and "comment" not in fields:
        fields += ",comment"
    out(j.get_issue(a.issue, fields, expand=a.expand), a.output)


def cmd_linked(a, j):
    L = j.linked(a.story)
    if a.json:
        print(json.dumps(L, ensure_ascii=False, indent=1))
        return
    for kind, name in (("set", "Test Set"), ("plan", "Test Plan"), ("exec", "Test Execution"), ("bug", "Bug"), ("other", "Other")):
        for r in L[kind]:
            print(f"{name}\t{r['key']}\t{r['status']}\t{r['link']}\t{r['summary']}")
    if not any(L.values()):
        print("(no issues linked to the Story)")


def cmd_search(a, j):
    fields = ",".join(split_fields(a.fields)) or "summary,status,labels,issuetype"
    want = None if a.all else (a.limit if a.limit is not None else a.max)
    iss = j.search(a.jql, fields=fields, max_results=want, start=a.start)
    total = getattr(j, "last_total", None)
    more = getattr(j, "last_more", False) or (total is not None and a.start + len(iss) < total)
    note = (f"({len(iss)}/{total if total is not None else '?'} issues, from {a.start}"
            + (f" — more left: --start {a.start + len(iss)} or --all" if more else "") + ")")
    if a.output:
        out(iss, a.output)
        print(f"{len(iss)} issue")
        print(note, file=sys.stderr)
        return
    for it in iss:
        f = it.get("fields") or {}
        print(f"{it['key']}\t{(f.get('issuetype') or {}).get('name')}\t{(f.get('status') or {}).get('name')}\t{f.get('summary', '')}")
    print(f"— {len(iss)} issue")
    if more or a.start:
        print(note, file=sys.stderr)


def cmd_comment(a, j):
    txt = open(a.file, encoding="utf-8").read().strip()
    if not txt:
        sys.exit("❌ the comment file is empty")
    if a.edit:
        a.id = a.edit
        return cmd_edit_comment(a, j)
    r = j.comment(a.issue, txt)
    print(f"✅ Commented on {a.issue} (id {r.get('id')})")


def cmd_get_desc(a, j):
    d = (j.get_issue(a.issue, "description").get("fields") or {}).get("description") or ""
    if not isinstance(d, str):
        sys.exit("❌ the description is not a wiki string (Jira Cloud API v3/ADF?) — the tool uses REST v2")
    wfile(a.output, d)
    print(f"✅ {a.issue}: description {len(d)} characters → {a.output}")


def cmd_set_desc(a, j):
    new = open(a.file, encoding="utf-8").read()
    if not new.strip():
        sys.exit("❌ the description file is empty")
    j.update(a.issue, {"fields": {"description": new}})
    got = (j.get_issue(a.issue, "description").get("fields") or {}).get("description") or ""
    same = got.replace("\r\n", "\n").strip() == new.replace("\r\n", "\n").strip()
    h1 = sum(1 for l in got.split("\n") if l.startswith("# "))
    print(("✅ " if same else "❌ ") + f"{a.issue}: description written, read back {'matches' if same else 'DIFFERS from what was sent'} · {h1} '#' blocks")
    if not same:
        sys.exit(1)


def cmd_comments(a, j):
    cs = (j.get_issue(a.issue, "comment").get("fields") or {}).get("comment", {}).get("comments", [])
    rows = [{"id": c.get("id"), "author": (c.get("author") or {}).get("displayName"), "created": c.get("created"),
             "body": c.get("body") if isinstance(c.get("body"), str) else ""} for c in cs]
    if a.output:
        wfile(a.output, json.dumps(rows, ensure_ascii=False, indent=1))
    for r in rows:
        print(f"{r['id']}\t{(r['created'] or '')[:16]}\t{r['author']}\t{(r['body'] or '').splitlines()[0][:100] if r['body'] else ''}")
    if a.id:
        body = next((r["body"] for r in rows if str(r["id"]) == str(a.id)), None)
        if body is None:
            sys.exit(f"❌ Comment {a.id} not found")
        wfile(a.save, body)
        print(f"✅ comment {a.id} → {a.save}")


def cmd_edit_comment(a, j):
    new = open(a.file, encoding="utf-8").read().strip()
    if not new:
        sys.exit("❌ the file is empty")
    j.api("PUT", f"/issue/{a.issue}/comment/{a.id}", {"body": new})
    got = j.api("GET", f"/issue/{a.issue}/comment/{a.id}").get("body") or ""
    same = got.replace("\r\n", "\n").strip() == new.replace("\r\n", "\n").strip()
    print(("✅ " if same else "❌ ") + f"{a.issue} comment {a.id}: {'edited, read back matches' if same else 'read back DIFFERS from what was sent'}")
    if not same:
        sys.exit(1)


def cmd_transitions(a, j):
    for t in j.transitions(a.issue):
        print(f"{t.get('id')}\t{t.get('name')}\t→ {(t.get('to') or {}).get('name')}")


def cmd_transition(a, j):
    """Change status, then (if there is a comment) write the comment with a separate command and read it back. Don't send the comment along with the transition command:
    Jira ignores it when the transition screen has no comment field yet still returns 204."""
    txt = None
    if a.comment is not None or a.comment_file:
        txt = (a.comment if a.comment is not None else open(a.comment_file, encoding="utf-8").read()).strip() or None
        if txt is None:
            print("⚠️ empty comment — only changing status, no comment written", file=sys.stderr)
    tr = j.transition(a.issue, a.status)
    name = (tr.get("to") or {}).get("name") or tr.get("name")
    print(f"✅ {a.issue} → {name}")
    if txt is None:
        return

    def fail(why):
        cf = a.comment_file
        if not cf:                                                    # --comment string → save to a file so the rerun command is usable
            cf = f"comment-{a.issue}-{time.strftime('%Y%m%d-%H%M%S')}.txt"
            try:
                with open(cf, "w", encoding="utf-8") as fh:
                    fh.write(txt + "\n")
            except OSError:
                cf = "<file containing the comment text>"
        print(f"❌ {a.issue}: status ALREADY changed → {name}, NO comment yet ({why}). Not changing the status a second time — "
              f"write the comment separately: python3 jira_rest.py comment {a.issue} {cf}", file=sys.stderr)
        sys.exit(4)

    def unsure(cid, why):                                             # sent but read-back is uncertain → don't suggest writing again
        print(f"❌ {a.issue}: status ALREADY changed → {name}; comment {cid} WAS sent but {why}. Do NOT write again right away — check with "
              f"`python3 jira_rest.py get {a.issue} --comments` (run `comment` only if it is really missing)", file=sys.stderr)
        sys.exit(4)

    try:
        r = j.comment(a.issue, txt)
    except Q.JiraError as e:
        fail(str(e)[:200])
    cid = r.get("id") if isinstance(r, dict) else None
    if not cid:
        fail(f"Jira returned no comment id: {Q.short(r, 200)}")
    st, res = j.req("GET", f"/rest/api/2/issue/{a.issue}/comment/{cid}")
    got = res.get("body") if st == 200 and isinstance(res, dict) else None
    if not isinstance(got, str):
        unsure(cid, f"read-back failed with HTTP {st}")
    norm = lambda x: re.sub(r"\s+", " ", x).strip()[:60]
    if norm(got) != norm(txt):
        unsure(cid, f"read-back differs from the sent text (“{got.strip()[:60]}”)")
    print(f"✅ comment {cid} — read back: “{got.strip()[:60]}{'…' if len(got.strip()) > 60 else ''}”")


def _tmp_err(st):
    return st is None or st == 429 or st >= 500                       # temporary error / network


def _why(st):
    if _tmp_err(st):
        return "Jira temporary error (already retried) — rerun in a few minutes"
    if st == 401:
        return "wrong or expired token"
    return "wrong key or the token has no permission to view (check the key; if permission is missing → ask for access)"


def _get_retry(j, path, tries=3):
    for i in range(tries):                                            # retry 5xx/429
        st, res = j.req("GET", path)
        if not _tmp_err(st) or i == tries - 1:
            return st, res
        time.sleep(i + 1)


def _issue(j, key, fields="status,summary,issuetype"):
    return _get_retry(j, f"/rest/api/2/issue/{key}?fields={fields}")


def _st(res):
    return (((res or {}).get("fields") or {}).get("status") or {}).get("name", "?") if isinstance(res, dict) else "?"


def cmd_plan_done(a, j):
    """Only move the Plan when every Execution of the Plan is at --done, then read back; if not fully read → exit 1. --will-done (--dry-run only):
    treat those Executions as Done (preview, before moving the Executions)."""
    done = a.done or Q.cfg("jira.statuses.done", "Done")
    want, no = done.lower(), ". Status not changed."
    will = {x.upper() for x in re.split(r"[,\s]+", " ".join(a.will_done or [])) if x}
    if will and not a.dry_run:
        sys.exit("❌ --will-done is only used with --dry-run (the real run happens after the Executions are moved)")
    st, pl = _issue(j, a.plan)
    if st != 200 or not isinstance(pl, dict):
        sys.exit(f"❌ Can't read Test Plan {a.plan} (HTTP {st}): {_why(st)}{no}")
    P = pl.get("key") or a.plan                                       # key returned by Jira
    typ = ((pl.get("fields") or {}).get("issuetype") or {}).get("name", "?")
    plan_type = Q.cfg("xray.test_plan_issue_type", "Test Plan")
    if typ.lower() != plan_type.lower():
        sys.exit(f"❌ {P} is '{typ}', not {plan_type} — wrong key{no}")
    pst = _st(pl)
    X = Q.make_xray(j)
    execs = None
    for i in range(3):
        try:
            execs = sorted(k for k in X._members("plan-exec", P) if k)
            break
        except Q.JiraError as e:
            m = re.search(r"HTTP (\d{3})", str(e))
            code = int(m.group(1)) if m else None
            if (code is not None and not _tmp_err(code)) or i == 2:
                sys.exit(f"❌ Can't read the Executions of Test Plan {P}" + (f" (HTTP {code}): {_why(code)}" if code else f": {str(e)[:200]}")
                         + no)
            time.sleep(i + 1)
    if not execs:
        sys.exit(f"❌ Test Plan {P} ({pst}) has no Execution yet — attach one with `xray-plan-exec {P} <EXEC>` or tell the user{no}")
    extra = will - {e.upper() for e in execs}
    if extra:
        sys.exit(f"❌ --will-done {', '.join(sorted(extra))} not in Plan {P} ({', '.join(execs)})")
    rows, bad = [], []
    for e in execs:
        st, x = _issue(j, e, "status,summary")
        if st != 200:
            bad.append(f"{e} (HTTP {st}: {_why(st)})")
            continue
        s_ = _st(x)
        soon = e.upper() in will and s_.lower() != want
        rows.append((e, s_ + (f" → about to be {done}" if soon else ""), ((x.get("fields") or {}).get("summary") or "")[:80],
                     s_.lower() == want or e.upper() in will))
    if bad:
        sys.exit(f"❌ Can't read the Execution status of {P}: {'; '.join(bad)}{no}")
    print(f"Test Plan {P} ({pst}) — {len(rows)} Execution: " + ", ".join(f"{k} {s_}" for k, s_, _, _ in rows))
    left = [r for r in rows if not r[3]]
    if left:
        print(f"❌ {len(left)} Execution(s) not {done} yet → keeping Plan {pst}, not moving:", file=sys.stderr)
        for k, s_, t, _ in left:
            print(f"- {k} \"{t}\": {s_}", file=sys.stderr)
        sys.exit(3)
    if pst.lower() == want:
        print(f"✅ Every Execution is {done}; Test Plan {P} is already {pst} — no need to move")
        return
    if a.dry_run:
        print(f"[dry-run] → will move Test Plan {P} {pst} → {done} (nothing written yet)")
        return
    try:
        j.transition(P, done)
    except Q.JiraError as e:
        sys.exit(f"❌ Move {P} → {done}: {str(e)[:300]} — read the status back before retrying{no if 'no transition' in str(e) else ''}")
    st, x = _issue(j, P, "status")
    now = _st(x) if st == 200 else f"? (HTTP {st})"
    if now.lower() != want:
        sys.exit(f"❌ Move {P} → {done} was sent but read-back shows {now} — see the issue history, don't move a second time")
    print(f"✅ Test Plan {P} {pst} → {now} (read back)")


def cmd_create(a, j):
    sb = json.load(open(a.file, encoding="utf-8"))
    if "fields" not in sb:
        sys.exit('❌ The file must be a Jira body like {"fields": {...}}')
    r = j.api("POST", "/issue", sb)
    print(f"✅ {r.get('key')}")


def cmd_update(a, j):
    j.update(a.issue, json.load(open(a.file, encoding="utf-8")))
    print(f"✅ {a.issue}")


def cmd_link(a, j):
    j.link(a.link_type, a.inward, a.outward)
    print(f"✅ {a.inward} {a.link_type} {a.outward}")


def cmd_attach(a, j):
    for f in a.files:
        j.attach(a.issue, f)
        print(f"✅ {os.path.basename(f)}")


LOGIN_STRONG = (b"<title>log in", b"two factor", b"/plugins/servlet/twofactor", b"validate_otp", b"id.atlassian.com/login")
LOGIN_WEAK = (b"login.jsp", b"2fa", b"two-factor", b'id="login-form"', b'name="os_username"', b"<form")


def login_page(data, filename, ctype=""):
    """Login / two-factor authentication page received instead of the file (Jira forces a re-login on the file download path). Checks the first 256 KB.
    File is not .html but received an HTML document → treat as a login page; a real .html file is judged only by markers + form."""
    low = bytes(data[:262144]).lower()
    strong = any(m in low for m in LOGIN_STRONG)
    if filename.lower().endswith((".html", ".htm")):
        return strong and b"<form" in low
    is_html = low.lstrip()[:15].startswith((b"<!doctype html", b"<html"))
    return strong or is_html or ("text/html" in (ctype or "").lower() and any(m in low for m in LOGIN_WEAK))


def cmd_download(a, j):
    import urllib.request
    if Q.cfg("jira.attachments_download", True) is False:
        print("ℹ️ jira.attachments_download = false → not downloading attachments from Jira; use the file the user gives or the copy kept in the workspace")
        sys.exit(4)
    os.makedirs(a.dest, exist_ok=True)
    iss = j.get_issue(a.issue, "attachment")
    atts = (iss.get("fields") or {}).get("attachment") or []
    if a.match:
        atts = [x for x in atts if fnmatch.fnmatch(x.get("filename", ""), a.match)]
    names, bad, blocked = set(), 0, False
    for at in atts:
        aid = at.get("id")
        fn = os.path.basename(at.get("filename") or f"att-{aid}")
        if a.id_prefix:
            fn = f"{aid}-{fn}"
        if fn in names:                                               # same name → append the id
            root, ext = os.path.splitext(fn)
            fn = f"{root}-{aid}{ext}"
        names.add(fn)
        p = os.path.join(a.dest, fn)
        if blocked:
            print(f"⏭ id {aid} {fn}: skipped (login page seen)")
            continue
        size = at.get("size")
        if os.path.exists(p) and size is not None and os.path.getsize(p) == size:
            print(f"⏭ id {aid} {fn} (already exists, same size)")
            continue
        try:
            req = urllib.request.Request(at["content"], headers={"Authorization": j.auth, "Accept": "*/*"})
            with Q._OPENER.open(req, timeout=120) as r:   # redirect to another host (media) → don't carry the token
                data, ctype = r.read(), r.headers.get("Content-Type", "")
        except Exception as e:
            bad += 1
            print(f"❌ id {aid} {fn}: {e}")
            continue
        if login_page(data, fn, ctype):
            print(f"❌ id {aid} {fn}: received a login/two-factor page instead of the file ({len(data)} bytes, Jira says {size}) — "
                  "file not written, download stopped. Use the file the user gives or the copy kept in the workspace")
            bad, blocked = bad + 1, True
            continue
        if size is not None and len(data) != size:
            print(f"❌ id {aid} {fn}: byte count differs from Jira ({len(data)} bytes, Jira says {size}) — file not written")
            bad += 1
            continue
        try:
            with open(p, "wb") as fh:
                fh.write(data)
        except OSError as e:
            sys.exit(f"❌ can't write {p} ({e.strerror or e}): wrong --dest/permission, not a token error")
        print(f"✅ id {aid} {fn} ({len(data)} byte) → {p}")
    print(f"{len(atts)} attachments" + (f" matching '{a.match}'" if a.match else ""))
    if blocked:
        sys.exit(4)
    if bad:
        sys.exit(1)


def cmd_myself(a, j):
    me = j.myself()
    print(json.dumps({"deployment": "cloud" if j.cloud else "server", "name": me.get("name"),
                      "accountId": me.get("accountId"), "displayName": me.get("displayName"),
                      "email": me.get("emailAddress")}, ensure_ascii=False))


def cmd_user(a, j):
    for u in j.find_users(a.query)[:10]:
        print(json.dumps({"displayName": u.get("displayName"), "name": u.get("name"), "account_id": u.get("accountId"),
                          "email": u.get("emailAddress"), "mention": j.mention(u)}, ensure_ascii=False))


def cmd_project(a, j):
    k = a.key or Q.project_key()
    p = j.project(k)
    print(f"Project {p.get('key')} (id {p.get('id')}) — {p.get('name')}")
    for it in p.get("issueTypes", []):
        print(f"  {it.get('id')}\t{it.get('name')}\t{'subtask' if it.get('subtask') else ''}")
    if getattr(a, "output", None):
        out([{"id": t.get("id"), "name": t.get("name"), "subtask": bool(t.get("subtask"))} for t in p.get("issueTypes", [])], a.output)


def cmd_link_types(a, j):
    for t in j.api("GET", "/issueLinkType").get("issueLinkTypes", []):
        print(f"{t.get('name')}\toutward: {t.get('outward')}\tinward: {t.get('inward')}")


def cmd_priorities(a, j):
    for p in j.api("GET", "/priority"):
        print(p.get("name"))


def cmd_statuses(a, j):
    k = a.key or Q.project_key()
    for it in j.api("GET", f"/project/{k}/statuses"):
        print(f"{it.get('name')}: " + ", ".join(s.get("name") for s in it.get("statuses", [])))


KINDS = ("set", "plan", "exec", "plan-exec")
KIND_NAME = {"set": "Test Set", "plan": "Test Plan", "exec": "Execution", "plan-exec": "Test Plan (Execution)"}


def parse_kind(args, cmd):
    """xray-add [set|plan|exec|plan-exec] <KEY> T… — no kind → exec (old syntax `xray-add <EXEC> T…`)."""
    kind, rest = (args[0], args[1:]) if args and args[0] in KINDS else ("exec", args)
    if len(rest) < 2:
        sys.exit(f"❌ syntax: {cmd} [set|plan|exec|plan-exec] <KEY> <TEST> [TEST...]")
    return kind, rest[0], [t for v in rest[1:] for t in v.split(",") if t]


def xray_edit(x, add, kind, key, tests):
    """Add/remove then read the list back to check. Returns the number of tests not right (or -1 when it could not read back and there were errors)."""
    bad = (x.add_tests if add else x.remove_tests)(kind, key, tests)
    have = x.members(kind, key)
    for t in tests:
        good = have is not None and ((t in have) == add)
        print(f"{'✅' if good else ('❔' if have is None else '❌')} {KIND_NAME[kind]} {key} {'+' if add else '−'} {t}")
    if have is None:
        print(f"⚠️ could not read back the list of {key} to check")
    if bad:
        print("ℹ️ " + "\nℹ️ ".join(bad), file=sys.stderr)
    miss = [t for t in tests if have is not None and (t in have) != add]
    return len(miss) or (-1 if bad and have is None else 0)


def cmd_xray(a, j):
    x = Q.make_xray(j)
    if a.cmd in ("xray-add", "xray-remove", "xray-plan-exec"):
        if a.cmd == "xray-plan-exec":
            kind, key, tests = "plan-exec", a.plan, [t for v in a.execs for t in v.split(",") if t]
        else:
            kind, key, tests = parse_kind(a.args, a.cmd)
        if xray_edit(x, a.cmd != "xray-remove", kind, key, tests):
            sys.exit(1)
    elif a.cmd == "xray-run":
        r = x.get_run(a.exec, a.test)
        if not r:
            sys.exit(f"❌ Test run {a.test} not found in {a.exec}")
        print(f"{a.test} @ {a.exec}: {r['status']} (id {r['id']}) · defect: {', '.join(r['defects']) or '—'}")
        print("--- comment\n" + (r.get("comment") or "(empty)"))
        for i, st in enumerate(r.get("steps") or [], 1):
            print(f"--- step {i} (trong run)\nAction: {st['action']}\nData: {st['data']}\nExpected: {st['result']}")
        if not r.get("steps"):
            print("(the API returns no run steps — see the Xray UI)")
    elif a.cmd == "xray-tests":
        if a.steps and not a.output:
            sys.exit("❌ --steps needs -o <file.json>")
        iss = (x.set_tests if a.kind == "set" else x.exec_tests)(a.key, ("summary", "labels", "status", "priority"))
        iss = x.filter_labels(iss, a.label or [], a.not_label or [])
        rows = [{"key": i["key"], "summary": i["fields"].get("summary", ""), "labels": i["fields"].get("labels") or [],
                 "status": ((i["fields"].get("status") or {}).get("name", ""))} for i in iss]
        if a.steps:
            st = x.steps_many([r["key"] for r in rows]) if rows else {}
            for r in rows:
                r["steps"] = [{"action": s["action"], "data": s["data"], "result": s["result"]} for s in st.get(r["key"], [])]
                txt = " ".join(s["action"] + " " + s["result"] for s in r["steps"]) + " " + r["summary"]
                r["waiting_ba"] = sorted({int(n) for m in WAITING_BA_RX.finditer(txt) for n in re.findall(r"#\s*(\d+)", m.group(1))})
                r["waiting_ba_blocking"] = Q.label("waiting_ba_blocking", "waiting-ba-blocking") in r["labels"]
                if not r["steps"]:
                    print(f"⚠️ {r['key']}: no steps", file=sys.stderr)
        if a.output:
            wfile(a.output, json.dumps(rows, ensure_ascii=False, indent=1))
        for r in rows:
            print(f"{r['key']}\t{r['status']}\t{','.join(r['labels'])}\t{r['summary']}")
        print(f"— {len(rows)} test", file=sys.stderr)
    elif a.cmd == "xray-runs":
        runs = x.exec_runs(a.exec)
        rows = [{"test": k, "status": r.get("status"), "defects": r.get("defects") or [], "summary": r.get("summary", ""),
                 "labels": r.get("labels") or []} for k, r in runs.items()]
        if a.output:
            json.dump(rows, open(a.output, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        cnt = {}
        for r in rows:
            cnt[r["status"]] = cnt.get(r["status"], 0) + 1
            print(f"{r['test']}\t{r['status']}\t{','.join(r['defects']) or '—'}\t{r['summary']}")
        print(f"— {len(rows)} test · " + " · ".join(f"{k} {v}" for k, v in sorted(cnt.items())), file=sys.stderr)
        if not rows:
            sys.exit(f"⚠️ {a.exec}: no tests (empty Execution or wrong key)")
    elif a.cmd == "xray-steps":
        sts = x.steps(a.test)
        if sts is None:
            sys.exit(f"❌ Could not read the steps of {a.test}")
        for i, s in enumerate(sts, 1):
            print(f"--- step {i}\nAction: {s['action']}\nData: {s['data']}\nExpected: {s['result']}")
    elif a.cmd == "xray-folders":
        tree = x.folder_tree(a.project or Q.project_key())
        if a.path:
            want = "/" + "/".join(p.strip() for p in a.path.split("/") if p.strip())
            tree = [f for f in tree if f.get("path") == want]
            if not tree:
                sys.exit(f"❌ no folder {want}")
        if a.output:
            out(tree, a.output)
        for f in tree:
            print(f"{f.get('path')}\t{f.get('id', '')}\t{f.get('tests', '')}")
    elif a.cmd == "xray-folder":
        bad = x.add_to_folder(a.project or Q.project_key(), a.path, a.tests)
        print("\n".join(f"❌ {b}" for b in bad) if bad else f"✅ {a.path}: {', '.join(a.tests)}")
        if bad:
            sys.exit(1)
    elif a.cmd == "xray-folder-create":
        path = "/" + "/".join(p.strip() for p in a.path.split("/") if p.strip())
        fid = x.ensure_folder(a.project or Q.project_key(), path)
        print(f"✅ {path}\t{fid}")


def cmd_check(a, j):
    c = Q.config()
    print(f"qa-config.json: {c.get('_path', 'NOT FOUND')}")
    me = j.myself()
    print(f"✅ Jira {'Cloud' if j.cloud else 'Server/DC'} {j.base} — signed in as: {me.get('displayName')}")
    k = Q.project_key()
    if k:
        p = j.project(k)
        types = {t.get("name") for t in p.get("issueTypes", [])}
        print(f"✅ Project {k}: {len(types)} issue type")
        need = list(Q.cfg("jira.story_issue_types", ["Story"]))
        if not a.jira_only:
            need += [Q.cfg("xray.test_issue_type", "Test"), Q.cfg("xray.test_set_issue_type", "Test Set"),
                     Q.cfg("xray.test_plan_issue_type", "Test Plan"), Q.cfg("xray.test_execution_issue_type", "Test Execution")]
        miss = [n for n in need if n not in types]
        for n in need:
            print(("  ✅ " if n in types else "  ❌ missing issue type ") + n)
        print("  Issue types in the project: " + ", ".join(sorted(types)))
    else:
        miss = []
        print("⚠️ No jira.project_key in qa-config.json yet")
    if a.jira_only:
        if miss:
            sys.exit(1)
        return
    try:
        x = Q.make_xray(j)
        if x.kind == "cloud":
            x.token()
            print(f"✅ Xray Cloud {x.base} — authenticated")
        else:
            st, r = j.req("GET", "/rest/raven/1.0/api/settings/teststatuses")
            print(("✅ Xray Server/DC — test statuses readable: " + ", ".join(s.get("name", "") for s in r))
                  if st == 200 and isinstance(r, list) else f"⚠️ Xray Server/DC: HTTP {st} (check the Xray add-on / permissions)")
    except SystemExit as e:
        msg = e.code if isinstance(e.code, str) else "see the error above"
        print(f"❌ Xray is not connected yet: {msg}")
        sys.exit(1)
    if miss:
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    sp = ap.add_subparsers(dest="cmd", required=True)
    g = sp.add_parser("get"); g.add_argument("issue"); g.add_argument("fields", nargs="*"); g.add_argument("--comments", action="store_true")
    g.add_argument("--fields", dest="fields_opt", help="a,b,c (same meaning as the positional field)")
    g.add_argument("--expand", help="E.g. names (id field → name) · changelog · renderedFields"); g.add_argument("-o", "--output")
    lk = sp.add_parser("linked"); lk.add_argument("story"); lk.add_argument("--json", action="store_true")
    s = sp.add_parser("search"); s.add_argument("jql"); s.add_argument("--fields"); s.add_argument("--max", type=int, default=200); s.add_argument("-o", "--output")
    s.add_argument("--limit", type=int, help="= --max"); s.add_argument("--start", type=int, default=0, help="skip the first N results")
    s.add_argument("--all", action="store_true", help="get everything, no limit")
    c = sp.add_parser("comment"); c.add_argument("issue"); c.add_argument("file"); c.add_argument("--edit", metavar="COMMENT_ID")
    gd = sp.add_parser("get-desc"); gd.add_argument("issue"); gd.add_argument("-o", "--output", required=True)
    sd = sp.add_parser("set-desc"); sd.add_argument("issue"); sd.add_argument("file")
    cl = sp.add_parser("comments"); cl.add_argument("issue"); cl.add_argument("-o", "--output")
    cl.add_argument("--id", help="saves one comment to a file (--save)"); cl.add_argument("--save")
    ec = sp.add_parser("edit-comment"); ec.add_argument("issue"); ec.add_argument("id"); ec.add_argument("file")
    t = sp.add_parser("transitions"); t.add_argument("issue")
    tr = sp.add_parser("transition"); tr.add_argument("issue"); tr.add_argument("status"); tr.add_argument("--comment"); tr.add_argument("--comment-file")
    cr = sp.add_parser("create"); cr.add_argument("file")
    u = sp.add_parser("update"); u.add_argument("issue"); u.add_argument("file")
    l = sp.add_parser("link"); l.add_argument("link_type"); l.add_argument("inward"); l.add_argument("outward")
    at = sp.add_parser("attach"); at.add_argument("issue"); at.add_argument("files", nargs="+")
    dl = sp.add_parser("download"); dl.add_argument("issue"); dl.add_argument("--dest", required=True); dl.add_argument("--match")
    dl.add_argument("--id-prefix", action="store_true", help="save as <id>-<original file name>")
    sp.add_parser("myself")
    us = sp.add_parser("user"); us.add_argument("query")
    pr = sp.add_parser("project"); pr.add_argument("key", nargs="?")
    it_ = sp.add_parser("issue-types"); it_.add_argument("key", nargs="?"); it_.add_argument("-o", "--output")
    sp.add_parser("link-types"); sp.add_parser("priorities")
    stt = sp.add_parser("statuses"); stt.add_argument("key", nargs="?")
    for name in ("xray-add", "xray-remove"):
        x = sp.add_parser(name); x.add_argument("args", nargs="+", metavar="[set|plan|exec|plan-exec] KEY TEST")
    xpe = sp.add_parser("xray-plan-exec"); xpe.add_argument("plan"); xpe.add_argument("execs", nargs="+")
    pd = sp.add_parser("plan-done"); pd.add_argument("plan"); pd.add_argument("--dry-run", action="store_true")
    pd.add_argument("--done", help="Done status of the Execution/Plan (default jira.statuses.done, then Done)")
    pd.add_argument("--will-done", nargs="+", metavar="EXEC", help="--dry-run only: treat these Executions as Done (about to be moved)")
    xs = sp.add_parser("xray-steps"); xs.add_argument("test")
    xt = sp.add_parser("xray-tests"); xt.add_argument("kind", choices=["set", "exec"]); xt.add_argument("key")
    xt.add_argument("--label", action="append"); xt.add_argument("--not-label", action="append"); xt.add_argument("-o", "--output")
    xt.add_argument("--steps", action="store_true", help="include steps + the \"Waiting on BA QA#n\" numbers (written to -o)")
    xrs = sp.add_parser("xray-runs"); xrs.add_argument("exec"); xrs.add_argument("-o", "--output")
    xr_ = sp.add_parser("xray-run"); xr_.add_argument("exec"); xr_.add_argument("test")
    xf = sp.add_parser("xray-folders"); xf.add_argument("project", nargs="?"); xf.add_argument("--path"); xf.add_argument("-o", "--output")
    xg = sp.add_parser("xray-folder"); xg.add_argument("path"); xg.add_argument("tests", nargs="+"); xg.add_argument("--project")
    xc = sp.add_parser("xray-folder-create"); xc.add_argument("path"); xc.add_argument("--project")
    ck = sp.add_parser("check"); ck.add_argument("--jira-only", action="store_true", help="only check Jira (not Xray)")
    a = ap.parse_args()
    Q.config(a.config)
    j = Q.Jira()
    fn = {"get": cmd_get, "search": cmd_search, "comment": cmd_comment, "transitions": cmd_transitions,
          "transition": cmd_transition, "create": cmd_create, "update": cmd_update, "link": cmd_link, "attach": cmd_attach,
          "download": cmd_download, "myself": cmd_myself, "user": cmd_user, "project": cmd_project, "issue-types": cmd_project,
          "link-types": cmd_link_types, "priorities": cmd_priorities, "statuses": cmd_statuses, "check": cmd_check,
          "linked": cmd_linked, "get-desc": cmd_get_desc, "set-desc": cmd_set_desc,
          "comments": cmd_comments, "edit-comment": cmd_edit_comment, "plan-done": cmd_plan_done}.get(a.cmd, cmd_xray)
    try:
        fn(a, j)
    except Q.JiraError as e:
        m = re.search(r"HTTP (40[13])\b", str(e))
        hint = {"401": "wrong/expired token", "403": "missing permission or wrong path (a wrong token returns 401)"}
        sys.exit(f"❌ {e}" + (f" → {hint[m.group(1)]}" if m else ""))


if __name__ == "__main__":
    main()
