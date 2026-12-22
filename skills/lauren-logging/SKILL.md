---
name: lauren-logging
description: "Add and configure structured logging in a Lauren application with the lauren-logging companion package: LoggingModule wiring, request ids and summary lines, context binding, secret redaction, choosing and combining backends, custom processors and backends, and asserting on logs in tests. Use when asked to add logging or request logging to a Lauren app, to correlate log lines with a request or trace, to keep secrets out of logs, to write JSON or rotating log files, or to debug missing, duplicated or uncorrelated log lines in an app that imports lauren_logging."
---

# lauren-logging

## Install

Never install `lauren-logging` from PyPI: that name is held by an unrelated party and is
different code. Install from the repository (access required):

```bash
uv add "lauren-logging @ git+https://github.com/lauren-framework/lauren-logging"
```

## Wire it

```python
from lauren import LaurenFactory, module
from lauren_logging import (
    ConsoleBackend,
    LoggingConfig,
    LoggingModule,
    QueueBackend,
    StdlibBackend,
)
from lauren_logging.middleware import request_logging

# for_production() adds ContextvarsProcessor() and RedactSecrets().
LogModule = LoggingModule.for_root(
    LoggingConfig.for_production(
        QueueBackend(StdlibBackend(format="json")), global_tags={"service": "api"}
    )
)


@module(imports=[LogModule])
class AppModule:
    pass


app = LaurenFactory.create(AppModule, global_middlewares=[request_logging()])
```

Every module that injects `LoggingService` must import the same `LogModule` object, or
import a module that does and re-exports it.

## Rules

1. Log a constant message and put the data in fields:
   `log.info("order placed", order_id=7)`. `RateLimit` and searches depend on it.
2. `RedactSecrets()` goes last. It cannot clean what a later processor adds.
3. Bind request data in a middleware, guard or async handler with
   `bind_context(tenant=...)`. Do not clear it: with lauren 1.14 or later it ends with the
   request, after background tasks. A sync handler's bindings stay in its own thread.
4. Use `with scope(...)`, never `async with`.
5. Put network or slow disk destinations behind `QueueBackend`.
6. Use `log.exception("...")` in an `except` block, not `log.error(str(exc))`.

## Test it

```python
from lauren_logging import LoggingConfig, LoggingService

config, captured = LoggingConfig.for_testing()
LoggingService(config).warn("quota low", left=3)
assert captured.find("quota")[0].extra == {"left": 3}
```

In an application test, pass `config` to `LoggingModule.for_root()`.

## Troubleshoot

| Symptom | Cause |
|---|---|
| No `request_id` on lines | `ContextvarsProcessor` is missing |
| Missing in background tasks only | lauren older than 1.14 |
| A bound secret is not masked | `RedactSecrets` comes before `ContextvarsProcessor` |
| `[record withheld: ...]` | that processor raised; stderr has the exception type |
| Records missing under load | `QueueBackend.dropped` is not zero |
| Nothing is written, no error | the level, or a processor returning `None`; use `for_testing()` to see errors |
| Framework lines among yours | `StdlibBackend` shares the `lauren` logger; set `name=` |

The full API is in `llms-full.txt` at the repository root.
