import type { LabelResult } from "./types";

const STATUS: Record<LabelResult["status"], string> = {
  pass: "Works",
  issue: "Issue",
  blocked: "Blocked for safety",
  unsure: "Not sure",
};

/** What happened to each button the user labelled before the run. */
export function LabelResults({
  results,
}: Readonly<{ results: LabelResult[] }>) {
  if (results.length === 0) return null;
  return (
    <section className="panel" aria-label="Your buttons">
      <h2>Your buttons</h2>
      {results.map((r, i) => (
        <article key={i} className="finding">
          <h3>
            <span className={`badge status-${r.status}`}>
              {STATUS[r.status]}
            </span>{" "}
            {r.name || "(no name)"}
          </h3>
          <p className="meta">
            {r.kind} on {r.device}
          </p>
          <p>
            <strong>Expected:</strong> {r.expected}
          </p>
          {r.happened && (
            <p>
              <strong>What happened:</strong> {r.happened}
            </p>
          )}
          {r.note && <p>{r.note}</p>}
          {r.finding_id && (
            <a href={`#finding-${r.finding_id}`}>Go to the fix prompt</a>
          )}
        </article>
      ))}
    </section>
  );
}
