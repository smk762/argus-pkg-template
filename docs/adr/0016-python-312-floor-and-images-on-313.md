---
status: proposed
date: 2027-01-02
deciders: [smk762]
supersedes: []
superseded-by: []
tags: [ci, image]
---

# 0016. The package floor is 3.12, and every image runs on 3.13

## Context and problem

The template still offered `python_min` 3.11 and built the image `FROM python:[[ python_min ]]-slim`. The suite
has dropped 3.11: every scaffolded package already answers `python_min: 3.12`, and argus-proof builds its image
on 3.13 (argus-pkg-template#44, argus-pkg-template#45, argus-proof#239). A new package that kept the old default
started on 3.11, and `copier update` of a package whose Dockerfile already said `python:3.13-slim` conflicted
with the template's `python_min` base.

[ADR-0006](0006-derive-workflow-python-versions-from-python-min.md) still holds: CI and the release test
`python_min` and the next minor. This record changes which values `python_min` may take, and stops deriving the
image's Python from it.

## Decision drivers

- A new package should start on the suite's current floor (argus-pkg-template#44).
- Images run on 3.13 while the package floor stays 3.12 (argus-proof#239, argus-pkg-template#45).
- Offering `python_min` 3.13 makes ADR-0006's next-minor rule test 3.14.

## Considered options

1. **Default `python_min` to 3.12, offer 3.12 and 3.13, and build every image on 3.13.** Chosen.
2. **Keep deriving the image from `python_min`.** A 3.12 package would then run on 3.12, and proof's hand-set
   `python:3.13-slim` would keep conflicting. Rejected (argus-pkg-template#45).
3. **Offer only 3.12.** Avoids testing 3.14, but a package that wants a 3.13 floor could not say so. Rejected.

## Decision

`copier.yml` defaults `python_min` to `3.12` and offers `3.12` and `3.13`. `render.yml` renders both.
`template/Dockerfile.jinja` is `FROM python:3.13-slim`. `scripts/check_template.py --rendered` fails a render
whose Dockerfile is anything else. The generated `tests/test_image_version.py::test_the_image_runs_on_python_313`
fails when an official Python base in the package is not 3.13. A stage name, digest pin, ARG, or a
non-Python image such as GDAL still passes.

## Consequences

- Good: a new package matches the suite floor, and `copier update` stops fighting a 3.13 image.
- Bad: a package that still records `python_min: 3.11` cannot update until it raises the answer.
- Bad: `python_min` 3.13 tests 3.13 and 3.14.

## When to revisit

When the suite drops 3.12, or when images move off 3.13.

## Sources

- argus-pkg-template#44.
- argus-pkg-template#45.
- argus-proof#239.
- ADR-0006.
