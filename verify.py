"""Exercise the running app before or after deploying the PR."""
import argparse
import json
from urllib.request import urlopen
from urllib.error import HTTPError

parser = argparse.ArgumentParser()
parser.add_argument("phase", choices=["before", "after"])
parser.add_argument("--release", required=True)
parser.add_argument("--live", action="store_true")
args = parser.parse_args()
for mode in ("member", "guest"):
    try:
        response = urlopen("http://127.0.0.1:8080/checkout/" + mode, data=b"", timeout=5)
    except HTTPError as exc:
        response = exc
    with response:
        body = json.load(response)
        print(mode, response.status, body)
        broken = mode == "guest" and args.phase == "before"
        if response.status != (500 if broken else 200) or body["release"] != args.release:
            raise SystemExit("Unexpected status or release")
        if not broken and body["total_cents"] != (2000 if mode == "member" else 2500):
            raise SystemExit("Unexpected price")
        if args.live and body["trace_id"] == "offline":
            raise SystemExit("OTLP disabled")
