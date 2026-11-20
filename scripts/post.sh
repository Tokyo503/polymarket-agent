#!/usr/bin/env bash
# Instant alerts (new or settled trades) and the once-a-day report, as comments on the report issue.
# Needs GH_TOKEN, REPO, OWNER. FORCE_REPORT=1 posts the report now.
set -u
title="Agent daily report"
num=$(gh api "repos/$REPO/issues?state=open&per_page=100" --jq ".[] | select(.title == \"$title\") | .number" | head -1)
if [ -z "$num" ]; then
  num=$(gh api "repos/$REPO/issues" -f title="$title" \
    -f body="Daily comparison of the paper-trading agents, plus instant trade alerts." --jq .number)
fi
comment() { { cat "$1"; echo; echo "@$OWNER"; } > /tmp/comment.md; gh api "repos/$REPO/issues/$num/comments" -F body=@/tmp/comment.md --jq .html_url; }

python alerts.py > /tmp/alerts.md
[ -s /tmp/alerts.md ] && comment /tmp/alerts.md

if [ "${FORCE_REPORT:-0}" != "1" ]; then
  [ "$(date -u +%H)" -ge 18 ] || exit 0
  last=$(gh api "repos/$REPO/issues/$num/comments?per_page=100" --jq '[.[] | select(.body | startswith("## تقرير"))] | .[-1].created_at // empty')
  if [ -n "$last" ] && [ $(( $(date -u +%s) - $(date -u -d "$last" +%s) )) -lt 72000 ]; then exit 0; fi
fi
comment state/REPORT.md
