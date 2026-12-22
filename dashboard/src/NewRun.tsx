import { type SyntheticEvent, useState } from "react";
import { ButtonPicker } from "./ButtonPicker";
import { getJson, type Job, type Label, postJson } from "./types";

const BROWSERS = [
  ["chromium", "Chromium"],
  ["firefox", "Firefox"],
  ["webkit", "WebKit"],
  ["all", "All"],
] as const;

export const POLL_MS = 2000;

export function NewRun({
  onDone,
}: Readonly<{ onDone: (runId: string) => void }>) {
  const [url, setUrl] = useState("");
  const [browser, setBrowser] = useState("chromium");
  const [checksOnly, setChecksOnly] = useState(false);
  const [labels, setLabels] = useState<Label[]>([]);
  const [state, setState] = useState<"idle" | "running" | "failed">("idle");
  const [output, setOutput] = useState("");

  async function follow(jobId: string) {
    const job = await getJson<Job>(`/api/jobs/${jobId}`);
    if (job.status === "running") {
      setTimeout(() => void follow(jobId), POLL_MS);
    } else if (job.status === "done") {
      setState("idle");
      onDone(job.run);
    } else {
      setState("failed");
      setOutput(job.output);
    }
  }

  async function start(e: SyntheticEvent) {
    e.preventDefault();
    setState("running");
    try {
      const { job_id } = await postJson<{ job_id: string }>("/api/runs", {
        url,
        browser,
        checks_only: checksOnly,
        labels,
      });
      await follow(job_id);
    } catch (error) {
      setState("failed");
      setOutput(String(error));
    }
  }

  return (
    <form className="panel new-run" onSubmit={(e) => void start(e)}>
      <label className="url">
        Site to test
        <input
          type="url"
          required
          placeholder="https://www.example.com"
          value={url}
          onChange={(e) => {
            setUrl(e.target.value);
            setLabels([]);
          }}
        />
      </label>
      <fieldset className="pills">
        <legend>Browser</legend>
        {BROWSERS.map(([value, label]) => (
          <label key={value} className="pill">
            <input
              type="radio"
              name="browser"
              value={value}
              checked={browser === value}
              onChange={() => {
                setBrowser(value);
              }}
            />
            {label}
          </label>
        ))}
      </fieldset>
      <label>
        <input
          type="checkbox"
          checked={checksOnly}
          onChange={(e) => {
            setChecksOnly(e.target.checked);
          }}
        />{" "}
        Checks only, no AI
      </label>
      <button type="submit" className="primary" disabled={state === "running"}>
        {state === "running" ? "Testing…" : "Test"}
      </button>
      <ButtonPicker url={url} labels={labels} onChange={setLabels} />
      {state === "failed" && (
        <div className="failed" role="alert">
          <p>The run failed.</p>
          <pre>{output}</pre>
        </div>
      )}
    </form>
  );
}
