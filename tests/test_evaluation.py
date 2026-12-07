from eval.run_eval import evaluate


def test_similar_excludes_repeated_case():
    def record(job, text, category):
        return {"job_name": job, "log_message": text, "failed_step": "Test",
                "label_status": "labeled", "conclusion": "failure", "failure_category": category}

    records = [record("case-a", "AssertionError unique", "test") for _ in range(2)]
    records += [record("case-b", "No matching distribution", "dependency")]
    result = evaluate(records, "similar")
    assert result["count"] == 3
    assert result["correct"] < 3
