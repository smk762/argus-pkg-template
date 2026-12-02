---
status: accepted
date: 2026-11-21
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [image, gpu, copier]
---

# 0009. `gpu_variant` builds a CPU and a `-gpu` image from one Dockerfile

## Context and problem

argus-puppet and argus-curator each hand-rolled the same pair of CPU and CUDA images. Puppet carried it as a local
edit that conflicted on every `copier update` (argus-pkg-template#23).

## Decision drivers

- The same image pair was written twice, outside the template (argus-pkg-template#23).
- An existing package that doesn't use the option must update to the same bytes (`CLAUDE.md`, "Must never happen").
- A new question needs a default, or it prompts on every `copier update` (`CLAUDE.md`, "Gotchas").

## Considered options

1. **A `gpu_variant` question, default `false`, that renders the pair.** Chosen (argus-pkg-template#23).
2. **Keep the pair as per-repo edits.** Rejected: it conflicts on every update (argus-pkg-template#23).

## Decision

With `gpu_variant: true`:

- The Dockerfile takes `ARG GPU=0`. `GPU=1` installs the package's `gpu` extra and `GPU=0` its `cpu` extra. The
  base stays `python:*-slim`.
- `publish-image` is a matrix over the two, with the suffix `-gpu` on the GPU image's tags (`0.1.0-gpu`,
  `latest-gpu`), `fail-fast: false`, and a cache scope per variant.
- The generated `tests/test_image_version.py` checks the matrix, build-args, cache scopes, flavor and `ARG GPU`.

The template does not render what belongs to the package's runtime: the contents of the `cpu` and `gpu` extras, a
CUDA-provider check, a model volume, a non-root user, or compose files.

With `gpu_variant: false`, no rendered file changes.

## Consequences

- Good: a GPU package no longer carries a local edit to its Dockerfile and release workflow.
- Bad: adopting it in a repo with a hand-rolled matrix conflicts once (argus-pkg-template#23, "Adopting it").
- Gap: "`false` changes nothing" was shown once, by rendering five answer sets before and after and diffing them
  (argus-pkg-template#23). No check repeats that. The row is **UNENFORCED** in `CLAUDE.md`.

## When to revisit

Not recorded.

## Sources

- argus-pkg-template#23.
- `CLAUDE.md`, "Must never happen" and "Gotchas".
