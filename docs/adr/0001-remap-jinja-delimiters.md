---
status: accepted
date: 2026-07-01
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [template, copier]
---

# 0001. Remap Jinja's delimiters to `[[ ]]` / `[% %]` / `[# #]`

## Context and problem

The template's workflow files use GitHub Actions' `${{ }}`, and its release workflow uses docker/metadata-action's
`{{version}}`. Both collide with Jinja's stock `{{ }}`, which Copier would try to render (`copier.yml`, the comment
above `_envops`; commit 8c5430c).

## Decision drivers

- GitHub Actions and Docker expressions must reach the rendered file untouched (`copier.yml`, `_envops` comment).

## Considered options

1. **Remap the delimiters for the whole template.** `_envops` in `copier.yml` sets `[[ ]]` for variables, `[% %]`
   for blocks and `[# #]` for comments (commit 8c5430c).

No other option (such as escaping each expression) is recorded as considered.

## Decision

Every file under `template/` uses `[[ ]]` / `[% %]` / `[# #]`. Stock `{{ }}` and `{% %}` are not Jinja here.
`scripts/check_template.py --rendered` fails when a stock `{{ }}` that mentions a copier question, or any `{% %}`
block, survives a render. Other `{{ }}` passes on purpose (argus-pkg-template#19).

## Consequences

- Good: workflow and Docker expressions are written as they appear in the output, with no escaping.
- Bad: stock Jinja written by habit is copied through as literal text instead of failing the render
  (argus-pkg-template#17). The check added in argus-pkg-template#19 catches the question-bearing cases.

## When to revisit

Not recorded.

## Sources

- Commit 8c5430c, `copier.yml` (`_envops` and its comment).
- argus-pkg-template#17 (stray `{{ }}` passes through as literal text).
- argus-pkg-template#19 (`check_template.py --rendered`).
- `CLAUDE.md` "Layout" and "Must never happen".
