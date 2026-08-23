"""StructlogBackend tests (optional dependency: structlog).

This module skips as a whole when ``structlog`` is not installed, mirroring
lauren-guards' pattern of isolating optional-dependency tests in their own
file.  Keeping them separate from ``test_backends.py`` means the mandatory
backend tests (stdlib, null, in-memory, fanout, queue, ...) always run even
in minimal environments without the ``[structlog]`` extra.
"""

from __future__ import annotations

import pytest

structlog = pytest.importorskip("structlog")

from lauren_logging import LogLevel  # noqa: E402
from lauren_logging.backends import LogRecord  # noqa: E402


def _record(
    message: str = "hi", *, level: LogLevel = LogLevel.INFO, **extra
) -> LogRecord:
    return LogRecord(
        level=level,
        message=message,
        logger_name="test",
        extra=dict(extra),
    )


class TestStructlogBackend:
    def test_emit_via_capturing_logger(self):
        from lauren_logging.backends.structlog_backend import StructlogBackend

        captured: list[dict] = []

        def capture_processor(_, __, event_dict):
            captured.append(dict(event_dict))
            return ""  # final renderer must return a string

        # Configure structlog with our capturing renderer and disable
        # the backend's own configure() pass so it doesn't overwrite us.
        structlog.configure(
            processors=[
                structlog.processors.add_log_level,
                capture_processor,
            ]
        )
        b = StructlogBackend(configure=False)
        b.emit(_record("hello", user="alice"))
        assert len(captured) == 1
        assert captured[0]["event"] == "hello"
        assert captured[0]["user"] == "alice"
        # Reset structlog so other tests aren't affected.
        structlog.reset_defaults()

    def test_warning_method_used_for_warn_level(self):
        from lauren_logging.backends.structlog_backend import StructlogBackend

        captured: list[dict] = []

        def capture_processor(_, __, event_dict):
            captured.append(dict(event_dict))
            return ""

        structlog.configure(
            processors=[
                structlog.processors.add_log_level,
                capture_processor,
            ]
        )
        b = StructlogBackend(configure=False)
        b.emit(_record("warn-event", level=LogLevel.WARN))
        assert captured[0]["level"] == "warning"
        structlog.reset_defaults()

    def test_critical_level_maps_to_critical(self):
        from lauren_logging.backends.structlog_backend import StructlogBackend

        captured: list[dict] = []

        def capture_processor(_, __, event_dict):
            captured.append(dict(event_dict))
            return ""

        structlog.configure(
            processors=[
                structlog.processors.add_log_level,
                capture_processor,
            ]
        )
        b = StructlogBackend(configure=False)
        b.emit(_record("boom", level=LogLevel.CRITICAL))
        assert captured[0]["level"] == "critical"
        structlog.reset_defaults()

    def test_default_configure_installs_pipeline(self):
        """With configure=True the backend installs its own processor chain."""
        from lauren_logging.backends.structlog_backend import StructlogBackend

        b = StructlogBackend(configure=True)
        assert b._configured is False
        b.emit(_record("hello"))
        assert b._configured is True
        # A second emit must not reconfigure.
        b.emit(_record("again"))
        structlog.reset_defaults()

    def test_default_configure_with_custom_wrapper_class(self):
        """configure=True honours an explicit wrapper_class."""
        from lauren_logging.backends.structlog_backend import StructlogBackend

        b = StructlogBackend(configure=True, wrapper_class=structlog.BoundLogger)
        assert b._configured is False
        b.emit(_record("wrapped"))
        assert b._configured is True
        structlog.reset_defaults()

    def test_unknown_level_falls_back_to_info(self):
        """Levels outside the enum map to structlog's 'info' method."""
        from lauren_logging.backends.structlog_backend import StructlogBackend

        captured: list[dict] = []

        def capture_processor(_, __, event_dict):
            captured.append(dict(event_dict))
            return ""

        structlog.configure(processors=[capture_processor])

        class _WeirdLevel:
            name = "weird"

        b = StructlogBackend(configure=False)
        b.emit(_record("fallback", level=_WeirdLevel()))  # type: ignore[arg-type]
        assert captured[0]["event"] == "fallback"
        structlog.reset_defaults()

    def test_exc_info_is_forwarded(self):
        """A record with exc_info passes it through to structlog."""
        from lauren_logging.backends.structlog_backend import StructlogBackend

        captured: list[dict] = []

        def capture_processor(_, __, event_dict):
            captured.append(dict(event_dict))
            return ""

        structlog.configure(processors=[capture_processor])
        try:
            raise ValueError("boom")
        except ValueError as exc:
            rec = LogRecord(
                level=LogLevel.ERROR,
                message="oops",
                logger_name="test",
                extra={},
                exc_info=exc,
            )
            b = StructlogBackend(configure=False)
            b.emit(rec)
        assert captured[0]["event"] == "oops"
        assert captured[0]["exc_info"] is not None
        structlog.reset_defaults()

    def test_raises_import_error_when_structlog_missing(self, monkeypatch):
        """Backend raises a friendly ImportError if structlog is unavailable."""
        from lauren_logging.backends.structlog_backend import StructlogBackend

        import builtins

        real_import = builtins.__import__

        def fake_import(name, *args, **kwargs):
            if name == "structlog":
                raise ImportError("No module named 'structlog'")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", fake_import)
        with pytest.raises(ImportError, match="lauren-logging\\[structlog\\]"):
            StructlogBackend()
