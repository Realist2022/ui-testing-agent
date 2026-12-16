# Spec

From Sonny, who runs My SnapShare and wants to test other sites the same way.

## The problem

Checking a website by hand on a laptop and a phone takes hours, and it's easy to miss a broken
link, a button that does nothing or a layout that breaks on a small screen.

## What we want

An agent that tests a website's UI in a real browser, the way a careful visitor and a QA engineer
would, and says what to fix or change. For each page it should:

- open it on a desktop screen and a phone screen
- check the things a machine can check: errors, broken links and images, layout, accessibility
- read the page, click through it and fill its forms, and judge it against what the page is for
- say what it found, how serious it is and what to change, with screenshots

## What we need to see

- A report for each run, most serious first, that we can read as a file.
- A dashboard listing every run, with each run's findings, page summaries and screenshots.
- A way to test a URL from the dashboard, in Chromium, Firefox or WebKit.
- What each run cost and how long it took, and which findings are new since the last run.
- A way to dismiss a false positive, and a count of them for the checks and the AI apart.

## Rules

- One agent for every site. Everything about a site is in its config in `data/sites/`.
- A test run never changes data on the site: no sign-ups, messages, orders or payments.
- The automatic checks work without an AI key.
- Tests never call a model.

## Not for now

- Pages behind a sign-in.
- Running on a schedule, or messaging anyone when a run finds something.
- The agent looking at screenshots itself.
