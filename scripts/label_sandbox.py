"""Labels "par construction" pour les echecs sandbox (origin=staged).

Les cas sandbox sont crees volontairement : leur categorie est connue d'avance
(sandbox/expected_labels.json). Les echecs reels (organic) restent annotes a la main.
Usage : python scripts/label_sandbox.py
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):  # lance comme `python scripts/...` : rendre le projet importable
    sys.path.insert(0, str(ROOT))

from scripts.annotate import DEFAULT_PATH, apply_label, save  # noqa: E402

EXPECTED = ROOT / "sandbox" / "expected_labels.json"


def label_staged(records, expected):
    """Applique les labels attendus aux incidents staged en echec. Retourne (records, nb, inconnus)."""
    count, unknown = 0, set()
    out = []
    for r in records:
        if r.get("origin") != "staged" or r["conclusion"] != "failure":
            out.append(r)
            continue
        label = expected.get(r["job_name"])
        if label is None:
            unknown.add(r["job_name"])  # nouveau cas pas encore dans le json
            out.append(r)
            continue
        new = apply_label(r, label["failure_category"], label["root_cause"],
                          label["proposed_remediation"], "sandbox_design")
        new["label_source"] = "sandbox_design"
        out.append(new)
        count += 1
    return out, count, unknown


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--path", type=Path, default=DEFAULT_PATH)
    args = parser.parse_args()

    expected = json.loads(EXPECTED.read_text(encoding="utf-8"))
    with args.path.open(encoding="utf-8") as f:
        records = [json.loads(line) for line in f if line.strip()]

    records, count, unknown = label_staged(records, expected)
    save(args.path, records)
    print(f"{count} incident(s) sandbox labellises")
    if unknown:
        print(f"jobs absents de expected_labels.json : {sorted(unknown)}")


if __name__ == "__main__":
    main()
