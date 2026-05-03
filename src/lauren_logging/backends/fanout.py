"""Compose multiple backends into one logical sink.

In production it's common to want every record going to several
places at once: stdout (for `kubectl logs`), a rotating file (for
keep-alive between pod restarts), and a remote aggregator (Datadog,
Loki, …). The :class:`FanOutBackend` makes that a one-line
configuration:

.. code-block:: python

    backend = FanOutBackend([
        ConsoleBackend(),
        RotatingFileBackend("/var/log/app.log"),
        DatadogBackend(api_key=...),
    ])

A failure in any single child backend is *not* allowed to silence
the others — exceptions are caught, the operator is warned via
stderr (once per failing backend instance), and the surviving
backends still get the record.
"""

from __future__ import annotations

import sys
from typing import Iterable

from . import Backend, LogRecord


class FanOutBackend:
    """Emit each record to every wrapped backend.

    Args:
        backends: Iterable of :class:`Backend` instances. At least
            one is required — calling ``FanOutBackend([])`` raises
            :class:`ValueError` because a sink with no children is
            usually a configuration mistake (the user almost
            certainly meant :class:`NullBackend`).
        fail_silently: When ``True`` (default), exceptions from a
            child backend are caught and reported to ``stderr`` so
            the rest of the fan-out continues. ``False`` re-raises
            the first failure — useful in tests that want to assert
            on the underlying error.
    """

    __slots__ = ("_backends", "_fail_silently", "_warned")

    def __init__(
        self,
        backends: Iterable[Backend],
        *,
        fail_silently: bool = True,
    ) -> None:
        materialised = tuple(backends)
        if not materialised:
            raise ValueError(
                "FanOutBackend requires at least one child backend; "
                "use NullBackend() if you really want to discard records."
            )
        self._backends = materialised
        self._fail_silently = bool(fail_silently)
        # Track which child instances we've already warned about so we
        # don't print one stderr line per record per failing backend.
        self._warned: set[int] = set()

    def emit(self, record: LogRecord) -> None:
        for backend in self._backends:
            try:
                backend.emit(record)
            except Exception as exc:
                if not self._fail_silently:
                    raise
                key = id(backend)
                if key not in self._warned:
                    self._warned.add(key)
                    print(
                        f"[lauren-logging] FanOutBackend child "
                        f"{type(backend).__name__} failed: "
                        f"{type(exc).__name__}: {exc}. "
                        f"Subsequent failures from this child are silent.",
                        file=sys.stderr,
                    )

    @property
    def backends(self) -> tuple[Backend, ...]:
        """Read-only view of the wrapped backends (test introspection)."""
        return self._backends


__all__ = ["FanOutBackend"]
