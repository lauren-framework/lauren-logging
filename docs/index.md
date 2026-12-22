# Lauren Logging

Structured logging for the [Lauren web framework](https://lauren-py.dev): an injectable
logger, a processor pipeline, context that follows a request, a request-logging
middleware, and pluggable backends.

- **Injectable**: `LoggingModule.for_root()` provides `LoggingService` through Lauren's DI.
- **Pipeline**: redaction, sampling, rate limiting, timestamps, trace correlation, or any
  callable of your own.
- **Context**: bind a value once and it is on every line of the request, including the
  lines of its background tasks.
- **Backends**: console, stdlib `logging`, structlog, JSON files with rotation, a queue,
  fan-out, and in-memory capture for tests.
- **Contained failures**: an error inside logging is reported on stderr and does not reach
  the request.

## Installation

!!! warning "The PyPI name is not ours"
    `lauren-logging` on PyPI is currently held by an unrelated party and contains
    different code. **Do not run `pip install lauren-logging`.** Install from the
    repository, which requires access to it.

```bash
uv add "lauren-logging @ git+https://github.com/lauren-framework/lauren-logging"
# with extras:
uv add "lauren-logging[structlog,otel] @ git+https://github.com/lauren-framework/lauren-logging"
```

## Quick start

```python
from lauren import LaurenFactory, controller, get, module
from lauren_logging import LoggingConfig, LoggingModule, LoggingService
from lauren_logging.middleware import request_logging


@controller("/")
class HomeController:
    def __init__(self, log: LoggingService) -> None:
        self.log = log

    @get("/")
    async def home(self) -> dict:
        self.log.info("home visited")
        return {"ok": True}


@module(
    imports=[LoggingModule.for_root(LoggingConfig.for_development())],
    controllers=[HomeController],
)
class AppModule:
    pass


app = LaurenFactory.create(AppModule, global_middlewares=[request_logging()])
```

Continue with [Getting started](getting-started.md).
