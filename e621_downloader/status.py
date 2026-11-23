"""Thread-safe synchronous status tracker for background operations."""

from __future__ import annotations

import threading
from dataclasses import dataclass


@dataclass
class SyncStatus:
    """Holds the current status of a background sync operation.

    All public attributes are accessed through the lock-protected methods.
    """

    running: bool = False
    current_post: int = 0
    total_posts: int = 0
    status_text: str = "Ожидание запуска"


class StatusManager:
    """Thread-safe wrapper around :class:`SyncStatus`."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._status = SyncStatus()

    def reset(self) -> None:
        with self._lock:
            self._status = SyncStatus()

    def update(
        self,
        text: str,
        current: int = 0,
        total: int = 0,
        running: bool = True,
    ) -> None:
        with self._lock:
            self._status.running = running
            self._status.status_text = text
            self._status.current_post = current
            self._status.total_posts = total

    def get(self) -> SyncStatus:
        """Return a copy of the current status."""
        with self._lock:
            return SyncStatus(
                running=self._status.running,
                current_post=self._status.current_post,
                total_posts=self._status.total_posts,
                status_text=self._status.status_text,
            )


# Module-level singleton (backwards compatible)
_sync_status = StatusManager()


def reset_status() -> None:
    _sync_status.reset()


def update_status(text: str, current: int = 0, total: int = 0, running: bool = True) -> None:
    _sync_status.update(text, current, current, total, running)


def get_status() -> SyncStatus:
    return _sync_status.get()
