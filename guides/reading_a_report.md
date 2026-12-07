# Reading a report

Each run writes `reports/<site>/<date_time>/` with `report.md`, `report.json` (for the
dashboard) and `screenshots/`. `npm run dev` shows every run at http://localhost:5173.

## Severity

- **High**: broken for visitors: errors, pages or links that don't load, images that don't
  show. Fix these first.
- **Medium**: works, but badly: the layout breaks on phones, fields without labels, buttons with
  no name, slow pages, or something confusing that the agent found.
- **Low**: polish: alt text, small tap targets, headings, page titles and descriptions.

## Where a finding comes from

- **automatic check**: measured by the browser. Reliable, but it can't tell whether the page
  makes sense.
- **agent**: the AI's judgment after using the page. Read it as a reviewer's note: most are
  worth fixing, and some will be matters of taste.

## Running locally

If you test `npm run dev` of your site with its backend stopped, the page's calls to the backend
fail and show up as errors in the browser. Start the backend too, or test the live site.
