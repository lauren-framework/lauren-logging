"""Log-record processor pipeline.

A :class:`Processor` is a callable taking a :class:`LogRecord` and
returning either:

* the same record (no-op),
* a new record with modifications (via ``record.evolve(...)``), or
* ``None`` to drop the record entirely.

Processors run in the order they are listed on the
:class:`LoggingConfig`, between the service-level filter and the
backend. They can be used to:

* attach contextvars-bound state to every record (see :mod:`.context`);
* redact secrets from ``extra`` (:mod:`.redact`);
* sample / rate-limit noisy records (:mod:`.sample`);
* attach OpenTelemetry trace and span ids (:mod:`.otel`);
* enrich with timing information, hostnames, …

This shape mirrors structlog's processor chain — the difference is
that we make it the single way to extend behaviour rather than baking
features into the service. New transformations live in their own
small files and ship as regular Python functions or classes.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from ..backends import LogRecord


@runtime_checkable
class Processor(Protocol):
    """Callable transformation between service and backend.

    Returning ``None`` drops the record (the backend never sees it).
    Returning a new :class:`LogRecord` (typically via
    :meth:`LogRecord.evolve`) replaces it for downstream processors
    and the backend.
    """

    def __call__(self, record: LogRecord, /) -> LogRecord | None: ...


# Re-export the built-in processors so users can write
# ``from lauren_logging.processors import RedactSecrets`` instead of
# remembering submodule paths.
from .context import ContextvarsProcessor  # noqa: E402
from .redact import RedactSecrets  # noqa: E402
from .sample import RateLimit, Sampler  # noqa: E402
from .timestamp import TimestampProcessor  # noqa: E402

# OpenTelemetry has an optional import — only re-export the processor
# class if the dependency is installed. We don't want
# ``from lauren_logging.processors import *`` (or even importing the
# submodule for unrelated reasons) to drag opentelemetry into a stdlib-
# only deployment.
OpenTelemetryProcessor: type[Processor] | None
try:
    from .otel import OpenTelemetryProcessor  # type: ignore[assignment]
except ImportError:  # pragma: no cover - exercised in the otel test path
    OpenTelemetryProcessor = None


__all__ = [
    "ContextvarsProcessor",
    "OpenTelemetryProcessor",
    "Processor",
    "RateLimit",
    "RedactSecrets",
    "Sampler",
    "TimestampProcessor",
]
