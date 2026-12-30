"""Unit tests for the template checks (stdlib unittest). Run from the repo root:
``python -m unittest scripts/test_check_template.py``."""
import re
import tempfile
import unittest
from pathlib import Path

import yaml

from scripts import check_template as ct


def release_jobs() -> dict:
    """The jobs of the template's release workflow, read without a render: its Jinja tags are dropped, which keeps
    both arms of an ``[% if %]``. Good for what no tag touches, such as a job's ``needs`` and ``if``."""
    text = (ct.ROOT / "template" / ".github" / "workflows" / "release.yml.jinja").read_text()
    return yaml.safe_load(re.sub(r"\[\[.*?\]\]", "0", re.sub(r"\[%.*?%\]", "", text)))["jobs"]


class Checks(unittest.TestCase):
    def test_a_question_needs_a_default_or_when(self):
        qs = {"project_name": {}, "a": {"default": "x"}, "b": {"when": "[[ x ]]"}, "c": {"type": "str"}}
        self.assertEqual(ct.unanswerable(qs), ["c"])

    def test_shorthand_questions_become_dicts_that_keep_their_default(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "copier.yml"
            f.write_text("_min: 1\na: my-pkg\nb: false\nc: 0\nd: [x, y]\ne:\nf:\n  type: str\n")
            qs = ct.questions(f)
        self.assertEqual(qs, {"a": {"default": "my-pkg"}, "b": {"default": False}, "c": {"default": 0},
                              "d": {"default": ["x", "y"]}, "e": {}, "f": {"type": "str"}})
        self.assertEqual(ct.unanswerable(qs), ["e", "f"])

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

    def test_the_adr_template_may_differ_from_cortex_only_in_wrapping(self):
        cortex = ("---\ndeciders: [smk762]\n---\n\nAdd a row. See the suite's\n[ADR-0001](https://github.com/smk762/"
                  "argus-cortex/blob/dev/docs/adr/0001-record-architecture-decisions.md) for\nthe rules.\n")
        ours = cortex.replace("for\nthe rules.", "for the\nrules.")
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("no docs/adr/0000-template.md", ct.adr_template_drift(Path(d), cortex)[0])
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
