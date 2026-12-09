import pytest

from scripts.annotate import apply_label, first_error_line, needs_label

RECORD = {"incident_id": "x", "conclusion": "failure", "label_status": "unlabeled",
          "failure_category": None, "root_cause": None, "proposed_remediation": None}


def test_apply_label():
    labeled = apply_label(RECORD, "test", " add() soustrait au lieu d'additionner ", "", "AB")
    assert labeled["label_status"] == "labeled"
    assert labeled["failure_category"] == "test"
    assert labeled["root_cause"] == "add() soustrait au lieu d'additionner"
    assert labeled["proposed_remediation"] is None
    assert RECORD["label_status"] == "unlabeled"  # l'original n'est pas modifie


def test_categorie_inconnue_refusee():
    with pytest.raises(ValueError):
        apply_label(RECORD, "bug", "cause", "", "AB")


def test_cause_vide_refusee():
    with pytest.raises(ValueError):
        apply_label(RECORD, "test", "  ", "", "AB")


def test_numero_refuse_comme_cause():
    # erreur vue en vrai : "1" tape comme cause racine
    with pytest.raises(ValueError):
        apply_label(RECORD, "test", "1", "", "AB")
    with pytest.raises(ValueError):
        apply_label(RECORD, "test", "cause assez longue", "2", "AB")


def test_needs_label_ignore_les_succes():
    assert needs_label(RECORD)
    assert not needs_label({**RECORD, "conclusion": "success"})
    assert not needs_label({**RECORD, "label_status": "labeled"})


def test_first_error_line():
    lines = ["Run gh issue create", "GraphQL: Resource not accessible by integration",
             "##[error]Process completed with exit code 1."]
    assert first_error_line(lines).startswith("GraphQL: Resource not accessible by integration")
    assert first_error_line(["##[error]DEPLOY_KEY is not set"]) == "DEPLOY_KEY is not set"


def test_first_error_line_prefere_les_mots_d_erreur():
    lines = ["FAILED test_calc.py::test_add - assert -1 == 5", "1 failed in 0.01s",
             "##[error]Process completed with exit code 1."]
    assert first_error_line(lines) == "FAILED test_calc.py::test_add - assert -1 == 5"


def test_barre_de_progression_curl_retiree():
    lines = ["  0      0   0      0   0      0      0      0     0curl: (6) Could not resolve host: x",
             "##[error]Process completed with exit code 6."]
    assert first_error_line(lines).startswith("curl: (6) Could not resolve host: x")
