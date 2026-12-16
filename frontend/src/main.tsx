import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  LayoutDashboard,
  ChartNoAxesColumn,
  History,
  ClipboardList,
  Terminal,
  ArrowUpRight,
  Download,
  TriangleAlert,
  RefreshCw,
  GitBranch,
  Plus,
  Menu,
  X,
} from "lucide-react";
import {
  api,
  date,
  download,
  pct,
  type Database,
  type Entry,
  type Target,
  type Incident,
} from "./data";
import { Dashboard, Incidents, Badge } from "./dashboard";
import { Diagnosis, Analyze } from "./diagnostic";
import "./style.css";

const pages = {
  overview: [
    LayoutDashboard,
    "Vue d’ensemble",
    "Diagnostic des pipelines CI/CD · GitHub Actions",
  ],
  incidents: [
    TriangleAlert,
    "Incidents",
    "Ouvre un job pour consulter les preuves et les correctifs de référence.",
  ],
  analyze: [
    Terminal,
    "Analyser un log",
    "Analyse locale par défaut. Seul le résumé du diagnostic est conservé dans la base.",
  ],
  evaluation: [
    ChartNoAxesColumn,
    "Évaluation",
    "Résultats enregistrés sur les scénarios provoqués en sandbox.",
  ],
  history: [
    ClipboardList,
    "Diagnostics",
    "Les 200 derniers diagnostics. Les logs importés ne sont pas enregistrés dans la base.",
  ],
  audit: [
    History,
    "Journal d’audit",
    "Les 200 dernières décisions enregistrées sur cette machine.",
  ],
} as const;

type Summary = {
  id: number;
  created_at: string;
  job_name: string | null;
  category: string;
  matches: number;
  method: string;
};

function DiagnosticHistory() {
  const [items, setItems] = useState<Summary[]>();
  const [error, setError] = useState("");
  useEffect(() => {
    api<Summary[]>("history")
      .then(setItems)
      .catch((e) => setError(String(e)));
  }, []);
  if (error) return <p role="alert">{error}</p>;
  if (!items) return <p>Chargement…</p>;
  if (!items.length)
    return (
      <section className="panel pad">
        <h2>Aucun diagnostic enregistré</h2>
        <p>
          Ouvre un incident ou analyse un log pour créer la première entrée.
        </p>
      </section>
    );
  return (
    <section className="panel pad scroll">
      <table>
        <thead>
          <tr>
            <th>Date</th>
            <th>Source</th>
            <th>Catégorie</th>
            <th>Méthode</th>
            <th>Cas similaires</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id}>
              <td>{date(item.created_at)}</td>
              <td>{item.job_name || "Log importé"}</td>
              <td>
                <Badge id={item.category} />
              </td>
              <td>
                {item.method === "rules+similar"
                  ? "Règles + TF-IDF"
                  : item.method === "llm" ? "Qwen via Groq" : item.method}
              </td>
              <td>{item.matches}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function Evaluation({ db }: { db: Database }) {
  const { rules, similar } = db.metrics;
  return (
    <>
      <section className="panel pad">
        <h2>Exactitude par méthode</h2>
        <div className="scores">
          {Object.entries(db.metrics).map(([k, m]) => (
            <div key={k}>
              <div className="between">
                <strong>
                  {k === "rules" ? "Règles" : "Similarité TF-IDF"}
                </strong>
                <b>{pct(m.accuracy)}</b>
              </div>
              <div className="track">
                <div
                  style={{
                    width: m.accuracy * 100 + "%",
                    background: k === "rules" ? "#6454e9" : "#10a590",
                  }}
                />
              </div>
              <small>
                {m.correct} / {m.count} corrects · Couverture {pct(m.coverage)}
              </small>
            </div>
          ))}
        </div>
        <p>
          Les 12 scénarios ont été répétés cinq fois. La recherche exclut les
          répétitions du scénario évalué et s’abstient en dessous de 0,15. Les
          règles et le seuil ont été choisis sur ces cas connus. Les
          performances en production restent à mesurer.
        </p>
      </section>
      <section className="panel pad">
        <h2>Rappel par catégorie</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Catégorie</th>
                <th>Incidents</th>
                <th>Règles</th>
                <th>Similarité</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(rules.by_category)
                .filter(([, m]) => m.support)
                .map(([c, m]) => (
                  <tr key={c}>
                    <td>
                      <Badge id={c} />
                    </td>
                    <td>{m.support}</td>
                    <td>{pct(m.recall)}</td>
                    <td>{pct(similar.by_category[c].recall)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
function Audit() {
  const [entries, set] = useState<Entry[]>(),
    [error, fail] = useState(""),
    [version, reload] = useState(0);
  useEffect(() => {
    const ctrl = new AbortController();
    api<Entry[]>("audit", undefined, ctrl.signal)
      .then(set)
      .catch((e) => {
        if (!ctrl.signal.aborted) fail(String(e));
      });
    return () => ctrl.abort();
  }, [version]);
  const labels: Record<string, string> = {
    dry_run: "Simulation",
    executed: "Exécution",
    refused: "Refus",
    failed: "Échec",
  };
  return (
    <section className="panel">
      <div className="bar">
        <h2>Historique des actions</h2>
        <button
          onClick={() => {
            fail("");
            set(undefined);
            reload(version + 1);
          }}
        >
          <RefreshCw size={16} />
          Actualiser
        </button>
      </div>
      {error ? (
        <p className="pad" role="alert">
          {error}
        </p>
      ) : !entries ? (
        <p className="pad">Chargement…</p>
      ) : !entries.length ? (
        <p className="pad">
          Ouvre un incident et simule une action GitHub pour voir la décision
          ici.
        </p>
      ) : (
        entries.map((r, i) => (
          <div className="entry" key={i}>
            <div>
              <strong>
                {r.action === "comment" ? "Commentaire de PR" : "Relance"} ·{" "}
                {labels[r.result] || r.result}
              </strong>
              <p>{r.policy_rule}</p>
              <small>
                {r.approver || "Sans approbation"} · #{r.run_id}
              </small>
            </div>
            <time>{date(r.timestamp)}</time>
          </div>
        ))
      )}
    </section>
  );
}
function App() {
  const [db, set] = useState<Database>(),
    [error, fail] = useState(""),
    [target, select] = useState<Target>(),
    [hash, navigate] = useState(location.hash),
    [menu, toggle] = useState(false);
  const [key, category] = hash.slice(1).split("/");
  const route = Object.hasOwn(pages, key)
    ? (key as keyof typeof pages)
    : "overview";
  const [, heading, description] = pages[route];
  useEffect(() => {
    api<Database>("overview")
      .then((data) => {
        data.incidents.sort((a, b) =>
          b.run_created_at.localeCompare(a.run_created_at),
        );
        set(data);
      })
      .catch((e) => fail(String(e)));
    const change = () => {
      navigate(location.hash);
      select(undefined);
      toggle(false);
      scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    document.title = heading + " · Agent DevOps";
  }, [heading]);
  const open = (row: Incident) => select({ row });
  if (!db)
    return (
      <main>
        {error ? (
          <>
            <p role="alert">Données indisponibles · {error}</p>
            <button onClick={() => location.reload()}>Réessayer</button>
          </>
        ) : (
          <p>Chargement des incidents…</p>
        )}
      </main>
    );
  return (
    <>
      <aside className={menu ? "expanded" : ""}>
        <div className="brandbar">
          <a className="brand" href="#overview">
            <img src="/logo.svg" width="35" alt="" />
            Agent DevOps
          </a>
          <button
            className="mobile"
            aria-label="Menu"
            aria-expanded={menu}
            onClick={() => toggle(!menu)}
          >
            {menu ? <X /> : <Menu />}
          </button>
        </div>
        <nav aria-label="Navigation principale">
          {Object.entries(pages).map(([k, [Icon, label]]) => (
            <a
              key={k}
              href={"#" + k}
              aria-current={k === route ? "page" : undefined}
              onClick={() => toggle(false)}
            >
              <Icon size={19} />
              {label}
              {k === "incidents" && <span>{db.incidents.length}</span>}
            </a>
          ))}
        </nav>
        <div className="foot">
          <div className="status">
            <Activity size={17} color="#4bddbb" />
            {db.llm_available ? "Qwen en option" : "Moteur local"}
          </div>
          <small>Règles et similarité TF-IDF</small>
        </div>
      </aside>
      <div className="shell">
        <header>
          <div className="repo">
            <GitBranch size={18} />
            Agent_Dev_Ops <span className="tag">Sandbox</span>
          </div>
          <a
            className="link"
            href="https://github.com/Abdou-webb/Agent_Dev_Ops"
            target="_blank"
            rel="noopener"
          >
            GitHub
            <ArrowUpRight size={16} />
          </a>
        </header>
        <main>
          <div className="heading">
            <div>
              <h1>{heading}</h1>
              <p>{description}</p>
            </div>
            {route === "evaluation" ? (
              <button onClick={() => download("evaluation", db.metrics)}>
                <Download size={17} />
                Exporter en JSON
              </button>
            ) : (
              route !== "analyze" && (
                <a className="primary" href="#analyze">
                  <Plus size={18} />
                  Analyser un log
                </a>
              )
            )}
          </div>
          {route === "overview" && <Dashboard db={db} open={open} />}
          {route === "incidents" && (
            <Incidents
              key={hash}
              db={db}
              open={open}
              initial={category || ""}
            />
          )}
          {route === "analyze" && (
            <Analyze available={db.llm_available} submit={select} />
          )}
          {route === "evaluation" && <Evaluation db={db} />}
          {route === "audit" && <Audit />}
          {route === "history" && <DiagnosticHistory />}
        </main>
      </div>
      {target && (
        <Diagnosis
          target={target}
          rows={db.incidents}
          close={() => select(undefined)}
        />
      )}
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
