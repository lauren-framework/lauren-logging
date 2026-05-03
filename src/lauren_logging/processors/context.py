"""Processor that merges the contextvars-bound dict into every record.

Pair with :func:`lauren_logging.context.bind_context` so any code under
the bind sees its keys on every emitted log line — request ids set by
middleware, user ids set by an auth guard, tenant scoping set by a
multi-tenant resolver, all without threading a logger argument
through every helper function.
"""

from __future__ import annotations

from ..backends import LogRecord
from ..context import get_context


class ContextvarsProcessor:
    """Merge the current task's contextvars bindings into ``record.extra``.

    Existing extras win on key collision (most-specific source wins).
    Order: ``global_tags`` < ``contextvars`` < per-call extras. This
    matches the rule the service applies for ``bind()`` so the two
    mechanisms compose intuitively.

    Args:
        prefix: Optional prefix prepended to every contextvars key
            before merging. Useful when you want to keep
            request-context fields visually distinct in the JSON
            output (e.g. ``ctx.request_id``).
    """

    __slots__ = ("_prefix",)

    def __init__(self, *, prefix: str = "") -> None:
        self._prefix = prefix

    def __call__(self, record: LogRecord) -> LogRecord:
        ctx = get_context()
        if not ctx:
            return record
        # Build the merged dict. Per-call extras (already on the record)
        # are layered ON TOP of the contextvars dict, so a per-call
        # ``request_id="override"`` beats the contextvars one. This is
        # the ordering every other structured logger uses.
        if self._prefix:
            prefixed = {f"{self._prefix}{k}": v for k, v in ctx.items()}
            merged = {**prefixed, **record.extra}
        else:
            merged = {**ctx, **record.extra}
        return record.evolve(extra=merged)


__all__ = ["ContextvarsProcessor"]
