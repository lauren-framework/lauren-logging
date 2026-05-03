"""Request-logging middleware for Lauren applications.

The middleware does three things every web service eventually wants:

1. **Generate / propagate a request id.** Reads the configured
   inbound header (``x-request-id`` by default), or generates a
   fresh UUIDv4 hex when the client didn't send one. Echoes it back
   on the response so downstream callers can correlate.
2. **Bind it via :mod:`contextvars`.** Any code in the request path
   — including helpers ten levels deep — automatically logs with
   the request id, provided the configured :class:`LoggingConfig`
   includes a :class:`ContextvarsProcessor`. Cleared on the way out
   so the next request on the same worker doesn't inherit stale
   state.
3. **Emit a request-summary log line.** ``method``, ``path``,
   ``status``, and ``duration_ms`` at the appropriate level (INFO
   for 2xx/3xx, WARN for 4xx, ERROR for 5xx). The line carries the
   request id so a single grep finds every event for a given trace.

Configuration is via a factory function that captures the
:class:`LoggingService` at construction time — the framework then
treats the returned class like any other ``@middleware``.

Usage
-----

.. code-block:: python

    from lauren import LaurenFactory
    from lauren_logging import LoggingModule, LoggingConfig, ContextvarsProcessor
    from lauren_logging.middleware import request_logging

    LogModule = LoggingModule.for_root(
        LoggingConfig(
            backend=ConsoleBackend(),
            processors=[ContextvarsProcessor()],
        )
    )

    @module(imports=[LogModule], controllers=[...])
    class AppModule: ...

    app = await LaurenFactory.create(
        AppModule,
        global_middlewares=[request_logging()],
    )

The factory returns a freshly-decorated middleware class. Two
``request_logging(...)`` calls produce independent classes, which is
what Lauren's strict-inheritance rule expects.
"""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable

from lauren import middleware

from .context import bind_context, clear_context
from .levels import LogLevel
from .service import LoggingService


def _default_id() -> str:
    return uuid.uuid4().hex


def request_logging(
    *,
    header_name: str = "x-request-id",
    state_attr: str = "request_id",
    generator: Callable[[], str] = _default_id,
    trust_inbound: bool = True,
    log_summary: bool = True,
    summary_level_2xx: LogLevel = LogLevel.INFO,
    summary_level_4xx: LogLevel = LogLevel.WARN,
    summary_level_5xx: LogLevel = LogLevel.ERROR,
    extra_extractor: Callable[[Any, Any, float], dict[str, Any]] | None = None,
) -> type:
    """Build a configured request-logging middleware class.

    Parameters
    ----------
    header_name:
        HTTP header read from the incoming request and written on
        the outgoing response. Default ``X-Request-ID``.
    state_attr:
        Attribute name to set on ``request.state``. Default
        ``request_id``.
    generator:
        Callable returning a fresh request id when the inbound
        header is missing. Default: 32-char UUIDv4 hex.
    trust_inbound:
        When ``True`` (default), use the inbound header's value if
        present. Set ``False`` to always mint a new id at this hop.
    log_summary:
        When ``True`` (default), emit one log line per request after
        the handler runs.
    summary_level_2xx / summary_level_4xx / summary_level_5xx:
        Severity used for the summary line based on response status.
        Defaults: INFO / WARN / ERROR.
    extra_extractor:
        Optional callable ``(request, response, duration_seconds) ->
        dict``. The returned mapping is merged into the summary log
        line's extras. Use this for tenant ids, user ids, etc.
    """
    cfg_header = header_name.lower()
    cfg_state_attr = state_attr
    cfg_generator = generator
    cfg_trust = bool(trust_inbound)
    cfg_log_summary = bool(log_summary)
    cfg_2xx = summary_level_2xx
    cfg_4xx = summary_level_4xx
    cfg_5xx = summary_level_5xx
    cfg_extra = extra_extractor

    def _level_for_status(status: int) -> LogLevel:
        if status >= 500:
            return cfg_5xx
        if status >= 400:
            return cfg_4xx
        return cfg_2xx

    async def dispatch(self, request: Any, call_next: Any) -> Any:
        # 1. Resolve / mint the request id.
        if cfg_trust:
            rid = request.headers.get(cfg_header) or cfg_generator()
        else:
            rid = cfg_generator()

        # 2. Stamp it on request.state for in-handler access.
        try:
            request.state.set(cfg_state_attr, rid)
        except Exception:
            # Some custom Request impls might not expose ``state.set``;
            # fall back to attribute assignment as the framework does.
            try:
                setattr(request.state, cfg_state_attr, rid)
            except Exception:
                pass

        # 3. Bind it on contextvars so downstream code that uses
        #    ContextvarsProcessor picks it up automatically.
        bind_context(**{cfg_state_attr: rid})

        # 4. Time + dispatch.
        t0 = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            duration = time.monotonic() - t0
            if cfg_log_summary:
                # Emit the summary at ERROR — we don't yet have a
                # response, so synthesise the status as 500 to match
                # what the framework will turn the exception into.
                fields: dict[str, Any] = {
                    "method": getattr(request, "method", "?"),
                    "path": getattr(request, "path", "?"),
                    "status": 500,
                    "duration_ms": round(duration * 1000, 2),
                }
                if cfg_extra is not None:
                    try:
                        fields.update(cfg_extra(request, None, duration))
                    except Exception:
                        fields["extra_error"] = True
                self._log.error("request", **fields)
            clear_context()
            raise

        # 5. Echo the request id back on the response (don't override).
        try:
            if not response.headers.get(cfg_header):
                response = response.with_header(cfg_header, rid)
        except Exception:
            pass

        # 6. Summary line.
        duration = time.monotonic() - t0
        if cfg_log_summary:
            status = getattr(response, "status", 0) or 0
            fields = {
                "method": getattr(request, "method", "?"),
                "path": getattr(request, "path", "?"),
                "status": status,
                "duration_ms": round(duration * 1000, 2),
            }
            if cfg_extra is not None:
                try:
                    fields.update(cfg_extra(request, response, duration))
                except Exception:
                    fields["extra_error"] = True
            level = _level_for_status(status)
            # Map level -> service method name. We can't use ``log.log``
            # because the service's ``log`` is an alias for ``info``.
            method = {
                LogLevel.DEBUG: "debug",
                LogLevel.VERBOSE: "verbose",
                LogLevel.INFO: "info",
                LogLevel.WARN: "warn",
                LogLevel.ERROR: "error",
                LogLevel.CRITICAL: "critical",
            }.get(level, "info")
            getattr(self._log, method)("request", **fields)

        # 7. Clear the contextvars so the next request on this worker
        #    doesn't inherit our request id.
        clear_context()
        return response

    def __init__(self, log: LoggingService) -> None:
        # The middleware is auto-marked as injectable by the @middleware
        # decorator, so its __init__ runs through DI. Taking
        # ``LoggingService`` here is exactly the path Lauren resolves
        # for any other middleware that wants to log.
        # Note: the parameter has NO default — Lauren's DI treats
        # parameters with defaults as optional (the default is used
        # if no provider is registered). For this middleware to be
        # useful the user MUST import LoggingModule into their app
        # module, so a missing LoggingService is a configuration bug
        # we want to surface at startup, not silently no-op.
        self._log = log

    cls = type(
        "ConfiguredRequestLoggingMiddleware",
        (),
        {
            "__init__": __init__,
            "dispatch": dispatch,
            "__doc__": "Lauren middleware produced by request_logging(...).",
        },
    )
    return middleware()(cls)


__all__ = ["request_logging"]
