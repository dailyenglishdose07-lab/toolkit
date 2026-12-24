"""LAN discovery for ONVIF/RTSP cameras on the local network only."""
from __future__ import annotations

import ipaddress
import re
import socket
import threading
import uuid
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

WS_DISCOVERY_ADDR = ("239.255.255.250", 3702)

PROBE_TEMPLATE = """<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
 xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
 xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
 xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
 <e:Header>
  <w:MessageID>uuid:{msg_id}</w:MessageID>
  <w:To e:mustUnderstand="true">urn:schemas-xmlsoap-org:ws:2005:04:discovery</w:To>
  <w:Action e:mustUnderstand="true">http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</w:Action>
 </e:Header>
 <e:Body>
  <d:Probe><d:Types>dn:NetworkVideoTransmitter</d:Types></d:Probe>
 </e:Body>
</e:Envelope>"""


@dataclass
class DiscoveredDevice:
    address: str
    endpoint: str = ""
    types: str = ""
    scopes: str = ""
    xaddrs: str = ""


def local_ipv4() -> str | None:
    """Primary local IPv4 address (no packet is sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
    except OSError:
        return None


def local_prefix() -> str | None:
    ip = local_ipv4()
    if not ip or ip.startswith("127."):
        return None
    parts = ip.split(".")
    return ".".join(parts[:3])


def ws_discover(timeout: float = 3.0) -> list[DiscoveredDevice]:
    """Send a WS-Discovery Probe and collect ONVIF responses."""
    found: dict[str, DiscoveredDevice] = {}
    msg_id = uuid.uuid4()
    probe = PROBE_TEMPLATE.format(msg_id=msg_id).encode("utf-8")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        sock.settimeout(timeout)
        sock.sendto(probe, WS_DISCOVERY_ADDR)
    except OSError:
        return list(found.values())

    try:
        while True:
            try:
                data, addr = sock.recvfrom(65507)
            except socket.timeout:
                break
            except OSError:
                break
            dev = _parse_probe_match(data, addr[0])
            if dev and dev.address not in found:
                found[dev.address] = dev
    finally:
        sock.close()
    return list(found.values())


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _parse_probe_match(data: bytes, source: str) -> DiscoveredDevice | None:
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        return None
    info: dict[str, str] = {}
    for el in root.iter():
        name = _local(el.tag)
        if name in ("Address", "XAddrs", "Types", "Scopes") and el.text:
            info.setdefault(name, el.text.strip())
    if not info.get("XAddrs"):
        return None
    return DiscoveredDevice(
        address=source,
        endpoint=info.get("Address", ""),
        types=info.get("Types", ""),
        scopes=info.get("Scopes", ""),
        xaddrs=info.get("XAddrs", ""),
    )


def probe_port(host: str, port: int = 554, timeout: float = 0.4) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            return s.connect_ex((host, port)) == 0
    except OSError:
        return False


def scan_local_rtsp(prefix: str | None = None, port: int = 554,
                    timeout: float = 0.4, progress=None) -> list[str]:
    """Check hosts 1-254 in the local /24 for an open RTSP port."""
    prefix = prefix or local_prefix()
    if not prefix:
        return []
    try:
        network = ipaddress.ip_network(f"{prefix}.0/24", strict=False)
    except ValueError:
        return []
    hosts = [str(ip) for ip in network.hosts()]
    open_hosts: list[str] = []
    lock = threading.Lock()
    done = 0

    def check(ip: str) -> None:
        nonlocal done
        ok = probe_port(ip, port, timeout)
        with lock:
            if ok:
                open_hosts.append(ip)
            done += 1
            if progress:
                progress(done, len(hosts))

    with ThreadPoolExecutor(max_workers=128) as pool:
        list(pool.map(check, hosts))
    return sorted(open_hosts, key=lambda x: tuple(int(p) for p in x.split(".")))


def scope_hint(dev: DiscoveredDevice) -> dict[str, str]:
    """Pull name/hardware hints out of ONVIF scopes when present."""
    out: dict[str, str] = {}
    for part in dev.scopes.split():
        m = re.match(r"onvif://www\.onvif\.org/(name|hardware|location)/(.+)", part)
        if m:
            out[m.group(1)] = m.group(2).replace("_", " ")
    return out
