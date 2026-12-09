"""Masquage des donnees sensibles (emails, IPv4, tokens) avant sauvegarde."""
import re

EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
IPV4 = re.compile(r"\b(?:25[0-5]|2[0-4]\d|1?\d?\d)(?:\.(?:25[0-5]|2[0-4]\d|1?\d?\d)){3}\b")
# tokens GitHub (ghp_, github_pat_), GitLab (glpat-), Slack (xox?-) et cles API Groq (gsk_)
TOKEN = re.compile(r"(?i)\b(?:ghp|gho|ghs|github_pat|glpat|gsk|xox[baprs])[_-]?[A-Za-z0-9_=-]{16,}")


def redact(text):
    """Remplace emails, IPv4 et tokens par des marqueurs."""
    if not text:
        return text
    text = EMAIL.sub("<EMAIL>", text)
    text = IPV4.sub("<IPV4>", text)
    return TOKEN.sub("<TOKEN>", text)
