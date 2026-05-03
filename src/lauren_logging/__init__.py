"""``lauren-logging`` — a configurable logging module for the lauren web framework.

Public surface in two lines::

    from lauren_logging import (
        LoggingModule, LoggingConfig, LoggingService,
        StdlibBackend, NullBackend, InMemoryBackend, ConsoleBackend,
        FileBackend, RotatingFileBackend, FanOutBackend, QueueBackend,
        ContextvarsProcessor, RedactSecrets, Sampler, RateLimit,
        TimestampProcessor, LogLevel,
        bind_context, clear_context, get_context, scope,
    )
    from lauren_logging.backends.structlog_backend import StructlogBackend  # extra
    from lauren_logging.processors import OpenTelemetryProcessor              # extra
    from lauren_logging.middleware import request_logging                     # framework integration

Typical use::

    LogModule = LoggingModule.for_root(
        LoggingConfig(
            level="INFO",
            backend=ConsoleBackend(),
            processors=[ContextvarsProcessor(), RedactSecrets()],
            global_tags={"service": "billing"},
        ),
    )

    @module(imports=[LogModule], controllers=[BillingController])
    class AppModule: ...

Inject the service anywhere::

    @injectable()
    class BillingService:
        def __init__(self, log: LoggingService) -> None: ...

The library was built deliberately on top of lauren's *existing* DI
primitives (function providers, module imports/exports) so it works
with stock ``lauren>=1.0`` without any framework changes. See the
README for the full feature tour.
"""

from __future__ import annotations

from .backends import Backend, ExceptionInfo, LogRecord
from .backends.console import ConsoleBackend
from .backends.fanout import FanOutBackend
from .backends.file import FileBackend, RotatingFileBackend
from .backends.null import InMemoryBackend, NullBackend
from .backends.queue import QueueBackend
from .backends.stdlib import StdlibBackend
from .config import LoggingConfig
from .context import (
    bind_context,
    clear_context,
    get_context,
    reset_context,
    scope,
)
from .levels import LogLevel
from .module import LoggingModule
from .processors import (
    ContextvarsProcessor,
    Processor,
    RateLimit,
    RedactSecrets,
    Sampler,
    TimestampProcessor,
)
from .service import BoundLogger, LoggingService

# StructlogBackend and OpenTelemetryProcessor are intentionally NOT
# re-exported at the top level so importing ``lauren_logging`` never
# triggers an optional extra. Users who installed the relevant extra
# reach them through their explicit submodule paths.

try:
    from importlib.metadata import version

    __version__ = version("lauren-logging")
except Exception:
    __version__ = "0.2.0"

__all__ = [
    # Module factory
    "LoggingModule",
    # Configuration value object
    "LoggingConfig",
    # Service
    "LoggingService",
    "BoundLogger",
    # Backends
    "Backend",
    "LogRecord",
    "ExceptionInfo",
    "StdlibBackend",
    "ConsoleBackend",
    "NullBackend",
    "InMemoryBackend",
    "FileBackend",
    "RotatingFileBackend",
    "FanOutBackend",
    "QueueBackend",
    # Processors
    "Processor",
    "ContextvarsProcessor",
    "RedactSecrets",
    "Sampler",
    "RateLimit",
    "TimestampProcessor",
    # Context helpers
    "bind_context",
    "clear_context",
    "get_context",
    "reset_context",
    "scope",
    # Levels
    "LogLevel",
]
