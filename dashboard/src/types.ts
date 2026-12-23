export type Severity = "high" | "medium" | "low";

export interface RunSummary {
  id: string;
  site: string;
  url: string;
  started: string;
  counts: Record<Severity, number>;
  /** Whether a browser, page or the AI's check couldn't finish. */
  incomplete: boolean;
}

export interface Finding {
  id: string;
  page: string;
  device: string;
  browser?: string;
  severity: Severity;
  title: string;
  detail: string;
  fix: string;
  source: "check" | "agent";
  viewport?: string;
  element?: string;
  steps?: string;
  fix_prompt: string;
}

export type Device = "phone" | "desktop";

/** A button or link on a page, with its box as percentages of the page and what a click on it
 * did. Skipped ones are links to other pages, repeats, and ones that couldn't be clicked. */
export interface PageButton {
  kind: "button" | "link";
  name: string;
  nth: number;
  x: number;
  y: number;
  w: number;
  h: number;
  status: "dead" | "works" | "skipped";
  happened: string;
}

export interface ButtonMap {
  page: string;
  device: Device;
  picture: string;
  width: number;
  height: number;
  buttons: PageButton[];
}

/** A button the user picked, and what they expect it to do. */
export interface Label {
  page: string;
  device: Device;
  kind: PageButton["kind"];
  name: string;
  nth: number;
  expected: string;
}

export interface LabelResult extends Label {
  status: "pass" | "issue" | "blocked" | "unsure";
  happened: string;
  note: string;
  finding_id: string;
}

export interface Run {
  site: string;
  url: string;
  started: string;
  summaries: Record<string, string>;
  labels?: LabelResult[];
  buttons?: ButtonMap[];
  skipped: string[];
  errors?: string[];
  findings: Finding[];
  screenshots: string[];
  dismissed_finding_ids: string[];
  new_finding_ids: string[] | null;
  duration_seconds?: number;
  estimated_cost_usd?: number;
  tokens?: { input: number; output: number };
}

export type Job =
  | { status: "running" }
  | { status: "done"; run: string }
  | { status: "failed"; output: string };

export const SEVERITIES: Severity[] = ["high", "medium", "low"];

export async function getJson<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(url, init);
  if (!response.ok)
    throw new Error(`${url} answered ${String(response.status)}`);
  return (await response.json()) as T;
}

export async function getText(url: string): Promise<string> {
  const response = await fetch(url);
  if (!response.ok)
    throw new Error(`${url} answered ${String(response.status)}`);
  return response.text();
}

export function postJson<T>(url: string, body?: unknown): Promise<T> {
  return getJson<T>(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}
