# UI testing agent

Opens a website in a real browser (Chromium, through Playwright), on a desktop screen and a
phone screen, and writes a report of what to fix or change. Each site is a small config in
`sites/`; [My SnapShare](sites/snapshare.json) is the first.

It works in two passes on each page:

1. **Automatic checks**, no AI and free: errors in the browser console, failed requests, broken
   links and images, sideways scrolling on phones, unlabelled form fields, buttons with no name,
   missing alt text, small tap targets, headings, titles and slow pages.
2. **The AI agent** (LangChain on OpenRouter) reads the page, clicks the buttons and links, fills
   the forms and reports what a visitor would trip over: things that don't work or give no
   feedback, confusing or misspelled text, pages that contradict each other, layouts that break.

Forms never really submit: the browser blocks every request that would change data (sign-ups,
contact messages, payments), unless you pass `--allow-writes`.

## Setup

You need Python 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run playwright install chromium
cp .env.example .env          # add OPENROUTER_API_KEY
```

## Run it

| Command | What it does |
| --- | --- |
| `uv run -m agent snapshare` | Tests every page in `sites/snapshare.json` |
| `uv run -m agent snapshare /about` | Tests one page |
| `uv run -m agent snapshare --checks-only` | Automatic checks only: no AI, no key, no cost |
| `uv run -m agent snapshare --url http://localhost:3000` | Tests a local or preview copy of the site |
| `uv run -m agent path/to/site.json` | Tests a site whose config lives somewhere else |
| `uv run -m agent.evals` | Scores the AI on a test site with planted problems |

Each run writes `reports/<site>/<date_time>/report.md`, most severe first, with full-page
screenshots of every page in `screenshots/` beside it.

## Adding a site

Copy `sites/example.json` to `sites/<name>.json` and fill it in:

```json
{
  "name": "My SnapShare",
  "url": "https://www.mysnapshare.com",
  "about": "What the site is and who uses it, in a sentence or two.",
  "pages": [
    { "path": "/about", "goal": "What this page should do for a visitor." },
    { "env": "SNAPSHARE_GUEST_LINK", "goal": "A page behind a private link." }
  ]
}
```

The agent judges each page against its `goal`, so a sharper goal finds more. A page with `env`
in place of `path` takes its link from that variable in `.env`, and is listed under "Not tested"
when it isn't set. Pages behind a sign-in aren't supported yet.

## Layout

```
├── agent/
│   ├── __main__.py   the command line: picks pages, runs both passes, writes the report
│   ├── main.py       the AI agent: model, instructions and its browser tools
│   ├── browser.py    the Playwright session: devices, write blocking, snapshots, screenshots
│   ├── checks.py     the automatic checks
│   ├── report.py     findings and the Markdown report
│   ├── evals.py      scores the agent on the planted problems
│   └── tests/        pytest, with a small test site in tests/site/
├── sites/            one config per site
├── evals/            the problems planted in the test site, for evals.py
└── reports/          the reports (not in git)
```

## Checks

```bash
uv run ruff check . && uv run ruff format --check . && uv run pytest
```

Tests drive a real Chromium against the test site but never call a model: they use a stub model.
