---
status: proposed
date: 2026-11-16
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [ci, process]
---

# 0005. The template renders itself in CI, and each rule names what enforces it

## Context and problem

Until argus-pkg-template#19 this repo had no CI: `.github/` existed only under `template/`. A broken Jinja
expression surfaces only at scaffold time, and every rule in `CLAUDE.md` was prose that nothing checked
(argus-pkg-template#17). A change here reaches every suite package through `copier update` (`CLAUDE.md`, "What this
is").

## Decision drivers

- Rules were spread through the gotchas, with nothing showing which ones a check would catch
  (argus-pkg-template#17).
- A question with no default breaks non-interactive scaffolds and prompts on every `copier update` (`CLAUDE.md`,
  "Must never happen").
- README's questions table had already fallen behind `copier.yml`: it lacked `author`, `github_owner` and
  `cli_name` (argus-pkg-template#19).

## Considered options

1. **A CI job that renders the template and runs the rendered package's lint and tests, plus a script for the
   template's own rules.** Chosen (argus-pkg-template#17, "Gaps to close first"; argus-pkg-template#19).
2. **Rules about code shape in argus-ci's suite-rules catalogue.** Offered in argus-pkg-template#17 for a banned
   import or API. Not used here: this repo's rules are about renders.

## Decision

- `.github/workflows/render.yml` renders a matrix of answers, runs `make install lint test` in each render, and
  runs actionlint on its workflows (argus-pkg-template#19, #22, #23).
- `scripts/check_template.py` checks that every question has a `default` or a `when:` (only `project_name` and
  `description` may be asked), that README's questions table matches `copier.yml`, and what a render must contain.
  It has unit tests (argus-pkg-template#19, #20).
- `CLAUDE.md` keeps a "Must never happen" table. Each row names its check or says **UNENFORCED**. An unenforced
  rule gets a check, not more prose (argus-pkg-template#17). The seed `CLAUDE.md` gives new packages the same table.

## Consequences

- Good: a broken render fails a PR here instead of a scaffold or a `copier update` in another repo.
- Bad: the matrix covers chosen combinations of answers, not all of them.
- Gaps: two rows are still **UNENFORCED** (`gpu_variant: false` changing a rendered file; the seed's Branches text
  matching the suite's rule). No issue is linked from either row.

## When to revisit

Not recorded.

## Sources

- argus-pkg-template#17, #19, #20, #22, #23.
- `CLAUDE.md`, "Must never happen".
