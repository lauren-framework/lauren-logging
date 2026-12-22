# CLAUDE.md

Read [`AGENTS.md`](AGENTS.md) first: it holds the rules. The two that matter most are:

- **Never run the full test suite locally.** Run the test files that cover the change and
  the static gate; the full suite runs in GitHub Actions on `dev`.
- **Never install `lauren-logging` from PyPI.** That project is not this one.

## Commands

```bash
uv sync --frozen --group dev                          # environment, from uv.lock
uv run --frozen pytest tests/unit/test_processors.py  # targeted tests
uv run nox                                            # static gate, no tests
uv run nox -s format                                  # rewrite with ruff
```

`uv run nox -l` lists every session. `tests`, `coverage` and `tests_lauren` are for CI.
