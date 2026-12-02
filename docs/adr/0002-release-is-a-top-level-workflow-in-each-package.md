---
status: accepted
date: 2026-07-01
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release, ci]
---

# 0002. The release workflow is a top-level workflow in each package, not a call into argus-ci

## Context and problem

A package's CI is a call into argus-ci's reusable workflow, so it is maintained in one place (`README.md`, "What you
get"; argus-cortex ADR-0006). The release publishes to PyPI with OIDC trusted publishing, and PyPI's trusted
publishing can't run inside a reusable workflow (`template/.github/workflows/release.yml.jinja`, header comment;
commit 8c5430c).

## Decision drivers

- PyPI refuses trusted publishing from a reusable workflow: its `job_workflow_ref` check (`CLAUDE.md`, "Must never
  happen").

## Considered options

1. **A full `release.yml` in each package, rendered from this template.** Chosen (commit 8c5430c).
2. **A reusable release workflow in argus-ci, like CI.** Rejected: PyPI trusted publishing can't run inside one
   (`release.yml.jinja`, header comment).

## Decision

`template/.github/workflows/release.yml.jinja` is a complete top-level workflow. It makes no call into argus-ci.
The suite's copies are kept in step with `copier update`.

## Consequences

- Good: each package publishes under its own trusted publisher.
- Bad: every package carries the whole release workflow, and a fix reaches a package only when it runs
  `copier update`. Jobs that repos added on their own have drifted apart (argus-pkg-template#24).
- Nothing in this repo checks the rule. PyPI enforces it at publish time (`CLAUDE.md`, "Must never happen").

## When to revisit

If PyPI's trusted publishing comes to accept a reusable workflow. Not recorded in the sources as a plan.

## Sources

- Commit 8c5430c, `template/.github/workflows/release.yml.jinja` (header comment).
- `README.md`, "What you get".
- `CLAUDE.md`, "Must never happen" and "Working on the template".
- argus-pkg-template#24 (per-repo copies of a release job drifted).
- argus-cortex `docs/adr/0006` (CI through argus-ci's reusable workflows).
