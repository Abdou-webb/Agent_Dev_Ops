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
