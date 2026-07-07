Run the full AI-SDLC workflow for Jira ticket: $ARGUMENTS

Follow the steps below **in order**. Do not skip steps. Do not proceed past a HUMAN GATE without explicit user approval.

---

## Step 1 — Read and Validate the Jira Ticket

Use the **Atlassian MCP** to fetch the ticket (preferred). Fall back to the Python script if MCP is not authenticated:

```
# Preferred — Atlassian MCP (native tool call, no CLI)
mcp__claude_ai_Atlassian__getJiraIssue(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  issueIdOrKey="$ARGUMENTS",
  responseContentFormat="markdown"
)

# Fallback — Python script
python workflow/jira_workflow.py get-ticket $ARGUMENTS
```

Extract and display:
- Summary (title)
- Full description
- Acceptance criteria
- Labels / components (determines which layer: dbt / databricks / python / sql)
- Priority, assignee, and any linked tickets
- **Current status**

**Validate the ticket state before proceeding:**

| Current status | Action |
|---|---|
| `To Do` or `In Progress` | Continue — ticket is ready to work |
| `In Review` | Warn: *"This ticket already has a PR open. Check if work is in progress before continuing."* Wait for engineer confirmation |
| `Done` | **Stop.** Tell the engineer: *"This ticket is already marked Done. Please confirm you want to reopen it before proceeding."* |
| `Blocked` | **Stop.** Tell the engineer: *"This ticket is marked Blocked. Resolve the blocker before starting implementation."* |
| Assigned to someone else | Warn: *"This ticket is assigned to <assignee>, not you. Confirm you are taking over this work."* Wait for confirmation |

---

## Step 2 — Explore the Repo

Search the codebase for anything relevant to this ticket:
- Existing DBT models that may need to change
- Python scripts in the affected area
- Current tests that may need extending
- CI/CD workflows affected

Use Glob and Grep to find related files. Read them before writing any code.

### Step 2b — Fetch Google Drive Design Docs (if linked)

Scan the Jira ticket description and comments for Google Drive links (patterns: `docs.google.com/` or `drive.google.com/`).

If any links are found, extract the file ID and fetch via Google Drive MCP:

```
# Preferred — Google Drive MCP
mcp__claude_ai_Google_Drive__read_file_content(file_id="<extracted_file_id>")

# If file ID is unclear, search by name first:
mcp__claude_ai_Google_Drive__search_files(query="<doc title from ticket>")

# Fallback — if MCP not authenticated, ask engineer to paste the doc content manually
```

Treat the fetched document as the authoritative specification. If it contradicts the Jira description, **stop and flag the conflict** before proceeding.

If no Google Drive links are found: skip this step silently.

---

## Step 3 — Ambiguity Check

Before writing a single line of code, evaluate every field from the ticket:

If ANY of the following are unclear, **STOP and ask the user**:
- Source table names or column names not specified
- Business logic with more than one valid interpretation
- Whether to create a new model vs modify an existing one
- Performance requirements that affect materialization strategy
- Acceptance criteria that conflict with existing models

Do not proceed until all ambiguities are resolved.

---

## ⛔ HUMAN GATE 1 — Plan Approval

Present a concise implementation plan:
- Which files will be created or modified (exact paths)
- What the SQL / Python logic will do
- Which upstream models will be referenced
- What tests will be added

**Wait for the user to explicitly approve the plan before writing any code.**
If they request changes, revise the plan and present it again.

---

## Step 4 — Create Feature Branch

```bash
git checkout -b $ARGUMENTS/<short-kebab-case-description>
```

Branch name format: `SCRUM-26/add-revenue-forecast`

---

## Step 5 — Implement the Changes

Follow layer conventions from CLAUDE.md:
- DBT: staging (`stg_`), intermediate (`int_`), marts (`fct_` / `dim_`)
- **Always create 3 files per DBT model**: `.sql` + `.yml` + `.md` (use `/dbt-new-model` skill)
- Python: type hints, use `python/utils/logger.py`, add test in `python/tests/`
- Databricks: parameterize with `dbutils.widgets`
- Snowflake DDL: `IF NOT EXISTS` guards, matching grant in `snowflake/grants/`

---

## ⛔ HUMAN GATE 2 — Code Review

Show the user every file that was created or modified:
- Full content of each new file
- Diff for each modified file
- A summary of what business logic was implemented and any assumptions made

Also confirm the contributor name for the Development History table in the `.md` file:
```bash
git config user.name
```
Ask: *"The Development History table will credit `<name>` — is this correct, or should I use a different name?"*

**Wait for explicit approval on the code AND the contributor name before committing.**
If they request changes, apply them and show the updated files again.

---

## Step 6 — Run Local Tests

```bash
make dbt-run     # must succeed
make dbt-test    # must pass
make py-test     # must pass
make lint        # must pass
```

Capture the full output of `dbt run` and `dbt test` to `tmp/dbt-output/$ARGUMENTS/`:
```bash
mkdir -p tmp/dbt-output/$ARGUMENTS
cd dbt && dbt run --select <model_name> 2>&1 | tee ../tmp/dbt-output/$ARGUMENTS/dbt_run.txt
cd dbt && dbt test --select <model_name> 2>&1 | tee ../tmp/dbt-output/$ARGUMENTS/dbt_test.txt
```

If any test fails:
1. Show the user the failing test name and compiled SQL
2. Propose a fix with reasoning
3. **Wait for the user to confirm the fix is acceptable before re-running**

---

## Step 7 — Commit

Stage specific files (not `git add .`):
```bash
git add <specific files changed>
git commit -m "$ARGUMENTS: <imperative description of change>"
git push -u origin <branch-name>
```

---

## Step 8 — Create Pull Request

Build the PR body using captured dbt output (from `tmp/dbt-output/$ARGUMENTS/`).

The PR body must include:
- Link to the Jira ticket
- Summary of what was built
- `<details>` block with full `dbt run` output
- `<details>` block with full `dbt test` output
- Submitter checklist

**Show the complete PR body to the user before creating the PR.**

---

## ⛔ HUMAN GATE 3 — PR Approval

Display the **full PR body** exactly as it will appear on GitHub.

**Wait for the user to explicitly approve before pushing the branch and opening the PR.**
If they request edits, update the body and show it again.

Once approved:
```bash
python workflow/git_workflow.py create-pr \
  --branch <branch-name> \
  --jira-id $ARGUMENTS
```

This will:
- Auto-fill PR title `[$ARGUMENTS] <summary>`
- Transition the Jira ticket to "In Review"
- Post the PR URL as a Jira comment

---

## Step 9 — Monitor CI

After the PR is created, watch CI checks:
```bash
# Preferred — gh CLI (if installed)
gh pr checks <PR-number> --watch

# Fallback — PyGitHub polling (if gh not installed)
python -c "
import time, os
from github import Github
g = Github(os.environ['GITHUB_TOKEN'])
repo = g.get_repo(os.environ['GITHUB_REPO'])
branch = '<branch-name>'
for _ in range(24):
    runs = list(repo.get_workflow_runs(branch=branch))[:5]
    ci = next((r for r in runs if r.name == 'CI'), None)
    if ci:
        print(f'CI: {ci.status} / {ci.conclusion}')
        if ci.status == 'completed': break
    time.sleep(25)
"
```

Handle failures:
- If lint fails → fix and push a new commit
- If `dbt` build fails → treat as a test failure (loop back to Step 6, requires HUMAN GATE)
- If all checks pass → report green status to user

---

## Step 10 — Rebase and Confirm Merge Ready

Rebase on main before merging to ensure a clean history:
```bash
git fetch origin main
git rebase origin/main
git push --force-with-lease origin <branch-name>
```

Confirm: all CI checks green, PR approved by a required reviewer, no merge conflicts.

**Merge is human-only.** Do not call `merge-pr` automatically. Instead, tell the engineer:

> "✅ The PR is rebased, all CI checks are green, and required reviewers have approved.
> **Please merge the PR via the GitHub UI** (or confirm here and I will run the merge command on your behalf)."

Wait for the engineer to either merge manually or give explicit confirmation to proceed.

Once merged, capture the SHA:
```bash
git log --oneline -1 origin/main
```

---

## Step 11 — Update Jira and Confluence

Build the Confluence page draft and **show it to the user before publishing**:

---

## ⛔ HUMAN GATE 4 — Confluence + Jira Close-out Approval

Show the engineer **two things** before posting anything:

**A. Confluence page draft** — display the complete page content (title, all sections) exactly as it will be published.

**B. Jira close-out preview** — display the exact comment text and transition that will be posted:

```
Jira comment to be posted on $ARGUMENTS:
─────────────────────────────────────────
✅ Delivered.
   Merge SHA : <sha>
   PR        : <pr_url>
   Confluence: <confluence_url>
─────────────────────────────────────────
Transition  : <current status> → Done
```

Say: *"Here is the Confluence draft and the Jira close-out comment. Confirm to publish both, or tell me what to change."*

**Wait for explicit user approval before any HTTP call to Confluence or Jira.**

Once approved, execute in order:

```
# 1. Publish Confluence page — Atlassian MCP (preferred)
mcp__claude_ai_Atlassian__createConfluencePage(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  spaceKey="OOP",
  title="$ARGUMENTS: <summary>",
  body="<runbook markdown content>"
)
# Fallback:
python workflow/confluence_workflow.py upsert-page \
  --space OOP --title "$ARGUMENTS: <summary>" --jira-id $ARGUMENTS \
  --pr-number <N> --summary "<summary>" --description "<description>" --changes "<changes>"

# 2. Post Jira comment — Atlassian MCP (preferred)
mcp__claude_ai_Atlassian__addCommentToJiraIssue(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  issueIdOrKey="$ARGUMENTS",
  body="✅ Delivered. Merge SHA: <sha> | PR: <pr_url> | Confluence: <confluence_url>"
)
# Fallback:
python workflow/jira_workflow.py comment $ARGUMENTS \
  "✅ Delivered. Merge SHA: <sha> | PR: <pr_url> | Confluence: <confluence_url>"

# 3. Get available transitions first, then transition to Done
mcp__claude_ai_Atlassian__getTransitionsForJiraIssue(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  issueIdOrKey="$ARGUMENTS"
)
mcp__claude_ai_Atlassian__transitionJiraIssue(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  issueIdOrKey="$ARGUMENTS",
  transitionId="<id from getTransitions where name=Done>"
)
# Fallback:
python workflow/jira_workflow.py transition $ARGUMENTS Done
```

---

## Final Report

After all steps, report:
- Branch name
- PR URL and final CI status
- Confluence page URL
- Jira ticket final status
- List of all files created/modified
