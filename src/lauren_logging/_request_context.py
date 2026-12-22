"""The seam to ``lauren.current_context()``, which exists from lauren 1.14.

On an older framework :func:`current_context` always returns ``None`` and the
callers fall back to what they can do alone.
"""

from __future__ import annotations

from typing import Any

try:
    from lauren.context import current_context as _current_context
except ImportError:
    _current_context = None  # type: ignore[assignment]

#: Whether the installed framework publishes a request context.
AVAILABLE = _current_context is not None


def current_context() -> Any | None:
    """The framework's context for the current request, job or connection."""
    return _current_context() if _current_context is not None else None


def is_within(owner: Any) -> bool:
    """Whether the current work is ``owner`` or derives from it.

    A background task or a WebSocket message has its own context, whose ``parent``
    chain leads back to the request or connection that caused it.
    """
    context = current_context()
    while context is not None:
        if context is owner:
            return True
        context = context.parent
    return False
