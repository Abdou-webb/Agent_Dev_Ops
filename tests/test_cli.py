import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError

import pytest

import agent.__main__ as cli

ROOT = Path(__file__).resolve().parents[1]
INCIDENT = "61ae56c83043cbcea14c5086d1b32ae5aad79b9f82dc0fcd0d97b90f2264602a"


def run(args, cwd, **env):
    environment = {k: v for k, v in os.environ.items() if k not in ("PYTHONIOENCODING", "PYTHONUTF8")}
    environment.update(env)
    return subprocess.run([sys.executable, *args], cwd=cwd, env=environment,
                          capture_output=True, timeout=120)


def test_unicode_report_survives_redirected_output(tmp_path):
    data = tmp_path / "data.jsonl"
    data.write_text(json.dumps({"incident_id": "u", "job_name": "j", "failed_step": "Test",
                                "log_message": "AssertionError: ✓ 失败 →"}, ensure_ascii=False) + "\n",
                    encoding="utf-8")
    result = run(["-m", "agent", "diagnose", "--incident-id", "u", "--data", str(data)],
                 tmp_path, PYTHONPATH=str(ROOT))
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert "✓ 失败 →" in json.loads(result.stdout.decode("utf-8"))["evidence"][0]


def test_run_id_without_token_is_a_clean_error(tmp_path):
    result = run(["-m", "agent", "diagnose", "--run-id", "1"], tmp_path,
                 PYTHONPATH=str(ROOT), GITHUB_TOKEN="")
    assert result.returncode == 2
    stderr = result.stderr.decode("utf-8")
    assert "GITHUB_TOKEN requis" in stderr and "Traceback" not in stderr


def test_github_http_error_is_a_clean_error(monkeypatch, capsys):
    def refuse(*_):
        raise HTTPError("https://api.github.com", 404, "Not Found", None, None)

    monkeypatch.setattr(cli, "failed_jobs", refuse)
    monkeypatch.setattr(cli, "use_utf8_output", lambda: None)
    monkeypatch.setenv("GITHUB_TOKEN", "test")
    monkeypatch.setattr(sys, "argv", ["agent", "diagnose", "--run-id", "1"])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 2
    assert "HTTP 404 Not Found" in capsys.readouterr().err


def test_diagnose_from_another_directory(tmp_path):
    result = run(["-m", "agent", "diagnose", "--incident-id", INCIDENT], tmp_path, PYTHONPATH=str(ROOT))
    assert result.returncode == 0
    assert json.loads(result.stdout.decode("utf-8"))["failure_category"] == "permission"


@pytest.mark.parametrize("script", [["scripts/run_triage.py"], ["scripts/validate_dataset.py"],
                                    ["eval/run_eval.py", "--help"], ["scripts/annotate.py", "--help"],
                                    ["scripts/label_sandbox.py", "--help"],
                                    ["scripts/collect_github_actions.py", "--help"]])
def test_scripts_run_as_files_from_another_directory(tmp_path, script):
    result = run([str(ROOT / script[0]), *script[1:]], tmp_path)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")


def test_llm_without_key_and_without_terminal_is_a_clean_error(tmp_path):
    result = subprocess.run([sys.executable, "-m", "agent", "diagnose", "--incident-id", INCIDENT, "--llm"],
                            cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(ROOT), "GROQ_API_KEY": ""},
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
    assert result.returncode == 2
    stderr = result.stderr.decode("utf-8")
    assert "GROQ_API_KEY" in stderr and "Traceback" not in stderr
