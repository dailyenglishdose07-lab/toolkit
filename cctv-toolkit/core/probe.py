"""Stream reachability probe used by the 'Test' button in the camera editor."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class ProbeResult:
    ok: bool
    width: int = 0
    height: int = 0
    fps: float = 0.0
    message: str = ""


def probe_stream(url: str, transport: str = "tcp", timeout_ms: int = 5000) -> ProbeResult:
    """Open the stream, read one frame, return resolution info or an error."""
    try:
        import cv2
    except ImportError:
        return ProbeResult(False, message="OpenCV is not installed (pip install opencv-python).")

    if url.startswith("rtsp"):
        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
            f"rtsp_transport;{transport}|stimeout;{timeout_ms * 1000}"
        )
    cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG)
    try:
        if not cap.isOpened():
            return ProbeResult(False, message="Could not open stream (host, port, path or credentials).")
        ok, frame = cap.read()
        if not ok or frame is None:
            return ProbeResult(False, message="Connected, but no video frame was returned.")
        h, w = frame.shape[:2]
        fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
        return ProbeResult(True, w, h, fps, f"Stream OK — {w}x{h} @ {fps:.1f} fps")
    finally:
        cap.release()
