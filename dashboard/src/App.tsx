import { useEffect, useState } from "react";
import { RunView } from "./RunView";
import { getJson, type RunSummary, SEVERITIES } from "./types";

export function App() {
  const [runs, setRuns] = useState<RunSummary[] | null>(null);
  const [error, setError] = useState(false);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    getJson<RunSummary[]>("/api/runs")
      .then((list) => {
        setRuns(list);
        setSelected(list[0]?.id ?? null);
      })
      .catch(() => {
        setError(true);
      });
  }, []);

  return (
    <div className="layout">
      <aside className="panel runs">
        <h1>UI testing agent</h1>
        {error && <p>The backend isn't running. Start it with npm run dev.</p>}
        {runs?.length === 0 && (
          <p>
            No runs yet. Run <code>uv run -m agent snapshare</code> to make one.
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
              </span>
            </button>
          ))}
        </nav>
      </aside>
      <main>{selected && <RunView id={selected} />}</main>
    </div>
  );
}
