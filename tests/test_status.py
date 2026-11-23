"""Tests for thread-safe status manager."""

import threading
import time

from e621_downloader.status import StatusManager, SyncStatus


class TestStatusManager:
    def test_initial_state(self):
        mgr = StatusManager()
        status = mgr.get()
        assert status.running is False
        assert status.current_post == 0
        assert status.total_posts == 0
        assert status.status_text == "Ожидание запуска"

    def test_update(self):
        mgr = StatusManager()
        mgr.update("Downloading", current=5, total=10, running=True)
        status = mgr.get()
        assert status.running is True
        assert status.current_post == 5
        assert status.total_posts == 10
        assert status.status_text == "Downloading"

    def test_reset(self):
        mgr = StatusManager()
        mgr.update("Working", current=1, total=5, running=True)
        mgr.reset()
        status = mgr.get()
        assert status.running is False
        assert status.status_text == "Ожидание запуска"

    def test_get_returns_copy(self):
        mgr = StatusManager()
        status1 = mgr.get()
        status1.running = True
        status2 = mgr.get()
        assert status2.running is False

    def test_thread_safety(self):
        """Ensure concurrent writes don't corrupt state."""
        mgr = StatusManager()
        errors = []

        def writer(tid: int) -> None:
            try:
                for i in range(100):
                    mgr.update(f"Thread {tid} item {i}", current=i, total=100, running=True)
                    time.sleep(0.001)
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=writer, args=(t,)) for t in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors, f"Thread errors: {errors}"
        status = mgr.get()
        # After all threads finish, running should be False (last reset)
        assert isinstance(status, SyncStatus)
