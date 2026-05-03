"""Sensitive-data redaction.

Most production services have *some* compliance lever to pull —
GDPR, PCI-DSS, HIPAA, internal "don't log credentials" policies —
that requires scrubbing log lines before they leave the process.
Building this into the processor pipeline (rather than as a backend
wrapper) means redaction happens *before* sampling and *before* the
backend ever sees the record, so leaked values can't escape via a
forgotten branch in a custom backend.

Redaction operates on two surfaces:

* **Keys** in ``record.extra`` matching the configured patterns get
  their value replaced with the redaction marker.
* The ``message`` string is regex-substituted to mask common in-line
  secrets (bearer tokens, JWT-shaped strings, credit-card-ish digit
  runs).

Defaults are conservative — they catch obvious cases without
generating false positives. Pass ``key_patterns=`` /
``message_patterns=`` to extend or replace.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Pattern

from ..backends import LogRecord


# Default keys matched case-insensitively. Tuned to common JSON / form
# field names that carry credentials. ``re.fullmatch`` is used so a
# field literally named ``password`` matches but ``password_hint``
# (which is fine to log) does not.
_DEFAULT_KEY_PATTERNS = (
    r"(?i)password",
    r"(?i)passwd",
    r"(?i)secret",
    r"(?i)api[_-]?key",
    r"(?i)access[_-]?token",
    r"(?i)refresh[_-]?token",
    r"(?i)authorization",
    r"(?i)auth[_-]?token",
    r"(?i)session[_-]?id",
    r"(?i)cookie",
    r"(?i)private[_-]?key",
    r"(?i)client[_-]?secret",
    r"(?i)credit[_-]?card",
    r"(?i)card[_-]?number",
    r"(?i)cvv",
    r"(?i)ssn",
)


# Default message patterns: catches common in-line secrets.
# Each pattern's match is replaced by the redaction marker.
_DEFAULT_MESSAGE_PATTERNS = (
    # Authorization: Bearer <token> (case-insensitive)
    r"(?i)(?:Bearer\s+)([A-Za-z0-9._\-]{20,})",
    # JWT-shaped triple (eyJ.eyJ.signature)
    r"(eyJ[A-Za-z0-9_\-]+\.eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+)",
    # Long digit runs that look like credit cards (13–19 digits)
    r"\b(\d{13,19})\b",
)


class RedactSecrets:
    """Processor that scrubs sensitive values from records.

    Args:
        marker: String the redacted values are replaced with.
            Default: ``"[REDACTED]"``.
        key_patterns: Iterable of regex patterns matched against
            keys in ``record.extra``. Matching keys' *values* are
            replaced with ``marker``. Pass ``[]`` to disable
            key-based redaction.
        message_patterns: Iterable of regex patterns applied to
            ``record.message``. Each match is replaced with
            ``marker``. Pass ``[]`` to disable message redaction.
        recurse: When ``True`` (default) the processor walks nested
            dicts in ``extra`` so deeply-nested fields like
            ``extra={"user": {"password": "x"}}`` are also redacted.
    """

    __slots__ = ("_marker", "_key_res", "_message_res", "_recurse")

    def __init__(
        self,
        *,
        marker: str = "[REDACTED]",
        key_patterns: Iterable[str] | None = None,
        message_patterns: Iterable[str] | None = None,
        recurse: bool = True,
    ) -> None:
        keys = (
            tuple(key_patterns)
            if key_patterns is not None
            else _DEFAULT_KEY_PATTERNS
        )
        # Compile each pattern independently. Combining them with
        # ``|`` is tempting (one fullmatch beats N) but Python 3.11+
        # rejects ``(?i)`` global flags appearing mid-pattern, which
        # the inline-flag syntax used by the defaults relies on.
        # Iterating a list of compiled regexes is plenty fast.
        self._key_res: tuple[Pattern[str], ...] = tuple(
            re.compile(p) for p in keys
        )
        msg_patterns = (
            tuple(message_patterns)
            if message_patterns is not None
            else _DEFAULT_MESSAGE_PATTERNS
        )
        self._message_res: tuple[Pattern[str], ...] = tuple(
            re.compile(p) for p in msg_patterns
        )
        self._marker = marker
        self._recurse = bool(recurse)

    def __call__(self, record: LogRecord) -> LogRecord:
        new_extra = self._scrub_dict(record.extra) if record.extra else record.extra
        new_message = self._scrub_message(record.message)
        if new_extra is record.extra and new_message is record.message:
            # Hot path: nothing matched, return the record unchanged
            # so we don't allocate a new dataclass instance.
            return record
        return record.evolve(extra=new_extra, message=new_message)

    # ---- internals -----------------------------------------------------

    def _scrub_dict(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self._key_res:
            return payload
        changed = False
        out: dict[str, Any] = {}
        for k, v in payload.items():
            if isinstance(k, str) and self._key_matches(k):
                out[k] = self._marker
                changed = True
                continue
            if self._recurse and isinstance(v, dict):
                redacted = self._scrub_dict(v)
                if redacted is not v:
                    changed = True
                out[k] = redacted
            else:
                out[k] = v
        return out if changed else payload

    def _key_matches(self, key: str) -> bool:
        for rx in self._key_res:
            if rx.fullmatch(key):
                return True
        return False

    def _scrub_message(self, message: str) -> str:
        if not self._message_res:
            return message
        new = message
        for rx in self._message_res:
            # ``re.sub`` returns the original string when no match,
            # which keeps the hot path cheap.
            new = rx.sub(self._marker, new)
        return new


__all__ = ["RedactSecrets"]
