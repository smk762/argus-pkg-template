---
status: proposed
date: 2026-11-21
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [release, image, versioning]
---

# 0007. An image is versioned from its tag, and pushed only after it reports that version

## Context and problem

Packages are versioned by hatch-vcs from git. Inside a Docker build that has failed twice:

- `python:*-slim` has no `git`, so the build failed with a `LookupError` from hatch-vcs in every scaffolded repo
  (argus-pkg-template#1, fixed in #3 by installing git or passing a `VERSION` build-arg).
- `ghcr.io/smk762/argus-scout:0.1.0` reported `0.1.1.dev0+g69730fbd9.d20261121`. The `.dockerignore` dropped
  `.github`, which git tracks, so hatch-vcs saw a dirty tree and bumped to the next dev version. Neither mode
  checked what the image reports (argus-pkg-template#22, argus-scout#25).

## Decision drivers

- An image must report the version of the tag it is published under (argus-pkg-template#22).
- A pretend version set as `ENV` persists in the image and versions any dependency built from source
  (argus-pkg-template#22).
- hatch-vcs ignores `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_<DIST>`. Only the plain variable works
  (argus-pkg-template#3).

## Considered options

1. **Always pass the tag's version as a build-arg, and check the built image before pushing.** Chosen
   (argus-pkg-template#22).
2. **Remove the `version_build_arg` question, now that the build-arg is always wired.** Rejected: it would break the
   answers recorded in argus-herald and argus-puppet, and drop a real choice, a smaller image with no git
   (argus-pkg-template#22).
3. **Check the version with `<cli> version`.** Rejected: the template generates no `cli.py`, and every package has
   `__version__` (argus-pkg-template#22).

## Decision

- The Dockerfile always declares `ARG VERSION=""`. `SETUPTOOLS_SCM_PRETEND_VERSION` is exported only in the subshell
  that builds the wheel, never as `ENV`.
- `release.yml` passes `VERSION` from the tag and builds with `load: true`. A step runs the image, imports the
  package, and compares `__version__` with the tag as PEP 440 versions. The tags are pushed only if they match.
- `.dockerignore` never lists a tracked path.
- `version_build_arg` now only decides whether git is in the image. `false` keeps `.git` and installs git. `true`
  drops both, and a local build with no build-arg reports `0.0.0.dev0`.
- The generated `tests/test_image_version.py` checks the wiring, and that `.dockerignore` drops no tracked file. It
  skips that last check under `version_build_arg: true`, where a dropped file can't change the version
  (argus-pkg-template#23).

## Consequences

- Good: a mis-versioned image fails the release before any tag is pushed.
- Bad: the image is built and loaded on the runner before it is pushed, in two steps.
- Bad: the two `version_build_arg` modes are both kept and both tested.

## When to revisit

Not recorded.

## Sources

- argus-pkg-template#1, #3, #22, #23.
- argus-scout#25.
- `CLAUDE.md`, "Must never happen".
