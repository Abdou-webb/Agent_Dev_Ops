"""Règles explicites avant toute action GitHub."""


def decide(action, diagnosis, branch, approved=False, execute=False):
    """Retourne autorisation et règle appliquée."""
    if action == "report":
        return True, "rapport en lecture seule"
    if action in ("rollback", "deploy", "draft_pr"):
        return False, "action hors périmètre v1.0"
    if action not in ("comment", "rerun"):
        return False, "action inconnue"
    if not approved:
        return False, "approbation humaine requise"
    if action == "rerun":
        if branch in ("main", "master", "production", "prod", None):
            return False, "relance interdite sur la branche principale ou de production"
        if diagnosis.get("failure_category") not in ("infra", "timeout"):
            return False, "relance limitée aux échecs infra et timeout"
        if diagnosis.get("rules_category", diagnosis.get("failure_category")) not in ("infra", "timeout"):
            return False, "relance refusée si les règles ne confirment pas infra ou timeout"
    return True, "simulation autorisée" if not execute else "exécution autorisée"
