import json

from agent.actions import act
from agent.policy import decide


REPORT = {"incident_id": "x", "failure_category": "infra", "evidence": ["Could not resolve host"]}


def test_policy_restricts_actions():
    assert decide("report", REPORT, "main")[0]
    assert not decide("rollback", REPORT, "dev", True, True)[0]
    assert not decide("rerun", REPORT, "main", True, True)[0]
    assert decide("rerun", REPORT, "dev", True, True)[0]
    assert not decide("rerun", {**REPORT, "failure_category": "test"}, "dev", True, True)[0]
    assert not decide("rerun", {**REPORT, "rules_category": "test"}, "dev", True, True)[0]
    assert not decide("comment", REPORT, "dev", False, True)[0]


def test_audit_authorized_and_refused_without_network(tmp_path):
    path = tmp_path / "audit.jsonl"
    allowed = act("rerun", REPORT, "owner/repo-sandbox", "dev", approver="AB",
                  approved=True, run_id=42, audit_path=path)
    denied = act("rerun", {**REPORT, "failure_category": "test"}, "owner/repo-sandbox",
                 "dev", approver="AB", approved=True, run_id=43, audit_path=path)
    assert allowed["result"] == "dry_run"
    assert denied["result"] == "refused"
    assert len([json.loads(line) for line in path.read_text().splitlines()]) == 2


def test_live_actions_limited_to_sandbox(tmp_path):
    result = act("comment", REPORT, "owner/production", "dev", approver="AB", approved=True,
                 execute=True, token="unused", pr_number=1, audit_path=tmp_path / "audit.jsonl")
    assert result["result"] == "refused"


def test_rerun_executes_once(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr("agent.actions.request", lambda *args, **kwargs: calls.append(args))
    path = tmp_path / "audit.jsonl"
    first = act("rerun", REPORT, "owner/repo-sandbox", "dev", token="test",
                approver="AB", approved=True, execute=True, run_id=42, audit_path=path)
    second = act("rerun", REPORT, "owner/repo-sandbox", "dev", token="test",
                 approver="AB", approved=True, execute=True, run_id=42, audit_path=path)
    assert first["result"] == "executed"
    assert second["result"] == "refused"
    assert len(calls) == 1
