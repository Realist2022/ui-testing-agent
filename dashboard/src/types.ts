export type Severity = "high" | "medium" | "low";

export interface RunSummary {
  id: string;
  site: string;
  url: string;
  started: string;
  counts: Record<Severity, number>;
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

export interface Run {
  site: string;
  url: string;
  started: string;
  summaries: Record<string, string>;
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
