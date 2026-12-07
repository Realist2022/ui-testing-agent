import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import type { Run, RunSummary } from "./types";

const runs: RunSummary[] = [
  {
    id: "snap/run2",
    site: "Snap",
    url: "http://snap.test",
    started: "2026-01-02T10:00:00",
    counts: { high: 1, medium: 0, low: 1 },
  },
  {
    id: "snap/run1",
    site: "Snap",
    url: "http://snap.test",
    started: "2026-01-01T10:00:00",
    counts: { high: 0, medium: 0, low: 0 },
  },
];

const run: Run = {
  site: "Snap",
  url: "http://snap.test",
  started: "2026-01-02T10:00:00",
  summaries: { "/": "The home page works." },
  skipped: ["GUEST_LINK: set it"],
  findings: [
    {
      page: "/",
      device: "desktop",
      severity: "high",
      title: "Broken links",
      detail:
        "- `http://snap.test/terms (HTTP 404)`\n- `http://snap.test/privacy (HTTP 404)`",
      fix: "Point these links at pages that exist.",
      source: "check",
    },
    {
      page: "/",
      device: "phone",
      severity: "high",
      title: "Broken links",
      detail:
        "- `http://snap.test/terms (HTTP 404)`\n- `http://snap.test/privacy (HTTP 404)`",
      fix: "Point these links at pages that exist.",
      source: "check",
    },
    {
      page: "/",
      device: "phone",
      severity: "low",
      title: "Typo in the hero",
      detail: "It says recieve.",
      fix: "Spell it receive.",
      source: "agent",
    },
  ],
  screenshots: ["home-desktop.png"],
};

function stubApi(answers: Record<string, unknown>) {
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) =>
      Promise.resolve(
        url in answers
          ? new Response(JSON.stringify(answers[url]))
          : new Response("{}", { status: 404 }),
      ),
    ),
  );
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the newest run's findings, merged across devices", async () => {
  stubApi({
    "/api/runs": runs,
    "/api/runs/snap/run2": run,
    "/api/runs/snap/run1": { ...run, findings: [] },
  });
  render(<App />);
  expect(await screen.findByText("Typo in the hero")).toBeDefined();
  expect(
    screen.getByText("/ on desktop, phone (automatic check)"),
  ).toBeDefined();
  expect(screen.getByText("http://snap.test/terms (HTTP 404)")).toBeDefined();
  expect(screen.getByText("It says recieve.")).toBeDefined();
  expect(screen.getByAltText("Screenshot of home-desktop")).toBeDefined();
  expect(screen.getByText("Not tested: GUEST_LINK: set it")).toBeDefined();

  fireEvent.change(screen.getByLabelText("Show"), { target: { value: "low" } });
  expect(screen.queryByText("Broken links")).toBeNull();

  const olderRun = screen.getAllByRole("button", { name: /Snap/ })[1];
  fireEvent.click(olderRun);
  expect(await screen.findByText("Nothing to fix.")).toBeDefined();
});

it("says when there are no runs yet", async () => {
  stubApi({ "/api/runs": [] });
  render(<App />);
  expect(await screen.findByText(/No runs yet/)).toBeDefined();
});

it("says when the backend is down", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  render(<App />);
  expect(await screen.findByText(/The backend isn't running/)).toBeDefined();
});
