# Backends

A backend writes a `LogRecord` somewhere.

| Backend | Writes | Notes |
|---|---|---|
| `ConsoleBackend` | one readable line to a stream | coloured on a terminal, `stderr` by default |
| `StdlibBackend` | to Python's `logging` | `format="text"` or `"json"` |
| `StructlogBackend` | to `structlog` | `[structlog]` extra; `lauren_logging.backends.structlog_backend` |
| `FileBackend` | one JSON object per line | append mode |
| `RotatingFileBackend` | the same, rotated by size | `max_bytes=10 MiB`, `backups=5` |
| `FanOutBackend` | to several backends | a failing one does not affect the others |
| `QueueBackend` | to another backend, from a thread | for slow destinations |
| `InMemoryBackend` | to a list | for tests; grows without limit |
| `NullBackend` | nowhere | |

```python
from lauren_logging import (
    ConsoleBackend,
    FanOutBackend,
    QueueBackend,
    RotatingFileBackend,
)

backend = FanOutBackend(
    [
        ConsoleBackend(),
        QueueBackend(RotatingFileBackend("logs/app.log", max_bytes=50_000_000)),
    ]
)
```

## Blocking

Every backend except `QueueBackend` writes before `emit` returns, and a handler that is a
coroutine calls it on the event loop. That is fine for a terminal or a local disk under
moderate load. Put anything slower (a network call, a busy disk) behind a `QueueBackend`.

## QueueBackend

- **Overflow.** At most `max_queue` records (10,000) wait. When the queue is full, the new
  record is dropped, `backend.dropped` is incremented, and one warning goes to stderr.
  `drop_on_full=False` waits instead, up to `put_timeout` seconds; that blocks the event
  loop, so it suits batch jobs, not request handlers.
- **Shutdown.** The queue is flushed when the application shuts down, and drained for up
  to five seconds when the interpreter exits. `close()` drains, stops the thread and closes
  the wrapped backend. Records still unwritten are counted in `dropped`.
- **Snapshots.** Dicts, lists, tuples and sets are copied when you log them, so changing
  one afterwards does not change the line. Other objects are not copied.
- **Forking servers.** A worker forked after the backend was created starts its own thread
  and queue on its first record.

## Files

The file backends always write valid JSON: `NaN` becomes a string, a circular reference and
an object whose `str()` fails become placeholders. A field that collides with `ts`,
`level`, `logger`, `message` or `exception` is written as `extra_<name>`.

Give every process its own `RotatingFileBackend` path: two processes rotating one file
rename it under each other. With `logrotate`, use `copytruncate`, because the backends keep
the file open.

## StdlibBackend

If the named logger, or a parent of it below the root, already has a handler, that handler
receives the records. Otherwise the backend attaches one of its own to `stream`. Passing
`stream=` always attaches one, and `attach_default_handler=False` never does. The default
logger name is `lauren`, which the framework also logs to, so its lines appear there too.
Change it with `LoggingConfig(name=...)`.

Two `StdlibBackend`s do not write each other's records, and `close()` detaches the
handlers a backend attached.

## StructlogBackend

An application that has already called `structlog.configure()` keeps its configuration.
Otherwise the backend installs a JSON pipeline on the first record. Pass `processors=` to
install your own, or `configure=False` to never configure anything.

## Safe text output

`ConsoleBackend` and `StdlibBackend(format="text")` escape control characters in messages,
keys and values, so a value containing a newline or a terminal escape sequence stays on
its line. Tracebacks are indented for the same reason.

## Your own backend

Any object with `emit(record)` works. It may be called from several threads.

```python
from lauren_logging import LoggingConfig, LogRecord


class PrintBackend:
    def emit(self, record: LogRecord) -> None:
        print(record.level.name, record.message, record.extra)

    def flush(self) -> None:
        """Optional: called when the application shuts down."""

    def close(self) -> None:
        """Optional: called by LoggingService.close() and by wrapping backends."""


config = LoggingConfig(backend=PrintBackend())
```

Prefer `record.exception` to `record.exc_info` when you write an exception: after redaction
only the former is left.
