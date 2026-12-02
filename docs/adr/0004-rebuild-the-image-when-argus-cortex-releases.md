---
status: accepted
date: 2026-11-01
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release, image]
---

# 0004. Rebuild the published image when argus-cortex releases

## Context and problem

A published image keeps the argus-cortex it was built with. argus-cortex's release sends a `cortex-released`
repository dispatch so that a package can rebuild its image and pick up the new cortex (argus-pkg-template#6).

## Decision drivers

- A published image should carry the current cortex without a new package release (argus-pkg-template#6).
- A dispatch must not publish anything to PyPI (argus-pkg-template#6).

## Considered options

1. **Rebuild the image of the newest final tag when the dispatch arrives.** Chosen (argus-pkg-template#6).

No other option is recorded as considered.

## Decision

The generated `release.yml` also runs on the `cortex-released` dispatch:

- `build`, and the PyPI and GitHub Release jobs chained off it, run only on a tag push.
- A `release-tag` job resolves the pushed tag or, on a dispatch, the newest final `vX.Y.Z` tag and its commit.
- The image job checks out that tag, labels its commit as the image revision, and builds with `no-cache` on a
  dispatch. An unchanged context would otherwise reuse the layer with the old cortex.

## Consequences

- Good: an image tag is rebuilt with the new cortex, from the same package source.
- Bad: an image tag is no longer immutable. The same tag can name a different image after a cortex release.
- Bad: GitHub runs dispatch triggers only from the default branch's workflow (argus-pkg-template#6).
- The PR says the flow had not been run end to end on GitHub when it merged (argus-pkg-template#6).

## When to revisit

Not recorded.

## Sources

- argus-pkg-template#6.
