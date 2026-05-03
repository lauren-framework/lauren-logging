# Lauren Logging

Configurable logging module for the [Lauren web framework](https://github.com/your-org/lauren) — pluggable backends, processor pipelines, and `contextvars`-based binding.

## Features

- **Pluggable backends** — Console, Stdlib, Structlog, File, RotatingFile, Queue, FanOut, InMemory, Null
- **Processor pipelines** — ContextVars injection, secret redaction, sampling, rate-limiting, OpenTelemetry
- **Context binding** — `bind_context` / `scope` for correlation IDs and structured fields
- **Request logging** — drop-in middleware for per-request structured logs
- **Lauren module** — integrates via `LoggingModule.for_root()` with DI

## Quick Start

```python
from lauren import LaurenFactory, module
from lauren_logging import LoggingModule, LoggingConfig

@module(
    imports=[LoggingModule.for_root(LoggingConfig.for_development())],
    controllers=[...],
    providers=[...],
)
class AppModule:
    pass

app = LaurenFactory.create(AppModule)
```

## Installation

```bash
uv add lauren-logging
# With structlog backend:
uv add "lauren-logging[structlog]"
# With OpenTelemetry processor:
uv add "lauren-logging[otel]"
# All extras:
uv add "lauren-logging[all]"
```

## Navigation

- [Getting Started](getting-started.md)
- [Backends](backends.md)
- [Processors](processors.md)
- [Context Binding](context.md)
- [Request Logging](request-logging.md)
- [API Reference](reference.md)
