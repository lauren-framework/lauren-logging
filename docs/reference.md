# API Reference

## Core

### `LoggingConfig`

Frozen dataclass holding logging configuration.

**Preset classmethods:**

- `LoggingConfig.for_development(level=..., processors=..., global_tags=..., name=...)` — `ConsoleBackend` at DEBUG.
- `LoggingConfig.for_production(backend, level=..., processors=..., global_tags=..., name=...)` — caller-supplied backend at INFO.
- `LoggingConfig.for_testing(level=..., processors=...)` → `(config, InMemoryBackend)`.

### `LoggingService`

Injectable singleton logger. Obtain via DI:

```python
def __init__(self, logger: LoggingService) -> None: ...
```

Methods: `debug`, `info`, `warning`, `error`, `critical`, `verbose`, `log`, `bind`.

### `LoggingModule`

Lauren module that registers `LoggingService`.

- `LoggingModule.for_root(config)` — synchronous factory.
- `LoggingModule.for_root_async(config)` — async factory.

## Levels

```python
from lauren_logging import LogLevel

LogLevel.DEBUG | INFO | WARNING | ERROR | CRITICAL | VERBOSE
LogLevel.parse("INFO")  # → LogLevel.INFO
```

## Context

```python
from lauren_logging.context import bind_context, clear_context, get_context, scope
```

## Backends

`ConsoleBackend`, `StdlibBackend`, `StructlogBackend`, `FileBackend`,
`RotatingFileBackend`, `FanOutBackend`, `QueueBackend`, `InMemoryBackend`, `NullBackend`

## Processors

`ContextvarsProcessor`, `RedactSecrets`, `Sampler`, `RateLimit`,
`TimestampProcessor`, `OpenTelemetryProcessor`
