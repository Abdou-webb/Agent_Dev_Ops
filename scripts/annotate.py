"""Annotation manuelle des incidents CI/CD en echec (cicd_v1.0.jsonl).

Usage : python scripts/annotate.py --annotator AB
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):  # lance comme `python scripts/...` : rendre le projet importable
    sys.path.insert(0, str(ROOT))

from scripts.labels import FAILURE_CATEGORIES  # noqa: E402

DEFAULT_PATH = ROOT / "data" / "processed" / "cicd_v1.0.jsonl"
CATEGORIES = list(FAILURE_CATEGORIES)


def is_valid_text(text, min_len=10):
    """Une vraie phrase : pas vide, pas juste un chiffre, au moins 10 caracteres."""
    text = text.strip()
    return len(text) >= min_len and not text.isdigit()


def apply_label(record, category, root_cause, remediation, annotator):
    """Retourne une copie du record annotee."""
    if category not in FAILURE_CATEGORIES:
        raise ValueError(f"categorie inconnue : {category}")
    if not is_valid_text(root_cause):
        raise ValueError("root_cause doit etre une phrase (10 caracteres min)")
    if remediation.strip() and not is_valid_text(remediation):
        raise ValueError("correctif trop court (laisser vide si inconnu)")
    labeled = dict(record)
    labeled.update({
        "failure_category": category,
        "root_cause": root_cause.strip(),
        "proposed_remediation": remediation.strip() or None,
        "label_status": "labeled",
        "label_source": "human",  # "sandbox_design" si label par construction
        "annotated_by": annotator,  # initiales, pas d'email
        "annotated_at_utc": datetime.now(timezone.utc).isoformat(),
    })
    return labeled


def reset_label(record):
    """Annule une annotation (retour a unlabeled)."""
    reset = dict(record)
    reset.update({"failure_category": None, "root_cause": None,
                  "proposed_remediation": None, "label_status": "unlabeled"})
    for key in ("annotated_by", "annotated_at_utc", "label_source"):
        reset.pop(key, None)
    return reset


def needs_label(record):
    return record["label_status"] == "unlabeled" and record["conclusion"] == "failure"


def save(path, records):
    # ecriture dans un fichier temporaire puis remplacement -> pas de fichier a moitie ecrit
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


ERROR_WORDS = ("Error", "ERROR", "FAILED", "error:", "fatal")
# barre de progression curl ("0  0  0 ...") collee devant le message
PROGRESS = re.compile(r"^[\d\s.:-]{20,}(?=[A-Za-z])")


def first_error_line(lines):
    """Message d'erreur le plus parlant juste avant le premier ##[error]."""
    for i, line in enumerate(lines):
        if "##[error]" not in line:
            continue
        message = line.split("##[error]", 1)[1].strip()
        # si GitHub donne deja un message clair dans ##[error], on le garde
        if not message.startswith("Process completed"):
            return message
        before = [l.strip() for l in lines[max(0, i - 15):i] if l.strip() and not l.startswith("##[")]
        if not before:
            return message
        # on prefere une ligne avec un mot d'erreur (FAILED, Error...), sinon la derniere
        with_word = [l for l in before if any(w in l for w in ERROR_WORDS)]
        best = PROGRESS.sub("", with_word[-1] if with_word else before[-1])
        return best if with_word else f"{best} ({message})"
    return "(pas de ##[error] dans le log)"


def show(record, tail):
    print("\n" + "=" * 80)
    print(f"{record['repository']} | job: {record['job_name']} | etape: {record['failed_step']}")
    print(record.get("run_url", ""))
    print("-" * 80)
    lines = record["log_message"].splitlines()
    print("\n".join(lines[-tail:]))
    print("-" * 80)
    # rappel en bas : nom du job + ligne juste avant le premier ##[error]
    print(f">>> JOB : {record['job_name']}")
    print(f">>> ERREUR : {first_error_line(lines)}")
    print("-" * 80)
    for i, name in enumerate(CATEGORIES, start=1):
        print(f"  {i}. {name:<11} {FAILURE_CATEGORIES[name]}")


def ask_category(job, previous=None):
    """Demande un numero. Entree = meme categorie que la derniere fois pour ce job."""
    hint = f", Entree={CATEGORIES.index(previous) + 1}" if previous else ""
    while True:
        answer = input(f"[{job}] categorie (numero{hint}, s=passer, q=quitter) : ").strip().lower()
        if answer == "" and previous:
            return previous
        if answer in ("s", "q"):
            return answer
        if answer.isdigit() and 1 <= int(answer) <= len(CATEGORIES):
            return CATEGORIES[int(answer) - 1]
        print("reponse invalide : tape un numero de 1 a 9")


def ask_text(label, default, required):
    """Texte libre avec valeur par defaut (Entree = accepter la suggestion)."""
    print(f"  suggestion : {default or '(vide)'}")
    while True:
        answer = input(f"{label} (Entree = suggestion) : ").strip() or default
        if not answer and not required:
            return ""
        if is_valid_text(answer):
            return answer
        # un numero tape ici par erreur ne doit pas finir dans le dataset
        print("  il faut une phrase (10 caracteres min), ou Entree pour la suggestion")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--annotator", required=True, help="initiales de l'annotateur")
    parser.add_argument("--path", type=Path, default=DEFAULT_PATH)
    parser.add_argument("--tail", type=int, default=40, help="lignes de log affichees")
    parser.add_argument("--reset-invalid", action="store_true",
                        help="remet a annoter les incidents dont la cause n'est pas une phrase")
    parser.add_argument("--reset-job", metavar="JOB",
                        help="remet a annoter les incidents deja annotes d'un job (ex: case-10)")
    args = parser.parse_args()

    with args.path.open(encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]

    if args.reset_invalid or args.reset_job:
        count = 0
        for i, r in enumerate(records):
            if r["label_status"] != "labeled":
                continue
            bad_text = args.reset_invalid and not is_valid_text(r["root_cause"] or "")
            if bad_text or r["job_name"] == args.reset_job:
                records[i] = reset_label(r)
                count += 1
        save(args.path, records)
        print(f"{count} incident(s) remis a annoter")
        return

    todo = [i for i, r in enumerate(records) if needs_label(r)]
    print(f"{len(todo)} incident(s) a annoter")

    # derniere annotation connue par job -> sert de suggestion (meme cas = meme erreur)
    memory = {r["job_name"]: r for r in records if r["label_status"] == "labeled"}

    done = 0
    for i in todo:
        job = records[i]["job_name"]
        prev = memory.get(job)
        show(records[i], args.tail)
        if prev:
            print(f">>> DEJA ANNOTE AVANT : {prev['failure_category']} | {prev['root_cause']}")
        while True:  # on reboucle si l'annotateur ne valide pas
            category = ask_category(job, prev["failure_category"] if prev else None)
            if category in ("q", "s"):
                break
            if prev and category != prev["failure_category"]:
                print(f"  ATTENTION : {job} etait '{prev['failure_category']}' la derniere fois")
            same = prev and category == prev["failure_category"]
            error_line = first_error_line(records[i]["log_message"].splitlines())
            root_cause = ask_text(f"[{job}] cause racine",
                                  prev["root_cause"] if same else error_line, required=True)
            remediation = ask_text(f"[{job}] correctif",
                                   (prev["proposed_remediation"] or "") if same else "", required=False)
            # recap avant sauvegarde -> evite d'annoter le mauvais job
            print(f"\n  {job} -> {category} | {root_cause} | {remediation or '-'}")
            if input("  valider ? (Entree=oui, n=non) : ").strip().lower() != "n":
                break
            print("  -> on recommence ce job")
        if category == "q":
            break
        if category == "s":
            continue
        records[i] = apply_label(records[i], category, root_cause, remediation, args.annotator)
        save(args.path, records)  # sauvegarde a chaque annotation
        memory[job] = records[i]
        done += 1

    print(f"{done} incident(s) annote(s)")


if __name__ == "__main__":
    main()
