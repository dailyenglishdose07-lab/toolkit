"""Data models for cameras and application settings."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any
from urllib.parse import quote, urlsplit, urlunsplit


@dataclass
class Camera:
    """A camera the user owns or is authorized to monitor."""
    name: str
    host: str
    port: int = 554
    username: str = ""
    password: str = ""
    stream_path: str = "/stream1"
    transport: str = "tcp"          # tcp | udp
    protocol: str = "rtsp"          # rtsp | http
    manufacturer: str = ""
    model: str = ""
    notes: str = ""
    enabled: bool = True

    def rtsp_url(self) -> str:
        """Build a stream URL with credentials encoded.

        If the user pasted a complete URL into ``host``, it is used verbatim
        so hand-crafted URLs (tokens, query strings) stay untouched.
        """
        host = self.host.strip()
        if "://" in host:
            return host
        scheme = "rtsp" if self.protocol == "rtsp" else "http"
        user = quote(self.username, safe="") if self.username else ""
        pwd = quote(self.password, safe="") if self.password else ""
        cred = f"{user}:{pwd}@" if (user or pwd) else ""
        path = self.stream_path or ""
        if not path.startswith("/"):
            path = "/" + path
        query = "?tcp" if (self.transport == "tcp" and scheme == "rtsp" and "?" not in path) else ""
        return f"{scheme}://{cred}{host}:{self.port}{path}{query}"

    def masked_url(self) -> str:
        if self.password:
            return self.rtsp_url().replace(quote(self.password, safe=""), "••••")
        return self.rtsp_url()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Camera":
        allowed = {f for f in cls.__dataclass_fields__}  # type: ignore[attr-defined]
        return cls(**{k: v for k, v in data.items() if k in allowed})


@dataclass
class AppSettings:
    snapshot_dir: str = "snapshots"
    recording_dir: str = "recordings"
    grid_cols: int = 2
    grid_rows: int = 2
    discovery_timeout: float = 3.0
    reconnect_delay: float = 5.0
    remember_passwords: bool = True
    shodan_api_key: str = ""


@dataclass
class AppConfig:
    cameras: list[Camera] = field(default_factory=list)
    settings: AppSettings = field(default_factory=AppSettings)

    def to_dict(self) -> dict[str, Any]:
        return {
            "cameras": [c.to_dict() for c in self.cameras],
            "settings": asdict(self.settings),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        cams = [Camera.from_dict(c) for c in data.get("cameras", [])]
        raw = data.get("settings", {})
        allowed = set(AppSettings.__dataclass_fields__)  # type: ignore[attr-defined]
        st = AppSettings(**{k: v for k, v in raw.items() if k in allowed})
        return cls(cameras=cams, settings=st)
