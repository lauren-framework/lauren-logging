# Backends

A backend is responsible for emitting a `LogRecord`. All backends implement the `LogBackend` protocol.

## Built-in Backends

| Backend | Description |
|---------|-------------|
| `ConsoleBackend` | Coloured console output via `rich` or plain text |
| `StdlibBackend` | Delegates to Python's `logging` module |
| `StructlogBackend` | Structured JSON via `structlog` (requires `[structlog]` extra) |
| `FileBackend` | Appends to a file |
| `RotatingFileBackend` | File backend with size/time-based rotation |
| `FanOutBackend` | Writes to multiple backends simultaneously |
| `QueueBackend` | Non-blocking async queue with configurable worker |
| `InMemoryBackend` | Captures records in a list (for tests) |
| `NullBackend` | Discards all records silently |

## Custom Backends

```python
from lauren_logging import Backend, LogRecord

class MyBackend:
    def emit(self, record: LogRecord) -> None:
        # send to your destination
        ...
```
