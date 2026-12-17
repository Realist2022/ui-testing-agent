# UI testing agent

An AI agent that tests a website's UI in a real browser, on a desktop screen and a phone screen,
and tells you what to fix or change. Each site is a small config in `data/sites/`;
[My SnapShare](data/sites/snapshare.json) is the first.

![The dashboard](assets/dashboard.png)

Each page gets two passes:

1. **Automatic checks**, no AI and free: errors in the browser console, failed requests, broken
   links and images, sideways scrolling on phones, unlabelled form fields, buttons with no name,
   missing alt text, small tap targets, headings, titles and slow pages.
2. **The AI agent** (LangChain on OpenRouter) reads the page, clicks through it, fills its forms
   and reports what a visitor would trip over, using the checklist in `context/`.

Start a run from the command line or by pasting a URL into the dashboard, in Chromium, Firefox
or WebKit. Each run records its duration and AI cost, marks findings that are new since the last
run, and lets you dismiss false positives. "Copy fix prompt" turns a finding, or all the high ones,
into a bug report to paste into Claude Code, Cursor, Lovable or Bolt.

Forms never really submit: the browser blocks every request that would change data (sign-ups,
messages, payments), unless you pass `--allow-writes`.

## Start here

The installation steps are in [setup/INSTRUCTIONS.md](setup/INSTRUCTIONS.md). In short:

```
uv sync
npm install
copy .env.example .env        # then add OPENROUTER_API_KEY
uv run -m agent snapshare
npm run dev                   # the dashboard, at http://localhost:5173
```

The commands are in [docs/STATUS.md](docs/STATUS.md), and the guides cover
[adding a site](guides/adding_a_site.md) and [reading a report](guides/reading_a_report.md).

## Folders

- `docs/`: the spec, tech stack, code standards, process, brand and status
- `agent/`: the agent: browser, automatic checks, AI pass and reports
- `backend/`: the FastAPI backend that serves the reports to the dashboard
- `dashboard/`: the React dashboard
- `e2e/`: Playwright tests of the dashboard
- `context/`: what the AI agent looks for on every page
- `data/`: each site's config, and the eval site with its planted problems
- `guides/`: adding a site, reading a report
- `setup/`: the installation steps
- `assets/`: images for the README
- `reports/`: each run's report and screenshots (not in git)

## Checks

`npm run check` runs every check: ruff, pyright and pytest; ESLint, Prettier, tsc and vitest; and
the Playwright tests. A pre-commit hook runs most of them on each commit.
