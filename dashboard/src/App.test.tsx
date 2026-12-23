import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { COPIED_MS, TOOLS } from "./clipboard";
import { POLL_MS } from "./NewRun";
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
      id: "broken",
      page: "/",
      device: "desktop",
      severity: "high",
      title: "Broken links",
      detail:
        "- `http://snap.test/terms (HTTP 404)`\n- `http://snap.test/privacy (HTTP 404)`",
      fix: "Point these links at pages that exist.",
      source: "check",
      fix_prompt: "# Fix: Broken links",
    },
    {
      id: "broken",
      page: "/",
      device: "phone",
      browser: "firefox",
      severity: "high",
      title: "Broken links",
      detail:
        "- `http://snap.test/terms (HTTP 404)`\n- `http://snap.test/privacy (HTTP 404)`",
      fix: "Point these links at pages that exist.",
      source: "check",
      fix_prompt: "# Fix: Broken links",
    },
    {
      id: "typo",
      page: "/",
      device: "phone",
      severity: "low",
      title: "Typo in the hero",
      detail: "It says recieve.",
      fix: "Spell it receive.",
      source: "agent",
      fix_prompt: "# Fix: Typo in the hero",
    },
  ],
  screenshots: ["home-desktop.png"],
  dismissed_finding_ids: [],
  new_finding_ids: ["typo"],
  duration_seconds: 42.4,
  estimated_cost_usd: 0.0123,
  errors: [
    "webkit: couldn't start (BrowserType.launch: Executable doesn't exist at C:\\webkit.exe)",
    "/about in chromium: Timeout: 30s",
  ],
};

const firstRun: Run = {
  ...run,
  findings: [],
  new_finding_ids: null,
  duration_seconds: undefined,
  estimated_cost_usd: undefined,
  errors: undefined,
};

function stubApi(answers: Record<string, unknown>) {
  const fetch = vi.fn((url: string, init?: RequestInit) => {
    const key = init?.method === "POST" ? `POST ${url}` : url;
    const answer = answers[key];
    if (answer === undefined)
      return Promise.resolve(new Response("{}", { status: 404 }));
    return Promise.resolve(
      new Response(
        typeof answer === "string" ? answer : JSON.stringify(answer),
      ),
    );
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

function stubClipboard(writeText: Clipboard["writeText"] | undefined) {
  Object.defineProperty(navigator, "clipboard", {
    value: writeText ? { writeText } : undefined,
    configurable: true,
  });
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
  stubClipboard(undefined);
});

it("shows the newest run's findings, merged across devices", async () => {
  stubApi({
    "/api/runs": runs,
    "/api/runs/snap/run2": run,
    "/api/runs/snap/run1": firstRun,
  });
  render(<App />);
  expect(await screen.findByText("Typo in the hero")).toBeDefined();
  expect(
    screen.getByText(
      "/ on desktop, phone in chromium, firefox (automatic check)",
    ),
  ).toBeDefined();
  expect(
    screen.getByText("Couldn't test webkit, /about in chromium"),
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
  expect(screen.getByText("First run of this site")).toBeDefined();
  expect(screen.getByText("Not recorded")).toBeDefined();
});

it("keeps the page summaries closed until they're opened", async () => {
  stubApi({
    "/api/runs": runs,
    "/api/runs/snap/run2": run,
    "/api/runs/snap/run1": firstRun,
  });
  render(<App />);
  const title = await screen.findByText(/^Page summaries from the AI/);
  const details = title.closest("details");
  expect(details?.open).toBe(false);
  expect(details?.textContent).toContain(Object.values(run.summaries)[0]);
  expect(details?.textContent).not.toContain("Couldn't test");
  fireEvent.click(title);
  expect(details?.open).toBe(true);
});

it("folds away what couldn't be tested, with how to fix it", async () => {
  stubApi({ "/api/runs": runs, "/api/runs/snap/run2": run });
  render(<App />);
  const title = await screen.findByText(/^Couldn't test webkit/);
  const details = title.closest("details");
  expect(details?.open).toBe(false);
  expect(details?.textContent).toContain(
    "Run uv run playwright install webkit in the project folder",
  );
  expect(details?.textContent).toContain("/about in chromium: Timeout: 30s");
});

it("shows the run's metrics", async () => {
  stubApi({ "/api/runs": runs, "/api/runs/snap/run2": run });
  render(<App />);
  const findings = await screen.findByRole("region", { name: "Findings" });
  expect(findings.textContent).toBe(
    "Findings1 from automatic checks1 from the AI",
  );
  const fresh = screen.getByRole("region", { name: "New since last run" });
  expect(fresh.textContent).toContain("1 new");
  const cost = screen.getByRole("region", { name: "Cost and time" });
  expect(cost.textContent).toContain("42 seconds$0.0123 for the AI");
  expect(screen.getAllByText("new", { selector: ".badge" })).toHaveLength(1);
});

it("dismisses a false positive and restores it", async () => {
  const fetch = stubApi({
    "/api/runs": runs,
    "/api/runs/snap/run2": run,
    "POST /api/runs/snap/run2/findings/typo/dismiss": ["typo"],
    "POST /api/runs/snap/run2/findings/typo/restore": [],
  });
  render(<App />);
  const typo = (await screen.findByText("Typo in the hero")).closest("article");
  if (!typo) throw new Error("no finding");
  fireEvent.click(within(typo).getByText("Dismiss false positive"));
  await vi.waitFor(() => {
    expect(screen.queryByText("Typo in the hero")).toBeNull();
  });
  expect(fetch).toHaveBeenCalledWith(
    "/api/runs/snap/run2/findings/typo/dismiss",
    expect.objectContaining({ method: "POST" }),
  );
  const dismissed = screen.getByRole("region", {
    name: "Dismissed as false positives",
  });
  expect(dismissed.textContent).toContain("AI: 1 of 1");

  fireEvent.click(screen.getByLabelText("Show dismissed"));
  fireEvent.click(await screen.findByText("Restore"));
  expect(await screen.findByText("Dismiss false positive")).toBeDefined();
  await vi.waitFor(() => {
    expect(dismissed.textContent).toContain("AI: 0 of 1");
  });
});

it("tests a new URL and opens its run", async () => {
  const fetch = stubApi({
    "/api/runs": runs,
    "/api/runs/snap/run2": run,
    "/api/runs/snap/run1": firstRun,
    "POST /api/runs": { job_id: "job1" },
    "/api/jobs/job1": { status: "done", run: "snap/run1" },
  });
  render(<App />);
  await screen.findByText("Typo in the hero");
  fireEvent.change(screen.getByLabelText("Site to test"), {
    target: { value: "http://localhost:3000" },
  });
  fireEvent.click(screen.getByLabelText("Firefox"));
  fireEvent.click(screen.getByLabelText("Checks only, no AI"));
  fireEvent.click(screen.getByRole("button", { name: "Test" }));
  expect(await screen.findByText("First run of this site")).toBeDefined();
  expect(fetch).toHaveBeenCalledWith(
    "/api/runs",
    expect.objectContaining({
      body: JSON.stringify({
        url: "http://localhost:3000",
        browser: "firefox",
        checks_only: true,
      }),
    }),
  );
});

it("shows why a run failed", async () => {
  stubApi({
    "/api/runs": [],
    "POST /api/runs": { job_id: "job1" },
    "/api/jobs/job1": { status: "failed", output: "Traceback: boom" },
  });
  render(<App />);
  fireEvent.change(screen.getByLabelText("Site to test"), {
    target: { value: "http://x.test" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Test" }));
  expect(await screen.findByText("Traceback: boom")).toBeDefined();
});

it("keeps checking while a run is going", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  let polls = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn((url: string) => {
      if (url === "/api/jobs/job1") polls += 1;
      const answers: Record<string, unknown> = {
        "/api/runs": [],
        "/api/jobs/job1": {
          status: polls > 1 ? "failed" : "running",
          output: "x",
        },
      };
      return Promise.resolve(
        new Response(JSON.stringify(answers[url] ?? { job_id: "job1" })),
      );
    }),
  );
  render(<App />);
  fireEvent.change(screen.getByLabelText("Site to test"), {
    target: { value: "http://x.test" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Test" }));
  expect(await screen.findByText("Testing…")).toBeDefined();
  await vi.advanceTimersByTimeAsync(POLL_MS);
  expect(await screen.findByText("The run failed.")).toBeDefined();
  vi.useRealTimers();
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

async function findingCard(title: string) {
  const card = (await screen.findByText(title)).closest("article");
  if (!card) throw new Error(`no finding ${title}`);
  return card;
}

it("copies one finding's fix prompt and says so for 2 seconds", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const writeText = vi.fn(() => Promise.resolve());
  stubClipboard(writeText);
  stubApi({ "/api/runs": runs, "/api/runs/snap/run2": run });
  render(<App />);
  const typo = await findingCard("Typo in the hero");
  fireEvent.click(within(typo).getByText("Copy fix prompt"));
  expect(await within(typo).findByText("Copied")).toBeDefined();
  expect(writeText).toHaveBeenCalledWith("# Fix: Typo in the hero");
  await vi.advanceTimersByTimeAsync(COPIED_MS);
  await vi.waitFor(() => {
    expect(within(typo).getByText("Copy fix prompt")).toBeDefined();
  });
});

it("copies all high fixes with the chosen tool's guidance", async () => {
  const writeText = vi.fn(() => Promise.resolve());
  stubClipboard(writeText);
  stubApi({
    "/api/runs": runs,
    "/api/runs/snap/run2": run,
    "/api/runs/snap/run2/fix-prompt": "# Fix 1 high-severity problem on Snap",
    "POST /api/runs/snap/run2/findings/broken/dismiss": ["broken"],
  });
  render(<App />);
  await screen.findByText("Typo in the hero");
  fireEvent.change(screen.getByLabelText("Prompt for"), {
    target: { value: "code" },
  });
  fireEvent.click(screen.getByText("Copy all high fixes"));
  expect(await screen.findByText("Copied")).toBeDefined();
  expect(writeText).toHaveBeenCalledWith(
    `${TOOLS.code.guidance}\n\n# Fix 1 high-severity problem on Snap`,
  );

  fireEvent.change(screen.getByLabelText("Prompt for"), {
    target: { value: "builder" },
  });
  const typo = await findingCard("Typo in the hero");
  fireEvent.click(within(typo).getByText("Copy fix prompt"));
  await vi.waitFor(() => {
    expect(writeText).toHaveBeenLastCalledWith(
      `${TOOLS.builder.guidance}\n\n# Fix: Typo in the hero`,
    );
  });

  const broken = await findingCard("Broken links");
  fireEvent.click(within(broken).getByText("Dismiss false positive"));
  const filters = screen.getByLabelText("Prompt for").closest("div");
  if (!filters) throw new Error("no filters");
  await vi.waitFor(() => {
    const all = within(filters).getByRole("button");
    expect(all.hasAttribute("disabled")).toBe(true);
  });
});

it.each([
  ["has no clipboard", undefined],
  ["refuses", vi.fn(() => Promise.reject(new Error("denied")))],
])(
  "shows the prompt to copy by hand when the browser %s",
  async (_, writeText) => {
    stubClipboard(writeText);
    stubApi({ "/api/runs": runs, "/api/runs/snap/run2": run });
    render(<App />);
    const typo = await findingCard("Typo in the hero");
    fireEvent.click(within(typo).getByText("Copy fix prompt"));
    const dialog = await screen.findByRole("dialog", {
      name: "Copy the prompt",
    });
    const area = within(dialog).getByRole("textbox");
    if (!(area instanceof HTMLTextAreaElement)) throw new Error("no textarea");
    expect(area.value).toBe("# Fix: Typo in the hero");
    expect([area.selectionStart, area.selectionEnd]).toEqual([
      0,
      area.value.length,
    ]);
    expect(within(typo).queryByText("Copied")).toBeNull();
    fireEvent.click(within(dialog).getByText("Close"));
    expect(screen.queryByRole("dialog")).toBeNull();
  },
);
