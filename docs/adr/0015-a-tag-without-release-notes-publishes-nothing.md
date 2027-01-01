---
status: proposed
date: 2027-01-01
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release]
---

# 0015. A tag without release notes publishes nothing

## Context and problem

[ADR-0010](0010-github-release-after-pypi-from-the-changelog.md) takes a GitHub Release's notes from the version's
`CHANGELOG.md` section and fails without one. It looked for the section in `github-release`, after `publish-pypi`. A
forgotten section then left the version on PyPI with no Release. PyPI doesn't take a version twice, and a re-run
checks out the same commit and fails again. This record moves the check; the rest of ADR-0010 stands.

## Decision drivers

- A mistake in the tagged commit should stop the release while the tag can still be moved (ai-code-auditor
  `pack-argus-pkg-template-6cc4204dcd`).

## Considered options

1. **Extract the notes in `build` and hand them to `github-release` as an artifact.** Chosen.
2. **Check in `build` and extract again in `github-release`.** Two copies of the same script. Rejected.

## Decision

In the generated `release.yml`, `build` extracts the section before `uv build` and fails if it is missing or empty.
Every publishing job waits for `build`, so nothing is published. The notes travel in their own `release-notes`
artifact: `publish-pypi` uploads everything in `dist`.

`tests/test_workflows.py::test_a_tag_without_a_changelog_section_publishes_nothing` checks it in the package, and
`scripts/test_check_template.py` on the template.

## Consequences

- Good: a forgotten section costs a new tag on a fixed commit, not a version.
- Bad: a missing section now withholds the PyPI release and the image too, for a pre-release tag as well.
- Not run end to end on GitHub.

## When to revisit

Not recorded.

## Sources

- ai-code-auditor `pack-argus-pkg-template-6cc4204dcd`.
- `template/.github/workflows/release.yml.jinja`, the `build` and `github-release` jobs.
