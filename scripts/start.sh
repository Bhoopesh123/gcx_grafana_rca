#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
mkdir -p .runtime
exec 9>.runtime/store.lock
flock 9
if scripts/stop.sh --status; then exit 0; fi
python=python3
if [[ -x .venv/bin/python ]]; then python=.venv/bin/python; fi
args=(app.py)
if [[ -f .env ]]; then args=(demo.py run); fi
nohup "$python" "${args[@]}" 9>&- </dev/null >>.runtime/store.log 2>&1 &
pid=$!
echo "$pid" >.runtime/store.pid
for i in {1..100}; do
    if ! kill -0 "$pid" 2>/dev/null; then
        rm -f .runtime/store.pid
        echo "Startup failed. See .runtime/store.log" >&2
        exit 1
    fi
    if ss -Hltnp | grep -F "pid=$pid," >/dev/null; then
        echo "Stage Store started (PID $pid)"
        exit 0
    fi
    sleep 0.1
done
echo "Startup timed out. Check .runtime/store.log and run scripts/stop.sh to cancel." >&2
exit 1
