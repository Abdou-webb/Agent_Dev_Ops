"""Liste fermee des categories d'echec CI/CD (voir docs/annotation_guide.md)."""

FAILURE_CATEGORIES = {
    "test": "un test unitaire/integration echoue",
    "build": "erreur de compilation ou de packaging",
    "dependency": "paquet introuvable, version incompatible, lockfile",
    "lint": "lint, formatage ou typage (flake8, black, mypy...)",
    "config": "workflow/yaml invalide, variable ou secret manquant, mauvais chemin",
    "permission": "droits insuffisants (token, GITHUB_TOKEN, acces fichier)",
    "infra": "runner, reseau, registry ou service externe indisponible",
    "timeout": "job ou etape annule pour depassement de temps",
    "other": "aucune categorie ne colle (expliquer dans root_cause)",
}

LABEL_STATUSES = {"unlabeled", "labeled"}
