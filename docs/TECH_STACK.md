# Tech stack

- `agent/`: Playwright (async API, Chromium) for the browser. LangChain's `create_agent` on
  OpenRouter for the AI pass, using `openai/gpt-6-luna` with low reasoning effort by default, or
  the model in the environment variable `MODEL_NAME` if set, such as `openrouter/free`.
- `backend/`: FastAPI. Serves the runs in `reports/` to the dashboard. Every operation has an
  `operation_id` and a one-line docstring.
- `dashboard/`: React, Vite and TypeScript.
- `e2e/`: Playwright tests of the dashboard, against sample runs in `e2e/reports/`.
- `data/`: each site's config in `data/sites/`, and the eval site with its planted problems in
  `data/evals/`.
- `context/`: what the AI agent looks for, read into its instructions.

Python 3.13 with uv, all in the root `pyproject.toml`. Node 24 or later. The OpenRouter key is
`OPENROUTER_API_KEY` in `.env`.
