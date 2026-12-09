"""Valide les datasets versionnes (observability v0.1 et cicd v1.0), sans dependance externe."""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):  # lance comme `python scripts/...` : rendre le projet importable
    sys.path.insert(0, str(ROOT))

from scripts.labels import FAILURE_CATEGORIES, LABEL_STATUSES  # noqa: E402
from scripts.redaction import EMAIL, IPV4, TOKEN  # noqa: E402

PROCESSED = ROOT / "data" / "processed"
OBSERVABILITY = PROCESSED / "observability_v0.1.jsonl"
MANIFEST = PROCESSED / "manifest.json"
CICD = PROCESSED / "cicd_v1.0.jsonl"

OBS_REQUIRED = {
    "record_id", "source", "source_dataset", "source_url", "source_line_id",
    "event_template", "log_message", "native_label", "failure_category",
    "root_cause", "remediation", "label_status",
}
CICD_REQUIRED = {
    "incident_id", "provider", "repository", "workflow_run_id", "job_id", "job_name",
    "conclusion", "failed_step", "log_message", "failure_category", "root_cause",
    "proposed_remediation", "label_status",
}


def read_jsonl(path):
    with path.open(encoding="utf-8") as f:
        for number, line in enumerate(f, start=1):
            if line.strip():
                yield number, json.loads(line)


def check_redacted(number, text):
    """Verifie qu'aucune donnee sensible n'est restee en clair."""
    for name, pattern in (("email", EMAIL), ("ipv4", IPV4), ("token", TOKEN)):
        if text and pattern.search(text):
            raise ValueError(f"ligne {number}: {name} non masque")


def validate_observability():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    counts = Counter()
    ids = set()
    for number, record in read_jsonl(OBSERVABILITY):
        missing = OBS_REQUIRED - record.keys()
        if missing:
            raise ValueError(f"ligne {number}: champs manquants {sorted(missing)}")
        if record["record_id"] in ids:
            raise ValueError(f"ligne {number}: record_id duplique")
        check_redacted(number, record["log_message"])
        ids.add(record["record_id"])
        counts[record["source_dataset"]] += 1
    if len(ids) != manifest["records"]:
        raise ValueError("nombre de lignes different du manifeste")
    if sum(s["records"] for s in manifest["sources"]) != len(ids):
        raise ValueError("comptage des sources different du manifeste")
    return {"records": len(ids), "by_source": dict(counts)}


def validate_cicd():
    if not CICD.exists():
        return {"records": 0}
    ids = set()
    stats = Counter()
    for number, record in read_jsonl(CICD):
        missing = CICD_REQUIRED - record.keys()
        if missing:
            raise ValueError(f"cicd ligne {number}: champs manquants {sorted(missing)}")
        if record["incident_id"] in ids:
            raise ValueError(f"cicd ligne {number}: incident_id duplique")
        ids.add(record["incident_id"])
        check_redacted(number, record["log_message"])

        status = record["label_status"]
        if status not in LABEL_STATUSES:
            raise ValueError(f"cicd ligne {number}: label_status inconnu '{status}'")
        # un incident annote doit avoir une categorie connue + une cause
        if status == "labeled":
            if record["failure_category"] not in FAILURE_CATEGORIES:
                raise ValueError(f"cicd ligne {number}: failure_category invalide")
            cause = (record["root_cause"] or "").strip()
            if len(cause) < 10 or cause.isdigit():
                raise ValueError(f"cicd ligne {number}: root_cause doit etre une phrase")
            if record.get("label_source", "human") not in ("human", "sandbox_design"):
                raise ValueError(f"cicd ligne {number}: label_source inconnu")
            stats["source_" + record.get("label_source", "human")] += 1
        stats[record["conclusion"] or "none"] += 1
        stats[status] += 1
    return {"records": len(ids), **stats}


def main():
    result = {"observability": validate_observability(), "cicd": validate_cicd()}
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
