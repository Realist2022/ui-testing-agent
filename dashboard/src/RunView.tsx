import { type ReactNode, useEffect, useState } from "react";
import { type Tool, TOOLS, withGuidance } from "./clipboard";
import { CopyButton, ManualCopy } from "./Copy";
import { Buttons } from "./Buttons";
import {
  type Finding,
  getJson,
  getText,
  postJson,
  type Run,
  SEVERITIES,
  type Severity,
} from "./types";

interface Group {
  finding: Finding;
  devices: string[];
  browsers: string[];
}

function merged(findings: Finding[]): Group[] {
  const groups = new Map<string, Group>();
  for (const f of findings) {
    const group = groups.get(f.id) ?? { finding: f, devices: [], browsers: [] };
    if (!group.devices.includes(f.device)) group.devices.push(f.device);
    const browser = f.browser ?? "chromium";
    if (!group.browsers.includes(browser)) group.browsers.push(browser);
    groups.set(f.id, group);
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

function Card({
  title,
  children,
}: Readonly<{ title: string; children: ReactNode }>) {
  return (
    <section className="card" aria-label={title}>
      <h3>{title}</h3>
      {children}
    </section>
  );
}

function Metrics({ run, groups }: Readonly<{ run: Run; groups: Group[] }>) {
  const dismissed = new Set(run.dismissed_finding_ids);
  const count = (source: Finding["source"], wasDismissed: boolean) =>
    groups.filter(
      (g) =>
        g.finding.source === source &&
        dismissed.has(g.finding.id) === wasDismissed,
    ).length;
  const of = (source: Finding["source"]) =>
    `${String(count(source, true))} of ${String(count(source, true) + count(source, false))}`;
  const cost = run.estimated_cost_usd;
  return (
    <div className="cards">
      <Card title="Findings">
        <p>
          <strong>{count("check", false)}</strong> from automatic checks
        </p>
        <p>
          <strong>{count("agent", false)}</strong> from the AI
        </p>
      </Card>
      <Card title="New since last run">
        {run.new_finding_ids === null ? (
          <p>First run of this site</p>
        ) : (
          <p>
            <strong>{run.new_finding_ids.length}</strong> new
          </p>
        )}
      </Card>
      <Card title="Dismissed as false positives">
        <p>Automatic checks: {of("check")}</p>
        <p>AI: {of("agent")}</p>
      </Card>
      <Card title="Cost and time">
        {run.duration_seconds === undefined ? (
          <p>Not recorded</p>
        ) : (
          <>
            <p>{Math.round(run.duration_seconds)} seconds</p>
            <p>{cost ? `$${cost.toFixed(4)} for the AI` : "No AI cost"}</p>
          </>
        )}
      </Card>
    </div>
  );
}

/** What the AI wrote about each page, closed until it's wanted. */
function Summaries({ summaries }: Readonly<{ summaries: Run["summaries"] }>) {
  const pages = Object.entries(summaries);
  if (pages.length === 0) return null;
  return (
    <details className="fold">
      <summary>Page summaries from the AI ({pages.length})</summary>
      {pages.map(([page, text]) => (
        <p key={page}>
          <strong>{page}</strong>: {text}
        </p>
      ))}
    </details>
  );
}

/** What the run couldn't test. The title names each one, so it can't be missed while closed. */
function Problems({ errors }: Readonly<{ errors: string[] }>) {
  if (errors.length === 0) return null;
  const problems = errors.map((error) => {
    const [name, ...reason] = error.split(": ");
    return { name, reason: reason.join(": ") };
  });
  return (
    <details className="fold problems">
      <summary>Couldn't test {problems.map((p) => p.name).join(", ")}</summary>
      {problems.map(({ name, reason }) => (
        <p key={name + reason}>
          <strong>{name}</strong>:{" "}
          {reason.includes("Executable doesn't exist") ? (
            <>
              not installed on this computer. Run{" "}
              <code>uv run playwright install {name}</code> in the project
              folder, then test again.
            </>
          ) : (
            reason
          )}
        </p>
      ))}
    </details>
  );
}

export function RunView({ id }: Readonly<{ id: string }>) {
  const [run, setRun] = useState<Run | null>(null);
  const [severity, setSeverity] = useState<Severity | "all">("all");
  const [showDismissed, setShowDismissed] = useState(false);
  const [tool, setTool] = useState<Tool>("universal");
  const [manual, setManual] = useState<string | null>(null);

  useEffect(() => {
    void getJson<Run>(`/api/runs/${id}`).then(setRun);
  }, [id]);

  if (!run) return <p>Loading…</p>;
  const all = merged(run.findings);
  const dismissed = new Set(run.dismissed_finding_ids);
  const fresh = new Set(run.new_finding_ids ?? []);
  const groups = all.filter(
    ({ finding }) =>
      (severity === "all" || finding.severity === severity) &&
      (showDismissed || !dismissed.has(finding.id)),
  );
  groups.sort(
    (a, b) =>
      SEVERITIES.indexOf(a.finding.severity) -
      SEVERITIES.indexOf(b.finding.severity),
  );
  const manyBrowsers = new Set(all.flatMap((g) => g.browsers)).size > 1;
  const highLeft = all.some(
    ({ finding }) => finding.severity === "high" && !dismissed.has(finding.id),
  );

  async function toggle(finding: Finding) {
    if (!run) return;
    const action = dismissed.has(finding.id) ? "restore" : "dismiss";
    const ids = await postJson<string[]>(
      `/api/runs/${id}/findings/${finding.id}/${action}`,
    );
    setRun({ ...run, dismissed_finding_ids: ids });
  }

  return (
    <>
      <section className="panel">
        <h2>{run.site}</h2>
        <p>
          <a href={run.url}>{run.url}</a>, tested{" "}
          {new Date(run.started).toLocaleString()}
        </p>
        <Metrics run={run} groups={all} />
        <Summaries summaries={run.summaries} />
        {run.skipped.length > 0 && <p>Not tested: {run.skipped.join("; ")}</p>}
        <Problems errors={run.errors ?? []} />
      </section>

      <Buttons
        runId={id}
        maps={run.buttons ?? []}
        labels={run.labels ?? []}
        onChecked={setRun}
      />

      <section className="panel">
        <h2>What to fix</h2>
        <div className="filters">
          <label>
            Prompt for{" "}
            <select
              value={tool}
              onChange={(e) => {
                setTool(e.target.value as Tool);
              }}
            >
              {Object.entries(TOOLS).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <CopyButton
            label="Copy all high fixes"
            disabled={!highLeft}
            getText={async () =>
              withGuidance(await getText(`/api/runs/${id}/fix-prompt`), tool)
            }
            onFallback={setManual}
          />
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
          <label>
            <input
              type="checkbox"
              checked={showDismissed}
              onChange={(e) => {
                setShowDismissed(e.target.checked);
              }}
            />{" "}
            Show dismissed
          </label>
        </div>
        {manual !== null && (
          <ManualCopy
            text={manual}
            onClose={() => {
              setManual(null);
            }}
          />
        )}
        {groups.length === 0 && <p>Nothing to fix.</p>}
        {groups.map(({ finding, devices, browsers }) => (
          <article
            key={finding.id}
            id={`finding-${finding.id}`}
            className={
              dismissed.has(finding.id) ? "finding dismissed" : "finding"
            }
          >
            <h3>
              <span className={`badge ${finding.severity}`}>
                {finding.severity}
              </span>{" "}
              {fresh.has(finding.id) && <span className="badge new">new</span>}{" "}
              {finding.title}
            </h3>
            <p className="meta">
              {finding.page} on {devices.join(", ")}
              {manyBrowsers && ` in ${browsers.join(", ")}`} (
              {finding.source === "agent" ? "agent" : "automatic check"})
            </p>
            <Detail text={finding.detail} />
            <p>
              <strong>Fix:</strong> {finding.fix}
            </p>
            <div className="actions">
              <CopyButton
                label="Copy fix prompt"
                getText={() =>
                  Promise.resolve(withGuidance(finding.fix_prompt, tool))
                }
                onFallback={setManual}
              />
              <button
                type="button"
                className="quiet"
                onClick={() => void toggle(finding)}
              >
                {dismissed.has(finding.id)
                  ? "Restore"
                  : "Dismiss false positive"}
              </button>
            </div>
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
