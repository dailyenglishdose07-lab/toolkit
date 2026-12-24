"""Live multi-camera dashboard page."""
from __future__ import annotations

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from core.models import Camera
from core.storage import resolve_dir
from core.stream_worker import StreamWorker
from .stream_tile import StreamTile


class DashboardPage(QWidget):
    log_message = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cameras: list[Camera] = []
        self.settings = None
        self.tiles: dict[str, StreamTile] = {}
        self.workers: dict[str, StreamWorker] = {}
        self._stale_workers: list[StreamWorker] = []
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel("Live Dashboard")
        title.setObjectName("pageTitle")
        sub = QLabel("Authorized cameras only — live wall, snapshots, local recording")
        sub.setObjectName("pageSubtitle")
        titles.addWidget(title)
        titles.addWidget(sub)
        head.addLayout(titles)
        head.addStretch(1)
        self.start_btn = QPushButton("▶ Start all")
        self.start_btn.setObjectName("primary")
        self.start_btn.clicked.connect(self.start_all)
        self.stop_btn = QPushButton("■ Stop all")
        self.stop_btn.clicked.connect(self.stop_all)
        head.addWidget(self.start_btn)
        head.addWidget(self.stop_btn)
        root.addLayout(head)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.grid_host = QWidget()
        self.grid_host.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(12)
        self.scroll.setWidget(self.grid_host)
        root.addWidget(self.scroll, 1)

        self.empty_label = QLabel("No cameras configured yet. Add cameras you own in the Cameras tab.")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet("color: #8b949e; padding: 40px;")
        root.addWidget(self.empty_label)

    # ---- config wiring ----
    def set_data(self, cameras: list[Camera], settings) -> None:
        self.stop_all()
        self.cameras = cameras
        self.settings = settings
        self._rebuild_tiles()

    def _rebuild_tiles(self) -> None:
        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.tiles.clear()
        enabled = [c for c in self.cameras if c.enabled]
        cols = max(1, getattr(self.settings, "grid_cols", 2))
        rows = max(1, getattr(self.settings, "grid_rows", 2))
        cap = cols * rows
        shown = enabled[:cap]
        self.empty_label.setVisible(not shown)
        self.scroll.setVisible(bool(shown))
        if len(enabled) > cap:
            self.log_message.emit(
                f"Dashboard shows {cap} of {len(enabled)} cameras (increase grid size in Settings)."
            )
        for idx, cam in enumerate(shown):
            tile = StreamTile(cam.name)
            tile.snapshot_clicked.connect(self.request_snapshot)
            tile.record_toggled.connect(self.set_recording)
            self.tiles[cam.name] = tile
            self.grid.addWidget(tile, idx // cols, idx % cols)
        for c in range(cols):
            self.grid.setColumnStretch(c, 1)
        for r in range(rows):
            self.grid.setRowStretch(r, 1)

    # ---- worker lifecycle ----
    def start_all(self) -> None:
        snap_dir = resolve_dir(getattr(self.settings, "snapshot_dir", "snapshots"))
        rec_dir = resolve_dir(getattr(self.settings, "recording_dir", "recordings"))
        delay = float(getattr(self.settings, "reconnect_delay", 5.0))
        for cam in [c for c in self.cameras if c.enabled]:
            tile = self.tiles.get(cam.name)
            if tile is None:
                continue
            self._stop_worker(cam.name)
            worker = StreamWorker(cam, snap_dir, rec_dir, reconnect_delay=delay, parent=self)
            worker.frame_ready.connect(tile.set_frame)
            worker.status_changed.connect(tile.set_status)
            worker.error_occurred.connect(self.log_message.emit)
            self.workers[cam.name] = worker
            worker.start()
        self.log_message.emit("Started live streams.")

    def stop_all(self) -> None:
        for name in list(self.workers.keys()):
            self._stop_worker(name)
        for tile in self.tiles.values():
            tile.set_status("stopped")
            if tile.record_btn.isChecked():
                tile.record_btn.setChecked(False)
        self._cleanup_stale()

    def _stop_worker(self, name: str) -> None:
        worker = self.workers.pop(name, None)
        if worker is None:
            return
        worker.stop()
        if worker.wait(1500):
            worker.deleteLater()
        else:
            # FFmpeg read can block briefly; keep the reference until it exits.
            self._stale_workers.append(worker)
            worker.finished.connect(worker.deleteLater)

    def _cleanup_stale(self) -> None:
        still = []
        for w in self._stale_workers:
            if w.isRunning():
                still.append(w)
        self._stale_workers = still

    def request_snapshot(self, name: str) -> None:
        worker = self.workers.get(name)
        if worker:
            worker.request_snapshot()
        else:
            self.log_message.emit(f"Start the stream before taking a snapshot ({name}).")

    def set_recording(self, name: str, on: bool) -> None:
        worker = self.workers.get(name)
        if worker:
            worker.set_recording(on)
            self.log_message.emit(f"{'Recording started' if on else 'Recording stopped'}: {name}")
        else:
            self.log_message.emit(f"Start the stream before recording ({name}).")
            tile = self.tiles.get(name)
            if tile and tile.record_btn.isChecked():
                tile.record_btn.setChecked(False)

    def shutdown(self) -> None:
        for worker in list(self.workers.values()) + self._stale_workers:
            worker.stop()
        for worker in list(self.workers.values()) + self._stale_workers:
            worker.wait(2500)
        self.workers.clear()
        self._stale_workers.clear()
