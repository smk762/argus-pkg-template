---
status: accepted
date: 2026-11-21
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release, image]
---

# 0008. Only a final release moves an image's `latest`

## Context and problem

The release triggers on `v*` and tagged the image `latest` unconditionally. A `v0.2.0-rc1` tag therefore pointed
every `:latest` user (README quickstarts, compose files) at a release candidate. argus-forge and argus-puppet each
patched this in their own repo (argus-pkg-template#23).

## Decision drivers

- `latest` is what quickstarts and compose files pull (argus-pkg-template#23).
- Two repos had already fixed it locally, each in its own copy (argus-pkg-template#23).

## Considered options

1. **Gate the `latest` tag in the template, the way argus-forge does.** Chosen (argus-pkg-template#23).
2. **Leave it to each repo.** Rejected: that is the state the fix replaced, with two local patches
   (argus-pkg-template#23).

## Decision

The generated `release.yml` enables `latest` only when the release tag contains no `-`:

```yaml
type=raw,value=latest,enable=${{ !contains(needs.release-tag.outputs.tag, '-') }}
```

The generated `tests/test_image_version.py::test_only_a_final_release_moves_latest` checks it.

## Consequences

- Good: a pre-release tag publishes its own image tags and leaves `latest` alone.
- Bad: the gate reads a `-` in the tag as "pre-release". A pre-release tagged without one (`v0.2.0rc1`) would still
  move `latest`.

## When to revisit

Not recorded.

## Sources

- argus-pkg-template#23 (commit 28f9945).
- `CLAUDE.md`, "Must never happen".
