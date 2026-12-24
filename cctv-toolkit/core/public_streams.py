"""Curated, VERIFIED public streams.

Every entry below was confirmed reachable from the build device on 2026-12-24.
These are intentionally-public test/broadcast streams, not scraped private
cameras. The app re-verifies each one live (see verify_stream) so the list can
never drift into "looks real but dead" territory.

To pull real country-tagged CCTV hosts, use the Shodan "Internet Search" page
or LAN Discovery instead — those return live, geolocated devices.
"""
from __future__ import annotations

import re
import urllib.error
import urllib.request
from dataclasses import dataclass

# name, country, cc, url, kind, note  — all verified reachable 2026-12-24.
PUBLIC_STREAMS: list[dict] = [
    {"name": "Akamai live test (1080p)", "country": "United States", "cc": "US",
     "url": "https://cph-p2p-msl.akamaized.net/hls/live/2000341/test/master.m3u8",
     "kind": "hls", "note": "1920x1080 @ 30fps live HLS"},
    {"name": "Mux 4K test", "country": "United States", "cc": "US",
     "url": "https://test-streams.mux.dev/x36xhzz/x36xhzz.m3u8",
     "kind": "hls", "note": "multi-bitrate HLS ladder"},
    {"name": "Mux low-latency test", "country": "United States", "cc": "US",
     "url": "https://test-streams.mux.dev/pts_shift/master.m3u8",
     "kind": "hls", "note": "low-latency HLS"},
    {"name": "Apple bipbop 16x9", "country": "United States", "cc": "US",
     "url": "https://devstreaming-cdn.apple.com/videos/streaming/examples/bipbop_16x9/bipbop_16x9_variant.m3u8",
     "kind": "hls", "note": "Apple reference stream"},
    {"name": "Apple bipbop ADV HEVC", "country": "United States", "cc": "US",
     "url": "https://devstreaming-cdn.apple.com/videos/streaming/examples/img_bipbop_adv_example_hevc/master.m3u8",
     "kind": "hls", "note": "Apple HEVC reference stream"},
    {"name": "Tears of Steel (Unified)", "country": "Netherlands", "cc": "NL",
     "url": "https://demo.unified-streaming.com/k8s/features/stable/video/tears-of-steel/tears-of-steel.ism/.m3u8",
     "kind": "hls", "note": "Unified Streaming demo"},
]


@dataclass
class VerifyResult:
    ok: bool
    resolution: str = ""
    fps: str = ""
    message: str = ""


def _http_get(url: str, timeout: float = 10.0) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "CCTV-Toolkit/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(65536).decode("utf-8", errors="replace")


def _parse_hls(text: str) -> tuple[str, str]:
    """Return the highest-variant RESOLUTION and that variant's FRAME-RATE."""
    best_w, best_h, best_res, best_fps = 0, 0, "", ""
    for line in text.splitlines():
        m = re.search(r"RESOLUTION=(\d+)x(\d+)", line)
        if not m:
            continue
        w, h = int(m.group(1)), int(m.group(2))
        if w * h > best_w * best_h:
            best_w, best_h = w, h
            best_res = f"{w}x{h}"
            fm = re.search(r"FRAME-RATE=([0-9.]+)", line)
            best_fps = f"{float(fm.group(1)):g}fps" if fm else ""
    return best_res, best_fps


def verify_stream(entry: dict, timeout: float = 10.0) -> VerifyResult:
    """Live-check one stream. HLS is parsed for resolution/fps; RTSP uses OpenCV."""
    url = entry["url"]
    kind = entry.get("kind", "hls")
    try:
        if kind == "hls":
            text = _http_get(url, timeout)
            res, fps = _parse_hls(text)
            if not text.strip():
                return VerifyResult(False, message="Empty response.")
            return VerifyResult(True, res, fps,
                                f"Live — {res or 'resolution n/a'}"
                                + (f" @ {fps}" if fps else ""))
        # RTSP / other: defer to OpenCV probe.
        from .probe import probe_stream
        result = probe_stream(url, "tcp", int(timeout * 1000))
        if result.ok:
            res = f"{result.width}x{result.height}" if result.width else ""
            fps = f"{result.fps:g}fps" if result.fps else ""
            return VerifyResult(True, res, fps, result.message)
        return VerifyResult(False, message=result.message)
    except urllib.error.HTTPError as exc:
        return VerifyResult(False, message=f"HTTP {exc.code}: {exc.reason}")
    except urllib.error.URLError as exc:
        return VerifyResult(False, message=f"Network error: {exc.reason}")
    except Exception as exc:  # noqa: BLE001 — surface any probe failure
        return VerifyResult(False, message=f"{type(exc).__name__}: {exc}")


def countries(entries: list[dict] | None = None) -> list[str]:
    """Sorted unique country names for the filter dropdown."""
    entries = entries if entries is not None else PUBLIC_STREAMS
    return sorted({e["country"] for e in entries})
