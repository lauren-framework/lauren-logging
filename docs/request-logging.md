# Request logging

`request_logging()` returns a middleware class that gives each request an id and logs one
summary line for it.

```python
from lauren import LaurenFactory, controller, get, module
from lauren.testing import TestClient
from lauren_logging import ContextvarsProcessor, LoggingConfig, LoggingModule
from lauren_logging.middleware import request_logging

config, captured = LoggingConfig.for_testing(processors=[ContextvarsProcessor()])


@controller("/ping")
class PingController:
    @get("/")
    async def ping(self) -> dict:
        return {"ok": True}


@module(imports=[LoggingModule.for_root(config)], controllers=[PingController])
class AppModule:
    pass


app = LaurenFactory.create(AppModule, global_middlewares=[request_logging()])

response = TestClient(app).get("/ping/", headers={"x-request-id": "abc-123"})
assert response.header("x-request-id") == "abc-123"

[line] = captured.records
assert line.message == "request"
assert line.extra["method"] == "GET"
assert line.extra["status"] == 200
assert line.extra["request_id"] == "abc-123"
```

The application must import a `LoggingModule`; without one it fails to start.

## The summary line

| Field | Meaning |
|---|---|
| `method`, `path` | from the request; the query string is not logged |
| `route` | the route template (lauren 1.14 or later) |
| `status` | the response status, or 500 when the handler raised |
| `duration_ms` | up to the response, or to the end of a streamed body |
| `streamed`, `completed` | only for streamed bodies; `completed` is `false` when it stopped early |
| `error` | the exception type when a streamed body failed (logged at ERROR) |
| `cancelled` | `true`, with status 499, when the request was cancelled before a response existed |

For a streamed response, server-sent events included, the line is written when the stream
ends. File responses are logged when they are ready, because the server may send the file
itself.

## The request id

The inbound header is used when it is 1 to 128 characters of `[A-Za-z0-9._:-]`; any other
value is replaced, because the id ends up in logs and in a response header. With lauren
1.14 or later the id is the framework's `current_context().request_id`, so the framework's
own log lines carry the same one. It is echoed on the response, set on
`request.state.request_id`, and bound for `ContextvarsProcessor`.

Clients can choose the id they send. Do not use it for anything but correlation. With
`trust_inbound=False`, set `ObservabilityConfig(trust_inbound_request_id=False)` too, or
the framework and this middleware will use different ids.

## Options

```python
from lauren_logging import LogLevel

middleware = request_logging(
    header_name="x-request-id",
    state_attr="request_id",
    trust_inbound=True,
    log_summary=True,
    summary_level_2xx=LogLevel.INFO,
    summary_level_4xx=LogLevel.WARN,
    summary_level_5xx=LogLevel.ERROR,
    extra_extractor=lambda request, response, seconds: {
        "tenant": request.headers.get("x-tenant"),
    },
)
```

`generator=` replaces the function that makes new ids. The framework does not see it;
prefer `ObservabilityConfig(request_id_factory=...)` with lauren 1.14.

To leave health checks out of the log, drop them in a
[processor](processors.md#your-own-processor).
