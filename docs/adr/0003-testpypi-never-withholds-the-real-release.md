---
status: accepted
date: 2026-07-22
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release]
---

# 0003. The TestPyPI rehearsal never withholds the real release

## Context and problem

`publish-pypi` had `needs: publish-testpypi`, so a fault only TestPyPI had (a missing trusted publisher, an index
outage) skipped the real publish. argus-proof shipped container images for two tags with no wheel on PyPI, and
nothing showed it, because `publish-image` is independent and stayed green (argus-pkg-template#2,
argus-proof#49).

## Decision drivers

- A rehearsal index must not decide whether the real release happens (argus-pkg-template#2).
- A TestPyPI failure should still be visible (argus-pkg-template#2).

## Considered options

1. **Order `publish-pypi` after the rehearsal, but gate it only on `test-install`.** Chosen
   (argus-pkg-template#2).

No other option is recorded as considered.

## Decision

In the generated `release.yml`, `publish-pypi` has `needs: [test-install, publish-testpypi]` and
`if: "!cancelled() && needs.test-install.result == 'success'"`. Only the build and install gate can withhold the
release. A TestPyPI failure still fails the run.

## Consequences

- Good: a TestPyPI-only fault no longer leaves a tag with images and no wheel.
- Bad: a version can reach PyPI in a run that is marked failed because of TestPyPI.
- `github-release` chains off `publish-pypi`, so it needs a status check of its own
  (`if: "!cancelled() && needs.publish-pypi.result == 'success'"`): the implicit `success()` covers every ancestor
  job, and a failed rehearsal would otherwise publish to PyPI and skip the Release.
- This repo's `scripts/test_check_template.py` and the generated package's `tests/test_workflows.py` check both
  `needs` / `if` pairs.

## When to revisit

Not recorded.

## Sources

- argus-pkg-template#2.
- argus-proof#49 (the 0.2.0 release where the bug was found).
- `template/.github/workflows/release.yml.jinja`, the comment on `publish-pypi`.
