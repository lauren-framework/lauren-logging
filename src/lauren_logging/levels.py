"""Severity levels for the logging module.

Mirrors the levels the Python ``logging`` module uses so values can
flow into the stdlib backend without translation, and adds
``VERBOSE`` (a Nest-style finer-than-DEBUG step) plus ``SILENT`` (a
sentinel that disables all output \u2014 useful for tests).

We deliberately do **not** re-export :class:`lauren.logging.LogLevel`
even though it is structurally identical: keeping this enum in our
package means consumers of ``lauren-logging`` do not pay the lauren
internal import cost just to choose a level, and we are free to
extend it independently if the framework's enum diverges later.
"""

from __future__ import annotations

import enum


class LogLevel(int, enum.Enum):
    """Severity. Values aligned with stdlib ``logging`` numerics."""

    DEBUG = 10
    VERBOSE = 15
    INFO = 20
    WARN = 30
    ERROR = 40
    CRITICAL = 50
    SILENT = 100

    @classmethod
    def parse(cls, value: "str | int | LogLevel") -> "LogLevel":
        """Accept a level expressed as enum, int, or case-insensitive string.

        Unknown values fall back to :attr:`INFO` rather than raising.
        Raising at config time would be technically correct but in
        practice this method is reached from environment-variable
        plumbing where a typo turning the entire app silent would be
        far worse than logging at a slightly different threshold than
        the operator expected.
        """
        if isinstance(value, cls):
            return value
        if isinstance(value, int):
            try:
                return cls(value)
            except ValueError:
                return cls.INFO
        if isinstance(value, str):
            v = value.strip().upper()
            aliases = {"WARNING": "WARN", "ERR": "ERROR", "FATAL": "CRITICAL"}
            v = aliases.get(v, v)
            if v in cls.__members__:
                return cls[v]
        return cls.INFO


__all__ = ["LogLevel"]
