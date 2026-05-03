"""File-based backends.

``FileBackend`` writes each record as a JSON line to a configured
file path. ``RotatingFileBackend`` adds size-based rotation with a
configurable number of retained generations — the bare-minimum tier
of "I want logs on disk" most operators reach for before plugging in
a proper aggregator.

Both backends serialise writes through an internal lock so concurrent
emits from multiple threads don't interleave bytes inside a single
line. The lock is per-instance; two backends pointed at the same
path *will* race, so don't do that.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

from . import Backend, LogRecord
from ..levels import LogLevel


def _record_to_dict(record: LogRecord) -> dict[str, Any]:
    """Serialize a record to a JSON-friendly dict."""
    payload: dict[str, Any] = {
        "ts": record.timestamp.isoformat(),
        "level": record.level.name.lower(),
        "logger": record.logger_name,
        "message": record.message,
    }
    for k, v in record.extra.items():
        # Avoid clobbering the payload's reserved keys.
        if k in payload:
            payload[f"extra_{k}"] = v
        else:
            payload[k] = v
    if record.trace_id is not None:
        payload.setdefault("trace_id", record.trace_id)
    if record.span_id is not None:
        payload.setdefault("span_id", record.span_id)
    if record.exception is not None:
        payload["exception"] = record.exception.to_dict()
    return payload


class FileBackend:
    """Append one JSON record per line to a file.

    Args:
        path: Filesystem path. Parent directories are created if
            missing. The file is opened in append mode.
        encoding: Text encoding. Defaults to UTF-8.
        ensure_ascii: When ``True`` (default ``False``), non-ASCII
            characters in the JSON output are escaped — disable for
            human-readable Japanese / emoji output.
    """

    __slots__ = ("_path", "_encoding", "_ensure_ascii", "_lock", "_fp")

    def __init__(
        self,
        path: str | os.PathLike[str],
        *,
        encoding: str = "utf-8",
        ensure_ascii: bool = False,
    ) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        self._path = p
        self._encoding = encoding
        self._ensure_ascii = bool(ensure_ascii)
        self._lock = threading.Lock()
        # Open eagerly so a misconfigured path fails loudly at boot
        # rather than on the first emit.
        self._fp = open(p, "a", encoding=encoding)

    def emit(self, record: LogRecord) -> None:
        line = json.dumps(
            _record_to_dict(record),
            default=str,
            ensure_ascii=self._ensure_ascii,
            separators=(",", ":"),
        )
        with self._lock:
            self._fp.write(line)
            self._fp.write("\n")
            self._fp.flush()

    def close(self) -> None:
        """Flush and close the file handle. Idempotent."""
        with self._lock:
            if not self._fp.closed:
                self._fp.flush()
                self._fp.close()

    @property
    def path(self) -> Path:
        return self._path


class RotatingFileBackend:
    """Append one JSON record per line, rotating on size threshold.

    On each emit, if writing the new record would push the file past
    ``max_bytes``, the file is rolled: ``log`` becomes ``log.1``,
    ``log.1`` becomes ``log.2``, …, the oldest beyond ``backups`` is
    deleted, and a fresh file is opened.

    Args:
        path: Active log file path.
        max_bytes: Size threshold for rotation. Default 10 MiB.
        backups: Number of historic files to retain. Default 5.
        encoding: Text encoding. Defaults to UTF-8.
    """

    __slots__ = (
        "_path",
        "_max_bytes",
        "_backups",
        "_encoding",
        "_lock",
        "_fp",
        "_size",
    )

    def __init__(
        self,
        path: str | os.PathLike[str],
        *,
        max_bytes: int = 10 * 1024 * 1024,
        backups: int = 5,
        encoding: str = "utf-8",
    ) -> None:
        if max_bytes < 1:
            raise ValueError("RotatingFileBackend.max_bytes must be >= 1")
        if backups < 0:
            raise ValueError("RotatingFileBackend.backups must be >= 0")
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        self._path = p
        self._max_bytes = int(max_bytes)
        self._backups = int(backups)
        self._encoding = encoding
        self._lock = threading.Lock()
        self._fp = open(p, "a", encoding=encoding)
        # Track size in memory so we don't ``os.stat`` on every emit.
        # Initialise from the file size at open so an existing partial
        # file rotates at the right moment.
        try:
            self._size = p.stat().st_size
        except FileNotFoundError:  # pragma: no cover
            self._size = 0

    def emit(self, record: LogRecord) -> None:
        line = json.dumps(
            _record_to_dict(record),
            default=str,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        encoded = (line + "\n").encode(self._encoding)
        with self._lock:
            if self._size + len(encoded) > self._max_bytes and self._size > 0:
                self._rotate_locked()
            self._fp.write(line)
            self._fp.write("\n")
            self._fp.flush()
            self._size += len(encoded)

    def close(self) -> None:
        """Flush and close. Idempotent."""
        with self._lock:
            if not self._fp.closed:
                self._fp.flush()
                self._fp.close()

    # ------------------------------------------------------------------

    def _rotate_locked(self) -> None:
        # Called under ``self._lock``.
        self._fp.close()
        # Roll generations: log.4 -> log.5, log.3 -> log.4, …
        for i in range(self._backups, 0, -1):
            src = self._path.with_name(self._path.name + f".{i}")
            dst = self._path.with_name(self._path.name + f".{i + 1}")
            if i == self._backups and src.exists():
                src.unlink()
                continue
            if src.exists():
                src.rename(dst)
        # Then log -> log.1
        if self._backups >= 1:
            target = self._path.with_name(self._path.name + ".1")
            if target.exists():
                target.unlink()
            self._path.rename(target)
        else:
            # No backups requested: just truncate.
            self._path.unlink()
        # Re-open the active path.
        self._fp = open(self._path, "a", encoding=self._encoding)
        self._size = 0


__all__ = ["FileBackend", "RotatingFileBackend"]
