import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, it } from "vitest";
import { Problems } from "./Problems";

afterEach(cleanup);

it.each([
  [
    "webkit: couldn't start (BrowserType.launch: Executable doesn't exist at C:\\webkit.exe)",
    "WebKit: It isn't installed on this computer. Run uv run playwright install webkit in the project folder",
  ],
  [
    "firefox: couldn't start (Permission denied)",
    "Firefox: The browser couldn't start (Permission denied). The other browsers' results still count.",
  ],
  [
    "/about in chromium: Page.goto: Timeout 30000ms exceeded.",
    "/about in Chromium: It took too long to respond, so its results may be incomplete.",
  ],
  [
    "/about in firefox: Page.goto: net::ERR_FAILED",
    "/about in Firefox: The test stopped partway (Page.goto: net::ERR_FAILED), so its results may be incomplete.",
  ],
  [
    "/ in chromium: the AI ran out of steps",
    "Home page in Chromium: The AI didn't finish checking this page. The rule-based tests still count.",
  ],
])("explains %s", (error, expected) => {
  render(<Problems errors={[error]} />);
  const details = screen.getByRole("group");
  expect(details.hasAttribute("open")).toBe(false);
  expect(details.textContent).toContain(expected);
});

it("names every problem in its title, and shows nothing without one", () => {
  const { rerender } = render(
    <Problems errors={["firefox: couldn't start (x)", "/ in webkit: y"]} />,
  );
  expect(
    screen.getByText("Not fully tested: Firefox, Home page in WebKit"),
  ).toBeDefined();
  rerender(<Problems errors={[]} />);
  expect(screen.queryByRole("group")).toBeNull();
});
