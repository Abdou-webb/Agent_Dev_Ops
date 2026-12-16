import io
import json
from urllib.error import HTTPError

import pytest

from agent import llm

KEY = "gsk_" + "k" * 40


@pytest.fixture(autouse=True)
def isolated_config(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "ROOT", tmp_path)


def test_local_configuration(monkeypatch, tmp_path):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm, "_session_key", None)
    (tmp_path / ".env").write_text("GROQ_API_KEY=" + KEY, encoding="utf-8")
    assert llm.configured_key() == KEY
    monkeypatch.setenv("GROQ_API_KEY", "")
    assert not llm.configured_key()


def test_web_no_disk_cache(groq):
    sent, _ = groq
    llm.complete("log", cache=False)
    llm.complete("log", cache=False)
    assert len(sent) == 2 and not llm.CACHE.exists()


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


@pytest.fixture
def groq(monkeypatch, tmp_path):
    """Remplace le réseau ; enregistre la requête envoyée à Groq."""
    sent = []
    content = {"value": '{"failure_category": "test"}'}

    def fake_urlopen(req, timeout):
        sent.append(req)
        body = {"choices": [{"message": {"role": "assistant", "content": content["value"]}}]}
        return FakeResponse(json.dumps(body).encode())

    monkeypatch.setattr(llm, "urlopen", fake_urlopen)
    monkeypatch.setattr(llm, "CACHE", tmp_path / "cache")
    monkeypatch.setattr(llm, "_session_key", None)
    monkeypatch.setenv("GROQ_API_KEY", KEY)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    return sent, content


def test_request_targets_qwen_on_groq_in_json_mode(groq):
    sent, _ = groq
    assert llm.complete("contexte masqué") == '{"failure_category": "test"}'
    req = sent[0]
    payload = json.loads(req.data)
    assert req.full_url == "https://api.groq.com/openai/v1/chat/completions"
    assert req.unredirected_hdrs["Authorization"] == f"Bearer {KEY}"
    assert payload["model"] == "qwen/qwen3.8-27b"
    assert payload["response_format"] == {"type": "json_object"}
    assert payload["reasoning_format"] == "hidden" and payload["reasoning_effort"] == "none"
    assert payload["messages"][1] == {"role": "user", "content": "contexte masqué"}


def test_other_model_without_qwen_reasoning_options(groq, monkeypatch):
    sent, _ = groq
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    llm.complete("x")
    payload = json.loads(sent[0].data)
    assert payload["model"] == "openai/gpt-oss-120b" and "reasoning_effort" not in payload


def test_answer_is_cached_without_the_key(groq):
    sent, _ = groq
    first = llm.complete("même contexte")
    assert llm.complete("même contexte") == first
    assert len(sent) == 1
    for path in llm.CACHE.iterdir():
        assert KEY not in path.read_text(encoding="utf-8")


def test_think_block_is_removed(groq):
    _, content = groq
    content["value"] = '<think>réflexion</think>\n{"failure_category": "infra"}'
    assert llm.complete("autre") == '{"failure_category": "infra"}'


def test_key_typed_by_hand_is_asked_once_and_kept_in_memory(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm, "_session_key", None)
    monkeypatch.setattr(llm, "interactive_terminal", lambda: True)
    asked = []
    monkeypatch.setattr(llm.getpass, "getpass", lambda prompt: asked.append(prompt) or f"  {KEY} ")
    assert llm.api_key() == KEY
    assert llm.api_key() == KEY
    assert len(asked) == 1


def test_missing_key_without_terminal_is_an_error(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr(llm, "_session_key", None)
    monkeypatch.setattr(llm, "interactive_terminal", lambda: False)
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        llm.api_key()


def test_http_error_is_readable_and_masked(groq, monkeypatch):
    def refuse(req, timeout):
        body = json.dumps({"error": {"message": f"Invalid API Key {KEY}"}}).encode()
        raise HTTPError(req.full_url, 401, "Unauthorized", None, io.BytesIO(body))

    monkeypatch.setattr(llm, "urlopen", refuse)
    with pytest.raises(RuntimeError) as error:
        llm.complete("y")
    assert "HTTP 401" in str(error.value) and "Invalid API Key" in str(error.value)
    assert KEY not in str(error.value)
