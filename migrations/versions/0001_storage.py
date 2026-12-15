"""Relational storage for CI runs, reports and the action journal."""
from alembic import op

revision = "0001_storage"
down_revision = None


def upgrade():
    for statement in (
        "CREATE TABLE users (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name text UNIQUE NOT NULL)",
        """CREATE TABLE projects (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
           repository text UNIQUE NOT NULL, owner_id bigint NOT NULL REFERENCES users)""",
        """CREATE TABLE pipeline_runs (id bigint PRIMARY KEY, project_id bigint NOT NULL REFERENCES projects,
           branch text, created_at timestamptz NOT NULL)""",
        """CREATE TABLE jobs (id text PRIMARY KEY, run_id bigint NOT NULL REFERENCES pipeline_runs,
           name text NOT NULL, conclusion text NOT NULL, payload jsonb NOT NULL)""",
        """CREATE TABLE incidents (id text PRIMARY KEY REFERENCES jobs, category text, failed_step text)""",
        """CREATE TABLE diagnoses (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
           incident_id text REFERENCES incidents, created_at timestamptz NOT NULL DEFAULT now(),
           category text NOT NULL, method text NOT NULL, matches integer NOT NULL)""",
        """CREATE TABLE actions (id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
           incident_id text REFERENCES incidents, actor_id bigint REFERENCES users, kind text NOT NULL,
           pr_number bigint, origin_key text UNIQUE NOT NULL)""",
        """CREATE TABLE audit_logs (action_id bigint PRIMARY KEY REFERENCES actions,
           created_at timestamptz NOT NULL, payload jsonb NOT NULL)""",
        "CREATE INDEX audit_time ON audit_logs (created_at DESC)",
        "CREATE INDEX diagnosis_time ON diagnoses (created_at DESC)",
        "CREATE INDEX jobs_run ON jobs (run_id)",
        "CREATE TABLE system_logs (id text PRIMARY KEY, source text NOT NULL, payload jsonb NOT NULL)",
        "CREATE TABLE evaluations (name text PRIMARY KEY, metrics jsonb NOT NULL)",
        "CREATE TABLE imports (source text PRIMARY KEY, digest text NOT NULL)",
    ):
        op.execute(statement)


def downgrade():
    for name in ("imports", "evaluations", "system_logs", "audit_logs", "actions",
                 "diagnoses", "incidents", "jobs", "pipeline_runs", "projects", "users"):
        op.drop_table(name)
