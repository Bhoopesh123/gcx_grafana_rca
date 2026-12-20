# Stage Store · GrafanaCON

A localhost checkout demo with synthetic purchases. The baseline intentionally fails the guest test. The pull request workflow runs all checkout contracts on GitHub Actions.

## Run

Use Python 3.12. Run `python3 app.py` and open http://127.0.0.1:8080 for a standalone preview. In another terminal run `python3 verify.py before --release local`.

For Grafana Cloud, create a virtual environment with `python3 -m venv .venv` and run `.venv/bin/python -m pip install -r requirements.txt`. In the app terminal only, export OTEL_EXPORTER_OTLP_ENDPOINT and OTEL_EXPORTER_OTLP_HEADERS using your stack's OpenTelemetry connection instructions. Use the base endpoint ending in /otlp and HTTP/protobuf. Keep ingestion credentials outside the repo.

From a clean main checkout start the instrumented server.

```sh
export RELEASE=$(git rev-parse --short HEAD)
.venv/bin/python app.py
```

## Investigate

Import grafana/checkout.json in Grafana and select Prometheus, Loki and Tempo. Use a separate read-only GCX context in the Codex terminal. Check `gcx datasources list`. If the context lacks defaults, export MIMIR_UID, LOKI_UID and TEMPO_UID. Click both checkouts, copy the guest trace ID and run `bash investigate.sh TRACE_ID`. Paste the same ID into the dashboard variable. If the trace panel is empty, look up that ID in Tempo Explore. Allow for ingestion delay. Check actual label names and counter suffix if data is missing. The CLI returns raw query results. Inspect them for missing evidence and redact before sharing.

Run `python3 -m unittest -v` before and after edits. Review the PR and wait for passing checks before merging.

## Deploy and verify

Stop the old server after merge. In the app checkout run `git pull --ff-only origin main` and repeat both startup commands to refresh RELEASE. In another terminal in that same checkout run

```sh
python3 verify.py after --release "$(git rev-parse --short HEAD)" --live
```

Confirm the SHA matches the merged commit. Verify both new trace IDs, HTTP 200 logs and counter series in Grafana. The live flag checks local tracing only. Stop the server with Ctrl-C.
