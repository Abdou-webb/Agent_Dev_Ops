"""Collecte les jobs GitHub Actions reels dans data/processed/cicd_v1.0.jsonl.

Le token (GITHUB_TOKEN, droit Actions: read) n'est jamais ecrit dans le dataset.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):  # lance comme `python scripts/...` : rendre le projet importable
    sys.path.insert(0, str(ROOT))

from scripts.redaction import redact  # noqa: E402

API = "https://api.github.com"
# timestamp ajoute par GitHub au debut de chaque ligne de log
TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?Z ")
# codes couleur ANSI (ex: ESC[36;1m) inutiles pour le diagnostic
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def request(url, token, retries=3):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "Agent_Dev_Ops-collector"}
    req = Request(url, headers=headers)
    if token:
        # "unredirected" : le token n'est pas renvoye apres la redirection
        # vers le stockage Azure des logs (sinon 401 + fuite du token)
        req.add_unredirected_header("Authorization", f"Bearer {token}")
    for attempt in range(1, retries + 1):
        try:
            with urlopen(req, timeout=30) as response:
                return response.read()
        except HTTPError:
            raise  # 401/404... : reessayer ne sert a rien
        except (URLError, ConnectionError, TimeoutError) as err:
            # coupure reseau passagere -> on attend un peu et on reessaie
            if attempt == retries:
                raise
            print(f"erreur reseau ({err}), essai {attempt}/{retries}")
            time.sleep(2 * attempt)


def api_json(url, token):
    return json.loads(request(url, token).decode("utf-8"))


def extract_error_context(log, before=40, after=10, max_lines=300):
    """Garde les lignes autour des ##[error], sinon la fin du log."""
    log = log.lstrip("\ufeff")  # BOM au debut des logs GitHub
    lines = [ANSI.sub("", TIMESTAMP.sub("", line)) for line in log.splitlines()]
    errors = [i for i, line in enumerate(lines) if "##[error]" in line]
    if not errors:
        # pas d'erreur explicite -> la fin du log est souvent la plus utile
        return "\n".join(lines[-max_lines:]), len(lines) > max_lines

    keep = set()
    for i in errors:
        keep.update(range(max(0, i - before), min(len(lines), i + after + 1)))
    kept = [lines[i] for i in sorted(keep)][-max_lines:]
    return "\n".join(kept), len(kept) < len(lines)


def incident_id(repo, run_id, job_id):
    """Identifiant stable d'un job (partage avec agent/github.py)."""
    return hashlib.sha256(f"github-actions:{repo}:{run_id}:{job_id}".encode()).hexdigest()


def load_existing_ids(path):
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as f:
        return {json.loads(line)["incident_id"] for line in f if line.strip()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, help="owner/repository")
    parser.add_argument("--out", default=str(ROOT / "data" / "processed" / "cicd_v1.0.jsonl"))
    parser.add_argument("--limit", type=int, default=20, help="nombre de runs a lire")
    parser.add_argument("--only-failures", action="store_true", help="ne garder que les jobs en echec")
    parser.add_argument("--origin", choices=["organic", "staged"], default="organic",
                        help="staged = echec provoque volontairement (depot sandbox)")
    args = parser.parse_args()

    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN est requis (token fine-grained avec Actions: read).")

    base = f"{API}/repos/{args.repo}"
    output = Path(args.out)
    output.parent.mkdir(parents=True, exist_ok=True)
    existing = load_existing_ids(output)

    runs_url = f"{base}/actions/runs?per_page={args.limit}"
    if args.only_failures:
        runs_url += "&status=failure"
    runs = api_json(runs_url, token)["workflow_runs"]

    inserted, skipped = 0, 0
    with output.open("a", encoding="utf-8", newline="\n") as sink:
        for run in runs:
            jobs = api_json(f"{base}/actions/runs/{run['id']}/jobs?per_page=100", token)["jobs"]
            for job in jobs:
                if args.only_failures and job["conclusion"] != "failure":
                    continue
                # id stable -> on peut relancer le script sans doublons
                job_incident = incident_id(args.repo, run["id"], job["id"])
                if job_incident in existing:
                    continue
                try:
                    raw_log = request(f"{base}/actions/jobs/{job['id']}/logs", token)
                except HTTPError as err:
                    # logs expires (90 jours) ou supprimes
                    print(f"log indisponible pour job {job['id']}: {err.code}")
                    skipped += 1
                    continue
                except URLError as err:
                    # reseau toujours KO apres les essais -> on passe, relancer le script plus tard
                    print(f"reseau KO pour job {job['id']}: {err.reason}")
                    skipped += 1
                    continue

                # on masque AVANT de couper et d'ecrire
                log_text = redact(raw_log.decode("utf-8", errors="replace"))
                excerpt, truncated = extract_error_context(log_text)
                failed_step = next(
                    (s["name"] for s in job.get("steps", []) if s.get("conclusion") == "failure"), None
                )
                record = {
                    "incident_id": job_incident,
                    "provider": "github_actions",
                    "origin": args.origin,
                    "repository": args.repo,
                    "workflow_run_id": run["id"],
                    "workflow_name": run["name"],
                    "event": run.get("event"),
                    "head_branch": run.get("head_branch"),
                    "head_sha": run["head_sha"],
                    "run_url": run["html_url"],
                    "run_created_at": run.get("created_at"),
                    "job_id": job["id"],
                    "job_name": job["name"],
                    "status": job["status"],
                    "conclusion": job["conclusion"],
                    "failed_step": failed_step,
                    "log_message": excerpt,
                    "log_truncated": truncated,
                    "failure_category": None,
                    "root_cause": None,
                    "proposed_remediation": None,
                    "label_status": "unlabeled",
                    "collected_at_utc": datetime.now(timezone.utc).isoformat(),
                }
                sink.write(json.dumps(record, ensure_ascii=False) + "\n")
                existing.add(job_incident)
                inserted += 1

    print(json.dumps({"inserted": inserted, "skipped": skipped, "output": str(output)}))


if __name__ == "__main__":
    main()
