from scripts.collect_github_actions import extract_error_context


def test_garde_le_contexte_autour_de_l_erreur():
    lines = [f"2026-11-10T10:00:00.1234567Z ligne {i}" for i in range(100)]
    lines[50] = "2026-11-10T10:00:00.1234567Z ##[error]Process completed with exit code 1."
    excerpt, truncated = extract_error_context("\n".join(lines), before=5, after=2)

    kept = excerpt.splitlines()
    assert kept[0] == "ligne 45"
    assert "##[error]Process completed with exit code 1." in kept
    assert kept[-1] == "ligne 52"
    assert truncated


def test_sans_erreur_on_garde_la_fin():
    log = "\n".join(f"ligne {i}" for i in range(500))
    excerpt, truncated = extract_error_context(log, max_lines=10)
    assert excerpt.splitlines() == [f"ligne {i}" for i in range(490, 500)]
    assert truncated


def test_petit_log_non_tronque():
    excerpt, truncated = extract_error_context("a\nb\nc")
    assert excerpt == "a\nb\nc"
    assert not truncated


def test_codes_ansi_supprimes():
    excerpt, _ = extract_error_context("\x1b[36;1mpip install -q pytest\x1b[0m")
    assert excerpt == "pip install -q pytest"


def test_bom_et_timestamp_premiere_ligne():
    excerpt, _ = extract_error_context("\ufeff2026-11-30T16:37:02.6515284Z Current runner version")
    assert excerpt == "Current runner version"
