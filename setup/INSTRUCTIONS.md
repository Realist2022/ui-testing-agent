# Installation

On a PC, the terminal in VS Code is PowerShell, and the PC commands below are for PowerShell.

## Install the tools

1. **Git**: check with `git --version`. If not:
   - PC: `winget install --id Git.Git -e --source winget`
   - Mac: `git --version` offers to install the Command Line Tools. Click **Install**.
2. **Node** 24 or later: check with `node --version`. If not:
   - PC: `winget install OpenJS.NodeJS.LTS`
   - Mac: download the LTS installer from https://nodejs.org
3. **uv**:
   - PC: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`
   - Mac: `curl -LsSf https://astral.sh/uv/install.sh | sh`

Quit VS Code and open it again so the terminal finds the new tools. On a PC, if `npm --version`
says running scripts is disabled, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Clone the repo

```
cd C:\Projects
git clone https://github.com/Realist2022/ui-testing-agent
cd ui-testing-agent
```

Use any projects folder outside OneDrive or iCloud. If another project's virtual environment is
active, as `(.venv)` at the start of the prompt shows, run `deactivate` first.

## Set up

```
uv sync
npm install
copy .env.example .env
```

On a Mac, `cp .env.example .env`. `npm install` also installs Chromium for Playwright and the
pre-commit hook. Then open `.env` and add your OpenRouter key from https://openrouter.ai/keys:

```
OPENROUTER_API_KEY=sk-or-v1-...
```

## Check it works

```
uv run -m agent snapshare --checks-only
npm run dev
```

The first command tests My SnapShare without the AI and writes a report to `reports/`. The
second starts the dashboard at http://localhost:5173, where the run shows up. You can also paste
a URL into the dashboard and press Test.

## Firefox and WebKit (optional)

To test in Firefox and WebKit, the engine behind Safari, as well as Chromium:

```
uv run playwright install firefox webkit
uv run -m agent snapshare --checks-only --browser all
```
