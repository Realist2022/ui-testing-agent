# Status

Built:

- `agent/`: the automatic checks and the AI pass on desktop and phone, in Chromium, Firefox or
  WebKit, with write blocking, screenshots, and a report in Markdown and JSON for each run,
  including its duration, tokens and OpenRouter cost, with private links masked everywhere but
  the browser
- the dead button check: on desktop and phone, each page's buttons are clicked, up to 20 a page,
  and the ones that do nothing are reported. No AI. Skipped with `--allow-writes`
- `agent/labels.py`: rechecks one button against what the user says it should do, judged by the AI
- `backend/`: `GET /api/health`, `GET /api/runs`, `GET /api/runs/{site}/{run}` (with the
  findings new since the site's previous run, and a fix prompt on each finding), the run's high
  findings as one prompt at `.../fix-prompt`, and each run's screenshots; `POST /api/runs` and
  `GET /api/jobs/{job_id}` to start and follow a run; `POST /api/runs/{site}/{run}/labels` to
  recheck a button; dismissing and restoring a finding
- `dashboard/`: a form to test a URL in a chosen browser, the list of runs, each page's buttons on
  a picture of it and in a numbered list, with the dead ones marked and a box to say what one
  should do, and each run's metric cards, summaries, findings (filtered by severity, with
  dismissing) and screenshots; what a run couldn't finish testing, with what to do about it, and
  an "Incomplete" label on that run in the list;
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

- What a button should do is saved with its run, not carried to the next one. Buttons inside closed
  menus, iframes and shadow DOM aren't found, and `report.md` doesn't include rechecks.
- Firefox and WebKit haven't run in the cloud sandbox, which can't download them; run
  `uv run playwright install firefox webkit` on your own computer first.
- Pages behind a sign-in, such as the My SnapShare dashboard.
- The AI pass hasn't been run against a real model in the cloud sandbox, which can't reach
  OpenRouter; run `uv run -m agent.evals` on your own computer to score it.
