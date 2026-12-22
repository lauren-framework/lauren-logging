"""Every check of this repository, as nox sessions.

    uv run nox                      the local gate (static checks, no test suite)
    uv run nox -s tests_unit-3.12 -- tests/unit/test_context.py

The full suite (``tests``, ``coverage``, ``tests_lauren``) runs in GitHub Actions on
``dev`` and ``main``. Do not run it locally: run the test files that cover the change.

Sessions install from ``uv.lock`` with ``--frozen``, so a local run and a CI run use the
same versions.
"""

from __future__ import annotations

import pathlib
import shutil

import nox

PRIMARY_PYTHON = "3.12"
SUPPORTED_PYTHONS = ["3.11", "3.12", "3.13", "3.14"]
#: The lower bound in pyproject.toml. The locked environment covers the current release.
LAUREN_FLOOR = "1.0.0"

nox.options.default_venv_backend = "uv"
nox.options.reuse_venv = "yes"
nox.options.sessions = ["lint", "typecheck", "docs", "build_check", "prek"]

COVERAGE_ARGS = [
    "--cov=lauren_logging",
    "--cov-branch",
    "--cov-fail-under=95",
    "--cov-report=term-missing:skip-covered",
    "--cov-report=xml",
]


def _sync(session: nox.Session) -> None:
    session.run_install(
        "uv", "sync", "--frozen", "--group", "dev", "--inexact", external=True
    )


def _build(session: nox.Session) -> None:
    shutil.rmtree("dist", ignore_errors=True)
    session.run("uv", "build", external=True)


@nox.session(python=PRIMARY_PYTHON)
def lint(session: nox.Session) -> None:
    """Lint, formatting, and the sync of llms-full.txt with the public API."""
    _sync(session)
    session.run("ruff", "check", "--force-exclude", *session.posargs)
    session.run("ruff", "format", "--check", "--force-exclude")
    session.run("python", "scripts/check_llms_full.py")


@nox.session(python=PRIMARY_PYTHON)
def format(session: nox.Session) -> None:
    """Rewrite the tree: ruff format, then the automatic lint fixes."""
    _sync(session)
    session.run("ruff", "check", "--fix", "--force-exclude", *session.posargs)
    session.run("ruff", "format", "--force-exclude")


@nox.session(python=PRIMARY_PYTHON)
def format_check(session: nox.Session) -> None:
    """Formatting alone, without writing."""
    _sync(session)
    session.run("ruff", "format", "--check", "--force-exclude", *session.posargs)


@nox.session(python=PRIMARY_PYTHON)
def typecheck(session: nox.Session) -> None:
    """Type-check the package, the scripts and the tests with ty."""
    _sync(session)
    session.run("ty", "check", *session.posargs)


@nox.session(python=SUPPORTED_PYTHONS)
def tests(session: nox.Session) -> None:
    """The full suite with the coverage floor. For CI."""
    _sync(session)
    session.run("pytest", *COVERAGE_ARGS, *session.posargs)


@nox.session(python=PRIMARY_PYTHON)
def coverage(session: nox.Session) -> None:
    """The full suite with terminal, XML and HTML reports. For CI."""
    _sync(session)
    session.run("pytest", *COVERAGE_ARGS, "--cov-report=html", *session.posargs)


@nox.session(python=PRIMARY_PYTHON)
@nox.parametrize("lauren", [LAUREN_FLOOR])
def tests_lauren(session: nox.Session, lauren: str) -> None:
    """The full suite against the oldest supported lauren. For CI."""
    _sync(session)
    session.run_install("uv", "pip", "install", f"lauren=={lauren}", external=True)
    try:
        session.run("pytest", "-q", *session.posargs)
    finally:
        # The virtualenv is reused: put the locked version back.
        _sync(session)


@nox.session(python=SUPPORTED_PYTHONS)
def tests_unit(session: nox.Session) -> None:
    """Run ``tests/unit``, or the files given after ``--``, without coverage."""
    _sync(session)
    session.run("pytest", *(session.posargs or ["tests/unit"]))


@nox.session(python=SUPPORTED_PYTHONS)
def tests_integration(session: nox.Session) -> None:
    """Run ``tests/integration``, or the files given after ``--``, without coverage."""
    _sync(session)
    session.run("pytest", *(session.posargs or ["tests/integration"]))


@nox.session(python=PRIMARY_PYTHON)
def docs(session: nox.Session) -> None:
    """Build the documentation site; a warning is an error."""
    _sync(session)
    session.run("mkdocs", "build", "--strict", *session.posargs)


@nox.session(python=PRIMARY_PYTHON)
def build(session: nox.Session) -> None:
    """Build the wheel and the sdist into an empty ``dist/``."""
    _build(session)


@nox.session(python=PRIMARY_PYTHON)
def build_check(session: nox.Session) -> None:
    """Build, then validate the archives' metadata and contents."""
    _sync(session)
    _build(session)
    archives = [
        str(path)
        for path in sorted(pathlib.Path("dist").iterdir())
        if path.name.endswith((".whl", ".tar.gz"))
    ]
    session.run("twine", "check", "--strict", *archives)
    session.run("python", "scripts/check_dist.py")


@nox.session(python=PRIMARY_PYTHON)
def prek(session: nox.Session) -> None:
    """Every commit hook over the whole tree."""
    _sync(session)
    session.run("prek", "run", "--all-files", "--show-diff-on-failure")


@nox.session(python=False)
def clean(session: nox.Session) -> None:
    """Remove build output, reports and caches."""
    names = ("build", "dist", "htmlcov", "site", ".pytest_cache", ".ruff_cache")
    for name in names:
        shutil.rmtree(name, ignore_errors=True)
    for name in (".coverage", "coverage.xml"):
        pathlib.Path(name).unlink(missing_ok=True)
