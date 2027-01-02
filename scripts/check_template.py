#!/usr/bin/env python3
"""Checks the template itself. Every Argus package is scaffolded from it and pulls it with `copier update`.

  * Every question in copier.yml has a `default` or a `when:`. A question without one breaks
    non-interactive scaffolds and prompts on every `copier update` of an existing repo. Only the
    questions in ASKED_ON_PURPOSE may be asked.
  * README.md's questions table lists exactly the questions in copier.yml.
  * With --rendered DIR: no stock `{{ }}` that mentions a copier question, and no `{% %}` block, survives a render.
    The template's delimiters are `[[ ]]` / `[% %]`, so stock Jinja is copied through as literal text.
    Other `{{ }}` is left alone on purpose: GitHub's `${{ }}` and docker/metadata-action's
    `{{version}}` must pass through.
    The rendered CLAUDE.md keeps the argus-suite block (argus-ci's suite-check needs it) and links
    the suite map on `dev`, never on `main`.
    The rendered pyproject.toml keeps `hypothesis` in its `dev` extra, and tests/conftest.py registers the
    `ci`, `dev` and `deep` profiles and loads one from `HYPOTHESIS_PROFILE`.
    The rendered Dockerfile builds on `python:3.13-slim`, independent of `python_min`.
  * With --cortex-adr-template FILE as well: each render's docs/adr/0000-template.md is argus-cortex's
    docs/adr/0000-template.md (FILE). Line wrapping is ignored. Render with the default `author` /
    `github_owner` for this: the copy templates `deciders` and the owner in the ADR-0001 link.

Usage: check_template.py [--rendered DIR ...] [--cortex-adr-template FILE]   (needs PyYAML)
"""
from __future__ import annotations

import argparse
import ast
import re
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
ASKED_ON_PURPOSE = {"project_name", "description"}


def questions(path: Path = ROOT / "copier.yml") -> dict[str, dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    # Copier's shorthand `name: value` makes the scalar the default. A bare `name:` has none.
    return {
        k: v if isinstance(v, dict) else {} if v is None else {"default": v}
        for k, v in data.items()
        if not k.startswith("_")
    }


def unanswerable(qs: dict[str, dict]) -> list[str]:
    return sorted(k for k, v in qs.items() if "default" not in v and "when" not in v and k not in ASKED_ON_PURPOSE)


def readme_questions(path: Path = ROOT / "README.md") -> set[str]:
    return set(re.findall(r"^\|\s*`([a-z_]+)`\s*\|", path.read_text(encoding="utf-8"), re.MULTILINE))


def _stray_pattern(names: set[str]) -> re.Pattern[str]:
    # A question anywhere inside the braces, so `{{ '[' ~ test_extras ~ ']' }}` and `{{ 1 if x else 0 }}` count.
    if not names:
        return re.compile(r"\{%")
    return re.compile(r"\{%|(?<!\$)\{\{[^{}]*?\b(" + "|".join(sorted(map(re.escape, names))) + r")\b")


def _files(rendered: Path) -> list[tuple[Path, Path]]:
    """Each file of the render, with its path inside it."""
    out = []
    for p in sorted(rendered.rglob("*")):
        rel = p.relative_to(rendered)  # an ancestor of `rendered` named .git or .venv must not skip the render
        if p.is_file() and ".git" not in rel.parts and ".venv" not in rel.parts:
            out.append((p, rel))
    return out


def _binary(rel: Path) -> bool:
    """Bytecode and tool caches, which a render has once its tests ran. A NUL byte is no sign of a binary: UTF-16 is full of them."""
    return rel.suffix == ".pyc" or not {".hypothesis", ".ruff_cache"}.isdisjoint(rel.parts)


def unreadable(rendered: Path) -> list[str]:
    """What stray() can't look into, apart from the files known to be binary, which hold no template text."""
    if not rendered.is_dir():
        return [f"{rendered} is not a directory: nothing was checked"]
    files = _files(rendered)
    if not files:
        return [f"{rendered} holds no files: nothing was checked"]
    out = []
    for p, rel in files:
        if _binary(rel):
            continue
        try:
            data = p.read_bytes()
        except OSError as e:
            out.append(f"{rel} can't be read ({e.strerror}), so it was not checked")
            continue
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        # UTF-16 without a byte order mark decodes as UTF-8, with a NUL between the letters that stray() looks for.
        if text is None or "\0" in text:
            out.append(f"{rel} is not UTF-8 text, so it was not checked")
    return out


def stray(rendered: Path, names: set[str] | None = None) -> list[str]:
    """Stock delimiters left in the render. A file it can't read is skipped here: unreadable() reports it."""
    pattern = _stray_pattern(names if names is not None else set(questions()))
    out = []
    for p, rel in _files(rendered):
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if pattern.search(line):
                out.append(f"{rel}:{n}: {line.strip()}")
    return out


def seed(rendered: Path) -> list[str]:
    try:
        text = (rendered / "CLAUDE.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ["the render has no readable CLAUDE.md"]
    out = []
    if "<!-- argus-suite" not in text:
        out.append("the rendered CLAUDE.md lacks the argus-suite block")
    if "argus-cortex/blob/dev/SUITE.md" not in text:
        out.append("the rendered CLAUDE.md doesn't link the suite map on dev")
    if "argus-cortex/blob/main/SUITE.md" in text:
        out.append("the rendered CLAUDE.md links the suite map on main")
    return out


def _run_on_import(node: ast.AST) -> Iterator[ast.AST]:
    """The nodes under *node* that importing the module runs. Of a function that is its decorators and defaults, not
    its body (nor its annotations, which `from __future__ import annotations` and Python 3.14 leave unevaluated)."""
    children = ast.iter_child_nodes(node)
    if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda):
        defaults = [d for d in (*node.args.defaults, *node.args.kw_defaults) if d is not None]
        children = iter([*getattr(node, "decorator_list", []), *defaults])
    for child in children:
        yield child
        yield from _run_on_import(child)


def _profile_names(tree: ast.Module, method: str) -> list[ast.expr]:
    """The ``name`` argument, by position or keyword, of each ``settings.<method>(...)`` call that an import runs."""
    calls = [n for n in _run_on_import(tree) if isinstance(n, ast.Call)
             and ast.unparse(n.func) in (f"settings.{method}", f"hypothesis.settings.{method}")]
    return [name for c in calls for name in (*c.args[:1], *(k.value for k in c.keywords if k.arg == "name"))]


def _bind(target: ast.AST, value: ast.expr, bound: dict[str, list[ast.expr]]) -> None:
    if isinstance(target, ast.Name):
        bound.setdefault(target.id, []).append(value)
    elif isinstance(target, ast.Subscript):
        _bind(target.value, value, bound)
        _bind(target.value, target.slice, bound)
    elif isinstance(target, ast.Attribute):
        _bind(target.value, value, bound)
    elif isinstance(target, ast.Tuple | ast.List):
        if (
            isinstance(value, ast.Tuple | ast.List)
            and len(target.elts) == len(value.elts)
            and not any(isinstance(e, ast.Starred) for e in (*target.elts, *value.elts))
        ):
            for t, v in zip(target.elts, value.elts, strict=True):
                _bind(t, v, bound)
            return
        for elt in target.elts:
            _bind(elt, value, bound)
    elif isinstance(target, ast.Starred):
        _bind(target.value, value, bound)


def _strings(node: ast.expr, tree: ast.Module) -> set[str]:
    """The strings *node* may stand for: those in it, and in what an import assigns to, or loops over for, its names."""
    bound: dict[str, list[ast.expr]] = {}
    for n in _run_on_import(tree):
        if isinstance(n, ast.Assign):
            targets, value = n.targets, n.value
        elif (isinstance(n, ast.AnnAssign) and n.value is not None) or isinstance(n, ast.AugAssign | ast.NamedExpr):
            targets, value = [n.target], n.value
        elif isinstance(n, ast.withitem) and n.optional_vars is not None:
            targets, value = [n.optional_vars], n.context_expr
        elif isinstance(n, ast.For | ast.comprehension):
            if isinstance(n.iter, ast.Tuple | ast.List | ast.Set):
                for elem in n.iter.elts:
                    if isinstance(elem, ast.Starred):
                        for t in ast.walk(n.target):
                            if isinstance(t, ast.Name):
                                bound.setdefault(t.id, []).append(elem.value)
                    else:
                        _bind(n.target, elem, bound)
            else:
                _bind(n.target, n.iter, bound)
            continue
        else:
            continue
        for target in targets:
            _bind(target, value, bound)
    found, seen, todo = set(), set(), [node]
    while todo:
        for n in ast.walk(todo.pop()):
            if isinstance(n, ast.Constant) and isinstance(n.value, str):
                found.add(n.value)
            elif isinstance(n, ast.Name) and n.id not in seen:
                seen.add(n.id)
                todo += bound.get(n.id, [])
    return found


def _reads_env(node: ast.AST, name: str) -> bool:
    reads = (f"os.environ.get('{name}'", f"os.getenv('{name}'", f"os.environ['{name}'")
    return any(ast.unparse(n).startswith(reads) for n in ast.walk(node) if isinstance(n, ast.Call | ast.Subscript))


def property_tests(rendered: Path) -> list[str]:
    out = []
    try:
        project = tomllib.loads((rendered / "pyproject.toml").read_text(encoding="utf-8")).get("project", {})
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        project = None
        out.append("the render has no readable pyproject.toml")
    if project is not None:
        dev = project.get("optional-dependencies", {}).get("dev", [])
        if not any(re.match(r"hypothesis\b(?!-)", str(d).strip(), re.IGNORECASE) for d in dev):
            out.append("the rendered pyproject.toml has no `hypothesis` in its `dev` extra")
    try:
        conftest = (rendered / "tests" / "conftest.py").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return out + ["the render has no readable tests/conftest.py"]
    try:
        tree = ast.parse(conftest)
    except (SyntaxError, ValueError):
        return out + ["the rendered tests/conftest.py is not valid Python"]
    registered = {s for n in _profile_names(tree, "register_profile") for s in _strings(n, tree)}
    for profile in ("ci", "dev", "deep"):
        if profile not in registered:
            out.append(f"the rendered tests/conftest.py doesn't register the `{profile}` Hypothesis profile")
    if not any(_reads_env(n, "HYPOTHESIS_PROFILE") for n in _profile_names(tree, "load_profile")):
        out.append("the rendered tests/conftest.py doesn't load a Hypothesis profile from HYPOTHESIS_PROFILE")
    return out


def image_python(rendered: Path) -> list[str]:
    try:
        text = (rendered / "Dockerfile").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ["the render has no readable Dockerfile"]
    if not re.search(r"^FROM python:3\.13-slim\s*$", text, re.MULTILINE):
        first = next((line for line in text.splitlines() if line.startswith("FROM ")), "(no FROM)")
        return [f"the rendered Dockerfile is `{first}`, not `FROM python:3.13-slim`"]
    return []


def adr_template_drift(rendered: Path, cortex: str) -> list[str]:
    try:
        ours = (rendered / "docs" / "adr" / "0000-template.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ["the render has no readable docs/adr/0000-template.md"]
    if " ".join(ours.split()) != " ".join(cortex.split()):
        return [("docs/adr/0000-template.md has drifted from argus-cortex's: copy it into "
                 "template/docs/adr/0000-template.md.jinja, keeping `deciders` and the link's owner templated")]
    return []


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rendered", nargs="*", default=[], type=Path)
    ap.add_argument("--cortex-adr-template", type=Path)
    a = ap.parse_args(argv)
    cortex_adr = a.cortex_adr_template.read_text(encoding="utf-8") if a.cortex_adr_template else None
    errors = []
    qs = questions()
    for k in unanswerable(qs):
        errors.append(f"copier.yml: question `{k}` has no default and no `when:`")
    documented = readme_questions()
    for k in sorted(qs.keys() - documented):
        errors.append(f"README.md: question `{k}` is missing from the questions table")
    for k in sorted(documented - qs.keys()):
        errors.append(f"README.md: the questions table lists `{k}`, which copier.yml doesn't ask")
    for d in a.rendered:
        errors += unreadable(d)
        errors += [f"stock Jinja delimiter survived the render: {s}" for s in stray(d)]
        errors += seed(d)
        errors += property_tests(d)
        errors += image_python(d)
        if cortex_adr is not None:
            errors += adr_template_drift(d, cortex_adr)
    for e in errors:
        print(f"::error::{e}")
    print(f"{len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
