#!/usr/bin/env bash
set -euo pipefail
[[ ${1:-} =~ ^[0-9a-f]{32}$ ]] || { echo 'Usage: bash investigate.sh TRACE_ID' >&2; exit 2; }
query() {
  local group=$1 action=$2 uid=$3 expr=$4
  local flags=()
  if [[ -n $uid ]]; then flags=(-d "$uid"); fi
  echo "=== $group ==="
  gcx "$group" "$action" "$expr" "${flags[@]}" --since 10m -o json
}
query metrics query "${MIMIR_UID:-}" 'sum by (release,mode,status) (demo_checkouts_total)'
query logs query "${LOKI_UID:-}" '{service_name="stage-checkout"} |= "checkout"'
query traces get "${TEMPO_UID:-}" "$1"
