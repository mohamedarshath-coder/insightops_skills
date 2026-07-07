Drive the full dbt SDLC end-to-end for Jira ticket: $ARGUMENTS

This is the orchestrator skill. It drives the full Software Development Lifecycle — from ticket intake to merged PR and Confluence runbook — maintaining a live 16-step checklist. No phase may be skipped. Human approval is required at every gate before proceeding.

---

## How to use

Trigger with a Jira ticket ID:
```
/jira-tickets SCRUM-26
```

---

## Live Checklist

At the start, display this checklist. After each step completes, reprint the full checklist with that step marked `[x]`. This gives the engineer a live view of where we are.

```
DBT SDLC — $ARGUMENTS
══════════════════════════════════════

PHASE 1 — DISCOVER
  [ ] 1.  Fetch Jira ticket details
  [ ] 2.  Explore repo for related models
  [ ] 3.  Detect and resolve ambiguities
  [ ] 4.  ⛔ GATE: Plan approved by engineer
  [ ] 5.  Create feature branch

PHASE 2 — BUILD
  [ ] 6.  Author model triplet (.sql + .yml + .md)
  [ ] 7.  ⛔ GATE: Code reviewed and approved
  [ ] 8.  Run dbt deps + dbt run + dbt test (capture output)
  [ ] 9.  ⛔ GATE: PR body reviewed and approved
  [ ] 10. Push branch and open PR

PHASE 3 — DELIVER
  [ ] 11. Monitor CI — all checks green
  [ ] 12. Rebase on main + confirm merge ready
  [ ] 13. ⛔ GATE: Confluence draft approved
  [ ] 14. Publish Confluence runbook page
  [ ] 15. Post final Jira comment (merge SHA + PR URL + Confluence link)
  [ ] 16. Transition Jira ticket to Done
```

---

## Phase 1 — Discover

### Step 1 — Fetch and Validate Jira Ticket

```
# Preferred — Atlassian MCP
mcp__claude_ai_Atlassian__getJiraIssue(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  issueIdOrKey="$ARGUMENTS",
  responseContentFormat="markdown"
)

# Fallback — Python script
python workflow/jira_workflow.py get-ticket $ARGUMENTS
```

Extract and display: summary, full description, acceptance criteria, labels/components, priority, assignee, current status, linked tickets.

**Validate ticket state before proceeding:**

| Status | Action |
|---|---|
| `To Do` or `In Progress` | Continue normally |
| `In Review` | Warn engineer — a PR may already be open. Wait for confirmation |
| `Done` | **Stop** — ask engineer to confirm intent to reopen |
| `Blocked` | **Stop** — ask engineer to resolve blocker first |
| Assigned to someone else | Warn and wait for engineer to confirm takeover |

Mark `[x] 1. Fetch Jira ticket details` and reprint the checklist.

---

### Step 2 — Explore Repo

Search for anything in the codebase relevant to this ticket:
- Existing DBT models to modify or extend
- Python scripts in the affected area
- Tests that may need updating
- CI/CD workflows affected

Use Glob and Grep. Read upstream models fully before writing any SQL.

### Step 2b — Fetch Google Drive Design Docs (if linked)

After reading the Jira ticket, scan the description and any comments for Google Drive links (patterns: `docs.google.com/` or `drive.google.com/`).

If any links are found, extract the file ID and fetch via Google Drive MCP:

```
# Preferred — Google Drive MCP
mcp__claude_ai_Google_Drive__read_file_content(file_id="<extracted_file_id>")

# If file ID is unclear, search by name first:
mcp__claude_ai_Google_Drive__search_files(query="<doc title from ticket>")

# Fallback — if MCP not authenticated, ask engineer to paste the doc content manually
```

Treat the fetched document as the authoritative specification. If the Google Doc contradicts the Jira description, **stop and ask the engineer** which takes precedence before proceeding to Gate 1.

If no Google Drive links are found in the ticket: skip this step silently.

Mark `[x] 2. Explore repo for related models` and reprint the checklist.

---

### Step 3 — Detect and Resolve Ambiguities

Evaluate every field of the Jira ticket. If ANY of the following are unclear, **stop and ask**:
- Source table names or column names not specified
- Business logic with more than one valid interpretation
- New model vs modifying an existing one
- Performance/materialization requirements
- Acceptance criteria that conflict with existing models

Do not proceed until all ambiguities are resolved.

Mark `[x] 3. Detect and resolve ambiguities` and reprint the checklist.

---

### ⛔ GATE 1 — Plan Approval

Present a concise plan:
- Files to be created or modified (exact paths)
- SQL / business logic summary
- Upstream model references
- Tests to be added

**Wait for explicit engineer approval before writing any code.**

On approval: Mark `[x] 4. GATE: Plan approved` and reprint the checklist.

---

### Step 5 — Create Feature Branch

```bash
git checkout -b $ARGUMENTS/<short-kebab-case-description>
```

Mark `[x] 5. Create feature branch` and reprint the checklist.

---

## Phase 2 — Build

### Step 6 — Author Model Triplet

Invoke the `dbt-new-model` skill to create all 3 files:
- `dbt/models/<layer>/<model_name>.sql`
- `dbt/models/<layer>/<layer>.yml` (add or update model entry)
- `dbt/models/<layer>/<model_name>.md` (with Development History table)

**Mandatory conventions — enforce on every model:**
- Every model `config()` block must include `query_tag='$ARGUMENTS'` (e.g. `{{ config(materialized='table', query_tag='SCRUM-32') }}`)
- Any column that may contain PII must be tagged in `.yml` with `meta: {pii: true}` (e.g. email, name, phone, address, user_id linked to personal data)
- Use `dbt_updated_at` (not `data_as_of`) as the freshness column: `current_timestamp() as dbt_updated_at`

Show the complete content of all 3 files to the engineer.

Mark `[x] 6. Author model triplet` and reprint the checklist.

---

### ⛔ GATE 2 — Code Review

Display every file created or modified with full content.

Also confirm the contributor name for the Development History table:
```bash
git config user.name
```
Ask: *"The Development History table will credit `<name>` — is this correct, or should I use a different name?"*

Ask: *"Please review the SQL logic, YAML tests, and .md documentation, and confirm the contributor name. Confirm to proceed or tell me what to change."*

**Wait for explicit approval on the code AND the contributor name before committing.**

On approval: Mark `[x] 7. GATE: Code reviewed and approved` and reprint the checklist.

---

### Step 8 — Local Validation

Invoke the `dbt-local-validation` skill:

```bash
cd dbt && dbt deps --profiles-dir ~/.dbt
mkdir -p ../tmp/dbt-output/$ARGUMENTS
cd dbt && dbt run --select <model_name> --profiles-dir ~/.dbt \
  2>&1 | tee ../tmp/dbt-output/$ARGUMENTS/dbt_run.txt
cd dbt && dbt test --select <model_name> --profiles-dir ~/.dbt \
  2>&1 | tee ../tmp/dbt-output/$ARGUMENTS/dbt_test.txt
```

If any test fails:
1. Show the failing test and compiled SQL
2. Propose a specific fix with reasoning
3. **Require engineer approval before re-running** (this is a sub-gate)

Mark `[x] 8. Run dbt deps + run + test` and reprint the checklist.

---

### ⛔ GATE 3 — PR Body Approval

Build the full PR body (using the `pr-create` skill logic):
- Jira ticket link + summary
- What changed (bullet list of files)
- `<details>` block with full `dbt run` output from `tmp/dbt-output/$ARGUMENTS/dbt_run.txt`
- `<details>` block with full `dbt test` output from `tmp/dbt-output/$ARGUMENTS/dbt_test.txt`
- Submitter checklist with auto-ticked items

Display the **complete PR body** exactly as it will appear on GitHub.

*"Here is the full PR body. Confirm to push the branch and open the PR, or tell me what to change."*

**Wait for explicit approval before any git push.**

On approval: Mark `[x] 9. GATE: PR body reviewed and approved` and reprint the checklist.

---

### Step 10 — Push Branch and Open PR

```bash
git add <specific files>
git commit -m "$ARGUMENTS: <imperative description>"
git push -u origin <branch-name>
python workflow/git_workflow.py create-pr \
  --branch <branch-name> \
  --jira-id $ARGUMENTS \
  --body-file tmp/dbt-output/$ARGUMENTS/pr_body.md
```

Before running `create-pr`, save the Gate 3 approved PR body to file:
```bash
# Save approved PR body (do this right after Gate 3 approval, before the git commands)
mkdir -p tmp/dbt-output/$ARGUMENTS
# Write the approved body content to tmp/dbt-output/$ARGUMENTS/pr_body.md using the Write tool
```

Report the PR URL immediately.

Mark `[x] 10. Push branch and open PR` and reprint the checklist.

---

## Phase 3 — Deliver

### Step 11 — Monitor CI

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

Handle each failure type:

| Failing check | Action |
|---|---|
| `PR-Body-Check` | Auto-refresh PR body with `gh pr edit <N> --body "$(cat ...)"` and re-watch |
| `dbt build` | Loop back to Step 8 (requires GATE 2 re-approval) |
| Lint | Fix and push a new commit |
| Any other | Surface error, propose fix, wait for engineer decision |

Once all checks are green: Mark `[x] 11. Monitor CI — all checks green` and reprint the checklist.

---

### Step 12 — Rebase and Confirm Merge Ready

```bash
git fetch origin main
git rebase origin/main
git push --force-with-lease origin <branch-name>
```

Confirm: all CI checks green, PR approved by a required reviewer, no merge conflicts.

**Merge is human-only.** Do not execute the merge automatically. Tell the engineer:

> "✅ The PR is rebased, all CI checks are green, and required reviewers have approved.
> **Please merge the PR via the GitHub UI** (or confirm here and I will run the merge command on your behalf)."

Wait for the engineer to merge manually or give explicit confirmation before proceeding.

After merge, capture the SHA:
```bash
git log --oneline -1 origin/main
```

Mark `[x] 12. Rebase on main + confirm merge ready` and reprint the checklist.

---

### ⛔ GATE 4 — Confluence + Jira Close-out Approval

Display **two items** for engineer review before posting anything:

**A. Confluence page draft** — complete page content (title, all sections) as it will be published:
- Ticket summary and description
- Models created/modified with file paths
- Tests added
- PR link
- dbt run/test results summary
- Merge SHA

**B. Jira close-out preview** — exact comment and transition that will be posted:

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

*"Here is the Confluence draft and the Jira close-out. Confirm to publish both, or tell me what to change."*

**Wait for explicit approval before any HTTP call to Confluence or Jira.**

On approval: Mark `[x] 13. GATE: Confluence draft approved` and reprint the checklist.

---

### Step 14 — Publish Confluence Page

```
# Preferred — Atlassian MCP
mcp__claude_ai_Atlassian__createConfluencePage(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  spaceId="458756",
  title="$ARGUMENTS: <summary>",
  body="<runbook markdown content>",
  contentFormat="html"
)

# Fallback — Python script
python workflow/confluence_workflow.py upsert-page \
  --space OOP --title "$ARGUMENTS: <summary>" --jira-id $ARGUMENTS \
  --pr-number <N> --summary "<summary>" --description "<description>" --changes "<changes>"
```

Capture the Confluence page URL from the response.

Mark `[x] 14. Publish Confluence runbook page` and reprint the checklist.

---

### Step 15 — Post Final Jira Comment

```
# Preferred — Atlassian MCP
mcp__claude_ai_Atlassian__addCommentToJiraIssue(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  issueIdOrKey="$ARGUMENTS",
  body="✅ Delivered. Merge SHA: <sha> | PR: <pr_url> | Confluence: <confluence_url>"
)

# Fallback — Python script
python workflow/jira_workflow.py comment $ARGUMENTS \
  "✅ Delivered. Merge SHA: <sha> | PR: <pr_url> | Confluence: <confluence_url>"
```

Mark `[x] 15. Post final Jira comment` and reprint the checklist.

---

### Step 16 — Transition Jira to Done

```
# Preferred — Atlassian MCP (get transition ID first, then transition)
mcp__claude_ai_Atlassian__getTransitionsForJiraIssue(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  issueIdOrKey="$ARGUMENTS"
)
mcp__claude_ai_Atlassian__transitionJiraIssue(
  cloudId="0a282cc9-b92e-4df9-97e8-24c07fcc7cec",
  issueIdOrKey="$ARGUMENTS",
  transitionId="<id from getTransitions where name=Done>"
)

# Fallback — Python script
python workflow/jira_workflow.py transition $ARGUMENTS Done
```

Mark `[x] 16. Transition Jira ticket to Done` and reprint the checklist.

---

## Final Report

Print the completed checklist (all 16 steps checked), then report:

```
✅ $ARGUMENTS — Delivered

  Branch   : <branch-name>
  PR       : <pr_url>
  Merge SHA: <sha>
  Confluence: <confluence_url>
  Jira     : Done
```
