"""Application settings page."""
from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from core.models import AppSettings
from . import theme


class SettingsPage(QWidget):
    saved = pyqtSignal(object)
    log_message = pyqtSignal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)
        title = QLabel("Settings")
        title.setObjectName("pageTitle")
        sub = QLabel("Storage paths, dashboard layout, and connection behaviour")
        sub.setObjectName("pageSubtitle")
        root.addWidget(title)
        root.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)
        form.setContentsMargins(0, 10, 0, 0)

        self.snapshot_edit = QLineEdit()
        snap_btn = QPushButton("Browse…")
        snap_btn.clicked.connect(lambda: self._browse(self.snapshot_edit))
        form.addRow("Snapshot folder", self._row(self.snapshot_edit, snap_btn))

        self.record_edit = QLineEdit()
        rec_btn = QPushButton("Browse…")
        rec_btn.clicked.connect(lambda: self._browse(self.record_edit))
        form.addRow("Recording folder", self._row(self.record_edit, rec_btn))

        self.cols_spin = QSpinBox()
        self.cols_spin.setRange(1, 6)
        self.rows_spin = QSpinBox()
        self.rows_spin.setRange(1, 6)
        grid_row = QHBoxLayout()
        grid_row.addWidget(QLabel("Columns"))
        grid_row.addWidget(self.cols_spin)
        grid_row.addSpacing(12)
        grid_row.addWidget(QLabel("Rows"))
        grid_row.addWidget(self.rows_spin)
        grid_row.addStretch(1)
        form.addRow("Dashboard grid", grid_row)

        self.reconnect_spin = QSpinBox()
        self.reconnect_spin.setRange(1, 120)
        self.reconnect_spin.setSuffix(" s")
        form.addRow("Reconnect delay", self.reconnect_spin)

        self.discovery_spin = QSpinBox()
        self.discovery_spin.setRange(1, 30)
        self.discovery_spin.setSuffix(" s")
        form.addRow("ONVIF discovery timeout", self.discovery_spin)

        self.shodan_edit = QLineEdit()
        self.shodan_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.shodan_edit.setPlaceholderText("Optional — enables Internet Search (Shodan)")
        form.addRow("Shodan API key", self.shodan_edit)

        self.remember_check = QCheckBox("Remember camera passwords in cameras.json")
        form.addRow("", self.remember_check)

        root.addLayout(form)

        btn_row = QHBoxLayout()
        self.save_btn = QPushButton("Save settings")
        self.save_btn.setObjectName("primary")
        self.save_btn.clicked.connect(self._save)
        btn_row.addWidget(self.save_btn)
        btn_row.addStretch(1)
        root.addLayout(btn_row)

        note = QLabel(
            "Note: passwords are stored in plain text in config/cameras.json when "
            "“Remember” is enabled. Disable it on shared machines."
        )
        note.setWordWrap(True)
        note.setObjectName("pageSubtitle")
        root.addWidget(note)
        root.addStretch(1)

    @staticmethod
    def _row(*widgets) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        for widget in widgets:
            lay.addWidget(widget, 1 if isinstance(widget, QLineEdit) else 0)
        return w

    def _browse(self, edit: QLineEdit) -> None:
        chosen = QFileDialog.getExistingDirectory(self, "Choose folder", edit.text() or ".")
        if chosen:
            edit.setText(chosen)

    def set_settings(self, settings: AppSettings) -> None:
        self.snapshot_edit.setText(settings.snapshot_dir)
        self.record_edit.setText(settings.recording_dir)
        self.cols_spin.setValue(settings.grid_cols)
        self.rows_spin.setValue(settings.grid_rows)
        self.reconnect_spin.setValue(int(settings.reconnect_delay))
        self.discovery_spin.setValue(int(settings.discovery_timeout))
        self.remember_check.setChecked(settings.remember_passwords)
        self.shodan_edit.setText(settings.shodan_api_key)

    def _save(self) -> None:
        settings = AppSettings(
            snapshot_dir=self.snapshot_edit.text().strip() or "snapshots",
            recording_dir=self.record_edit.text().strip() or "recordings",
            grid_cols=self.cols_spin.value(),
            grid_rows=self.rows_spin.value(),
            discovery_timeout=float(self.discovery_spin.value()),
            reconnect_delay=float(self.reconnect_spin.value()),
            remember_passwords=self.remember_check.isChecked(),
            shodan_api_key=self.shodan_edit.text().strip(),
        )
        self.saved.emit(settings)
        self.log_message.emit("Settings saved.")
