# Plan: runs from the dashboard, more browsers and run metrics

From a review of the project by Gemini, trimmed to what fits the spec. Start a test from the
dashboard by pasting a URL, test in Firefox and WebKit as well as Chromium, record what each run
cost and how long it took, and let a person dismiss a false positive so the dashboard can show how
often each kind of check is wrong.

## Approach

- **A URL is a site.** `uv run -m agent https://example.com` builds a config in memory (name from
  the host, the home page with a general goal), so the dashboard and the CLI start runs the same
  way and `data/sites/` stays the place for real configs.
- **The backend starts the CLI, it doesn't run the browser.** `POST /api/runs` starts
  `uv run -m agent ...` as a child process and keeps a job in memory. The agent's code doesn't
  change to support the dashboard, and a run started either way gives the same report.
- **Pick the browser, no guessing.** `--browser chromium|firefox|webkit|all`, chromium by default.
  Desktop and phone are still both tested in each. Gemini's "auto" mode, which reads the page to
  guess the riskiest browser, is left out: the guess can't be checked, and `all` covers it.
- **Writes stay blocked.** Private and loopback addresses are not blocked: the evals run on
  127.0.0.1 and `--url http://localhost:3000` is how a local copy is tested. The backend only
  listens on localhost, so only the person at the computer can start a run.
- **Cost comes from OpenRouter, not a price table.** Token counts come from each model reply;
  the cost is what OpenRouter reports for it, and blank when it reports none.
- **Gemini's edge cases.** A pasted URL is named after its host without `www.`, with the port
  kept as `localhost-3000` in folder names, and a URL with the same address as a config in
  `data/sites/` uses that config, so its runs are compared with the CLI's. With several browsers,
  one that fails to start or times out on a page is noted under "Not tested" and the others'
  findings and screenshots are kept.
- **The AI pass runs in the first browser only**, so `--browser all` doesn't triple the cost.
- **Findings get a stable id**, a short hash of page, title, detail and source, so a dismissal
  survives re-rendering and "new since the last run" can compare runs.

## Phase 1: Firefox and WebKit

`--browser` on the CLI. `Session` launches the chosen engine; phone uses Pixel 7 in Chromium,
iPhone 15 in WebKit, and a phone-sized window in Firefox, which can't emulate a touch device. Each
finding and screenshot records its browser.

- [x] `--browser firefox` launches Firefox and names screenshots `home-phone-firefox.png`
      (checked with a stub; the sandbox can't download Firefox, so run it once on your computer)
- [x] `--browser all` tests each page in three browsers, and a finding seen in all three is listed
      once with its browsers
- [x] Without `--browser`, runs and reports are as before, and old `report.json` files still load
- [x] Tests for engine and device choice; `uv run playwright install firefox webkit` in the setup
      guide

## Phase 2: a URL as the site

- [x] `uv run -m agent https://example.com --checks-only` tests the home page and names the run
      after the host (checked against the eval site on 127.0.0.1:8765)
- [x] `uv run -m agent snapshare` and a path to a `.json` config work as before
- [x] Tests for the in-memory config

## Phase 3: run metrics in report.json

Add `duration_seconds`, `tokens` (input and output), `estimated_cost_usd`, `browsers`,
`dismissed_finding_ids` (empty) and an `id` on each finding.

- [x] A stub model reporting usage gives the summed tokens and cost in `report.json`, with a test
- [x] A `--checks-only` run has zero tokens and a cost of 0
- [x] The Markdown report shows duration and cost under the counts

## Phase 4: the backend

- `POST /api/runs` with `{ url, browser, checks_only }` starts a run and returns a job id
- `GET /api/jobs/{job_id}` returns `running`, `done` with the run id, or `failed` with the last
  lines of output
- `POST /api/runs/{site}/{run}/findings/{finding_id}/dismiss` and `.../restore` update
  `dismissed_finding_ids` in `report.json`
- `GET /api/runs/{site}/{run}` adds `new_finding_ids`: findings not in the site's previous run

- [x] Each operation has a test, with the child process stubbed so no browser starts
- [x] A URL that isn't http or https is refused with 422
- [x] Dismissing an unknown finding id gives 404

## Phase 5: the dashboard

- A form at the top: URL, browser pills (Chromium, Firefox, WebKit, All), "Checks only", and
  "Test". While a job runs it shows "Testing..."; when done it opens the new run.
- Four cards on each run: **Findings** (automatic checks and AI, counted apart), **New since last
  run**, **Dismissed as false positives** (for checks and AI apart, which shows which side is less
  accurate), and **Cost and time**.
- "Dismiss false positive" on each finding, and "Restore" on a dismissed one. Dismissed findings
  are hidden unless "Show dismissed" is ticked.

- [x] vitest for the form, the cards and dismissing, with `fetch` stubbed
- [x] An e2e test dismisses a finding on a sample run and sees the count change
- [x] Checked in the browser on desktop and phone widths, in the brand colours

## Phase 6: hand over

- [x] `npm run check` passes
- [x] `docs/STATUS.md`, `docs/SPEC.md` and the README list the new commands and the dashboard form
