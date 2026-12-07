# Status

Built:

- `agent/`: the automatic checks and the AI pass on desktop and phone, with write blocking,
  screenshots, and a report in Markdown and JSON for each run
- `backend/`: `GET /api/health`, `GET /api/runs`, `GET /api/runs/{site}/{run}` and each run's
  screenshots
- `dashboard/`: the list of runs, and each run's summaries, findings (filtered by severity) and
  screenshots
- `e2e/`: one test of the dashboard
- `data/sites/`: My SnapShare and an example site
- `data/evals/`: a test site with planted problems, scored by `uv run -m agent.evals`

## Commands

| Command | What it does |
| --- | --- |
| `uv run -m agent snapshare` | Tests every page of a site |
| `uv run -m agent snapshare /about` | Tests one page |
| `uv run -m agent snapshare --checks-only` | Automatic checks only, no AI |
| `uv run -m agent snapshare --url http://localhost:3000` | Tests another copy of the site |
| `uv run -m agent.evals` | Scores the AI on the planted problems |
| `npm run dev` | Starts the backend and the dashboard |
| `npm run check` | Runs every check |

## Not yet

- Pages behind a sign-in, such as the My SnapShare dashboard.
- The AI pass hasn't been run against a real model in the cloud sandbox, which can't reach
  OpenRouter; run `uv run -m agent.evals` on your own computer to score it.
