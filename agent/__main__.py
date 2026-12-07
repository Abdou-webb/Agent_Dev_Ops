"""Commande unique de diagnostic d'un incident ou d'un run GitHub Actions."""
import argparse
import json
import os
from pathlib import Path

from agent.actions import act
from agent.diagnose import diagnose
from agent.github import failed_jobs
from agent.llm import complete


def main():
    parser = argparse.ArgumentParser(prog="python -m agent")
    sub = parser.add_subparsers(dest="command", required=True)
    command = sub.add_parser("diagnose")
    source = command.add_mutually_exclusive_group(required=True)
    source.add_argument("--incident-id")
    source.add_argument("--run-id", type=int)
    command.add_argument("--repo", default="Abdou-webb/Agent_Dev_Ops-sandbox")
    command.add_argument("--data", default="data/processed/cicd_v1.0.jsonl")
    command.add_argument("--llm", action="store_true")
    command.add_argument("--action", choices=("report", "comment", "rerun"), default="report")
    command.add_argument("--pr", type=int)
    command.add_argument("--approve", help="nom de l'approbateur")
    command.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    records = [json.loads(line) for line in Path(args.data).open(encoding="utf-8")]
    token = os.environ.get("GITHUB_TOKEN")
    if args.run_id:
        targets = failed_jobs(args.repo, args.run_id, token)
    else:
        targets = [r for r in records if r.get("incident_id") == args.incident_id]
        if not targets:
            parser.error("incident inconnu dans le dataset")
    if not targets:
        parser.error("aucun job en échec trouvé")
    for record in targets:
        report = diagnose(record, records, llm_client=complete if args.llm else None)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if args.action != "report":
            action = act(args.action, report, args.repo, record.get("head_branch"), token=token,
                         approver=args.approve, approved=bool(args.approve), execute=args.execute,
                         pr_number=args.pr, run_id=record.get("workflow_run_id"))
            print(json.dumps(action, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
