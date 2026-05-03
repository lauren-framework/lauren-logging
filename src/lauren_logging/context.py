"""Async-safe contextual logging via :mod:`contextvars`.

The standard ``service.bind(...)`` returns a child object that
handlers must thread manually. That works for synchronous, top-down
codepaths but is awkward in async services where a request id set by
middleware needs to surface on every log line *anywhere* in the
request — even from deep helper functions that never received the
logger.

This module solves that with a contextvar-keyed dict:

* ``bind_context(request_id="abc", user_id=42)`` adds keys to the
  current async task's context;
* ``clear_context()`` empties it (typically called by middleware after
  the request finishes, so the next request on the same worker
  doesn't inherit stale state);
* :class:`ContextvarsProcessor` (in :mod:`.processors.context`) reads
  the dict and merges it into every emitted record's ``extra``.

Because :mod:`contextvars` is the standard library mechanism for
async-task locals, the bindings naturally do the right thing under
``asyncio.gather``, ``asyncio.create_task``, threadpool offloads via
``run_in_executor``, and any other primitive that copies the current
context. No magic, no globals — just the same pattern structlog and
the OpenTelemetry SDK use.
"""

from __future__ import annotations

import contextvars
from contextlib import contextmanager
from typing import Any, Iterator


# A single contextvar holds a *dict*. We could expose one var per key,
# but that requires every caller to know the keys ahead of time.
# Using a single dict keeps the surface generic — bindings are pure
# free-form metadata — at the cost of one allocation per bind call,
# which is negligible compared to the I/O the logger triggers.
_LOG_CTX: contextvars.ContextVar[dict[str, Any]] = contextvars.ContextVar(
    "lauren_logging_context", default={}
)


def bind_context(**kwargs: Any) -> contextvars.Token[dict[str, Any]]:
    """Add ``kwargs`` to the current task's logging context.

    Returns a :class:`contextvars.Token` that callers can pass to
    :func:`reset_context` to undo this single binding while leaving
    earlier bindings in place. For request-scoped middleware the
    simpler :func:`clear_context` (or the :func:`scope` context
    manager) is usually enough.

    Example::

        async def handler(req):
            bind_context(request_id=req.headers["x-request-id"])
            await downstream()        # any log line in here picks it up

    Bindings are *additive*: calling ``bind_context(a=1)`` and then
    ``bind_context(b=2)`` results in ``{a: 1, b: 2}``. Re-binding the
    same key overwrites the previous value.
    """
    current = _LOG_CTX.get()
    merged = {**current, **kwargs}
    return _LOG_CTX.set(merged)


def reset_context(token: contextvars.Token[dict[str, Any]]) -> None:
    """Roll back the context to the state before ``token`` was created."""
    _LOG_CTX.reset(token)


def clear_context() -> None:
    """Clear *all* bindings on the current task's context.

    Idempotent — calling it on an already-empty context is a no-op.
    """
    _LOG_CTX.set({})


def get_context() -> dict[str, Any]:
    """Return a copy of the current task's logging context.

    The returned dict is a shallow copy so callers cannot accidentally
    mutate the contextvar's stored value.
    """
    return dict(_LOG_CTX.get())


@contextmanager
def scope(**kwargs: Any) -> Iterator[None]:
    """Bind ``kwargs`` for the duration of the ``with`` block.

    Restores the previous context on exit, even if the block raised.
    Most useful in synchronous helpers and tests; for request-scoped
    middleware, prefer :func:`bind_context` + :func:`clear_context`
    so the bindings persist across the whole async call tree.

    Example::

        with scope(operation="charge", customer=42):
            log.info("starting")
            do_work()
            log.info("done")
    """
    token = bind_context(**kwargs)
    try:
        yield
    finally:
        reset_context(token)


__all__ = [
    "bind_context",
    "reset_context",
    "clear_context",
    "get_context",
    "scope",
]
