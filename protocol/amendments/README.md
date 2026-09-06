# protocol/amendments/

Every change to the protocol after registration lives here, one file per amendment.

A systematic review's credibility rests on the protocol being fixed *before* the results are known.
That does not make amendments illegitimate — reviews meet reality — but an amendment has to be
**dated, reasoned, and visible**. PROSPERO records amendments in a revision history, PRISMA item 24c
asks what changed and why, and a reader who cannot tell a pre-specified decision from a post-hoc one
has to assume the worst.

The rule this directory exists to enforce: **never edit `protocol/pico.json`,
`protocol/prospero_draft.md` or `screening/criteria.json` in place after registration.** Write the
amendment first, then apply it.

## One file per amendment

Name them `NNN-short-slug.md`, numbered in the order they happen: `001-add-scopus.md`.

```markdown
# Amendment 001 — Add Scopus to the database list

- **Date**: 2026-09-03
- **Stage when raised**: Stage 0 (before registration, before any formal search)
- **Requested by**: the review team
- **Affects**: protocol/prospero_draft.md (Databases), protocol/search/search_log.md

## What changed

Scopus added to the searched databases.

## Why

Requested during Stage 0 to widen coverage of conference-adjacent literature.

## Was any result known at the time?

No. Raised before registration and before any search was run.

## Consequences

The Scopus strategy must be written, run, and its yield added to the PRISMA flow before
screening can be called complete.
```

The last two headings are the ones that matter. An amendment made in ignorance of the results is
routine; one made after seeing them needs to say so plainly, so a reader can weigh it.

## Also record it where people will look

- Add a row to the amendments table at the foot of `protocol/search/search_log.md` when the change
  touches a search strategy.
- Update the PROSPERO record itself — the registry keeps its own revision history, and a repo-only
  amendment is invisible to anyone reading the registration.
- Note it in the review's methods section under "differences from the protocol".

## Contents are gitignored

Like the rest of `protocol/`, amendment files are per-review working data; only this README is
tracked. Archive them with the review.
