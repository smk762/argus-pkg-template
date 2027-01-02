# Architecture decision records

argus-pkg-template's own decisions, one per file, in the MADR format that the suite's
[ADR-0001](https://github.com/smk762/argus-cortex/blob/dev/docs/adr/0001-record-architecture-decisions.md) sets
out. Decisions that span the suite live in
[argus-cortex's `docs/adr/`](https://github.com/smk762/argus-cortex/tree/dev/docs/adr). SUITE.md's "ADRs"
section says when a change needs one.

These are the records for the template itself. The `docs/adr/` that a scaffolded package starts with is
`template/docs/adr/`.

Start a new record from [`0000-template.md`](0000-template.md) with the next free number, and add it to this table. An
accepted ADR is never edited: a change of mind is a new ADR that supersedes it, and only the old one's `status` and
`superseded-by` change.

| ADR | Title | Status | Date |
|---|---|---|---|
| [0001](0001-remap-jinja-delimiters.md) | Remap Jinja's delimiters to `[[ ]]` / `[% %]` / `[# #]` | accepted | 2026-07-01 |
| [0002](0002-release-is-a-top-level-workflow-in-each-package.md) | The release workflow is a top-level workflow in each package, not a call into argus-ci | accepted | 2026-07-01 |
| [0003](0003-testpypi-never-withholds-the-real-release.md) | The TestPyPI rehearsal never withholds the real release | accepted | 2026-07-22 |
| [0004](0004-rebuild-the-image-when-argus-cortex-releases.md) | Rebuild the published image when argus-cortex releases | accepted | 2026-11-01 |
| [0005](0005-the-template-has-its-own-ci-and-names-what-enforces-each-rule.md) | The template renders itself in CI, and each rule names what enforces it | accepted | 2026-11-16 |
| [0006](0006-derive-workflow-python-versions-from-python-min.md) | Derive the workflows' Python versions from `python_min` | accepted | 2026-11-21 |
| [0007](0007-an-image-is-versioned-from-its-tag-and-checked-before-push.md) | An image is versioned from its tag, and pushed only after it reports that version | accepted | 2026-11-21 |
| [0008](0008-only-a-final-release-moves-latest.md) | Only a final release moves an image's `latest` | accepted | 2026-11-21 |
| [0009](0009-gpu-variant-builds-both-images-from-one-dockerfile.md) | `gpu_variant` builds a CPU and a `-gpu` image from one Dockerfile | accepted | 2026-11-21 |
| [0010](0010-github-release-after-pypi-from-the-changelog.md) | Create the GitHub Release after PyPI, with notes from the CHANGELOG | accepted | 2026-10-26 |
| [0011](0011-ship-docs-adr-as-a-checked-copy-of-cortexs-template.md) | Ship `docs/adr/` in every package, with the ADR template a checked copy of argus-cortex's | accepted | 2026-11-30 |
| [0012](0012-a-cortex-dispatch-rebuilds-only-a-published-image.md) | A cortex dispatch rebuilds only an image that is already published | proposed | 2026-12-30 |
| [0013](0013-only-the-newest-final-release-moves-latest.md) | Only the newest final release moves an image's `latest` | proposed | 2026-12-30 |
| [0014](0014-a-release-tag-must-be-on-its-release-branch.md) | A tag publishes only from its release branch | proposed | 2026-12-31 |
| [0015](0015-a-tag-without-release-notes-publishes-nothing.md) | A tag without release notes publishes nothing | proposed | 2027-01-01 |
| [0016](0016-python-312-floor-and-images-on-313.md) | The package floor is 3.12, and every image runs on 3.13 | proposed | 2027-01-02 |

`0000-template.md` is the template, not a decision.
