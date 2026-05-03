"""Configuration object for the logging module.

The :class:`LoggingConfig` is a frozen dataclass that captures every
knob the :class:`LoggingService` exposes. It is a *value*, not a
service — instances are constructed by the application and handed
to :class:`LoggingModule.for_root` (or :class:`LoggingModule.for_root_async`),
which registers them with lauren's DI container as a singleton provider.

Keeping the config separate from the service has two benefits:

* the config can be built before the application boots (e.g. in
  ``__main__``) and held immutable thereafter, which is what we want
  for a logging surface that should never change shape mid-flight;
* tests can swap the backend without touching the service interface
  — just hand a different config to ``LoggingModule.for_root``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Sequence

from .backends import Backend
from .levels import LogLevel
from .processors import Processor


@dataclass(frozen=True, slots=True)
class LoggingConfig:
    """Immutable logging configuration.

    Attributes:
        backend: The :class:`Backend` implementation that actually writes
            log records. Required — there is no implicit default,
            because choosing the right backend is an explicit decision
            (stdlib for simple apps, structlog for production, etc.).
        level: Minimum severity that will be emitted. Records below
            this threshold are dropped before they reach the backend.
            Accepts a :class:`LogLevel`, a string (``"INFO"``,
            ``"DEBUG"``, …) or an integer.
        global_tags: Key/value pairs merged into every log record's
            ``extra`` dictionary. Typical use: ``{"service": "api",
            "env": "production", "version": "1.4.2"}`` so a single
            log aggregator can split records across deployments.
        processors: Sequence of :class:`Processor` callables applied
            in order between the service and the backend. Each
            processor may transform the record (returning a new one
            via ``record.evolve(...)``) or drop it (returning
            ``None``). Built-in processors live in
            :mod:`lauren_logging.processors` —
            :class:`ContextvarsProcessor`, :class:`RedactSecrets`,
            :class:`Sampler`, :class:`RateLimit`,
            :class:`OpenTelemetryProcessor`,
            :class:`TimestampProcessor`. Order matters:
            redaction usually comes first (so downstream processors
            never see the unredacted value), sampling near the end
            (so the sampled-out records still went through cheap
            transformations).
        propagate_uncaught: If ``True`` (default), an exception raised
            inside the backend's ``emit`` is logged to ``stderr`` but
            never re-raised. Logging failures must not crash request
            handling. Tests that want the original exception can pass
            ``False``.
        name: Logical logger name. Surfaces in the backend output
            (``"%(name)s"`` for stdlib, ``logger`` field for structlog).
            Defaults to ``"lauren"``.
    """

    backend: Backend
    level: LogLevel = LogLevel.INFO
    global_tags: dict[str, Any] = field(default_factory=dict)
    processors: Sequence[Processor] = field(default_factory=tuple)
    propagate_uncaught: bool = True
    name: str = "lauren"

    def __post_init__(self) -> None:
        # Normalise ``level`` so callers may pass strings or ints
        # without manual conversion. Frozen dataclasses forbid plain
        # attribute assignment, but ``object.__setattr__`` is the
        # documented escape hatch for ``__post_init__`` work.
        if not isinstance(self.level, LogLevel):
            object.__setattr__(self, "level", LogLevel.parse(self.level))
        if self.backend is None:  # type: ignore[unreachable]
            raise ValueError(
                "LoggingConfig.backend is required — pick StdlibBackend(), "
                "StructlogBackend(), or one of the other backends shipped "
                "with lauren-logging."
            )
        # ``global_tags`` is a mutable dict but we want it to behave like
        # an immutable view at runtime. Copy it once so callers can't
        # mutate the dict they handed in and unexpectedly change every
        # subsequent log record.
        object.__setattr__(self, "global_tags", dict(self.global_tags))
        # Freeze the processor sequence into a tuple for the same
        # reason — and so the service can iterate it without worrying
        # about the user appending mid-flight.
        object.__setattr__(self, "processors", tuple(self.processors))
        # Validate every processor satisfies the protocol now, not on
        # the first record. Catching the misconfiguration at boot time
        # is much friendlier than the first request blowing up.
        for i, p in enumerate(self.processors):
            if not callable(p):
                raise TypeError(
                    f"LoggingConfig.processors[{i}] is not callable: "
                    f"{type(p).__name__}. Every processor must be a callable "
                    f"(record) -> record | None."
                )


__all__ = ["LoggingConfig"]
