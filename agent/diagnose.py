"""Diagnostic local avec contexte ; le service de langage reste facultatif."""
import json

from agent.logclean import clean_log
from agent.similar import find_similar
from agent.triage import triage
from scripts.labels import FAILURE_CATEGORIES
from scripts.redaction import redact


def diagnose(record, records, llm_client=None):
    """Produit un rapport ; un client facultatif reçoit uniquement du contexte masqué."""
    log = redact(record.get("log_message", ""))
    rules = triage(log, record.get("failed_step"))
    neighbors = find_similar(log, records, exclude_job=record.get("job_name"),
                             failed_step=record.get("failed_step"))
    result = {"incident_id": record.get("incident_id"), "failure_category": rules["category"],
              "rules_category": rules["category"],
              "failed_step": rules["failed_step"], "evidence": rules["evidence"],
              "root_cause": None, "proposed_remediation": None, "confidence": None,
              "similar": neighbors, "method": "rules+similar"}
    if llm_client is None:
        return result
    context = {"log": redact("\n".join(clean_log(log))), "rules": rules,
               "similar": [{key: redact(value) if isinstance(value, str) else value
                            for key, value in neighbor.items()} for neighbor in neighbors]}
    try:
        answer = llm_client(json.dumps(context, ensure_ascii=False))
        answer = json.loads(answer) if isinstance(answer, str) else answer
        if not isinstance(answer, dict) or answer.get("failure_category") not in FAILURE_CATEGORIES:
            raise ValueError("catégorie invalide")
        confidence = answer.get("confidence")
        if not isinstance(confidence, (int, float)) or isinstance(confidence, bool) or not 0 <= confidence <= 1:
            raise ValueError("confiance invalide")
        evidence = answer.get("evidence")
        if not isinstance(evidence, list) or not all(isinstance(x, str) and x in context["log"] for x in evidence):
            raise ValueError("preuves absentes du log")
        for key in ("root_cause", "proposed_remediation"):
            if answer.get(key) is not None and not isinstance(answer[key], str):
                raise ValueError("texte invalide")
        result.update({key: answer.get(key) for key in ("failure_category", "root_cause",
                                                     "proposed_remediation", "confidence", "evidence")})
        result["method"] = "llm"
    except Exception as error:
        result["fallback_reason"] = type(error).__name__
    return result
