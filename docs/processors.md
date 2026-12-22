# Processors

A processor is a callable that receives a `LogRecord` and returns a record, or `None` to
drop it. They run in order, between the level filter and the backend.

| Processor | Does |
|---|---|
| `ContextvarsProcessor` | adds the [bound context](context.md) and the request's id, route and trace id |
| `RedactSecrets` | masks credentials |
| `Sampler` | keeps every `rate`-th record below `threshold` (`WARN`) |
| `RateLimit` | limits repeats of one message with a token bucket |
| `TimestampProcessor` | writes the timestamp to a field (`@timestamp`) |
| `OpenTelemetryProcessor` | adds the active span's trace and span ids (`[otel]` extra) |

## Order matters

```python
from lauren_logging import (
    ConsoleBackend,
    ContextvarsProcessor,
    LoggingConfig,
    RateLimit,
    RedactSecrets,
)
from lauren_logging.processors import OpenTelemetryProcessor

config = LoggingConfig(
    backend=ConsoleBackend(),
    processors=[
        RateLimit(burst=20, per_second=5),  # first: a dropped record costs nothing
        ContextvarsProcessor(),
        OpenTelemetryProcessor(),
        RedactSecrets(),  # last: it only cleans what is already on the record
    ],
)
```

`RedactSecrets` **must come after** every processor that adds fields. Placed before
`ContextvarsProcessor`, it never sees the bound values.

`OpenTelemetryProcessor` is `None` in `lauren_logging.processors` when `opentelemetry-api`
is not installed.

## RedactSecrets

It masks:

- the value of any field, at any depth, whose name ends in a credential word: `password`,
  `secret`, `token`, `api_key`, `authorization`, `cookie`, `session_id`, `private_key`,
  `credit_card` and so on, with any prefix (`db_password`, `X-Api-Key`);
- the value of a `(name, value)` tuple with such a name, the shape of raw headers;
- in the message, in string values, and in exception messages and tracebacks: bearer and
  basic credentials, JWTs, `token=...`-style parameters, the password in a URL, and card
  numbers.

```python
from lauren_logging import LogLevel, LogRecord, RedactSecrets

record = LogRecord(
    level=LogLevel.INFO,
    message="callback",
    logger_name="demo",
    extra={
        "url": "/callback?code=1&access_token=abc",
        "headers": {"X-Api-Key": "abc", "accept": "*/*"},
    },
)
assert RedactSecrets()(record).extra == {
    "url": "/callback?code=1&access_token=[REDACTED]",
    "headers": {"X-Api-Key": "[REDACTED]", "accept": "*/*"},
}
```

A numeric id that happens to look like a card number is masked as well, and so is a field
such as `next_page_token`. `key_patterns=` and `message_patterns=` replace the defaults;
`scrub_values=False` limits the text patterns to the message.

This is a safety net. It cannot recognise a secret with neither a telling name nor a
telling shape, so do not log credentials on purpose.

If `RedactSecrets` itself fails, the record is replaced by a placeholder rather than
written unredacted. Give your own processor a class attribute `fail_closed = True` for the
same treatment; any other processor that fails is skipped.

## Your own processor

```python
from lauren_logging import LogRecord


def drop_health_checks(record: LogRecord) -> LogRecord | None:
    if record.extra.get("path") == "/health":
        return None
    return record


def add_region(record: LogRecord) -> LogRecord | None:
    return record.evolve(extra={**record.extra, "region": "eu-west-1"})
```

Records are immutable: return a changed copy with `evolve()`.
