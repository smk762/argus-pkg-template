---
status: accepted
date: 2026-11-21
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [ci, release]
---

# 0006. Derive the workflows' Python versions from `python_min`

## Context and problem

`release.yml`'s `test-install` matrix was `["3.11", "3.12"]` whatever `python_min` said, and `ci.yml` passed no
`python-versions`, so argus-ci's default of the same two applied. argus-scout has `requires-python = ">=3.12"`, and
its v0.1.0 release run failed on 3.11 (argus-pkg-template#22, argus-scout#20).

## Decision drivers

- A generated workflow must not test a Python outside the package's `requires-python` (argus-pkg-template#22).

## Considered options

1. **Compute the versions from the `python_min` answer.** Chosen (argus-pkg-template#22).

No other option is recorded as considered.

## Decision

`ci.yml` and `release.yml` run `python_min` and the next minor: 3.11 gives 3.11 and 3.12, and 3.12 gives 3.12 and
3.13. pyproject's version classifiers and ruff's `target-version` follow `python_min` too. The generated package's
`tests/test_workflows.py` checks that every `python-version` in its workflows satisfies `requires-python` and that
both workflows test the minimum. `render.yml` renders `python_min` 3.11 and 3.12.

## Consequences

- Good: a package with a higher minimum no longer fails its first release on a Python it doesn't support.
- Bad: only two versions are tested. A package that supports a wider range has to add the rest itself.
- Bad: "the next minor" assumes that release exists and that the runners have it.

## When to revisit

Not recorded.

## Sources

- argus-pkg-template#22.
- argus-scout#20 (the fix in the repo that hit it).
- `CLAUDE.md`, "Must never happen".
