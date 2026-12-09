import pytest

from agent.diagnose import diagnose


RECORD = {"incident_id": "a", "job_name": "case-new", "failed_step": "Test",
          "log_message": "AssertionError: wrong result"}


def test_diagnose_without_llm():
    result = diagnose(RECORD, [])
    assert result["failure_category"] == "test"
    assert result["method"] == "rules+similar"


def test_invalid_llm_response_falls_back():
    assert diagnose(RECORD, [], lambda _: "broken")["failure_category"] == "test"
    assert diagnose(RECORD, [], lambda _: '{"failure_category":"unknown"}')["method"] == "rules+similar"


def test_llm_receives_redacted_context_and_validates_evidence():
    seen = []

    def fake(context):
        seen.append(context)
        return {"failure_category": "test", "root_cause": "test failed",
                "proposed_remediation": None, "confidence": 0.8,
                "evidence": ["AssertionError: wrong result"]}

    result = diagnose({**RECORD, "log_message": RECORD["log_message"] + "\nx@y.com"}, [], fake)
    assert "x@y.com" not in seen[0]
    assert result["method"] == "llm"
    bad = diagnose(RECORD, [], lambda _: {**fake(""), "evidence": ["invented"]})
    assert bad["method"] == "rules+similar"


def answer(evidence):
    return lambda _: {"failure_category": "infra", "root_cause": "réseau coupé",
                      "proposed_remediation": None, "confidence": 0.9, "evidence": evidence}


@pytest.mark.parametrize("evidence", [[], ["r"], ["wrong"], ["   "], [None], "AssertionError"])
def test_llm_trivial_or_missing_evidence_is_rejected(evidence):
    result = diagnose(RECORD, [], answer(evidence))
    assert result["method"] == "rules+similar"
    assert result["failure_category"] == "test"
    assert result["fallback_reason"] == "ValueError"


def test_llm_evidence_may_quote_a_full_short_line_or_a_long_fragment():
    record = {**RECORD, "log_message": "E501\nAssertionError: wrong result"}
    assert diagnose(record, [], answer(["E501"]))["method"] == "llm"
    assert diagnose(record, [], answer([" AssertionError: wrong "]))["evidence"] == ["AssertionError: wrong"]


def neighbor(incident_id, job):
    return {"incident_id": incident_id, "job_name": job, "label_status": "labeled",
            "failure_category": "test", "failed_step": "Test", "log_message": "AssertionError: wrong result",
            "root_cause": "cause connue", "proposed_remediation": "correctif connu"}


def test_dataset_incident_excludes_its_repetitions():
    records = [neighbor("a", "case-new"), neighbor("b", "case-new")]
    assert diagnose(RECORD, records)["similar"] == []


def test_new_run_uses_history_of_the_same_job_but_not_itself():
    records = [neighbor("a", "case-new"), neighbor("b", "case-new")]
    similar = diagnose(RECORD, records, exclude_same_job=False)["similar"]
    assert [s["incident_id"] for s in similar] == ["b"]
