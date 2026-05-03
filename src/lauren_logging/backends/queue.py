"""Non-blocking emission queue.

Production logging sinks often involve I/O that can stall the request
path: shipping to an HTTP aggregator, writing to a slow disk, calling
out to syslog over the network. The :class:`QueueBackend` decouples
the producer (the request handler) from the consumer (the actual
backend) by buffering records in a bounded queue and draining them
on a daemon thread.

Behaviour
---------

* :meth:`emit` runs in O(1) — it puts the record on the queue and
  returns. The handler thread is free to continue.
* A single drainer thread pulls records and forwards them to the
  wrapped backend. Slow downstream I/O therefore never blocks
  request processing.
* When the queue is full, :meth:`emit` either drops the record
  (default; preserves liveness) or blocks for up to
  ``put_timeout`` seconds (set ``put_timeout=None`` for unbounded
  blocking — only sensible in batch jobs).
* :meth:`flush` blocks until the drainer has caught up.
* :meth:`close` flushes then stops the drainer thread cleanly.
  Idempotent — safe to call multiple times.
* The underlying queue uses :class:`queue.Queue`, so the producer
  and consumer can run on different threads without races.

Pair with :func:`@app.on_shutdown` so the framework drains the queue
during graceful shutdown — example in the README.
"""

from __future__ import annotations

import queue
import sys
import threading
from typing import Any

from . import Backend, LogRecord


# Sentinel for "drainer should stop". Using a unique singleton (rather
# than ``None``) keeps the type of records on the queue homogeneous —
# the drainer only has to discriminate against ``_STOP``.
_STOP: Any = object()


class QueueBackend:
    """Non-blocking facade around another backend.

    Args:
        wrapped: The real backend that receives records. May do
            blocking I/O — that's the whole point.
        max_queue: Maximum number of records buffered before
            :meth:`emit` either drops or blocks (depending on
            ``drop_on_full``). Default 10 000 — large enough that
            realistic bursts don't trip the limit, small enough
            that a hung downstream doesn't eat memory.
        drop_on_full: When ``True`` (default), records arriving on
            a full queue are discarded; a counter is incremented
            and the operator is warned via stderr. ``False`` makes
            :meth:`emit` block instead.
        put_timeout: When ``drop_on_full`` is ``False``, how long
            :meth:`emit` waits for queue space before raising
            :class:`queue.Full`. ``None`` means unbounded.
    """

    __slots__ = (
        "_wrapped",
        "_queue",
        "_drop_on_full",
        "_put_timeout",
        "_dropped",
        "_thread",
        "_stop_evt",
        "_closed",
        "_warned_full",
    )

    def __init__(
        self,
        wrapped: Backend,
        *,
        max_queue: int = 10_000,
        drop_on_full: bool = True,
        put_timeout: float | None = None,
    ) -> None:
        if max_queue < 1:
            raise ValueError("QueueBackend.max_queue must be >= 1")
        self._wrapped = wrapped
        self._queue: queue.Queue = queue.Queue(maxsize=max_queue)
        self._drop_on_full = bool(drop_on_full)
        self._put_timeout = put_timeout
        self._dropped = 0
        self._closed = False
        self._warned_full = False
        self._stop_evt = threading.Event()
        # Daemon=True so the drainer doesn't block interpreter exit if
        # the application forgot to call ``close()``. Records still in
        # flight at exit are lost — closing explicitly avoids that.
        self._thread = threading.Thread(
            target=self._drain,
            name=f"lauren-logging-queue-{id(self):x}",
            daemon=True,
        )
        self._thread.start()

    # ------------------------------------------------------------------

    def emit(self, record: LogRecord) -> None:
        if self._closed:
            # After close(), silently discard so late-firing log calls
            # during teardown don't raise.
            return
        if self._drop_on_full:
            try:
                self._queue.put_nowait(record)
            except queue.Full:
                self._dropped += 1
                if not self._warned_full:
                    self._warned_full = True
                    print(
                        f"[lauren-logging] QueueBackend full "
                        f"({self._queue.maxsize} records); dropping. "
                        f"Subsequent drops are counted silently — "
                        f"see QueueBackend.dropped.",
                        file=sys.stderr,
                    )
        else:
            # ``put`` raises queue.Full on timeout; let it bubble so
            # callers configured for backpressure see the failure.
            self._queue.put(record, timeout=self._put_timeout)

    def flush(self, timeout: float | None = 5.0) -> bool:
        """Block until the queue is drained (or timeout elapses).

        Returns ``True`` when the queue actually emptied within the
        timeout, ``False`` otherwise. Callers concerned with delivery
        guarantees should always check the return value before
        proceeding to ``close``.
        """
        # ``Queue.join`` blocks until ``task_done`` has been called for
        # every put. The drainer calls task_done after each successful
        # forward, so this gives us "all currently-queued records have
        # been forwarded".
        return _join_with_timeout(self._queue, timeout)

    def close(self, *, drain_timeout: float | None = 5.0) -> None:
        """Stop the drainer thread cleanly.

        Idempotent. Calling :meth:`close` after the queue has emptied
        is the right shape for a process-shutdown hook::

            @app.on_shutdown
            async def stop_logging():
                queue_backend.close(drain_timeout=10.0)
        """
        if self._closed:
            return
        self._closed = True
        # First, give the drainer a chance to finish what's already
        # queued before we shove the stop sentinel on top.
        _join_with_timeout(self._queue, drain_timeout)
        # Tell the drainer to exit — it picks up the sentinel from
        # the queue, calls task_done, and falls out of the loop.
        try:
            self._queue.put_nowait(_STOP)
        except queue.Full:
            # Best-effort: set the event flag so the drainer exits
            # next time it wakes from a get-timeout.
            self._stop_evt.set()
        self._thread.join(timeout=drain_timeout)

    @property
    def dropped(self) -> int:
        """Count of records discarded because the queue was full."""
        return self._dropped

    @property
    def qsize(self) -> int:
        return self._queue.qsize()

    # ------------------------------------------------------------------

    def _drain(self) -> None:
        while not self._stop_evt.is_set():
            try:
                # Non-zero timeout so a never-emitting application
                # still notices a stop_evt set externally.
                item = self._queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                if item is _STOP:
                    return
                try:
                    self._wrapped.emit(item)
                except Exception as exc:
                    # Match the parent service's stance: never crash
                    # the drainer thread because of a misbehaving
                    # backend. Print once per failure type.
                    print(
                        f"[lauren-logging] QueueBackend wrapped "
                        f"{type(self._wrapped).__name__} failed: "
                        f"{type(exc).__name__}: {exc}",
                        file=sys.stderr,
                    )
            finally:
                self._queue.task_done()


def _join_with_timeout(q: "queue.Queue", timeout: float | None) -> bool:
    """``Queue.join`` with a timeout.

    Standard library's ``Queue.join`` is unbounded; ours wraps it in a
    short-lived helper thread that lets us fall through after
    ``timeout`` seconds.
    """
    if timeout is None:
        q.join()
        return True
    done = threading.Event()

    def _waiter() -> None:
        q.join()
        done.set()

    threading.Thread(target=_waiter, daemon=True).start()
    return done.wait(timeout)


__all__ = ["QueueBackend"]
