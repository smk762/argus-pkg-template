---
status: proposed
date: 2026-12-31
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release, image]
---

# 0014. A tag publishes only from its release branch

## Context and problem

The generated release runs on any `v*` tag, and nothing checked where the tagged commit was. A tag pushed on an
unmerged branch was built, published to PyPI and, if it was the newest final version, moved the image's `latest`.
[ADR-0012](0012-a-cortex-dispatch-rebuilds-only-a-published-image.md) then let every argus-cortex release rebuild
that image, because it had been published.

`CLAUDE.md` "Branches" already says a release is tagged on `main`. No check enforced it.

## Decision drivers

- Code that was never merged should not reach PyPI or `latest`.
- argus-herald and argus-mint each added the check to their own copy of the workflow (argus-herald#152,
  argus-mint's `tag-on-branch` job).

## Considered options

1. **Check the branch in `build`, and again when a dispatch picks its tag.** Chosen.
2. **Check only on a dispatch.** The tag's own run would still publish the package and move `latest`. Rejected.

## Decision

In the generated `release.yml`:

- `build` fails before `uv build` unless the tagged commit is on `main`, or on `dev` or `main` for a PEP 440 pre- or
  dev-release. Every publishing job waits for `build`, so nothing is published.
- On a dispatch, `release-tag` passes by a final tag whose commit is not on `main`, with a warning, and takes the
  next one. This covers images published before this check existed. The rest of ADR-0012 stands.

The generated `tests/test_workflows.py` and `tests/test_image_version.py` run both scripts, and
`scripts/test_check_template.py` does the same on the template.

## Consequences

- Good: a tag on the wrong commit fails in the first job, before anything is published.
- Bad: a final tagged on `dev` before `main` is moved fails. Move `main`, then re-run the job.
- Bad: a backport tagged on a maintenance branch cannot be released without changing the check.
- Bad: a repo with its own copy of the check gets the template's beside it on update and has to drop one.
- Gap: if an unmerged final newer than the chosen tag already has an image, ADR-0012's check before the push finds it
  and pushes nothing. Delete that tag to rebuild the older release.
- Not run end to end on GitHub.

## When to revisit

When a package needs to release from a maintenance branch.

## Sources

- argus-herald#152.
- argus-mint `.github/workflows/release.yml`, the `tag-on-branch` and `release-tag` jobs.
- `template/.github/workflows/release.yml.jinja`, the `build` and `release-tag` jobs.
