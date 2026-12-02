---
status: proposed
date: 2026-10-26
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release]
---

# 0010. Create the GitHub Release after PyPI, with notes from the CHANGELOG

## Context and problem

A `v*` tag published the package and the image, but nothing created a GitHub Release, so a repo's Releases lagged
behind its versions or stayed empty (argus-pkg-template#5). Most suite repos added their own job, and the copies
drifted. Repos that didn't got a tag and a PyPI release with no GitHub Release: argus-echo v0.1.0's had to be made
by hand (argus-pkg-template#24).

## Decision drivers

- A Release should appear only once the version is installable (argus-pkg-template#5).
- A Release with empty notes is worse than a failed job (argus-pkg-template#5, #24).
- `copier update` must not overwrite a repo's changelog (argus-pkg-template#24).

## Considered options

1. **A `github-release` job in the template, ported from argus-lens's.** Chosen (argus-pkg-template#5,
   argus-lens#67).
2. **Each repo keeps its own job.** Rejected: the copies had drifted, and some repos had none
   (argus-pkg-template#24).

## Decision

The generated `release.yml` has a `github-release` job that needs `publish-pypi`:

- The notes are the version's section of `CHANGELOG.md`. The job fails if there is none.
- It attaches the wheel and sdist, and marks tags containing `-`, `rc`, `aN` or `bN` as pre-releases.
- If the Release exists, it refreshes the notes and assets instead of failing.
- `contents: write` is granted to this job only. On a cortex dispatch the job is skipped.

The template seeds a `CHANGELOG.md` on `copier copy`. It is in `_skip_if_exists`, so an update never touches it. The
generated `tests/test_workflows.py` checks the job's place and permission, and runs the section extraction on a
sample.

## Consequences

- Good: every package's tag gets a Release with real notes, from one maintained job.
- Bad: a release fails late, after PyPI has the version, if the changelog section was forgotten.
- Bad: a repo with its own job gets the template's beside it on update and has to drop its copy
  (argus-pkg-template#24).

## When to revisit

Not recorded.

## Sources

- argus-pkg-template#5, #24.
- argus-lens#67 (the job this one was ported from).
- `CLAUDE.md`, "Must never happen".
