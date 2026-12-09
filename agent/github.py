"""Accès minimal à GitHub Actions et aux commentaires de PR."""
import json
import re
from urllib.request import Request, urlopen

from scripts.collect_github_actions import extract_error_context, incident_id
from scripts.redaction import redact

API = "https://api.github.com"
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def request(repo, path, token, method="GET", payload=None, raw=False):
    if not REPO.fullmatch(repo):
        raise ValueError("nom de dépôt invalide")
    if not token:
        raise ValueError("GITHUB_TOKEN requis")
    body = json.dumps(payload).encode() if payload is not None else None
    req = Request(f"{API}/repos/{repo}/{path.lstrip('/')}", data=body, method=method,
                  headers={"Accept": "application/vnd.github+json", "User-Agent": "Agent_Dev_Ops"})
    req.add_unredirected_header("Authorization", f"Bearer {token}")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urlopen(req, timeout=30) as response:
        content = response.read()
    return content if raw else (json.loads(content) if content else None)


def failed_jobs(repo, run_id, token):
    """Jobs en échec d'un run, préparés comme le collecteur prépare le dataset."""
    data = request(repo, f"actions/runs/{int(run_id)}/jobs?per_page=100", token)
    run = request(repo, f"actions/runs/{int(run_id)}", token)
    records = []
    for job in data["jobs"]:
        if job.get("conclusion") != "failure":
            continue
        log = request(repo, f"actions/jobs/{job['id']}/logs", token, raw=True)
        # même ordre que le collecteur : masquer, puis couper autour des ##[error]
        excerpt, truncated = extract_error_context(redact(log.decode("utf-8", errors="replace")))
        records.append({"incident_id": incident_id(repo, run_id, job["id"]),
                        "repository": repo, "job_id": job["id"],
                        "job_name": job["name"], "conclusion": job.get("conclusion"),
                        "failed_step": next(
                            (s["name"] for s in job.get("steps", []) if s.get("conclusion") == "failure"), None),
                        "log_message": excerpt, "log_truncated": truncated,
                        "head_branch": run.get("head_branch"), "workflow_run_id": int(run_id)})
    return records
