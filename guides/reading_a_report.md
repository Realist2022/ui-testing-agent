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

The line under each title on the dashboard gives the page, the screen and who found it.

- **Rule-based test (no AI)**: a fixed rule in the code, measured in the browser. Reliable, but it
  can't tell whether the page makes sense. "Slow to load" is one load, timed on your computer and connection, over 5
  seconds.
- **AI review**: the AI's judgment after using the page. Read it as a reviewer's note: most are
  worth fixing, and some will be matters of taste.

## Browsers

A run in several browsers (`--browser all`) lists each problem once, with the browsers it
appeared in. If a browser fails to start or a page times out in it, the report says so under
"Not tested" and the other browsers' results are kept. The dashboard labels that run
"Incomplete" and says what to do about it. The AI pass runs in the first browser
only, to keep the cost down.

## Buttons

Every run clicks each page's buttons on desktop and phone, without the AI, and shows them on a
picture of the page, numbered to match the list beside it. A red one did nothing: the page didn't move, open anything or change. It's
also listed as a high finding, with a fix prompt. Dashed ones weren't clicked: links to other
pages (the broken links check covers those), repeats, buttons that are off or already chosen, and
any past 20 on a page. Buttons are clicked in the first browser only, and never with
`--allow-writes`.

A button can respond and still do the wrong thing. Pick it on the picture or in the list, say what it should do
and press "Check this button". The agent clicks it again on a fresh page and the AI compares what
happened with what you wrote:

- **Works**: it did what you expect.
- **Issue**: it didn't. It's added as a high finding, with a fix prompt.
- **Blocked for safety**: it tried to change data, such as sending a message, which the test
  stops, so it couldn't be fully tested.
- **Not sure**: it couldn't be found or clicked, the AI couldn't tell, or there's no OpenRouter
  key. What happened is still shown.

## False positives

On the dashboard, "Dismiss false positive" hides a finding that isn't a real problem and records
it in the run's `report.json`. The "Dismissed as false positives" card counts them for the
rule-based tests and the AI review apart, which shows which side needs work. "Restore" undoes it.

## Fixing with an AI coding tool

"Copy fix prompt" on a finding copies a bug report to paste into Claude Code, Cursor, Lovable or
Bolt: the page, the screen and browser it showed on, the evidence, steps to reproduce, the
suggested fix, and how to tell it's done. "Copy all high fixes" copies every high finding you
haven't dismissed as one prompt. "Prompt for" adds a line of advice for the tool you use. Private
links stay masked in the prompt.

## Running locally

If you test `npm run dev` of your site with its backend stopped, the page's calls to the backend
fail and show up as errors in the browser. Start the backend too, or test the live site.
