"""Background RTSP frame grabber built on QThread + OpenCV."""
from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from pathlib import Path

import cv2
from PyQt6.QtCore import QThread, pyqtSignal

from .models import Camera


def _open_capture(url: str, transport: str) -> cv2.VideoCapture:
    opts = f"rtsp_transport;{transport}|stimeout;5000000"
    if "://" in url and url.startswith("rtsp"):
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = opts
    return cv2.VideoCapture(url, cv2.CAP_FFMPEG)


class StreamWorker(QThread):
    """Grabs frames from one camera and emits them at a capped rate."""

    frame_ready = pyqtSignal(object)   # numpy BGR frame
    status_changed = pyqtSignal(str)   # "connecting" | "live" | "offline" | "stopped"
    error_occurred = pyqtSignal(str)

    def __init__(self, camera: Camera, snapshot_dir: Path, recording_dir: Path,
                 max_fps: float = 15.0, reconnect_delay: float = 5.0,
                 parent=None) -> None:
        super().__init__(parent)
        self.camera = camera
        self.snapshot_dir = snapshot_dir
        self.recording_dir = recording_dir
        self.max_fps = max_fps
        self.reconnect_delay = reconnect_delay
        self._stop = threading.Event()
        self._recording = threading.Event()
        self._snapshot = threading.Event()
        self._writer: cv2.VideoWriter | None = None
        self._record_path: Path | None = None
        self._last_frame = None

    # ---- public controls (thread-safe) ----
    def stop(self) -> None:
        self._stop.set()

    def set_recording(self, on: bool) -> None:
        if on:
            self._recording.set()
        else:
            self._recording.clear()

    def request_snapshot(self) -> None:
        self._snapshot.set()

    def is_recording(self) -> bool:
        return self._recording.is_set()

    # ---- thread body ----
    def run(self) -> None:
        while not self._stop.is_set():
            self.status_changed.emit("connecting")
            cap = _open_capture(self.camera.rtsp_url(), self.camera.transport)
            if not cap.isOpened():
                cap.release()
                self.status_changed.emit("offline")
                self.error_occurred.emit(f"{self.camera.name}: cannot open stream")
                self._wait_reconnect()
                continue

            self.status_changed.emit("live")
            self._pump(cap)
            cap.release()
            self._close_writer()
            if not self._stop.is_set():
                self.status_changed.emit("offline")
                self._wait_reconnect()
        self._close_writer()
        self.status_changed.emit("stopped")

    def _wait_reconnect(self) -> None:
        end = time.monotonic() + self.reconnect_delay
        while time.monotonic() < end and not self._stop.is_set():
            time.sleep(0.1)

    def _pump(self, cap: cv2.VideoCapture) -> None:
        min_interval = 1.0 / self.max_fps if self.max_fps > 0 else 0.0
        next_emit = 0.0
        while not self._stop.is_set():
            ok, frame = cap.read()
            if not ok or frame is None:
                return
            now = time.monotonic()
            if now >= next_emit:
                self._last_frame = frame
                self._handle_snapshot(frame)
                self._handle_recording(frame)
                self.frame_ready.emit(frame)
                next_emit = now + min_interval
            elif self._recording.is_set():
                self._write_frame(frame)

    def _handle_snapshot(self, frame) -> None:
        if not self._snapshot.is_set():
            return
        self._snapshot.clear()
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in self.camera.name)
        path = self.snapshot_dir / f"{safe}_{stamp}.jpg"
        if cv2.imwrite(str(path), frame):
            self.error_occurred.emit(f"Snapshot saved: {path}")
        else:
            self.error_occurred.emit(f"Snapshot failed: {path}")

    def _handle_recording(self, frame) -> None:
        if self._recording.is_set():
            if self._writer is None:
                self._open_writer(frame)
            self._write_frame(frame)
        elif self._writer is not None:
            self._close_writer()

    def _open_writer(self, frame) -> None:
        h, w = frame.shape[:2]
        self.recording_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in self.camera.name)
        self._record_path = self.recording_dir / f"{safe}_{stamp}.mp4"
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        fps = self.max_fps if self.max_fps > 0 else 15.0
        self._writer = cv2.VideoWriter(str(self._record_path), fourcc, fps, (w, h))
        if not self._writer.isOpened():
            self.error_occurred.emit(f"Recording failed to start: {self._record_path}")
            self._writer = None
            self._record_path = None

    def _write_frame(self, frame) -> None:
        if self._writer is not None:
            self._writer.write(frame)

    def _close_writer(self) -> None:
        if self._writer is not None:
            self._writer.release()
            self._writer = None
            if self._record_path is not None:
                self.error_occurred.emit(f"Recording saved: {self._record_path}")
            self._record_path = None
