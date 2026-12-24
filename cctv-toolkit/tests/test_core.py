"""Pure-Python unit tests for URL building, config persistence, and WS-Discovery parsing."""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import audit, discovery, public_streams, shodan, storage
from core.models import AppConfig, AppSettings, Camera

SAMPLE_MATCH = b"""<?xml version="1.0" encoding="UTF-8"?>
<e:Envelope xmlns:e="http://www.w3.org/2003/05/soap-envelope"
 xmlns:w="http://schemas.xmlsoap.org/ws/2004/08/addressing"
 xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
 xmlns:dn="http://www.onvif.org/ver10/network/wsdl">
 <e:Header>
  <w:RelatesTo>urn:uuid:1234</w:RelatesTo>
 </e:Header>
 <e:Body>
  <d:ProbeMatches>
   <d:ProbeMatch>
    <w:EndpointReference><w:Address>urn:uuid:cam-1</w:Address></w:EndpointReference>
    <d:Types>dn:NetworkVideoTransmitter</d:Types>
    <d:Scopes>onvif://www.onvif.org/name/Front_Door onvif://www.onvif.org/hardware/Hikvision</d:Scopes>
    <d:XAddrs>http://192.168.1.50/onvif/device_service</d:XAddrs>
   </d:ProbeMatch>
  </d:ProbeMatches>
 </e:Body>
</e:Envelope>"""


class CameraUrlTests(unittest.TestCase):
    def test_basic_tcp_url_encodes_credentials(self):
        cam = Camera(name="A", host="192.168.1.50", port=554, username="admin",
                     password="p@ss word", stream_path="/Streaming/Channels/101")
        self.assertEqual(
            cam.rtsp_url(),
            "rtsp://admin:p%40ss%20word@192.168.1.50:554/Streaming/Channels/101?tcp",
        )

    def test_udp_has_no_query(self):
        cam = Camera(name="A", host="192.168.1.50", transport="udp")
        self.assertEqual(cam.rtsp_url(), "rtsp://192.168.1.50:554/stream1")

    def test_http_protocol(self):
        cam = Camera(name="A", host="10.0.0.2", port=8080, protocol="http",
                     stream_path="video", transport="tcp")
        self.assertEqual(cam.rtsp_url(), "http://10.0.0.2:8080/video")

    def test_full_url_passthrough(self):
        url = "rtsp://admin:tok@10.0.0.9:554/stream?token=abc"
        cam = Camera(name="A", host=url)
        self.assertEqual(cam.rtsp_url(), url)

    def test_masked_hides_password(self):
        cam = Camera(name="A", host="10.0.0.9", username="admin", password="secret")
        self.assertNotIn("secret", cam.masked_url())

    def test_dict_roundtrip_ignores_unknown_keys(self):
        cam = Camera(name="A", host="10.0.0.9")
        data = cam.to_dict()
        data["bogus"] = 1
        self.assertEqual(Camera.from_dict(data), cam)


class StorageTests(unittest.TestCase):
    def test_roundtrip_and_atomic_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_dir, old_file = storage.CONFIG_DIR, storage.CONFIG_FILE
            try:
                storage.CONFIG_DIR = Path(tmp)
                storage.CONFIG_FILE = Path(tmp) / "cameras.json"
                cfg = AppConfig(
                    cameras=[Camera(name="Cam", host="192.168.1.10", enabled=False)],
                    settings=AppSettings(grid_cols=3, grid_rows=1, remember_passwords=False),
                )
                storage.save_config(cfg)
                loaded = storage.load_config()
            finally:
                storage.CONFIG_DIR, storage.CONFIG_FILE = old_dir, old_file
        self.assertEqual(len(loaded.cameras), 1)
        self.assertEqual(loaded.cameras[0].name, "Cam")
        self.assertFalse(loaded.cameras[0].enabled)
        self.assertEqual(loaded.settings.grid_cols, 3)
        self.assertEqual(loaded.settings.grid_rows, 1)
        self.assertFalse(loaded.settings.remember_passwords)

    def test_missing_config_returns_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_dir, old_file = storage.CONFIG_DIR, storage.CONFIG_FILE
            try:
                storage.CONFIG_DIR = Path(tmp)
                storage.CONFIG_FILE = Path(tmp) / "missing.json"
                cfg = storage.load_config()
            finally:
                storage.CONFIG_DIR, storage.CONFIG_FILE = old_dir, old_file
        self.assertEqual(cfg.cameras, [])


class DiscoveryParseTests(unittest.TestCase):
    def test_parse_probe_match(self):
        dev = discovery._parse_probe_match(SAMPLE_MATCH, "192.168.1.50")
        self.assertIsNotNone(dev)
        assert dev is not None
        self.assertEqual(dev.address, "192.168.1.50")
        self.assertIn("192.168.1.50/onvif/device_service", dev.xaddrs)
        hints = discovery.scope_hint(dev)
        self.assertEqual(hints.get("name"), "Front Door")
        self.assertEqual(hints.get("hardware"), "Hikvision")

    def test_parse_rejects_garbage_and_probe(self):
        self.assertIsNone(discovery._parse_probe_match(b"not xml", "1.2.3.4"))
        self.assertIsNone(discovery._parse_probe_match(b"<Envelope/>", "1.2.3.4"))


class AuditTests(unittest.TestCase):
    def test_check_stops_at_first_match(self):
        cam = Camera(name="A", host="10.0.0.5")
        attempts = []

        def prober(candidate: Camera):
            from core.probe import ProbeResult
            attempts.append((candidate.username, candidate.password))
            if candidate.password == "admin123":
                return ProbeResult(True, 1920, 1080, 25.0, "ok")
            return ProbeResult(False, message="auth failed")

        result = audit.check_default_credentials(cam, prober)
        self.assertTrue(result.found)
        self.assertEqual((result.username, result.password), ("admin", "admin123"))
        self.assertLessEqual(result.tried, len(audit.DEFAULT_CREDENTIALS))
        self.assertEqual(len(attempts), result.tried)

    def test_check_reports_exhaustion(self):
        from core.probe import ProbeResult
        cam = Camera(name="A", host="10.0.0.5")
        result = audit.check_default_credentials(
            cam, lambda c: ProbeResult(False, message="no"))
        self.assertFalse(result.found)
        self.assertEqual(result.tried, len(audit.DEFAULT_CREDENTIALS))

    def test_parse_custom_pairs(self):
        text = "admin:admin\nroot:12345\nbroken\n\n  user:  \nadmin:admin"
        pairs, bad = audit.parse_custom_credentials(text)
        self.assertEqual(pairs, [("admin", "admin"), ("root", "12345"),
                                 ("user", "")])
        self.assertEqual(bad, 1)


class ShodanParseTests(unittest.TestCase):
    def test_parse_matches_normalizes_rows(self):
        payload = {
            "total": 3,
            "matches": [
                {"ip_str": "1.2.3.4", "port": 554,
                 "org": "Example ISP", "location": {"country_name": "Germany"},
                 "data": "RTSP/1.0 200 OK\r\nServer: DVR", "product": "Hikvision"},
                {"port": 554},  # missing ip_str is skipped
            ],
        }
        total, rows = shodan.parse_matches(payload)
        self.assertEqual(total, 3)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["ip"], "1.2.3.4")
        self.assertEqual(row["country"], "Germany")
        self.assertNotIn("\r\n", row["banner"])

    def test_search_requires_key_and_query(self):
        with self.assertRaises(ValueError):
            shodan.search_exposed("", "port:554")
        with self.assertRaises(ValueError):
            shodan.search_exposed("key", "   ")

    def test_search_passes_query_to_fetch(self):
        captured = {}

        def fake_fetch(url, timeout):
            captured["url"] = url
            return {"total": 0, "matches": []}

        result = shodan.search_exposed("mykey", 'country:DE port:554',
                                       fetch=fake_fetch)
        self.assertEqual(result["total"], 0)
        self.assertIn("mykey", captured["url"])
        self.assertIn("country%3ADE", captured["url"])


class PublicStreamsTests(unittest.TestCase):
    def test_hls_parse_picks_highest_resolution_and_fps(self):
        manifest = (
            "#EXTM3U\n"
            "#EXT-X-STREAM-INF:BANDWIDTH=1000,RESOLUTION=640x360,FRAME-RATE=15\n"
            "low.m3u8\n"
            "#EXT-X-STREAM-INF:BANDWIDTH=9000,RESOLUTION=1920x1080,FRAME-RATE=30\n"
            "high.m3u8\n"
        )
        res, fps = public_streams._parse_hls(manifest)
        self.assertEqual(res, "1920x1080")
        self.assertEqual(fps, "30fps")

    def test_hls_parse_handles_empty_and_junk(self):
        self.assertEqual(public_streams._parse_hls(""), ("", ""))
        self.assertEqual(public_streams._parse_hls("garbage"), ("", ""))

    def test_dataset_shape_and_countries(self):
        for entry in public_streams.PUBLIC_STREAMS:
            self.assertTrue(entry["url"].startswith("https://"))
            self.assertIn("cc", entry)
            self.assertIn("country", entry)
        self.assertIn("United States", public_streams.countries())

    def test_verify_stream_marks_unreachable(self):
        entry = {"url": "https://192.0.2.1/nope.m3u8", "kind": "hls"}
        result = public_streams.verify_stream(entry, timeout=2.0)
        self.assertFalse(result.ok)
        self.assertTrue(result.message)


if __name__ == "__main__":
    unittest.main()
