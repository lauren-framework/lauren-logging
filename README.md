<p align="center">
    <em>lauren-logging: production-grade structured logging for the <a href="https://lauren.dev">lauren</a> web framework.</em>
</p>
<p align="center">
<a href="https://github.com/lauren-framework/lauren-logging/actions/workflows/ci.yml">
    <img src="https://github.com/lauren-framework/lauren-logging/actions/workflows/ci.yml/badge.svg?branch=main" alt="CI">
</a>
<a href="https://pypi.org/project/lauren-logging">
    <img src="https://img.shields.io/pypi/v/lauren-logging?color=%2334D058&label=pypi%20package" alt="Package version">
</a>
<a href="https://pypi.org/project/lauren-logging">
    <img src="https://img.shields.io/pypi/pyversions/lauren-logging.svg?color=%2334D058" alt="Supported Python versions">
</a>
<a href="https://github.com/lauren-framework/lauren-logging/blob/main/LICENSE">
    <img src="https://img.shields.io/github/license/lauren-framework/lauren-logging.svg?color=%2334D058" alt="License">
</a>
<a href="https://github.com/astral-sh/ruff">
    <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff">
</a>
</p>

---

**Documentation**: <a href="https://lauren.dev" target="_blank">https://lauren.dev</a>

**Source Code**: <a href="https://github.com/lauren-framework/lauren-logging" target="_blank">https://github.com/lauren-framework/lauren-logging</a>

---

lauren-logging is a structured-logging module for the [lauren](https://lauren.dev) Python
web framework. Modelled after NestJS's `LoggerModule.forRoot(...)` and structlog's
bound-logger ergonomics, it gives you:

* **Processor pipeline**: chain transformations (redact → sample → enrich) before records
  hit the backend. Returning `None` from any processor drops the record silently.
* **Contextvars-based context**: bind `request_id`, `user_id`, `tenant` once per async
  task — every log line in the request picks it up automatically.
* **Request-logging middleware**: propagates `X-Request-ID`, stamps `request.state`, emits
  a structured summary (method / path / status / duration_ms). Auto-levelled by status.
* **Batteries-included backends**: `ConsoleBackend`, `FileBackend`, `RotatingFileBackend`,
  `FanOutBackend`, `QueueBackend`, `StdlibBackend`, `StructlogBackend`, `NullBackend`,
  `InMemoryBackend`.
* **Built-in processors**: `RedactSecrets`, `Sampler`, `RateLimit`, `ContextvarsProcessor`,
  `TimestampProcessor`, `OpenTelemetryProcessor` (optional dep).
* **Startup-validated**: `LoggingConfig` is a frozen dataclass — misconfiguration is caught
  at import time, not on the first log line.

## Requirements

Python **3.11**, **3.12**, and **3.13** are supported. Requires
[lauren](https://pypi.org/project/lauren) ≥ 1.0.0.

## Installation

```console
$ pip install lauren-logging
```

Optional extras:

```console
$ pip install "lauren-logging[structlog]"   # structlog backend
$ pip install "lauren-logging[otel]"        # OpenTelemetry processor
$ pip install "lauren-logging[all]"         # both extras
```

## Example

### Create it

Wire logging into your lauren application with `LoggingModule.for_root(...)`:

```python
from pydantic import BaseModel

from lauren import LaurenFactory, controller, get, post, module, injectable, Path, Json
from lauren_logging import (
    LoggingModule,
    LoggingConfig,
    LoggingService,
    ConsoleBackend,
    ContextvarsProcessor,
    RedactSecrets,
    TimestampProcessor,
)
from lauren_logging.middleware import request_logging


class CreateItem(BaseModel):
    name: str
    price: float


LogModule = LoggingModule.for_root(
    LoggingConfig(
        backend=ConsoleBackend(),
        level="INFO",
        processors=[
            RedactSecrets(),
            ContextvarsProcessor(),
            TimestampProcessor(),
        ],
        global_tags={"service": "items"},
    )
)


@injectable()
class ItemService:
    def __init__(self, log: LoggingService) -> None:
        self.log = log

    def create(self, item: CreateItem) -> dict:
        self.log.info("item created", name=item.name, price=item.price)
        return {"name": item.name, "price": item.price}


@controller("/items")
class ItemController:
    def __init__(self, svc: ItemService) -> None:
        self.svc = svc

    @get("/{id}")
    async def get_item(self, id: Path[int]) -> dict:
        return {"id": id}

    @post("/")
    async def create_item(self, body: Json[CreateItem]) -> dict:
        return self.svc.create(body), 201


@module(imports=[LogModule], providers=[ItemService], controllers=[ItemController])
class AppModule:
    pass


app = LaurenFactory.create(
    AppModule,
    global_middlewares=[request_logging()],
    docs_url="/docs",
)
```

### Run it

```console
$ uvicorn main:app --reload

INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     [lauren] startup complete: 2 modules, 1 controller, 2 routes
```

### Check it

Every request emits a structured summary line:

```
INFO  [lauren] POST /items/ status=201 duration_ms=1.2 request_id=abc-123
```

Fields and sensitive values are automatically redacted by `RedactSecrets`. Bound context
from `ContextvarsProcessor` appears on every log line within the same async task.

### Interactive API docs

Go to <a href="http://127.0.0.1:8000/docs" target="_blank">http://127.0.0.1:8000/docs</a>
for the automatic Swagger UI documentation.

## Example upgrade: async factory

Use `LoggingModule.for_root_async(...)` when the logging config depends on DI-resolved
settings (e.g. choosing the backend based on an environment variable):

```python
from lauren import injectable, Scope
from lauren_logging import LoggingModule, LoggingConfig, ConsoleBackend, QueueBackend


@injectable(scope=Scope.SINGLETON)
class Settings:
    DEBUG: bool = False
    LOG_LEVEL: str = "INFO"


def make_logging_cfg(settings: Settings) -> LoggingConfig:
    backend = ConsoleBackend() if settings.DEBUG else QueueBackend(ConsoleBackend())
    return LoggingConfig(backend=backend, level=settings.LOG_LEVEL)


LogModule = LoggingModule.for_root_async(
    factory=make_logging_cfg,
    injects=[Settings],
)


@module(imports=[LogModule], providers=[Settings])
class AppModule:
    pass


app = LaurenFactory.create(AppModule)
```

### Preset configs

`LoggingConfig` ships three factory classmethods for common scenarios:

```python
# Development — ConsoleBackend at DEBUG, ANSI colour auto-detected.
cfg = LoggingConfig.for_development()

# Production — supply your own backend; INFO level; propagate_uncaught=True.
cfg = LoggingConfig.for_production(backend=QueueBackend(ConsoleBackend()))

# Testing — returns (config, InMemoryBackend); DEBUG; propagate_uncaught=False.
config, backend = LoggingConfig.for_testing()
```

### Contextvars context

Set the request id once in middleware, see it on every log line until the request returns:

```python
from lauren_logging import bind_context, clear_context, scope

# Bind for the lifetime of an async task:
bind_context(request_id="abc-123", user_id=42)
log.info("charged customer")
# → message=charged customer  request_id=abc-123  user_id=42

clear_context()

# Bind for a synchronous block:
with scope(operation="charge", customer=42):
    do_work()
```

### Backends

```python
from lauren_logging import (
    ConsoleBackend, FileBackend, RotatingFileBackend,
    FanOutBackend, QueueBackend, NullBackend, InMemoryBackend,
)

ConsoleBackend(colour=None)              # TTY-aware ANSI colour (default)
FileBackend("/var/log/app.log")          # append-mode JSON lines
RotatingFileBackend("/var/log/app.log", max_bytes=10 * 1024 * 1024, backups=5)
FanOutBackend([ConsoleBackend(), RotatingFileBackend("/var/log/app.log")])
QueueBackend(ConsoleBackend(), max_queue=10_000)  # non-blocking emission
NullBackend()                            # silent (useful in CLI sub-commands)
InMemoryBackend()                        # captures records for tests
```

### Testing

```python
from lauren_logging import InMemoryBackend, LoggingConfig, LoggingModule

config, backend = LoggingConfig.for_testing()
LogModule = LoggingModule.for_root(config)

# ... build the app and exercise the code under test ...

assert backend.find("item_created")[0].extra["name"] == "widget"
```

`InMemoryBackend` exposes `.records`, `.messages()`, `.find(substring)`, `.levels()`,
and `.clear()`.

## Recap

In summary, you declare logging configuration once at module level. lauren-logging
takes care of:

* Routing every log call through your processor chain before the backend sees it.
* Propagating `X-Request-ID` and binding contextvars automatically for each request.
* Redacting secrets and PII before records leave the process.
* Generating interactive docs via lauren's OpenAPI integration.

## Development

```console
$ uv tool install prek      # one-time
$ prek install              # wires up the git hook
$ nox                       # lint + tests + typecheck
```

The full test suite runs with:

```console
$ nox -s tests
```

## License

This project is licensed under the terms of the [MIT license](LICENSE).
