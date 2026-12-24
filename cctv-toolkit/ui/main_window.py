"""Main window: sidebar navigation + stacked pages."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QButtonGroup, QHBoxLayout, QLabel, QMainWindow, QPushButton,
    QStackedWidget, QStatusBar, QVBoxLayout, QWidget,
)

from core.models import AppConfig
from core.storage import load_config, save_config
from core import storage
from . import theme
from .cameras_page import CamerasPage
from .dashboard_page import DashboardPage
from .discovery_page import DiscoveryPage
from .internet_page import InternetPage
from .public_streams_page import PublicStreamsPage
from .settings_page import SettingsPage


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.config = load_config()
        self.setWindowTitle("CCTV Toolkit — Authorized Camera Console")
        self.resize(1240, 780)
        self.setMinimumSize(1000, 640)
        self._build()
        self._load_data()

    def _build(self) -> None:
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(0, 0, 0, 12)
        side.setSpacing(2)
        brand = QLabel("CCTV Toolkit")
        brand.setObjectName("brand")
        brand_sub = QLabel("Authorized camera console")
        brand_sub.setObjectName("brandSub")
        side.addWidget(brand)
        side.addWidget(brand_sub)

        self.stack = QStackedWidget()
        self.dashboard_page = DashboardPage()
        self.cameras_page = CamerasPage()
        self.discovery_page = DiscoveryPage()
        self.internet_page = InternetPage()
        self.public_streams_page = PublicStreamsPage()
        self.settings_page = SettingsPage()
        for page in (self.dashboard_page, self.cameras_page,
                     self.discovery_page, self.internet_page,
                     self.public_streams_page, self.settings_page):
            self.stack.addWidget(page)

        group = QButtonGroup(self)
        group.setExclusive(True)
        nav_items = [
            ("▦", "Dashboard"), ("▤", "Cameras"),
            ("◎", "LAN Discovery"), ("◉", "Public Streams"),
            ("⊕", "Internet Search"), ("⚙", "Settings"),
        ]
        for idx, (icon, text) in enumerate(nav_items):
            btn = QPushButton(f"  {icon}   {text}")
            btn.setObjectName("navButton")
            btn.setCheckable(True)
            if idx == 0:
                btn.setChecked(True)
            group.addButton(btn, idx)
            side.addWidget(btn)
        group.idClicked.connect(self.stack.setCurrentIndex)

        side.addStretch(1)
        footer = QLabel("Use only on cameras you own\nor are authorized to access.")
        footer.setObjectName("brandSub")
        footer.setAlignment(Qt.AlignmentFlag.AlignLeft)
        side.addWidget(footer)
        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)

        bar = QStatusBar()
        bar.setStyleSheet(
            f"QStatusBar {{ background: {theme.PANEL}; color: {theme.MUTED}; "
            f"border-top: 1px solid {theme.BORDER}; }}"
        )
        self.setStatusBar(bar)
        self._connect()

    def _connect(self) -> None:
        self.cameras_page.changed.connect(self._on_cameras_changed)
        self.cameras_page.log_message.connect(self._log)
        self.dashboard_page.log_message.connect(self._log)
        self.discovery_page.log_message.connect(self._log)
        self.discovery_page.camera_to_add.connect(self.cameras_page.add_camera)
        self.internet_page.camera_to_add.connect(self.cameras_page.add_camera)
        self.internet_page.log_message.connect(self._log)
        self.public_streams_page.camera_to_add.connect(self.cameras_page.add_camera)
        self.public_streams_page.log_message.connect(self._log)
        self.settings_page.saved.connect(self._on_settings_saved)
        self.settings_page.log_message.connect(self._log)

    def _load_data(self) -> None:
        self.cameras_page.set_cameras(self.config.cameras)
        self.dashboard_page.set_data(self.config.cameras, self.config.settings)
        self.discovery_page.timeout = self.config.settings.discovery_timeout
        self.internet_page.set_api_key(self.config.settings.shodan_api_key)
        self.settings_page.set_settings(self.config.settings)

    def _on_cameras_changed(self) -> None:
        self.config.cameras = self.cameras_page.cameras
        self._save()
        self.dashboard_page.set_data(self.config.cameras, self.config.settings)
        self.statusBar().showMessage("Cameras updated and saved.", 4000)

    def _on_settings_saved(self, settings) -> None:
        self.config.settings = settings
        self.discovery_page.timeout = settings.discovery_timeout
        self.internet_page.set_api_key(settings.shodan_api_key)
        self.dashboard_page.set_data(self.config.cameras, self.config.settings)
        self._save()

    def _save(self) -> None:
        self.config.cameras = self.cameras_page.cameras
        data = self.config.to_dict()
        if not self.config.settings.remember_passwords:
            for cam in data.get("cameras", []):
                cam["password"] = ""
            data["settings"]["shodan_api_key"] = ""
        try:
            save_config(AppConfig.from_dict(data))
        except OSError as exc:
            self._log(f"Failed to save config: {exc}")
            return

    def _log(self, message: str) -> None:
        self.statusBar().showMessage(message, 6000)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.dashboard_page.shutdown()
        self.cameras_page.shutdown()
        self.discovery_page.shutdown()
        self.internet_page.shutdown()
        self.public_streams_page.shutdown()
        self._save()
        super().closeEvent(event)
