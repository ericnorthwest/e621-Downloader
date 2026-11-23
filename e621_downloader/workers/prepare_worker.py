"""Worker for downloading posts from e621.net."""

from __future__ import annotations

import logging

from PySide6.QtCore import QObject, Signal, Slot

from ..services.downloader import prepare_downloads

logger = logging.getLogger(__name__)


class PrepareWorker(QObject):
    """Performs the prepare (download) operation in a background thread.

    Signals
    -------
    progress(current: int, total: int, text: str)
        Emitted periodically with progress updates.
    finished(downloaded: int, skipped: int, total: int)
        Emitted when the operation completes successfully.
    error(message: str)
        Emitted when an exception occurs.
    """

    progress = Signal(int, int, str)
    finished = Signal(int, int, int)
    error = Signal(str)

    def __init__(
        self,
        tags: str,
        orig_user: str,
        orig_key: str,
        proxy_url: str | None = None,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._tags = tags
        self._orig_user = orig_user
        self._orig_key = orig_key
        self._proxy_url = proxy_url

    @Slot()
    def run(self) -> None:
        """Execute the download operation."""
        try:
            result = prepare_downloads(
                tags=self._tags,
                orig_user=self._orig_user,
                orig_key=self._orig_key,
                proxy_url=self._proxy_url,
                progress_cb=self._emit_progress,
            )
            self.finished.emit(result["downloaded"], result["skipped"], result["total"])
        except Exception as exc:
            logger.exception("PrepareWorker failed")
            self.error.emit(str(exc))

    def _emit_progress(self, current: int, total: int, text: str) -> None:
        """Thread-safe helper to emit progress signals from the worker function."""
        self.progress.emit(current, total, text)
