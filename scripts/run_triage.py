"""Premier score descriptif sur les incidents labellisés (pas un test indépendant)."""
import json
from pathlib import Path

from agent.triage import triage

records = [json.loads(line) for line in Path("data/processed/cicd_v1.0.jsonl").open(encoding="utf-8")]
records = [r for r in records if r.get("label_status") == "labeled"]
correct = sum(triage(r["log_message"], r.get("failed_step"))["category"] == r["failure_category"]
              for r in records)
print(f"Triage sur les données connues : {correct}/{len(records)} (score descriptif, sans test indépendant)")
