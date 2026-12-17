# Plan: copy fix prompts

A "Copy fix prompt" button on each finding, and a "Copy all high fixes" button on each run, that
copy a ready-to-paste bug report for an AI coding tool such as Claude Code, Cursor, Lovable or
Bolt. Each prompt is built from what the run already measured. It never calls a model.

## What the code does today

- **A finding's `id` names one instance, not a check type.** `Finding.id` in `agent/report.py` is
  a hash of page, title, detail and source. Two pages with broken links, or one page with
  different broken links, get different ids. The same problem on desktop and phone, or in
  Chromium and Firefox, gets one id. So the batch groups by `id` and lists each instance once with
  all its devices and browsers, the same way the report and the dashboard already merge them.
- **Findings are masked as they're made.** `Finding.__post_init__` runs `sanitize_url` from
  `agent/privacy.py` over page, title, detail and fix. The model only ever sees masked links.
  So the two new AI fields only need adding to that same list, with no separate masking step in
  the formatter. Old reports were masked when they were written.
- **The viewport isn't stored.** A finding has its device (desktop or phone) and browser, but not
  the screen size. Phase 1 records it, and older findings without it leave that line out.
- **Steps to reproduce.** For an automatic check they follow from the evidence: open the page on
  that screen in that browser. For the AI they come from the new `steps` field, when the model
  gives one.

## The prompt

One finding, with every line that has no evidence left out:

```
# Fix: Page scrolls sideways

Page: https://www.mysnapshare.com/gallery
Seen on: phone (412x839) in chromium, webkit
Found by: automatic check
Element: the photo grid                      (AI findings, when given)

## What's wrong
The page is 37px wider than the screen. Elements that stick out:
- `div.grid`

## Steps to reproduce
1. Open https://www.mysnapshare.com/gallery on a phone screen (412x839) in chromium.
   (or the AI's own steps, when given)

## Suggested fix
Give these elements a max width (for example `max-w-full`) or let them wrap.

## Done when
- The problem above no longer shows on /gallery on phone in chromium and webkit.
- Desktop and phone layouts elsewhere on the page, and other pages, are unchanged.
```

The batch prompt starts with one line naming the site and the run's date and the number of
findings, then lists each finding in the same shape, numbered and with `##` headings. The
dashboard adds the line of tool guidance above either kind of prompt:

- **Universal:** none
- **Claude Code or Cursor:** "Make the smallest change that fixes each problem, then run the
  project's checks."
- **Lovable or Bolt:** "Change only the section or component named in each problem. Leave every
  other page as it is."

## Phase 1: the formatter

- Add `viewport: str = ""` to `Finding`. `Session.open` sets it from the device profile, such as
  `412x839`. It isn't part of `id`, so ids don't change.
- Add `element: str = ""` and `steps: str = ""` to `Finding`, masked in `__post_init__` and not
  part of `id`.
- Add `agent/fix_prompt.py`:
  - `fix_prompt(findings, base_url) -> str` takes the findings that share one id, so it can list
    every device, browser and viewport they were seen on.
  - `batch_prompt(findings, base_url, site, started, dismissed, severity="high") -> str` groups
    by id, leaves out dismissed ids, and returns `""` when nothing is left.

- [x] A pytest runs the automatic checks on the eval site and formats every finding. Each prompt
      has the title, the page URL, the device, browser and viewport, the evidence, the fix and
      "Done when". None has `None`, an empty field, or a line ending in `: `
- [x] Check types the eval site doesn't plant (HTTP errors, slow pages, missing title) are built
      with `checks.findings_from` and formatted in the same test
- [x] A finding without a viewport, as in an old report, leaves that out of "Seen on"
- [x] A private link such as `/live/<uuid>?k=secret` shows masked in the prompt
- [x] The batch lists one entry for the same problem on desktop and phone in two browsers, two
      entries for the same check on two pages, and two for different evidence on one page
- [x] The batch leaves out dismissed and lower-severity findings, and is `""` when none are left

## Phase 2: the AI's two optional fields

`report_issue` gets `element` and `steps`, both optional, each with a short description,
"the button, field or section involved" and "how to make it happen, as short numbered steps".
The model may leave them out.

- [x] With the stub model, a `report_issue` call with both fields gives a finding and prompt
      with "Element:" and the model's steps; a call without them gives the generic step and no
      "Element:" line
- [x] Token and cost tracking in `test_agent.py` give the same totals as before
- [x] The system prompt doesn't change; the tool's schema grows by two optional fields with
      short descriptions only

## Phase 3: the backend

- `GET /api/runs/{site}/{run}` adds `fix_prompt` to each finding, built when the run is read,
  so older reports get it too.
- `GET /api/runs/{site}/{run}/fix-prompt?severity=high` returns the batched prompt as
  `text/markdown; charset=utf-8`, or an empty body when there's nothing to fix.

- [x] A report written before this change, with no viewport, element or steps, loads and has a
      `fix_prompt` on every finding
- [x] Findings that share an id get the same `fix_prompt`
- [x] The batch endpoint leaves out a finding after it's dismissed, and returns it after it's
      restored
- [x] An unknown run gives 404; a severity other than high, medium or low gives 422

## Phase 4: the dashboard

- A "Copy fix prompt" button on each finding, next to "Dismiss false positive". It shows
  "Copied" for 2 seconds.
- A "Copy all high fixes" button and a "Prompt for" select (Universal, Claude Code or Cursor,
  Lovable or Bolt) at the top of "What to fix". The button is disabled when no high finding is
  left undismissed. The select's guidance is added to both buttons' text.
- Copying tries `navigator.clipboard.writeText()`. If it's missing or fails, the prompt opens in
  a read-only textarea with its text selected and the note "Press Ctrl+C to copy", and a Close
  button.

- [x] Vitest: copying one finding writes its `fix_prompt` and shows "Copied", which goes after
      2 seconds
- [x] Vitest: "Copy all high fixes" fetches the batch, adds the chosen guidance line, and is
      disabled once the only high finding is dismissed
- [x] Vitest: with `navigator.clipboard` missing, and with `writeText` rejecting, the textarea
      shows the full prompt, selected
- [x] Checked in the browser at desktop and phone widths, in the brand's colours and fonts

## Phase 5: end to end and hand over

- [x] The e2e test grants clipboard-read and clipboard-write, presses "Copy fix prompt" on the
      sample run and reads back a prompt with the finding's title and "Done when"
- [x] `npm run check` passes, with each command's result reported
- [x] `docs/STATUS.md`, `guides/reading_a_report.md` and the README describe the buttons

## Not changed

Write blocking, dismissals, "new since last run", link masking, and the report's Markdown.
