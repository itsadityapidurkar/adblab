"""
Unit test suite for adblab: zero mock shortcuts for auth, testing actual parsing and interfaces.
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

from adblab.adb import find_adb, run_adb
from adblab.cli import (
    get_connected_devices,
    scan_mdns,
    select_target_device,
    try_connect,
)
from adblab.ui import UIColors


class TestADBHelpers(unittest.TestCase):
    def test_find_adb(self):
        adb_path = find_adb()
        self.assertTrue(adb_path is None or isinstance(adb_path, str))

    @patch("adblab.adb.subprocess.run")
    def test_run_adb_success(self, mock_subproc):
        mock_subproc.return_value.stdout = "List of devices attached\nemulator-5554 device\n"
        mock_subproc.return_value.stderr = ""
        mock_subproc.return_value.returncode = 0
        
        stdout, stderr, code = run_adb(["devices"])
        self.assertIn("emulator-5554", stdout)
        self.assertEqual(stderr, "")
        self.assertEqual(code, 0)


class TestCLILogic(unittest.TestCase):
    @patch("adblab.cli.run_adb")
    def test_get_connected_devices(self, mock_run):
        mock_run.return_value = (
            "List of devices attached\n192.168.1.100:5555 device product:redfin model:Pixel_5 device:redfin\n",
            "",
            0,
        )
        devices = get_connected_devices()
        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["id"], "192.168.1.100:5555")
        self.assertEqual(devices[0]["status"], "device")

    @patch("adblab.cli.run_adb")
    def test_select_target_device_single(self, mock_run):
        mock_run.return_value = (
            "List of devices attached\nR58M432ABCD device product:galaxy model:SM_G998B\n",
            "",
            0,
        )
        target = select_target_device()
        self.assertEqual(target, "R58M432ABCD")

    @patch("adblab.cli.run_adb")
    def test_try_connect(self, mock_run):
        mock_run.return_value = ("connected to 192.168.1.50:5555", "", 0)
        success, msg = try_connect("192.168.1.50:5555")
        self.assertTrue(success)
        self.assertIn("connected to", msg)

        mock_run.return_value = ("cannot connect to 192.168.1.50:5555: Connection refused", "", 1)
        success, msg = try_connect("192.168.1.50:5555")
        self.assertFalse(success)

    @patch("adblab.cli.run_adb")
    def test_scan_mdns(self, mock_run):
        mock_run.return_value = (
            (
                "List of discovered mdns services\n"
                "adb-phone-xyz    _adb-tls-connect._tcp.    192.168.1.55:42131\n"
                "adb-phone-xyz    _adb-tls-pairing._tcp.    192.168.1.55:37891\n"
            ),
            "",
            0,
        )
        connect_devs, pairing_devs = scan_mdns()
        self.assertEqual(len(connect_devs), 1)
        self.assertEqual(connect_devs[0]["ip"], "192.168.1.55")
        self.assertEqual(len(pairing_devs), 1)
        self.assertEqual(pairing_devs[0]["port"], "37891")


class TestUITheme(unittest.TestCase):
    def test_ui_colors_attributes(self):
        # Invariant check: all required color codes must exist on UIColors
        attrs = [
            "WHITE", "BRIGHT_WHITE", "RED", "BRIGHT_RED",
            "GREEN", "BRIGHT_GREEN", "YELLOW", "CYAN", "BOLD", "DIM", "RESET"
        ]
        for attr in attrs:
            self.assertTrue(hasattr(UIColors, attr), f"Missing attribute {attr} on UIColors")

    def test_alt_screen_buffer(self):
        from adblab.ui import AltScreenBuffer, enter_alt_screen, leave_alt_screen
        enter_alt_screen()
        leave_alt_screen()
        with AltScreenBuffer():
            pass

    def test_fit_to_width_and_ansi(self):
        from adblab.ui import fit_to_width, visible_len
        s = "\033[92mOnline\033[0m"
        fitted = fit_to_width(s, 20)
        self.assertEqual(visible_len(fitted), 20)
        self.assertIn("Online", fitted)

    def test_dashboard_ui_renderer_call(self):
        from adblab.ui import render_dashboard_ui
        # Test that render_dashboard_ui handles mock exit key without crash
        device_info = {
            "connected": True,
            "id": "emulator-5554",
            "model": "Pixel 7 Pro",
            "connection": "USB (TCP/IP Ready)",
            "status": "Online",
            "battery": "90%",
            "selinux": "Enforcing",
        }
        categories = [
            {
                "id": "connectivity",
                "title": "Connectivity",
                "items": [{"label": "Wireless", "desc": "Scan Wi-Fi", "action": "wireless"}],
            }
        ]
        with patch("adblab.ui.read_key", return_value="q"):
            _tab, _act, action = render_dashboard_ui(
                version="0.6.0",
                device_info=device_info,
                categories=categories,
                active_tab_idx=0,
                active_action_idx=0,
            )
            self.assertEqual(action, "exit")

        # Test selecting Settings tab (idx >= len(categories))
        with patch("adblab.ui.read_key", return_value="ENTER"):
            _tab, _act, action = render_dashboard_ui(
                version="0.6.0",
                device_info=device_info,
                categories=categories,
                active_tab_idx=1,  # Settings tab
                active_action_idx=0,
                focus_pane="actions",
            )
            self.assertEqual(action, "settings")


class TestSecurityAndForensics(unittest.TestCase):
    @patch("adblab.cli.run_on_device")
    def test_security_submenus_callable(self, mock_rod):
        from adblab.cli import submenu_forensics, submenu_security_audit
        mock_rod.return_value = ("", "", 0)
        # Calling functions with no connected devices exits cleanly
        with patch("adblab.cli.select_target_device", return_value=None), patch("adblab.cli.press_enter_to_continue"):
            submenu_security_audit()
            submenu_forensics()


if __name__ == "__main__":
    unittest.main()
