from agent.similar import find_similar, normalize, vote


def record(incident_id, log, category, job):
    return {"incident_id": incident_id, "log_message": log, "failure_category": category,
            "job_name": job, "label_status": "labeled", "failed_step": "Run case",
            "root_cause": category + " cause", "proposed_remediation": category + " fix"}


def test_matching_incident_first():
    records = [record("a", "No matching distribution found for package==9", "dependency", "a"),
               record("b", "AssertionError: wrong result", "test", "b"),
               record("c", "Could not resolve host", "infra", "c")]
    found = find_similar("No matching distribution found for package==10", records, failed_step="Run case")
    assert found[0]["incident_id"] == "a"
    assert found[0]["root_cause"] == "dependency cause"
    assert vote(found[:1]) == "dependency"


def test_excludes_same_case_and_empty_corpus():
    records = [record("a", "AssertionError", "test", "case-01")]
    assert find_similar("AssertionError", records, exclude_job="case-01") == []
    assert find_similar("AssertionError", []) == []
    assert vote([]) == "other"


def test_weak_match_is_not_reported():
    records = [record("a", "Could not resolve host", "infra", "a")]
    assert find_similar("AssertionError: wrong result", records) == []


def test_normalization_of_changing_details():
    assert normalize("Error at /home/runner/work/app/file.py 1234 abcd1234abcd") == normalize(
        "Error at /home/runner/work/other/file.py 5678 deadbeefdead")


def test_exclude_incident_keeps_other_runs_of_the_job():
    records = [record("a", "AssertionError", "test", "case-01"), record("b", "AssertionError", "test", "case-01")]
    found = find_similar("AssertionError", records, exclude_incident="a")
    assert [f["incident_id"] for f in found] == ["b"]


def test_records_without_job_name_are_kept_when_nothing_is_excluded():
    item = record("a", "AssertionError", "test", None)
    del item["job_name"]
    assert [f["incident_id"] for f in find_similar("AssertionError", [item])] == ["a"]
