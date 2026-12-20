#!/usr/bin/env bash
# Keep the rehearsal commits available for review.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(git branch --show-current) == demo/incident-* && -z $(git status --porcelain) ]] ||
  { echo "Expected a clean demo/incident-* branch. Nothing changed." >&2; exit 1; }
git switch main
echo "Restart the app from main to serve the healthy version."
