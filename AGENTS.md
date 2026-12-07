# UI testing agent: notes for coding agents

A Python agent that tests any website in a browser and writes a report of what to fix. Each
site is a config in `sites/`. Read `README.md` first; it has the commands and the layout.

- Python 3.13 with uv. Always `uv run`, never `python3`. Everything is in `pyproject.toml`.
- The agent is LangChain's `create_agent` on OpenRouter, with the model in `MODEL_NAME` or
  `openai/gpt-6-luna` with low reasoning by default. Its tools are async, on Playwright's async
  API, because Playwright's sync API can't be called from LangGraph's tool threads.
- The browser blocks every request that isn't GET, HEAD or OPTIONS unless `--allow-writes`, so a
  test run can't sign anyone up, send a message or start a payment. Keep it that way.
- A new automatic check goes in `checks.py` (the measurement in `METRICS_JS`, the finding in
  `findings_from`) with a planted example in `agent/tests/site/` and a test.
- A new site goes in `sites/<name>.json`; a new page in its `pages`, with the goal it should meet
  for a visitor. Keep the agent itself free of anything specific to one site.
- Tests never call a model; use the stub model in `agent/tests/test_agent.py`. Keep coverage at
  80% or more, and keep `evals/planted_issues.json` in step with the test site.
- Keep it simple: comments only when necessary, no emojis, no defensive code.

Before finishing a change: `uv run ruff check . && uv run ruff format --check . && uv run pytest`.
If Chromium isn't installed, `uv run playwright install chromium`, or point `CHROMIUM_PATH` at one.
