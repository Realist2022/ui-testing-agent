import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { Buttons } from "./Buttons";
import type { ButtonMap, LabelResult, PageButton } from "./types";

const box = { x: 10, y: 20, w: 30, h: 5, nth: 0 };
const start: PageButton = {
  kind: "link",
  name: "Start",
  status: "dead",
  happened: "Nothing.",
  ...box,
};
const icon: PageButton = {
  kind: "button",
  name: "",
  status: "skipped",
  happened: "",
  ...box,
};

function map(page: string, device: ButtonMap["device"]): ButtonMap {
  return {
    page,
    device,
    picture: `buttons-${device}.jpg`,
    width: 412,
    height: 3000,
    buttons: [start, icon],
  };
}

const maps = [map("/", "desktop"), map("/", "phone"), map("/about", "phone")];
const issue: LabelResult = {
  page: "/",
  device: "phone",
  kind: "link",
  name: "Start",
  nth: 0,
  expected: "Open the sign-up form",
  status: "issue",
  happened: "Nothing.",
  note: "The link goes nowhere.",
  finding_id: "abc",
};

const scrollIntoView = vi.fn();
Element.prototype.scrollIntoView = scrollIntoView;

function show(labels: LabelResult[] = []) {
  const onChecked = vi.fn();
  render(
    <Buttons
      runId="snap/run1"
      maps={maps}
      labels={labels}
      onChecked={onChecked}
    />,
  );
  return onChecked;
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("marks dead buttons, and checks one against what it should do", async () => {
  const fetch = vi.fn((url: string, init?: RequestInit) =>
    Promise.resolve(
      new Response(JSON.stringify({ url, sent: Boolean(init?.body) })),
    ),
  );
  vi.stubGlobal("fetch", fetch);
  const onChecked = show();
  expect(screen.getByText("1 of 2 did nothing")).toBeDefined();
  const dead = screen.getByRole("button", {
    name: "1: Start, link, does nothing",
  });
  expect(dead.className).toBe("box dead");
  expect(dead.style.left).toBe("10%");
  fireEvent.click(dead);
  expect(dead.getAttribute("aria-pressed")).toBe("true");
  const check = screen.getByRole("button", { name: "Check this button" });
  expect(check.hasAttribute("disabled")).toBe(true);
  fireEvent.change(screen.getByLabelText("What should it do?"), {
    target: { value: " Open the sign-up form " },
  });
  fireEvent.click(check);
  await vi.waitFor(() => {
    expect(onChecked).toHaveBeenCalled();
  });
  const [url, init] = fetch.mock.calls[0];
  expect(url).toBe("/api/runs/snap/run1/labels");
  expect(JSON.parse(init?.body as string)).toEqual({
    page: "/",
    device: "phone",
    kind: "link",
    name: "Start",
    nth: 0,
    expected: "Open the sign-up form",
  });
});

it("lists the buttons by their numbers, linked to the picture", () => {
  show();
  const list = screen.getByRole("list", { name: "Buttons on this page" });
  const rows = within(list).getAllByRole("button");
  expect(rows.map((row) => row.textContent)).toEqual([
    "1StartDoes nothing",
    "2(no name)Not clicked",
  ]);
  fireEvent.click(rows[0]);
  const box = screen.getByRole("button", { name: /^1: Start/ });
  expect(box.getAttribute("aria-pressed")).toBe("true");
  expect(scrollIntoView.mock.contexts).toContain(box);
  expect(within(list).getByLabelText("What should it do?")).toBeDefined();
  fireEvent.click(screen.getByRole("button", { name: /^2: / }));
  expect(rows[0].getAttribute("aria-expanded")).toBe("false");
  expect(rows[1].getAttribute("aria-expanded")).toBe("true");
});

it("switches page and screen, and explains a button it didn't click", () => {
  show();
  fireEvent.change(screen.getByLabelText("Page"), {
    target: { value: "/about" },
  });
  expect(screen.getByAltText("/about on a phone screen")).toBeDefined();
  fireEvent.click(
    screen.getByRole("button", { name: "2: (no name), button, not clicked" }),
  );
  expect(screen.getByText(/Not clicked in this run/)).toBeDefined();
  fireEvent.click(screen.getByLabelText("Desktop"));
  expect(screen.queryByLabelText("What should it do?")).toBeNull();
  expect(screen.queryByRole("img")).toBeNull();
});

it("shows earlier checks and links an issue to its fix prompt", () => {
  show([issue, { ...issue, name: "", status: "unsure", finding_id: "" }]);
  expect(screen.getByText("Issue")).toBeDefined();
  expect(screen.getByText("Not sure")).toBeDefined();
  const links = screen.getAllByText("Go to the fix prompt");
  expect(links.map((l) => l.getAttribute("href"))).toEqual(["#finding-abc"]);
  fireEvent.click(screen.getByRole("button", { name: /^1: Start/ }));
  const area = screen.getByLabelText("What should it do?");
  expect((area as HTMLTextAreaElement).value).toBe("Open the sign-up form");
});

it("says when a button couldn't be checked", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.resolve(new Response("{}", { status: 502 }))),
  );
  show([issue]);
  fireEvent.click(screen.getByRole("button", { name: /^1: Start/ }));
  fireEvent.click(screen.getByRole("button", { name: "Check this button" }));
  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain("couldn't be checked");
});
