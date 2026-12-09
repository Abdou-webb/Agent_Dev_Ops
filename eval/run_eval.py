"""Évaluation par cas laissé de côté, sans fuite entre runs répétés."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):  # lancé comme `python eval/run_eval.py` : rendre le projet importable
    sys.path.insert(0, str(ROOT))

from agent.similar import find_similar, vote  # noqa: E402
from agent.triage import triage  # noqa: E402
from scripts.labels import FAILURE_CATEGORIES  # noqa: E402

OUTPUT = ROOT / "eval"


def evaluate(records, method):
    labeled = [r for r in records if r.get("label_status") == "labeled"
               and r.get("conclusion") == "failure"]
    observations = []
    for record in labeled:
        if method == "rules":
            predicted = triage(record["log_message"], record.get("failed_step"))["category"]
        elif method == "similar":
            reference = [r for r in labeled if r.get("job_name") != record.get("job_name")]
            predicted = vote(find_similar(record["log_message"], reference,
                                          failed_step=record.get("failed_step")))
        else:
            raise ValueError(method)
        observations.append((record["failure_category"], predicted))
    total = len(observations)
    categories = list(FAILURE_CATEGORIES)
    matrix = {actual: {predicted: 0 for predicted in categories} for actual in categories}
    for actual, predicted in observations:
        matrix[actual][predicted] += 1
    by_category = {}
    for category in categories:
        tp = matrix[category][category]
        actual_count = sum(matrix[category].values())
        predicted_count = sum(matrix[actual][category] for actual in categories)
        by_category[category] = {"support": actual_count,
                                 "precision": tp / predicted_count if predicted_count else 0,
                                 "recall": tp / actual_count if actual_count else 0}
    return {"count": total, "correct": sum(a == p for a, p in observations),
            "accuracy": sum(a == p for a, p in observations) / total if total else 0,
            "coverage": sum(p != "other" for _, p in observations) / total if total else 0,
            "by_category": by_category, "confusion_matrix": matrix}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--methods", nargs="+", choices=("rules", "similar"), default=("rules", "similar"))
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "processed" / "cicd_v1.0.jsonl")
    args = parser.parse_args()
    with args.data.open(encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle if line.strip()]
    groups = {"staged": [r for r in records if r.get("origin") == "staged"],
              "organic": [r for r in records if r.get("origin") == "organic"]}
    results = {group: {method: evaluate(data, method) for method in args.methods}
               for group, data in groups.items() if any(r.get("label_status") == "labeled" for r in data)}
    (OUTPUT / "results.json").write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    lines = ["# Évaluation", "", "Les cas staged sont évalués en laissant de côté toutes les répétitions du même job_name.",
             "Les règles et le seuil de similarité ont été choisis avec connaissance des 12 scénarios ; leurs scores sont descriptifs.",
             "Les incidents organic, s'ils existent, sont rapportés séparément.", ""]
    for group, methods in results.items():
        lines += [f"## {group}", "", "| Méthode | Corrects | Exactitude | Couverture |",
                  "|---|---:|---:|---:|"]
        for method, metrics in methods.items():
            lines.append(f"| {method} | {metrics['correct']}/{metrics['count']} | {metrics['accuracy']:.1%} | {metrics['coverage']:.1%} |")
        lines += ["", "Détail par catégorie et matrice de confusion : `eval/results.json`.", ""]
    (OUTPUT / "results.md").write_text("\n".join(lines), encoding="utf-8")
    print("Évaluation écrite dans eval/results.md et eval/results.json")


if __name__ == "__main__":
    main()
