"""Nettoyage commun aux règles et à la recherche d'incidents."""
import re

TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z\s+")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def clean_log(log_text):
    """Retourne les lignes utiles du job, sans en-tête ni écho de commande."""
    lines = [ANSI.sub("", TIMESTAMP.sub("", line.lstrip("\ufeff"))).strip()
             for line in (log_text or "").splitlines()]
    starts = [i for i, line in enumerate(lines) if line.startswith("Complete job name:")]
    if starts:
        lines = lines[starts[-1] + 1:]
    result = []
    in_command = False
    in_group = False
    for line in lines:
        if line.startswith("##[group]Run "):
            in_command = True
            continue
        if line == "##[endgroup]":
            in_command = False
            in_group = False
            continue
        if in_command:
            continue
        if line.startswith("##[group]"):
            in_group = True
            continue
        if in_group or not line or line == "Cleaning up orphan processes":
            continue
        if line.startswith("##[error]Process completed with exit code") and not line.endswith("124."):
            continue
        result.append(line)
    return result
