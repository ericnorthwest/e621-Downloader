"""Tests for ArchiveInfo model."""

from pathlib import Path

from e621_downloader.models.archive import ArchiveInfo


class TestArchiveInfo:
    def test_frozen(self):
        arc = ArchiveInfo(
            path=Path("/tmp/test.zip"),
            rel_path=Path("test.zip"),
            name="test.zip",
            post_id=12345,
            md5="abc123def456",
            size_bytes=1048576,
        )
        # frozen dataclass should raise on modification
        try:
            arc.name = "other.zip"
            assert False, "Should not mutate frozen dataclass"
        except Exception:
            pass

    def test_size_mb(self):
        arc = ArchiveInfo(
            path=Path("/tmp/test.zip"),
            rel_path=Path("test.zip"),
            name="test.zip",
            size_bytes=1048576,  # exactly 1 MB
        )
        assert arc.size_mb == 1.0

    def test_size_mb_fractional(self):
        arc = ArchiveInfo(
            path=Path("/tmp/test.zip"),
            rel_path=Path("test.zip"),
            name="test.zip",
            size_bytes=524288,  # 0.5 MB
        )
        assert arc.size_mb == 0.5

    def test_defaults(self):
        arc = ArchiveInfo(
            path=Path("/tmp/test.zip"),
            rel_path=Path("test.zip"),
            name="test.zip",
        )
        assert arc.post_id is None
        assert arc.md5 == ""
        assert arc.size_bytes == 0
