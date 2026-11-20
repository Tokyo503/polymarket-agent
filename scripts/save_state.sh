#!/usr/bin/env bash
# Save state/ (and the public index.html) to the agent-state branch through a separate worktree,
# so the main checkout is never switched. Our copy of state/ is authoritative.
set -u
WT=/tmp/state-wt
if [ ! -d "$WT" ]; then
  if git fetch -q --depth 1 origin agent-state 2>/dev/null; then
    git worktree add -q -f "$WT" FETCH_HEAD && git -C "$WT" checkout -q -B agent-state
  else
    git worktree add -q -f --detach "$WT" && git -C "$WT" checkout -q --orphan agent-state && git -C "$WT" rm -rqf .
  fi
  git -C "$WT" config user.name "agent-bot"
  git -C "$WT" config user.email "agent-bot@users.noreply.github.com"
fi
python site.py > "$WT/index.html" || echo "::warning::index.html failed"
touch "$WT/.nojekyll"
rm -rf "$WT/state" && cp -r state "$WT/state"
rm -f "$WT/state.json" "$WT/dashboard.html"
git -C "$WT" add -A
git -C "$WT" diff --cached --quiet && exit 0
git -C "$WT" commit -qm "cycle $(date -u +%Y-%m-%dT%H:%MZ)"
for i in 1 2 3 4; do
  git -C "$WT" push -q origin agent-state && exit 0
  echo "push failed (try $i): rebasing our snapshot onto the remote branch"
  git -C "$WT" fetch -q --depth 1 origin agent-state && git -C "$WT" reset -q --soft FETCH_HEAD \
    && git -C "$WT" commit -qm "cycle $(date -u +%Y-%m-%dT%H:%MZ)"
  sleep $((i * 10))
done
exit 1
