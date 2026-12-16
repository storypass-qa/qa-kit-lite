#!/usr/bin/env python3
"""review_tool.py — tools for the /qa-story-review skill (Jira Cloud + Server/DC, Xray Cloud + Server/DC).

Commands:
  figma-text <metadata> [-o figma_text.json]   Gets the text of each frame from the Figma get_metadata output (raw XML or JSON)
  number   review.json                          Numbering: Blocking/Unclear → 1,2,3… (continuing old numbers); Suggestion → S1,S2…
                                                Writes `numbering` if missing: new review "qa" (prints QA#n), already-posted review "plain" (#n)
  validate review.json                          Checks the schema before approval/posting (ask, people, parts)
  comment  review.json [--round N] -o c.txt     Jira wiki comment (only unposted Blocking/Unclear items);
                                                with `people` → groups questions by role, tags the right people of each role
  followup review.json [--all] -o f.txt         Settle comment: settled (not announced yet) / still open / new questions
  resolve  review.json answers.json [--source "pasted by the user in chat YYYY-MM-DD hh:mm"] [--date YYYY-MM-DD] [-o f.txt] [--dry-run]
                                                Settles SEVERAL questions/parts at once → updates review.json + 1 settle comment (f.txt)
  md       review.json -o <folder>/story-review.md   Report saved to the workspace
  post     <STORY> <file.txt> [--review r.json --kind questions|followup] [--round N] [--dry-run]
                                                POST comment → prints the comment id; --review: marks the #n/QA#n questions in the
                                                comment as posted + saves the id; followup: marks the questions/parts in the "Settled" section as `announced`
  people   <STORY> --review r.json [--set BA=<user> --set BE=<user1>,<user2> …]
                                                Fills reporter/assignee (name + the right tag id for Cloud/Server) into review.json;
                                                --set: looks the user up and writes `people` by role (BA · PO · BE · FE · Design)
  posted   <file.txt> --review r.json [--kind questions|followup] [--note "…"] [--date ISO]
                                                Level 0 (no token): the user pasted the comment into Jira THEMSELVES → mark posted / announced
                                                like 'post' (comment id "manual"), without calling Jira
  pending-tests <TESTSET>[,<TESTSET>] -o p.json [--tests tests.json] [--dry-run]
                                                Tests with a waiting-on-BA label (labels.waiting_ba / labels.waiting_ba_blocking) + steps +
                                                the "Waiting on BA #n"/"Waiting on BA QA#n" numbers (--tests: a file from `jira_rest.py xray-tests … --steps -o`, no Jira call)
  update-tests [edits.json] [--review r.json] [--pending p.json|tests.json] [--sync-labels] [--dry-run]
               [--backup-dir D] [--regression-note [dd/mm/yyyy]]
                                                Edits test summary/steps/labels after the BA answers / a decision. With --review: computes the
                                                waiting-on-BA labels from the open questions; a test edited per a question/part still open → NOT edited, exit 2.
                                                A test not in --pending → reads its current steps/labels from Jira/Xray (even with
                                                --dry-run); cannot read → that test is not edited, exit 2.
                                                Steps: save the old steps to D (default <WS>/.qa-kit/steps-backup) → add the new steps
                                                → only when all are added, delete the old steps → read back and compare content; adding fails midway
                                                → remove the new steps just added. Write steps before summary/labels; 1 test fails → STOP, print
                                                Written / Failed / Not written, exit 1. --dry-run reads the old steps and checks like the real run.
                                                --regression-note: step 1 must keep the [Precondition] line of the old step; the end of
                                                Expected of the last step = "_(Updated dd/mm/yyyy per the current page — automation
                                                regression)_" (replaces an older sentence of the same pattern); no date given → today
  story-hash <issue.json> [--ac-fields f1,f2] [--check review.json] [--update review.json] [--date YYYY-MM-DD]
                                                sha256(summary + description + AC fields) — tells whether the Story changed instead of `updated`;
                                                --check exits 0 = unchanged · 3 = changed · 4 = old review without a hash / fetched a different way

review.json:
{ "story": "PROJ-100", "summary": "...", "round": 1, "date": "2026-01-15",
  "numbering": "qa|plain",               (new review "qa" → QA#1, QA#2…; a review posted before this version keeps "plain" #1, #2…)
  "reporter": {"name": "<username Server>", "account_id": "<accountId Cloud>", "display": "..."}, "assignee": {...},
  "people": {"BA": {"name": "...", "account_id": "...", "display": "..."}, "BE": ["<username>", ...], ...},
                                         (with `people` → the comment tags by each question's role; value: an object like reporter,
                                          a Server username / Cloud accountId as a string, or an array of those)
  "inputs": {"figma": ["url"], "source": ["url|file"], "notes": "what is missing / what could be read",
             "story_hash": "<sha256>", "story_hash_fields": ["customfield_…"], "story_hash_src": "rest|mcp", "story_hash_at": "YYYY-MM-DD"},
  "facts": [{"where": "AC3", "fact": "Y axis = millions (Story = Figma)"}],
  "items": [{"no": 1, "level": "blocking|unclear|suggestion", "group": "numbers|states|behavior",
             "ask": ["BA"],                (BA · PO · BE · FE · Design; missing = ["BA"])
             "where": "AC5 · 3.2", "question": "...?", "evidence": ["Story: …", "Figma: …", "Source: …"],
             "assume": "Following Figma for now: …", "status": "open|resolved|dropped", "answer": "", "answered_by": "",
             "parts": [{"id": "a", "text": "...", "assume": "...", "answer": null, "answered_by": "", "tests": ["PROJ-130"]}],
             "tests": ["PROJ-131"],        (optional: tests attached to the whole question)
             "posted": false, "round": 1, "announced": false}],
  "comments": [{"round": 1, "id": "13800", "date": "...", "kind": "questions|followup", "nos": [1, 2], "resolved": ["1", "3a"]}],
  "changed": [{"round": 2, "ac": "AC5", "where": "3.2.1", "kind": "added|edited|removed", "before": "...", "after": "...",
               "ref": "<question QA#n>", "tests": ["PROJ-130"], "date": "2026-01-20"}],
  "rerun_tests": [{"test": "PROJ-130", "refs": ["QA#2"], "reason": "QA#2 changes the unit from millions → billions", "exec": "PROJ-150",
                   "run_status": "PASS", "date": "2026-01-20", "done": false}] }

Test labels: labels.waiting_ba (default waiting-ba) = Blocking/Unclear questions still open; labels.waiting_ba_blocking (default waiting-ba-blocking) =
added while a Blocking question is still open. Expected says "⚠️ Waiting on BA QA#n — …" (part: "Waiting on BA QA#3b — …"); the old form "Waiting on BA #n" is still read.
"""
import argparse, datetime as dt, hashlib, json, os, re, sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qak_common as Q  # noqa: E402

LEVELS = {"blocking": "🔴 Blocking", "unclear": "🟡 Unclear", "suggestion": "⚪ Suggestion"}
LEVEL_NOTE = {"blocking": "Expected Result cannot be written yet", "unclear": "QA is working on an assumption"}
GROUPS = {"numbers": "Numbers & units", "states": "Missing states", "behavior": "Interaction behavior"}
STATUS = {"open": "open", "resolved": "settled", "dropped": "dropped"}
POSTED_LEVELS = ("blocking", "unclear")
ROLES = ("BA", "PO", "BE", "FE", "Design")
ROLE_ALIAS = {"ba": "BA", "po": "PO", "be": "BE", "fe": "FE", "design": "Design", "designer": "Design"}
PART_ID = re.compile(r"^[a-z]$")


def lab_wait():
    return Q.label("waiting_ba", "waiting-ba")


def lab_chan():
    return Q.label("waiting_ba_blocking", "waiting-ba-blocking")


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(p, d):
    with open(p, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=2)


def write_out(text, out):
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"-> {out}")
    else:
        print(text)


def is_cloud():
    return Q.is_cloud()                                               # same logic as the Jira class (env JIRA_DEPLOYMENT/JIRA_BASE first)


# ---------------- question numbers, roles, parts ----------------
def is_legacy(d):
    """A review already posted (has comments / posted questions) but no numbering key → keep the #n numbers it was posted with."""
    return bool(d.get("comments") or any(i.get("posted") for i in d.get("items", [])))


def numbering(d):
    n = d.get("numbering")
    if n in ("qa", "plain"):
        return n
    return "plain" if is_legacy(d) else "qa"


def qno(d, no, part=None):
    """Question label: QA#3 / #3 (per numbering), part: QA#3a; Suggestion: S1."""
    if isinstance(no, int):
        return ("QA#" if numbering(d) == "qa" else "#") + str(no) + (part or "")
    return f"{no}{part or ''}"


def people_mode(d):
    return bool(d.get("people")) and isinstance(d.get("people"), dict)


def norm_roles(v):
    """`ask` → list of canonical roles in ROLES order; missing → ["BA"]."""
    if v is None or v == "" or v == []:
        return ["BA"]
    if isinstance(v, str):
        v = re.split(r"[,+/]+|\s+", v)
    out = []
    for r in v:
        r = str(r).strip()
        if not r:
            continue
        r = ROLE_ALIAS.get(r.lower(), r)
        if r not in out:
            out.append(r)
    return sorted(out, key=lambda r: ROLES.index(r) if r in ROLES else 99) or ["BA"]


def people_of(d, role):
    """People of 1 role (object {name, account_id, display} or a username/accountId string)."""
    v = (d.get("people") or {}).get(role)
    if isinstance(v, (str, dict)):
        v = [v]
    return [x for x in (v or []) if x]


def mention_of(p, cloud=None):
    """1 person → the right wiki tag syntax for Cloud ([~accountid:…]) / Server ([~username])."""
    cloud = is_cloud() if cloud is None else cloud
    if isinstance(p, dict):
        if cloud:
            aid = p.get("account_id") or p.get("accountId")
            return f"[~accountid:{aid}]" if aid else ""
        n = p.get("name") or p.get("key")
        return f"[~{n}]" if n else ""
    n = re.sub(r"^\[~|\]$", "", str(p or "").strip())
    n = re.sub(r"^accountid:", "", n, flags=re.I)
    if not n:
        return ""
    return f"[~accountid:{n}]" if cloud else f"[~{n}]"


def tags(d, roles):
    ms = []
    for r in roles:
        for p in people_of(d, r):
            m = mention_of(p)
            if m and m not in ms:
                ms.append(m)
    return " ".join(ms)


def role_key(roles):
    return (len(roles) > 1, [ROLES.index(r) if r in ROLES else 99 for r in roles])


def parts(it):
    return it.get("parts") or []


def part_done(p):
    return p.get("answer") not in (None, "")


def find_item(d, no):
    return next((i for i in d.get("items", []) if i.get("no") == no), None)


def find_part(it, pid):
    return next((p for p in parts(it) if p.get("id") == pid), None)


def no_key(no):
    return (0, no) if isinstance(no, int) else (1, int(str(no)[1:]) if str(no)[1:].isdigit() else 0)


# "Waiting on BA #3", "Waiting on BA QA#3", "Waiting on BA QA#3b", "Waiting on BA QA#3 (b)", "Waiting on BA QA#3, QA#5" (also PO/BE/FE/Design/Dev)
_REF = r"(?:QA\s*)?#\d+(?:[a-z](?![a-z0-9])|\s*\([a-z]\))?"
WAITING_BA = re.compile(r"Waiting\s+on\s*(?:BA|PO|BE|FE|Design|Dev)\s*((?:" + _REF + r"\s*(?:(?:,|/|\+|&|and)\s*)?)+)", re.I)
REF_ONE = re.compile(r"(?:QA\s*)?#(\d+)(?:([a-z])(?![a-z0-9])|\s*\(([a-z])\))?", re.I)


def parse_refs(text):
    """Every "Waiting on BA …" reference in the text → [(number, part|None)] (keeps order, no duplicates)."""
    out = []
    for m in WAITING_BA.finditer(text or ""):
        for r in REF_ONE.finditer(m.group(1)):
            ref = (int(r.group(1)), ((r.group(2) or r.group(3) or "").lower() or None))
            if ref not in out:
                out.append(ref)
    return out


def ref_str(no, part=None):
    return f"{no}{part or ''}"


def parse_ref_arg(x, part=None):
    """3 · "3" · "#3" · "QA#3" · "QA#3b" · "3(b)" → (3, "b"|None)."""
    if isinstance(x, int):
        return x, (part or None)
    m = re.fullmatch(r"\s*(?:QA\s*)?#?\s*(\d+)\s*(?:([a-z])|\(([a-z])\))?\s*", str(x), re.I)
    if not m:
        raise ValueError(f"cannot read question number '{x}'")
    return int(m.group(1)), ((m.group(2) or m.group(3) or part or "").lower() or None)


def ref_state(d, no, part=None):
    """("open"|"closed"|"unknown", level) of 1 question/part reference."""
    it = find_item(d, no)
    if not it:
        return "unknown", None
    lv = it.get("level")
    if it.get("status", "open") != "open":
        return "closed", lv
    if part:
        p = find_part(it, part)
        if p is None:
            return "unknown", lv
        return ("closed" if part_done(p) else "open"), lv
    return "open", lv


# ---------------- figma-text ----------------
def figma_text(args):
    raw = open(args.metadata, encoding="utf-8").read()
    try:
        j = json.loads(raw)
        if isinstance(j, list):
            raw = "\n".join(x.get("text", "") for x in j if isinstance(x, dict))
    except Exception:
        pass
    raw = raw[raw.find("<"):]
    root = ET.fromstring("<root>" + raw + "</root>")
    frames = {}

    def walk(node, bucket):
        for ch in node:
            name = ch.get("name", "")
            if ch.tag == "text":
                if name and (not bucket or bucket[-1] != name):
                    bucket.append(name)
            else:
                walk(ch, bucket)

    tops = []
    for n in root:
        kids = [c for c in n if c.tag != "text"]
        if n.tag == "section" and kids:
            tops.extend(kids)
        else:
            tops.append(n)
    for t in tops:
        key = f'{t.get("name", "?")} ({t.get("id", "")})'
        b = []
        if t.tag != "text":
            walk(t, b)
        else:
            b.append(t.get("name", ""))
        if b:
            frames[key] = b
    alltext = [x for v in frames.values() for x in v]
    units = sorted({m.group(0) for x in alltext for m in re.finditer(
        r"(Million|Billion|Thousand|Trillion)\s*(USD|VND|EUR|JPY|CNY|GBP|SGD|KRW|THB|AUD)?|%|"
        r"\b(USD|VND|EUR|JPY|CNY|GBP|SGD|KRW|THB|AUD)\b", x, re.I)})
    periods = sorted({m.group(0) for x in alltext for m in re.finditer(
        r"(As of [^|]{3,20}|Updated:[^|]{3,40}|Last updated[^|]{3,40}|\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{4}"
        r"|\bQ[1-4] \d{4}\b|\b\d{1,2}/\d{4}\b)", x)})
    out = {"frames": frames, "units_seen": units, "periods_seen": periods, "counts": {k: len(v) for k, v in frames.items()}}
    write_out(json.dumps(out, ensure_ascii=False, indent=2), args.o)
    if args.o:
        for k, v in frames.items():
            print(f"{k}: {len(v)} text")
        print("units:", ", ".join(units))
        print("periods:", ", ".join(periods))


# ---------------- number / validate ----------------
def do_number(d):
    if d.get("numbering") not in ("qa", "plain"):
        d["numbering"] = numbering(d)
    items = d.get("items", [])
    nums = [i["no"] for i in items if isinstance(i.get("no"), int)]
    gs = [int(str(i["no"])[1:]) for i in items if str(i.get("no", "")).startswith("S") and str(i["no"])[1:].isdigit()]
    n, g = max(nums or [0]), max(gs or [0])
    order = sorted(range(len(items)), key=lambda k: (["blocking", "unclear", "suggestion"].index(items[k].get("level", "suggestion")), k))
    for k in order:
        it = items[k]
        lv, cur = it.get("level"), it.get("no")
        if lv in POSTED_LEVELS and not isinstance(cur, int):
            if it.get("posted"):
                continue
            n += 1
            it["no"] = n
        elif lv == "suggestion" and not str(cur or "").startswith("S"):
            if isinstance(cur, int) and it.get("posted"):
                continue
            g += 1
            it["no"] = f"S{g}"
        it.setdefault("status", "open")
        it.setdefault("posted", False)
        it.setdefault("round", d.get("round", 1))
    return d


def validate(d):
    errs, warns = [], []
    for k in ("story", "items"):
        if k not in d:
            errs.append(f"missing '{k}'")
    if d.get("numbering") not in (None, "qa", "plain"):
        errs.append(f"invalid numbering '{d.get('numbering')}' (qa | plain)")
    pm = people_mode(d)
    if "people" in d and d["people"] and not isinstance(d["people"], dict):
        errs.append("people must be an object {\"BA\": \"<username>\", …}")
        pm = False
    cloud = is_cloud()
    if pm:
        for role in d["people"]:
            if role not in ROLES:
                errs.append(f"people: role '{role}' is not one of {' · '.join(ROLES)}")
            elif not people_of(d, role):
                warns.append(f"people.{role} is empty")
            elif not all(mention_of(p, cloud) for p in people_of(d, role)):
                warns.append(f"people.{role}: someone is missing {'account_id' if cloud else 'name'} (cannot be tagged) — run 'people --set'")
    else:
        for who in ("reporter", "assignee"):
            p = d.get(who) or {}
            if not (p.get("name") or p.get("account_id")):
                warns.append(f"missing {who}.name/account_id (cannot mention) — run 'people'")
        if numbering(d) == "qa":
            warns.append("no 'people' yet → the comment tags Reporter + Assignee the old way (write people by role with "
                         "'people --set BA=… --set BE=…', ask the user once for anyone missing)")
    seen, miss_roles = set(), {}
    for i, it in enumerate(d.get("items", [])):
        tag = f"item {qno(d, it['no']) if 'no' in it else i}"
        lv, st = it.get("level"), it.get("status", "open")
        if lv not in LEVELS:
            errs.append(f"{tag}: invalid level '{lv}'")
        if it.get("group") not in GROUPS:
            errs.append(f"{tag}: invalid group '{it.get('group')}'")
        if not it.get("question", "").strip():
            errs.append(f"{tag}: missing question")
        if not it.get("evidence"):
            errs.append(f"{tag}: missing evidence (must quote Story/Figma/Source)")
        if st not in STATUS:
            errs.append(f"{tag}: invalid status")
        ps = it.get("parts")
        if ps is not None and (not isinstance(ps, list) or not ps):
            errs.append(f"{tag}: parts must be an array of ≥ 1 part")
            ps = None
        ps = ps or []
        open_parts = [p for p in ps if not part_done(p)]
        if lv in POSTED_LEVELS and st == "open" and not it.get("assume"):
            if not ps or not all(p.get("assume") for p in open_parts):
                errs.append(f"{tag}: an open Blocking/Unclear item needs 'assume' (QA working assumption)"
                            + (" — or 'assume' on every open part" if ps else ""))
        if st == "resolved" and not it.get("answer") and (not ps or open_parts):
            errs.append(f"{tag}: settled but missing answer")
        if it.get("no") in seen:
            errs.append(f"{tag}: duplicate number")
        seen.add(it.get("no"))
        if "ask" in it:
            bad = [r for r in norm_roles(it["ask"]) if r not in ROLES]
            if bad:
                errs.append(f"{tag}: ask has unknown roles {bad} (only {' · '.join(ROLES)})")
        elif lv in POSTED_LEVELS and st == "open" and (pm or numbering(d) == "qa"):
            warns.append(f"{tag}: 'ask' missing — defaults to BA")
        if pm and lv in POSTED_LEVELS and st == "open":
            for r in norm_roles(it.get("ask")):
                if r in ROLES and not people_of(d, r):
                    miss_roles.setdefault(r, []).append(qno(d, it.get("no")))
                    (warns if it.get("posted") else errs).append(f"{tag}: asks {r} but 'people' has no {r} yet")
        if "tests" in it and not isinstance(it["tests"], list):
            errs.append(f"{tag}: 'tests' must be an array of test keys")
        ids = []
        for p in ps:
            pid = str(p.get("id", ""))
            if not PART_ID.match(pid):
                errs.append(f"{tag}: part has a wrong id '{pid}' (a, b, c…)")
            if pid in ids:
                errs.append(f"{tag}: duplicate part '{pid}'")
            ids.append(pid)
            if not str(p.get("text", "")).strip():
                errs.append(f"{tag}{pid}: part text missing")
            if "tests" in p and not isinstance(p["tests"], list):
                errs.append(f"{tag}{pid}: 'tests' must be an array of test keys")
        if ps and lv == "suggestion":
            warns.append(f"{tag}: Suggestions don't need parts")
        if ps and st == "open" and not open_parts:
            warns.append(f"{tag}: every part has an answer but the question is still open — run resolve or set status resolved")
    if miss_roles:
        warns.append("roles missing in people: " + " · ".join(f"{r} ({', '.join(map(str, v))})" for r, v in miss_roles.items())
                     + " — ask the user once")
    return errs, warns


def cmd_number(args):
    d = do_number(load(args.review))
    save(args.review, d)
    c = {lv: sum(1 for i in d["items"] if i["level"] == lv) for lv in LEVELS}
    print(f"OK: Blocking {c['blocking']} · Unclear {c['unclear']} · Suggestion {c['suggestion']} · numbering {'QA#n' if d['numbering'] == 'qa' else '#n'}")


def cmd_validate(args):
    errs, warns = validate(load(args.review))
    for w in warns:
        print("WARNING:", w)
    for e in errs:
        print("ERROR:", e)
    print("OK" if not errs else f"{len(errs)} errors")
    sys.exit(1 if errs else 0)


# ---------------- comment / followup / resolve / md ----------------
def wiki_esc(s):
    s = str(s)
    for ch in "{}[]":
        s = s.replace(ch, "\\" + ch)
    return s


def mention(d):
    cloud = is_cloud()
    ms = []
    for who in ("reporter", "assignee"):
        m = mention_of(d.get(who) or {}, cloud) if d.get(who) else ""
        if m and m not in ms:
            ms.append(m)
    return " ".join(ms)


def render_question(d, it, L, role_note=False):
    roles = f" _(asking {' + '.join(norm_roles(it.get('ask')))})_" if role_note else ""
    L.append(f"* *{qno(d, it['no'])}* _({wiki_esc(it.get('where', ''))})_ {wiki_esc(it['question'])}{roles}")
    for p in parts(it):
        L.append(f"** *({p['id']})* {wiki_esc(p.get('text', ''))}"
                 + (f" — _QA working assumption:_ {wiki_esc(p['assume'])}" if p.get("assume") else ""))
    for ev in it.get("evidence", []):
        L.append(f"** {wiki_esc(ev)}")
    if it.get("assume") or not parts(it):
        L.append(f"** _QA working assumption:_ {wiki_esc(it.get('assume', ''))}")


def cmd_comment(args):
    d = load(args.review)
    errs, _ = validate(d)
    if errs:
        sys.exit("review.json still has errors — run validate")
    rnd = args.round or d.get("round", 1)
    items = [i for i in d["items"] if i["level"] in POSTED_LEVELS and not i.get("posted") and i.get("status", "open") == "open"]
    if not items:
        print("No unposted Blocking/Unclear items — no comment created (not an error).")
        return
    qa = numbering(d) == "qa"
    intro = (f"Please answer by number, e.g. _{'QA#2' if qa else '#2'}: use millions_. "
             "Meanwhile QA writes tests based on the *QA working assumption*.")
    multi = next((i for i in sorted(items, key=lambda x: x["no"]) if parts(i)), None)
    if multi:
        intro += f" Questions with several parts: answer per part, e.g. _{qno(d, multi['no'], parts(multi)[0]['id'])}: …_."
    if not people_mode(d):
        L = [f"*[QA Review] Questions to clarify the requirements — round {rnd}* {mention(d)}", intro, ""]
        groups = [((), items)]
    else:
        L = [f"*[QA Review] Questions to clarify the requirements — round {rnd}*", intro, ""]
        g = {}
        for it in items:
            g.setdefault(tuple(norm_roles(it.get("ask"))), []).append(it)
        groups = sorted(g.items(), key=lambda kv: role_key(kv[0]))
    for roles, its in groups:
        if roles:
            L.append(f"h3. For {' + '.join(roles)} — {tags(d, roles)}")
        for lv in POSTED_LEVELS:
            grp = [i for i in its if i["level"] == lv]
            if not grp:
                continue
            L.append(f"h4. {LEVELS[lv]} ({LEVEL_NOTE[lv]})")
            for it in sorted(grp, key=lambda x: x["no"]):
                render_question(d, it, L)
            L.append("")
    write_out("\n".join(L).rstrip() + "\n", args.o)


def _by(x, it):
    who = x.get("answered_by") or (it.get("answered_by") if x is not it else "")
    src = x.get("source") or (it.get("source") if x is not it else "")
    who = " · ".join(s for s in (who, src) if s)
    return f" _({wiki_esc(who)})_" if who else ""


def build_followup(d, all_resolved=False):
    pm = people_mode(d)
    items = sorted(d.get("items", []), key=lambda x: no_key(x.get("no")))
    posted = [i for i in items if i.get("posted")]
    res, opn, roles = [], [], []

    def add_roles(it):
        for r in norm_roles(it.get("ask")):
            if r not in roles:
                roles.append(r)
    for it in posted:
        ps = parts(it)
        ask = f" _(asking {' + '.join(norm_roles(it.get('ask')))})_" if pm else ""
        if not ps:
            if it.get("status") == "resolved" and (all_resolved or not it.get("announced")):
                res.append(f"* *{qno(d, it['no'])}* {wiki_esc(it['answer'])}" + _by(it, it))
                add_roles(it)
            elif it.get("status", "open") == "open":
                opn.append(f"* *{qno(d, it['no'])}* {wiki_esc(it['question'])} — _QA working assumption:_ {wiki_esc(it.get('assume', ''))}" + ask)
                add_roles(it)
            continue
        if it.get("status", "open") == "dropped":
            continue
        for p in ps:
            if part_done(p) and (all_resolved or not p.get("announced")):
                res.append(f"* *{qno(d, it['no'], p['id'])}* {wiki_esc(p['answer'])}" + _by(p, it))
                add_roles(it)
            elif not part_done(p) and it.get("status", "open") == "open":
                opn.append(f"* *{qno(d, it['no'], p['id'])}* {wiki_esc(p.get('text', ''))} — _QA working assumption:_ "
                           f"{wiki_esc(p.get('assume') or it.get('assume', ''))}" + ask)
                add_roles(it)
    new = [i for i in items if i["level"] in POSTED_LEVELS and not i.get("posted") and i.get("status", "open") == "open"]
    for it in new:
        add_roles(it)
    head = tags(d, sorted(roles, key=lambda r: ROLES.index(r) if r in ROLES else 99)) if pm else mention(d)
    L = [f"*[QA Review] Answers settled* {head}".rstrip(), ""]
    if res:
        L += ["h4. ✅ Settled"] + res + [""]
    if opn:
        L += ["h4. ⏳ Still open — please answer"] + opn + [""]
    if new:
        L.append("h4. 🆕 New questions")
        for it in sorted(new, key=lambda x: x["no"]):
            render_question(d, it, L, role_note=pm)
        L.append("")
    if len(L) <= 2:
        return None
    return "\n".join(L).rstrip() + "\n"


def cmd_followup(args):
    text = build_followup(load(args.review), all_resolved=args.all)
    if text is None:
        sys.exit("Nothing to settle")
    write_out(text, args.o)


def cmd_resolve(args):
    """answers.json: [{"ref": "QA#3", "answer": "...", "answered_by": "<name> (BE)", "changes_tests": true},
                      {"ref": "QA#5a", "answer": "..."}, {"no": 7, "part": "b", "answer": "..."},
                      {"ref": "QA#4", "answer": "...", "all_parts": true}, {"ref": "QA#8", "status": "dropped", "answer": "replaced by QA#16"},
                      {"ref": "QA#9", "status": "open", "note": "BA: later"}]
       or {"source": "...", "answers": [...]}"""
    d = load(args.review)
    raw = load(args.answers)
    src = args.source
    if isinstance(raw, dict):
        src = src or raw.get("source")
        raw = raw.get("answers", [])
    day = args.date or dt.date.today().isoformat()
    errs, done = [], []
    for a in raw:
        try:
            no, part = parse_ref_arg(a.get("ref", a.get("no")), a.get("part"))
        except (ValueError, TypeError) as e:
            errs.append(str(e))
            continue
        it = find_item(d, no)
        lab = qno(d, no, part)
        if not it:
            errs.append(f"{lab}: no such question in the review")
            continue
        if it.get("level") not in POSTED_LEVELS:
            errs.append(f"{lab}: only Blocking/Unclear questions are settled")
            continue
        st = a.get("status", "resolved")
        if st not in STATUS:
            errs.append(f"{lab}: invalid status '{st}'")
            continue
        if st == "open":
            if a.get("note"):
                it.setdefault("notes", []).append(f"{day}: {a['note']}" + (f" ({src})" if src else ""))
            done.append(f"{lab} ⏳ still open" + (f" — {a['note']}" if a.get("note") else ""))
            continue
        ans = str(a.get("answer") or "").strip()
        if not ans:
            errs.append(f"{lab}: answer missing")
            continue
        meta = {k: a[k] for k in ("answered_by", "changes_tests") if k in a}
        meta["answered_at"] = day
        if src:
            meta["source"] = src
        ps = parts(it)
        if st == "dropped":
            if part:
                errs.append(f"{lab}: only a whole question can be dropped, not a single part")
                continue
            it.update(status="dropped", answer=ans, **meta)
            done.append(f"{lab} — dropped")
            continue
        if part:
            p = find_part(it, part)
            if p is None:
                errs.append(f"{lab}: question {qno(d, no)} has no part '{part}'")
                continue
            p.update(answer=ans, **meta)
            p.pop("announced", None)
        elif ps:
            if not a.get("all_parts"):
                errs.append(f"{lab}: the question has parts {', '.join(p['id'] for p in ps)} — answer per part ({lab}a…) or add \"all_parts\": true")
                continue
            for p in ps:
                if not part_done(p) or a.get("overwrite"):
                    p.update(answer=ans, **meta)
                    p.pop("announced", None)
        else:
            it.update(status="resolved", answer=ans, **meta)
            it.pop("announced", None)
            done.append(f"{lab} ✅ settled")
            continue
        left = [p["id"] for p in ps if not part_done(p)]
        if not left:
            it["status"] = "resolved"
            if not it.get("answer") or it.get("answer_auto"):
                it["answer"] = "; ".join(f"({p['id']}) {p['answer']}" for p in ps)
                it["answer_auto"] = True
            whos = []
            for p in ps:
                if p.get("answered_by") and p["answered_by"] not in whos:
                    whos.append(p["answered_by"])
            if whos and (not it.get("answered_by") or it.get("answer_auto")):
                it["answered_by"] = " · ".join(whos)
            if any(p.get("changes_tests") for p in ps):
                it["changes_tests"] = True
            it["answered_at"] = day
            if src:
                it["source"] = src
            done.append(f"{lab} ✅ settled (question {qno(d, no)} has every part → settled)")
        else:
            done.append(f"{lab} ✅ settled (question {qno(d, no)} still open: parts {', '.join(left)})")
    if errs:
        for e in errs:
            print("ERROR:", e)
        sys.exit(f"{len(errs)} errors — nothing written")
    e2, _ = validate(d)
    if e2:
        for e in e2:
            print("ERROR:", e)
        sys.exit("review.json still has errors after settling — nothing written")
    for x in done:
        print(x)
    if args.dry_run:
        print("(dry-run: review.json not written)")
    else:
        save(args.review, d)
        print(f"-> {args.review}")
    text = build_followup(d)
    if text is None:
        print("Nothing to post in the settle comment")
    else:
        write_out(text, args.o)


# Last line of the story-review.md report (only the file saved in the QA workspace, never posted to Jira)
LITE_FOOTER = ("_Made with qa-kit Lite (StoryPass). The Full kit carries on through the whole cycle: DATA/API/FUNC/UI checks, "
               "Sub-Bugs, retest, pre-release check — https://storypass-qa.com/en/get-started-lite/#upgrade_")


def cmd_md(args):
    d = load(args.review)
    it_all = d.get("items", [])
    pm = people_mode(d)
    show_ask = pm or any("ask" in i for i in it_all)
    c = {lv: sum(1 for i in it_all if i["level"] == lv) for lv in LEVELS}
    o = {s: sum(1 for i in it_all if i["level"] in POSTED_LEVELS and i.get("status", "open") == s) for s in STATUS}
    L = [f"# Story review — {d['story']}", "", f"{d.get('summary', '')}", "",
         f"- Date: {d.get('date', '')} · round {d.get('round', 1)}",
         f"- Reporter: {(d.get('reporter') or {}).get('display', '')} · Assignee: {(d.get('assignee') or {}).get('display', '')}",
         f"- Figma: {', '.join(d.get('inputs', {}).get('figma', [])) or '—'}",
         f"- Source: {', '.join(d.get('inputs', {}).get('source', [])) or '—'}",
         f"- Input notes: {d.get('inputs', {}).get('notes', '') or '—'}",
         f"- Total: Blocking {c['blocking']} · Unclear {c['unclear']} · Suggestion {c['suggestion']} — questions settled {o['resolved']} · still open {o['open']}", ""]
    if pm:
        def who(p):
            return (p.get("display") or p.get("name") or p.get("account_id") or "") if isinstance(p, dict) else str(p)
        L.insert(-1, "- People asked: " + " · ".join(f"{r} {', '.join(who(p) for p in people_of(d, r))}"
                                                      for r in ROLES if people_of(d, r)))
    if (d.get("inputs") or {}).get("story_hash"):
        L.insert(-1, f"- Story hash: {d['inputs']['story_hash'][:12]}… ({d['inputs'].get('story_hash_at', '')})")
    for cm in d.get("comments", []):
        L.append(f"- Comment round {cm.get('round')}: id {cm.get('id')} ({cm.get('date', '')})")
    if d.get("changed"):
        L += ["", "## Story changes", "", "| Round | AC | Location | Kind | Before | After |", "|---|---|---|---|---|---|"]
        for ch in d["changed"]:
            L.append(f"| {ch.get('round', '')} | {ch.get('ac', '')} | {ch.get('where', '')} | {ch.get('kind', '')} | "
                     f"{str(ch.get('before', '')).replace('|', '/')} | {str(ch.get('after', '')).replace('|', '/')} |")
    hdr = "| # | Level | Group | " + ("Asking | " if show_ask else "") + "Location | Question | QA working assumption | Status | Answer |"
    L += ["", "## Questions", "", hdr, "|---|---|---|" + ("---|" if show_ask else "") + "---|---|---|---|---|"]

    def cell(s):
        return str(s or "").replace("|", "\\|").replace("\n", " ")
    for i in sorted(it_all, key=lambda x: no_key(x.get("no"))):
        n = i.get("no")
        ps = parts(i)
        st = STATUS.get(i.get("status", "open"))
        if ps and i.get("status", "open") == "open" and any(part_done(p) for p in ps):
            st += f" (parts settled: {', '.join(p['id'] for p in ps if part_done(p))})"
        ask = (f"{' + '.join(norm_roles(i.get('ask'))) if i['level'] in POSTED_LEVELS else '—'} | ") if show_ask else ""
        L.append(f"| {qno(d, n)} | {LEVELS[i['level']]} | {GROUPS.get(i['group'], i['group'])} | {ask}{cell(i.get('where'))} | "
                 f"{cell(i['question'])} | {cell(i.get('assume'))} | {st} | {cell(i.get('answer'))} |")
        for p in ps:
            L.append(f"| {qno(d, n, p['id'])} | | | " + ("| " if show_ask else "") + f"| ({p['id']}) {cell(p.get('text'))} | "
                     f"{cell(p.get('assume'))} | {'settled' if part_done(p) else 'open'} | {cell(p.get('answer'))} |")
    L += ["", "## Evidence", ""]
    for i in sorted(it_all, key=lambda x: no_key(x.get("no"))):
        L.append(f"**{qno(d, i.get('no'))}** — " + " · ".join(i.get("evidence", [])))
    if d.get("facts"):
        L += ["", "## Clear points (input for writing tests)", ""] + [f"- [{f.get('where', '')}] {f.get('fact', '')}" for f in d["facts"]]
    if d.get("rerun_tests"):
        L += ["", "## Tests to re-run", ""] + [f"- {r.get('test')}" + (f" ({', '.join(r['owners'])})" if r.get('owners') else "")
                                                + (f" · {r['exec']} is {r['run_status']}" if r.get('exec') and r.get('run_status') else "")
                                                + f" — {r.get('reason', '')} · "
                                                f"{'ran ' + r.get('done_date', '') if r.get('done') else 'not run yet'}" for r in d["rerun_tests"]]
    L += ["", "---", "", LITE_FOOTER]
    write_out("\n".join(L) + "\n", args.o)


# ---------------- story-hash ----------------
AC_NAME = re.compile(r"acceptance|criteria|\bAC\b", re.I)


def norm_text(v):
    if v is None:
        return ""
    if not isinstance(v, str):
        v = json.dumps(v, ensure_ascii=False, sort_keys=True)
    v = v.replace("\r\n", "\n").replace("\r", "\n")
    return re.sub(r"\s+", " ", v).strip()


def story_hash(j, ac_fields=None):
    """Takes REST issue JSON (`fields`, e.g. jira_rest.py get … -o), MCP get issue JSON (flat) or {"issue": …}."""
    if isinstance(j, dict) and isinstance(j.get("issue"), dict):
        j = j["issue"]
    src = "rest" if isinstance(j.get("fields"), dict) else "mcp"   # MCP may turn the description into Markdown → a different hash from REST
    f = j.get("fields") if isinstance(j.get("fields"), dict) else j
    names = j.get("names") or {}
    if ac_fields is None:
        ac_fields = sorted(k for k, n in names.items() if str(k).startswith("customfield_") and AC_NAME.search(str(n)))
    if f.get("summary") is None and f.get("description") is None:
        sys.exit("❌ issue.json has no summary/description (needs fields=summary,description[,<AC field>])")
    chunks = ["summary:" + norm_text(f.get("summary")), "description:" + norm_text(f.get("description"))]
    chunks += [f"{k}:" + norm_text(f.get(k)) for k in ac_fields]
    return hashlib.sha256("\n".join(chunks).encode("utf-8")).hexdigest(), list(ac_fields), f.get("updated"), src


def cmd_story_hash(args):
    j = load(args.issue)
    rpath = args.check or args.update
    rv = load(rpath) if rpath else None
    ac = [x.strip() for x in args.ac_fields.split(",") if x.strip()] if args.ac_fields else \
        ((rv or {}).get("inputs") or {}).get("story_hash_fields")
    h, used, updated, src = story_hash(j, ac)
    print(h)
    print(f"read from: {src}" + (f" · AC fields: {', '.join(used)}" if used else ""))
    code = 0
    if rv is not None:
        inp0 = rv.get("inputs") or {}
        prev, psrc = inp0.get("story_hash"), inp0.get("story_hash_src")
        if not prev:
            print("The review has no story_hash yet (old review) → this time compare by `updated` once, then write the hash (--update)")
            code = 4
        elif psrc and psrc != src:
            print(f"The old hash came from {psrc}, this one from {src} → cannot compare: this time compare by `updated`, then write the hash again "
                  "(--update); next time fetch the Story the same way")
            code = 4
        elif prev == h:
            print("Story unchanged (same hash)")
        else:
            print(f"Story HAS CHANGED since the hash was written {inp0.get('story_hash_at', '')} → new review round")
            code = 3
    if args.update:
        inp = rv.setdefault("inputs", {})
        inp.update(story_hash=h, story_hash_fields=used, story_hash_src=src, story_hash_at=args.date or dt.date.today().isoformat())
        if updated:
            inp["story_updated"] = updated
        save(args.update, rv)
        print(f"-> {args.update} (inputs.story_hash)")
    sys.exit(code if args.check else 0)


# ---------------- Jira ----------------
POSTED_NO = re.compile(r"\*(?:QA)?#(\d+)[a-z]?\*")
LINE_REF = re.compile(r"^\* \*(?:QA)?#(\d+)([a-z])?\*")


def followup_resolved(body):
    """Questions/parts in the "✅ Settled" section of a settle comment → [(number, part|None)]."""
    sec, out = None, []
    for ln in body.splitlines():
        if ln.startswith("h4."):
            sec = "res" if "✅" in ln else "other"
            continue
        m = LINE_REF.match(ln)
        if m and sec == "res":
            out.append((int(m.group(1)), m.group(2)))
    return out


def cmd_post(args):
    body = open(args.file, encoding="utf-8").read()
    nos = {int(n) for n in POSTED_NO.findall(body)}
    res = followup_resolved(body) if args.kind == "followup" else []
    if args.dry_run:
        mentions = " ".join(sorted(set(re.findall(r"\[~[^\]]+\]", body)))) or "—"
        print(f"[dry-run] comment on {args.story} · {len(body)} characters · tags: {mentions}")
        if args.review:
            print(f"[dry-run] would mark as posted: {sorted(nos)}"
                  + (f" · announced: {[ref_str(n, p) for n, p in res]}" if args.kind == "followup" else ""))
        print("(dry-run: Jira not called, review.json not written)")
        return
    j = Q.Jira()
    try:
        r = j.comment(args.story, body)
    except Q.JiraError as e:
        sys.exit(f"❌ {e}")
    print(json.dumps({"id": r.get("id"), "created": r.get("created")}))
    if args.review:
        d = load(args.review)
        for it in d["items"]:
            if isinstance(it.get("no"), int) and it["no"] in nos:
                it["posted"] = True
        for n, p in res:
            it = find_item(d, n)
            tgt = (find_part(it, p) if p else it) if it else None
            if tgt is not None:
                tgt["announced"] = True
        if d.get("numbering") not in ("qa", "plain"):
            d["numbering"] = "qa" if re.search(r"\*QA#\d+", body) else "plain"
        ent = {"round": args.round or d.get("round", 1), "id": r.get("id"), "date": r.get("created"), "kind": args.kind,
               "nos": sorted(nos)}
        if args.kind == "followup":
            ent["resolved"] = [ref_str(n, p) for n, p in res]
        d.setdefault("comments", []).append(ent)
        save(args.review, d)
        print(f"Marked as posted: {sorted(nos)}" + (f" · announced as settled: {ent['resolved']}" if res else ""))


def cmd_posted(args):
    """Level 0 (no token): the user pasted the comment into Jira THEMSELVES → mark posted / announced like 'post', without calling Jira."""
    body = open(args.file, encoding="utf-8").read()
    nos = {int(n) for n in POSTED_NO.findall(body)}
    res = followup_resolved(body) if args.kind == "followup" else []
    d = load(args.review)
    for it in d["items"]:
        if isinstance(it.get("no"), int) and it["no"] in nos:
            it["posted"] = True
    for n, p in res:
        it = find_item(d, n)
        tgt = (find_part(it, p) if p else it) if it else None
        if tgt is not None:
            tgt["announced"] = True
    if d.get("numbering") not in ("qa", "plain"):
        d["numbering"] = "qa" if re.search(r"\*QA#\d+", body) else "plain"
    ent = {"round": args.round or d.get("round", 1), "id": "manual",
           "date": args.date or dt.datetime.now().astimezone().strftime("%Y-%m-%dT%H:%M:%S%z"), "kind": args.kind, "nos": sorted(nos)}
    if args.note:
        ent["note"] = args.note
    if args.kind == "followup":
        ent["resolved"] = [ref_str(n, p) for n, p in res]
    d.setdefault("comments", []).append(ent)
    save(args.review, d)
    print(f"Marked as posted (pasted by the user): {sorted(nos)}" + (f" · announced as settled: {ent['resolved']}" if res else ""))

def cmd_people(args):
    j = Q.Jira()
    f = j.get_issue(args.story, "reporter,assignee,summary")["fields"]
    d = load(args.review)
    for who in ("reporter", "assignee"):
        u = f.get(who) or {}
        if u:
            d[who] = {"name": u.get("name"), "account_id": u.get("accountId"), "display": u.get("displayName")}
    d.setdefault("summary", f.get("summary", ""))
    bad = []
    for spec in args.set or []:
        role, _, users = spec.partition("=")
        role = ROLE_ALIAS.get(role.strip().lower(), role.strip())
        if role not in ROLES or not users.strip():
            sys.exit(f"❌ --set '{spec}': needs <role>=<user>[,<user>] with a role in {' · '.join(ROLES)}")
        ents = []
        for q in [u.strip() for u in users.split(",") if u.strip()]:
            found = j.find_users(q) or []
            hit = next((u for u in found if q.lower() in {str(u.get(k) or "").lower() for k in
                                                           ("name", "key", "accountId", "emailAddress", "displayName")}), None)
            hit = hit or (found[0] if len(found) == 1 else None)
            if not hit:
                bad.append(f"{role}: could not pin down user '{q}' ({len(found)} results) — use the exact username/email")
                continue
            ents.append({"name": hit.get("name"), "account_id": hit.get("accountId"), "display": hit.get("displayName")})
        if ents:
            d.setdefault("people", {})[role] = ents[0] if len(ents) == 1 else ents
    save(args.review, d)
    print(f"reporter: {(d.get('reporter') or {}).get('display')} · assignee: {(d.get('assignee') or {}).get('display')} "
          f"· mention: {mention(d) or '(cannot mention)'}")
    if people_mode(d):
        print("people: " + " · ".join(f"{r} {tags(d, [r]) or '(cannot be tagged)'}" for r in ROLES if people_of(d, r)))
    elif numbering(d) == "qa":
        print("ℹ️ No people by role yet — add --set BA=<user> --set BE=<user> … (from Reporter/Assignee/comments/decisions.md)")
    if bad:
        sys.exit("❌ " + "\n❌ ".join(bad))


def test_text(summary, steps):
    return "\n".join([summary or ""] + [f"{s.get('step', s.get('action', ''))} {s.get('data', '')} {s.get('result', '')}"
                                        for s in steps or []])


def load_current(path):
    """pending.json (pending-tests) or a file from `jira_rest.py xray-tests --steps` → {key: {summary, labels, steps[{step,data,result}]}}."""
    j = load(path)
    out = {}
    if isinstance(j, dict) and isinstance(j.get("tests"), dict):
        for k, t in j["tests"].items():
            out[k] = {"summary": t.get("summary", ""), "labels": t.get("labels") or [], "testset": j.get("test_execution_key", ""),
                      "steps": [{"step": s.get("action", s.get("step", "")), "data": s.get("data", ""),
                                 "result": s.get("result", "")} for s in t.get("steps") or []]}
    elif isinstance(j, list):
        for t in j:
            out[t["key"]] = {"summary": t.get("summary", ""), "labels": t.get("labels") or [], "testset": t.get("testset", ""),
                             "steps": [{"step": s.get("step", s.get("action", "")), "data": s.get("data", ""),
                                        "result": s.get("result", "")} for s in t.get("steps") or []]}
    else:
        sys.exit(f"❌ {path}: neither a pending.json nor a tests.json")
    return out


def pending_entry(key, t):
    refs = parse_refs(test_text(t["summary"], t["steps"]))
    labels = t.get("labels") or []
    return {"key": key, "testset": t.get("testset", ""), "summary": t["summary"], "labels": labels,
            "refs": sorted({n for n, _ in refs}), "part_refs": [ref_str(n, p) for n, p in refs if p],
            "waiting_ba_blocking": lab_chan() in labels, "steps": t["steps"]}


def cmd_pending(args):
    out = []
    wait, chan = lab_wait(), lab_chan()
    if args.tests:
        for key, t in sorted(load_current(args.tests).items()):
            e = pending_entry(key, t)
            if wait in e["labels"] or chan in e["labels"] or e["refs"]:
                if e["refs"] and wait not in e["labels"]:
                    print(f"⚠️ {key}: has \"Waiting on BA\" in Expected but lacks the label {wait}")
                out.append(e)
    else:
        if args.dry_run:
            for ts in args.testsets.split(","):
                print(f"[dry-run] read the tests of Test Set {ts.strip()} with label {wait}/{chan} + each test's steps")
            print("(dry-run: Jira not called)")
            return
        j = Q.Jira()
        x = Q.make_xray(j)
        for ts in args.testsets.split(","):
            iss = [i for i in x.set_tests(ts.strip(), ("summary", "labels"))
                   if {wait, chan} & set((i.get("fields") or {}).get("labels") or [])]
            steps = x.steps_many([i["key"] for i in iss]) if iss else {}
            for i in iss:
                k = i["key"]
                if steps.get(k) is None:
                    print(f"⚠️ {k}: could not read the steps (Xray error) — refs may be missing, run again")
                st = [{"id": s["id"], "step": s["action"], "data": s["data"], "result": s["result"]} for s in steps.get(k) or []]
                out.append(pending_entry(k, {"summary": i["fields"].get("summary", ""), "labels": i["fields"].get("labels") or [],
                                             "testset": ts.strip(), "steps": st}))
    save(args.o, out)
    print(f"{len(out)} tests waiting on BA -> {args.o}")
    for t in out:
        print(f"  {t['key']} refs={t['refs']}" + (f" parts={t['part_refs']}" if t["part_refs"] else "")
              + (f" [{chan}]" if t["waiting_ba_blocking"] else "") + f" {t['summary'][:70]}")


def attached_refs(d, key):
    out = []
    for it in d.get("items", []):
        if not isinstance(it.get("no"), int):
            continue
        if key in (it.get("tests") or []):
            out.append((it["no"], None))
        for p in parts(it):
            if key in (p.get("tests") or []):
                out.append((it["no"], p["id"]))
    return out


def label_want(d, key, text_refs, text_known):
    """Waiting-on-BA labels to have / to remove per the open questions. Expected cannot be read → only add, never remove."""
    wait, chan_l = lab_wait(), lab_chan()
    refs = list(dict.fromkeys(list(text_refs) + attached_refs(d, key)))
    opn, unk, chan = [], [], False
    for no, part in refs:
        st, lv = ref_state(d, no, part)
        if st == "open":
            opn.append(ref_str(no, part))
            chan = chan or lv == "blocking"
        elif st == "unknown":
            unk.append(ref_str(no, part))
    want, drop = set(), set()
    if chan:
        want = {wait, chan_l}
    elif opn or unk:
        want = {wait}
        if not unk:
            drop = {chan_l}
    else:
        drop = {wait, chan_l}
    if not text_known:
        drop = set()
    return want, drop, {"open": opn, "unknown": unk, "blocking": chan}


def fetch_current(keys):
    """Current steps + summary + labels of a test (Jira/Xray) — when there is no --pending but open questions must be checked."""
    j = Q.Jira()
    x = Q.make_xray(j)
    out = {}
    for i in range(0, len(keys), 50):
        chunk = keys[i:i + 50]
        for it in j.search("key in (" + ",".join(chunk) + ")", fields="summary,labels", max_results=len(chunk)):
            f = it.get("fields") or {}
            out[it["key"]] = {"summary": f.get("summary", ""), "labels": f.get("labels") or [], "testset": "", "steps": []}
    steps = x.steps_many(list(out)) if out else {}
    for k in list(out):
        if steps.get(k) is None:                                      # read error ≠ no steps → treat as unknown
            print(f"❌ {k}: could not read the current steps from Xray")
            del out[k]
            continue
        out[k]["steps"] = [{"step": s["action"], "data": s["data"], "result": s["result"]} for s in steps[k]]
    return out


PRECOND = "[Precondition]"
REG_NOTE = "_(Updated {d} per the current page — automation regression)_"
REG_NOTE_RX = re.compile(r"\s*_\(Updated \d{1,2}/\d{1,2}/\d{4} per the current page — automation regression\)_")


def _precond(steps):
    """[Precondition] line at the top of step 1 (None if absent)."""
    first = (steps[0].get("action") or "").lstrip() if steps else ""
    ln = first.split("\n", 1)[0].strip()
    return ln if ln.startswith(PRECOND) else None


def plan_steps(old, new_steps, note):
    """Build the new steps (read only). note (regression mode): the [Precondition] line of old step 1 must be kept; the end of Expected of
    the last step = the update sentence (replaces an older sentence of the same pattern). Returns (ok, new steps | reason)."""
    if old is None:
        return False, "cannot read the old steps — nothing written"
    new = [{"action": x.get("step", x.get("action", "")), "data": x.get("data", ""), "result": x.get("result", "")}
           for x in new_steps or []]
    if not new:
        return False, "new steps are empty — nothing written"
    if note:
        pc = _precond(old)
        if pc and _precond(new) != pc:
            return False, f"new steps do not keep the {PRECOND} line of old step 1 — nothing written"
        for x in new:                                                 # older update sentence in any step → remove, attach only the new sentence at the last step
            x["result"] = REG_NOTE_RX.sub("", x["result"] or "").rstrip()
        r = new[-1]["result"]
        new[-1]["result"] = (r + "\n\n" if r else "") + note
    return True, new


def backup_steps(backup_dir, key, old):
    os.makedirs(backup_dir, exist_ok=True)
    bk = os.path.join(backup_dir, f"steps-{key}-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}.json")
    save(bk, {"key": key, "saved_at": dt.datetime.now().isoformat(timespec="seconds"), "steps": old})
    return bk


def cmd_update(args):
    """edits.json: [{"key": "PROJ-130", "summary": "...", "steps": [{"step","data","result"}], "remove_label": "waiting-ba",
                     "add_labels": [...], "remove_labels": [...], "resolves": ["QA#3", "QA#5a"]}]
       --review: waiting-on-BA labels are computed from the open questions/parts (Expected after the edit + parts[].tests + items[].tests);
                 a test that drops the "Waiting on BA" mark of an open question/part, or `resolves` with an open question/part → NOT edited (exit 2).
       --pending: pending.json / tests.json to know the current Expected + labels (compare before → after).
       --sync-labels: add/remove labels for every test in --pending and tests attached in the review, including tests not in edits."""
    edits = load(args.edits) if args.edits else []
    d = load(args.review) if args.review else None
    cur = load_current(args.pending) if args.pending else {}
    wait, chan = lab_wait(), lab_chan()
    if args.sync_labels and d is None:
        sys.exit("--sync-labels needs --review")
    if not edits and not args.sync_labels:
        sys.exit("Missing edits.json (or --review … --sync-labels)")
    plans, skipped = [], []
    miss = [e["key"] for e in edits if e["key"] not in cur] if d is not None else []
    if miss:                                                          # no snapshot → read the current version to check open questions
        try:
            cur.update(fetch_current(miss))
            print(f"ℹ️ No --pending for {', '.join(miss)} → read the current steps/labels from Jira/Xray to check open questions")
        except (Q.JiraError, SystemExit) as er:
            print(f"❌ Could not read the current steps/labels ({str(er)[:150]}) — needs --pending or a Jira connection")
        lost = [k for k in miss if k not in cur]
        if lost:
            print(f"❌ {', '.join(lost)}: current Expected unknown → not edited (open questions/parts cannot be checked)")
            skipped += lost
            edits = [e for e in edits if e["key"] not in lost]
    for e in edits:
        key = e["key"]
        old = cur.get(key)
        new_sum = e.get("summary") or (old or {}).get("summary", "")
        new_steps = e["steps"] if e.get("steps") is not None else (old or {}).get("steps")
        add = set(e.get("add_labels") or [])
        rem = set(e.get("remove_labels") or []) | ({e["remove_label"]} if e.get("remove_label") else set())
        info = None
        if d is not None and old is not None and not e.get("resolves") and ({wait, chan} & set(old["labels"])) \
                and not parse_refs(test_text(old["summary"], old["steps"])) and not attached_refs(d, key):
            skipped.append(key)                                       # has a waiting-on-BA label but Expected does not say which question
            why = "has no steps" if not old["steps"] else "has no \"Waiting on BA …\""
            print(f"❌ {key}: has the label {'/'.join(sorted({wait, chan} & set(old['labels'])))} but the current Expected {why} "
                  "→ unknown which question is still open, not edited (write \"resolves\" in edits or check by hand)")
            continue
        if d is not None:
            claimed = []
            for x in e.get("resolves") or []:
                try:
                    claimed.append(parse_ref_arg(x))
                except ValueError as er:
                    print(f"⚠️ {key}: {er}")
            if old is not None and (e.get("steps") is not None or e.get("summary")):
                new_refs = parse_refs(test_text(new_sum, new_steps))
                claimed += [r for r in parse_refs(test_text(old["summary"], old["steps"])) if r not in new_refs]
            still = [ref_str(*r) for r in dict.fromkeys(claimed) if ref_state(d, *r)[0] == "open"]
            if still:
                skipped.append(key)
                print(f"❌ {key}: edited per {', '.join(qno(d, *parse_ref_arg(s)) for s in still)} but that question/part is still open → test not edited")
                continue
            text_known = new_steps is not None
            want, drop, info = label_want(d, key, parse_refs(test_text(new_sum, new_steps)) if text_known else [], text_known)
            for lb in sorted(rem & want):
                print(f"⚠️ {key}: keeping the label {lb} — still open: {', '.join(info['open'] + info['unknown'])}")
            add |= want
            rem = (rem | drop) - want
        if old is not None:
            add -= set(old["labels"])        # label removals are always sent (Jira removing a missing label = no-op; the snapshot may be old)
        plans.append({"key": key, "summary": e.get("summary"), "steps": e.get("steps"), "add": sorted(add), "rem": sorted(rem),
                      "info": info})
    if args.sync_labels:
        done = {p["key"] for p in plans} | set(skipped)
        keys = list(cur) + [k for it in d.get("items", []) for k in (it.get("tests") or [])] + \
            [k for it in d.get("items", []) for p in parts(it) for k in (p.get("tests") or [])]
        for key in dict.fromkeys(keys):
            if key in done:
                continue
            old = cur.get(key)
            trefs = parse_refs(test_text(old["summary"], old["steps"])) if old else []
            want, drop, info = label_want(d, key, trefs, old is not None)
            add, rem = set(want), set(drop)
            if old is not None:
                add -= set(old["labels"])
                if not trefs and not attached_refs(d, key):           # no "Waiting on BA …" found → leave it alone
                    if {wait, chan} & set(old["labels"]):
                        print(f"⚠️ {key}: has the label {'/'.join(sorted({wait, chan} & set(old['labels'])))} but Expected "
                              "has no \"Waiting on BA …\" → left alone, check by hand")
                    rem = set()
            if add or rem:
                plans.append({"key": key, "summary": None, "steps": None, "add": sorted(add), "rem": sorted(rem), "info": info})
    if args.regression_note:
        try:
            if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", args.regression_note):
                raise ValueError
            dt.datetime.strptime(args.regression_note, "%d/%m/%Y")
        except ValueError:
            sys.exit(f"❌ --regression-note needs a real date dd/mm/yyyy, not '{args.regression_note}'")
    note = REG_NOTE.format(d=args.regression_note) if args.regression_note else None
    backup_dir = args.backup_dir or os.path.join(Q.kit_dir(), "steps-backup")
    need_x = any(pl["steps"] is not None for pl in plans)
    j = None if args.dry_run and not need_x else Q.Jira()             # --dry-run with steps: read the old steps to check like the real run
    x = Q.make_xray(j) if j is not None else None
    bad, written, failed = [], [], None
    for pl in plans:
        key, desc = pl["key"], []
        if failed and not args.dry_run:
            continue
        if pl["summary"]:
            desc.append("summary")
        if pl["steps"] is not None:
            desc.append(f"{len(pl['steps'])} steps")
        desc += [f"+label {v}" for v in pl["add"]] + [f"-label {v}" for v in pl["rem"]]
        why = ""
        if pl["info"] is not None:
            why = (f"  (still open: {', '.join(pl['info']['open']) or '—'}" + (" · has a Blocking question" if pl["info"]["blocking"] else "")
                   + (f" · unclear: {', '.join(pl['info']['unknown'])}" if pl["info"]["unknown"] else "") + ")")
        print(f"{key}: {', '.join(desc) or 'unchanged'}{why}")
        fields, upd = {}, {}
        if pl["summary"]:
            fields["summary"] = pl["summary"]
        ops = [{"add": v} for v in pl["add"]] + [{"remove": v} for v in pl["rem"]]
        if ops:
            upd["labels"] = ops
        body = {k: v for k, v in (("fields", fields), ("update", upd)) if v}
        new, old = None, None
        if pl["steps"] is not None:
            old = x.steps(key)
            ok_, new = plan_steps(old, pl["steps"], note)
            if ok_ and args.dry_run:
                try:
                    os.makedirs(backup_dir, exist_ok=True)
                    if not os.access(backup_dir, os.W_OK):
                        raise OSError
                except OSError:
                    ok_, new = False, f"cannot create/write the old-steps backup folder {backup_dir}"
            if not ok_:
                print(f"  ❌ {'[dry-run] ' if args.dry_run else ''}steps: {new}")
                bad.append(f"{key}: steps — {new}")
                failed = failed or key
                continue
        if args.dry_run:
            if new is not None:
                print(f"  [dry-run] {len(old)} old steps → save the old version (--backup-dir) → add {len(new)} new steps → delete the old steps (only if "
                      "all are added) → read back" + (f" · end of Expected: {note}" if note else ""))
            if body:
                print(f"  [dry-run] update issue {key}: {json.dumps(body, ensure_ascii=False)[:300]}")
            continue
        if new is not None:                                           # steps first: on failure → the test's summary/labels are not modified
            try:
                bk = backup_steps(backup_dir, key, old)
            except OSError as e:
                bad.append(f"{key}: could not save the old steps backup ({type(e).__name__}) — nothing written")
                failed = key
                print(f"  ❌ steps: {bad[-1]}")
                continue
            b = x.set_steps(key, new)
            print("  steps: " + ("✅" if not b else "❌ " + "; ".join(b) + f" (old steps backup: {bk})"))
            if b:
                bad += b
                failed = key
                continue
        if body:
            try:
                j.update(key, body)
                print("  issue: ✅")
            except Q.JiraError as err:
                bad.append(f"{key}: {err}" + (" (steps WRITTEN)" if new is not None else ""))
                failed = key
                continue
        written.append(key)
    if args.dry_run:
        print("(dry-run: nothing written)")
        if failed:
            print(f"❌ dry-run: some test cannot be written (first: {failed}) — fix the edits and run again")
            sys.exit(1)
    elif failed:
        rest = [p["key"] for p in plans if p["key"] not in written and p["key"] != failed]
        print("\n⚠️ Needs handling:\n" + "\n".join(f"- {b}" for b in bad))
        print(f"❌ Stopped at {failed}. Written: {', '.join(written) or '—'} · Failed: {failed} · Not written: {', '.join(rest) or '—'}")
        sys.exit(1)
    if skipped:
        print(f"❌ {len(skipped)} tests not edited (question/part still open or current Expected unknown): {', '.join(skipped)}")
        sys.exit(2)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("figma-text"); p.add_argument("metadata"); p.add_argument("-o"); p.set_defaults(f=figma_text)
    p = sp.add_parser("number"); p.add_argument("review"); p.set_defaults(f=cmd_number)
    p = sp.add_parser("validate"); p.add_argument("review"); p.set_defaults(f=cmd_validate)
    p = sp.add_parser("comment"); p.add_argument("review"); p.add_argument("--round", type=int); p.add_argument("-o"); p.set_defaults(f=cmd_comment)
    p = sp.add_parser("followup"); p.add_argument("review"); p.add_argument("-o")
    p.add_argument("--all", action="store_true", help="list every settled question, including those announced in an earlier settle comment")
    p.set_defaults(f=cmd_followup)
    p = sp.add_parser("resolve"); p.add_argument("review"); p.add_argument("answers"); p.add_argument("--source")
    p.add_argument("--date"); p.add_argument("-o"); p.add_argument("--dry-run", action="store_true"); p.set_defaults(f=cmd_resolve)
    p = sp.add_parser("md"); p.add_argument("review"); p.add_argument("-o"); p.set_defaults(f=cmd_md)
    p = sp.add_parser("post"); p.add_argument("story"); p.add_argument("file"); p.add_argument("--review")
    p.add_argument("--round", type=int); p.add_argument("--kind", default="questions", choices=["questions", "followup"])
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(f=cmd_post)
    p = sp.add_parser("people"); p.add_argument("story"); p.add_argument("--review", required=True)
    p.add_argument("--set", action="append", metavar="VAI=USER[,USER]", help="ghi people theo vai (BA · PO · BE · FE · Design)")
    p.set_defaults(f=cmd_people)
    p = sp.add_parser("posted"); p.add_argument("file"); p.add_argument("--review", required=True); p.add_argument("--note")
    p.add_argument("--date", help="time the user pasted it (ISO, e.g. 2026-10-16T09:30:00+0700); default: when the command runs")
    p.add_argument("--round", type=int); p.add_argument("--kind", default="questions", choices=["questions", "followup"]); p.set_defaults(f=cmd_posted)
    p = sp.add_parser("pending-tests"); p.add_argument("testsets", nargs="?", default=""); p.add_argument("-o", required=True)
    p.add_argument("--tests", help="a file from jira_rest.py xray-tests --steps or pending.json — read offline, no Jira call")
    p.add_argument("--dry-run", action="store_true"); p.set_defaults(f=cmd_pending)
    p = sp.add_parser("update-tests"); p.add_argument("edits", nargs="?"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--review"); p.add_argument("--pending"); p.add_argument("--sync-labels", action="store_true")
    p.add_argument("--backup-dir", help="where to save the old steps before writing (default <WS>/.qa-kit/steps-backup)")
    p.add_argument("--regression-note", nargs="?", const=dt.date.today().strftime("%d/%m/%Y"), metavar="dd/mm/yyyy",
                   help="at the end of the last step's Expected add \"_(Updated <date> per the current page — automation regression)_\"")
    p.set_defaults(f=cmd_update)
    p = sp.add_parser("story-hash"); p.add_argument("issue"); p.add_argument("--ac-fields")
    p.add_argument("--check"); p.add_argument("--update"); p.add_argument("--date"); p.set_defaults(f=cmd_story_hash)
    a = ap.parse_args()
    Q.config(a.config)
    if a.cmd == "pending-tests" and not a.testsets and not a.tests:
        ap.error("pending-tests needs <TESTSET> or --tests tests.json")
    try:
        a.f(a)
    except Q.JiraError as e:
        sys.exit(f"❌ {e}")


if __name__ == "__main__":
    main()
