# Changelog

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project follows [Semantic Versioning](https://semver.org/).

No version has been released from this repository yet: there are no tags. The
`lauren-logging` project on PyPI belongs to an unrelated party and is not described here.

## [Unreleased]

### Added

- Bindings follow the whole request with lauren 1.14 or later. A value bound with
  `bind_context()`, and the request id, are on the lines logged by streamed bodies and by
  background tasks. They used to be cleared when the handler returned.
- `ContextvarsProcessor` adds the framework's `request_id`, the `route` template and the
  `trace_id` of an inbound `traceparent` (lauren 1.14 or later).
  `ContextvarsProcessor(request_context=False)` turns this off.
- `request_logging()` uses the framework's request id, and adds `route` to the summary.
- `LoggingConfig.for_development()`, `for_production()` and `for_testing()`. They were
  documented but did not exist.
- `LoggingService.flush()` and `close()`. The service flushes its backend when the
  application shuts down.
- `flush()` and `close()` on `FanOutBackend` and `StdlibBackend`; wrapping backends pass
  both on.
- `RedactSecrets(scrub_values=...)`, and a `fail_closed` attribute for processors.
- Trace and span ids in the output of `StdlibBackend(format="json")` and
  `StructlogBackend`, and the logger name in the latter.

### Changed

- The summary line of a streamed response is written when the stream ends, and
  `duration_ms` covers the stream. It carries `streamed` and `completed`.
- A request cancelled before it produced a response is logged, with status 499.
- `QueueBackend.close()` closes the backend it wraps, and records it could not write count
  as `dropped`.
- An exception inside a processor or backend is reported on stderr once per kind, not once
  per record.
- `StructlogBackend` leaves an existing `structlog.configure()` alone unless it is given
  `processors` or `wrapper_class`.
- `StdlibBackend` respects a handler installed on a parent of the named logger, and a level
  already set on it.
- `LoggingConfig(level=...)` is typed to accept strings and integers, as it always did.
- The examples put `RedactSecrets` after `ContextvarsProcessor`. In the old order bound
  values were never redacted.

### Fixed

- `NaN`, circular references, unusual dictionary keys, lone surrogates and objects whose
  `str()` fails no longer lose the record or produce invalid JSON.
- A non-string message, an exception whose `str()` fails, an `extra_extractor` returning
  `message` or `exc`, and a closed or missing stderr no longer break the request.
- `QueueBackend`: records still queued at interpreter exit are written; a forked worker
  logs instead of filling a queue nobody reads; a dict changed after the log call is
  written as it was; `flush()` with a timeout no longer leaks a thread.
- `RotatingFileBackend` keeps logging when a rotation fails, and counts bytes correctly on
  Windows.
- Several `StdlibBackend`s on one logger no longer duplicate each other's lines, and
  records that other code logs to that logger no longer cause a formatting error.
- `StructlogBackend` accepts a field named `event`.
- The request middleware restores the bindings that existed before it instead of clearing
  them, also when the request is cancelled.
- `LoggingModule.for_root_async()` no longer overwrites this package's globals when an
  injected class has the same name as one of them.

### Security

- `ConsoleBackend` and `StdlibBackend(format="text")` escape control characters and indent
  tracebacks. Logged input could forge entries and send escape sequences to a terminal.
- `RedactSecrets` also covers lists and header tuples, prefixed names such as `X-Api-Key`,
  `db_password` and `token`, and credentials inside values, URLs, query strings, exception
  messages and tracebacks. Matching takes linear time.
- When `RedactSecrets` fails, the record is withheld. It used to be written unredacted.
- An inbound request id must be 1 to 128 characters of `[A-Za-z0-9._:-]`. It used to be
  logged and echoed unchecked.

### Earlier development

- `LoggingModule`, `LoggingConfig`, `LoggingService`, `LogLevel`, the console, stdlib,
  structlog, file, rotating file, fan-out, queue, in-memory and null backends, the
  contextvars, redaction, sampling, rate-limiting, timestamp and OpenTelemetry processors,
  `request_logging()` and the context helpers.
