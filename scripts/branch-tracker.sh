#!/bin/sh
# Writes the Branch tracker issue: one issue, labelled branch-tracker, rewritten each time.
# Run by GitHub Actions with GH_TOKEN and the full history fetched.
set -eu
python3 scripts/branches.py status "${1:-}" > tracker.md
gh label create branch-tracker --color 8f6d24 --description "Kept up to date by the Branch tracker workflow" 2>/dev/null || true
number=$(gh issue list --label branch-tracker --state all --limit 1 --json number --jq '.[0].number // empty')
if [ -n "$number" ]; then
  gh issue edit "$number" --body-file tracker.md >/dev/null
  gh issue reopen "$number" >/dev/null 2>&1 || true
else
  url=$(gh issue create --title "Branch tracker" --label branch-tracker --body-file tracker.md)
  gh issue pin "${url##*/}" >/dev/null 2>&1 || true
fi
echo "Branch tracker updated."
