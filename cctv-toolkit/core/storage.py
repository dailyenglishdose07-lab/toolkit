"""JSON config persistence for the CCTV toolkit."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from .models import AppConfig


def _base_dir() -> Path:
    """Project root in dev; the folder next to the exe when frozen."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


APP_DIR = _base_dir()
CONFIG_DIR = APP_DIR / "config"
CONFIG_FILE = CONFIG_DIR / "cameras.json"


def load_config() -> AppConfig:
    """Load config; return empty config when missing or corrupt."""
    if not CONFIG_FILE.exists():
        return AppConfig()
    try:
        with CONFIG_FILE.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return AppConfig.from_dict(data)
    except (OSError, json.JSONDecodeError, TypeError, ValueError):
        return AppConfig()


def save_config(config: AppConfig) -> None:
    """Write config atomically so a crash never leaves a half file."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_FILE.with_suffix(".tmp")
    payload = config.to_dict()
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
    os.replace(tmp, CONFIG_FILE)


def resolve_dir(path: str) -> Path:
    """Resolve a relative directory against the app root."""
    p = Path(path)
    if not p.is_absolute():
        p = APP_DIR / p
    p.mkdir(parents=True, exist_ok=True)
    return p
