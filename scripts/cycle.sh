#!/usr/bin/env bash
# One cycle: every active agent, then retired agents that still hold positions, then the report.
set -u
for p in $(python -c "import profiles; print(' '.join(profiles.ACTIVE))"); do
  python agent.py --profile "$p" || echo "::warning::agent $p failed"
done
for p in $(python -c "import profiles; print(' '.join(profiles.RETIRED_ON))"); do
  if [ -f "state/$p.json" ] && python -c "import json,sys; sys.exit(0 if json.load(open('state/$p.json'))['positions'] else 1)"; then
    python agent.py --profile "$p" --settle-only || echo "::warning::settling $p failed"
  fi
done
python report.py > state/REPORT.md
