"""Classification explicable des échecs CI/CD à partir du log."""
import re

from agent.logclean import clean_log

RULES = [
    ("timeout", r"exit code 124|exceeded the maximum execution time|timed out after"),
    ("permission", r"Resource not accessible by integration|HTTP 403|Permission denied"),
    ("dependency", r"No matching distribution|ModuleNotFoundError|Could not find a version|npm ERR! 404"),
    ("build", r"SyntaxError|error TS\d+|compilation failed|BUILD FAILED"),
    ("lint", r"\b[EFW]\d{3}\b|would reformat|Found \d+ errors? \(mypy\)"),
    ("test", r"^FAILED\b|AssertionError|ZeroDivisionError|\d+ failed\b"),
    ("config", r"No such file or directory|is not set|Invalid workflow file|can't open file"),
    ("infra", r"Could not resolve host|Connection (?:refused|timed out)|\b50[234]\b"),
]
RULES = [(category, re.compile(pattern, re.IGNORECASE)) for category, pattern in RULES]


def triage(log_text, failed_step=None):
    """Prédit une catégorie et fournit les lignes qui justifient ce choix."""
    lines = clean_log(log_text)
    for category, pattern in RULES:
        hits = [line for line in lines if pattern.search(line)]
        if hits:
            return {"category": category, "failed_step": failed_step,
                    "evidence": hits[:5], "method": "rules"}
    return {"category": "other", "failed_step": failed_step,
            "evidence": lines[-3:], "method": "rules"}
