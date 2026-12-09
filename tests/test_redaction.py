from scripts.redaction import redact


def test_email_masque():
    assert redact("contact dev.ops@exemple.com svp") == "contact <EMAIL> svp"


def test_ipv4_masquee():
    assert redact("connexion a 10.0.12.254:8080") == "connexion a <IPV4>:8080"


def test_ip_invalide_pas_masquee():
    # 999 n'est pas un octet valide
    assert redact("version 999.1.2.3") == "version 999.1.2.3"


def test_tokens_masques():
    assert redact("token=ghp_" + "a" * 36) == "token=<TOKEN>"
    assert redact("github_pat_" + "B1" * 20) == "<TOKEN>"
    assert redact("glpat-" + "x" * 20) == "<TOKEN>"


def test_texte_normal_inchange():
    text = "Run python scripts/validate_dataset.py"
    assert redact(text) == text


def test_valeurs_vides():
    assert redact("") == ""
    assert redact(None) is None


def test_cle_groq_masquee():
    assert redact("GROQ_API_KEY=gsk_" + "Ab3" * 18) == "GROQ_API_KEY=<TOKEN>"
