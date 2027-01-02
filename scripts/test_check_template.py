"""Unit tests for the template checks (stdlib unittest). Run from the repo root:
``python -m unittest scripts/test_check_template.py``."""
import contextlib
import io
import os
import re
import runpy
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import check_template as ct

RELEASE = ct.ROOT / "template" / ".github" / "workflows" / "release.yml.jinja"


def release_jobs() -> dict:
    """The jobs of the template's release workflow, read without a render: its Jinja tags are dropped, which keeps
    both arms of an ``[% if %]``. Good for what no tag touches, such as a job's ``needs`` and ``if``."""
    text = (ct.ROOT / "template" / ".github" / "workflows" / "release.yml.jinja").read_text()
    return yaml.safe_load(re.sub(r"\[\[.*?\]\]", "0", re.sub(r"\[%.*?%\]", "", text)))["jobs"]


def template_functions(test_file: str, *names: str, imports: str) -> dict:
    """The functions *names* of a generated package's ``tests/`` file, loaded without a render and without the file's
    own imports (pytest, hypothesis), which this repo's checks don't install."""
    source = re.sub(r"\[%.*?%\]", "", (ct.ROOT / "template" / "tests" / test_file).read_text())
    functions = re.findall(rf"^def (?:{'|'.join(names)})\(.*?(?=^(?:def|@)|\Z)", source, re.MULTILINE | re.DOTALL)
    with tempfile.TemporaryDirectory() as d:
        module = Path(d) / "functions.py"
        module.write_text("\n".join([imports, *functions]))
        return runpy.run_path(str(module))


class Checks(unittest.TestCase):
    def test_a_question_needs_a_default_or_when(self):
        qs = {"project_name": {}, "a": {"default": "x"}, "b": {"when": "[[ x ]]"}, "c": {"type": "str"}}
        self.assertEqual(ct.unanswerable(qs), ["c"])

    def test_no_render_needs_copiers_trust(self):
        """`--trust` lets a template run its own code. render.yml renders a pull request's copy of this one."""
        config = yaml.safe_load((ct.ROOT / "copier.yml").read_text())
        self.assertEqual({"_tasks", "_migrations", "_jinja_extensions"} & config.keys(), set())
        self.assertNotIn("--trust", (ct.ROOT / ".github" / "workflows" / "render.yml").read_text())
        self.assertNotRegex((ct.ROOT / "README.md").read_text(), r"copier (copy|update)[^\n]*--trust")

    def test_shorthand_questions_become_dicts_that_keep_their_default(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "copier.yml"
            f.write_text("_min: 1\na: my-pkg\nb: false\nc: 0\nd: [x, y]\ne:\nf:\n  type: str\n")
            qs = ct.questions(f)
        self.assertEqual(qs, {"a": {"default": "my-pkg"}, "b": {"default": False}, "c": {"default": 0},
                              "d": {"default": ["x", "y"]}, "e": {}, "f": {"type": "str"}})
        self.assertEqual(ct.unanswerable(qs), ["e", "f"])

    def test_the_site_slug_drops_only_a_leading_argus(self):
        expression = ct.questions()["site_slug"]["default"].removeprefix("[[").removesuffix("]]").strip()
        for name, slug in (("argus-widget", "widget"), ("argus-foo-argus-bar", "foo-argus-bar"),
                           ("my-argus-x", "my-argus-x"), ("widget", "widget")):
            # Plain enough to be Python as well as Jinja, so no Jinja is needed here.
            self.assertEqual(eval(expression, {"project_name": name}), slug)

    def test_the_live_demo_badge_escapes_its_host_for_shields_io(self):
        """shields.io splits label-message-colour on `-` and reads `_` as a space; doubled, each is itself."""
        [filters] = re.findall(r"badge/live_demo-\[\[ demo_url (.*?) \]\]-", (ct.ROOT / "template" / "README.md.jinja").read_text())
        message = "https://my-demo_1.example.dev/"
        for old, new in re.findall(r"\| replace\('(.*?)', '(.*?)'\)", filters):
            message = message.replace(old, new)
        self.assertEqual(message, "my--demo__1.example.dev")

    def test_stray_looks_inside_a_render_that_sits_under_a_git_or_venv_directory(self):
        with tempfile.TemporaryDirectory() as d:
            for ancestor in (".git", ".venv"):
                rendered = Path(d) / ancestor / "out"
                (rendered / ".git").mkdir(parents=True)
                (rendered / ".venv").mkdir()
                (rendered / "README.md").write_text("# {{ project_name }}\n")
                (rendered / ".git" / "x").write_text("{{ project_name }}\n")
                (rendered / ".venv" / "x").write_text("{{ project_name }}\n")
                self.assertEqual(ct.stray(rendered, {"project_name"}), ["README.md:1: # {{ project_name }}"])

    def test_stray_stock_delimiters_are_found_but_actions_and_docker_patterns_are_not(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "release.yml").write_text(
                "group: ci-${{ github.ref }}\ntype=semver,pattern={{major}}.{{minor}},value=${{ x }}\n")
            self.assertEqual(ct.stray(Path(d), {"project_name"}), [])
            (Path(d) / "README.md").write_text("# {{ project_name }}\n{% if x %}\n")
            self.assertEqual(len(ct.stray(Path(d), {"project_name"})), 2)

    def test_stray_finds_a_question_that_is_not_the_first_thing_in_the_braces(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "Makefile").write_text(
                "a {{ '[' ~ test_extras ~ ']' }}\nb {{ 1 if has_cli else 0 }}\nc {{version}} ${{ has_cli }}\n")
            self.assertEqual(len(ct.stray(Path(d), {"test_extras", "has_cli", "version_build_arg"})), 2)
            self.assertEqual(ct.stray(Path(d), set()), [])

    def test_the_seed_keeps_the_suite_block_and_the_dev_link(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(len(ct.seed(Path(d))), 1)
            (Path(d) / "CLAUDE.md").write_text("<!-- argus-suite -->\nhttps://github.com/x/argus-cortex/blob/main/SUITE.md\n")
            self.assertEqual(len(ct.seed(Path(d))), 2)
            (Path(d) / "CLAUDE.md").write_text(
                "<!-- argus-suite -->\nx/argus-cortex/blob/dev/SUITE.md\nx/argus-cortex/blob/main/SUITE.md\n")
            self.assertEqual(ct.seed(Path(d)), ["the rendered CLAUDE.md links the suite map on main"])

    def test_the_generated_dockerignore_check_reads_patterns_as_docker_does(self):
        """Runs the generated package's `_ignored`, whose `*` used to cross `/`."""
        ignored = template_functions("test_image_version.py.jinja", "_matches", "_ignored", imports="import fnmatch")["_ignored"]
        for path, pattern, dropped in (("README.md", "*.md", True), ("docs/x.md", "*.md", False),
                                       ("docs/x.md", "docs*", True), ("a/b/x.pyc", "**/*.pyc", True),
                                       ("src/build/x.py", "build", False)):
            self.assertIs(ignored(path, [pattern]), dropped, (path, pattern))

    def test_the_generated_python_version_check_rejects_an_unquoted_version(self):
        """YAML reads a bare 3.10 as 3.1, which the check then called outside `requires-python`."""
        versions = template_functions("test_workflows.py.jinja", "_python_versions", imports="import json")["_python_versions"]
        for bare in ("python-version: 3.10", "python-version: ['3.12', 3.10]", "python-versions: '[3.10]'"):
            with self.assertRaisesRegex(AssertionError, "quote the version"):
                versions(yaml.safe_load(bare))
        quoted = "a: {python-version: '3.10'}\nb: {python-version: ['3.11']}\nc: {python-versions: '[\"3.12\"]'}"
        self.assertEqual(versions(yaml.safe_load(quoted)), ["3.10", "3.11", "3.12"])

    def test_a_render_keeps_the_hypothesis_dependency_and_profiles(self):
        conftest = ('settings.register_profile("ci", derandomize=True)\nsettings.register_profile("dev")\n'
                    'settings.register_profile("deep")\nsettings.load_profile(os.environ.get("HYPOTHESIS_PROFILE"))\n')
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(len(ct.property_tests(Path(d))), 2)  # no pyproject.toml, no conftest
            (Path(d) / "tests").mkdir()
            (Path(d) / "pyproject.toml").write_text(
                '[project.optional-dependencies]\ndev = ["pytest>=8.0", "hypothesis>=6.100"]\n')
            (Path(d) / "tests" / "conftest.py").write_text(conftest)
            self.assertEqual(ct.property_tests(Path(d)), [])
            (Path(d) / "pyproject.toml").write_text(
                '[project.optional-dependencies]\ndev = ["pytest>=8.0", "hypothesis-jsonschema"]\n')
            self.assertEqual(len(ct.property_tests(Path(d))), 1)
            (Path(d) / "tests" / "conftest.py").write_text(conftest.replace('"deep"', '"long"').replace("load_", "get_"))
            self.assertEqual(len(ct.property_tests(Path(d))), 3)

    def test_only_the_pypi_jobs_can_mint_an_oidc_token(self):
        text = RELEASE.read_text()
        self.assertNotIn("id-token", text[:text.index("\njobs:")])  # nothing at workflow level
        holders = {name for name, job in release_jobs().items() if "id-token" in job.get("permissions", {})}
        self.assertEqual(holders, {"publish-testpypi", "publish-pypi"})

    def test_python_min_defaults_to_312_and_drops_311(self):
        q = yaml.safe_load((ct.ROOT / "copier.yml").read_text())["python_min"]
        self.assertEqual(q["default"], "3.12")
        self.assertEqual(q["choices"], ["3.12", "3.13"])
        matrix = (ct.ROOT / ".github" / "workflows" / "render.yml").read_text()
        self.assertIn('python_min: ["3.12", "3.13"]', matrix)
        self.assertNotIn("3.11", matrix)

    def test_the_image_builds_on_313_whatever_python_min(self):
        text = (ct.ROOT / "template" / "Dockerfile.jinja").read_text()
        self.assertRegex(text, r"(?m)^FROM python:3\.13-slim\s*$")
        self.assertNotIn("python_min", text)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertEqual(ct.image_python(root), ["the render has no readable Dockerfile"])
            (root / "Dockerfile").write_text("FROM python:3.12-slim\n")
            self.assertEqual(len(ct.image_python(root)), 1)
            (root / "Dockerfile").write_text("FROM python:3.13-slim\n")
            self.assertEqual(ct.image_python(root), [])

    def test_every_action_in_the_template_is_pinned_to_a_commit(self):
        """argus-ci's `actions-pinned` check fails a package on a tag or a branch such as `release/v1`."""
        for workflow in sorted(RELEASE.parent.glob("*.jinja")):
            for uses in re.findall(r"uses: (.+)", workflow.read_text()):
                self.assertRegex(uses, r"@[0-9a-f]{40} # v\d+\.\d+\.\d+$", workflow.name)

    def test_render_yml_pins_the_tools_it_fetches(self):
        """An unpinned `uvx copier` could change what the `update` job proves with no change to this repo."""
        text = (ct.ROOT / ".github" / "workflows" / "render.yml").read_text()
        tools = re.findall(r"^[^#\n]*?\buvx (\S+)", text, re.MULTILINE)
        self.assertEqual({re.split("[@=]", tool)[0] for tool in tools}, {"copier", "ruff"})
        for tool in tools:
            self.assertRegex(tool, r"^[a-z]+(@|==)\d+(\.\d+)+$")
        images = re.findall(r"docker run .*? (\S+/\S+:\d\S*)", text)
        self.assertEqual(len(images), 1)
        self.assertRegex(images[0], r":[\d.]+@sha256:[0-9a-f]{64}$")

    def test_the_adr_template_may_differ_from_cortex_only_in_wrapping(self):
        cortex = ("---\ndeciders: [smk762]\n---\n\nAdd a row. See the suite's\n[ADR-0001](https://github.com/smk762/"
                  "argus-cortex/blob/dev/docs/adr/0001-record-architecture-decisions.md) for\nthe rules.\n")
        ours = cortex.replace("for\nthe rules.", "for the\nrules.")
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("no readable docs/adr/0000-template.md", ct.adr_template_drift(Path(d), cortex)[0])
            adr = Path(d) / "docs" / "adr"
            adr.mkdir(parents=True)
            (adr / "0000-template.md").write_text(ours)
            self.assertEqual(ct.adr_template_drift(Path(d), cortex), [])
            (adr / "0000-template.md").write_text(ours.replace("Add a row.", "Add a line."))
            self.assertEqual(len(ct.adr_template_drift(Path(d), cortex)), 1)
            # A relative link, which is dead outside cortex, is drift too.
            (adr / "0000-template.md").write_text(
                "---\ndeciders: [smk762]\n---\n\nAdd a row. See [ADR-0001](0001-record-architecture-decisions.md) for the rules.\n")
            self.assertEqual(len(ct.adr_template_drift(Path(d), cortex)), 1)

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_a_pep_440_pre_release_tag_gets_a_pre_release(self):
        """The generated package's tests/test_image_version.py checks every spelling against `packaging`."""
        [script] = [s["run"] for s in release_jobs()["github-release"]["steps"] if "gh release create" in s.get("run", "")]
        decide = script[:script.index("if gh release view")] + 'echo "$prerelease"'
        for tag, pre in (("v1.2.0", False), ("v1.2.0.post1", False), ("v1.2.0-rc1", True), ("v1.2.0rc1", True),
                         ("v1.2.0a", True), ("v1.2.0.pre1", True), ("v1.2.0.dev1", True)):
            out = subprocess.run(["bash", "--norc", "-e", "-c", decide], check=True, capture_output=True, text=True,
                                 env={"GITHUB_REF_NAME": tag, "PATH": os.environ["PATH"]}).stdout.strip()
            self.assertEqual(out, "--prerelease" if pre else "", tag)

    def test_the_image_is_built_from_the_commit_its_revision_label_names(self):
        steps = release_jobs()["publish-image"]["steps"]
        [checkout] = [s for s in steps if s.get("uses", "").startswith("actions/checkout")]
        [meta] = [s for s in steps if s.get("id") == "meta"]
        self.assertEqual(checkout["with"]["ref"], "${{ needs.release-tag.outputs.sha }}")
        self.assertIn(f"image.revision={checkout['with']['ref']}", meta["with"]["labels"])

    def test_a_pep_440_pre_release_tag_gets_an_image_tag(self):
        """metadata-action's type=semver skips v0.2.0rc1, so its image had no tag to check or push."""
        jobs = release_jobs()
        [meta] = [s for s in jobs["publish-image"]["steps"] if s.get("id") == "meta"]
        self.assertIn("type=raw,value=${{ needs.release-tag.outputs.version }},priority=1000", meta["with"]["tags"])
        self.assertIn("version", jobs["release-tag"]["outputs"])

    @unittest.skipUnless(shutil.which("bash"), "needs bash")
    def test_a_cortex_dispatch_rebuilds_only_a_published_image_and_never_over_a_newer_one(self):
        """ADR-0012. The newest vX.Y.Z git tag was rebuilt and pushed as `latest` whether or not its release had
        passed or finished, and a slow rebuild could land on top of a release published meanwhile."""
        refs = "a1\trefs/tags/v1.0.0\nb1\trefs/tags/v1.1.0\nb2\trefs/tags/v1.1.0^{}\nc1\trefs/tags/v1.2.0\n"
        jobs = release_jobs()
        [choose] = [s["run"] for s in jobs["release-tag"]["steps"] if s.get("id") == "tag"]
        [push] = [s["run"] for s in jobs["publish-image"]["steps"] if "docker push" in str(s.get("run", ""))]
        tags = ["ghcr.io/o/img:1.1.0", "ghcr.io/o/img:1.1", "ghcr.io/o/img:latest"]

        def run(script: str, published: list[str], event: str = "repository_dispatch",
                ref: str = "", unmerged: str = "none", tag: str = "v1.1.0", suffix: str = "") -> tuple[str, list[str]]:
            """*script* as the runner runs it, with a `git` that lists *refs* and has every commit but *unmerged* on
            main, and a `docker` that finds a manifest only for *published*. Returns what it wrote to $GITHUB_OUTPUT and the tags it pushed."""
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / "git").write_text(
                    f'#!/bin/sh\nif [ "$1" = merge-base ]; then [ "$3 $4" != "{unmerged} origin/main" ]; exit; fi\n'
                    f"printf '{refs}'\n")
                (Path(d) / "docker").write_text(
                    f'#!/bin/sh\nif [ "$1" = push ]; then echo "$2" >> {d}/pushed; exit 0; fi\n'
                    f'[ "$1 $2" = "manifest inspect" ] && grep -qxF "$3" {d}/published\n')
                for name in ("git", "docker"):
                    (Path(d) / name).chmod(0o755)
                (Path(d) / "published").write_text("".join(f"ghcr.io/o/img:{v}\n" for v in published))
                for name in ("pushed", "output"):
                    (Path(d) / name).write_text("")
                env = {"PATH": f"{d}{os.pathsep}{os.environ['PATH']}", "GITHUB_EVENT_NAME": event,
                       "GITHUB_OUTPUT": f"{d}/output", "IMAGE": "ghcr.io/O/img", "CORTEX_VERSION": "9",
                       "TAGS": "\n".join(t + suffix for t in tags), "TAG": tag, "SUFFIX": suffix}
                if event == "push":
                    env |= {"GITHUB_REF_NAME": ref, "GITHUB_SHA": "abc"}
                if script is push:
                    env["IMAGE"] = tags[0] + suffix
                # --norc as on a runner: with a socket for stdin bash reads ~/.bashrc, whose PATH finds the real tools.
                subprocess.run(["bash", "--norc", "-e", "-c", script], env=env, check=True, capture_output=True)
                return (Path(d) / "output").read_text(), (Path(d) / "pushed").read_text().split()

        # v1.2.0 is tagged, but its release failed or is still running: it has no image to replace,
        # and rebuilding v1.1.0 does not move `latest` since v1.1.0 is not the newest final tag.
        self.assertEqual(run(choose, ["1.0.0", "1.1.0"])[0], "tag=v1.1.0\nversion=1.1.0\nsha=b2\nfinal=false\n")
        self.assertEqual(run(choose, ["1.0.0", "1.1.0", "1.2.0"])[0], "tag=v1.2.0\nversion=1.2.0\nsha=c1\nfinal=true\n")
        self.assertEqual(run(choose, [])[0], "")
        # ADR-0014. v1.2.0 has an image, but its commit is not on main.
        self.assertEqual(run(choose, ["1.1.0", "1.2.0"], unmerged="c1")[0],
                         "tag=v1.1.0\nversion=1.1.0\nsha=b2\nfinal=false\n")
        self.assertEqual(run(choose, ["1.1.0"], unmerged="b2")[0], "")  # the annotated tag's commit, not its own id
        [checkout] = [s for s in jobs["release-tag"]["steps"] if s.get("uses", "").startswith("actions/checkout")]
        self.assertEqual(checkout["with"]["fetch-depth"], 0)  # the check needs main's history
        self.assertEqual(jobs["release-tag"]["permissions"], {"contents": "read", "packages": "read"})
        # v1.2.0 published while the rebuild of v1.1.0 ran: pushing would move `latest` back onto 1.1.0.
        self.assertEqual(run(push, ["1.0.0", "1.1.0"])[1], tags)
        self.assertEqual(run(push, ["1.0.0", "1.1.0", "1.2.0"])[1], [])
        # A tag released before the repo had a GPU image: its build is a CPU image, whatever GPU says.
        self.assertEqual(run(push, ["1.1.0"], suffix="-gpu")[1], [])
        self.assertEqual(run(push, ["1.1.0", "1.1.0-gpu"], suffix="-gpu")[1], [f"{t}-gpu" for t in tags])
        # A tag's own run always pushes X.Y.Z. `latest` stays with a newer tag, even one pushed since release-tag ran.
        self.assertEqual(run(push, [], event="push")[1], tags[:2])
        self.assertEqual(run(push, [], event="push", tag="v1.2.0")[1], tags)
        # A pushed tag moves `latest` only when it is the newest final one: v1.1.0 after v1.2.0 is a backport.
        for ref, final in (("v1.2.0", "true"), ("v1.1.0", "false"), ("v1.3.0rc1", "false")):
            self.assertIn(f"final={final}\n", run(choose, [], event="push", ref=ref)[0], ref)
        [meta] = [s for s in jobs["publish-image"]["steps"] if s.get("id") == "meta"]
        self.assertIn("latest=false", meta["with"]["flavor"].split())  # else type=semver adds `latest` by itself

    @unittest.skipUnless(shutil.which("bash") and shutil.which("git"), "needs bash and git")
    def test_a_tag_that_is_not_on_the_release_branch_publishes_nothing(self):
        """ADR-0014. The generated package's tests/test_workflows.py runs the same check on more tags."""
        steps = release_jobs()["build"]["steps"]
        [gate] = [s for s in steps if "merge-base" in s.get("run", "")]
        self.assertLess(steps.index(gate), next(i for i, s in enumerate(steps) if "uv build" in s.get("run", "")))
        with tempfile.TemporaryDirectory() as d:
            env = {"PATH": os.environ["PATH"], "HOME": d, "GIT_CONFIG_GLOBAL": os.devnull}

            def git(*args: str) -> str:
                who = ["-c", "user.name=t", "-c", "user.email=t@example.invalid"]
                return subprocess.run(["git", *who, *args], cwd=d, env=env, check=True, capture_output=True,
                                      text=True).stdout.strip()

            git("init", "-q")
            commits = {}
            for branch in ("main", "dev", "unmerged"):  # each one commit ahead of the last
                git("commit", "-q", "--allow-empty", "-m", branch)
                commits[branch] = git("rev-parse", "HEAD")
                git("update-ref", f"refs/remotes/origin/{branch}", "HEAD")
            for tag, where, publishes in (("v1.0.0", "main", True), ("v1.1.0", "dev", False),
                                          ("v1.1.0rc1", "dev", True), ("v9.0.0", "unmerged", False),
                                          ("v9.0.0rc1", "unmerged", False)):
                done = subprocess.run(["bash", "--norc", "-e", "-c", gate["run"]], cwd=d, capture_output=True, text=True,
                                      env=env | {"GITHUB_REF_NAME": tag, "GITHUB_SHA": commits[where]})
                self.assertEqual(done.returncode == 0, publishes, (tag, done.stdout, done.stderr))

    @unittest.skipUnless(shutil.which("bash") and shutil.which("awk"), "needs bash and awk")
    def test_a_tag_without_a_changelog_section_fails_before_anything_is_published(self):
        """github-release looked for the section, after publish-pypi. Every publishing job waits for build."""
        jobs = release_jobs()
        found = [(name, s["run"]) for name, job in jobs.items() for s in job["steps"] if "CHANGELOG.md" in s.get("run", "")]
        self.assertEqual([name for name, _ in found], ["build"])
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "CHANGELOG.md").write_text("## [Unreleased]\n\n## [1.2.0] - 2026-01-02\n\n- New\n\n## [1.1.0]\n\n")
            for tag, notes in (("v1.2.0", "- New"), ("v1.1.0", None), ("v1.3.0", None)):
                done = subprocess.run(["bash", "--norc", "-e", "-c", found[0][1]], cwd=d, capture_output=True, text=True,
                                      env={"PATH": os.environ["PATH"], "GITHUB_REF_NAME": tag, "RUNNER_TEMP": d})
                self.assertEqual(done.returncode == 0, notes is not None, (tag, done.stdout, done.stderr))
                if notes:
                    self.assertEqual((Path(d) / "notes.md").read_text().strip(), notes)
        # Handed on beside dist/, which publish-pypi uploads whole.
        artifacts = [s["with"]["name"] for s in jobs["github-release"]["steps"] if "download-artifact" in s.get("uses", "")]
        self.assertEqual(artifacts, ["dist", "release-notes"])

    def test_a_render_that_was_not_checked_is_a_problem(self):
        def main(rendered: Path) -> tuple[int, str]:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                return ct.main(["--rendered", str(rendered)]), out.getvalue()

        with tempfile.TemporaryDirectory() as d:
            code, out = main(Path(d) / "missing")
            self.assertEqual(code, 1)
            self.assertIn("missing is not a directory: nothing was checked", out)
            self.assertIn("holds no files: nothing was checked", main(Path(d))[1])
            (Path(d) / "latin.md").write_bytes("caf\u00e9 {{ project_name }}".encode("latin-1"))
            (Path(d) / "module.pyc").write_bytes(b"\xe9\0")  # binary: no template text to miss
            out = main(Path(d))[1]
            self.assertIn("latin.md is not UTF-8 text, so it was not checked", out)
            self.assertNotIn("module.pyc", out)

    def test_a_utf_16_file_is_reported_not_taken_for_a_binary(self):
        """It has a NUL byte in every ASCII letter, which used to pass for a binary with no template text."""
        with tempfile.TemporaryDirectory() as d:
            for name, encoding in (("bom.md", "utf-16"), ("no-bom.md", "utf-16-le"), ("wide.md", "utf-32")):
                (Path(d) / name).write_bytes("# {{ project_name }}\n".encode(encoding))
            for name in ("module.pyc", ".hypothesis/examples/x", ".ruff_cache/0.15/x"):
                (Path(d) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / name).write_bytes(b"\xe9\0")
            self.assertEqual(ct.unreadable(Path(d)), [f"{name} is not UTF-8 text, so it was not checked"
                                                      for name in ("bom.md", "no-bom.md", "wide.md")])

    def test_a_file_that_is_not_utf_8_is_a_problem_not_a_crash(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("CLAUDE.md", "pyproject.toml", "tests/conftest.py", "docs/adr/0000-template.md"):
                (Path(d) / name).parent.mkdir(parents=True, exist_ok=True)
                (Path(d) / name).write_bytes(b"# caf\xe9\n")
            self.assertEqual(ct.seed(Path(d)), ["the render has no readable CLAUDE.md"])
            self.assertEqual(ct.property_tests(Path(d)), ["the render has no readable pyproject.toml",
                                                          "the render has no readable tests/conftest.py"])
            self.assertEqual(ct.adr_template_drift(Path(d), "x"), ["the render has no readable docs/adr/0000-template.md"])

    def test_a_hypothesis_profile_counts_only_when_the_conftest_runs_it(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "tests").mkdir()
            (Path(d) / "pyproject.toml").write_text('[project.optional-dependencies]\ndev = ["hypothesis>=6.100"]\n')

            def problems(conftest: str) -> int:
                (Path(d) / "tests" / "conftest.py").write_text(conftest)
                return len(ct.property_tests(Path(d)))

            real = "".join(f'settings.register_profile("{p}", deadline=None)\n' for p in ("ci", "dev", "deep"))
            real += 'settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE") or "dev")\n'
            self.assertEqual(problems(real), 0)
            self.assertEqual(problems(real.replace('os.environ.get("HYPOTHESIS_PROFILE")', 'os.environ["HYPOTHESIS_PROFILE"]')), 0)
            self.assertEqual(problems("".join(f"# {line}\n" for line in real.splitlines())), 4)  # comments
            self.assertEqual(problems("def unused():\n" + "".join(f"    {line}\n" for line in real.splitlines())), 4)
            # The variable is named, but the profile loaded doesn't come from it.
            self.assertEqual(problems(real.replace('os.environ.get("HYPOTHESIS_PROFILE") or ', "") + "# HYPOTHESIS_PROFILE\n"), 1)
            self.assertEqual(problems("def broken(:\n"), 1)
            # A name that comes from a constant or a loop over literals.
            load = real.splitlines()[-1]
            table = 'PROFILES: dict = {"ci": {"derandomize": True}, "dev": {}, "deep": {}}\n'
            for registers in ('for name in ("ci", "dev", "deep"):\n    settings.register_profile(name)\n',
                              table + "for name, options in PROFILES.items():\n    settings.register_profile(name, **options)\n",
                              table + "[settings.register_profile(name) for name in PROFILES]\n",
                              real.replace(load, "").replace('"ci"', "CI") + 'CI = "ci"\n'):
                self.assertEqual(problems(registers + load), 0, registers)
                self.assertEqual(problems(registers.replace('"deep"', '"long"') + load), 1, registers)
            self.assertEqual(problems('for name in ("ci", "dev"):\n    settings.register_profile(name)\nOTHER = "deep"\n' + load), 1)
            by_keyword = real.replace("profile(", "profile(name=")
            self.assertEqual(problems(by_keyword), 0)
            self.assertEqual(problems(by_keyword.replace("name=", "parent=")), 4)
            # Importing the module runs a function's decorators and defaults, though not its body.
            ci = 'settings.register_profile("ci", deadline=None)'
            for runs in (f"def f(x={ci}): ...", f"def f(*, y, x={ci}): ...", f"f = lambda x={ci}: x",
                         f"@wrap({ci})\ndef f(): ...", f"@wrap({ci})\nasync def f(): ..."):
                self.assertEqual(problems(real.replace(ci, runs)), 0, runs)
            self.assertEqual(problems(real.replace(ci, f"f = lambda: {ci}")), 1)
            # Augmented, walrus, with-as, and subscript/attribute assignments at import time.
            for registers in (
                'names = ["ci", "dev"]\nnames += ["deep"]\nfor name in names:\n    settings.register_profile(name)\n',
                'if (name := "deep"):\n    settings.register_profile("ci")\n    settings.register_profile("dev")\n    settings.register_profile(name)\n',
                'with ctx("deep") as name:\n    settings.register_profile("ci")\n    settings.register_profile("dev")\n    settings.register_profile(name)\n',
                'profiles = {"ci": {}, "dev": {}}\nprofiles["deep"] = {}\nfor name in profiles:\n    settings.register_profile(name)\n',
                'cfg.name = "deep"\nsettings.register_profile("ci")\nsettings.register_profile("dev")\nsettings.register_profile(cfg.name)\n',
            ):
                self.assertEqual(problems(registers + load), 0, registers)
            # Tuple/list unpacking binds matching-length elements pairwise rather than to the whole RHS.
            self.assertEqual(
                problems('a, b = ("ci", "deep")\nsettings.register_profile(a)\nsettings.register_profile("dev")\n' + load),
                1,
            )
            self.assertEqual(
                problems(
                    'for name, desc in [("ci", "deep"), ("dev", "other")]:\n    settings.register_profile(name)\n' + load
                ),
                1,
            )

    def test_this_template_passes(self):
        self.assertEqual(ct.unanswerable(ct.questions()), [])
        self.assertEqual(ct.readme_questions(), set(ct.questions()))

    def test_a_testpypi_failure_withholds_neither_pypi_nor_the_release(self):
        """ADR-0003. A job with no status check of its own is skipped when any ancestor failed, so github-release,
        which needs only publish-pypi, was skipped by a failed publish-testpypi."""
        jobs = release_jobs()
        self.assertEqual(jobs["publish-pypi"]["needs"], ["test-install", "publish-testpypi"])
        self.assertEqual(jobs["publish-pypi"]["if"], "!cancelled() && needs.test-install.result == 'success'")
        self.assertEqual(jobs["github-release"]["needs"], "publish-pypi")
        self.assertEqual(jobs["github-release"]["if"], "!cancelled() && needs.publish-pypi.result == 'success'")



if __name__ == "__main__":
    unittest.main()
