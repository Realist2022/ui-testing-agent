import { useEffect, useState } from "react";
import { NewRun } from "./NewRun";
import { RunView } from "./RunView";
import { getJson, type RunSummary, SEVERITIES } from "./types";

export function App() {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [error, setError] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);

  function load(select?: string) {
    getJson<RunSummary[]>("/api/runs")
      .then((list) => {
        setRuns(list);
        setSelected(select ?? list.at(0)?.id ?? null);
      })
      .catch(() => {
        setError(true);
      });
  }

  useEffect(load, []);

  return (
    <div className="layout">
      <aside className="panel runs">
        <h1>UI testing agent</h1>
        {error && <p>The backend isn't running. Start it with npm run dev.</p>}
        {runs?.length === 0 && (
          <p>
            No runs yet. Test a site above, or run{" "}
            <code>uv run -m agent snapshare</code>.
          </p>
        )}
        <nav aria-label="Test runs">
          {runs?.map((run) => (
            <button
              key={run.id}
              type="button"
              className="run"
              aria-current={run.id === selected}
              onClick={() => {
                setSelected(run.id);
              }}
            >
              <strong>{run.site}</strong>
              <span>{new Date(run.started).toLocaleString()}</span>
              <span className="counts">
                {SEVERITIES.map((s) => (
                  <span key={s} className={`badge ${s}`}>
                    {run.counts[s]} {s}
                  </span>
                ))}
                {run.incomplete && (
                  <span className="badge incomplete">Incomplete</span>
                )}
              </span>
            </button>
          ))}
        </nav>
      </aside>
      <main>
        <NewRun onDone={load} />
        {selected && <RunView key={selected} id={selected} />}
      </main>
    </div>
  );
}
