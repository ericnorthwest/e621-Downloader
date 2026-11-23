"""Worker for importing archives to a local e621ng instance."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from ..services.importer_svc import upload_archive

logger = logging.getLogger(__name__)


class ImportWorker(QObject):
    """Performs the import operation in a background thread.

    Signals
    -------
    progress(current: int, total: int, text: str)
        Emitted periodically with progress updates.
    finished(imported: int, total: int)
        Emitted when the operation completes successfully.
    error(message: str)
        Emitted when an exception occurs.
    """

    progress = Signal(int, int, str)
    finished = Signal(int, int)
    error = Signal(str)

    def __init__(
        self,
        archive_paths: list[str],
        local_key: str,
        dest_url: str,
        local_user: str = "admin",
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._archive_paths = [Path(p) for p in archive_paths]
        self._local_key = local_key
        self._dest_url = dest_url
        self._local_user = local_user

    @Slot()
    def run(self) -> None:
        """Execute the import operation."""
        total = len(self._archive_paths)
        imported = 0

        for idx, arc in enumerate(self._archive_paths, 1):
            self.progress.emit(idx, total, f"Импорт архива {idx} из {total}: {arc.name}")

            try:
                success, message = upload_archive(
                    archive_path=arc,
                    local_key=self._local_key,
                    dest_url=self._dest_url,
                    local_user=self._local_user,
                )
                if success:
                    imported += 1
                else:
                    logger.warning("Upload failed for %s: %s", arc.name, message)
            except Exception as exc:
                logger.error("Error importing %s: %s", arc, exc)

        self.finished.emit(imported, total)
