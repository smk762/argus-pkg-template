---
status: proposed
date: 2026-11-30
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [docs, adr, copier]
---

# 0011. Ship `docs/adr/` in every package, with the ADR template a checked copy of argus-cortex's

## Context and problem

The suite records decisions as ADRs, and argus-cortex holds the format and the template (argus-cortex ADR-0001,
argus-cortex#235). A new package should start with somewhere to record its own, and an update must not overwrite
what a repo has written (argus-pkg-template#29).

A copy of cortex's template can go stale. It also carried a relative link to ADR-0001 that is dead outside cortex:
three repos that copied it by hand kept the dead link, and three more fixed it with different wording
(argus-cortex#271).

## Decision drivers

- `copier update` must keep a repo's ADRs and its index (argus-pkg-template#29).
- A change to cortex's template should reach every package (argus-pkg-template#30).
- A hand edit in every copy is what went wrong (argus-cortex#271).

## Considered options

1. **Ship a copy of cortex's template and fail CI when it differs.** Chosen (argus-pkg-template#30).
2. **Keep cortex's link relative, and have each copy make it absolute.** Rejected in argus-cortex#271: it leaves a
   hand edit in every copy. argus-pkg-template#30 first did this for its own copy, with a check that the link was the
   only difference.
3. **Put the absolute link in cortex's template, so a straight copy is correct everywhere.** Chosen
   (argus-cortex#271, done in argus-cortex#272).

## Decision

- The template ships `docs/adr/0000-template.md` and `docs/adr/README.md`, an index with no rows.
- `docs/adr/README.md` is in `_skip_if_exists`. A repo's ADRs are files the template doesn't have, so an update
  never touches them. `0000-template.md` still updates.
- `template/docs/adr/0000-template.md.jinja` is cortex's `docs/adr/0000-template.md`. Only `deciders` (the `author`
  answer) and the owner in the ADR-0001 link (`github_owner`) are templated, and with the default answers the render
  has the same text as cortex's.
- `scripts/check_template.py --cortex-adr-template` compares each render with cortex's file from `dev`, ignoring
  line wrapping. `render.yml` runs it on every render.
- `render.yml`'s `update` job writes an ADR and an index row, changes both template files, runs `copier update`, and
  checks that the row and the ADR survive and the template file was refreshed.
- This repo's own `docs/adr/0000-template.md` is a straight copy of cortex's.

## Consequences

- Good: every package's ADR template is the suite's, and a change to it arrives with `copier update`.
- Bad: a change to cortex's template fails this repo's CI until the copy follows, whatever the PR here is about.
  argus-cortex#272 warned of exactly this and asked for this repo's check to change first.
- Gap: nothing checks this repo's own `docs/adr/0000-template.md` against cortex's. argus-ci#57 is where a
  suite-wide check of every repo's copy is proposed (argus-cortex#271).

## When to revisit

When argus-ci#57 lands: if `suite-check` compares every repo's template with cortex's, this repo's own comparison
may be redundant.

## Sources

- argus-pkg-template#29, #30.
- argus-cortex#235, #271, #272.
- argus-cortex `docs/adr/0001`.
- `copier.yml`, `_skip_if_exists`.
