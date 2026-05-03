# Processors

Processors transform or filter `LogRecord` objects before they reach the backend.

## Built-in Processors

| Processor | Description |
|-----------|-------------|
| `ContextvarsProcessor` | Injects fields bound via `bind_context` |
| `RedactSecrets` | Redacts sensitive fields by key pattern |
| `Sampler` | Probabilistic sampling (drop fraction of records) |
| `RateLimit` | Per-key rate-limited emission |
| `TimestampProcessor` | Adds ISO-8601 timestamp |
| `OpenTelemetryProcessor` | Emits OTEL log events (requires `[otel]` extra) |

## Custom Processors

```python
from lauren_logging import LogRecord

def my_processor(record: LogRecord) -> LogRecord | None:
    # Return None to drop the record
    return record.evolve(extra={**record.extra, "env": "production"})
```
