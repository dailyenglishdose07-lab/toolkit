"""Add / edit camera dialog."""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout,
)

from core.models import Camera
from core.probe import ProbeResult, probe_stream
from . import theme


class ProbeWorker(QThread):
    done = pyqtSignal(object)

    def __init__(self, url: str, transport: str, parent=None) -> None:
        super().__init__(parent)
        self.url = url
        self.transport = transport

    def run(self) -> None:
        self.done.emit(probe_stream(self.url, self.transport))


class CameraDialog(QDialog):
    def __init__(self, camera: Camera | None = None,
                 existing_names: set[str] | None = None, parent=None) -> None:
        super().__init__(parent)
        self._original = camera
        self._existing = {n.lower() for n in (existing_names or set())}
        self._probe: ProbeWorker | None = None
        self.setWindowTitle("Edit camera" if camera else "Add camera")
        self.setMinimumWidth(480)
        self._build()
        if camera:
            self._load(camera)

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(12)
        form = QFormLayout()
        form.setSpacing(9)

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("Front door")
        form.addRow("Name *", self.name_edit)

        self.host_edit = QLineEdit()
        self.host_edit.setPlaceholderText("192.168.1.50  (or paste a full rtsp:// URL)")
        form.addRow("Host *", self.host_edit)

        row = QHBoxLayout()
        self.protocol_combo = QComboBox()
        self.protocol_combo.addItems(["rtsp", "http"])
        self.port_spin = QSpinBox()
        self.port_spin.setRange(1, 65535)
        self.port_spin.setValue(554)
        self.transport_combo = QComboBox()
        self.transport_combo.addItems(["tcp", "udp"])
        row.addWidget(self.protocol_combo)
        row.addWidget(self.port_spin)
        row.addWidget(QLabel("Transport"))
        row.addWidget(self.transport_combo)
        form.addRow("Port", row)

        self.user_edit = QLineEdit()
        form.addRow("Username", self.user_edit)
        self.pass_edit = QLineEdit()
        self.pass_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.show_pass = QCheckBox("Show password")
        self.show_pass.toggled.connect(self._toggle_password)
        pw_row = QHBoxLayout()
        pw_row.addWidget(self.pass_edit, 1)
        pw_row.addWidget(self.show_pass)
        form.addRow("Password", pw_row)

        self.path_edit = QLineEdit("/stream1")
        form.addRow("Stream path", self.path_edit)

        self.manufacturer_edit = QLineEdit()
        self.model_edit = QLineEdit()
        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setMaximumHeight(64)
        self.enabled_check = QCheckBox("Show on live dashboard")
        self.enabled_check.setChecked(True)
        form.addRow("Manufacturer", self.manufacturer_edit)
        form.addRow("Model", self.model_edit)
        form.addRow("Notes", self.notes_edit)
        form.addRow("", self.enabled_check)
        root.addLayout(form)

        test_row = QHBoxLayout()
        self.test_btn = QPushButton("Test connection")
        self.test_btn.clicked.connect(self._test)
        self.test_label = QLabel("")
        self.test_label.setWordWrap(True)
        test_row.addWidget(self.test_btn)
        test_row.addWidget(self.test_label, 1)
        root.addLayout(test_row)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primary")
        self.buttons.accepted.connect(self._save)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

    def _load(self, cam: Camera) -> None:
        self.name_edit.setText(cam.name)
        self.host_edit.setText(cam.host)
        self.protocol_combo.setCurrentText(cam.protocol if cam.protocol in ("rtsp", "http") else "rtsp")
        self.port_spin.setValue(cam.port)
        self.transport_combo.setCurrentText(cam.transport if cam.transport in ("tcp", "udp") else "tcp")
        self.user_edit.setText(cam.username)
        self.pass_edit.setText(cam.password)
        self.path_edit.setText(cam.stream_path)
        self.manufacturer_edit.setText(cam.manufacturer)
        self.model_edit.setText(cam.model)
        self.notes_edit.setPlainText(cam.notes)
        self.enabled_check.setChecked(cam.enabled)

    def _toggle_password(self, shown: bool) -> None:
        self.pass_edit.setEchoMode(
            QLineEdit.EchoMode.Normal if shown else QLineEdit.EchoMode.Password
        )

    def camera(self) -> Camera:
        return Camera(
            name=self.name_edit.text().strip(),
            host=self.host_edit.text().strip(),
            port=int(self.port_spin.value()),
            username=self.user_edit.text().strip(),
            password=self.pass_edit.text(),
            stream_path=self.path_edit.text().strip() or "/",
            transport=self.transport_combo.currentText(),
            protocol=self.protocol_combo.currentText(),
            manufacturer=self.manufacturer_edit.text().strip(),
            model=self.model_edit.text().strip(),
            notes=self.notes_edit.toPlainText().strip(),
            enabled=self.enabled_check.isChecked(),
        )

    def _show_test(self, text: str, color: str) -> None:
        self.test_label.setStyleSheet(f"color: {color};")
        self.test_label.setText(text)

    def _test(self) -> None:
        cam = self.camera()
        if not cam.host:
            self._show_test("Enter a host first.", theme.DANGER)
            return
        if self._probe and self._probe.isRunning():
            return
        self.test_btn.setEnabled(False)
        self._show_test("Testing…", theme.WARNING)
        worker = ProbeWorker(cam.rtsp_url(), cam.transport, self)
        worker.done.connect(self._on_probe_done)
        worker.finished.connect(worker.deleteLater)
        self._probe = worker
        worker.start()

    def _on_probe_done(self, result: ProbeResult) -> None:
        self.test_btn.setEnabled(True)
        self._show_test(result.message, theme.SUCCESS if result.ok else theme.DANGER)

    def _save(self) -> None:
        cam = self.camera()
        if not cam.name:
            self._show_test("Name is required.", theme.DANGER)
            return
        if not cam.host:
            self._show_test("Host is required.", theme.DANGER)
            return
        original_name = self._original.name.lower() if self._original else None
        if cam.name.lower() in self._existing and cam.name.lower() != original_name:
            self._show_test("Another camera already uses this name.", theme.DANGER)
            return
        self.accept()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._probe and self._probe.isRunning():
            self._probe.wait(6000)
        super().closeEvent(event)
