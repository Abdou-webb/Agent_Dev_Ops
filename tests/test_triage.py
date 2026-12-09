import json
from pathlib import Path

import pytest

from agent.logclean import clean_log
from agent.triage import triage

DATA = Path(__file__).resolve().parents[1] / "data" / "processed" / "cicd_v1.0.jsonl"
RECORDS = [json.loads(line) for line in DATA.open(encoding="utf-8") if line.strip()]
CASES = {r["job_name"]: r for r in RECORDS if r.get("conclusion") == "failure"}


@pytest.mark.parametrize("case", sorted(CASES))
def test_real_log(case):
    record = CASES[case]
    result = triage(record["log_message"], record["failed_step"])
    assert result["category"] == record["failure_category"]
    assert result["failed_step"] == record["failed_step"]
    assert result["evidence"]


def test_command_echo_does_not_trigger_rule():
    log = "Complete job name: misleading\n##[group]Run echo 'Permission denied'\necho 'Permission denied'\n##[endgroup]\nAssertionError: failed"
    assert triage(log)["category"] == "test"
    assert not any("Permission denied" in line for line in clean_log(log))


def test_metadata_and_job_name_cannot_trigger_rule():
    log = "Complete job name: ModuleNotFoundError\n##[error]DEPLOY_KEY is not set"
    assert triage(log)["category"] == "config"


def test_unrecognized_log():
    assert triage("unexpected failure")["category"] == "other"
