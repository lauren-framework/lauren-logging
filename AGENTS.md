# AGENTS.md

Rules for anyone, human or agent, who changes this repository.

## Never run the full test suite locally

**The full suite runs only in GitHub Actions, on `dev`.** Do not run `nox -s tests`,
`nox -s coverage`, `nox -s tests_lauren`, a bare `pytest`, `pytest tests`, or the whole
suite split into pieces.

Locally, run:

1. the test files or tests that cover what you changed;
2. the static gate, `uv run nox`: `lint`, `typecheck`, `docs`, `build_check`, `prek`.

```bash
uv run --frozen pytest tests/unit/test_context.py
uv run --frozen pytest tests/unit/test_hardening.py -k redact
```

The route to a release is: change → merge to `dev` → full CI on `dev` → green → merge
`dev` to `main` → tag. Pull requests target `dev`. Use a CI job, not a local loop, to test
another Python or lauren version.

## Do not install or publish `lauren-logging` on PyPI

The PyPI project of that name is held by an unrelated party and contains different code.
Never install it, in any environment, and never tell a user to. No `v*` tag may be pushed
until the maintainer has settled the name (see `CONTRIBUTING.md`). Do not rename the
package on your own initiative.

## Where things are

| Change | File |
|---|---|
| Logger methods, pipeline, failure handling, shutdown flush | `src/lauren_logging/service.py` |
| Configuration and presets | `src/lauren_logging/config.py` |
| DI module | `src/lauren_logging/module.py` |
| Binding lifetime | `src/lauren_logging/context.py`, `_request_context.py` |
| Request id, summary line, streamed responses | `src/lauren_logging/middleware.py` |
| JSON encoding, escaping, stderr warnings | `src/lauren_logging/_render.py` |
| Backends and processors | one file each in `backends/`, `processors/` |
| Regression tests for hostile input and failures | `tests/unit/test_hardening.py` |
| Whole-request behaviour | `tests/integration/test_request_lifecycle.py` |
| Documentation examples (executed) | `tests/integration/test_docs.py` |

## Invariants

- **Logging never fails a request.** Whatever a log call is given, it must not raise with
  the default `propagate_uncaught=True`. `_render.py` functions never raise.
- **One record, one line.** Text backends escape control characters through
  `_render.one_line`; only an indented traceback follows. JSON backends go through
  `_render.dumps`, which always produces strict JSON.
- **Redaction fails closed.** A processor with `fail_closed = True` that raises causes the
  record's content to be withheld, not written. Backends print `record.exception`, because
  redaction removes `record.exc_info`.
- **Bindings belong to a request context.** Do not clear them when the handler returns:
  the streamed body and the background tasks still run. Nothing may leak into the next
  request.
- **Regexes that see logged text are linear.** Bound or anchor every repetition;
  `test_redaction_time_is_linear_in_the_input` checks it.
- **Backends are thread-safe**, and `QueueBackend` also works after a fork.
- **lauren compatibility.** `lauren.context` exists only from 1.14: go through
  `_request_context.py`. Everything else works with the lower bound in `pyproject.toml`,
  which the `tests_lauren` CI job runs.

## A change is done when

- a test fails without it, if it changes behaviour;
- the targeted tests and `uv run nox` pass;
- `docs/`, `llms-full.txt` and `skills/` describe the new behaviour;
- `CHANGELOG.md` has an entry under `## [Unreleased]`.

Keep the coverage floor (95 %, branches included). Do not skip a hook or weaken a check to
get green.
