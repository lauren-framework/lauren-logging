"""Backend that forwards records to ``structlog``.

``structlog`` is an optional dependency. The import is deferred to
:meth:`StructlogBackend.__init__` so applications that don't install
the extra never pay the cost \u2014 importing ``lauren_logging.backends``
must stay free of structlog.

The backend translates our :class:`LogRecord` into a structlog
``BoundLogger`` call. Users keep full control of structlog's
processor pipeline; we just invoke whichever ``info`` /
``warn`` / ``error`` / ``debug`` method matches the level, and
hand the extras as keyword arguments \u2014 which is precisely the
shape structlog wants.
"""

from __future__ import annotations

from typing import Any

from . import Backend, LogRecord
from ..levels import LogLevel


class StructlogBackend:
    """Push records into a ``structlog`` logger.

    Args:
        configure: When ``True`` (the default), call
            :func:`structlog.configure` once with a sensible default
            processor chain so the backend works out of the box. Set
            to ``False`` to defer all configuration to the caller \u2014
            useful when the application already wires structlog at
            boot time and just wants this backend to call into it.
        processors: Custom processor list passed to
            :func:`structlog.configure` when ``configure=True``.
            Ignored when ``configure=False``.
        wrapper_class: Optional override for the bound-logger class.
    """

    def __init__(
        self,
        *,
        configure: bool = True,
        processors: list[Any] | None = None,
        wrapper_class: Any = None,
    ) -> None:
        try:
            import structlog  # noqa: F401
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "StructlogBackend requires the 'structlog' package. "
                "Install with: pip install lauren-logging[structlog]"
            ) from exc
        self._configure = configure
        self._processors = processors
        self._wrapper_class = wrapper_class
        self._configured = False

    def _ensure_configured(self) -> None:
        if self._configured or not self._configure:
            self._configured = True
            return
        import structlog

        procs = self._processors or [
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ]
        kwargs: dict[str, Any] = {"processors": procs}
        if self._wrapper_class is not None:
            kwargs["wrapper_class"] = self._wrapper_class
        structlog.configure(**kwargs)
        self._configured = True

    # ------------------------------------------------------------------

    def emit(self, record: LogRecord) -> None:
        self._ensure_configured()
        import structlog

        bound = structlog.get_logger(record.logger_name)
        # structlog's bound-logger methods accept keyword extras and
        # render them through the processor chain. Map our enum to the
        # name structlog dispatches on (``info``, ``warn``, \u2026).
        method_name = {
            LogLevel.DEBUG: "debug",
            LogLevel.VERBOSE: "debug",  # structlog has no verbose tier.
            LogLevel.INFO: "info",
            LogLevel.WARN: "warning",
            LogLevel.ERROR: "error",
            LogLevel.CRITICAL: "critical",
        }.get(record.level, "info")
        method = getattr(bound, method_name)
        kwargs = dict(record.extra)
        if record.exc_info is not None:
            kwargs["exc_info"] = record.exc_info
        method(record.message, **kwargs)


__all__ = ["StructlogBackend"]
