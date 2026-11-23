"""Main application window — PySide6 Qt Widgets."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QThread, Slot
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ..config import get_config
from ..models.archive import ArchiveInfo
from ..services.importer_svc import check_archives_status, scan_archives
from ..workers.import_worker import ImportWorker
from ..workers.prepare_worker import PrepareWorker

logger = logging.getLogger(__name__)


def _load_qss(path: Path) -> str:
    """Read a QSS file and return its contents."""
    if path.exists():
        return path.read_text(encoding="utf-8")
    return ""


class MainWindow(QMainWindow):
    """Main window with Prepare and Import tabs."""

    def __init__(self, settings: QSettings | None = None) -> None:
        super().__init__(None)
        self._settings = settings or QSettings("e621-downloader", "main")
        self._threads: list[QThread] = []
        self._archives: list[ArchiveInfo] = []
        self._archive_statuses: dict[str, bool | None] = {}
        self._has_checked = False

        self._setup_ui()
        self._apply_theme()
        self._restore_state()
        self._load_archives_on_start()

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _setup_ui(self) -> None:
        self.setWindowTitle("e621 Downloader — Sync to e621ng")
        self.setMinimumSize(820, 600)
        self.resize(960, 700)

        # ── Central widget ────────────────────────────────────────────
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(16, 16, 16, 16)
        main_layout.setSpacing(12)

        # ── Title ─────────────────────────────────────────────────────
        title = QLabel("e621 Downloader")
        title.setObjectName("title_label")
        main_layout.addWidget(title)

        # ── Tabs ──────────────────────────────────────────────────────
        self._tabs = QTabWidget()
        main_layout.addWidget(self._tabs)

        # Prepare tab
        prepare_tab = self._build_prepare_tab()
        self._tabs.addTab(prepare_tab, "📦 Prepare Files")

        # Import tab
        import_tab = self._build_import_tab()
        self._tabs.addTab(import_tab, "🚀 Import Archives")

        # ── Progress bar ──────────────────────────────────────────────
        self._progress = QProgressBar()
        self._progress.setTextVisible(True)
        self._progress.setFormat("%p%")
        main_layout.addWidget(self._progress)

        # ── Log panel ─────────────────────────────────────────────────
        log_label = QLabel("Журнал")
        log_label.setStyleSheet("color: #b0c4de; font-weight: bold; font-size: 12px;")
        main_layout.addWidget(log_label)

        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setObjectName("log_text")
        self._log.setPlaceholderText("Здесь отображается журнал операций…")
        main_layout.addWidget(self._log)

    # ── Prepare tab ───────────────────────────────────────────────────

    def _build_prepare_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(10)

        # Tags
        tags_layout = QVBoxLayout()
        tags_label = QLabel("Теги для поиска (через пробел):")
        self._tags_input = QLineEdit("kate_fox")
        self._tags_input.setPlaceholderText("например: kate_fox fox")
        tags_layout.addWidget(tags_label)
        tags_layout.addWidget(self._tags_input)

        # Proxy
        proxy_group = QGroupBox("Настройки подключения")
        proxy_layout = QVBoxLayout(proxy_group)

        self._proxy_enabled_cb = self._make_checkbox("Использовать прокси", False)
        proxy_layout.addWidget(self._proxy_enabled_cb)

        proxy_row = QHBoxLayout()
        proxy_lbl = QLabel("Адрес прокси:")
        self._proxy_input = QLineEdit("http://127.0.0.1:1080")
        self._proxy_input.setPlaceholderText("http://127.0.0.1:1080")
        proxy_row.addWidget(proxy_lbl)
        proxy_row.addWidget(self._proxy_input)
        proxy_layout.addLayout(proxy_row)

        self._proxy_enabled_cb.toggled.connect(self._proxy_input.setDisabled)
        self._proxy_input.setDisabled(True)

        layout.addWidget(proxy_group)
        layout.addLayout(tags_layout)

        # Credentials
        creds_group = QGroupBox("e621.net учётная запись")
        creds_layout = QVBoxLayout(creds_group)

        user_row = QHBoxLayout()
        user_row.addWidget(QLabel("Логин:"))
        self._orig_user_input = QLineEdit()
        self._orig_user_input.setPlaceholderText("Твой юзернейм на e621.net")
        user_row.addWidget(self._orig_user_input)
        creds_layout.addLayout(user_row)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("API-ключ:"))
        self._orig_key_input = QLineEdit()
        self._orig_key_input.setPlaceholderText("Ключ от оригинального сайта")
        self._orig_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        key_row.addWidget(self._orig_key_input)
        creds_layout.addLayout(key_row)

        layout.addWidget(creds_group)

        # Buttons
        btn_row = QHBoxLayout()
        self._calc_btn = QPushButton("📊 Посчитать объём")
        self._calc_btn.setObjectName("btn_info")
        self._calc_btn.clicked.connect(self._on_calculate)

        self._download_btn = QPushButton("⬇ Download (Prepare Files)")
        self._download_btn.setObjectName("btn_teal")
        self._download_btn.clicked.connect(self._on_prepare)

        btn_row.addWidget(self._calc_btn)
        btn_row.addWidget(self._download_btn)
        layout.addLayout(btn_row)

        # Result
        self._result_group = QGroupBox("Результат расчёта")
        self._result_group.setVisible(False)
        result_layout = QVBoxLayout(self._result_group)
        self._result_label = QLabel("")
        self._result_label.setStyleSheet("color: #e1e1e1; font-size: 13px;")
        result_layout.addWidget(self._result_label)
        layout.addWidget(self._result_group)

        layout.addStretch()
        return tab

    # ── Import tab ────────────────────────────────────────────────────

    def _build_import_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setSpacing(10)

        # Connection settings
        conn_group = QGroupBox("Локальный e621ng сервер")
        conn_layout = QVBoxLayout(conn_group)

        url_row = QHBoxLayout()
        url_row.addWidget(QLabel("Адрес сервера:"))
        self._dest_url_input = QLineEdit("http://127.0.0.1:3000")
        url_row.addWidget(self._dest_url_input)
        conn_layout.addLayout(url_row)

        user_row = QHBoxLayout()
        user_row.addWidget(QLabel("Логин:"))
        self._local_user_input = QLineEdit("admin")
        url_row.addWidget(self._local_user_input)
        conn_layout.addLayout(user_row)

        key_row = QHBoxLayout()
        key_row.addWidget(QLabel("API-ключ:"))
        self._local_key_input = QLineEdit()
        self._local_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        key_row.addWidget(self._local_key_input)
        conn_layout.addLayout(key_row)

        layout.addWidget(conn_group)

        # Archive table
        table_group = QGroupBox("Архивы")
        table_layout = QVBoxLayout(table_group)

        # Stats bar
        self._stats_label = QLabel("")
        self._stats_label.setStyleSheet(
            "color: #b0c4de; font-size: 12px; padding: 4px;"
        )
        table_layout.addWidget(self._stats_label)

        self._archive_table = QTableWidget(0, 4)
        self._archive_table.setHorizontalHeaderLabels(
            ["Статус", "Путь", "MD5", "Размер"]
        )
        header = self._archive_table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self._archive_table.setColumnWidth(0, 50)
        self._archive_table.setColumnWidth(3, 80)
        self._archive_table.verticalHeader().setVisible(False)
        self._archive_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

        table_layout.addWidget(self._archive_table)

        layout.addWidget(table_group)

        # Buttons
        btn_row = QHBoxLayout()
        self._refresh_btn = QPushButton("🔄 Обновить список")
        self._refresh_btn.setObjectName("btn_secondary")
        self._refresh_btn.clicked.connect(self._on_refresh_archives)

        self._check_btn = QPushButton("🔍 Проверить на сервере")
        self._check_btn.setObjectName("btn_accent")
        self._check_btn.clicked.connect(self._on_check_archives)
        self._check_btn.setEnabled(False)

        self._skip_btn = QPushButton("💫 Снять существующие")
        self._skip_btn.setObjectName("btn_secondary")
        self._skip_btn.clicked.connect(self._on_deselect_existing)
        self._skip_btn.setEnabled(False)

        self._select_all_btn = QPushButton("Select All")
        self._select_all_btn.setObjectName("btn_secondary")
        self._select_all_btn.clicked.connect(self._on_select_all)

        self._deselect_all_btn = QPushButton("Deselect All")
        self._deselect_all_btn.setObjectName("btn_secondary")
        self._deselect_all_btn.clicked.connect(self._on_deselect_all)

        btn_row.addWidget(self._refresh_btn)
        btn_row.addWidget(self._check_btn)
        btn_row.addWidget(self._skip_btn)
        btn_row.addWidget(self._select_all_btn)
        btn_row.addWidget(self._deselect_all_btn)
        layout.addLayout(btn_row)

        # Import button
        import_row = QHBoxLayout()
        import_row.addStretch()
        self._import_btn = QPushButton("🚀 Run Sync")
        self._import_btn.setObjectName("btn_primary")
        self._import_btn.clicked.connect(self._on_import)
        import_row.addWidget(self._import_btn)
        layout.addLayout(import_row)

        layout.addStretch()
        return tab

    # ── Helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _make_checkbox(text: str, checked: bool) -> QCheckBox:
        from PySide6.QtWidgets import QCheckBox
        cb = QCheckBox(text)
        cb.setChecked(checked)
        return cb

    def _apply_theme(self) -> None:
        qss_path = Path(__file__).resolve().parent.parent / "styles" / "theme.qss"
        qss = _load_qss(qss_path)
        self.setStyleSheet(qss)

    def _log_message(self, text: str) -> None:
        self._log.appendPlainText(text)
        # Auto-scroll
        cursor = self._log.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self._log.setTextCursor(cursor)

    def _save_state(self) -> None:
        self._settings.setValue("window/geometry", self.saveGeometry())
        self._settings.setValue("window/size", self.size())

    def _restore_state(self) -> None:
        geom = self._settings.value("window/geometry")
        if geom:
            self.restoreGeometry(geom)
        else:
            self.resize(960, 700)

    # ── Populate UI from config defaults ──────────────────────────────

    def _load_defaults(self) -> None:
        cfg = get_config()
        self._orig_user_input.setText(cfg.orig_user)
        self._orig_key_input.setText(cfg.orig_key)
        if cfg.proxy:
            self._proxy_input.setText(cfg.proxy)
        self._dest_url_input.setText(cfg.local_url)
        self._local_user_input.setText(cfg.local_user)
        self._local_key_input.setText(cfg.local_key)

    def _load_archives_on_start(self) -> None:
        """Auto-scan for archives on startup."""
        self._on_refresh_archives()

    # ------------------------------------------------------------------
    # Slot handlers — Prepare
    # ------------------------------------------------------------------

    @Slot()
    def _on_calculate(self) -> None:
        tags = self._tags_input.text().strip()
        orig_user = self._orig_user_input.text().strip()
        orig_key = self._orig_key_input.text().strip()
        proxy = self._proxy_input.text().strip() if self._proxy_enabled_cb.isChecked() else None

        if not tags or not orig_user or not orig_key:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Недостаточно данных", "Заполни теги, логин и API-ключ!")
            return

        self._calc_btn.setEnabled(False)
        self._calc_btn.setText("⏳ Считаем…")
        self._log_message("Начинаю расчёт объёма…")

        try:
            from ..services.client import E621Client
            client = E621Client(orig_user, orig_key, proxy)
            total_count, total_bytes = client.calculate_stats(tags)

            mb = total_bytes / (1024 * 1024)
            gb = total_bytes / (1024 * 1024 * 1024)
            self._result_label.setText(
                f"Всего постов: {total_count}<br>"
                f"Точный вес: {mb:.2f} МБ ({gb:.3f} ГБ)"
            )
            self._result_group.setVisible(True)
            self._log_message(f"Расчёт завершён: {total_count} постов, {mb:.2f} МБ")

        except Exception as exc:
            logger.exception("Расчёт не удался")
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(self, "Ошибка", f"Не удалось рассчитать объём:\n{exc}")
            self._log_message(f"Ошибка: {exc}")
        finally:
            self._calc_btn.setEnabled(True)
            self._calc_btn.setText("📊 Посчитать объём")

    @Slot()
    def _on_prepare(self) -> None:
        tags = self._tags_input.text().strip()
        orig_user = self._orig_user_input.text().strip()
        orig_key = self._orig_key_input.text().strip()
        proxy = self._proxy_input.text().strip() if self._proxy_enabled_cb.isChecked() else None

        if not tags or not orig_user or not orig_key:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Недостаточно данных", "Заполни теги, логин и API-ключ!")
            return

        self._download_btn.setEnabled(False)
        self._download_btn.setText("⏳ Подготовка…")
        self._progress.setValue(0)
        self._log_message("Запуск подготовки файлов…")

        worker = PrepareWorker(tags, orig_user, orig_key, proxy)
        thread = QThread(self)
        worker.moveToThread(thread)

        self._threads.append(thread)

        thread.started.connect(worker.run)
        worker.progress.connect(self._on_prepare_progress)
        worker.finished.connect(self._on_prepare_finished)
        worker.error.connect(self._on_prepare_error)

        # Cleanup when done
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)

        thread.start()

    @Slot(int, int, str)
    def _on_prepare_progress(self, current: int, total: int, text: str) -> None:
        pct = int((current / total) * 100) if total else 0
        self._progress.setValue(pct)
        self._log_message(text)

    @Slot(int, int, int)
    def _on_prepare_finished(self, downloaded: int, skipped: int, total: int) -> None:
        self._download_btn.setEnabled(True)
        self._download_btn.setText("⬇ Download (Prepare Files)")
        self._progress.setValue(100)
        self._log_message(f"✓ Подготовка завершена: скачано {downloaded}, пропущено {skipped} из {total}")
        # Refresh archive list if on import tab
        self._on_refresh_archives()

    @Slot(str)
    def _on_prepare_error(self, message: str) -> None:
        self._download_btn.setEnabled(True)
        self._download_btn.setText("⬇ Download (Prepare Files)")
        self._log_message(f"✗ Ошибка: {message}")
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.critical(self, "Ошибка", f"Ошибка подготовки:\n{message}")

    # ------------------------------------------------------------------
    # Slot handlers — Import
    # ------------------------------------------------------------------

    @Slot()
    def _on_refresh_archives(self) -> None:
        self._archive_table.setSortingEnabled(False)
        self._archives = scan_archives()
        self._archive_statuses = {}
        self._has_checked = False
        self._skip_btn.setEnabled(False)
        self._check_btn.setEnabled(len(self._archives) > 0)

        if not self._archives:
            self._archive_table.setRowCount(0)
            self._stats_label.setText("Архивы не найдены в Downloads/")
            self._log_message("Архивы не найдены в Downloads/")
            return

        self._archive_table.setRowCount(len(self._archives))
        for row, arc in enumerate(self._archives):
            # Status
            status_item = QTableWidgetItem("⏳")
            status_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            status_item.setData(Qt.ItemDataRole.UserRole, None)  # bool|None
            self._archive_table.setItem(row, 0, status_item)

            # Path
            path_item = QTableWidgetItem(str(arc.rel_path))
            if arc.post_id is not None:
                path_item.setText(f"{arc.rel_path} [#{arc.post_id}]")
            self._archive_table.setItem(row, 1, path_item)

            # MD5
            md5_text = arc.md5[:8] + "…" if arc.md5 else "нет MD5"
            md5_item = QTableWidgetItem(md5_text)
            md5_item.setData(Qt.ItemDataRole.UserRole, arc.md5)
            self._archive_table.setItem(row, 2, md5_item)

            # Size
            size_item = QTableWidgetItem(f"{arc.size_mb:.2f} МБ")
            size_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._archive_table.setItem(row, 3, size_item)

            # Check all by default
            self._archive_table.item(row, 0).setSelected(True)

        self._archive_table.setSortingEnabled(True)

        exists = len(self._archives)
        self._stats_label.setText(f"Найдено архивов: {exists}")
        self._log_message(f"Список обновлён: {exists} архивов")

    @Slot()
    def _on_check_archives(self) -> None:
        local_key = self._local_key_input.text().strip()
        dest_url = self._dest_url_input.text().strip()

        if not local_key or not dest_url:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Недостаточно данных", "Укажи локальный ключ и адрес сервера!")
            return

        self._check_btn.setEnabled(False)
        self._check_btn.setText("⏳ Проверяем…")
        self._log_message("Начинаю проверку архивов на сервере…")

        # Set all to loading
        for row in range(self._archive_table.rowCount()):
            status_item = self._archive_table.item(row, 0)
            status_item.setText("⏳")
            status_item.setData(Qt.ItemDataRole.UserRole, None)

        try:
            statuses = check_archives_status(
                self._archives,
                local_key=local_key,
                dest_url=dest_url,
            )
            self._archive_statuses = statuses
            self._has_checked = True
            self._skip_btn.setEnabled(True)

            for row, arc in enumerate(self._archives):
                status_item = self._archive_table.item(row, 0)
                val = statuses.get(str(arc.path))
                status_item.setData(Qt.ItemDataRole.UserRole, val)
                if val is True:
                    status_item.setText("✅")
                elif val is False:
                    status_item.setText("❌")
                else:
                    status_item.setText("❓")

            exists = sum(1 for v in statuses.values() if v is True)
            missing = sum(1 for v in statuses.values() if v is False)
            unknown = sum(1 for v in statuses.values() if v is None)
            self._stats_label.setText(
                f"На сервере: ✅ {exists} | Отсутствуют: ❌ {missing} | Ошибка: ❓ {unknown}"
            )
            self._log_message(f"Проверка завершена: {exists} есть, {missing} нет, {unknown} ошибка")

        except Exception as exc:
            logger.exception("Проверка не удалась")
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(self, "Ошибка", f"Ошибка проверки:\n{exc}")
            self._log_message(f"Ошибка проверки: {exc}")
        finally:
            self._check_btn.setEnabled(True)
            self._check_btn.setText("🔍 Проверить на сервере")

    @Slot()
    def _on_deselect_existing(self) -> None:
        if not self._has_checked:
            return
        for row, arc in enumerate(self._archives):
            val = self._archive_statuses.get(str(arc.path))
            item = self._archive_table.item(row, 0)
            if val is True:
                item.setSelected(False)
            else:
                item.setSelected(True)

    @Slot()
    def _on_select_all(self) -> None:
        for row in range(self._archive_table.rowCount()):
            self._archive_table.item(row, 0).setSelected(True)

    @Slot()
    def _on_deselect_all(self) -> None:
        for row in range(self._archive_table.rowCount()):
            self._archive_table.item(row, 0).setSelected(False)

    @Slot()
    def _on_import(self) -> None:
        # Gather selected rows
        selected_paths: list[str] = []
        for row in range(self._archive_table.rowCount()):
            if self._archive_table.isRowSelected(row):
                md5_item = self._archive_table.item(row, 2)
                if md5_item:
                    selected_paths.append(md5_item.data(Qt.ItemDataRole.UserRole) or "")

        if not selected_paths:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Нет выбора", "Выбери хотя бы один архив!")
            return

        local_key = self._local_key_input.text().strip()
        dest_url = self._dest_url_input.text().strip()
        local_user = self._local_user_input.text().strip() or "admin"

        if not local_key or not dest_url:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.warning(self, "Недостаточно данных", "Укажи локальный ключ и адрес сервера!")
            return

        self._import_btn.setEnabled(False)
        self._import_btn.setText("⏳ Импортирую…")
        self._progress.setValue(0)
        self._log_message(f"Запуск импорта {len(selected_paths)} архивов…")

        worker = ImportWorker(selected_paths, local_key, dest_url, local_user)
        thread = QThread(self)
        worker.moveToThread(thread)

        self._threads.append(thread)

        thread.started.connect(worker.run)
        worker.progress.connect(self._on_import_progress)
        worker.finished.connect(self._on_import_finished)
        worker.error.connect(self._on_import_error)

        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(worker.deleteLater)

        thread.start()

    @Slot(int, int, str)
    def _on_import_progress(self, current: int, total: int, text: str) -> None:
        pct = int((current / total) * 100) if total else 0
        self._progress.setValue(pct)
        self._log_message(text)

    @Slot(int, int)
    def _on_import_finished(self, imported: int, total: int) -> None:
        self._import_btn.setEnabled(True)
        self._import_btn.setText("🚀 Run Sync")
        self._progress.setValue(100)
        self._log_message(f"✓ Импорт завершён: {imported} из {total}")
        self._on_refresh_archives()

    @Slot(str)
    def _on_import_error(self, message: str) -> None:
        self._import_btn.setEnabled(True)
        self._import_btn.setText("🚀 Run Sync")
        self._log_message(f"✗ Ошибка импорта: {message}")
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.critical(self, "Ошибка", f"Ошибка импорта:\n{message}")

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    def closeEvent(self, event: QCloseEvent) -> None:
        self._save_state()
        # Clean up threads
        for thread in self._threads:
            if thread.isRunning():
                thread.quit()
                thread.wait(3000)
        event.accept()
