import { useEffect, useState } from "react";
import {
  type Finding,
  getJson,
  type Run,
  SEVERITIES,
  type Severity,
} from "./types";

function merged(
  findings: Finding[],
): { finding: Finding; devices: string[] }[] {
  const groups = new Map<string, { finding: Finding; devices: string[] }>();
  for (const f of findings) {
    const key = [f.page, f.severity, f.title, f.detail, f.fix, f.source].join(
      "|",
    );
    const group = groups.get(key) ?? { finding: f, devices: [] };
    if (!group.devices.includes(f.device)) group.devices.push(f.device);
    groups.set(key, group);
  }
  return [...groups.values()];
}

function Detail({ text }: Readonly<{ text: string }>) {
  const lines = text
    .split("\n")
    .map((line) => line.replace(/^- /, "").replaceAll("`", ""));
  if (lines.length === 1) return <p>{lines[0]}</p>;
  return (
    <ul>
      {lines.map((line, i) => (
        <li key={i}>{line}</li>
      ))}
    </ul>
  );
}

export function RunView({ id }: Readonly<{ id: string }>) {
  const [run, setRun] = useState<Run | null>(null);
  const [severity, setSeverity] = useState<Severity | "all">("all");

  useEffect(() => {
    void getJson<Run>(`/api/runs/${id}`).then(setRun);
  }, [id]);

  if (!run) return <p>Loading…</p>;
  const groups = merged(run.findings).filter(
    ({ finding }) => severity === "all" || finding.severity === severity,
  );
  groups.sort(
    (a, b) =>
      SEVERITIES.indexOf(a.finding.severity) -
      SEVERITIES.indexOf(b.finding.severity),
  );

  return (
    <>
      <section className="panel">
        <h2>{run.site}</h2>
        <p>
          <a href={run.url}>{run.url}</a>, tested{" "}
          {new Date(run.started).toLocaleString()}
        </p>
        {Object.entries(run.summaries).map(([page, text]) => (
          <p key={page}>
            <strong>{page}</strong>: {text}
          </p>
        ))}
        {run.skipped.length > 0 && <p>Not tested: {run.skipped.join("; ")}</p>}
      </section>

      <section className="panel">
        <h2>What to fix</h2>
        <label>
          Show{" "}
          <select
            value={severity}
            onChange={(e) => {
              setSeverity(e.target.value as Severity | "all");
            }}
          >
            <option value="all">all</option>
            {SEVERITIES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </label>
        {groups.length === 0 && <p>Nothing to fix.</p>}
        {groups.map(({ finding, devices }) => (
          <article
            key={[finding.page, finding.title, finding.detail].join("|")}
            className="finding"
          >
            <h3>
              <span className={`badge ${finding.severity}`}>
                {finding.severity}
              </span>{" "}
              {finding.title}
            </h3>
            <p className="meta">
              {finding.page} on {devices.join(", ")} (
              {finding.source === "agent" ? "agent" : "automatic check"})
            </p>
            <Detail text={finding.detail} />
            <p>
              <strong>Fix:</strong> {finding.fix}
            </p>
          </article>
        ))}
      </section>

      <section className="panel">
        <h2>Screenshots</h2>
        <div className="shots">
          {run.screenshots.map((name) => {
            const src = `/api/runs/${id}/screenshots/${name}`;
            return (
              <a key={name} href={src}>
                <img
                  src={src}
                  alt={`Screenshot of ${name.replace(".png", "")}`}
                />
                <span>{name.replace(".png", "")}</span>
              </a>
            );
          })}
        </div>
      </section>
    </>
  );
}
