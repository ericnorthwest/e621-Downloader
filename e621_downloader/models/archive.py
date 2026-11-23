"""Archive metadata model."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class ArchiveInfo:
    """Metadata extracted from a single ZIP archive."""

    path: Path
    """Absolute path to the ZIP file."""

    rel_path: Path
    """Path relative to the Downloads directory."""

    name: str
    """Basenames of the ZIP file (e.g. ``e621_12345.zip``)."""

    post_id: int | None = None
    """e621 post ID, extracted from ``metadata.json`` if present."""

    md5: str = ""
    """MD5 hex digest from ``metadata.json``."""

    size_bytes: int = 0
    """File size in bytes."""

    @property
    def size_mb(self) -> float:
        """Size in megabytes, rounded to two decimals."""
        return round(self.size_bytes / (1024 * 1024), 2)
