"""Single camera preview tile for the live dashboard."""
from __future__ import annotations

import cv2
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QImage, QPixmap
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout,
)

from . import theme


class StreamTile(QFrame):
    snapshot_clicked = pyqtSignal(str)
    record_toggled = pyqtSignal(str, bool)

    def __init__(self, camera_name: str, parent=None) -> None:
        super().__init__(parent)
        self.camera_name = camera_name
        self._last_pixmap: QPixmap | None = None
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(260, 190)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QHBoxLayout()
        header.setContentsMargins(10, 7, 10, 7)
        self.name_label = QLabel(camera_name)
        self.name_label.setStyleSheet("font-weight: 700;")
        self.status_label = QLabel("● stopped")
        self.status_label.setStyleSheet(f"color: {theme.MUTED}; font-size: 11px;")
        header.addWidget(self.name_label)
        header.addStretch(1)
        header.addWidget(self.status_label)
        root.addLayout(header)

        self.video = QLabel("No signal")
        self.video.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.video.setStyleSheet(f"background: #000; color: {theme.MUTED}; font-size: 12px;")
        self.video.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.video.setMinimumHeight(140)
        root.addWidget(self.video, 1)

        footer = QHBoxLayout()
        footer.setContentsMargins(8, 6, 8, 8)
        footer.setSpacing(6)
        self.snapshot_btn = QPushButton("Snapshot")
        self.snapshot_btn.clicked.connect(lambda: self.snapshot_clicked.emit(self.camera_name))
        self.record_btn = QPushButton("● Record")
        self.record_btn.setCheckable(True)
        self.record_btn.toggled.connect(self._on_record)
        footer.addWidget(self.snapshot_btn)
        footer.addWidget(self.record_btn)
        footer.addStretch(1)
        root.addLayout(footer)

    def _on_record(self, checked: bool) -> None:
        self.record_btn.setText("■ Stop rec" if checked else "● Record")
        if checked:
            self.record_btn.setStyleSheet(f"border-color: {theme.DANGER}; color: {theme.DANGER};")
        else:
            self.record_btn.setStyleSheet("")
        self.record_toggled.emit(self.camera_name, checked)

    def set_status(self, status: str) -> None:
        self.status_label.setText(f"● {status}")
        self.status_label.setStyleSheet(
            f"color: {theme.status_color(status)}; font-size: 11px; font-weight: 600;"
        )
        if status in ("offline", "stopped"):
            self._last_pixmap = None
            self.video.setPixmap(QPixmap())
            self.video.setText("No signal" if status == "offline" else "Stopped")

    def set_frame(self, frame) -> None:
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        image = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        self._last_pixmap = QPixmap.fromImage(image)
        self._rescale()

    def _rescale(self) -> None:
        if self._last_pixmap is None:
            return
        target = self.video.size()
        if target.width() < 2 or target.height() < 2:
            return
        self.video.setPixmap(self._last_pixmap.scaled(
            target, Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        ))

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._rescale()
