"""SQLAlchemy Core, PostgreSQL and idempotent imports of the original datasets."""
import hashlib
import json
from datetime import datetime
from pathlib import Path

from sqlalchemy import MetaData, create_engine, select, text
from sqlalchemy.dialects.postgresql import insert

from agent import ROOT
from agent.actions import AUDIT
from scripts.redaction import redact

# libpq reads PGHOST, PGUSER, PGPASSWORD and PGDATABASE.
engine = create_engine("postgresql+psycopg://", pool_pre_ping=True, hide_parameters=True)
metadata = MetaData()
tables = metadata.tables
DATA = ROOT / "data" / "processed"


def upsert(conn, name, key, values):
    table = tables[name]
    stmt = insert(table).values(**values)
    updates = {k: stmt.excluded[k] for k in values if k != key}
    return conn.execute(stmt.on_conflict_do_update(
        index_elements=[key], set_=updates or {key: stmt.excluded[key]}
    ).returning(table.c.id)).scalar_one()


def import_jobs(conn, path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        repo = r["repository"]
        owner = upsert(conn, "users", "name", {"name": repo.split("/")[0]})
        project = upsert(conn, "projects", "repository", {"repository": repo, "owner_id": owner})
        run = upsert(conn, "pipeline_runs", "id", {
            "id": r["workflow_run_id"], "project_id": project, "branch": r.get("head_branch"),
            "created_at": datetime.fromisoformat(r.get("run_created_at") or r["collected_at_utc"])})
        r["log_message"] = redact(r.get("log_message") or "")
        job = upsert(conn, "jobs", "id", {"id": r["incident_id"], "run_id": run,
                     "name": r["job_name"], "conclusion": r["conclusion"], "payload": r})
        if r["conclusion"] == "failure":
            upsert(conn, "incidents", "id", {"id": job, "category": r.get("failure_category"),
                                            "failed_step": r.get("failed_step")})


def import_logs(conn, path):
    table = tables["system_logs"]
    stmt = insert(table)
    stmt = stmt.on_conflict_do_update(index_elements=["id"], set_={
        "source": stmt.excluded.source, "payload": stmt.excluded.payload})
    batch = []
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if not line.strip():
                continue
            r = json.loads(line)
            batch.append({"id": r["record_id"], "source": r["source_dataset"], "payload": r})
            if len(batch) == 500:
                conn.execute(stmt, batch)
                batch.clear()
    if batch:
        conn.execute(stmt, batch)


def record_action(conn, entry, pr=None):
    actions = tables["actions"]
    key = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()
    person = entry.get("approver")
    actor = upsert(conn, "users", "name", {"name": redact(person)}) if person else None
    incident = tables["incidents"].c.id
    known_id = conn.scalar(select(incident).where(incident == entry.get("incident_id")))
    action = conn.scalar(insert(actions).values(
        incident_id=known_id, actor_id=actor, kind=entry["action"], pr_number=pr,
        origin_key=key).on_conflict_do_nothing().returning(actions.c.id))
    if action is not None:
        conn.execute(tables["audit_logs"].insert().values(
            action_id=action, created_at=datetime.fromisoformat(entry["timestamp"]),
            payload={**entry, "approver": redact(person)}))


def import_audit(conn, path):
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record_action(conn, json.loads(line))


def import_metrics(conn, path):
    stmt = insert(tables["evaluations"]).values(
        name="staged", metrics=json.loads(path.read_text(encoding="utf-8"))["staged"])
    conn.execute(stmt.on_conflict_do_update(index_elements=["name"], set_={"metrics": stmt.excluded.metrics}))


def sync(conn, path: Path, loader):
    if not path.exists() and path == AUDIT:
        return
    table = tables["imports"]
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if conn.scalar(select(table.c.digest).where(table.c.source == path.name)) == digest:
        return
    loader(conn, path)
    conn.execute(insert(table).values(source=path.name, digest=digest).on_conflict_do_update(
        index_elements=["source"], set_={"digest": digest}))


def initialize():
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
    with engine.begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(8765)"))
        metadata.reflect(bind=conn)
        sync(conn, DATA / "cicd_v1.0.jsonl", import_jobs)
        sync(conn, DATA / "observability_v0.1.jsonl", import_logs)
        sync(conn, ROOT / "eval" / "results.json", import_metrics)
        sync(conn, AUDIT, import_audit)
