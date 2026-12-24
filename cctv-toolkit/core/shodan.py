"""Optional Shodan search for cameras exposed on the public internet.

Uses the official Shodan REST API with the user's own API key (stdlib only).
No scanning is performed by this app: it reads the public index and lets the
user pick which hosts to add to their authorized inventory.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable

API_BASE = "https://api.shodan.io/shodan/host/search"
MAX_LIMIT = 100


def _http_get_json(url: str, timeout: float = 20.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": "CCTV-Toolkit/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            message = json.loads(body).get("error") or body
        except json.JSONDecodeError:
            message = body or exc.reason
        raise RuntimeError(f"Shodan API error {exc.code}: {message}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"Network error: {exc.reason}") from exc
    except json.JSONDecodeError as exc:
        raise RuntimeError("Shodan returned a non-JSON response.") from exc


def parse_matches(payload: dict[str, Any]) -> tuple[int, list[dict[str, Any]]]:
    """Normalize Shodan 'host/search' matches for the UI table."""
    total = int(payload.get("total") or 0)
    rows: list[dict[str, Any]] = []
    for m in payload.get("matches") or []:
        if not isinstance(m, dict):
            continue
        ip = str(m.get("ip_str") or "").strip()
        if not ip:
            continue
        location = m.get("location") or {}
        data = str(m.get("data") or "")
        banner = " ".join(data.split())
        rows.append({
            "ip": ip,
            "port": int(m.get("port") or 0),
            "country": str(location.get("country_name") or "—"),
            "org": str(m.get("org") or "—"),
            "product": str(m.get("product") or ""),
            "banner": banner[:300],
            "timestamp": str(m.get("timestamp") or ""),
        })
    return total, rows


def search_exposed(api_key: str, query: str, limit: int = 25,
                   page: int = 1, fetch: Callable[[str, float], dict] | None = None
                   ) -> dict[str, Any]:
    """Run one Shodan host search. Returns {'total': int, 'matches': [...]}."""
    api_key = api_key.strip()
    query = query.strip()
    if not api_key:
        raise ValueError("Shodan API key is empty. Add it in Settings.")
    if not query:
        raise ValueError("Enter a Shodan query (for example: product:Hikvision port:554).")
    limit = max(1, min(int(limit), MAX_LIMIT))
    page = max(1, int(page))
    params = urllib.parse.urlencode({
        "key": api_key, "query": query, "page": page, "minify": "true",
    })
    url = f"{API_BASE}?{params}"
    getter = fetch or _http_get_json
    payload = getter(url, 20.0)
    total, rows = parse_matches(payload)
    return {"total": total, "matches": rows[:limit]}
