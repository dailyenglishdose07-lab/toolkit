"""Internet search page: finds exposed cameras via the Shodan public index."""
from __future__ import annotations

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QPushButton, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core import shodan
from core.models import Camera


class SearchWorker(QThread):
    done = pyqtSignal(object)

    def __init__(self, api_key: str, query: str, limit: int, parent=None) -> None:
        super().__init__(parent)
        self.api_key = api_key
        self.query = query
        self.limit = limit

    def run(self) -> None:
        try:
            result = shodan.search_exposed(self.api_key, self.query, self.limit)
        except (ValueError, RuntimeError) as exc:
            result = {"error": str(exc)}
        self.done.emit(result)


class InternetPage(QWidget):
    camera_to_add = pyqtSignal(object)
    log_message = pyqtSignal(str)

    COLUMNS = ["IP", "Port", "Country", "Organization", "Banner"]

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._worker: SearchWorker | None = None
        self._search_active = False
        self._rows: list[dict] = []
        self.api_key = ""
        self._build()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(12)

        title = QLabel("Internet Search")
        title.setObjectName("pageTitle")
        sub = QLabel(
            "Queries the public Shodan index for cameras reachable on the internet. "
            "Requires your own free Shodan API key (Settings page). The app does not "
            "scan hosts itself — it only reads the public index and lets you pick."
        )
        sub.setObjectName("pageSubtitle")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        bar = QHBoxLayout()
        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText(
            'Shodan query, e.g. product:Hikvision port:554  —  filter by country: '
            'country:DE port:554  —  exclude one: -country:AE port:554'
        )
        self.search_btn = QPushButton("Search")
        self.search_btn.setObjectName("primary")
        self.search_btn.clicked.connect(self.search)
        self.add_btn = QPushButton("＋ Add selected to cameras")
        self.add_btn.clicked.connect(self.add_selected)
        bar.addWidget(self.query_edit, 1)
        bar.addWidget(QLabel("Limit"))
        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(1, 100)
        self.limit_spin.setValue(25)
        bar.addWidget(self.limit_spin)
        bar.addWidget(self.search_btn)
        bar.addWidget(self.add_btn)
        root.addLayout(bar)

        self.status = QLabel("Idle. Add a Shodan API key in Settings first.")
        self.status.setObjectName("pageSubtitle")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        self.table = QTableWidget(0, len(self.COLUMNS))
        self.table.setHorizontalHeaderLabels(self.COLUMNS)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(self.add_selected)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, 1)
        self._update_buttons()

    def set_api_key(self, key: str) -> None:
        self.api_key = key.strip()
        if self.api_key:
            self.status.setText("Shodan key configured. Enter a query and search.")

    def search(self) -> None:
        if self._search_active:
            return
        api_key = self.api_key
        query = self.query_edit.text().strip()
        if not api_key:
            self.status.setText("No Shodan API key set. Open Settings and add it first.")
            self.log_message.emit("Shodan API key missing — Settings page.")
            return
        if not query:
            self.status.setText("Enter a search query first.")
            return
        self._search_active = True
        self._update_buttons()
        self.status.setText("Searching the public Shodan index…")
        worker = SearchWorker(api_key, query, self.limit_spin.value(), self)
        worker.done.connect(self._on_search_done)
        worker.finished.connect(worker.deleteLater)
        self._worker = worker
        worker.start()

    def _update_buttons(self) -> None:
        self.search_btn.setEnabled(not self._search_active)
        self.add_btn.setEnabled(self._has_selection() and not self._search_active)

    def _has_selection(self) -> bool:
        return bool(self.table.selectionModel() and self.table.selectionModel().selectedRows())

    def _on_search_done(self, result: dict) -> None:
        self._search_active = False
        if "error" in result:
            self.status.setText(f"Search failed: {result['error']}")
            self.log_message.emit(f"Shodan search failed: {result['error']}")
            self.table.setRowCount(0)
            self._rows = []
            self._update_buttons()
            return
        rows = result.get("matches", [])
        total = result.get("total", len(rows))
        self._rows = rows
        self.table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            values = [row["ip"], str(row["port"]), row["country"],
                      row["org"], row["banner"][:160]]
            for c, value in enumerate(values):
                self.table.setItem(r, c, QTableWidgetItem(value))
        self.status.setText(
            f"{total} host{'s' if total != 1 else ''} indexed; showing {len(rows)}."
        )
        self.log_message.emit(f"Shodan search returned {len(rows)} row(s).")
        self._update_buttons()

    def add_selected(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            return
        row = self._rows[rows[0].row()]
        port = row["port"] if 1 <= row["port"] <= 65535 else 554
        cam = Camera(
            name=f"{row['ip']} ({row['port']})",
            host=row["ip"],
            port=port,
            stream_path="/",
            manufacturer=row.get("product", ""),
            notes=f"Shodan: {row.get('banner', '')[:200]}",
        )
        self.camera_to_add.emit(cam)

    def shutdown(self) -> None:
        if self._worker and self._worker.isRunning():
            self._worker.wait(25000)
