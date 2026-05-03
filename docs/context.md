# Context Binding

`lauren_logging` uses `contextvars` to propagate structured fields automatically across async boundaries.

## API

```python
from lauren_logging.context import bind_context, clear_context, get_context, scope

# Bind fields to the current async context
bind_context(request_id="abc123", user_id=42)

# Read current context
ctx = get_context()  # {"request_id": "abc123", "user_id": 42}

# Scoped binding (async context manager — restores previous context on exit)
async with scope(request_id="xyz"):
    ...  # request_id="xyz" is bound here only

# Clear all bound fields
clear_context()
```

## With `ContextvarsProcessor`

Add `ContextvarsProcessor` to your config's processor list to have bound fields automatically merged into every log record:

```python
from lauren_logging import LoggingConfig
from lauren_logging.processors import ContextvarsProcessor

cfg = LoggingConfig.for_development(processors=[ContextvarsProcessor()])
```
