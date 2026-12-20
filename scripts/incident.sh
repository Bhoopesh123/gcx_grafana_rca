#!/usr/bin/env bash
# Create a repeatable checkout regression on a new, unpublished branch.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(git branch --show-current) == main && -z $(git status --porcelain) ]] ||
  { echo "Start on clean main. Commit or stash your work first." >&2; exit 1; }
branch="demo/incident-$(date -u +%Y%m%d-%H%M%S)"
git switch -c "$branch"
python3 - <<'PY'
from pathlib import Path

path = Path("app.py")
source = path.read_text()
original = 'cart.get("discount_cents", 0)'
if source.count(original) != 1:
    raise SystemExit("Checkout implementation changed. No edit made.")
path.write_text(source.replace(original, 'cart["discount_cents"]'))
PY
git -c user.name="Stage Store Demo" -c user.email="demo@example.invalid" commit -m "Reproduce guest checkout incident" -- app.py
echo "Local incident branch: $branch"
echo "Restart the app from this branch. Use this branch as the base for a rehearsal PR."
