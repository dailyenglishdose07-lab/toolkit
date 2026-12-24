"""Public Streams page: verified public streams with a country filter."""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core import public_streams
from core.models import Camera
from . import theme


class VerifyWorker(QThread):
    """Verifies entries one by one; emits each result as it arrives."""

    item_done = pyqtSignal(int, object)
    all_done = pyqtSignal(int, int)

    def __init__(self, entries: list[dict], parent=None) -> None:
        super().__init__(parent)
        self.entries = entries

    def run(self) -> None:
        ok_count = 0
        for idx, entry in enumerate(self.entries):
            result = public_streams.verify_stream(entry)
            if result.ok:
                ok_count += 1
            self.item_done.emit(idx, result)
        self.all_done.emit(ok_count, len(self.entries))


class PublicStreamsPage(QWidget):
    camera_to_add = pyqtSignal(object)
    log_message = pyqtSignal(str)

    COLUMNS = ["Stream", "Country", "URL", "Status", "Resolution", "FPS"]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.entries = list(public_streams.PUBLIC_STREAMS)
        self._worker: VerifyWorker | None = None
        self._busy = False
        self._build()
        self._fill_table()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        title = QLabel("Public Streams")
        title.setObjectName("pageTitle")
        sub = QLabel(
            "Intentionally-public streams, each verified reachable on 2026-12-24 from the "
            "build device. “Re-verify” re-checks every entry live on your machine and shows "
            "the real resolution and frame rate — dead entries get marked, nothing is guessed."
        )
        sub.setObjectName("pageSubtitle")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        bar = QHBoxLayout()
        bar.addWidget(QLabel("Country"))
        self.country_combo = QComboBox()
        self.country_combo.addItem("All countries", "")
        for country in public_streams.countries(self.entries):
            self.country_combo.addItem(country, country)
        self.country_combo.currentIndexChanged.connect(self._fill_table)
        bar.addWidget(self.country_combo)
        bar.addStretch(1)
        self.verify_all_btn = QPushButton("Re-verify all")
        self.verify_all_btn.setObjectName("primary")
        self.verify_all_btn.clicked.connect(self.verify_all)
        self.add_btn = QPushButton("＋ Add selected to cameras")
        self.add_btn.clicked.connect(self.add_selected)
        bar.addWidget(self.verify_all_btn)
        bar.addWidget(self.add_btn)
        root.addLayout(bar)

        self.status = QLabel("Idle.")
        self.status.setObjectName("pageSubtitle")
        root.addWidget(self.status)

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)

    def _fill_table(self) -> None:
        selected_cc = self.country_combo.currentData()
        rows = [e for e in self.entries if not selected_cc or e["cc"] == selected_cc]
        self.table.setRowCount(len(rows))
        for r, entry in enumerate(rows):
            values = [entry["name"], entry["country"], entry["url"],
                      "verified 2026-12-24", "—", "—"]
            for c, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if c == 3:
                    item.setForeground(QColor(theme.WARNING))
                self.table.setItem(r, c, item)
        self.status.setText(f"{len(rows)} stream(s) shown.")

    def verify_all(self) -> None:
        if self._busy:
            return
        selected_cc = self.country_combo.currentData()
        entries = [e for e in self.entries if not selected_cc or e["cc"] == selected_cc]
        if not entries:
            return
        self._busy = True
        self.verify_all_btn.setEnabled(False)
        self.status.setText(f"Verifying {len(entries)} stream(s)…")
        worker = VerifyWorker(entries, self)
        worker.item_done.connect(self._on_item_done)
        worker.all_done.connect(self._on_all_done)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _row_for(self, entry: dict) -> int | None:
        for r in range(self.table.rowCount()):
            if self.table.item(r, 2) and self.table.item(r, 2).text() == entry["url"]:
                return r
        return None

    def _on_item_done(self, idx: int, result) -> None:
        entry = self._worker.entries[idx] if self._worker else None
        if entry is None:
            return
        row = self._row_for(entry)
        if row is None:
            return
        status_item = self.table.item(row, 3)
        res_item = self.table.item(row, 4)
        fps_item = self.table.item(row, 5)
        if result.ok:
            status_item.setText("LIVE")
            status_item.setForeground(QColor(theme.SUCCESS))
            res_item.setText(result.resolution or "—")
            fps_item.setText(result.fps or "—")
        else:
            status_item.setText("DEAD")
            status_item.setForeground(QColor(theme.DANGER))
            res_item.setText("—")
            fps_item.setText("—")
            status_item.setToolTip(result.message)

    def _on_all_done(self, ok_count: int, total: int) -> None:
        self._busy = False
        self.verify_all_btn.setEnabled(True)
        self.status.setText(
            f"Re-verify finished: {ok_count} live, {total - ok_count} dead."
        )
        self.log_message.emit(f"Public streams re-verified: {ok_count} live of {total}.")

    def add_selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        row = rows[0].row()
        name = self.table.item(row, 0).text()
        url = self.table.item(row, 2).text()
        status = self.table.item(row, 3).text()
        if status == "DEAD":
            self.log_message.emit(f"{name} is marked DEAD — re-verify before adding.")
            return
        detail = " ".join(filter(None, (
            self.table.item(row, 3).text(),
            self.table.item(row, 4).text(),
            self.table.item(row, 5).text(),
        )))
        cam = Camera(
            name=name,
            host=url,               # full-URL passthrough in Camera.rtsp_url()
            manufacturer="Public stream",
            notes=f"Verified: {detail}",
        )
        self.camera_to_add.emit(cam)

    def shutdown(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.wait(60000)
