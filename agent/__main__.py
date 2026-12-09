"""Commande unique de diagnostic d'un incident ou d'un run GitHub Actions."""
import argparse
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError

from agent import ROOT
from agent.actions import act
from agent.diagnose import diagnose
from agent.github import failed_jobs
from agent.llm import api_key, complete, model_name


def use_utf8_output():
    """Évite UnicodeEncodeError quand la sortie est redirigée sous Windows (cp1252)."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def load_failed_jobs(parser, repo, run_id, token):
    """Lit les jobs en échec d'un run ; une erreur GitHub devient un message lisible."""
    if not token:
        parser.error("GITHUB_TOKEN requis pour --run-id (droit Actions: read)")
    try:
        return failed_jobs(repo, run_id, token)
    except HTTPError as error:
        parser.error(f"GitHub a refusé la requête : HTTP {error.code} {error.reason}")
    except (URLError, TimeoutError, ConnectionError) as error:
        parser.error(f"GitHub est injoignable : {getattr(error, 'reason', error)}")
    except ValueError as error:
        parser.error(str(error))


def main():
    use_utf8_output()
    parser = argparse.ArgumentParser(prog="python -m agent")
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("diagnose")
    source = command.add_mutually_exclusive_group(required=True)
    source.add_argument("--incident-id")
    source.add_argument("--run-id", type=int)
    command.add_argument("--repo", default="Abdou-webb/Agent_Dev_Ops-sandbox")
    command.add_argument("--data", type=Path, default=ROOT / "data" / "processed" / "cicd_v1.0.jsonl")
    command.add_argument("--llm", action="store_true",
                         help="diagnostic Qwen via Groq (GROQ_API_KEY ou saisie masquée)")
    command.add_argument("--action", choices=("report", "comment", "rerun"), default="report")
    command.add_argument("--pr", type=int)
    command.add_argument("--approve", help="nom de l'approbateur")
    command.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.data.exists():
        parser.error(f"dataset introuvable : {args.data}")
    with args.data.open(encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle if line.strip()]
    token = os.environ.get("GITHUB_TOKEN")
    if args.run_id:
        targets = load_failed_jobs(parser, args.repo, args.run_id, token)
    else:
        targets = [r for r in records if r.get("incident_id") == args.incident_id]
        if not targets:
            parser.error("incident inconnu dans le dataset")
    if not targets:
        parser.error("aucun job en échec trouvé")
    if args.llm:
        try:
            api_key()  # demandée une seule fois, avant le premier job
        except ValueError as error:
            parser.error(str(error))
    for record in targets:
        # un incident du dataset ne doit pas retrouver ses copies des autres runs ;
        # un nouveau run, lui, doit profiter de l'historique du même job
        report = diagnose(record, records, llm_client=complete if args.llm else None,
                          exclude_same_job=not args.run_id)
        if args.llm:
            report["llm_model"] = model_name()  # trace du modèle consulté, pour l'audit
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if args.action != "report":
            action = act(args.action, report, args.repo, record.get("head_branch"), token=token,
                         approver=args.approve, approved=bool(args.approve), execute=args.execute,
                         pr_number=args.pr, run_id=record.get("workflow_run_id"))
            print(json.dumps(action, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
