"""Annotation manuelle des incidents CI/CD en echec (cicd_v1.0.jsonl).

Usage : python scripts/annotate.py --annotator AB
"""
import argparse
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from labels import FAILURE_CATEGORIES

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "data" / "processed" / "cicd_v1.0.jsonl"
CATEGORIES = list(FAILURE_CATEGORIES)


def apply_label(record, category, root_cause, remediation, annotator):
    """Retourne une copie du record annotee."""
    if category not in FAILURE_CATEGORIES:
        raise ValueError(f"categorie inconnue : {category}")
    if not root_cause.strip():
        raise ValueError("root_cause obligatoire")
    labeled = dict(record)
    labeled.update({
        "failure_category": category,
        "root_cause": root_cause.strip(),
        "proposed_remediation": remediation.strip() or None,
        "label_status": "labeled",
        "annotated_by": annotator,  # initiales, pas d'email
        "annotated_at_utc": datetime.now(timezone.utc).isoformat(),
    })
    return labeled


def needs_label(record):
    return record["label_status"] == "unlabeled" and record["conclusion"] == "failure"


def save(path, records):
    # ecriture dans un fichier temporaire puis remplacement -> pas de fichier a moitie ecrit
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def show(record, tail):
    print("\n" + "=" * 80)
    print(f"{record['repository']} | job: {record['job_name']} | etape: {record['failed_step']}")
    print(record.get("run_url", ""))
    print("-" * 80)
    print("\n".join(record["log_message"].splitlines()[-tail:]))
    print("-" * 80)
    for i, name in enumerate(CATEGORIES, start=1):
        print(f"  {i}. {name:<11} {FAILURE_CATEGORIES[name]}")


def ask_category():
    while True:
        answer = input("categorie (numero, s=passer, q=quitter) : ").strip().lower()
        if answer in ("s", "q"):
            return answer
        if answer.isdigit() and 1 <= int(answer) <= len(CATEGORIES):
            return CATEGORIES[int(answer) - 1]
        print("reponse invalide")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--annotator", required=True, help="initiales de l'annotateur")
    parser.add_argument("--path", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--tail", type=int, default=40, help="lignes de log affichees")
    args = parser.parse_args()

    with args.path.open(encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]
    todo = [i for i, r in enumerate(records) if needs_label(r)]
    print(f"{len(todo)} incident(s) a annoter")

    done = 0
    for i in todo:
        show(records[i], args.tail)
        category = ask_category()
        if category == "q":
            break
        if category == "s":
            continue
        root_cause = ""
        while not root_cause.strip():
            root_cause = input("cause racine (1 phrase) : ")
        remediation = input("correctif propose (vide si inconnu) : ")
        records[i] = apply_label(records[i], category, root_cause, remediation, args.annotator)
        save(args.path, records)  # sauvegarde a chaque annotation
        done += 1

    print(f"{done} incident(s) annote(s)")


if __name__ == "__main__":
    main()
