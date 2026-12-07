# Process

`uv sync` and `npm install` at the repo root install everything, including a git pre-commit
hook. `npm run dev` starts the backend and the dashboard at http://localhost:5173.

`npm run check` runs every check:

- Python: ruff (lint and format), pyright, and pytest with 80% coverage
- TypeScript: ESLint, Prettier, tsc, and vitest with 80% coverage
- Playwright end-to-end tests of the dashboard

The pre-commit hook runs the format, lint, type and unit test checks on every commit.

## Planning

When asked to plan a change, write the plan to `docs/PLAN_<NAME>.md` and write no code.

- Split the work into phases, each building on the last.
- Give each phase success criteria you can check yourself: tests that pass, commands and their
  output, API calls and their responses, and pages you check in the browser. Write each one as a
  checkbox.
- Then stop and wait until you are asked to implement the plan.

## Implementing

Build each phase in order, with tests. Check every success criterion and fix whatever fails, tick
it off in the plan, update `docs/STATUS.md` and commit.

## Rules

- Add tests with each change. Tests never call a model; use a stub model.
- Run `npm run check` before you hand work over.
- Never use `git commit --no-verify`.
- Never lower a threshold, turn off a rule or exclude a file to get a green run. If a rule looks
  wrong, stop and ask.
- Never turn off the browser's write blocking by default.
- Keep `docs/STATUS.md` up to date.
- Everything must work on Windows: write `package.json` scripts as `uv run` commands or `.mjs`
  files.
