# qa-kit Lite 1.3.1 (English edition, the qa-story-xray package) — 2 standalone QA plugins

The free trial of qa-kit · published by **StoryPass** · https://storypass-qa.com/en/ · support: team@storypass-qa.com

| Plugin | What it does |
|---|---|
| `qa-story-review` | Reviews a Jira Story before tests are written: Story ↔ Figma ↔ data source, comments numbered questions for the BA/dev, settles them when the BA answers |
| `qa-xray-tests` | Designs test cases (CSV), imports them into Xray (Test Sets/Plans, folders, steps), creates Test Executions, adds tests when the Story changes |

Each plugin runs on its own; with both installed they connect by themselves. Jira/Xray Cloud and Server/DC. For Claude Code or the Claude app, on Windows (no WSL needed), macOS, Linux. No Jira token yet still works (Level 0 — `GUIDE.md` section 1).

## What's in the package

| File / folder | For |
|---|---|
| `GUIDE.md` | **Read first.** Install, setup, how to use each skill |
| `qa-story-review/`, `qa-xray-tests/` | The plugin folders (skills + tools) |
| `.claude-plugin/marketplace.json` | Lets **Claude Code** install this repo as a marketplace |
| `LICENSE` | Free to use; please don't re-publish copies |

## Quick install

**Claude Code** (straight from this GitHub repo):
```
claude plugin marketplace add storypass-qa/qa-kit-lite
claude plugin install qa-story-review@qa-story-xray-marketplace
claude plugin install qa-xray-tests@qa-story-xray-marketplace
```
Only need 1 skill → only install that plugin. Update later: `claude plugin marketplace update qa-story-xray-marketplace`.

**The Claude app:** install from the Claude plugin directory, or download the `.plugin` files from https://storypass-qa.com/en/get-started-lite/ and upload them in Customize › Plugins › Add.

Then say: **"review PROJ-100"** (Story review) or **"create tests for PROJ-100"** (write tests). The first time, Claude asks for the Jira URL, project and token (never saved; no token yet still works) and creates the config by itself.

Details, troubleshooting, security: `GUIDE.md`. Upgrading to the qa-kit Full kit: section 10. Support, terms: section 11.

Recommending it to colleagues: send the link https://storypass-qa.com/en/get-started-lite/ or this repo (please don't re-publish copies of the files).
