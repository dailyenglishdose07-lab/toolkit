"""Camera inventory page: add, edit, delete, test, and credential checks."""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QInputDialog, QLabel,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.audit import (
    AuditResult, DEFAULT_CREDENTIALS, check_default_credentials,
    parse_custom_credentials,
)
from core.models import Camera
from . import theme
from .camera_dialog import CameraDialog, ProbeWorker


class CredentialAuditWorker(QThread):
    """Tries a bounded credential list against one added camera."""

    progress = pyqtSignal(int, int)
    done = pyqtSignal(object)

    def __init__(self, camera: Camera, candidates: list[tuple[str, str]],
                 parent=None) -> None:
        super().__init__(parent)
        self.camera = Camera.from_dict(camera.to_dict())
        self.candidates = list(candidates)

    def run(self) -> None:
        from core.probe import probe_stream

        def prober(cam: Camera):
            return probe_stream(cam.rtsp_url(), cam.transport, timeout_ms=3000)

        try:
            result = check_default_credentials(
                self.camera, prober, candidates=self.candidates,
                progress=lambda d, t: self.progress.emit(d, t),
            )
        except Exception as exc:  # never kill the thread silently
            result = AuditResult(False, message=f"Credential check failed: {exc}")
        self.done.emit(result)


class CamerasPage(QWidget):
    changed = pyqtSignal()
    log_message = pyqtSignal(str)

    COLUMNS = ["Name", "Protocol", "Host", "Port", "Manufacturer", "Model", "Status"]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.cameras: list[Camera] = []
        self._probe: ProbeWorker | None = None
        self._probe_active = False
        self._audit: CredentialAuditWorker | None = None
        self._audit_active = False
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel("Cameras")
        title.setObjectName("pageTitle")
        sub = QLabel("Inventory of cameras you own or are explicitly authorized to access")
        sub.setObjectName("pageSubtitle")
        titles.addWidget(title)
        titles.addWidget(sub)
        head.addLayout(titles)
        head.addStretch(1)
        self.add_btn = QPushButton("＋ Add camera")
        self.add_btn.setObjectName("primary")
        self.add_btn.clicked.connect(self.add_camera)
        self.edit_btn = QPushButton("Edit")
        self.edit_btn.clicked.connect(self.edit_camera)
        self.test_btn = QPushButton("Test")
        self.test_btn.setToolTip("Open the stream once and report resolution and FPS")
        self.test_btn.clicked.connect(self.test_camera)
        self.audit_btn = QPushButton("Default passwords")
        self.audit_btn.setToolTip("Try a small built-in list of factory default logins on the selected camera")
        self.audit_btn.clicked.connect(self.audit_defaults)
        self.custom_audit_btn = QPushButton("Custom list…")
        self.custom_audit_btn.setToolTip("Test your own user:password list on the selected camera")
        self.custom_audit_btn.clicked.connect(self.audit_custom)
        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setObjectName("danger")
        self.delete_btn.clicked.connect(self.delete_camera)
        for b in (self.add_btn, self.edit_btn, self.test_btn, self.audit_btn,
                  self.custom_audit_btn, self.delete_btn):
            head.addWidget(b)
        root.addLayout(head)

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self.edit_camera)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        root.addWidget(self.table, 1)

        self.hint = QLabel(
            "Double-click a row to edit. Credential checks run only against the selected camera "
            "and stop at the first working login."
        )
        self.hint.setObjectName("pageSubtitle")
        root.addWidget(self.hint)
        self._update_buttons()

    def set_cameras(self, cameras: list[Camera]) -> None:
        self.cameras = cameras
        self.refresh()

    def refresh(self) -> None:
        self.table.setRowCount(len(self.cameras))
        for row, cam in enumerate(self.cameras):
            values = [
                cam.name,
                cam.protocol.upper(),
                cam.host,
                str(cam.port),
                cam.manufacturer or "—",
                cam.model or "—",
                "Enabled" if cam.enabled else "Disabled",
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 6:
                    item.setForeground(QColor(theme.SUCCESS if cam.enabled else theme.MUTED))
                self.table.setItem(row, col, item)
        self._update_buttons()

    def selected_row(self) -> int | None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return None
        return rows[0].row()

    def _selected(self) -> Camera | None:
        row = self.selected_row()
        if row is None or row >= len(self.cameras):
            return None
        return self.cameras[row]

    def _busy(self) -> bool:
        return self._probe_active or self._audit_active

    def _update_buttons(self) -> None:
        has = self.selected_row() is not None
        busy = self._busy()
        for btn in (self.edit_btn, self.delete_btn, self.test_btn,
                    self.audit_btn, self.custom_audit_btn):
            btn.setEnabled(has and not busy)

    def add_camera(self, preset: Camera | None = None) -> None:
        names = {c.name for c in self.cameras}
        dlg = CameraDialog(preset, names, self)
        if preset:
            dlg.setWindowTitle("Add discovered camera")
            dlg.name_edit.setText(self._unique_name(preset.name or "Discovered camera", names))
        if dlg.exec() == CameraDialog.DialogCode.Accepted:
            self.cameras.append(dlg.camera())
            self.refresh()
            self.changed.emit()

    @staticmethod
    def _unique_name(base: str, names: set[str]) -> str:
        if base not in names:
            return base
        i = 2
        while f"{base} ({i})" in names:
            i += 1
        return f"{base} ({i})"

    def edit_camera(self) -> None:
        cam = self._selected()
        if cam is None or self._busy():
            return
        names = {c.name for c in self.cameras if c is not cam}
        dlg = CameraDialog(cam, names, self)
        if dlg.exec() == CameraDialog.DialogCode.Accepted:
            updated = dlg.camera()
            cam.__dict__.update(updated.__dict__)
            self.refresh()
            self.changed.emit()

    def delete_camera(self) -> None:
        cam = self._selected()
        if cam is None or self._busy():
            return
        answer = QMessageBox.question(
            self, "Delete camera", f"Remove “{cam.name}” from the inventory?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.cameras.remove(cam)
            self.refresh()
            self.changed.emit()

    # ---- connection test ----
    def test_camera(self) -> None:
        cam = self._selected()
        if cam is None or self._busy():
            return
        self.log_message.emit(f"Testing {cam.name} ({cam.host}:{cam.port})…")
        self._probe_active = True
        self._update_buttons()
        worker = ProbeWorker(cam.rtsp_url(), cam.transport, self)
        worker.done.connect(lambda res, c=cam: self._on_probe_done(c, res))
        worker.finished.connect(worker.deleteLater)
        self._probe = worker
        worker.start()

    def _on_probe_done(self, cam: Camera, result) -> None:
        self._probe_active = False
        self._update_buttons()
        self.log_message.emit(f"{cam.name}: {result.message}")

    # ---- credential checks ----
    def audit_defaults(self) -> None:
        cam = self._selected()
        if cam is None or self._busy():
            return
        answer = QMessageBox.question(
            self, "Default-password check",
            f"Test {len(DEFAULT_CREDENTIALS)} common default login pairs against "
            f"“{cam.name}” ({cam.host})?\n\nUse only on cameras you own or are authorized to test.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._run_audit(cam, list(DEFAULT_CREDENTIALS))

    def audit_custom(self) -> None:
        cam = self._selected()
        if cam is None or self._busy():
            return
        text, ok = QInputDialog.getMultiLineText(
            self, "Custom credential check",
            f"One user:password pair per line, tested against “{cam.name}” only (max 50):",
            "admin:admin",
        )
        if not ok:
            return
        pairs, bad = parse_custom_credentials(text)
        if bad:
            self.log_message.emit(f"Ignored {bad} malformed line(s); expected user:password.")
        if not pairs:
            self.log_message.emit("No valid user:password pairs supplied.")
            return
        self._run_audit(cam, pairs)

    def _run_audit(self, cam: Camera, pairs: list[tuple[str, str]]) -> None:
        self.log_message.emit(f"Trying {len(pairs)} credential pair(s) on {cam.name}…")
        self._audit_active = True
        self._update_buttons()
        worker = CredentialAuditWorker(cam, pairs, self)
        worker.progress.connect(self._on_audit_progress)
        worker.done.connect(lambda res, c=cam: self._on_audit_done(c, res))
        worker.finished.connect(worker.deleteLater)
        self._audit = worker
        worker.start()

    def _on_audit_progress(self, done: int, total: int) -> None:
        self.log_message.emit(f"Trying credential {done}/{total}…")

    def _on_audit_done(self, cam: Camera, result: AuditResult) -> None:
        self._audit_active = False
        self._update_buttons()
        self.log_message.emit(f"{cam.name}: {result.message}")
        if not result.found:
            return
        shown_user = result.username or "(empty)"
        shown_pwd = result.password or "(empty)"
        apply = QMessageBox.question(
            self, "Login found",
            f"“{cam.name}” accepts:\n\n{shown_user} / {shown_pwd}\n\n"
            f"Save these credentials to the camera entry?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if apply == QMessageBox.StandardButton.Yes:
            cam.username = result.username
            cam.password = result.password
            self.refresh()
            self.changed.emit()

    def shutdown(self) -> None:
        for worker in (self._probe, self._audit):
            if worker is not None and worker.isRunning():
                worker.wait(8000)
