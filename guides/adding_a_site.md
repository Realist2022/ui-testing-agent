# Adding a site

1. Copy `data/sites/example.json` to `data/sites/<name>.json`.
2. Fill it in:

```json
{
  "name": "My SnapShare",
  "url": "https://www.mysnapshare.com",
  "about": "What the site is and who uses it, in a sentence or two.",
  "pages": [
    { "path": "/about", "goal": "What this page should do for a visitor." },
    { "env": "SNAPSHARE_GUEST_LINK", "goal": "A page behind a private link." }
  ]
}
```

3. Run `uv run -m agent <name> --checks-only` to check the pages load, then
   `uv run -m agent <name>` for the full run.

## Writing goals

The agent judges each page against its goal, so a sharper goal finds more. Say who the visitor
is and what they should be able to do: "Let a guest upload photos from their phone without
signing up" finds more than "Upload page".

## Private links

A page with `env` in place of `path` takes its link from that variable in `.env`, a full URL or
a path. Without it, the page is listed under "Not tested". Use this for links with a secret key
in them, such as an event's guest link, so they stay out of git.

## Testing a copy of the site

`--url` tests another address with the same pages, such as `npm run dev` on
`http://localhost:3000` or a preview deployment.
