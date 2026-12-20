"""Run from the repository root with local configuration in .env."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

if not Path(__file__).with_name(".env").is_file():
    sys.exit("Copy .env.example to .env and fill in your settings.")
cfg = {}
for line in Path(__file__).with_name(".env").read_text().splitlines():
    match = re.fullmatch(r"(?:export )?([A-Z_]+)=(.*)", line.strip())
    if match:
        key, value = match.groups()
        value = value.strip()
        cfg[key] = value[1:-1] if value[:1] in ("'", '"') and value.endswith(value[0]) else value

def require(condition, message):
    if not condition:
        sys.exit(message)

def grafana():
    base = cfg["GRAFANA_URL"].rstrip("/")
    require(re.fullmatch(r"https://[\w.-]+\.grafana\.net", base), "Check Grafana stack URL")
    def get(path):
        request = Request(base + path, headers={"Authorization": "Bearer " + cfg["GRAFANA_SERVICE_ACCOUNT_TOKEN"]})
        with urlopen(request, timeout=8) as response:
            return json.load(response)
    org = get("/api/org")["id"]
    sources = get("/api/datasources")
    for kind, key in [('prometheus','MIMIR_UID'),('loki','LOKI_UID'),('tempo','TEMPO_UID')]:
        choices = [s['uid'] for s in sources if s['type'] == kind]
        primary = [s["uid"] for s in sources if s["type"] == kind and s["name"].endswith({"prometheus":"-prom","loki":"-logs","tempo":"-traces"}[kind])]
        if not cfg.get(key) and len(primary) == 1:
            cfg[key] = primary[0]
        if not cfg.get(key) and len(choices) == 1:
            cfg[key] = choices[0]
        require(cfg.get(key) in choices, 'Set ' + key + ' in .env')
    return {"server":base,"org-id":org,"token":cfg["GRAFANA_SERVICE_ACCOUNT_TOKEN"]}

action = sys.argv[1] if len(sys.argv)>1 else "check"
if action == "run":
    require(re.fullmatch(r"https://[\w.-]+\.grafana\.net/otlp/?",cfg["OTEL_EXPORTER_OTLP_ENDPOINT"]), "Check OTLP URL")
    for key in ("ENDPOINT","HEADERS","PROTOCOL"):
        name = "OTEL_EXPORTER_OTLP_" + key
        if cfg.get(name):
            os.environ[name] = cfg[name]
    sha = subprocess.run(["git","rev-parse","--short","HEAD"],capture_output=True,text=True)
    os.environ["RELEASE"] = sha.stdout.strip() or "local"
    os.execv(sys.executable,[sys.executable,"app.py"])
require(action in ("check","investigate"),"Use check, run or investigate TRACE_ID")
if action == "check":
    repo = cfg["GITHUB_REPO_URL"].rstrip("/")
    require(re.fullmatch(r"https://github.com/[\w.-]+/[\w.-]+",repo),"Check GitHub repository URL")
    result = subprocess.run(["gh","repo","view",repo.removesuffix(".git"),"--json","name"],capture_output=True)
    print("GitHub repository:", "accessible" if not result.returncode else "unverified (check network and gh auth)")
try:
    context = grafana()
except HTTPError as error:
    sys.exit(f"Grafana HTTP {error.code}")
except (URLError, TimeoutError, OSError, ValueError) as error:
    sys.exit("Grafana connection failed: " + type(getattr(error,"reason",error)).__name__)
print("Grafana API and all three datasource UIDs verified")
if action == "investigate":
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"config.yaml"
        path.write_text(json.dumps({"current-context":"stage","contexts":{"stage":{"grafana":context}}}))
        env = dict(os.environ, GCX_CONFIG=str(path))
        env.update({k:cfg[k] for k in ("MIMIR_UID","LOKI_UID","TEMPO_UID")})
        result = subprocess.run(["bash",str(Path(__file__).with_name("investigate.sh")),*sys.argv[2:]],env=env,stderr=subprocess.PIPE)
        require(result.returncode == 0,"GCX query failed. Diagnostics suppressed to protect private configuration.")
