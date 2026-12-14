import { useState, type CSSProperties } from "react";
import {
  ArrowRight,
  Box,
  ChevronRight,
  CircleX,
  GitBranch,
  Layers,
  Search,
  ChevronLeft,
  SlidersHorizontal,
} from "lucide-react";
import {
  cats,
  date,
  groupRuns,
  title,
  type Database,
  type Incident,
} from "./data";

type Props = { db: Database; open: (row: Incident) => void };
export const color = (c: string) => ({ "--c": c }) as CSSProperties;
export function Badge({ id }: { id: string }) {
  const [name, c] = cats[id] || cats.other;
  return (
    <span className="badge" style={color(c)}>
      <i />
      {name}
    </span>
  );
}
function Rows({ rows, open }: { rows: Incident[]; open: Props["open"] }) {
  return rows.map((r) => (
    <button key={r.incident_id} className="line" onClick={() => open(r)}>
      <CircleX size={18} color="#ed5b72" />
      <span className="subject">
        <strong>{title(r)}</strong>
        <small>
          {r.job_name} &nbsp; · &nbsp; #{r.workflow_run_id}
        </small>
      </span>
      <Badge id={r.failure_category} />
      <time>{date(r.run_created_at)}</time>
      <ChevronRight size={16} />
    </button>
  ));
}
function Distribution({ rows }: { rows: Incident[] }) {
  const [focus, set] = useState("");
  const data = Object.entries(cats)
    .map(([key, [label, c]]) => ({
      key,
      label,
      c,
      n: rows.filter((r) => r.failure_category === key).length,
    }))
    .filter((a) => a.n);
  const active = data.find((a) => a.key === focus);
  let offset = 0;
  return (
    <section className="panel distribution">
      <h2>Répartition des échecs</h2>
      <div className="donut">
        <svg
          viewBox="0 0 180 180"
          fill="none"
          strokeWidth="23"
          aria-label="Incidents par catégorie"
        >
          {data.map(({ key, c, n }) => {
            const start = offset;
            const width = (100 * n) / rows.length;
            offset += width;
            return (
              <circle
                key={key}
                cx="90"
                cy="90"
                r="72"
                pathLength="100"
                stroke={c}
                opacity={focus && focus !== key ? 0.28 : 1}
                strokeDasharray={Math.max(0, width - 0.65) + " 100"}
                strokeDashoffset={-start}
                onMouseEnter={() => set(key)}
                onMouseLeave={() => set("")}
                onClick={() => (location.hash = "incidents/" + key)}
              />
            );
          })}
        </svg>
        <div>
          {active?.n ?? rows.length}
          <small>{active?.label || "incidents"}</small>
        </div>
      </div>
      <div className="legend">
        {data.map(({ key, label, c, n }) => (
          <a
            key={key}
            href={"#incidents/" + key}
            onMouseEnter={() => set(key)}
            onMouseLeave={() => set("")}
            onFocus={() => set(key)}
            onBlur={() => set("")}
            style={color(c)}
          >
            <i />
            {label}
            <b>{n}</b>
          </a>
        ))}
      </div>
    </section>
  );
}
function Matrix({ rows, open }: { rows: Incident[]; open: Props["open"] }) {
  const jobs = [...new Set(rows.map((r) => r.job_name))].sort();
  const runs = groupRuns(rows);
  const [hover, set] = useState<Incident>();
  return (
    <section className="panel matrix">
      <div className="bar">
        <h2>Scénarios par exécution</h2>
        <span className="micro">{jobs.length} scénarios</span>
      </div>
      <div className="scroll">
        <div
          className="cells"
          style={{
            gridTemplateColumns:
              "104px repeat(" + jobs.length + ",minmax(24px,1fr))",
          }}
        >
          <small>Run GitHub</small>
          {jobs.map((j) => (
            <small key={j}>{j.replace("case-", "")}</small>
          ))}
          {runs.map((run) => (
            <div key={run} className="run">
              <small>#{run}</small>
              {jobs.map((j) => {
                const r = rows.find(
                  (x) => x.job_name === j && x.workflow_run_id === run,
                );
                return r ? (
                  <button
                    key={j}
                    style={color(cats[r.failure_category]?.[1] || "#667085")}
                    aria-label={title(r) + " · " + run}
                    onClick={() => open(r)}
                    onFocus={() => set(r)}
                    onBlur={() => set(undefined)}
                    onMouseEnter={() => set(r)}
                    onMouseLeave={() => set(undefined)}
                  >
                    <span />
                  </button>
                ) : (
                  <span key={j} />
                );
              })}
            </div>
          ))}
        </div>
      </div>
      <div className="hint">
        {hover ? (
          <>
            <Badge id={hover.failure_category} />
            {title(hover)} · {hover.job_name}
          </>
        ) : (
          <>
            Chaque case ouvre le diagnostic du job. La couleur indique la
            catégorie.
          </>
        )}
      </div>
    </section>
  );
}
export function Dashboard({ db, open }: Props) {
  const rows = db.incidents;
  const stats = [
    { name: "Jobs collectés", n: db.jobs, icon: Box, c: "#6454e9" },
    { name: "Jobs en échec", n: rows.length, icon: CircleX, c: "#e74967" },
    {
      name: "Scénarios",
      n: new Set(rows.map((r) => r.job_name)).size,
      icon: Layers,
      c: "#2183e3",
    },
    {
      name: "Runs en échec",
      n: groupRuns(rows).length,
      icon: GitBranch,
      c: "#069888",
    },
  ];
  return (
    <>
      <div className="stats">
        {stats.map(({ name, n, icon: Icon, c }) => (
          <article className="panel stat" key={name}>
            <span className="tile" style={color(c)}>
              <Icon size={22} />
            </span>
            <div>
              <small>{name}</small>
              <b>{n}</b>
            </div>
          </article>
        ))}
      </div>
      <div className="grid">
        <Matrix rows={rows} open={open} />
        <Distribution rows={rows} />
      </div>
      <section className="panel recent">
        <div className="bar">
          <h2>Incidents récents</h2>
          <a href="#incidents">
            Tout voir <ArrowRight size={16} />
          </a>
        </div>
        <Rows rows={rows.slice(0, 6)} open={open} />
      </section>
    </>
  );
}
export function Incidents({ db, open, initial }: Props & { initial: string }) {
  const [filter, setFilter] = useState(initial),
    [q, search] = useState(""),
    [run, setRun] = useState(""),
    [page, go] = useState(0);
  const matches = db.incidents.filter(
    (r) =>
      (!filter || r.failure_category === filter) &&
      (!run || String(r.workflow_run_id) === run) &&
      [
        r.job_name,
        title(r),
        r.workflow_run_id,
        r.incident_id,
        r.failure_category,
        cats[r.failure_category]?.[0],
      ]
        .join(" ")
        .toLowerCase()
        .includes(q.trim().toLowerCase()),
  );
  const start = page * 10;
  function reset() {
    setFilter("");
    search("");
    setRun("");
    go(0);
    history.replaceState(null, "", "#incidents");
  }
  return (
    <>
      <div className="tools">
        <label className="search">
          <Search size={17} />
          <input
            type="search"
            placeholder="Rechercher un incident, un run…"
            value={q}
            onChange={(e) => {
              search(e.target.value);
              go(0);
            }}
          />
        </label>
        <select
          aria-label="Catégorie"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value);
            go(0);
            history.replaceState(null, "", "#incidents/" + e.target.value);
          }}
        >
          <option value="">Toutes les catégories</option>
          {Object.entries(cats)
            .filter(([k]) => db.incidents.some((r) => r.failure_category === k))
            .map(([k, [label]]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
        </select>
        <select
          aria-label="Exécution"
          value={run}
          onChange={(e) => {
            setRun(e.target.value);
            go(0);
          }}
        >
          <option value="">Tous les runs</option>
          {groupRuns(db.incidents).map((n) => (
            <option key={n} value={n}>
              #{n}
            </option>
          ))}
        </select>
        <button onClick={reset}>
          <SlidersHorizontal size={15} />
          Réinitialiser
        </button>
      </div>
      <section className="panel">
        {matches.length ? (
          <Rows rows={matches.slice(start, start + 10)} open={open} />
        ) : (
          <p className="pad">Aucun incident pour ces critères.</p>
        )}
        <div className="bar">
          <small>
            {matches.length ? start + 1 : 0}–
            {Math.min(start + 10, matches.length)} sur {matches.length}
          </small>
          <div className="flex">
            {[-1, 1].map((d) => (
              <button
                key={d}
                disabled={d < 0 ? !page : start + 10 >= matches.length}
                aria-label={d < 0 ? "Précédent" : "Suivant"}
                onClick={() => {
                  go(page + d);
                  scrollTo(0, 0);
                }}
              >
                {d < 0 ? <ChevronLeft /> : <ChevronRight />}
              </button>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
