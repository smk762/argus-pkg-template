---
status: proposed
date: 2026-12-30
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release, image]
---

# 0012. A cortex dispatch rebuilds only an image that is already published

## Context and problem

[ADR-0004](0004-rebuild-the-image-when-argus-cortex-releases.md) rebuilds "the newest final `vX.Y.Z` tag" when
argus-cortex releases. The newest git tag is not the newest release. A tag exists from the moment it is pushed,
while its own run is still building, and it stays if that run fails. On a dispatch `publish-image` skips
`test-install`, so the dispatch gave such a tag its first image and moved `latest` onto it.

The dispatch also chose its tag minutes before it pushed. A release that published in between was then overwritten:
`latest` and `X.Y` went back to the older build. This record refines ADR-0004's choice of tag; the rest of ADR-0004
stands.

## Decision drivers

- An image must not be published for a tag whose build or install test failed or has not finished
  (ai-code-auditor `pack-argus-pkg-template-8dc8f10c65`).
- A rebuild must not move `latest` or `X.Y` back past a newer release that has already published before the push
  begins (the same pack).
- A release's own image must never be the one that is dropped.

## Considered options

1. **Rebuild the newest final tag whose image is in the registry, and check again before the push.** Chosen.
2. **Choose by GitHub Release.** A Release says the version reached PyPI, not that the image was published, and a
   release whose notes step failed would never be rebuilt. Rejected.
3. **A `concurrency` group on the image job.** A group keeps one waiting job: a third run cancels the one waiting,
   which can be a release's own image. It also does not fix the order, since the dispatch has already chosen its
   tag. Rejected.

## Decision

In the generated `release.yml`:

- On a dispatch, `release-tag` logs in to GHCR (`packages: read`) and takes the newest final `vX.Y.Z` tag for which
  `docker manifest inspect <image>:<X.Y.Z>` succeeds. A tag it passes by is named in a notice. With no published
  image there is nothing to rebuild.
- A dispatch replaces an image; a tag's first image comes only from the tag's own run, behind `test-install`.
- On a dispatch, "Push the checked image" first lists the final tags newer than its own. If one has an image
  (with the `-gpu` suffix for that variant), it pushes nothing.
- Residual risk (accepted): OCI/GHCR tag pushes are not atomic compare-and-swap, so a release that publishes in the
  few-second window between the pre-push manifest check and `docker push` completing can still have `latest` or `X.Y`
  overwritten. Closing that window without a `concurrency` group (rejected above) or registry-side CAS is not possible;
  if it happens, re-running the newer release's `publish-image` job restores `latest` and `X.Y`.
- With `gpu_variant`, a dispatch pushes the `-gpu` image only over an existing one. A tag from before the option has
  none, and its Dockerfile ignores `GPU=1`: the build is a CPU image that would have become `latest-gpu`.
- The generated `tests/test_image_version.py` runs both steps' scripts against a stub `git` and `docker`.
  `scripts/test_check_template.py` does the same on the template.

## Consequences

- Good: a failed or unfinished release gets no image from a dispatch, and a slow rebuild cannot undo a newer release.
- Bad: a release whose image job failed is not healed by the next dispatch. Re-run its image job.
- Bad: the registry answers the same for a missing tag and a refused login, so a login fault reads as "no published
  image" and skips the rebuild with notices only.
- Gap (accepted): a release that publishes in the few-second window between the last check and the end of the push
  can still have `latest` or `X.Y` overwritten; re-run the newer release's `publish-image` job to restore them.
- Bad: with `gpu_variant`, `release-tag` looks for the CPU image only. A tag with no `-gpu` image is still built
  with `GPU=1`, and the build is thrown away.
- Not run end to end on GitHub.

## When to revisit

When GitHub's `concurrency` can queue more than one waiting job, or when a dispatch is seen to skip a rebuild it
should have made.

## Sources

- ai-code-auditor `pack-argus-pkg-template-8dc8f10c65`, `pack-argus-pkg-template-dbc414d4bc`.
- `template/.github/workflows/release.yml.jinja`, the `release-tag` job and the "Push the checked image" step.
- [ADR-0004](0004-rebuild-the-image-when-argus-cortex-releases.md).
