"""Console locale de diagnostic. L'interface ne déclenche aucune écriture GitHub."""
import json
import os
import re
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from agent import ROOT
from agent.actions import AUDIT, act
from agent.diagnose import diagnose
from agent.logclean import clean_log
from scripts.redaction import redact

WEB = ROOT / "web"
DATA = ROOT / "data" / "processed" / "cicd_v1.0.jsonl"
RECORDS = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]
FAILURES = {r["incident_id"]: r for r in RECORDS if r["conclusion"] == "failure"}
LOCK = threading.Lock()
FILES = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
         "/style.css": ("style.css", "text/css"), "/logo.svg": ("logo.svg", "image/svg+xml")}


def overview():
    keys = ("incident_id", "job_name", "workflow_run_id", "failure_category",
            "run_created_at", "failed_step", "head_branch", "origin", "repository")
    return {"jobs": len(RECORDS), "incidents": [
        {key: r.get(key) for key in keys} for r in FAILURES.values()],
        "metrics": json.loads((ROOT / "eval/results.json").read_text(encoding="utf-8"))["staged"]}


def report(record):
    result = diagnose(record, RECORDS)
    result["lines"] = clean_log(redact(record["log_message"]))
    if record.get("incident_id"):
        result["reference"] = {k: record.get(k) for k in ("root_cause", "proposed_remediation")}
    return result


def audit():
    with LOCK:
        if not AUDIT.exists():
            return []
        return [json.loads(line) for line in AUDIT.read_text(encoding="utf-8").splitlines()
                if line.strip()][::-1][:200]


def simulate(record, data):
    name = data.get("approver")
    action = data.get("action")
    pr = data.get("pr")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 80:
        raise ValueError
    if action not in ("comment", "rerun") or (action == "comment" and
            (type(pr) is not int or not 0 < pr <= 999999999)):
        raise ValueError
    diagnosis = diagnose(record, RECORDS)
    with LOCK:
        return act(action, diagnosis, record["repository"], record["head_branch"],
                   approver=redact(name.strip()), approved=True, execute=False,
                   pr_number=pr, run_id=record["workflow_run_id"])


class Console(BaseHTTPRequestHandler):
    def reply(self, data, status=200, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(data)

    def handle_request(self, post):
        port = self.server.server_port
        host = self.headers.get("Host")
        if host not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return self.reply({"error": "Hôte refusé."}, 403)
        path = urlsplit(self.path).path
        if not post:
            if path in FILES:
                name, mime = FILES[path]
                return self.reply((WEB / name).read_bytes(), mime=mime)
            if path == "/api/overview":
                return self.reply(overview())
            if path == "/api/audit":
                return self.reply(audit())
            if path.startswith("/api/incidents/"):
                record = FAILURES.get(path.split("/")[-1])
                if record:
                    return self.reply(report(record))
        else:
            if (self.headers.get("Origin") != f"http://{host}" or
                    self.headers.get_content_type() != "application/json"):
                return self.reply({"error": "Origine ou format refusé."}, 403)
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 512000:
                return self.reply({"error": "Limite de 500 Ko par requête."}, 413)
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
            if path == "/api/analyze":
                log = data.get("log")
                if not isinstance(log, str) or not log.strip() or len(log) > 100000:
                    return self.reply({"error": "Saisis entre 1 et 100 000 caractères."}, 400)
                return self.reply(report({"log_message": log}))
            if path == "/api/simulate":
                record = FAILURES.get(str(data.get("id")))
                if record:
                    return self.reply(simulate(record, data))
        self.reply({"error": "Ressource introuvable."}, 404)

    def dispatch(self):
        try:
            self.handle_request(self.command == "POST")
        except (ValueError, RecursionError):
            self.reply({"error": "Vérifie les données saisies."}, 400)
        except OSError:
            self.reply({"error": "Lecture ou écriture locale impossible."}, 500)

    do_GET = do_POST = dispatch


if __name__ == "__main__":
    import sys
    import subprocess

    with ThreadingHTTPServer(("127.0.0.1", 8765), Console) as server:
        url = "http://127.0.0.1:8765"
        print(f"Agent DevOps • {url}", flush=True)
        if "--open" in sys.argv:
            folders = ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")
            chrome = next((p for key in folders if (p := Path(os.getenv(key, "")) /
                           "Google/Chrome/Application/chrome.exe").is_file()), None)
            if chrome:
                subprocess.Popen([str(chrome), url])
            else:
                webbrowser.open(url)
        server.serve_forever()
