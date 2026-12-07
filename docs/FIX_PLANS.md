# Fix plans

From Sonny.

## Why

A report says what's wrong on screen, but not where in the code it comes from. Finding the cause
of each problem by hand is most of the work of fixing it.

## What we want

After a test run, the agent reads the site's code and writes a fix plan next to the report: for
each finding, the file and line it comes from, what to change, and how to check the fix. The plan
is written for a coding agent such as Claude Code to implement in the site's own repo, after a
person has reviewed it.

## Rules

- The agent reads the code and never changes it. It has no tool that writes.
- It reads only inside the folder named in the site's config.
- Without that folder in the config, a run works as it does today.
- Secrets stay out: it never reads `.env` files, keys or certificates.
- Tests never call a model.

## Not for now

- Reading the code from GitHub with a token: the site's repo is cloned on the same computer.
- Changing the site's code, opening pull requests on it, or running its tests.
