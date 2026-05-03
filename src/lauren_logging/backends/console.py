"""Coloured, human-readable console backend.

The default :class:`StdlibBackend` text format is functional but flat
— a wall of grey-on-black lines. ``ConsoleBackend`` is the
developer-friendly alternative: ANSI-coloured by level, aligned
columns for level / logger / message, and a compact ``key=value``
rendering of extras at the end of each line.

Auto-detects whether the target stream is a TTY and disables colour
otherwise (so piping to a file or running under a non-interactive
CI doesn't pollute the output with escape codes). Pass
``colour=True``/``False`` explicitly to override.
"""

from __future__ import annotations

import sys
import threading
from typing import Any, TextIO

from . import Backend, LogRecord
from ..levels import LogLevel


# 24-bit ANSI escapes. We use the 8-colour basic palette so the
# output is readable on any reasonable terminal — including the
# black-on-white CI environments that don't support fancy palettes.
_RESET = "\033[0m"
_DIM = "\033[2m"
_BOLD = "\033[1m"
_LEVEL_COLOUR = {
    LogLevel.DEBUG: "\033[36m",      # cyan
    LogLevel.VERBOSE: "\033[36m",    # cyan
    LogLevel.INFO: "\033[32m",       # green
    LogLevel.WARN: "\033[33m",       # yellow
    LogLevel.ERROR: "\033[31m",      # red
    LogLevel.CRITICAL: "\033[1;31m", # bold red
}


class ConsoleBackend:
    """Pretty-print log records to a stream.

    Args:
        stream: Where to write. Default ``sys.stderr``.
        colour: Force-enable / disable ANSI colour. ``None`` (default)
            auto-detects via ``stream.isatty()``.
        show_logger_name: When ``True`` (default), include the logger
            name in each line. Set ``False`` for compact single-app
            output.
        show_timestamp: When ``True`` (default), prefix each line
            with the record's timestamp (``HH:MM:SS.mmm``). Set
            ``False`` if your log shipper adds its own.
    """

    __slots__ = (
        "_stream",
        "_colour",
        "_show_logger",
        "_show_timestamp",
        "_lock",
    )

    def __init__(
        self,
        *,
        stream: TextIO | None = None,
        colour: bool | None = None,
        show_logger_name: bool = True,
        show_timestamp: bool = True,
    ) -> None:
        self._stream = stream or sys.stderr
        if colour is None:
            colour = bool(getattr(self._stream, "isatty", lambda: False)())
        self._colour = bool(colour)
        self._show_logger = bool(show_logger_name)
        self._show_timestamp = bool(show_timestamp)
        # Serialise writes so multi-thread emits don't interleave.
        self._lock = threading.Lock()

    def emit(self, record: LogRecord) -> None:
        line = self._format(record)
        with self._lock:
            self._stream.write(line)
            self._stream.write("\n")
            self._stream.flush()

    # ------------------------------------------------------------------

    def _format(self, record: LogRecord) -> str:
        c = self._colour
        parts: list[str] = []

        if self._show_timestamp:
            ts = record.timestamp.strftime("%H:%M:%S")
            ms = f"{record.timestamp.microsecond // 1000:03d}"
            ts_str = f"{ts}.{ms}"
            parts.append(f"{_DIM}{ts_str}{_RESET}" if c else ts_str)

        level_name = record.level.name.ljust(8)
        if c:
            colour = _LEVEL_COLOUR.get(record.level, "")
            parts.append(f"{colour}{level_name}{_RESET}")
        else:
            parts.append(level_name)

        if self._show_logger:
            logger = record.logger_name
            parts.append(f"{_BOLD}{logger}{_RESET}" if c else logger)

        parts.append(record.message)

        if record.extra:
            extras = " ".join(
                _format_kv(k, v, colour=c) for k, v in record.extra.items()
            )
            parts.append(extras)

        line = " ".join(parts)

        if record.exception is not None:
            tb = record.exception.traceback
            if c:
                tb = f"{_LEVEL_COLOUR[LogLevel.ERROR]}{tb}{_RESET}"
            line = f"{line}\n{tb}"
        elif record.exc_info is not None:  # pragma: no cover - legacy path
            from ..backends import ExceptionInfo

            tb = ExceptionInfo.from_exception(record.exc_info).traceback
            if c:
                tb = f"{_LEVEL_COLOUR[LogLevel.ERROR]}{tb}{_RESET}"
            line = f"{line}\n{tb}"

        return line


def _format_kv(k: str, v: Any, *, colour: bool) -> str:
    # Quote string values that contain spaces so the field boundary
    # is visually clear without forcing JSON syntax for everything.
    if isinstance(v, str) and " " in v:
        rendered = f"{k}={v!r}"
    else:
        rendered = f"{k}={v}"
    return f"{_DIM}{rendered}{_RESET}" if colour else rendered


__all__ = ["ConsoleBackend"]
