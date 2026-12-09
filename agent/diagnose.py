"""Diagnostic local avec contexte ; le service de langage reste facultatif."""
import json

from agent.logclean import clean_log
from agent.similar import find_similar
from agent.triage import triage
from scripts.labels import FAILURE_CATEGORIES
from scripts.redaction import redact

# une preuve plus courte doit reprendre une ligne entière du log
MIN_EVIDENCE_LENGTH = 10


def is_evidence(item, lines):
    """Vrai si l'extrait cite réellement une ligne du log, pas un fragment trivial."""
    if not isinstance(item, str):
        return False
    item = item.strip()
    if not item:
        return False
    return any(item == line or (len(item) >= MIN_EVIDENCE_LENGTH and item in line) for line in lines)


def diagnose(record, records, llm_client=None, exclude_same_job=True):
    """Produit un rapport ; un client facultatif reçoit uniquement du contexte masqué.

    exclude_same_job : écarte des voisins les autres runs du même job (évaluation
    honnête d'un incident du dataset). L'incident lui-même est toujours écarté.
    """
    log = redact(record.get("log_message", ""))
    rules = triage(log, record.get("failed_step"))
    neighbors = find_similar(log, records,
                             exclude_job=record.get("job_name") if exclude_same_job else None,
                             exclude_incident=record.get("incident_id"),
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
        lines = [line.strip() for line in context["log"].splitlines() if line.strip()]
        if not isinstance(evidence, list) or not evidence or not all(is_evidence(x, lines) for x in evidence):
            raise ValueError("preuves absentes du log")
        answer["evidence"] = [x.strip() for x in evidence]
        for key in ("root_cause", "proposed_remediation"):
            if answer.get(key) is not None and not isinstance(answer[key], str):
                raise ValueError("texte invalide")
        result.update({key: answer.get(key) for key in ("failure_category", "root_cause",
                                                     "proposed_remediation", "confidence", "evidence")})
        result["method"] = "llm"
    except Exception as error:
        result["fallback_reason"] = type(error).__name__
        result["fallback_detail"] = redact(str(error))[:300]
    return result
