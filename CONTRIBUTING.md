# Contributing

## Setup

You need [uv](https://docs.astral.sh/uv/) and Git.

```bash
git clone https://github.com/lauren-framework/lauren-logging
cd lauren-logging
uv sync --frozen --group dev
uv run prek install
```

## Make a change

1. Branch from `dev`.
2. Change the code and add a test that fails without the change.
3. Run the tests that cover it, then the static gate:

    ```bash
    uv run --frozen pytest tests/unit/test_context.py
    uv run nox
    ```

4. Add an entry under `## [Unreleased]` in `CHANGELOG.md`.
5. Open a pull request against `dev`.

**Do not run the full test suite locally.** It runs in GitHub Actions on `dev`, on every
supported Python and on the oldest supported lauren. A change reaches `main` when `dev` is
merged after a green run.

### Sessions

| Session | Does | Where |
|---|---|---|
| `lint` | ruff lint and format check, `llms-full.txt` sync | local gate, CI |
| `typecheck` | ty | local gate, CI |
| `docs` | builds the site with warnings as errors | local gate, CI |
| `build_check` | builds, then checks metadata and archive contents | local gate, CI |
| `prek` | all commit hooks | local gate, CI |
| `format` | rewrites the tree with ruff | on demand |
| `format_check` | checks formatting alone | on demand |
| `tests_unit` | the unit test files you name after `--` | on demand |
| `tests_integration` | the integration test files you name after `--` | on demand |
| `build` | builds into an empty `dist/` | on demand |
| `clean` | removes build output and caches | on demand |
| `tests` | full suite with the 95 % branch-coverage floor | **CI only** |
| `coverage` | the same, with an HTML report | **CI only** |
| `tests_lauren` | full suite on the oldest supported lauren | **CI only** |

After changing dependencies in `pyproject.toml`, run `uv lock` and commit both files.

## Release

> **Blocked.** The name `lauren-logging` on PyPI is held by an unrelated party. Until the
> maintainer has settled this, by obtaining the name or choosing another, an upload from
> this repository is refused. Do not push a `v*` tag.

Once it is settled:

1. Create the `pypi` environment in the repository settings, and a trusted publisher on
   PyPI for workflow `release.yml` and environment `pypi`.
2. On `dev`, rename `## [Unreleased]` in `CHANGELOG.md` to the version and date, and
   restore the PyPI installation instructions.
3. Merge `dev` to `main` after a green run, and push a tag `vX.Y.Z` on `main`.

`release.yml` runs the full suite, builds, checks the archives, publishes through trusted
publishing and creates the GitHub Release. The version comes from the tag
(`setuptools-scm`).
