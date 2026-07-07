#!/usr/bin/env bash
# =============================================================================
# acli_workflow.sh — AI-SDLC workflow using official Atlassian CLI (acli v1.x)
#
# Replaces jira_workflow.py for Jira operations.
# Confluence page creation still uses confluence_workflow.py (acli only supports
# page view in v1.x — create/update not yet available in official CLI).
#
# Usage:
#   ./workflow/acli_workflow.sh get-ticket SCRUM-15
#   ./workflow/acli_workflow.sh transition SCRUM-15 Done
#   ./workflow/acli_workflow.sh comment SCRUM-15 "PR #14 merged"
#   ./workflow/acli_workflow.sh list-tickets
#   ./workflow/acli_workflow.sh list-tickets "In Progress"
#   ./workflow/acli_workflow.sh full-workflow SCRUM-15 14 OOP
#
# Prerequisites:
#   acli installed at C:\acli\acli.exe
#   Run: acli auth login   (one-time OAuth login)
# =============================================================================

set -euo pipefail

ACLI="/c/acli/acli.exe"
PROJECT_KEY="${JIRA_PROJECT_KEY:-SCRUM}"

# =============================================================================
# JIRA COMMANDS
# =============================================================================

# Step 1 — View a Jira ticket
# Usage: get_ticket SCRUM-15
get_ticket() {
    local ticket_id="$1"
    echo "=== ${ticket_id} ==="
    ${ACLI} jira workitem view "${ticket_id}" \
        --fields "key,summary,status,assignee,description"
    echo "================================"
}

# Step 11 — Transition ticket to a new status
# Usage: transition_ticket SCRUM-15 Done
transition_ticket() {
    local ticket_id="$1"
    local status="$2"
    echo "Transitioning ${ticket_id} → ${status} ..."
    ${ACLI} jira workitem transition \
        --key "${ticket_id}" \
        --status "${status}" \
        --yes
    echo "[OK] ${ticket_id} transitioned to '${status}'"
}

# Step 11 — Add a comment to a ticket
# Usage: add_comment SCRUM-15 "PR #14 merged to main."
add_comment() {
    local ticket_id="$1"
    local comment="$2"
    echo "Adding comment to ${ticket_id} ..."
    ${ACLI} jira workitem comment create \
        --key "${ticket_id}" \
        --body "${comment}"
    echo "[OK] Comment added to ${ticket_id}"
}

# List tickets in the project, optionally filtered by status
# Usage: list_tickets
#        list_tickets "In Progress"
list_tickets() {
    local status="${1:-}"
    local jql="project = ${PROJECT_KEY} ORDER BY priority ASC"
    if [ -n "${status}" ]; then
        jql="project = ${PROJECT_KEY} AND status = \"${status}\" ORDER BY priority ASC"
    fi
    echo "=== Tickets (${status:-all}) ==="
    ${ACLI} jira workitem search --jql "${jql}"
}

# =============================================================================
# CONFLUENCE COMMANDS
# Note: Official acli v1.x only supports page view.
#       Page create/update uses the existing confluence_workflow.py.
# =============================================================================

# View a Confluence page
# Usage: view_page "SCRUM-15: RFM Segmentation"
view_page() {
    local title="$1"
    echo "=== Confluence page: ${title} ==="
    ${ACLI} confluence page view --title "${title}"
}

# Create/update Confluence page (delegates to Python script)
# Usage: upsert_page OOP "SCRUM-15: Title" SCRUM-15 14
upsert_page() {
    local space_key="$1"
    local title="$2"
    local jira_id="$3"
    local pr_number="$4"
    echo "Creating/updating Confluence page via Python (acli page create not yet available)..."
    python workflow/confluence_workflow.py upsert-page \
        --space "${space_key}" \
        --title "${title}" \
        --jira-id "${jira_id}" \
        --pr-number "${pr_number}"
}

# =============================================================================
# FULL WORKFLOW — Step 11 (post-merge: transition + comment + Confluence)
# Usage: full_workflow SCRUM-15 14 OOP
#   arg1 = Jira ticket ID
#   arg2 = PR number
#   arg3 = Confluence space key
# =============================================================================
full_workflow() {
    local ticket_id="$1"
    local pr_number="$2"
    local space_key="${3:-${PROJECT_KEY}}"
    local github_repo="${GITHUB_REPO:-your-org/ai-sdlc}"
    local pr_url="https://github.com/${github_repo}/pull/${pr_number}"

    echo ""
    echo "=== AI-SDLC Step 11: Post-merge update ==="
    echo ""

    # 11a — Transition to Done
    transition_ticket "${ticket_id}" "Done"

    # 11b — Add PR link as comment
    add_comment "${ticket_id}" "Implemented in PR #${pr_number}. Merged to main. ${pr_url}"

    # 11c — Get ticket summary for Confluence page title
    local summary
    summary=$(${ACLI} jira workitem view "${ticket_id}" --fields summary --json 2>/dev/null \
        | grep -o '"summary":"[^"]*"' | cut -d'"' -f4 || echo "${ticket_id} Implementation")

    # 11d — Create/update Confluence page
    local page_title="${ticket_id}: ${summary}"
    upsert_page "${space_key}" "${page_title}" "${ticket_id}" "${pr_number}"

    echo ""
    echo "=== Step 11 complete ==="
    echo "  Jira:       ${ticket_id} → Done"
    echo "  Comment:    PR #${pr_number} linked"
    echo "  Confluence: '${page_title}' in space '${space_key}'"
    echo ""
}

# =============================================================================
# CLI ENTRYPOINT
# =============================================================================
usage() {
    echo ""
    echo "Usage: $0 <command> [args]"
    echo ""
    echo "Commands:"
    echo "  get-ticket   <TICKET_ID>                         Fetch and display a Jira ticket"
    echo "  transition   <TICKET_ID> <STATUS>                Move ticket to new status"
    echo "  comment      <TICKET_ID> <COMMENT>               Add comment to ticket"
    echo "  list-tickets [STATUS]                            List tickets (optional status filter)"
    echo "  view-page    <TITLE>                             View a Confluence page"
    echo "  full-workflow <TICKET_ID> <PR_NUMBER> [SPACE]    Run full Step 11 post-merge"
    echo ""
    echo "Examples:"
    echo "  $0 get-ticket SCRUM-15"
    echo "  $0 transition SCRUM-15 Done"
    echo "  $0 comment SCRUM-15 'PR #14 merged'"
    echo "  $0 list-tickets 'In Progress'"
    echo "  $0 full-workflow SCRUM-15 14 OOP"
    echo ""
}

COMMAND="${1:-}"
shift || true

case "${COMMAND}" in
    get-ticket)    get_ticket "$@" ;;
    transition)    transition_ticket "$@" ;;
    comment)       add_comment "$@" ;;
    list-tickets)  list_tickets "$@" ;;
    view-page)     view_page "$@" ;;
    full-workflow) full_workflow "$@" ;;
    *)             usage; exit 1 ;;
esac
