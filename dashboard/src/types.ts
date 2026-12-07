export type Severity = "high" | "medium" | "low";

export interface RunSummary {
  id: string;
  site: string;
  url: string;
  started: string;
  counts: Record<Severity, number>;
}

export interface Finding {
  page: string;
  device: string;
  severity: Severity;
  title: string;
  detail: string;
  fix: string;
  source: "check" | "agent";
}

export interface Run {
  site: string;
  url: string;
  started: string;
  summaries: Record<string, string>;
  skipped: string[];
  findings: Finding[];
  screenshots: string[];
}

export const SEVERITIES: Severity[] = ["high", "medium", "low"];

export async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok)
    throw new Error(`${url} answered ${String(response.status)}`);
  return (await response.json()) as T;
}
