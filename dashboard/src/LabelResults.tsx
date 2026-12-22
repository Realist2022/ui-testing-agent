import type { LabelResult } from "./types";

const STATUS: Record<LabelResult["status"], string> = {
  pass: "Works",
  issue: "Issue",
  blocked: "Blocked for safety",
  unsure: "Not sure",
};

/** What happened to each button the user labelled in a run. */
export function LabelResults({
  results,
}: Readonly<{ results: LabelResult[] }>) {
  if (results.length === 0) return null;
  return (
    <>
      <h3>What you asked to check</h3>
      {results.map((r, i) => (
        <article key={i} className="finding">
          <h4>
            <span className={`badge status-${r.status}`}>
              {STATUS[r.status]}
            </span>{" "}
            {r.name || "(no name)"}
          </h4>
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
    </>
  );
}
