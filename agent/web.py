"""FastAPI console. All web actions are simulations."""
import os
from contextlib import asynccontextmanager
from typing import Literal

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent import ROOT, llm
from agent.actions import AUDIT, act
from agent.database import engine, import_audit, import_metrics, initialize, record_action, sync, tables
from agent.diagnose import diagnose
from agent.logclean import clean_log
from scripts.redaction import redact


@asynccontextmanager
async def lifespan(app):
    initialize()
    yield
    engine.dispose()


app = FastAPI(title="Agent DevOps", lifespan=lifespan, docs_url=None, redoc_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        size = request.headers.get("content-length", "")
        if origin and origin != "http://" + request.headers["host"]:
            return JSONResponse({"error": "Origine refusée."}, 403)
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return JSONResponse({"error": "Format JSON requis."}, 415)
        if not size.isdigit() or len(size) > 6 or int(size) > 512000:
            return JSONResponse({"error": "Limite de 500 Ko par requête."}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; style-src 'self' 'unsafe-inline'; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    return response


@app.exception_handler(RequestValidationError)
async def invalid(request, exc):
    return JSONResponse({"error": "Vérifie les données saisies."}, 422)


@app.exception_handler(HTTPException)
async def failed(request, exc):
    return JSONResponse({"error": exc.detail}, exc.status_code)


class LogInput(BaseModel):
    log: str = Field(min_length=1, max_length=100000)
    use_llm: bool = Field(default=False, strict=True)


class Simulation(BaseModel):
    id: str
    approver: str = Field(min_length=1, max_length=80)
    action: Literal["comment", "rerun"]
    pr: int | None = Field(default=None, strict=True, ge=0, le=999999999)


@app.get("/api/health")
def health():
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    return {"status": "ok", "database": "PostgreSQL"}


@app.get("/api/overview")
def overview():
    jobs, incidents = tables["jobs"], tables["incidents"]
    runs, projects = tables["pipeline_runs"], tables["projects"]
    metrics = tables["evaluations"]
    query = select(incidents.c.id.label("incident_id"), jobs.c.name.label("job_name"),
                   runs.c.id.label("workflow_run_id"), incidents.c.category.label("failure_category"),
                   runs.c.created_at.label("run_created_at"), incidents.c.failed_step,
                   runs.c.branch.label("head_branch"), jobs.c.payload["origin"].astext.label("origin"),
                   projects.c.repository).select_from(
                       incidents.join(jobs).join(runs).join(projects)
                   ).where(jobs.c.conclusion == "failure").order_by(runs.c.created_at.desc(), jobs.c.name)
    with engine.begin() as conn:
        sync(conn, ROOT / "eval" / "results.json", import_metrics)
        return {"jobs": conn.scalar(select(func.count()).select_from(jobs)),
                "llm_available": bool(llm.configured_key()),
                "incidents": [dict(r) for r in conn.execute(query).mappings()],
                "metrics": conn.scalar(select(metrics.c.metrics).where(metrics.c.name == "staged"))}


def corpus(conn):
    jobs = tables["jobs"]
    return list(conn.scalars(select(jobs.c.payload).where(jobs.c.conclusion == "failure")
                            .order_by(jobs.c.run_id.desc(), jobs.c.name)))


def find(records, key):
    for row in records:
        if row["incident_id"] == key:
            return row
    raise HTTPException(404, "Incident introuvable.")


def web_completion(context):
    if not llm.configured_key():
        raise ValueError("Groq non configuré")
    return llm.complete(context, cache=False)


def report(record, records, use_llm=False):
    result = diagnose(record, records, llm_client=web_completion if use_llm else None)
    if use_llm:
        result.pop("fallback_detail", None)
        if result["method"] == "llm":
            result["llm_model"] = llm.model_name()
    result["lines"] = clean_log(redact(record["log_message"]))
    if record.get("incident_id"):
        result["reference"] = {k: record.get(k) for k in ("root_cause", "proposed_remediation")}
    with engine.begin() as conn:
        conn.execute(tables["diagnoses"].insert().values(
            incident_id=record.get("incident_id"), category=result["failure_category"],
            method=result["method"], matches=len(result["similar"])))
    return result


@app.get("/api/incidents/{key}")
def incident(key: str):
    with engine.connect() as conn:
        records = corpus(conn)
    return report(find(records, key), records)


@app.post("/api/analyze")
def analyze(data: LogInput):
    if not data.log.strip():
        raise HTTPException(400, "Le log est vide.")
    with engine.connect() as conn:
        records = corpus(conn)
    return report({"log_message": data.log}, records, data.use_llm)


@app.get("/api/history")
def history():
    d, jobs = tables["diagnoses"], tables["jobs"]
    with engine.connect() as conn:
        query = select(d, jobs.c.name.label("job_name")).select_from(
            d.outerjoin(jobs, jobs.c.id == d.c.incident_id)).order_by(d.c.id.desc()).limit(200)
        return [dict(r) for r in conn.execute(query).mappings()]


@app.get("/api/audit")
def audit():
    logs = tables["audit_logs"]
    with engine.begin() as conn:
        sync(conn, AUDIT, import_audit)
        return list(conn.scalars(select(logs.c.payload).order_by(logs.c.created_at.desc()).limit(200)))


@app.post("/api/simulate")
def simulate(data: Simulation):
    if not data.approver.strip() or (data.action == "comment" and not data.pr):
        raise HTTPException(400, "Indique le nom de l’approbateur et le numéro de PR pour un commentaire.")
    with engine.begin() as conn:
        records = corpus(conn)
        row = find(records, data.id)
        return act(data.action, diagnose(row, records), row["repository"], row.get("head_branch"),
                   approver=redact(data.approver.strip()), approved=True, execute=False,
                   pr_number=data.pr or None, run_id=row["workflow_run_id"],
                   audit_sink=lambda entry: record_action(conn, entry, data.pr or None))


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="console")

if __name__ == "__main__":
    uvicorn.run(app, host=os.getenv("AGENT_HOST", "127.0.0.1"), port=8765, proxy_headers=False)
