# UI testing agent

## The context

You're working with Sonny on an AI agent that tests a website's UI in a real browser and reports
what to fix. It started for My SnapShare, Sonny's event photo sharing site, and is built to test
any site. Sonny may be on Windows, where the terminal in VS Code is PowerShell, or on a Mac. Give
commands that work on their system.

### Start here

IMPORTANT: before you plan, build or change anything, or answer questions about it, read each of
these files in full:

1. `docs/SPEC.md`: what the agent is for
2. `docs/TECH_STACK.md`: the tech choices
3. `docs/CODE_STANDARDS.md`: how to write the code
4. `docs/PROCESS.md`: how to plan, build and check the work
5. `docs/BRAND.md`: the look of the dashboard
6. `docs/STATUS.md`: what's built so far and how to run it

### Folders

- `docs/`: the main documentation
- `agent/`, `backend/`, `dashboard/` and `e2e/`: the product
- `context/`: what the AI agent looks for, read into its instructions
- `data/`: each site's config in `data/sites/`, and the eval site in `data/evals/`
- `guides/`: adding a site and reading a report
- `setup/`: the installation steps
- `assets/`: images for the README

### Notes

- The agent's tools are async, on Playwright's async API, because Playwright's sync API can't be
  called from LangGraph's tool threads.
- The browser blocks every request that isn't GET, HEAD or OPTIONS unless `--allow-writes`, so a
  test run can't sign anyone up, send a message or start a payment. Keep it that way.
- A new automatic check goes in `agent/checks.py` (the measurement in `METRICS_JS`, the finding
  in `findings_from`), with a planted example in `data/evals/site/` and a test.
- Keep `data/evals/planted_issues.json` in step with the eval site.
- If Chromium isn't installed, `uv run playwright install chromium`, or point `CHROMIUM_PATH` at
  one.
