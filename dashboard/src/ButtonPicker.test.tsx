import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { MAX_LABELS } from "./ButtonPicker";
import { LabelResults } from "./LabelResults";
import { NewRun } from "./NewRun";
import type { LabelResult, PageButton, PageMap } from "./types";

const box = { x: 10, y: 20, w: 30, h: 5 };
const buttons: PageButton[] = [
  { kind: "button", name: "Buy", nth: 0, ...box },
  { kind: "button", name: "Buy", nth: 1, ...box },
  ...["A", "B", "C", "D"].map((name): PageButton => ({
    kind: "link",
    name,
    nth: 0,
    ...box,
  })),
];
const map: PageMap = {
  id: "map1",
  devices: {
    phone: { width: 412, height: 3000, buttons },
    desktop: {
      width: 1280,
      height: 2000,
      buttons: [{ kind: "link", name: "", nth: 0, ...box }],
    },
  },
};

function stubFetch(pageMap: PageMap | null) {
  const fetch = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(
    (url) => {
      const answers: Record<string, unknown> = {
        "/api/page-maps": pageMap,
        "/api/runs": { job_id: "job1" },
        "/api/jobs/job1": { status: "failed", output: "" },
      };
      const answer = answers[url];
      return Promise.resolve(
        new Response(JSON.stringify(answer), {
          status: answer ? 200 : 502,
        }),
      );
    },
  );
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

async function openPicker() {
  render(<NewRun onDone={vi.fn()} />);
  const take = screen.getByRole("button", { name: "Take a picture" });
  expect(take.hasAttribute("disabled")).toBe(true);
  fireEvent.change(screen.getByLabelText("Site to test"), {
    target: { value: "http://x.test" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Take a picture" }));
  await vi.waitFor(() => {
    expect(screen.queryByText("Opening the page…")).toBeNull();
  });
}

function add(name: string, expected: string) {
  fireEvent.click(screen.getByRole("button", { name }));
  fireEvent.change(screen.getByRole("textbox", { name: /What should/ }), {
    target: { value: expected },
  });
  fireEvent.click(screen.getByRole("button", { name: /^(Add|Save)$/ }));
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("labels buttons, tells repeats apart and sends them with the run", async () => {
  const fetch = stubFetch(map);
  await openPicker();
  expect(screen.getByAltText("The page on a phone screen")).toBeDefined();
  const second = screen.getByRole("button", { name: "2: Buy, button" });
  expect(second.style.left).toBe("10%");
  add("2: Buy, button", " Open the shop ");
  expect(second.getAttribute("aria-pressed")).toBe("true");
  add("2: Buy, button", "Open the cart");
  add("3: A, link", "Go to A");
  const picked = screen.getByRole("list", { name: "Buttons to check" });
  expect(within(picked).getAllByRole("listitem")).toHaveLength(2);
  fireEvent.click(within(picked).getAllByText("Remove")[1]);

  fireEvent.click(screen.getByLabelText("Desktop"));
  add("1: (no name), link", "Go home");
  fireEvent.click(screen.getByRole("button", { name: "Test" }));
  await screen.findByText("The run failed.");
  const body = fetch.mock.calls.find(([url]) => url === "/api/runs")?.[1]?.body;
  expect(JSON.parse(body as string)).toEqual({
    url: "http://x.test",
    browser: "chromium",
    checks_only: false,
    labels: [
      {
        device: "phone",
        kind: "button",
        name: "Buy",
        nth: 1,
        expected: "Open the cart",
      },
      {
        device: "desktop",
        kind: "link",
        name: "",
        nth: 0,
        expected: "Go home",
      },
    ],
  });
});

it("stops at the limit, and a new address clears the picks", async () => {
  stubFetch(map);
  await openPicker();
  buttons.slice(0, MAX_LABELS).forEach((b, i) => {
    add(`${String(i + 1)}: ${b.name}, ${b.kind}`, "Work");
  });
  fireEvent.click(screen.getByRole("button", { name: "6: D, link" }));
  expect(screen.getByText(/Remove one to pick another/)).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: "1: Buy, button" }));
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  expect(screen.queryByRole("textbox", { name: /What should/ })).toBeNull();
  fireEvent.change(screen.getByLabelText("Site to test"), {
    target: { value: "http://y.test" },
  });
  expect(screen.queryByRole("list", { name: "Buttons to check" })).toBeNull();
});

it("says when the page can't be opened", async () => {
  stubFetch(null);
  await openPicker();
  expect(await screen.findByText(/couldn't be opened/)).toBeDefined();
});

it("shows each button's result and links an issue to its fix prompt", () => {
  const result: LabelResult = {
    device: "phone",
    kind: "link",
    name: "Start",
    expected: "Open the sign-up form",
    status: "issue",
    happened: "Nothing.",
    note: "The link goes nowhere.",
    finding_id: "abc",
  };
  render(
    <LabelResults
      results={[
        result,
        { ...result, name: "", status: "unsure", happened: "", finding_id: "" },
      ]}
    />,
  );
  expect(screen.getByText("Issue")).toBeDefined();
  expect(screen.getByText("Not sure")).toBeDefined();
  const links = screen.getAllByText("Go to the fix prompt");
  expect(links.map((l) => l.getAttribute("href"))).toEqual(["#finding-abc"]);
});
