<p align="center">
  <img src="https://raw.githubusercontent.com/lauren-framework/lauren-assets/refs/heads/main/framework/lauren-logo-only.png" width=40%></img>
</p>
<div align="center">
  <h1><i>lauren-logging</i></h1>
</div>
<p align="center">
    <em>Structured logging for the <a href="https://lauren-py.dev">Lauren</a> web framework: an injectable logger, a processor pipeline, context that follows a request, and pluggable backends.</em>
</p>
<p align="center">
<img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-34D058.svg" alt="Python 3.11 to 3.14">
<img src="https://img.shields.io/badge/license-MIT-34D058.svg" alt="MIT license">
<a href="https://github.com/astral-sh/ruff">
    <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff">
</a>
<img src="https://img.shields.io/badge/types-ty-34D058.svg" alt="Checked with ty">
</p>

---

**Documentation**: [`docs/`](https://github.com/lauren-framework/lauren-logging/tree/main/docs)

**Source Code**: <https://github.com/lauren-framework/lauren-logging>

---

> [!CAUTION]
> **🛑 This project has moved into [`lauren`](https://pypi.org/project/lauren/). Never install `lauren-logging` from PyPI.**
>
> The PyPI package named `lauren-logging` is not ours, and we believe it is an attempted supply-chain attack. If you
> installed it, uninstall it and rotate any secrets that environment could read.
>
> The code in this repository is built into `lauren` 1.15.0 and later: run `pip install "lauren>=1.15.0"`. Change `from lauren_logging import ...` to `from lauren.logging import ...`. Two names differ: `LogRecord` is now `LogEvent`, and `request_logging` is imported from `lauren.logging` directly.
> See the [guide](https://github.com/lauren-framework/lauren-framework/blob/main/docs/guides/logging-pipeline.md). This
> repository is archived and gets no more updates.

## For AI Agents & Coding Assistants

| File | What it is |
|---|---|
| [`llms.txt`](https://github.com/lauren-framework/lauren-logging/blob/main/llms.txt) | A short map of the package |
| [`llms-full.txt`](https://github.com/lauren-framework/lauren-logging/blob/main/llms-full.txt) | The complete API reference in one file |
| [`AGENTS.md`](https://github.com/lauren-framework/lauren-logging/blob/main/AGENTS.md) | Rules for changing this repository |
| [`CLAUDE.md`](https://github.com/lauren-framework/lauren-logging/blob/main/CLAUDE.md) | Notes for Claude Code |
| [`skills/`](https://github.com/lauren-framework/lauren-logging/tree/main/skills) | A skill for using the package in an application |

## Features

- **Injectable**: `LoggingModule.for_root()` provides `LoggingService` through Lauren's
  dependency injection.
- **Processor pipeline**: redact, sample, rate-limit or enrich each record; return `None`
  to drop it.
- **Context that follows the request**: bind a value once and it is on every line, in the
  handler, in a streamed body and in background tasks.
- **Request logging**: a request id that is validated, propagated and echoed, and one
  summary line per request with the route, status and duration.
- **Backends**: console, stdlib `logging`, structlog, JSON files with rotation, queue,
  fan-out, in-memory and null.
- **Safe with untrusted input**: control characters cannot forge log lines, credentials
  are masked in fields, messages and tracebacks, and JSON output is always valid.
- **Contained failures**: a broken processor or backend is reported on stderr and never
  fails a request.

## Requirements

- Python 3.11 or later
- [lauren](https://pypi.org/project/lauren/) 1.0.0 or later. Version 1.14 or later is
  recommended: request context reaches background tasks and streamed bodies only there.

## Installation

You need access to the repository.

```bash
uv add "lauren-logging @ git+https://github.com/lauren-framework/lauren-logging"
# or
pip install "lauren-logging @ git+https://github.com/lauren-framework/lauren-logging"
```

Two extras exist: `structlog` for `StructlogBackend` and `otel` for
`OpenTelemetryProcessor`; `all` is both:

```bash
uv add "lauren-logging[all] @ git+https://github.com/lauren-framework/lauren-logging"
```

## Quick start

```python
from lauren import LaurenFactory, Path, controller, get, injectable, module
from lauren_logging import (
    ConsoleBackend,
    ContextvarsProcessor,
    LoggingConfig,
    LoggingModule,
    LoggingService,
    RedactSecrets,
)
from lauren_logging.middleware import request_logging

LogModule = LoggingModule.for_root(
    LoggingConfig(
        backend=ConsoleBackend(),
        level="INFO",
        # RedactSecrets last, so it also cleans what the others add.
        processors=[ContextvarsProcessor(), RedactSecrets()],
        global_tags={"service": "items"},
    )
)


@injectable()
class ItemService:
    def __init__(self, log: LoggingService) -> None:
        self.log = log

    def find(self, id: int) -> dict:
        self.log.info("item read", id=id, api_key="never shown")
        return {"id": id}


@controller("/items")
class ItemController:
    def __init__(self, items: ItemService) -> None:
        self.items = items

    @get("/{id}")
    async def read(self, id: Path[int]) -> dict:
        return self.items.find(id)


@module(imports=[LogModule], providers=[ItemService], controllers=[ItemController])
class AppModule:
    pass


app = LaurenFactory.create(AppModule, global_middlewares=[request_logging()])
```

Save it as `main.py`, run it with an ASGI server (`uvicorn main:app`) and request
`/items/7`:

```text
12:34:56.789 INFO     lauren item read route=/items/{id} request_id=9f0c... service=items id=7 api_key=[REDACTED]
12:34:56.790 INFO     lauren request route=/items/{id} request_id=9f0c... service=items method=GET path=/items/7 status=200 duration_ms=1.2
```

## Presets

```python
from lauren_logging import ConsoleBackend, LoggingConfig, QueueBackend

LoggingConfig.for_development()  # ConsoleBackend at DEBUG
LoggingConfig.for_production(QueueBackend(ConsoleBackend()))  # INFO, context, redaction
config, captured = LoggingConfig.for_testing()  # captured.records holds every record
```

## Context

```python
from lauren_logging import bind_context, get_context, scope

bind_context(user_id=42)  # inside a request: until the request ends
with scope(operation="charge"):
    assert get_context() == {"user_id": 42, "operation": "charge"}
```

[Context binding](https://github.com/lauren-framework/lauren-logging/blob/main/docs/context.md)
explains how long a binding lasts.

## Backends

```python
from lauren_logging import (
    ConsoleBackend,
    FanOutBackend,
    QueueBackend,
    RotatingFileBackend,
)

backend = FanOutBackend(
    [ConsoleBackend(), QueueBackend(RotatingFileBackend("logs/app.log"))]
)
```

`emit` blocks until the record is written, except in `QueueBackend`, which writes from a
thread and is flushed when the application shuts down. See
[Backends](https://github.com/lauren-framework/lauren-logging/blob/main/docs/backends.md)
for overflow, rotation and shutdown behaviour.

## Redaction

`RedactSecrets` masks fields with credential names (`password`, `X-Api-Key`, `db_token`) at
any depth, and credentials inside messages, values, URLs and tracebacks. It is a safety net
and cannot recognise every secret: see
[Processors](https://github.com/lauren-framework/lauren-logging/blob/main/docs/processors.md#redactsecrets).

## Contributing

See [CONTRIBUTING.md](https://github.com/lauren-framework/lauren-logging/blob/main/CONTRIBUTING.md).
Run the tests that cover your change and `uv run nox` (static checks) locally. The full
suite runs in GitHub Actions on `dev`; it is never run locally.

Report vulnerabilities as described in
[SECURITY.md](https://github.com/lauren-framework/lauren-logging/blob/main/SECURITY.md).

## License

[MIT](https://github.com/lauren-framework/lauren-logging/blob/main/LICENSE)
