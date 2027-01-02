# argus-pkg-template

A [Copier](https://copier.readthedocs.io) template for new Python packages in the
[Argus suite](https://github.com/smk762?tab=repositories&q=argus). It bakes in the
suite's conventions so repos start consistent and stay that way via `copier update`.

Why the suite is built this way, and what it costs to run:
[One release pipeline for sixteen packages](https://dragonhound.dev/updates/2026-11-27-one-release-pipeline/).

What you get:

- `uv`-based tooling (`Makefile`, editable installs, `uv build`)
- `hatchling` + `hatch-vcs` — versions derived from git tags, no hand-edited version strings
- `ruff` lint/format config matching the rest of the suite
- **CI** wired to the shared [`argus-ci`](https://github.com/smk762/argus-ci) reusable workflow
- **Docs check** (`docs.yml` → argus-ci `docs-check.yml`): generated `docs/cli.md` must match the Typer CLI (`make docs` regenerates it), and published docs are scanned for private IPs, paths and emails
- **Release** to PyPI (OIDC trusted publishing) + GHCR on `v*` tags
  - kept as a *top-level* workflow because PyPI trusted publishing can't run inside a reusable workflow
- `src/` layout, `py.typed`, a smoke test, MIT license
- [Hypothesis](https://hypothesis.readthedocs.io) for property tests: the `dev` extra, `tests/conftest.py` with the
  suite's profiles (`ci` runs a fixed set of examples, `dev` explores, `HYPOTHESIS_PROFILE=deep` runs thousands), and
  one example in `tests/test_image_version.py`
- a starter `CLAUDE.md` — agent orientation seeded with the suite conventions, ready to flesh out
- `docs/adr/` — the suite's ADR template and an empty index. `copier update` refreshes the template but never the index (`_skip_if_exists`), and leaves a repo's own ADRs alone
- `.github/CODEOWNERS` — `github_owner` owns the workflows and the agent instructions. Seeded once: `copier update` never changes an existing one (`_skip_if_exists`)

## Create a new package

```bash
uvx copier copy gh:smk762/argus-pkg-template ../argus-newthing
cd ../argus-newthing
git init && git add -A && git commit -m "Scaffold from argus-pkg-template"
gh repo create smk762/argus-newthing --public --source=. --push
```

## Update an existing package to the latest conventions

From inside a repo that was scaffolded from this template:

```bash
uvx copier update
```

Copier replays your recorded answers (`.copier-answers.yml`) and merges template
changes — handy for propagating CI/release/tooling updates across the suite.

## Which version of the template you get

Both commands take the newest commit on `dev`. To scaffold or update from a
commit you have reviewed, name it:

```bash
uvx copier copy --vcs-ref <commit> gh:smk762/argus-pkg-template ../argus-newthing
uvx copier update --vcs-ref <commit>
```

Copier records the commit it used as `_commit` in `.copier-answers.yml`; commit
that file.

Never pass `--trust`. It lets a template run its own code on your machine, and
this one has none to run: no tasks, no migrations, no Jinja extensions. If
Copier ever asks for `--trust` here, read what `copier.yml` gained first.

## Questions

| Question            | Default                          | Purpose                                             |
| ------------------- | -------------------------------- | --------------------------------------------------- |
| `project_name`      | —                                | Distribution / pip name (e.g. `argus-widget`).      |
| `package_name`      | `project_name` with `-`→`_`      | Python import name.                                 |
| `description`       | —                                | One-liner for pyproject + README.                   |
| `site_slug`         | `project_name` without a leading `argus-` | Package page `dragonhound.dev/packages/<slug>/` and docs page: PyPI `Homepage`/`Documentation` and the README badges. |
| `demo_url`          | blank                            | Live demo URL: adds a `Demo` project URL and a README badge when set. |
| `author`            | `smk762`                         | Author in pyproject and LICENSE.                    |
| `github_owner`      | `smk762`                         | GitHub owner used in links and the argus-ci workflow calls. |
| `brand_mark`        | `false`                          | README title is the package lockup from argus-cortex `brand/` (light/dark). Turn on once `brand/packages/<name>/` exists. |
| `python_min`        | `3.12`                           | Minimum Python; CI and release test it and the next minor. |
| `has_cli`           | `true`                           | Adds a Typer `cli` extra + console script.          |
| `cli_name`          | `project_name`                   | Console script name (asked only when `has_cli`).    |
| `has_server`        | `false`                          | Adds a FastAPI `server` extra + Docker `CMD`.       |
| `test_extras`       | `dev`                            | Extras installed for tests / CI.                    |
| `ruff_pin`          | `0.15.16`                        | Pin ruff (blank = latest).                          |
| `post_test`         | `""`                             | Optional CI command after pytest (e.g. a schema check). |
| `dockerfile`        | `Dockerfile`                     | Dockerfile used by the release image build.         |
| `image_name`        | `project_name`                   | GHCR image name.                                    |
| `version_build_arg` | `false`                          | Keep git out of the image entirely (see below); the release always passes `VERSION`. |
| `gpu_variant`       | `false`                          | Also build and publish a CUDA image, `<tag>-gpu` (see below). |

## How the image gets its version

The release builds the image with the tag as the `VERSION` build-arg, then runs
the loaded image, imports the package and compares its `__version__` to the tag
(as PEP 440 versions, so `v0.3.0-rc1` matches `0.3.0rc1`). Only a match is
pushed. The Dockerfile hands `VERSION` to hatch-vcs as
`SETUPTOOLS_SCM_PRETEND_VERSION` in the one shell that builds the package's
wheel, never as an `ENV`: that would persist in the image and also version any
dependency built from source. It must be the plain spelling — hatch-vcs passes
no dist name to setuptools-scm, so `SETUPTOOLS_SCM_PRETEND_VERSION_FOR_<DIST>`
is ignored.

`version_build_arg` only decides what a build *without* the build-arg does:

- **`false`** (default) — a local `docker build .` versions from git, so `.git`
  stays in the build context and the image installs the `git` binary, which
  `python:*-slim` does not ship.
- **`true`** — no git at all: `.dockerignore` excludes `.git`, the release job
  checks out at `fetch-depth: 1`, and a local build with no build-arg falls back
  to `0.0.0.dev0`.

With `false`, `.dockerignore` must never list a path git tracks (`.github`,
`docs`, ...). Git inside the build sees it deleted and versions the image as a
dirty dev build (`X.Y.(Z+1).dev0+g<sha>.d<date>`). With `true` there is no git
in the build, so an allow-list `.dockerignore` (`*`, then `!src/` ...) is fine.
The generated `tests/test_image_version.py` checks the first (skipping it under
`true`), and that the build-arg stays wired either way.

## Only the newest final release moves `latest`

The release triggers on `v*`, so it also runs for a pre-release tag such as
`v0.2.0-rc1`. That tag publishes `0.2.0-rc1` but never moves `latest` (or
`latest-gpu`): the `latest` entry carries
`enable=${{ needs.release-tag.outputs.final == 'true' }}`. A backport doesn't
move it either: `v0.1.5` pushed after `v0.2.0` publishes `0.1.5` and `0.1`, and
`latest` stays on `0.2.0`. The push step lists the tags again, so a slow or
re-run release doesn't move `latest`, or its own `X.Y`, off a newer one. Before this, the template moved `latest` on every tag; argus-forge and argus-puppet each
patched it locally, and a `copier update` now brings the same guard. The
generated `tests/test_image_version.py` checks it.

## GPU image (`gpu_variant`)

For a package that runs on CUDA when it can (ONNX Runtime, torch) and on CPU
otherwise. With `gpu_variant: true`:

- the Dockerfile takes `ARG GPU=0`. `GPU=1` installs the package's `gpu` extra,
  the default `GPU=0` its `cpu` extra (on top of `server` when `has_server`).
  Declare both in `pyproject.toml`; for ONNX Runtime they are `onnxruntime` and
  `onnxruntime-gpu`, which share one module directory, so install exactly one.
  The base stays `python:*-slim`: CUDA and cuDNN can come as NVIDIA's pip wheels
  (`onnxruntime-gpu[cuda,cudnn]`).
- the release's `publish-image` job is a two-entry matrix: the CPU image keeps
  its tags, the CUDA image gets the same tags with `-gpu` (`0.1.0-gpu`,
  `0.1-gpu`, `latest-gpu`). Each variant has its own GHA cache scope, passes
  `GPU` and the tag's version as build-args, and is checked (it reports the
  tag's version) and pushed on its own (`fail-fast: false`).

Off, the rendered files are exactly what they were before the question existed
(apart from `gpu_variant: false` in `.copier-answers.yml`).

What stays a local edit: anything specific to the package's runtime — the
extras' contents, a check that the CUDA provider really loaded, a model volume,
a non-root user, a compose file with a `gpu` profile.

Adopt it in an existing repo:

```bash
uvx copier update --data gpu_variant=true
```

then resolve any conflicts in `Dockerfile` and `.github/workflows/release.yml`
in favour of the template's GPU blocks (a hand-rolled GPU matrix from before
this option conflicts once; later updates merge cleanly), make sure
`pyproject.toml` has `cpu` and `gpu` extras, and run `make test`.

## Python versions

`python_min` sets `requires-python`, ruff's target, and the versions CI and
the release's `test-install` job run on: `python_min` and the next minor.
The image is `python:3.13-slim` whatever `python_min` is. The generated
`tests/test_workflows.py` fails if a workflow names a Python outside
`requires-python`.
