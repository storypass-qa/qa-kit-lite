#!/usr/bin/env python3
"""qak_common.py — shared part of the plugin's Jira/Xray tools. Python 3.8+ standard library only.

- Reads qa-config.json (lookup order: --config → env QA_CONFIG → walking up from the current folder → <WS>/.qa-tools/<skill>/../../).
- Jira: Cloud (Basic email:API token) and Server/Data Center (Bearer PAT), paginated search.
- Xray: Server/DC (REST /rest/raven/1.0) and Cloud (GraphQL xray.cloud.getxray.app).
- Test run statuses use standard names: TODO · EXECUTING · PASS · FAIL · BLOCKED · ABORTED (mapped to Xray Cloud names automatically).
- 1.3.0: POST is not retried once sent and timed out (avoids duplicates); Jira.search(start=); Xray: members() (reads back the members of
  a Test Set/Plan/Execution), update_run(soft_blocked=True) (Xray does not accept BLOCKED → keep TODO/EXECUTING + a note, no error),
  removing a test from an Execution has a fallback, a run returns 'evidences' + 'steps' (the step version in the run, with per-step results).
  edit_checked() = add/remove then read the members back (Xray Server returns 200 with an error list → goes into the result). Retry by request
  type: PUT that creates a step (Server) is not retried on timeout; GraphQL queries are retried, mutations are not.
  is_cloud(), bug_issue_types() shared by every tool.
- 1.4.0: keys jira.statuses.testing, jira.statuses.story_to_testing_from (qa_runs.py story-testing); no change to the class API.
- 2.0.0: link_type() (jira.link_types.*: blocks/tests/relates), bug_backlog_type() (Bug Backlog issue type when the Story is already Done),
  test_hosts()/is_test_host() (test environment hosts for qa_login.py), kit_dir() (<WS>/.qa-kit); class API unchanged.

Environment variables (never written to files):
  JIRA_TOKEN   PAT (Server/DC) or API token (Cloud)          — required to call Jira
  JIRA_EMAIL   Atlassian account email (Cloud only)
  JIRA_BASE    overrides jira.base_url (optional)
  JIRA_AUTH    "basic" to use Basic user:password on old Server/DC without PAT (optional, needs JIRA_EMAIL = username)
  XRAY_CLIENT_ID, XRAY_CLIENT_SECRET   API key Xray Cloud
  QA_CONFIG    path to qa-config.json (optional)
"""
import base64, json, os, re, socket, sys, time, urllib.error, urllib.parse, urllib.request

VERSION = "1.3.1"


def _utf8_stdio():
    """Windows: when output is redirected (Claude Code, PowerShell, cmd), Python writes in the machine's code page
    (e.g. cp1252) → UnicodeEncodeError on non-ASCII text/emoji. Force stdout/stderr to UTF-8 for every tool."""
    for st in (sys.stdout, sys.stderr):
        try:
            if st is not None and (st.encoding or "").lower().replace("-", "") != "utf8":
                st.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


_utf8_stdio()
CANON = ["TODO", "EXECUTING", "PASS", "FAIL", "BLOCKED", "ABORTED"]
OPEN_RUN = ("TODO", "EXECUTING")
OWNERS = ["DATA", "API", "UI", "FUNC", "MANUAL"]
DEFAULT_OWNER_LABELS = {"DATA": "qa-data", "API": "qa-api", "UI": "qa-ui", "FUNC": "qa-func", "MANUAL": "qa-manual"}
KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]+-\d+$")


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


# ======================================================================
# Configuration
# ======================================================================
def find_config(explicit=None):
    cands = []
    if explicit:
        cands.append(explicit)
    if os.environ.get("QA_CONFIG"):
        cands.append(os.environ["QA_CONFIG"])
    d = os.getcwd()
    while True:
        cands.append(os.path.join(d, "qa-config.json"))
        p = os.path.dirname(d)
        if p == d:
            break
        d = p
    here = os.path.dirname(os.path.abspath(__file__))
    cands.append(os.path.join(here, "..", "..", "qa-config.json"))     # <WS>/.qa-tools/<skill> → <WS>
    for c in cands:
        c = os.path.abspath(os.path.expanduser(c))
        if os.path.isfile(c):
            return c
    return None


_CFG = None


def config(explicit=None, required=False):
    """Returns the config dict (empty when there is no file and required=False)."""
    global _CFG
    if _CFG is not None and not explicit:
        return _CFG
    p = find_config(explicit)
    if not p:
        if required:
            die("❌ qa-config.json not found — run inside the QA workspace, set env QA_CONFIG, "
                "or do the First-time setup section (the skill's references/setup.md).")
        _CFG = {}
        return _CFG
    try:
        with open(p, encoding="utf-8-sig") as f:      # -sig: files saved by Notepad/PowerShell may carry a BOM
            _CFG = json.load(f)
    except ValueError as e:
        die(f"❌ {p} is not valid JSON: {e}")
    _CFG["_path"] = p
    return _CFG


def cfg(path, default=None, c=None):
    cur = c if c is not None else config()
    for k in path.split("."):
        if isinstance(cur, dict) and k in cur:
            cur = cur[k]
        else:
            return default
    return default if cur in (None, "", [], {}) else cur


def workspace():
    """Workspace folder <WS>: the folder holding qa-config.json (also right when the config is shared by several people);
    when the file is not found: storage.workspace, finally the current folder."""
    c = config()
    if c.get("_path"):
        return os.path.dirname(os.path.abspath(c["_path"]))
    ws = cfg("storage.workspace", None, c)
    if ws:
        return os.path.abspath(os.path.expanduser(ws))
    return os.getcwd()


def production_hosts(c=None):
    """Production hosts: environments.production.hosts + the host of the production app_url/api_base ('*.x.com' = every subdomain)."""
    from urllib.parse import urlparse
    c = c if c is not None else config()
    hs = set(cfg("environments.production.hosts", [], c) or [])
    for k in ("app_url", "api_base"):
        u = cfg(f"environments.production.{k}", "", c)
        if u:
            hs.add(urlparse(u).hostname or "")
    return {h.lower() for h in hs if h}


def is_production(url, c=None):
    from urllib.parse import urlparse
    h = (urlparse(url).hostname or "").lower()
    for p in production_hosts(c):
        if (p.startswith("*.") and (h == p[2:] or h.endswith(p[1:]))) or h == p:
            return True
    return False


def _host_in(h, hosts):
    return any((p.startswith("*.") and (h == p[2:] or h.endswith(p[1:]))) or h == p for p in hosts)


def test_hosts(c=None):
    """Test environment hosts: environments.staging.hosts + hosts of the staging app_url/api_base ('*.x.com' = any subdomain)."""
    from urllib.parse import urlparse
    c = c if c is not None else config()
    hs = set(cfg("environments.staging.hosts", [], c) or [])
    for k in ("app_url", "api_base"):
        u = cfg(f"environments.staging.{k}", "", c)
        if u:
            hs.add(urlparse(u).hostname or "")
    return {h.lower() for h in hs if h}


def is_test_host(url, c=None):
    from urllib.parse import urlparse
    h = (urlparse(url).hostname or "").lower()
    return bool(h) and _host_in(h, test_hosts(c)) and not is_production(url, c)


def kit_dir():
    """<WS>/.qa-kit — place for the user's own files (token, credentials), not put in the shared workspace."""
    return os.path.join(workspace(), ".qa-kit")


def link_type(name, default):
    """Jira link type name by jira.link_types.<name> (blocks → Blocks, tests → Tests, relates → Relates)."""
    return cfg(f"jira.link_types.{name}", default)


def bug_backlog_type(c=None):
    """Issue type when recording a bug as a Bug in the Backlog (Story already Done): jira.bug_issue_type (default Bug)."""
    return cfg("jira.bug_issue_type", "Bug", c)


def is_cloud(c=None):
    """Jira Cloud or Server/DC — same logic as the Jira class (env JIRA_DEPLOYMENT/JIRA_BASE first, then qa-config.json)."""
    c = c if c is not None else config()
    base = os.environ.get("JIRA_BASE") or cfg("jira.base_url", "", c) or ""
    dep = (os.environ.get("JIRA_DEPLOYMENT") or cfg("jira.deployment", "", c) or
           ("cloud" if ".atlassian.net" in base else "server")).lower()
    return dep == "cloud"


def bug_issue_types(c=None):
    """Issue types counted as Bug: jira.bug_issue_types (list) + jira.bug_issue_type (the type used when creating a Bug)."""
    c = c if c is not None else config()
    out = [x for x in (cfg("jira.bug_issue_types", [], c) or []) if x]
    one = cfg("jira.bug_issue_type", "Bug", c)
    return out + ([one] if one and one not in out else [])


def owner_labels():
    """Check type labels (labels.type_labels; the old name labels.owners is still read)."""
    lab = dict(DEFAULT_OWNER_LABELS)
    lab.update(cfg("labels.type_labels", None) or cfg("labels.owners", {}) or {})
    return lab


def label(name, default):
    return cfg(f"labels.{name}", default)


def project_key(default=None):
    return cfg("jira.project_key", default)


def env_name():
    return cfg("environments.staging.name", "staging")


def priority_map():
    m = {"Critical": "Highest", "Major": "High", "Minor": "Medium"}
    m.update(cfg("jira.priorities", {}) or {})
    return m


def open_statuses():
    st = cfg("jira.statuses.open", None) or ["To Do", "Open", "In Progress", "Reopened", "Backlog",
                                             "Selected for Development"]
    return {s.lower() for s in st}


def subbug_conf():
    sb = cfg("jira.subbug", {}) or {}
    return {"mode": sb.get("mode") or "subtask", "issue_type": sb.get("issue_type") or "Sub-Bug",
            "issue_type_id": str(sb.get("issue_type_id") or "")}


def browse_url(key):
    base = (os.environ.get("JIRA_BASE") or cfg("jira.base_url", "")).rstrip("/")
    return f"{base}/browse/{key}" if base else key


# ======================================================================
# HTTP
# ======================================================================
def _retry_ok(method, exc, idempotent=None):
    """GET/PUT/DELETE: retry every network error. POST (create issue/comment/…): only retry when it could not connect (DNS, refused),
    never retry once sent and timed out — avoids duplicates. idempotent=True/False overrides by request type
    (e.g. GraphQL query = True; Xray Server PUT that creates a step = False)."""
    if idempotent is True or (idempotent is None and method in ("GET", "PUT", "DELETE", "HEAD")):
        return True
    r = getattr(exc, "reason", exc)
    return isinstance(r, (socket.gaierror, ConnectionRefusedError)) and not isinstance(r, socket.timeout)


class _SafeRedirect(urllib.request.HTTPRedirectHandler):
    """Redirect to another host → drop Authorization/Cookie (urllib sends the token along by default)."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlsplit(newurl).netloc.lower() != urllib.parse.urlsplit(req.full_url).netloc.lower():
            for k in ("Authorization", "Cookie"):
                new.remove_header(k)
        return new


_OPENER = urllib.request.build_opener(_SafeRedirect())


def http(method, url, headers=None, body=None, raw=False, timeout=60, tries=3, idempotent=None):
    """Returns (status, data). data = parsed JSON (or text when raw/not JSON). status None = network error."""
    h = {"Accept": "application/json", "User-Agent": "qa-tools/" + VERSION}
    data = None
    if body is not None:
        if isinstance(body, (bytes, bytearray)):
            data = bytes(body)
        else:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            h["Content-Type"] = "application/json"
    h.update(headers or {})
    last = None
    for i in range(tries):
        req = urllib.request.Request(url, data=data, method=method, headers=h)
        try:
            with _OPENER.open(req, timeout=timeout) as r:
                txt = r.read().decode("utf-8", "replace")
                if raw:
                    return r.status, txt
                try:
                    return r.status, (json.loads(txt) if txt.strip() else None)
                except ValueError:
                    return r.status, txt
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")
            if e.code == 429 and i < tries - 1:                       # rate limited → wait for Retry-After
                try:
                    wait = min(max(int(float(e.headers.get("Retry-After", "10"))), 1), 90)
                except ValueError:
                    wait = 10
                time.sleep(wait)
                continue
            if raw:
                return e.code, txt
            try:
                return e.code, json.loads(txt)
            except ValueError:
                return e.code, txt[:500]
        except Exception as e:                                         # transient network/proxy error → retry
            last = f"{type(e).__name__}: {e}"
            if not _retry_ok(method, e, idempotent):
                break
            time.sleep(2 * (i + 1))
    return None, last


def short(x, n=300):
    s = x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)
    return s[:n]


# ======================================================================
# Jira (Cloud + Server/DC)
# ======================================================================
def token_from_file():
    """env JIRA_TOKEN_FILE=<file> (takes priority over JIRA_TOKEN when both are set): the file must exist and hold exactly 1 string; permissions wider than 600 → warning.
    Never prints the token, never prints the path back."""
    f = os.environ.get("JIRA_TOKEN_FILE")
    if not f:
        return ""
    p = os.path.expanduser(f)
    if not os.path.isfile(p):
        die("❌ Token file not found (env JIRA_TOKEN_FILE). The user creates a 1-line token file, chmod 600, then runs again; "
            "do not paste the token into the chat.")
    if os.name != "nt" and os.stat(p).st_mode & 0o077:
        print(f"⚠️ token file permissions are {os.stat(p).st_mode & 0o777:o} — should be chmod 600", file=sys.stderr)
    try:
        parts = open(p, encoding="utf-8").read().split()
    except (OSError, UnicodeDecodeError) as e:
        die(f"❌ Cannot read the token file ({type(e).__name__})")
    if len(parts) != 1:
        die("❌ Token file is empty or has more than 1 line/string — keep exactly 1 line with the token")
    return parts[0]


class Jira:
    def __init__(self, c=None, need_auth=True):
        c = c if c is not None else config()
        self.base = (os.environ.get("JIRA_BASE") or cfg("jira.base_url", "", c)).rstrip("/")
        if not self.base:
            die("❌ jira.base_url missing in qa-config.json (or env JIRA_BASE).")
        self.cloud = is_cloud(c)
        tok = token_from_file() or os.environ.get("JIRA_TOKEN", "")   # JIRA_TOKEN_FILE set → the file wins (an old exported token may have expired)
        email = os.environ.get("JIRA_EMAIL") or os.environ.get("JIRA_USER") or ""
        self.auth = None
        if tok:
            if self.cloud or os.environ.get("JIRA_AUTH", "").lower() == "basic":
                if not email:
                    die("❌ Jira Cloud needs env JIRA_EMAIL (Atlassian account email) together with JIRA_TOKEN (API token).")
                self.auth = "Basic " + base64.b64encode(f"{email}:{tok}".encode()).decode()
            else:
                self.auth = "Bearer " + tok
        elif need_auth:
            die("❌ Environment variable JIRA_TOKEN missing — " + ("Atlassian API token (with JIRA_EMAIL)" if self.cloud else "Personal Access Token")
                + ". Set it inline in the command for your shell (bash: JIRA_TOKEN=... python3 ... · PowerShell: "
                "$env:JIRA_TOKEN='...'; python ... · cmd: set \"JIRA_TOKEN=...\" && python ...), or JIRA_TOKEN_FILE=<1-line token file, chmod 600> instead of JIRA_TOKEN. "
                "No token yet → Level 0 still works (references/setup.md › Usage levels).")

    # ---- low level ----
    def req(self, method, path, body=None, params=None, raw=False, headers=None, idempotent=None):
        url = path if path.startswith("http") else self.base + path
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
        h = {"Authorization": self.auth} if self.auth else {}
        h.update(headers or {})
        return http(method, url, h, body, raw=raw, idempotent=idempotent)

    def api(self, method, path, body=None, params=None, ok=(200, 201, 204)):
        st, res = self.req(method, "/rest/api/2" + path, body, params)
        if st not in ok:
            raise JiraError(f"{method} {path} → HTTP {st}: {short(res)}")
        return res

    # ---- issue ----
    def get_issue(self, key, fields=None, expand=None):
        p = {}
        if fields:
            p["fields"] = fields if isinstance(fields, str) else ",".join(fields)
        if expand:
            p["expand"] = expand
        return self.api("GET", f"/issue/{key}", params=p)

    def search(self, jql, fields=("summary", "status", "labels", "issuetype"), max_results=1000, start=0):
        """Search by JQL, paginates on its own. Cloud uses /search/jql (nextPageToken); Server/DC uses /search (startAt).
        start = skip the first N results (Cloud: read then dropped). max_results=None = get everything.
        After the call: last_total (Server/DC; Cloud has none) and last_more (results not fetched yet)."""
        flds = fields if isinstance(fields, str) else ",".join(fields)
        self.last_total, self.last_more = None, False
        if max_results is None:
            max_results = 10 ** 9
        if start and self.cloud:
            return self.search(jql, flds, max_results + start)[start:]
        out = []
        if self.cloud:
            token = None
            while len(out) < max_results:
                p = {"jql": jql, "fields": flds, "maxResults": min(100, max_results - len(out))}
                if token:
                    p["nextPageToken"] = token
                st, res = self.req("GET", "/rest/api/2/search/jql", params=p)
                if st == 404:                                         # older site without /search/jql
                    return self._search_offset(jql, flds, max_results, start)
                if st != 200:
                    raise JiraError(f"search → HTTP {st}: {short(res)}")
                out += res.get("issues", [])
                token = res.get("nextPageToken")
                if not token or res.get("isLast") or not res.get("issues"):
                    token = None
                    break
            self.last_more = bool(token) or len(out) > max_results
            return out[:max_results]
        return self._search_offset(jql, flds, max_results, start)

    def _search_offset(self, jql, flds, max_results, start=0):
        out = []
        self.last_total = None
        while len(out) < max_results:
            p = {"jql": jql, "fields": flds, "startAt": start, "maxResults": min(100, max_results - len(out))}
            st, res = self.req("GET", "/rest/api/2/search", params=p)
            if st != 200:
                raise JiraError(f"search → HTTP {st}: {short(res)}")
            iss = res.get("issues", [])
            out += iss
            start += len(iss)
            self.last_total = res.get("total")
            if not iss or start >= res.get("total", 0):
                break
        self.last_more = self.last_total is not None and start < self.last_total
        return out[:max_results]

    def ids(self, keys):
        """{key: id} for a list of issue keys."""
        keys = [k for k in dict.fromkeys(keys) if k]
        res = {}
        for i in range(0, len(keys), 50):
            chunk = keys[i:i + 50]
            for it in self.search("key in (" + ",".join(chunk) + ")", fields="summary", max_results=len(chunk)):
                res[it["key"]] = str(it["id"])
        miss = [k for k in keys if k not in res]
        for k in miss:                                                # key changed (moved) → GET one by one
            st, r = self.req("GET", f"/rest/api/2/issue/{k}", params={"fields": "summary"})
            if st == 200:
                res[k] = str(r["id"])
        return res

    def keys_of_ids(self, ids):
        ids = [str(i) for i in dict.fromkeys(ids) if str(i).isdigit()]
        res = {}
        for i in range(0, len(ids), 50):
            chunk = ids[i:i + 50]
            for it in self.search("id in (" + ",".join(chunk) + ")", fields="summary", max_results=len(chunk)):
                res[str(it["id"])] = it["key"]
        return res

    def create(self, fields):
        return self.api("POST", "/issue", {"fields": fields})

    def update(self, key, body):
        return self.api("PUT", f"/issue/{key}", body)

    def comment(self, key, text):
        return self.api("POST", f"/issue/{key}/comment", {"body": text})

    def transitions(self, key):
        return self.api("GET", f"/issue/{key}/transitions").get("transitions", [])

    def transition(self, key, target, comment=None):
        trs = self.transitions(key)
        t = target.strip().lower()
        tr = next((x for x in trs if str(x.get("id")) == target or (x.get("name") or "").lower() == t
                   or ((x.get("to") or {}).get("name") or "").lower() == t), None)
        if not tr:
            raise JiraError(f"{key} has no transition '{target}'. Available: "
                            + ", ".join(f"{x.get('name')} (→ {(x.get('to') or {}).get('name')}, id {x.get('id')})" for x in trs))
        body = {"transition": {"id": tr["id"]}}
        if comment:
            body["update"] = {"comment": [{"add": {"body": comment}}]}
        self.api("POST", f"/issue/{key}/transitions", body)
        return tr

    def link(self, link_type, inward, outward):
        return self.api("POST", "/issueLink", {"type": {"name": link_type}, "inwardIssue": {"key": inward},
                                              "outwardIssue": {"key": outward}})

    def attach(self, key, path):
        with open(path, "rb") as fh:
            data = fh.read()
        boundary = "----qakitboundary7MA4YWxkTrZu0gW"
        name = os.path.basename(path)
        body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
                f"Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
        st, res = self.req("POST", f"/rest/api/2/issue/{key}/attachments", body,
                           headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                                    "X-Atlassian-Token": "no-check"})
        if st not in (200, 201):
            raise JiraError(f"attach {name} → HTTP {st}: {short(res)}")
        return res

    def myself(self):
        return self.api("GET", "/myself")

    def find_users(self, q):
        params = {"query": q} if self.cloud else {"username": q}
        return self.api("GET", "/user/search", params=params) or []

    def project(self, key):
        return self.api("GET", f"/project/{key}")

    def linked(self, story, c=None):
        """The Story's issue links + sub-tasks, grouped by type: set / plan / exec / bug / other."""
        c = c if c is not None else config()
        iss = self.get_issue(story, "issuelinks,subtasks,summary")
        f = iss.get("fields") or {}
        names = {cfg("xray.test_set_issue_type", "Test Set", c): "set", cfg("xray.test_plan_issue_type", "Test Plan", c): "plan",
                 cfg("xray.test_execution_issue_type", "Test Execution", c): "exec"}
        bugs = set(bug_issue_types(c))
        out = {"set": [], "plan": [], "exec": [], "bug": [], "other": []}
        items = []
        for l in f.get("issuelinks") or []:
            other = l.get("inwardIssue") or l.get("outwardIssue") or {}
            items.append((other, (l.get("type") or {}).get("name", "")))
        seen = set()
        for other, lt in items:
            k = other.get("key")
            if not k or k in seen:
                continue
            seen.add(k)
            of = other.get("fields") or {}
            it = (of.get("issuetype") or {}).get("name", "")
            row = {"key": k, "type": it, "link": lt, "summary": of.get("summary", ""),
                   "status": (of.get("status") or {}).get("name", "")}
            if it in names:
                out[names[it]].append(row)
            elif it in bugs:
                out["bug"].append(row)
            else:
                out["other"].append(row)
        return out

    def mention(self, user):
        """user: dict {name|account_id|accountId} → mention syntax in wiki markup."""
        if not user:
            return ""
        if self.cloud:
            aid = user.get("account_id") or user.get("accountId")
            return f"[~accountid:{aid}]" if aid else ""
        n = user.get("name") or user.get("key")
        return f"[~{n}]" if n else ""


class JiraError(Exception):
    pass


# ======================================================================
# Xray
# ======================================================================
CLOUD_BASES = {"global": "https://xray.cloud.getxray.app", "us": "https://us.xray.cloud.getxray.app",
               "eu": "https://eu.xray.cloud.getxray.app", "au": "https://au.xray.cloud.getxray.app"}
CLOUD_NAMES = {"PASS": ["PASSED", "PASS"], "FAIL": ["FAILED", "FAIL"], "TODO": ["TO DO", "TODO"],
               "EXECUTING": ["EXECUTING"], "BLOCKED": ["BLOCKED"], "ABORTED": ["ABORTED"]}


def canon_status(name):
    s = re.sub(r"[\s_-]", "", (name or "").upper())
    return {"PASSED": "PASS", "PASS": "PASS", "FAILED": "FAIL", "FAIL": "FAIL", "TODO": "TODO",
            "EXECUTING": "EXECUTING", "BLOCKED": "BLOCKED", "ABORTED": "ABORTED"}.get(s, (name or "TODO").upper())


def make_xray(jira, c=None):
    c = c if c is not None else config()
    dep = (os.environ.get("XRAY_DEPLOYMENT") or cfg("xray.deployment", "", c) or ("cloud" if jira.cloud else "server")).lower()
    return XrayCloud(jira, c) if dep == "cloud" else XrayServer(jira, c)


def norm_step(s):
    """Steps of a test or test run (Server/Cloud, several shapes) → {id, action, data, result}; run steps also carry the per-step
    result: status (canonical name, '' = not run), comment, actual, defects, evidences."""
    fld = s.get("fields") or {}

    def val(x):
        return (x.get("raw") if isinstance(x, dict) else x) or ""
    out = {"id": s.get("id"), "action": val(s.get("action") or s.get("step") or fld.get("Action", "")),
           "data": val(s.get("data") or fld.get("Data", "")),
           "result": val(s.get("result") or s.get("expectedResult") or fld.get("Expected Result", ""))}
    st = s.get("status")
    st = st.get("name") if isinstance(st, dict) else st
    dfs = [x.get("key") if isinstance(x, dict) else str(x) for x in s.get("defects") or [] if x]
    ev = [x.get("fileName") or x.get("filename") or x.get("name") or str(x.get("id")) for x in
          (s.get("evidences") or s.get("evidence") or []) if isinstance(x, dict)]
    out.update(status=canon_status(st) if st else "", comment=val(s.get("comment")).strip(),
               actual=val(s.get("actualResult")).strip(), defects=dfs, evidences=ev)
    return out


def step_marks(steps):
    """Results already recorded on each step of the run (status other than TODO, comment, actual, defect, evidence) → ['step 1: FAIL · …']."""
    out = []
    for i, s in enumerate(steps or [], 1):
        bits = ([s["status"]] if s.get("status") and s["status"] != "TODO" else []) + \
            ([f"comment \"{s['comment'][:60]}\""] if s.get("comment") else []) + \
            ([f"actual \"{s['actual'][:60]}\""] if s.get("actual") else []) + \
            ([f"defect {', '.join(s['defects'])}"] if s.get("defects") else []) + \
            ([f"evidence {', '.join(s['evidences'])}"] if s.get("evidences") else [])
        if bits:
            out.append(f"step {i}: " + " · ".join(bits))
    return out


def blocked_note(comment, keep):
    """Xray does not accept BLOCKED → the '→ Status: BLOCKED' line of the comment says which status the run keeps (the ⛔ mark is the result)."""
    note = f"→ Status: BLOCKED (Xray does not accept it — keeping {keep})"
    comment = comment or ""
    i = comment.rfind("→ Status: BLOCKED")
    if i < 0:
        return (comment + "\n" + note) if comment else note
    j = comment.find("\n", i)
    return comment[:i] + note + ("" if j < 0 else comment[j:])


def xray_errors(res):
    """Xray Server returns 200 with a list of error strings when some test could not be processed; [] / empty = done."""
    if isinstance(res, list):
        return [str(x) for x in res if isinstance(x, str) and x.strip()]
    if isinstance(res, str) and res.strip() and res.strip() not in ("[]", "{}"):
        return [res.strip()[:300]]
    return []


def norm_run(test, run_id, status, comment, defects, extra=None):
    d = {"test": test, "id": run_id, "status": canon_status(status), "status_raw": status, "comment": comment or "",
         "defects": [x for x in defects if x]}
    d.update(extra or {})
    return d


class XrayBase:
    kind = "?"

    def __init__(self, jira, c):
        self.j, self.c = jira, c
        self.project = cfg("jira.project_key", None, c)

    # Shared: filter by label after fetching the container's tests
    @staticmethod
    def filter_labels(issues, has=(), not_has=()):
        out = []
        for i in issues:
            labs = set((i.get("fields") or {}).get("labels") or [])
            if all(h in labs for h in has) and not any(n in labs for n in not_has):
                out.append(i)
        return out

    blocked_rejected = False      # Xray already rejected BLOCKED in this pass → later runs keep TODO right away, no retry

    # Shared: update a test run + re-check
    def update_run(self, exec_key, test, status=None, comment=None, add=(), remove=(), soft_blocked=False):
        """Writes a test run (standard status, full new comment, add/remove defects) then reads it back to check.
        soft_blocked=True: Xray does not accept BLOCKED (the project has no such status, or accepts it then silently drops it) → the run keeps
        TODO/EXECUTING, the comment says '→ Status: BLOCKED (Xray does not accept it — keeping …)', not counted as an error; run_after['blocked_kept'].
        Returns (ok, run_after, errors[])."""
        run = self.get_run(exec_key, test)
        if not run or not run.get("id"):
            return False, run, [f"{test}: test run not found in {exec_key}"]
        keep = None
        soft = soft_blocked and status == "BLOCKED"
        if soft and self.blocked_rejected:
            keep = run["status"] if run["status"] in OPEN_RUN else "TODO"
            comment = blocked_note(comment, keep)
            status = keep if keep != run["status"] else None
        bad, rejected = self._write(run, status, comment, list(add), list(remove))
        chk = self.get_run(exec_key, test) or {}
        if soft and keep is None and (rejected or chk.get("status") in OPEN_RUN):
            self.blocked_rejected = True
            keep = run["status"] if run["status"] in OPEN_RUN else "TODO"
            comment = blocked_note(comment, keep)
            st2 = keep if chk.get("status") != keep else None
            bad = [b for b in bad if "rejected status" not in b]
            bad2, rej2 = self._write(chk if chk.get("id") else run, st2, comment, [], [])
            bad += bad2 + ([f"{test}: Xray does not accept BLOCKED, and it did not go back to {keep} either — fix by hand"] if rej2 else [])
            status = keep
            chk = self.get_run(exec_key, test) or {}
        want = status or run["status"]
        dfs = chk.get("defects", [])
        miss = [k for k in add if k not in dfs]
        left = [k for k in remove if k in dfs]
        if miss or left:                                             # retry the defect part only
            self._defects(chk or run, miss, left)
            chk = self.get_run(exec_key, test) or {}
            dfs = chk.get("defects", [])
        okc = not comment or comment.strip().split("\n")[-1][:60] in (chk.get("comment") or "")
        ok = (chk.get("status") == want) and all(k in dfs for k in add) and not any(k in dfs for k in remove) and okc
        if not ok:
            bad.append(f"{test}: expected {want} +{list(add)} −{list(remove)}, actual {chk.get('status')} {dfs}"
                       + ("" if okc else " · comment not written"))
        if keep:
            chk["blocked_kept"] = keep
        return ok, chk, bad

    def _rollback_new(self, test, old, delete):
        """Adding steps failed midway → remove the NEW steps just added (ids outside the old steps), leave the old steps alone. Returns a message."""
        cur = self.steps(test)
        if cur is None:
            return "cannot read back to remove the new steps just added — check by hand"
        ids = {str(s.get("id")) for s in old}
        extra = [c.get("id") for c in cur if str(c.get("id")) not in ids]
        left = [i for i in extra if not delete(i)]
        return f"removed {len(extra) - len(left)}/{len(extra)} new steps added" + (f", id {left} remain — delete by hand" if left else "")

    def _check_steps(self, test, steps):
        """Read back after replacing steps: right number of steps and right content (ignoring whitespace differences)."""
        now = self.steps(test)
        if now is None:
            return [f"{test}: cannot read steps back to check"]
        if len(now) != len(steps):
            return [f"{test}: has {len(now)} steps, needs {len(steps)}"]
        norm = lambda x: re.sub(r"\s+", " ", str(x or "")).strip()
        key = lambda s: (norm(s.get("action")), norm(s.get("data")), norm(s.get("result")))
        diff = [i for i, (a, b) in enumerate(zip(now, steps), 1) if key(a) != key(b)]
        return [f"{test}: step {diff} read back differs from the version sent — check on Xray"] if diff else []

    def members(self, kind, key):
        """Set of test keys (kind set|plan|exec) or Executions (plan-exec) currently in the container — to read back after add/remove.
        None = could not read."""
        try:
            return self._members(kind, key)
        except JiraError:
            return None

    def edit_checked(self, kind, container, keys, add=True):
        """Add (add=True) / remove tests then read the members back. Returns (errors[], notes[]): an error when the read-back is not right, or
        it could not be read back and Xray reported an error; Xray reported an error but the read-back is right → a note."""
        keys = list(dict.fromkeys(k for k in keys if k))
        if not keys:
            return [], []
        errs = (self.add_tests if add else self.remove_tests)(kind, container, keys)
        have = self.members(kind, container)
        if have is None:
            return errs + ([] if not errs else [f"{kind} {container}: could not read the list back to check"]), []
        wrong = [k for k in keys if (k in have) != add]
        if wrong:
            return [f"{'add to' if add else 'remove from'} {kind} {container}: read-back shows it is not {'there' if add else 'removed'} yet "
                    f"{', '.join(wrong)}"] + errs, []
        return [], errs


class XrayServer(XrayBase):
    kind = "server"

    def _x(self, method, path, body=None, params=None, idempotent=None):
        return self.j.req(method, "/rest/raven/1.0" + path, body, params, idempotent=idempotent)

    # ---- read ----
    def exec_tests(self, exec_key, fields=("summary", "labels", "status")):
        try:
            iss = self.j.search(f'issue in testExecutionTests("{exec_key}") ORDER BY key ASC', fields=fields)
            if iss:
                return iss
        except JiraError:
            pass
        st, res = self._x("GET", f"/api/testexec/{exec_key}/test", params={"detailed": "false"})
        if st != 200 or not isinstance(res, list):
            raise JiraError(f"Could not get the tests of {exec_key}: HTTP {st} {short(res)}")
        keys = [x.get("key") for x in res if x.get("key")]
        if not keys:
            return []
        out = []
        for i in range(0, len(keys), 50):
            out += self.j.search("key in (" + ",".join(keys[i:i + 50]) + ") ORDER BY key ASC", fields=fields)
        return out

    def set_tests(self, set_key, fields=("summary", "labels", "status")):
        """Tests in a Test Set (JQL testSetTests, falling back to Xray REST)."""
        try:
            iss = self.j.search(f'issue in testSetTests("{set_key}") ORDER BY key ASC', fields=fields)
            if iss:
                return iss
        except JiraError:
            pass
        st, res = self._x("GET", f"/api/testset/{set_key}/test")
        if st != 200 or not isinstance(res, list):
            raise JiraError(f"Could not get the tests of {set_key}: HTTP {st} {short(res)}")
        keys = [x.get("key") for x in res if x.get("key")]
        out = []
        for i in range(0, len(keys), 50):
            out += self.j.search("key in (" + ",".join(keys[i:i + 50]) + ") ORDER BY key ASC", fields=fields)
        return out

    def get_run(self, exec_key, test):
        st, run = self._x("GET", "/api/testrun", params={"testExecIssueKey": exec_key, "testIssueKey": test})
        if st != 200:
            return None
        run = run[0] if isinstance(run, list) and run else run
        if not isinstance(run, dict):
            return None
        dfs = [x.get("key") if isinstance(x, dict) else str(x) for x in run.get("defects") or []]
        ev = [x.get("fileName") or x.get("filename") or x.get("name") or str(x.get("id")) for x in run.get("evidences") or []
              if isinstance(x, dict)]
        return norm_run(test, run.get("id"), run.get("status", "TODO"), run.get("comment"), dfs,
                        {"raw": run, "steps": [norm_step(x) for x in run.get("steps") or []], "evidences": ev})

    def exec_runs(self, exec_key, only=None):
        out = {}
        for iss in self.exec_tests(exec_key):
            k = iss["key"]
            if only and k not in only:
                continue
            r = self.get_run(exec_key, k)
            if not r:
                print(f"⚠️ {k}: could not read the test run", file=sys.stderr)
                continue
            f = iss.get("fields") or {}
            r.update(summary=f.get("summary", ""), labels=f.get("labels") or [])
            out[k] = r
        return out

    def steps(self, test):
        """Steps of a test; None = could not read (HTTP/network error) — not the same as [] (the test really has no steps)."""
        st, steps = self._x("GET", f"/api/test/{test}/step")
        if st != 200 or not isinstance(steps, list):
            return None
        out = []
        for s in steps:
            fld = s.get("fields") or {}

            def val(x):
                return (x.get("raw") if isinstance(x, dict) else x) or ""
            out.append({"id": s.get("id"), "action": val(s.get("step", fld.get("Action", ""))),
                        "data": val(s.get("data", fld.get("Data", ""))),
                        "result": val(s.get("result", fld.get("Expected Result", "")))})
        return out

    def steps_many(self, tests):
        """{test: steps | None (could not read)}."""
        return {t: self.steps(t) for t in tests}

    # ---- ghi test run ----
    def _write(self, run, status, comment, add, remove):
        """Returns (errors[], did Xray reject the status?)."""
        bad, rid, rejected = [], run["id"], False
        body = {}
        if comment is not None:
            body["comment"] = comment
        if status and status != run["status"]:
            body["status"] = status
        if add or remove:
            body["defects"] = {k: v for k, v in (("add", add), ("remove", remove)) if v}
        if not body:
            return bad, rejected
        st, _ = self._x("PUT", f"/api/testrun/{rid}", body)
        if st not in (200, 204):                                     # partial
            rest = {k: v for k, v in body.items() if k != "status"}
            st1 = None
            if rest:
                st1, _ = self._x("PUT", f"/api/testrun/{rid}", rest)
            if rest and st1 not in (200, 204):
                self._defects(run, add, remove)
                if comment is not None:
                    self.j.req("PUT", f"/rest/raven/1.0/api/testrun/{rid}/comment", comment)
            if "status" in body:
                st2, _ = self.j.req("PUT", f"/rest/raven/1.0/api/testrun/{rid}/status", params={"status": body["status"]})
                if st2 not in (200, 204):
                    rejected = True
                    bad.append(f"{run['test']}: Xray rejected status {body['status']} (HTTP {st2}) — kept "
                               f"{run['status']}" + ("; the project may not have a BLOCKED status" if body["status"] == "BLOCKED" else ""))
        return bad, rejected

    def _defects(self, run, add, remove):
        rid = run["id"]
        for k in add:
            self._x("POST", f"/api/testrun/{rid}/defect", [k])
        for k in remove:
            self._x("DELETE", f"/api/testrun/{rid}/defect/{k}")

    # ---- test / steps ----
    def set_steps(self, test, steps):
        """Replaces all steps: adds the new steps first, deletes the old ones only after all are added (a failure midway never leaves the test without steps).
        Old steps cannot be read → add nothing (avoids a test with both old and new steps)."""
        old = self.steps(test)
        if old is None:
            return [f"{test}: could not read the current steps → steps not changed (avoids mixing old/new steps) — run again later"]
        bad = []
        for n, s in enumerate(steps, 1):
            st, r = self._x("PUT", f"/api/test/{test}/step",          # this PUT CREATES a step → not resent on timeout
                            {"step": s.get("action", ""), "data": s.get("data", ""), "result": s.get("result", "")},
                            idempotent=False)
            if st not in (200, 201):
                bad.append(f"{test}: add step {n}/{len(steps)} HTTP {st} {short(r, 150)}")
                break
        if bad:
            return bad + [f"{test}: kept the {len(old)} old steps (not deleted); "
                          + self._rollback_new(test, old, lambda i: self._x("DELETE", f"/api/test/{test}/step/{i}")[0] in (200, 204))]
        for s in old:
            sd, _ = self._x("DELETE", f"/api/test/{test}/step/{s['id']}")
            if sd not in (200, 204):
                bad.append(f"{test}: deleting old step {s['id']} failed HTTP {sd} — test has both old and new steps, delete by hand")
        return bad + self._check_steps(test, steps)

    def create_test(self, project, summary, description, steps, labels=None, priority=None, folder=None):
        f = {"project": {"key": project}, "issuetype": {"name": cfg("xray.test_issue_type", "Test", self.c)},
             "summary": summary, "description": description or ""}
        if labels:
            f["labels"] = labels
        if priority:
            f["priority"] = {"name": priority}
        key = self.j.create(f)["key"]
        bad = self.set_steps(key, steps)
        if folder:
            bad += self.add_to_folder(project, folder, [key])
        return key, bad

    # ---- put tests into a Set / Plan / Execution ----
    PATHS = {"set": "/api/testset/{k}/test", "plan": "/api/testplan/{k}/test", "exec": "/api/testexec/{k}/test",
             "plan-exec": "/api/testplan/{k}/testexecution"}

    def add_tests(self, kind, container, keys):
        """HTTP error, or 200 with an error list (Xray Server reports tests it could not add) → returns the error list."""
        if not keys:
            return []
        st, r = self._x("POST", self.PATHS[kind].format(k=container), {"add": list(keys)})
        if st in (200, 201, 204):
            return [f"add to {kind} {container}: {e}" for e in xray_errors(r)]
        return [f"add to {kind} {container}: HTTP {st} {short(r, 200)}"]

    def remove_tests(self, kind, container, keys):
        if not keys:
            return []
        st, r = self._x("POST", self.PATHS[kind].format(k=container), {"remove": list(keys)})
        if st in (200, 201, 204):
            return [f"remove from {kind} {container}: {e}" for e in xray_errors(r)]
        if kind not in ("set", "plan", "exec"):
            return [f"remove from {kind} {container}: HTTP {st} {short(r, 200)}"]
        bad = []                                                      # old Xray version: DELETE test by test
        for k in keys:
            st2, r2 = self._x("DELETE", self.PATHS[kind].format(k=container) + f"/{k}")
            if st2 not in (200, 204):
                bad.append(f"remove {k} from {kind} {container}: HTTP {st}/{st2} {short(r2, 150)}")
        return bad

    def _members(self, kind, key):
        st, r = self._x("GET", self.PATHS[kind].format(k=key))
        if st != 200:
            raise JiraError(f"GET {self.PATHS[kind].format(k=key)}: HTTP {st} {short(r)}")
        if isinstance(r, dict):
            r = r.get("tests") or r.get("testExecutions") or []
        return {(x.get("key") if isinstance(x, dict) else str(x)) for x in (r or [])}

    # ---- Test Repository ----
    def folders(self, project):
        st, r = self._x("GET", f"/api/testrepository/{project}/folders")
        if st != 200:
            raise JiraError(f"Could not read the Test Repository of {project}: HTTP {st} {short(r)}")
        return r.get("folders", []) if isinstance(r, dict) else (r or [])

    def ensure_folder(self, project, path):
        """Creates (if missing) each level of the path '/A/B', returns the id of the last folder. Never creates duplicate names on one level."""
        parts = [p for p in path.strip("/").split("/") if p]
        parent, level = -1, self.folders(project)
        for name in parts:
            hit = next((f for f in level if f.get("name") == name), None)
            if hit:
                parent, level = hit["id"], hit.get("folders", []) or []
                continue
            st, r = self._x("POST", f"/api/testrepository/{project}/folders/{parent}", {"name": name})
            if st not in (200, 201) or not isinstance(r, dict) or "id" not in r:
                raise JiraError(f"Creating folder '{name}' failed with HTTP {st}: {short(r)}")
            parent, level = r["id"], []
        return parent

    def add_to_folder(self, project, path, keys):
        try:
            fid = self.ensure_folder(project, path)
        except JiraError as e:
            return [str(e)]
        st, r = self._x("PUT", f"/api/testrepository/{project}/folders/{fid}/tests", {"add": list(keys)})
        return [] if st in (200, 204) else [f"move to folder {path}: HTTP {st} {short(r, 200)}"]

    def folder_tree(self, project):
        out = []

        def walk(fs, pre):
            for f in fs:
                p = pre + "/" + f.get("name", "")
                out.append({"path": p, "id": f.get("id"), "tests": f.get("testsCount")})
                walk(f.get("folders", []) or [], p)
        walk(self.folders(project), "")
        return out


class XrayCloud(XrayBase):
    kind = "cloud"

    def __init__(self, jira, c):
        super().__init__(jira, c)
        region = (cfg("xray.cloud_region", "global", c) or "global").lower()
        self.base = os.environ.get("XRAY_BASE") or CLOUD_BASES.get(region, CLOUD_BASES["global"])
        self._tok = None
        self._status_names = None

    def token(self):
        if self._tok:
            return self._tok
        cid, sec = os.environ.get("XRAY_CLIENT_ID"), os.environ.get("XRAY_CLIENT_SECRET")
        if not cid or not sec:
            die("❌ Xray Cloud needs env XRAY_CLIENT_ID and XRAY_CLIENT_SECRET (Xray › Settings › API Keys). "
                "Set them inline in the command, never in a file.")
        st, r = http("POST", self.base + "/api/v2/authenticate", body={"client_id": cid, "client_secret": sec}, raw=True)
        if st != 200:
            die(f"❌ Xray Cloud authenticate failed with HTTP {st}: {short(r)}")
        self._tok = r.strip().strip('"')
        return self._tok

    def gql(self, query, variables=None):
        # queries (reads) are retried on network errors/timeouts; mutations (writes) are not — avoids writing twice
        st, r = http("POST", self.base + "/api/v2/graphql", {"Authorization": "Bearer " + self.token()},
                     {"query": query, "variables": variables or {}}, idempotent=not query.lstrip().startswith("mutation"))
        if st != 200 or not isinstance(r, dict):
            raise JiraError(f"Xray GraphQL HTTP {st}: {short(r)}")
        if r.get("errors"):
            raise JiraError("Xray GraphQL: " + "; ".join(e.get("message", "") for e in r["errors"])[:400])
        return r.get("data") or {}

    # ---- read ----
    def _exec(self, exec_key, sub):
        d = self.gql('query($jql: String) { getTestExecutions(jql: $jql, limit: 1) { results { issueId ' + sub + ' } } }',
                     {"jql": f'key = "{exec_key}"'})
        res = (d.get("getTestExecutions") or {}).get("results") or []
        if not res:
            raise JiraError(f"Test Execution {exec_key} not found on Xray Cloud")
        return res[0]

    def exec_issue_id(self, exec_key):
        return self._exec(exec_key, "")["issueId"]

    def exec_tests(self, exec_key, fields=("summary", "labels", "status")):
        flds = json.dumps(list(fields) + ["key"])
        out, start = [], 0
        while True:
            e = self._exec(exec_key, 'tests(limit: 100, start: %d) { total results { issueId jira(fields: %s) } }' % (start, flds))
            t = e.get("tests") or {}
            for x in t.get("results") or []:
                jf = x.get("jira") or {}
                out.append({"key": jf.get("key"), "id": x.get("issueId"), "fields": jf})
            start += 100
            if start >= (t.get("total") or 0):
                break
        return sorted(out, key=lambda i: (i["key"].split("-")[0], int(i["key"].split("-")[1]) if i["key"] else 0))

    def set_tests(self, set_key, fields=("summary", "labels", "status")):
        """Tests in a Test Set via GraphQL getTestSets (Cloud may not support the JQL testSetTests)."""
        flds = json.dumps(list(fields) + ["key"])
        out, start = [], 0
        while True:
            d = self.gql('query($jql: String) { getTestSets(jql: $jql, limit: 1) { results { issueId '
                         'tests(limit: 100, start: %d) { total results { issueId jira(fields: %s) } } } } }' % (start, flds),
                         {"jql": f'key = "{set_key}"'})
            res = (d.get("getTestSets") or {}).get("results") or []
            if not res:
                raise JiraError(f"Test Set {set_key} not found on Xray Cloud")
            t = res[0].get("tests") or {}
            for x in t.get("results") or []:
                jf = x.get("jira") or {}
                out.append({"key": jf.get("key"), "id": x.get("issueId"), "fields": jf})
            start += 100
            if start >= (t.get("total") or 0):
                break
        return sorted(out, key=lambda i: (i["key"].split("-")[0], int(i["key"].split("-")[1]) if i["key"] else 0))

    def _norm_defects(self, dfs):
        dfs = [str(x) for x in dfs or []]
        ids = [x for x in dfs if x.isdigit()]
        m = self.j.keys_of_ids(ids) if ids else {}
        return [m.get(x, x) for x in dfs]

    def exec_runs(self, exec_key, only=None):
        out, start, raw = {}, 0, []
        while True:
            e = self._exec(exec_key, 'testRuns(limit: 100, start: %d) { total results { id status { name } comment defects '
                                     'test { issueId jira(fields: ["key","summary","labels"]) } } }' % start)
            tr = e.get("testRuns") or {}
            raw += tr.get("results") or []
            start += 100
            if start >= (tr.get("total") or 0):
                break
        allids = [str(x) for r in raw for x in (r.get("defects") or []) if str(x).isdigit()]
        idmap = self.j.keys_of_ids(allids) if allids else {}
        for r in raw:
            jf = (r.get("test") or {}).get("jira") or {}
            k = jf.get("key")
            if not k or (only and k not in only):
                continue
            dfs = [idmap.get(str(x), str(x)) for x in r.get("defects") or []]
            out[k] = norm_run(k, r.get("id"), (r.get("status") or {}).get("name"), r.get("comment"), dfs,
                              {"summary": jf.get("summary", ""), "labels": jf.get("labels") or [],
                               "test_id": (r.get("test") or {}).get("issueId")})
        return dict(sorted(out.items(), key=lambda kv: int(kv[0].split("-")[1])))

    def get_run(self, exec_key, test):
        ids = self.j.ids([exec_key, test])
        if exec_key not in ids or test not in ids:
            return None
        d = self.gql('query($t: String, $e: String) { getTestRun(testIssueId: $t, testExecIssueId: $e) '
                     '{ id status { name } comment defects evidence { id filename } steps { id action data result '
                     'status { name } comment actualResult defects evidence { id filename } } } }',
                     {"t": ids[test], "e": ids[exec_key]})
        r = d.get("getTestRun")
        if not r:
            return None
        ev = [x.get("filename") or str(x.get("id")) for x in r.get("evidence") or [] if isinstance(x, dict)]
        return norm_run(test, r.get("id"), (r.get("status") or {}).get("name"), r.get("comment"),
                        self._norm_defects(r.get("defects")),
                        {"test_id": ids[test], "steps": [norm_step(x) for x in r.get("steps") or []], "evidences": ev})

    def steps_many(self, tests):
        """{test: steps | None (Xray did not return that test)}. GraphQL error → JiraError."""
        tests = list(dict.fromkeys(tests))
        out = {t: None for t in tests}
        for i in range(0, len(tests), 100):
            chunk = tests[i:i + 100]
            d = self.gql('query($jql: String, $n: Int!) { getTests(jql: $jql, limit: $n) { results { issueId '
                         'jira(fields: ["key"]) steps { id action data result } } } }',
                         {"jql": "key in (" + ",".join(chunk) + ")", "n": len(chunk)})
            for x in (d.get("getTests") or {}).get("results") or []:
                k = (x.get("jira") or {}).get("key")
                if k in out:
                    out[k] = [{"id": s.get("id"), "action": s.get("action") or "", "data": s.get("data") or "",
                               "result": s.get("result") or ""} for s in x.get("steps") or []]
        return out

    def steps(self, test):
        """Steps of a test; None = could not read."""
        try:
            return self.steps_many([test]).get(test)
        except JiraError:
            return None

    # ---- ghi test run ----
    def status_name(self, canon):
        over = (cfg("xray.status_names", {}, self.c) or {}).get(canon)
        if over:
            return [over]
        if self._status_names is None:
            try:
                d = self.gql("query { getStatuses { name } }")
                self._status_names = [s.get("name") for s in d.get("getStatuses") or [] if s.get("name")]
            except JiraError:
                self._status_names = []
        cands = CLOUD_NAMES.get(canon, [canon])
        have = [n for n in self._status_names if canon_status(n) == canon]
        return have + [c for c in cands if c not in have]

    def _write(self, run, status, comment, add, remove):
        """Returns (errors[], did Xray reject the status?)."""
        bad, rid, rejected = [], run["id"], False
        if status and status != run["status"]:
            err = None
            for name in self.status_name(status):
                try:
                    self.gql('mutation($id: String!, $s: String!) { updateTestRunStatus(id: $id, status: $s) }',
                             {"id": rid, "s": name})
                    err = None
                    break
                except JiraError as e:
                    err = str(e)
            if err:
                rejected = True
                bad.append(f"{run['test']}: Xray Cloud rejected status {status} — kept {run['status']} ({err[:120]})")
        if comment is not None and comment != run.get("comment"):
            try:
                self.gql('mutation($id: String!, $c: String!) { updateTestRunComment(id: $id, comment: $c) }',
                         {"id": rid, "c": comment})
            except JiraError as e:
                bad.append(f"{run['test']}: writing the comment failed {str(e)[:120]}")
        self._defects(run, add, remove)
        return bad, rejected

    def _defects(self, run, add, remove):
        rid = run["id"]
        if add:
            try:
                self.gql('mutation($id: String!, $i: [String]!) { addDefectsToTestRun(id: $id, issues: $i) { warnings } }',
                         {"id": rid, "i": list(add)})
            except JiraError as e:
                print(f"⚠️ add defect {add}: {e}", file=sys.stderr)
        if remove:
            ids = self.j.ids(remove)
            try:
                self.gql('mutation($id: String!, $i: [String]!) { removeDefectsFromTestRun(id: $id, issues: $i) }',
                         {"id": rid, "i": list(remove) + [ids[k] for k in remove if k in ids]})
            except JiraError as e:
                print(f"⚠️ remove defect {remove}: {e}", file=sys.stderr)

    # ---- test / steps ----
    def set_steps(self, test, steps):
        """Replaces all steps: adds the new steps first, deletes the old ones by id only after all are added.
        Old steps cannot be read → add nothing (avoids a test with both old and new steps)."""
        tid = self.j.ids([test]).get(test)
        if not tid:
            return [f"{test}: issue not found"]
        old = self.steps(test)
        if old is None:
            return [f"{test}: could not read the current steps → steps not changed (avoids mixing old/new steps) — run again later"]
        bad = []
        for n, s in enumerate(steps, 1):
            try:
                self.gql('mutation($id: String!, $s: CreateStepInput!) { addTestStep(issueId: $id, step: $s) { id } }',
                         {"id": tid, "s": {"action": s.get("action", ""), "data": s.get("data", ""), "result": s.get("result", "")}})
            except JiraError as e:
                bad.append(f"{test}: add step {n}/{len(steps)} failed {str(e)[:150]}")
                break

        def rm(i):
            try:
                self.gql('mutation($id: String!) { removeTestStep(stepId: $id) }', {"id": str(i)})
                return True
            except JiraError:
                return False
        if bad:
            return bad + [f"{test}: kept the {len(old)} old steps (not deleted); " + self._rollback_new(test, old, rm)]
        for s in old:
            if not rm(s["id"]):
                bad.append(f"{test}: deleting old step {s['id']} failed — test has both old and new steps, delete by hand")
        return bad + self._check_steps(test, steps)

    def create_test(self, project, summary, description, steps, labels=None, priority=None, folder=None):
        fields = {"summary": summary, "project": {"key": project}, "description": description or ""}
        if labels:
            fields["labels"] = labels
        if priority:
            fields["priority"] = {"name": priority}
        v = {"jira": {"fields": fields},
             "steps": [{"action": s.get("action", ""), "data": s.get("data", ""), "result": s.get("result", "")} for s in steps]}
        q = ('mutation($jira: JSON!, $steps: [CreateStepInput]%s) { createTest(testType: { name: "Manual" }, steps: $steps, '
             '%sjira: $jira) { test { issueId jira(fields: ["key"]) } warnings } }')
        if folder:
            self.ensure_folder(project, folder)
            v["folder"] = folder
            d = self.gql(q % (", $folder: String", "folderPath: $folder, "), v)
        else:
            d = self.gql(q % ("", ""), v)
        t = (d.get("createTest") or {}).get("test") or {}
        key = (t.get("jira") or {}).get("key")
        if not key:
            raise JiraError(f"createTest returned no key: {short(d)}")
        warn = (d.get("createTest") or {}).get("warnings") or []
        return key, [f"{key}: {w}" for w in warn]

    # ---- gom test ----
    MUT = {"set": ("addTestsToTestSet", "testIssueIds", "removeTestsFromTestSet"),
           "plan": ("addTestsToTestPlan", "testIssueIds", "removeTestsFromTestPlan"),
           "exec": ("addTestsToTestExecution", "testIssueIds", "removeTestsFromTestExecution"),
           "plan-exec": ("addTestExecutionsToTestPlan", "testExecIssueIds", "removeTestExecutionsFromTestPlan")}

    def _ids_or_bad(self, container, keys):
        ids = self.j.ids([container] + list(keys))
        miss = [k for k in [container] + list(keys) if k not in ids]
        return ids, ([f"issues not found: {', '.join(miss)}"] if miss else [])

    def add_tests(self, kind, container, keys):
        if not keys:
            return []
        ids, bad = self._ids_or_bad(container, keys)
        if bad:
            return bad
        m, arg, _ = self.MUT[kind]
        try:
            d = self.gql('mutation($id: String!, $t: [String]!) { %s(issueId: $id, %s: $t) { warning } }' % (m, arg),
                         {"id": ids[container], "t": [ids[k] for k in keys]})
            w = (d.get(m) or {}).get("warning")
            return [f"{kind} {container}: {w}"] if w else []
        except JiraError as e:
            return [f"add to {kind} {container}: {e}"]

    def _members(self, kind, key):
        if kind == "exec":
            return {i["key"] for i in self.exec_tests(key, ("summary",))}
        if kind == "set":
            return {i["key"] for i in self.set_tests(key, ("summary",))}
        sub = "tests" if kind == "plan" else "testExecutions"
        out, start = set(), 0
        while True:
            d = self.gql('query($jql: String) { getTestPlans(jql: $jql, limit: 1) { results { issueId '
                         '%s(limit: 100, start: %d) { total results { issueId jira(fields: ["key"]) } } } } }' % (sub, start),
                         {"jql": f'key = "{key}"'})
            res = (d.get("getTestPlans") or {}).get("results") or []
            if not res:
                raise JiraError(f"Test Plan {key} not found on Xray Cloud")
            t = res[0].get(sub) or {}
            out |= {(x.get("jira") or {}).get("key") for x in t.get("results") or []}
            start += 100
            if start >= (t.get("total") or 0):
                break
        return {k for k in out if k}

    def remove_tests(self, kind, container, keys):
        if not keys:
            return []
        ids, bad = self._ids_or_bad(container, keys)
        if bad:
            return bad
        _, arg, m = self.MUT[kind]
        try:
            self.gql('mutation($id: String!, $t: [String]!) { %s(issueId: $id, %s: $t) }' % (m, arg),
                     {"id": ids[container], "t": [ids[k] for k in keys]})
            return []
        except JiraError as e:
            return [f"remove from {kind} {container}: {e}"]

    # ---- Test Repository (by path) ----
    def _pid(self, project):
        return str(self.j.project(project)["id"])

    def ensure_folder(self, project, path):
        pid = self._pid(project)
        parts = [p for p in path.strip("/").split("/") if p]
        cur = ""
        for p in parts:
            cur += "/" + p
            try:
                self.gql('mutation($p: String, $path: String!) { createFolder(projectId: $p, path: $path) { folder { path } } }',
                         {"p": pid, "path": cur})
            except JiraError as e:
                if "exist" not in str(e).lower():
                    raise
        return cur

    def add_to_folder(self, project, path, keys):
        try:
            self.ensure_folder(project, path)
            ids = self.j.ids(keys)
            self.gql('mutation($p: String, $path: String!, $t: [String]!) { addTestsToFolder(projectId: $p, path: $path, '
                     'testIssueIds: $t) { warnings } }', {"p": self._pid(project), "path": path, "t": [ids[k] for k in keys if k in ids]})
            return []
        except JiraError as e:
            return [f"move to folder {path}: {e}"]

    def folder_tree(self, project):
        d = self.gql('query($p: String) { getFolder(projectId: $p, path: "/") { name path testsCount folders } }',
                     {"p": self._pid(project)})
        out = []

        def walk(f):
            for ch in (f or {}).get("folders") or []:
                if isinstance(ch, dict):
                    out.append({"path": ch.get("path"), "tests": ch.get("testsCount")})
                    walk(ch)
        walk(d.get("getFolder"))
        return out
