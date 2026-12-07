# Plan: fix plans

The brief is `docs/FIX_PLANS.md`. After a test run, a second agent, the planner, reads the site's
code and writes `FIX_PLAN.md` beside the report.

## Approach

- **The code comes from a local folder**, named in the site's config as `"code"`. Sonny already
  has `mySnapShare` cloned, so this needs no GitHub token and works for any site whose code is on
  the computer. A path in `.env` can override it, since folders differ between computers.
- **A separate planner agent, not more tools for the tester.** The tester's job is to use the site
  like a visitor; the planner's is to read code. Keeping them apart keeps each prompt short and
  lets `--plan-only` re-plan an earlier run without testing the site again.
- **Read-only by construction.** The planner gets three tools: `list_files`, `search_code` and
  `read_file`. Each resolves its path inside the code folder and refuses anything outside it, and
  skips secrets (`.env*`, `*.pem`, `*.key`) and bulky folders (`node_modules`, `.git`, `.next`,
  `.venv`, `dist`, `build`). There is no tool that writes.
- **One finding group at a time.** Findings that share a cause, such as a broken footer link on
  every page, are merged first, as the report already does. The planner then works through them
  most severe first, with a cap on steps per finding so a big site can't run up the bill.
- **The plan reads like a PLAN in `docs/`**, so it can be handed to Claude Code in the site's repo
  with "Please implement the plan in FIX_PLAN.md": a phase per severity, and for each finding the
  file and line, the change, and a checkbox for how to check it. A finding whose cause it can't
  find goes under "Couldn't place", with what it searched for.

## Phase 1: the code folder and the read-only tools

Build `agent/code.py` with the three tools over a `CodeFolder`, and the `"code"` setting in the
site config, with `<SITE>_CODE` in `.env` overriding it.

- [ ] `read_file`, `list_files` and `search_code` work on a sample repo in `data/evals/code/`
- [ ] A path with `..`, an absolute path, or a link out of the folder is refused, with a test
- [ ] `.env`, `*.pem`, `node_modules/` and `.git/` are never listed, searched or read, with a test
- [ ] `read_file` returns line numbers and at most 300 lines a call; `search_code` at most 50 hits
- [ ] A site without `"code"` runs exactly as before

## Phase 2: the planner agent

Build `agent/planner.py`: `create_agent` with the three tools and instructions in
`context/fix_planning.md`, the same model settings as the tester. Its entry point takes a run's
findings and the code folder and returns the plan as Markdown.

- [ ] A stub-model test: the planner searches, reads a file and writes a plan naming that file
      and line
- [ ] Merged findings are planned once, most severe first
- [ ] A finding it can't place goes under "Couldn't place"
- [ ] The step cap stops a planner that keeps searching, and the plan says so

## Phase 3: the command line and the report

`uv run -m agent snapshare` writes `FIX_PLAN.md` when the site has code. `--no-plan` skips it, and
`uv run -m agent snapshare --plan-only reports/my-snapshare/<run>` plans an earlier run.
`report.json` gets a `fix_plan` field.

- [ ] A checks-only run on the eval site, with a stub planner, writes `FIX_PLAN.md`
- [ ] `--plan-only` re-plans a saved run without opening the browser
- [ ] `--no-plan` and a site without code write no plan

## Phase 4: the dashboard

The run view gets a "Fix plan" panel that shows the plan, with a button to copy it.

- [ ] `GET /api/runs/{site}/{run}` includes the plan; a backend test covers it
- [ ] A vitest test shows the panel when there is a plan and hides it when there isn't
- [ ] The e2e sample run has a plan, and the Playwright test sees it

## Phase 5: evals and docs

`data/evals/code/` gets the source of the eval site, and `data/evals/planted_issues.json` gets the
file and line each planted problem lives in. `uv run -m agent.evals` scores the plan too: did it
name the right file for each problem it found.

- [ ] `test_evals` covers the file-matching score
- [ ] `docs/STATUS.md`, `README.md`, `setup/INSTRUCTIONS.md` and a new
      `guides/using_a_fix_plan.md` cover the setting, the commands and handing the plan to Claude
      Code
- [ ] `npm run check` passes

## Cost

The planner reads only the files it needs, about 10 to 30 calls for a run with a dozen findings.
With the default model that's a few cents a run, and `--no-plan` turns it off.
