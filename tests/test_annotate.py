import pytest

from annotate import apply_label, needs_label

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


def test_needs_label_ignore_les_succes():
    assert needs_label(RECORD)
    assert not needs_label({**RECORD, "conclusion": "success"})
    assert not needs_label({**RECORD, "label_status": "labeled"})
