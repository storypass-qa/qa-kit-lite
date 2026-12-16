# Setup and run environment — read once at the start of each session

Goal: know **`<WS>`** (the project's QA working folder, holding `qa-config.json`), **`$T`** (this skill's tool folder), where the **QA workspace** is, and where commands run. `qa-config.json` is shared with the `qa-xray-tests` plugin (if installed): whichever skill runs first creates it, the other only adds missing keys.

## 1. Session type

| Session type | Signs | Where the tools run |
|---|---|---|
| **A. Claude Code** (terminal, IDE, the app's Code tab) | Has a `Bash` tool running on the user's computer; has a "Base directory for this skill" line | Right on the computer |
| **B. The Claude app + a linked computer with a shell** | Has a tool running commands on the user's computer (e.g. `device_bash`) | On the user's computer through that tool (the computer needs Python 3.8+; Windows runs it natively, no WSL needed) |
| **C. The Claude app without running commands on the computer** | Only Claude's sandbox (maybe with a tool copying files to/from the computer) | The sandbox. Can only call Jira reachable from the Internet (Jira Cloud, or Server/DC exposed to the Internet). Jira only reachable through a company VPN → ask the user to open it in Claude Code (or the app with a shell on the computer) |

## 2. `<WS>` and `qa-config.json`

1. The user gave a path → use it.
2. Otherwise → look for `qa-config.json`: the current folder and its parents; `~/QA/*/qa-config.json`; (type B) the linked computer's folders; (type C) a `qa-config.json` doc in the claude.ai Project attached to the session.
3. Several projects found → ask 1 question to pick. None → **First-time setup** (§6).

Read `qa-config.json` once, keep it for the session. A key needed for the job at hand is missing → ask the user 1 question (with a suggested value) and offer to write it into the config.

## 3. `$T` — the tool folder

- **The computer's Python command (`<PY>`)** — types A/B: try `python3 --version`, `python --version`, `py -3 --version` in that order; take the first one that prints `Python 3.8` or later and use it for every command in the session. Windows: `python3` is often a shortcut that opens the Microsoft Store (prints no version) → use `python` or `py -3`. None works → tell the user how to install it (python.org, tick *Add python.exe to PATH*; or `winget install Python.Python.3.12`), reopen the terminal/Claude, then carry on. Type C: the sandbox's `python3`.
- **Types A, C:** `$T` = `<folder holding this skill's SKILL.md>/scripts` (Claude Code shows it on the "Base directory for this skill" line; the Claude app: the skill folder in the sandbox). Run straight from there, don't copy.
- **Type B:** copy the files in the skill's `scripts/` onto the computer, into `<WS>/.qa-tools/qa-story-review/` (with the session's tool that writes files onto the computer), when that folder doesn't exist yet or its `VERSION` differs from the skill's copy. `$T` = that folder.
- Every command: `cd "$WS"` first (the tools find `qa-config.json` in the current folder and its parents), or `QA_CONFIG=<path> python3 $T/<tool> …` (written for your shell: §3b). Type C without a computer: put `qa-config.json` in the session's temp folder and run with `QA_CONFIG`.
- The tools only use the Python 3.8+ standard library. Never edit files inside the plugin folder.

## 3b. Writing commands for the right shell (Windows · macOS · Linux)

Commands in the skill are written bash-style for brevity. Before running one, adapt it to the session's real shell — Claude Code on Windows: the `Bash` tool is Git Bash (when Git for Windows is installed), the `PowerShell` tool is PowerShell; a computer linked through the app: the shell of the tool that runs commands on it. No WSL needed.

| In the skill | bash · zsh · Git Bash | PowerShell | cmd |
|---|---|---|---|
| `python3 $T/x.py …` | `<PY> "$T/x.py" …` | `<PY> "<real path of $T>/x.py" …` | as PowerShell |
| `$T`, `$WS`, `$R`, `$OUT` | shell variables (set again in each new command) | **replace with the real path**, using `/`, in double quotes | as PowerShell |
| `JIRA_TOKEN=… python3 …` (same for `JIRA_EMAIL`, `XRAY_CLIENT_ID`, `XRAY_CLIENT_SECRET`, `QA_CONFIG`) | `JIRA_TOKEN='…' <PY> …` | `$env:JIRA_TOKEN='…'; <PY> …` | `set "JIRA_TOKEN=…" && <PY> …` |
| `cd "$WS"` then a command | `cd "<WS>" && command` | `cd "<WS>"; command` | `cd /d "<WS>" && command` |
| Long command continued with `\` | keep | write on 1 line | write on 1 line |
| JQL with double quotes inside (`issuetype in ("Bug")`) | keep | drop the inner double quotes when names have no spaces: `issuetype in (Bug, Defect)` | as PowerShell |

- Paths: the tools accept both `/` and `\`; always wrap them in double quotes (Windows folders often contain spaces).
- Creating folders, copying files: use the session's file-writing tool (no need for `mkdir -p`, `cp` — bash only). Long Python snippets: write them to a `.py` file, then `<PY> <file>.py`; no heredoc `<<`.
- Non-ASCII text/emoji: the tools print UTF-8 by themselves (cmd and PowerShell 5 included). A `qa-config.json` saved by Notepad (with a BOM) still loads.

## 4. Secrets

| Secret | How to use it | Never |
|---|---|---|
| Jira token (`JIRA_TOKEN`; Cloud also `JIRA_EMAIL`) | Already in an environment variable → use it. Not yet → ask the user **once**, set it inline in the command for the shell (§3b): `JIRA_TOKEN=... JIRA_EMAIL=... python3 $T/...`. The user has no token yet → work at **Level 0** (§10), don't block | write it to files, the QA workspace, reports, memory; print it on screen |
| Xray Cloud (`XRAY_CLIENT_ID`, `XRAY_CLIENT_SECRET`) — only needed when editing tests on Xray Cloud (SETTLE mode) | As above | as above |
| Website logins (Confluence, wikis, source pages needing login) | The user logs in in the browser themselves, or exports a file/pastes the content | the skill typing passwords |

- Jira Cloud: `JIRA_EMAIL` = the Atlassian account email, `JIRA_TOKEN` = an API token (id.atlassian.com › Security › API tokens).
- Jira Server/DC: `JIRA_TOKEN` = a Personal Access Token (Profile › Personal Access Tokens). Old versions without PATs → `JIRA_AUTH=basic`, `JIRA_EMAIL` = username, `JIRA_TOKEN` = password (only set inline in the command).
- Claude Code: the user can set the environment variable beforehand so later sessions don't ask again (preferably from a password manager/keychain): macOS/Linux `export JIRA_TOKEN=…` in the terminal before starting Claude Code · Windows: Settings › System › About › Advanced system settings › Environment Variables › *User variables* › New (or PowerShell `[Environment]::SetEnvironmentVariable('JIRA_TOKEN','…','User')`), then reopen the terminal/Claude. New Claude app sessions don't remember tokens → ask again.

## 5. QA workspace

`storage.mode` in the config:
- `local` (default): workspace = `<WS>/qa/…` on the computer. Types A/B read/write it directly.
- `project`: workspace = docs in the claude.ai Project attached to the session (the `Projects` tool: `project_read`, `project_write`), with the same `qa/…` paths. `project_write` replaces the whole file → read first, append, then write back.
- Type C without a computer and without a Project → send the files to the user (`SendUserFile`) and say so in the final report.

In SKILL.md, "read/write the workspace `qa/<STORY>/x`" means per the mode above. Working files (`<WS>/runs/<STORY>/review/…`: Figma images, downloaded source files, drafts) live in `<WS>` on the computer; type C: the session's temp folder.

File conventions in the workspace `qa/<STORY>/`:
- `story-review.json`, `story-review.md`: the latest state of the review → may be overwritten.
- `decisions.md`: points the BA/PO settled → only append/edit lines (template `templates/decisions.example.md`; the latest line of the same topic wins).
- `log.md`: a log, 1 line appended per run.

## 6. First-time setup (no `qa-config.json` yet)

1. Ask the user in **1 message**:
   - The Jira URL (e.g. `https://yourcompany.atlassian.net` or `https://jira.yourcompany.com`) and the project key (e.g. `PROJ`).
   - The working folder (default `~/QA/<project key in lowercase>`, Windows `C:\Users\<name>\QA\<project key in lowercase>`; type C without a computer: skip).
   - The QA workspace: on the computer (`local`, default) or a claude.ai Project (`project` — when using the Claude app not linked to a computer).
   - Whether Figma is used; whether there's a display standards file (units, date/number formats…) — the `.md` file path.
   - The Jira token (Cloud: email + API token; Server/DC: PAT) — only used in commands, never saved. None yet → skip it, work at Level 0 (§10); run step 3 once there's a token.
   `jira.deployment`: host `*.atlassian.net` → `cloud`; otherwise → `server`. `xray.deployment` defaults to the same as Jira.
2. Create `<WS>`, copy `templates/qa-config.example.json` → `<WS>/qa-config.json`, fill in the values (write with Python `json`, keep UTF-8).
3. Check and fill in automatically (run inside `<WS>`; needs a token — at Level 0 do it once the user has one):
   - `python3 $T/jira_rest.py check --jira-only` → the connection, the logged-in user's name, the project's issue types. Wrong → fix the URL/token, don't go on.
   - `python3 $T/jira_rest.py project` → the real issue types: Story (`jira.story_issue_types`), Bug (`jira.bug_issue_types`, may be several, e.g. `["Bug", "Defect"]`), with Xray: Test / Test Set / Test Plan / Test Execution (`xray.*_issue_type`).
   - `python3 $T/jira_rest.py link-types` → the Xray link name used to connect Test Sets/Executions with the Story (usually `Tests`) → `jira.link_types.tests`.
4. Report a 5–8 line config summary (no tokens). A config that already exists (created by the other plugin) → only add missing keys, never overwrite existing values. **Empty keys (`""`, `[]`) = not set up yet** → fill them like missing keys.

## 7. Jira

- Every **write** (comments, editing tests) goes through the REST tools in `$T` — works with Jira Cloud + Server/DC, Xray Cloud + Server/DC, keeping wiki markup.
- Jira MCP tools (if the session has them; names vary by server) are only used to **read** quickly.
- Quick connection check: `python3 $T/jira_rest.py check --jira-only` (with Xray: drop `--jira-only`).
- Temporary network errors (proxy, DNS) → the tools retry 3 times; still failing → report the error to the user verbatim, never guess the cause.

## 8. Browser (reading source pages)

- Reading public pages: `WebFetch` first; blocked → the browser built into the app (built-in) if available, otherwise Claude in Chrome. Before the first action read the session's browser guidance skill (if any).
- Read-only: never log in for the user, never fill forms, never download files from source pages. Close the tab when done.

## 9. Language

Write in English: chat messages, reports, Jira comments and test cases. If the user asks for another language (e.g. "write the test cases in German"), follow the user. Quote text from the Story, Figma or source pages exactly as written (labels, units, messages), whatever its language.

## 10. Usage levels — no token is no blocker

A missing Jira token is **not a reason to stop**: the skill does everything it can, sends files for the parts that need Jira writes and says in 1 line what's needed to move up a level.

| Level | Needs | Can do | Jira writes become… |
|---|---|---|---|
| **0** | A paid Claude plan + Python (the Claude app: already in the sandbox) | The full review. The Story comes from content the user pastes (description + AC + key comments), a Word/PDF export from Jira or screenshots; Figma (link or PNG images), sources, attachments the user sends. Reports and the QA workspace are saved as usual | Question/settle comments: send the file for the user to paste (SKILL.md › R6 — Level 0). Tests waiting on BA: send the list of edits for the user to make in Xray |
| **1** | + a Jira token (Cloud also `JIRA_EMAIL`; Xray Cloud also Client ID/Secret when editing tests) | Reads the Story, tags people, posts comments, edits tests waiting on BA, reads test runs by itself | — |

- **Level 0** (no token, no Jira MCP tool): never call `jira_rest.py` or `review_tool.py people` · `post` · `pending-tests` · `update-tests` (except `--dry-run`). These run without a token: `review_tool.py figma-text` · `number` · `validate` · `comment` · `followup` · `resolve` · `story-hash` · `md` · `posted`.
- A Jira MCP tool but no token: read through MCP (SKILL.md › Preparation step 4); still no token when it's time to post → post the Level 0 way.
- At Level 0 the final report adds 1 line: *"Got a Jira token? Give it to the session — posting comments and editing tests in Jira will then be done for you."* The user provides a token midway → run the Jira-writing step with the files already made; don't review again.
