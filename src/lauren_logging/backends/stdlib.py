"""Backend that writes through Python's :mod:`logging` module.

This is the default choice: zero extra dependencies, integrates with
every existing log handler the operator might have configured at the
application level (rotating files, syslog, journald, \u2026), and the
``logging`` module is thread-safe by design.

The backend does the *minimum* configuration possible. It assumes the
operator already set up their handlers (as is standard practice) and
only attaches one if the named logger has none, so the library does
not silently swallow records when used in a script.
"""

from __future__ import annotations

import logging
import sys
from typing import Any, TextIO

from . import LogRecord
from ..levels import LogLevel


# Map our enum onto stdlib's. Both share the numeric encoding so we
# can in principle hand the int directly, but going through the dict
# keeps the boundary explicit and survives any future drift.
_STDLIB_LEVEL_MAP = {
    LogLevel.DEBUG: logging.DEBUG,
    LogLevel.VERBOSE: logging.DEBUG,  # stdlib has no VERBOSE; demote.
    LogLevel.INFO: logging.INFO,
    LogLevel.WARN: logging.WARNING,
    LogLevel.ERROR: logging.ERROR,
    LogLevel.CRITICAL: logging.CRITICAL,
}


class StdlibBackend:
    """Push records into a stdlib :class:`logging.Logger`.

    Args:
        format: ``"text"`` (default) emits a one-line human-readable
            record; ``"json"`` emits a single JSON object per line.
            Both formats include the ``extra`` payload so structured
            tags survive into the logs.
        stream: File-like to write to. Defaults to ``sys.stderr`` to
            match stdlib's default and stay out of the way of
            application stdout.
        attach_default_handler: If ``True`` (default), and the named
            stdlib logger has no handlers, attach a single
            :class:`StreamHandler` to ``stream`` with the chosen
            formatter. Set to ``False`` when the operator owns all
            handler configuration.
    """

    def __init__(
        self,
        *,
        format: str = "text",
        stream: TextIO | None = None,
        attach_default_handler: bool = True,
    ) -> None:
        if format not in ("text", "json"):
            raise ValueError(
                f"StdlibBackend.format must be 'text' or 'json', got {format!r}"
            )
        self._format = format
        self._stream = stream or sys.stderr
        # Remember whether the caller pinned a specific destination. When
        # they did, an explicit ``stream=`` is a direct instruction to
        # write there, so we always attach our handler — even if the named
        # logger already has handlers (e.g. pytest's capture handlers).
        # When the stream is left at the default (stderr), we defer to any
        # operator-installed handlers on the logger instead.
        self._explicit_stream = stream is not None
        self._attach_default_handler = attach_default_handler
        # Cache loggers per name so we don't re-walk the stdlib hierarchy
        # for every emit \u2014 the cost is small but unnecessary.
        self._loggers: dict[str, logging.Logger] = {}

    # ------------------------------------------------------------------

    def _get_logger(self, name: str) -> logging.Logger:
        cached = self._loggers.get(name)
        if cached is not None:
            return cached
        logger = logging.getLogger(name)
        # Attach our handler when (a) the named logger has none of its
        # own AND (b) we were told to attach defaults. We deliberately
        # do NOT inspect the root logger here: the caller asked us to
        # write to ``self._stream``, and silently swallowing that
        # because pytest installed a root handler would be a worse
        # surprise than the rare double-print. Operators that own
        # logging configuration should pass
        # ``attach_default_handler=False`` and configure the named
        # logger themselves — the documented escape hatch.
        if self._attach_default_handler and (
            self._explicit_stream or not logger.handlers
        ):
            handler = logging.StreamHandler(self._stream)
            handler.setFormatter(self._build_formatter())
            logger.addHandler(handler)
            # Stop the record from propagating to the root logger,
            # which is where pytest's caplog and other test fixtures
            # often install handlers that would print our line a
            # second time.
            logger.propagate = False
            logger.setLevel(logging.DEBUG)
        self._loggers[name] = logger
        return logger

    def _build_formatter(self) -> logging.Formatter:
        if self._format == "json":
            return _JsonFormatter()
        return logging.Formatter(
            "%(asctime)s [%(name)s] %(levelname)s: %(message)s%(_extras)s"
        )

    # ------------------------------------------------------------------

    def emit(self, record: LogRecord) -> None:
        std_level = _STDLIB_LEVEL_MAP.get(record.level, logging.INFO)
        logger = self._get_logger(record.logger_name)
        # ``extra`` keys risk colliding with stdlib's reserved record
        # attributes (``message``, ``asctime``, \u2026). Stash everything
        # under ``_extras`` so the formatter can render it without
        # blowing up on the reserved-name check.
        logger.log(
            std_level,
            record.message,
            extra={
                "_extras": _format_extras_text(record.extra)
                if self._format == "text"
                else "",
                "_payload": dict(record.extra),
                "_lauren_ts": record.timestamp,
            },
            exc_info=record.exc_info,
        )


def _format_extras_text(extras: dict[str, Any]) -> str:
    """Render extras as ``  key=value key2=value2`` for the text formatter.

    Returns an empty string when ``extras`` is empty so the trailing
    space does not show up in zero-payload log lines.
    """
    if not extras:
        return ""
    parts: list[str] = []
    for k, v in extras.items():
        parts.append(f"{k}={v!r}" if isinstance(v, str) and " " in v else f"{k}={v}")
    return "  " + " ".join(parts)


class _JsonFormatter(logging.Formatter):
    """Compact one-JSON-object-per-line formatter for the stdlib backend."""

    def format(self, record: logging.LogRecord) -> str:  # noqa: D401
        import json

        payload: dict[str, Any] = {}
        ts = getattr(record, "_lauren_ts", None)
        payload["ts"] = ts.isoformat() if ts is not None else self.formatTime(record)
        payload["level"] = record.levelname.lower()
        payload["logger"] = record.name
        payload["message"] = record.getMessage()
        extras = getattr(record, "_payload", None) or {}
        for k, v in extras.items():
            # Avoid clobbering reserved keys.
            if k in payload:
                payload[f"extra_{k}"] = v
            else:
                payload[k] = v
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, separators=(",", ":"))


__all__ = ["StdlibBackend"]
