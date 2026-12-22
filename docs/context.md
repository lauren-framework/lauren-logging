# Context binding

Bind a value once and every line logged by the current task carries it, provided the
configuration has a `ContextvarsProcessor`.

```python
from lauren_logging import bind_context, clear_context, get_context, scope

bind_context(tenant="acme", user_id=42)
assert get_context() == {"tenant": "acme", "user_id": 42}

with scope(operation="charge"):  # an ordinary `with`, also inside a coroutine
    assert get_context()["operation"] == "charge"
assert "operation" not in get_context()

clear_context()
assert get_context() == {}
```

`bind_context()` returns a token; `reset_context(token)` undoes that one binding.

## How long a binding lasts

With lauren 1.14 or later, a binding made while a request is served belongs to that
request. It stays visible through the handler, a streamed response body and the request's
background tasks, and is gone afterwards. You do not have to clear anything.

| Where you bind | Visible in | Until |
|---|---|---|
| a request (middleware, guard, handler) | the rest of the request, its stream and background tasks | the request ends |
| a background task | that task | the task ends |
| outside a request | the current task and tasks it starts | it is reset or cleared |

With an older lauren there is no request context to attach to. `request_logging()` then
removes its request id when the handler returns, before background tasks run, and your own
bindings last as long as the task that made them.

`contextvars` rules apply: a sync handler runs in a worker thread with a copy of the
context, so what it binds is visible inside it but not to the middleware around it. The
same is true for `asyncio.create_task()`.

## What the processor adds

With lauren 1.14 or later `ContextvarsProcessor` also adds, when known:

| Field | Value |
|---|---|
| `request_id` | the framework's request id |
| `route` | the route template, such as `/users/{id}` |
| `trace_id` | from an inbound W3C `traceparent` header |

This works for WebSocket gateways and jobs too, without any middleware. Turn it off with
`ContextvarsProcessor(request_context=False)`.

Fields already on the record (global tags, `bind()` tags, the call's own arguments) win over
bindings, and bindings win over the request context.
