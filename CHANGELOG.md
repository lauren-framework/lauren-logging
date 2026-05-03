# Changelog

All notable changes to **lauren-logging** are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

## [0.2.0] — 2026-04-28

### Added
- `LoggingConfig.for_development()` preset classmethod — `ConsoleBackend` at DEBUG with colour auto-detection.
- `LoggingConfig.for_production()` preset classmethod — caller-supplied backend, INFO level, `propagate_uncaught=True`.
- `LoggingConfig.for_testing()` preset classmethod — returns `(config, InMemoryBackend)` at DEBUG, `propagate_uncaught=False`.
- `QueueBackend` — non-blocking async queue backend for high-throughput scenarios.
- `NullBackend` — silent discard backend for testing and benchmarks.
- `InMemoryBackend` — in-memory log capture backend for assertions in tests.
- `FanOutBackend` — fan-out to multiple backends simultaneously.
- `RotatingFileBackend` — file backend with rotation by size or time.
- `OpenTelemetryProcessor` — emits log records as OTEL log events.
- `RateLimit` processor — per-key rate-limited log emission.
- `Sampler` processor — probabilistic log sampling.
- `TimestampProcessor` — ISO-8601 timestamp injection.
- `scope` context manager in `context.py` for scoped `contextvars` bindings.
- `LoggingModule.for_root()` and `LoggingModule.for_root_async()` factory classmethods.
- `noxfile.py` — automated sessions for lint, tests, typecheck, benchmark, build, release, docs.
- `CHANGELOG.md`, `LICENSE`, `mkdocs.yml`, GitHub Actions CI/CD workflows.

### Changed
- `LoggingModule.configure()` renamed to `LoggingModule.for_root()` (alias kept for compatibility).

## [0.1.0] — 2026-01-15

### Added
- Initial release: `LoggingService`, `LoggingConfig`, `LoggingModule`.
- `ConsoleBackend`, `StdlibBackend`, `StructlogBackend`, `FileBackend`.
- `ContextvarsProcessor`, `RedactSecrets`.
- `bind_context`, `clear_context`, `get_context` in `context.py`.
- `request_logging()` middleware factory.
- `LogLevel` enum with `parse()` classmethod.

[Unreleased]: https://github.com/your-org/lauren-logging/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/your-org/lauren-logging/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/your-org/lauren-logging/releases/tag/v0.1.0
