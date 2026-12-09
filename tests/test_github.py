from agent import github
from scripts.collect_github_actions import incident_id


def test_failed_jobs_prepared_like_the_collector(monkeypatch):
    lines = [f"2026-11-10T10:00:00.1234567Z ligne {i}" for i in range(500)]
    lines[400] = "2026-11-10T10:00:00.1234567Z ##[error]Process completed with exit code 1."
    lines[399] = "2026-11-10T10:00:00.1234567Z contact dev@exemple.com"
    responses = {
        "actions/runs/7/jobs?per_page=100": {"jobs": [
            {"id": 1, "name": "ok", "conclusion": "success", "steps": []},
            {"id": 2, "name": "case-01", "conclusion": "failure",
             "steps": [{"name": "Run case", "conclusion": "failure"}]}]},
        "actions/runs/7": {"head_branch": "dev"},
        "actions/jobs/2/logs": "\n".join(lines).encode(),
    }
    monkeypatch.setattr(github, "request", lambda repo, path, token, raw=False: responses[path])

    [record] = github.failed_jobs("owner/repo-sandbox", 7, "token")

    # même identifiant que le dataset : un run déjà collecté est reconnu comme lui-même
    assert record["incident_id"] == incident_id("owner/repo-sandbox", 7, 2)
    assert record["failed_step"] == "Run case" and record["head_branch"] == "dev"
    kept = record["log_message"].splitlines()
    assert record["log_truncated"] and len(kept) < 300
    assert kept[0] == "ligne 360" and "<EMAIL>" in record["log_message"]
