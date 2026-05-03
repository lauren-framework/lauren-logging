"""Silent and in-memory backends for tests and low-volume scenarios.

:class:`NullBackend` is a true no-op \u2014 useful when the logging
service is mandatory in the DI graph but the application wants the
output completely suppressed (CLI sub-commands that pipe their own
data, for example).

:class:`InMemoryBackend` keeps every emitted record in a list so unit
tests can assert on log output without redirecting stdout/stderr.
"""

from __future__ import annotations

from typing import Iterable

from . import Backend, LogRecord
from ..levels import LogLevel


class NullBackend:
    """Discards every record. ``emit`` returns immediately."""

    def emit(self, record: LogRecord) -> None:
        return None


class InMemoryBackend:
    """Captures records in memory. Use in tests.

    Records are appended in emission order. Helpers are provided for
    the most common assertions (count by level, last message, find by
    substring) so tests don't reinvent them in every fixture.
    """

    def __init__(self) -> None:
        self.records: list[LogRecord] = []

    def emit(self, record: LogRecord) -> None:
        self.records.append(record)

    # ------------------------------------------------------------------
    # Convenience helpers used by tests.
    # ------------------------------------------------------------------

    def messages(self, *, level: LogLevel | None = None) -> list[str]:
        return [
            r.message
            for r in self.records
            if level is None or r.level == level
        ]

    def find(self, substring: str) -> list[LogRecord]:
        return [r for r in self.records if substring in r.message]

    def levels(self) -> list[LogLevel]:
        return [r.level for r in self.records]

    def clear(self) -> None:
        self.records.clear()

    def __iter__(self) -> Iterable[LogRecord]:
        return iter(self.records)

    def __len__(self) -> int:
        return len(self.records)


__all__ = ["NullBackend", "InMemoryBackend"]
