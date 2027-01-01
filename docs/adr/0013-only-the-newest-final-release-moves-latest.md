---
status: proposed
date: 2026-12-30
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release, image]
---

# 0013. Only the newest final release moves an image's `latest`

## Context and problem

[ADR-0008](0008-only-a-final-release-moves-latest.md) keeps a pre-release from moving `latest`. Any final `vX.Y.Z`
still moved it, whatever was already released. Pushing a backport, `v0.1.5` after `v0.2.0`, put every `:latest` user
back on the older line. This record narrows ADR-0008's rule; a pre-release still never moves `latest`.

## Decision drivers

- `latest` should never go back to an older release (ai-code-auditor `pack-argus-pkg-template-11069be71e`).
- argus-ci's `image-latest` check looks for the guard `needs.release-tag.outputs.final == 'true'`.

## Considered options

1. **`final` is true only for the newest final tag in the repo.** Chosen.
2. **Compare with the images already published.** It would ignore a newer tag whose release failed, but every tag
   push would then depend on a registry answer that cannot tell a missing image from a refused login (ADR-0012).
   Rejected.

## Decision

In the generated `release.yml`, `release-tag` lists the repo's `vX.Y.Z` tags on every run. A pushed tag gets
`final=true` only when it is the highest of them. `publish-image` sets `flavor: latest=false`, because
metadata-action's `type=semver` otherwise adds `latest` by itself for any final version.

That answer is minutes old by the push, and "Re-run failed jobs" reuses it. So on a tag's own run "Push the checked
image" lists the tags again: with a newer final tag it leaves `latest` alone, and with a newer one in the same line it
leaves `X.Y` alone. `X.Y.Z` is always pushed.

`tests/test_image_version.py` (`test_a_backport_does_not_move_latest_back` and
`test_a_tags_own_run_leaves_the_moving_tags_with_a_newer_release`) checks it in the package, and
`scripts/test_check_template.py` on the template.

## Consequences

- Good: a backport publishes `0.1.5` and `0.1`, and `latest` stays on `0.2.0`.
- Bad: a newer tag counts even if its release failed. Until that release is fixed or its tag is deleted, an older
  line cannot move `latest`.
- Good: `v0.1.4` pushed after `v0.1.5` leaves `0.1` on `0.1.5`.

## When to revisit

Not recorded.

## Sources

- ai-code-auditor `pack-argus-pkg-template-11069be71e`, `pack-argus-pkg-template-0456e712f0`.
- docker/metadata-action v6.2.0, `src/meta.ts` (`latest=auto` for `type=semver`).
