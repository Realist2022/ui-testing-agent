# Status

Built:

- `agent/`: the automatic checks and the AI pass on desktop and phone, in Chromium, Firefox or
  WebKit, with write blocking, screenshots, and a report in Markdown and JSON for each run,
  including its duration, tokens and OpenRouter cost, with private links masked everywhere but
  the browser
- `agent/labels.py`: pictures a page and lists its buttons, then clicks the ones the user labelled
  and has the AI judge each against what they expect
- `backend/`: `GET /api/health`, `GET /api/runs`, `GET /api/runs/{site}/{run}` (with the
  findings new since the site's previous run, and a fix prompt on each finding), the run's high
  findings as one prompt at `.../fix-prompt`, and each run's screenshots; `POST /api/runs` and
  `GET /api/jobs/{job_id}` to start and follow a run; `POST /api/page-maps` and
  `GET /api/page-maps/{map_id}/{device}` to picture a page; dismissing and restoring a finding
- `dashboard/`: a form to test a URL in a chosen browser, with a picker to label up to 5 buttons
  with what they should do, the list of runs, and each run's results for those buttons,
  metric cards, summaries, findings (filtered by severity, with dismissing) and screenshots;
  "Copy fix prompt" on each finding and "Copy all high fixes", for Claude Code, Cursor, Lovable
  or Bolt
- `e2e/`: four tests of the dashboard
- `data/sites/`: My SnapShare and an example site
- `data/evals/`: a test site with planted problems, scored by `uv run -m agent.evals`

## Commands

| Command | What it does |
| --- | --- |
| `uv run -m agent snapshare` | Tests every page of a site |
| `uv run -m agent snapshare /about` | Tests one page |
| `uv run -m agent snapshare --checks-only` | Automatic checks only, no AI |
| `uv run -m agent snapshare --url http://localhost:3000` | Tests another copy of the site |
| `uv run -m agent https://example.com` | Tests a URL, with its config if one has that address |
| `uv run -m agent snapshare --browser all` | Tests in Chromium, Firefox and WebKit |
| `uv run -m agent.evals` | Scores the AI on the planted problems |
| `npm run dev` | Starts the backend and the dashboard |
| `npm run check` | Runs every check |

## Not yet

- Labelled buttons are for one run: they aren't saved, and only cover the page at the address
  typed. Buttons inside closed menus, iframes and shadow DOM can't be picked.
- Firefox and WebKit haven't run in the cloud sandbox, which can't download them; run
  `uv run playwright install firefox webkit` on your own computer first.
- Pages behind a sign-in, such as the My SnapShare dashboard.
- The AI pass hasn't been run against a real model in the cloud sandbox, which can't reach
  OpenRouter; run `uv run -m agent.evals` on your own computer to score it.
