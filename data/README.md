# Data

## Sites

`sites/` has one config per site: its name, address, a sentence on what it is, and its pages,
each with the goal it should meet for a visitor. See `guides/adding_a_site.md`.

## The evaluation set

`evals/site/` is a small website with problems planted in it. Some are for the automatic checks
(a broken link and image, an unlabelled field, a page too wide for phones, a console error), and
the tests check that each one is found. Others are for the AI pass, listed in
`evals/planted_issues.json`: a misspelling, pages that contradict each other, a button that does
nothing and an old copyright year. `uv run -m agent.evals` runs the AI on the site and scores how
many of those it finds.
