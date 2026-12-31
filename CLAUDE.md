# CLAUDE.md — argus-pkg-template

Guidance for AI agents working in this repo. Human-facing usage lives in [README.md](README.md).

## What this is

A [Copier](https://copier.readthedocs.io) template that scaffolds new Python packages for the [Argus suite](https://github.com/smk762?tab=repositories&q=argus) with the suite's shared conventions (uv tooling, `hatch-vcs` versioning, ruff config, the `argus-ci` reusable CI workflow, PyPI+GHCR release). Existing repos pull updates with `copier update`, so **a change here propagates across the whole suite**.

## Argus suite
<!-- argus-suite: keep this block; argus-ci checks for it -->
This repo is part of the Argus suite. The suite map below lists every sibling and what it owns; check it before
building something a sibling may already do. **On every release, update this repo's row and capabilities in
argus-cortex's SUITE.md** (a PR to argus-cortex in the same release).

@../argus-core/SUITE.md

Not checked out? Read https://github.com/smk762/argus-cortex/blob/dev/SUITE.md

## Must never happen

Each row names what enforces it. An **UNENFORCED** row is a known gap: when one bites, add a check, not more prose.

| Never | Enforced by |
|---|---|
| A render that fails, or whose package doesn't install, lint or pass its tests, with `has_cli` / `has_server` / `gpu_variant` on or off | `render.yml` (a matrix over `has_cli` x `has_server` x `python_min`, plus two `gpu_variant: true` entries) |
| A rendered workflow actionlint rejects | `render.yml` (actionlint on every render) |
| `gpu_variant: false` changing a rendered file (an existing package must update to the same bytes) | **UNENFORCED**: render before/after with `--defaults --data-file` and `diff -r` (only `.copier-answers.yml` may differ) |
| A question with no `default` and no `when:` (it breaks non-interactive scaffolds and prompts on every `copier update`) | `scripts/check_template.py`, which allows only `project_name` and `description` to be asked |
| A question, task or migration that needs `copier --trust` (it lets the template run code on every machine and runner that renders it) | `scripts/test_check_template.py::test_no_render_needs_copiers_trust` |
| README's questions table out of step with `copier.yml` | `scripts/check_template.py` |
| Stock `{{ }}` / `{% %}` in a template file (copied through as literal text) | `scripts/check_template.py --rendered` |
| A seed CLAUDE.md without the argus-suite block, or linking the suite map on `main` | `scripts/check_template.py --rendered` |
| The release workflow made a call into argus-ci | PyPI refuses trusted publishing from a reusable workflow (its `job_workflow_ref` check) |
| A generated workflow testing a Python outside `requires-python` (a hard-coded 3.11 failed argus-scout's first release) | `render.yml` renders `python_min` 3.11 and 3.12; the package's `tests/test_workflows.py` |
| A generated image reporting a different version than its tag (argus-scout 0.1.0 shipped as `0.1.1.dev0+g<sha>.d<date>`) | The generated release builds with `VERSION` from the tag and pushes only after the image reports it; the package's `tests/test_image_version.py` (build-arg wired, `.dockerignore` drops no tracked file) |
| A pre-release tag (`v0.2.0-rc1`) or a backport (`v0.1.5` after `v0.2.0`) moving a generated image's `latest` (the `v*` trigger matches it; argus-forge and argus-puppet each patched this locally) | The package's `tests/test_image_version.py`: `test_only_a_final_release_moves_latest` and `test_a_backport_does_not_move_latest_back` |
| A cortex dispatch publishing an image for a tag whose release failed or is still running, or pushing a rebuild over a release published meanwhile (ADR-0012) | The generated release rebuilds the newest final tag that has an image and checks again before the push; `scripts/test_check_template.py` (on the template) and the package's `tests/test_image_version.py` (on a render) run both scripts against a stub `git` and `docker` |
| A tag on a commit that is not on its release branch (`main` for a final, `dev` or `main` for a pre-release) publishing anything, or a cortex dispatch rebuilding one (ADR-0014) | The generated release's `build` job, which every publishing job waits for, and `release-tag` on a dispatch; `scripts/test_check_template.py` (on the template) and the package's `tests/test_workflows.py::test_a_tag_must_be_on_the_release_branch` and `tests/test_image_version.py::test_a_cortex_dispatch_passes_by_a_tag_that_is_not_on_main` (on a render) run the scripts |
| A release tag with no GitHub Release (argus-echo v0.1.0's workflow had no job for one), or a Release with empty notes | The generated release's `github-release` job, after `publish-pypi`, with notes from the version's `CHANGELOG.md` section (it fails without one); the package's `tests/test_workflows.py::test_a_tag_gets_a_github_release_after_pypi`. `CHANGELOG.md` is seeded on `copier copy` only (`_skip_if_exists`) |
| A TestPyPI failure withholding the PyPI publish or the GitHub Release (ADR-0003; `github-release` had no status check of its own, so the failed ancestor skipped it) | `scripts/test_check_template.py` (on the template) and the package's `tests/test_workflows.py` (on a render): `test_a_testpypi_failure_withholds_neither_pypi_nor_the_release` in both |
| `copier update` overwriting a repo's ADR index or its ADRs | `docs/adr/README.md` is in `_skip_if_exists`; `render.yml`'s `update` job writes an ADR and an index row, changes the template, updates, and checks both survive |
| A `docs/adr/0000-template.md` that drifts from argus-cortex's `docs/adr/0000-template.md` (it is a copy, with `deciders` and the owner in the ADR-0001 link templated; the rendered text is cortex's) | `scripts/check_template.py --cortex-adr-template`, which `render.yml` runs against cortex's file on `dev`: a cortex change to the template fails this repo's CI until the copy follows |
| A render without the Hypothesis setup: `hypothesis` in the `dev` extra, or a `tests/conftest.py` that registers the `ci`, `dev` and `deep` profiles and loads one from `HYPOTHESIS_PROFILE` | `scripts/check_template.py --rendered` |
| A seed whose Branches text differs from the suite's shared rule | **UNENFORCED** |

## Layout

- `copier.yml` — questions + `_envops`. **Critical:** Jinja delimiters are remapped to `[[ ]]` / `[% %]` / `[# #]` so that GitHub Actions `${{ }}` and Docker `{{ }}` pass through workflow templates untouched. Use those delimiters, not the stock `{{ }}`.
- `template/` — the scaffold (`_subdirectory: template`). Every file is `*.jinja` and is rendered on `copier copy`. Filenames themselves template: `src/[[ package_name ]]/`.
- `README.md` — documents the questions table (CI checks it matches `copier.yml`).
- `docs/adr/` — this repo's own decision records (ADRs). Not part of the scaffold: a package's `docs/adr/` comes from `template/docs/adr/`.
- `scripts/check_template.py` — the template's own checks; `.github/workflows/render.yml` runs them with a render matrix.

## Working on the template

- **Test a render before committing.** A broken Jinja expression only surfaces at scaffold time. CI (`render.yml`) renders every flag combination, but a local render is faster:
  ```bash
  uvx copier copy . /tmp/scaffold-test --data project_name=argus-x --data description="x" --defaults
  ```
  Try it with `has_cli` / `has_server` / `gpu_variant` on and off — those flags gate whole blocks (`[% if has_server %]…[% endif %]`).
- **Run the tests** (the checks in `scripts/`, which also run the release workflow's scripts against stubs):
  ```bash
  uv run --no-project --with pyyaml --with pytest python -m pytest -q scripts
  ```
  `render.yml` runs the same file with `python -m unittest`. A generated package has its own tests: `make install test` in a render.
- `uvx ruff@0.15.16 check` lints `scripts/` (config in `ruff.toml`); `render.yml`'s `checks` job runs it.
- Conditional fields use `when:` in `copier.yml` (e.g. `cli_name` only when `has_cli`). Whitespace in `[% if %]` blocks is load-bearing in rendered output (pyproject/Dockerfile) — match the existing style.
- The **release** workflow is intentionally a top-level workflow, not a call into `argus-ci`: PyPI trusted publishing can't run inside a reusable workflow.
- The argus-ci calls in `template/.github/workflows/` pin a release by commit SHA (argus-ci ADR-0014 retired `@v1`). Dependabot doesn't read `.jinja` files, so raise all five here by hand after an argus-ci release; a scaffolded repo's own `dependabot.yml` raises its copy. The third-party actions in `release.yml.jinja` are pinned the same way and also need raising by hand.
- When you add a new templated file, no registration is needed — Copier renders everything under `template/`. Just make sure it uses the remapped delimiters.

## Branches

`dev` is the default branch and the base for every PR. Cut feature branches from `origin/dev` and bring them up to date by merging `origin/dev`, never `main`. Never push work to `main` or open a PR against it, except the release PR from `dev`: `main` must never be ahead of `dev`, with one exception. A release fast-forwards `main` to a `dev` commit that passed CI (`git push origin origin/dev:main`), then tags it. If `main` is protected, the release is a reviewed PR from `dev` into `main`, and merging it leaves a merge commit on `main` alone. That merge commit is the one exception to the rule: it leaves `main` one commit ahead of `dev` with an identical tree. Leave it there and don't merge `main` back into `dev`. Anything else on `main` that `dev` lacks is a mistake (`git diff origin/dev origin/main` must be empty). Once `main` carries such a commit it can't be fast-forwarded, so later releases are PRs too.

## Gotchas

- Existing suite repos have recorded answers in their `.copier-answers.yml`; a new question with no sensible default will prompt on every `copier update`.
- Editing `template/CLAUDE.md.jinja` changes the CLAUDE.md that *future* repos get — it is the seed, not the suite's per-repo guides.
