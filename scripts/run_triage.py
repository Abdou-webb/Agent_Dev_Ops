"""Premier score descriptif sur les incidents labellisés (pas un test indépendant)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):  # lancé comme `python scripts/...` : rendre le projet importable
    sys.path.insert(0, str(ROOT))

from agent.triage import triage  # noqa: E402

DATA = ROOT / "data" / "processed" / "cicd_v1.0.jsonl"


def main():
    with DATA.open(encoding="utf-8") as handle:
        records = [json.loads(line) for line in handle if line.strip()]
    records = [r for r in records if r.get("label_status") == "labeled"]
    correct = sum(triage(r["log_message"], r.get("failed_step"))["category"] == r["failure_category"]
                  for r in records)
    print(f"Triage sur les données connues : {correct}/{len(records)} (score descriptif, sans test indépendant)")


if __name__ == "__main__":
    main()
