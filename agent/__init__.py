"""Outils de diagnostic des incidents CI/CD."""
from pathlib import Path

# racine du dépôt : les chemins par défaut ne dépendent pas du dossier courant
ROOT = Path(__file__).resolve().parents[1]
