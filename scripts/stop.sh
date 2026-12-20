#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
file=.runtime/store.pid
if [[ ${1:-} != --status ]]; then
    mkdir -p .runtime
    exec 9>.runtime/store.lock
    flock 9
fi
pid=$(cat "$file" 2>/dev/null || true)
running() {
    [[ $pid =~ ^[1-9][0-9]*$ && /proc/$pid/cwd -ef . ]] &&
        grep -zxEq '(app|demo)\.py' "/proc/$pid/cmdline" 2>/dev/null
}
if [[ ${1:-} == --status ]]; then
    running || exit 1
    echo "Stage Store already running (PID $pid)"
    exit 0
fi
if running; then
    kill -TERM "$pid"
    for i in {1..100}; do
        running || break
        sleep 0.1
    done
    if running; then echo "Still running (PID $pid)" >&2; exit 1; fi
    echo "Stage Store stopped"
else
    echo "No managed server running"
fi
rm -f "$file"
