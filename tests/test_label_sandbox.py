from scripts.label_sandbox import label_staged

EXPECTED = {"case-01": {"failure_category": "test", "root_cause": "add() soustrait au lieu d'additionner",
                        "proposed_remediation": "remplacer a - b par a + b"}}


def rec(job, origin="staged", conclusion="failure", category=None):
    return {"job_name": job, "origin": origin, "conclusion": conclusion,
            "label_status": "labeled" if category else "unlabeled", "failure_category": category,
            "root_cause": None, "proposed_remediation": None}


def test_corrige_un_label_faux():
    out, count, unknown = label_staged([rec("case-01", category="build")], EXPECTED)
    assert count == 1 and not unknown
    assert out[0]["failure_category"] == "test"
    assert out[0]["label_source"] == "sandbox_design"


def test_ne_touche_pas_organic_ni_succes():
    records = [rec("case-01", origin="organic"), rec("case-01", conclusion="success")]
    out, count, _ = label_staged(records, EXPECTED)
    assert count == 0
    assert out == records


def test_job_inconnu_signale():
    _, count, unknown = label_staged([rec("case-99")], EXPECTED)
    assert count == 0 and unknown == {"case-99"}
