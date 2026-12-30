"""Tests de la configuration de liaison et de la liste des ports USB."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))

from meshop.meshtastic_tcp import _open_usb, list_serial_ports
from meshop.store import Store


class GatewayLinkTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.store = Store(Path(self.tmp.name))

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_default_link_is_tcp(self) -> None:
        config = self.store.read_config()
        self.assertEqual(config["gateway_link"], "tcp")
        self.assertEqual(config["gateway_serial"], "")

    def test_usb_link_is_saved(self) -> None:
        saved = self.store.write_config({
            "gateway_link": "usb",
            "gateway_serial": "/dev/ttyUSB0",
            "gateway_host": "192.168.1.76",
        })
        self.assertEqual(saved["gateway_link"], "usb")
        self.assertEqual(saved["gateway_serial"], "/dev/ttyUSB0")
        self.assertEqual(saved["gateway_model"], "Nœud Meshtastic")
        again = self.store.read_config()
        self.assertEqual(again["gateway_link"], "usb")
        self.assertEqual(again["gateway_host"], "192.168.1.76")

    def test_unknown_link_falls_back_to_tcp(self) -> None:
        saved = self.store.write_config({"gateway_link": "bluetooth"})
        self.assertEqual(saved["gateway_link"], "tcp")
        self.assertEqual(saved["gateway_model"], "Elecrow ThinkNode M7")

    def test_invalid_usb_port_is_rejected(self) -> None:
        with self.assertRaises(ConnectionError):
            _open_usb("../etc/passwd")
        with self.assertRaises(ConnectionError):
            _open_usb("COM")
        with self.assertRaises(ConnectionError):
            _open_usb("")

    def test_serial_list_is_a_list(self) -> None:
        ports = list_serial_ports()
        self.assertIsInstance(ports, list)
        for item in ports:
            self.assertIn("device", item)


if __name__ == "__main__":
    unittest.main()
