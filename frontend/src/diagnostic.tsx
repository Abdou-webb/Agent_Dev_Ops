import { useState, useEffect, useRef } from "react";
import {
  ArrowLeft,
  Download,
  FileUp,
  Terminal,
  X,
  CheckCircle2,
} from "lucide-react";
import {
  api,
  download,
  pct,
  title,
  type Incident,
  type Report,
  type Entry,
  type Target,
} from "./data";
import { Badge } from "./dashboard";

export function Analyze({ available, submit }: {
  available: boolean;
  submit: (request: Target) => void;
}) {
  const [useLLM, enable] = useState(false);
  const [log, set] = useState(""),
    [error, fail] = useState("");
  return (
    <form
      className="panel pad"
      onSubmit={(e) => {
        e.preventDefault();
        submit({ log, use_llm: available && useLLM });
        enable(false);
      }}
    >
      <div className="bar">
        <h2>Log du pipeline</h2>
        <button
          type="button"
          onClick={() => {
            fail("");
            set(
              "Traceback (most recent call last):\n  File \"app.py\", line 1, in <module>\n    import fastapi\nModuleNotFoundError: No module named 'fastapi'",
            );
          }}
        >
          Charger un exemple
        </button>
      </div>
      <textarea
        aria-label="Log du pipeline"
        value={log}
        onChange={(e) => {
          set(e.target.value);
          fail("");
        }}
        required
        maxLength={100000}
        spellCheck={false}
        placeholder="Colle ici la sortie du job en échec…"
      />
      <label className="qwen-option">
        <input type="checkbox" checked={useLLM} disabled={!available}
          onChange={(event) => enable(event.target.checked)} />
        <span>
          <strong>Ajouter une analyse Qwen via Groq</strong>
          <small>{available
            ? "Pour ce diagnostic, Groq recevra le log nettoyé, les règles détectées et les résumés des incidents similaires. Le masquage est partiel. Retire les secrets avant l’envoi."
            : "Clé Groq absente du serveur. Le diagnostic local reste disponible."}</small>
        </span>
      </label>
      <div className="bar">
        <label className="file">
          <FileUp size={17} />
          Importer un fichier .txt ou .log
          <input
            type="file"
            accept=".txt,.log,text/plain"
            onChange={async (e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              e.target.value = "";
              set("");
              fail("");
              try {
                if (f.size > 400000) throw Error("Fichier trop volumineux.");
                const s = await f.text();
                if (s.length > 100000)
                  throw Error("Limite de 100 000 caractères.");
                set(s);
              } catch (err) {
                fail(String(err));
              }
            }}
          />
        </label>
        <small>{log.length.toLocaleString("fr-FR")} / 100 000</small>
        <button className="primary" disabled={!log.trim()}>
          <Terminal size={18} />
          {useLLM ? "Analyser avec Qwen" : "Lancer le diagnostic"}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
function Simulate({ row }: { row: Incident }) {
  const [action, choose] = useState("comment"),
    [pending, busy] = useState(false),
    [result, set] = useState("");
  return (
    <details>
      <summary>Simuler une action GitHub</summary>
      <form
        className="simulate"
        onSubmit={async (e) => {
          e.preventDefault();
          const fields = new FormData(e.currentTarget);
          busy(true);
          set("");
          try {
            const res = await api<Entry>("simulate", {
              id: row.incident_id,
              action,
              approver: fields.get("name"),
              pr: Number(fields.get("pr")),
            });
            set(
              (res.result === "refused" ? "Refus · " : "Simulation · ") +
                res.policy_rule,
            );
          } catch (err) {
            set(String(err));
          } finally {
            busy(false);
          }
        }}
      >
        <p>
          La décision sera enregistrée dans le journal local. Aucune action ne
          sera envoyée à GitHub.
        </p>
        <select
          aria-label="Action"
          value={action}
          onChange={(e) => {
            choose(e.target.value);
            set("");
          }}
        >
          <option value="comment">Commenter une PR</option>
          <option value="rerun">Relancer le job</option>
        </select>
        {action === "comment" && (
          <input
            type="number"
            name="pr"
            min="1"
            max="999999999"
            required
            placeholder="Numéro de PR"
            aria-label="Numéro de PR"
          />
        )}
        <input
          name="name"
          required
          maxLength={80}
          placeholder="Nom de l’approbateur"
          aria-label="Nom de l’approbateur"
        />
        <button disabled={pending}>Approuver la simulation</button>
        <output>{result}</output>
      </form>
    </details>
  );
}
export function Diagnosis({
  target,
  rows,
  close,
}: {
  target: Target;
  rows: Incident[];
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const initialReport = useRef<Report | undefined>(undefined);
  const [stack, set] = useState<Target[]>([target]),
    [report, show] = useState<Report>(),
    [error, fail] = useState("");
  const active = stack[stack.length - 1],
    row = "row" in active ? active.row : null;
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    return () => el.close();
  }, []);
  useEffect(() => {
    const control = new AbortController();
    ref.current?.scrollTo(0, 0);
    fail("");
    if (active === target && initialReport.current) {
      show(initialReport.current);
      return;
    }
    show(undefined);
    api<Report>(
      row ? "incidents/" + row.incident_id : "analyze",
      row ? undefined : active,
      control.signal,
    )
      .then((d) => {
        if (control.signal.aborted) return;
        if (active === target) initialReport.current = d;
        show(d);
      })
      .catch((e) => {
        if (!control.signal.aborted) fail(String(e));
      });
    return () => control.abort();
  }, [active]);
  return (
    <dialog ref={ref} aria-labelledby="diagnostic" onCancel={close}>
      <div className="bar">
        {stack.length > 1 && (
          <button aria-label="Retour" onClick={() => set(stack.slice(0, -1))}>
            <ArrowLeft />
          </button>
        )}
        <h2 id="diagnostic">{row ? title(row) : "Diagnostic du log"}</h2>
        <button aria-label="Fermer" onClick={close}>
          <X size={18} />
        </button>
      </div>
      {error ? (
        <p role="alert">{error}</p>
      ) : !report ? (
        <p role="status">{"use_llm" in active && active.use_llm
          ? "Analyse avec Qwen via Groq en cours…" : "Analyse en cours…"}</p>
      ) : (
        <>
          <div className="flex">
            <Badge id={report.failure_category} />
            <small>
              {row
                ? row.job_name +
                  " · " +
                  row.failed_step +
                  " · #" +
                  row.workflow_run_id
                : report.method === "llm" ? "Qwen via Groq · " + report.llm_model : "Règles + TF-IDF"}
            </small>
          </div>
          {report.fallback_reason && (
            <p role="status" className="qwen-warning">
              Qwen n’a pas fourni de réponse exploitable. Résultat local uniquement.
            </p>
          )}
          {report.method === "llm" && (
            <div className="reference">
              <strong>Cause probable selon Qwen</strong>
              <p>{report.root_cause || "Cause indéterminée."}</p>
              <h3>Correction proposée</h3>
              <p>{report.proposed_remediation || "Aucune correction proposée."}</p>
              <small>À vérifier avant toute modification.
                {report.confidence != null && " Confiance estimée par le modèle · " + pct(report.confidence)}
              </small>
            </div>
          )}
          <h3>
            {report.method !== "llm" && report.failure_category === "other"
              ? "Aucune règle reconnue · dernières lignes"
              : "Preuves du diagnostic"}
          </h3>
          <pre>
            {report.evidence.join("\n") ||
              "Aucune ligne exploitable après nettoyage."}
          </pre>
          {report.reference && (
            <div className="reference">
              <strong>Cause de référence du scénario</strong>
              <p>{report.reference.root_cause}</p>
              <h3>
                <CheckCircle2 size={16} />
                Correctif de référence
              </h3>
              <p>{report.reference.proposed_remediation}</p>
            </div>
          )}
          <details>
            <summary>Log nettoyé ({report.lines.length} lignes)</summary>
            <pre>{report.lines.join("\n")}</pre>
          </details>
          <details open>
            <summary>Incidents similaires ({report.similar.length})</summary>
            {report.similar.length ? (
              report.similar.map((n) => {
                const next = rows.find((r) => r.incident_id === n.incident_id);
                return (
                  <button
                    key={n.incident_id}
                    className="neighbor"
                    disabled={!next}
                    onClick={() => next && set([...stack, { row: next }])}
                  >
                    <Badge id={n.failure_category} />
                    <span>
                      {n.root_cause}
                      <small>
                        {next?.job_name} · #{next?.workflow_run_id}
                      </small>
                    </span>
                    <b>{pct(n.score)}</b>
                  </button>
                );
              })
            ) : (
              <p>Aucune correspondance au seuil de 0,15.</p>
            )}
          </details>
          {row && <Simulate key={row.incident_id} row={row} />}
          <button
            className="primary"
            onClick={() => download("diagnostic", report)}
          >
            <Download size={17} />
            Exporter le diagnostic JSON
          </button>
        </>
      )}
    </dialog>
  );
}
