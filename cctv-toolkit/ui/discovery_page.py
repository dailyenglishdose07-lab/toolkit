"""Local-network discovery page (ONVIF WS-Discovery + RTSP port probe)."""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QProgressBar,
    QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.discovery import local_prefix, scan_local_rtsp, scope_hint, ws_discover
from core.models import Camera


class DiscoveryWorker(QThread):
    progress = pyqtSignal(int, int)
    finished_with = pyqtSignal(list)

    def __init__(self, mode: str, timeout: float, parent=None) -> None:
        super().__init__(parent)
        self.mode = mode
        self.timeout = timeout
        self.prefix = local_prefix()

    def run(self) -> None:
        rows: list[dict] = []
        if self.mode in ("onvif", "both"):
            for dev in ws_discover(self.timeout):
                hints = scope_hint(dev)
                label = hints.get("name") or hints.get("hardware") or "ONVIF device"
                rows.append({
                    "ip": dev.address, "method": "ONVIF", "details": label,
                    "name": label, "manufacturer": hints.get("hardware", ""),
                    "xaddrs": dev.xaddrs,
                })
        if self.mode in ("rtsp", "both"):
            for ip in scan_local_rtsp(self.prefix, 554, 0.4, self.progress.emit):
                if any(r["ip"] == ip for r in rows):
                    continue
                rows.append({
                    "ip": ip, "method": "RTSP :554", "details": "Open RTSP port",
                    "name": f"RTSP camera {ip}", "manufacturer": "", "xaddrs": "",
                })
        self.finished_with.emit(rows)


class DiscoveryPage(QWidget):
    camera_to_add = pyqtSignal(object)
    log_message = pyqtSignal(str)

    COLUMNS = ["IP address", "Method", "Details", "ONVIF XAddrs"]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._worker: DiscoveryWorker | None = None
        self.rows: list[dict] = []
        self.timeout = 3.0
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        title = QLabel("LAN Discovery")
        title.setObjectName("pageTitle")
        sub = QLabel(
            f"Finds ONVIF/RTSP cameras on your local network only (current prefix: "
            f"{local_prefix() or 'not detected'}.0/24). Never scans the internet."
        )
        sub.setObjectName("pageSubtitle")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        bar = QHBoxLayout()
        self.onvif_btn = QPushButton("ONVIF discovery")
        self.onvif_btn.clicked.connect(lambda: self.start("onvif"))
        self.rtsp_btn = QPushButton("Scan LAN for RTSP")
        self.rtsp_btn.clicked.connect(lambda: self.start("rtsp"))
        self.both_btn = QPushButton("Scan both")
        self.both_btn.setObjectName("primary")
        self.both_btn.clicked.connect(lambda: self.start("both"))
        self.add_btn = QPushButton("＋ Add selected to cameras")
        self.add_btn.clicked.connect(self.add_selected)
        self.add_btn.setEnabled(False)
        bar.addWidget(self.onvif_btn)
        bar.addWidget(self.rtsp_btn)
        bar.addWidget(self.both_btn)
        bar.addStretch(1)
        bar.addWidget(self.add_btn)
        root.addLayout(bar)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        root.addWidget(self.progress)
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
        self.table.doubleClicked.connect(self.add_selected)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        root.addWidget(self.table, 1)

    def _set_busy(self, busy: bool) -> None:
        for b in (self.onvif_btn, self.rtsp_btn, self.both_btn):
            b.setEnabled(not busy)
        self.add_btn.setEnabled(not busy and self._has_selection())
        self.progress.setVisible(busy)

    def _has_selection(self) -> bool:
        return bool(self.table.selectionModel() and self.table.selectionModel().selectedRows())

    def _selection_changed(self) -> None:
        busy = bool(self._worker and self._worker.isRunning())
        self.add_btn.setEnabled(self._has_selection() and not busy)

    def start(self, mode: str) -> None:
        if self._worker and self._worker.isRunning():
            return
        self.rows = []
        self.table.setRowCount(0)
        self._set_busy(True)
        if mode in ("rtsp", "both"):
            self.progress.setRange(0, 254)
            self.progress.setValue(0)
        else:
            self.progress.setRange(0, 0)  # busy indicator
        self.status.setText("Scanning local network…")
        worker = DiscoveryWorker(mode, self.timeout, self)
        worker.progress.connect(self._on_progress)
        worker.finished_with.connect(self._on_done)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _on_progress(self, done: int, total: int) -> None:
        if self.progress.maximum() != total:
            self.progress.setRange(0, total)
        self.progress.setValue(done)
        self.status.setText(f"Probing RTSP port — {done}/{total} hosts…")

    def _on_done(self, rows: list[dict]) -> None:
        self.rows = rows
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, key in enumerate(("ip", "method", "details", "xaddrs")):
                self.table.setItem(r, c, QTableWidgetItem(str(row.get(key, ""))))
        self.progress.setVisible(False)
        self._set_busy(False)
        count = len(rows)
        self.status.setText(
            f"Found {count} device{'s' if count != 1 else ''} on the local network." if count
            else "No ONVIF/RTSP devices found on the local network."
        )
        self.log_message.emit(f"LAN discovery finished: {count} device(s).")

    def add_selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        data = self.rows[rows[0].row()]
        cam = Camera(
            name=data.get("name", "Discovered camera"),
            host=data["ip"],
            port=554,
            stream_path="/stream1",
            manufacturer=data.get("manufacturer", ""),
            notes=data.get("xaddrs", ""),
        )
        self.camera_to_add.emit(cam)

    def shutdown(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.wait(8000)
