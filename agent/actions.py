"""Actions contrôlées avec journalisation, même en cas de refus."""
import json
from datetime import datetime, timezone
from agent import ROOT
from agent.github import request
from agent.policy import decide
from scripts.redaction import redact

AUDIT = ROOT / "logs" / "audit.jsonl"


def act(action, diagnosis, repo, branch, token=None, approver=None, approved=False,
        execute=False, pr_number=None, run_id=None, audit_path=AUDIT, audit_sink=None):
    allowed, rule = decide(action, diagnosis, branch, approved, execute)
    if allowed and action != "report" and not repo.endswith("-sandbox"):
        allowed, rule = False, "actions limitées au dépôt sandbox"
    previous = []
    if audit_path.exists():
        previous = [json.loads(line) for line in audit_path.open(encoding="utf-8") if line.strip()]
    if action == "rerun" and any(e.get("action") == "rerun" and e.get("run_id") == run_id
                                  and e.get("result") == "executed" for e in previous):
        allowed, rule = False, "une relance maximum par run"
    if allowed and action == "comment" and not pr_number:
        allowed, rule = False, "numéro de PR requis"
    if allowed and action == "rerun" and not run_id:
        allowed, rule = False, "identifiant du run requis"
    if allowed and execute and not token:
        allowed, rule = False, "GITHUB_TOKEN requis"
    result = "refused" if not allowed else "dry_run"
    error = None
    if allowed and execute:
        try:
            if action == "comment":
                body = (f"Diagnostic CI : {diagnosis['failure_category']}\n\n"
                        f"Étape : {diagnosis.get('failed_step') or 'inconnue'}\n\n"
                        "Preuves :\n" + "\n".join(f"- {redact(x)}" for x in diagnosis.get("evidence", [])))
                request(repo, f"issues/{int(pr_number)}/comments", token, "POST", {"body": body})
            elif action == "rerun":
                request(repo, f"actions/runs/{int(run_id)}/rerun-failed-jobs", token, "POST")
            result = "executed"
        except Exception as exc:
            result, error = "failed", type(exc).__name__
    entry = {"timestamp": datetime.now(timezone.utc).isoformat(),
             "incident_id": diagnosis.get("incident_id"), "run_id": run_id,
             "action": action, "policy_rule": rule,
             "evidence": [redact(x) for x in diagnosis.get("evidence", [])],
             "approver": approver if approved else None, "dry_run": not execute,
             "result": result}
    if error:
        entry["error_type"] = error
    if audit_sink is not None:
        audit_sink(entry)
        return entry
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    with audit_path.open("a", encoding="utf-8") as sink:
        sink.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry
