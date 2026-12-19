import os
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import windows_network


class FakeNativeFunction:
    def __init__(self, *, status=0):
        self.status = status
        self.callback = None
        self.calls = []
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        self.calls.append(args)
        if self.status == 0 and len(args) == 5:
            self.callback = args[1]
            args[4]._obj.value = 1000 + len(self.calls)
        return self.status


class FakeIpHelper:
    def __init__(self, *, unicast_status=0):
        self.NotifyIpInterfaceChange = FakeNativeFunction()
        self.NotifyUnicastIpAddressChange = FakeNativeFunction(status=unicast_status)
        self.NotifyRouteChange2 = FakeNativeFunction()
        self.CancelMibChangeNotify2 = FakeNativeFunction()


class WindowsNetworkChangeMonitorTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "requires the Windows IP Helper APIs")
    def test_real_windows_ip_helper_notifications_register_and_cancel(self):
        monitor = windows_network.WindowsNetworkChangeMonitor()
        try:
            self.assertEqual(len(monitor._handles), 3)
        finally:
            monitor.close()
        self.assertEqual(monitor._handles, [])

    def test_non_windows_install_is_a_noop(self):
        with patch.object(windows_network.os, "name", "posix"):
            self.assertIsNone(windows_network.install_windows_network_monitor())

    def test_registers_interface_address_and_route_notifications(self):
        api = FakeIpHelper()
        with patch.object(windows_network.os, "name", "nt"):
            monitor = windows_network.WindowsNetworkChangeMonitor(iphlpapi=api)
        self.assertEqual(len(monitor._handles), 3)
        for name in (
            "NotifyIpInterfaceChange",
            "NotifyUnicastIpAddressChange",
            "NotifyRouteChange2",
        ):
            function = getattr(api, name)
            self.assertEqual(len(function.calls), 1)
            self.assertEqual(function.calls[0][0], windows_network._AF_UNSPEC)
            self.assertEqual(function.calls[0][3], 0)
        monitor.close()

    def test_native_callbacks_emit_one_signal_and_do_not_call_services(self):
        api = FakeIpHelper()
        with patch.object(windows_network.os, "name", "nt"):
            monitor = windows_network.WindowsNetworkChangeMonitor(iphlpapi=api)
        events = []
        monitor.network_changed.connect(lambda: events.append("changed"))
        api.NotifyIpInterfaceChange.callback(None, None, 1)
        api.NotifyUnicastIpAddressChange.callback(None, None, 1)
        api.NotifyRouteChange2.callback(None, None, 1)
        self.assertEqual(events, ["changed", "changed", "changed"])
        monitor.close()
        events.clear()
        # A callback racing with teardown is ignored after close.
        api.NotifyRouteChange2.callback(None, None, 1)
        self.assertEqual(events, [])

    def test_close_cancels_all_native_handles_and_is_idempotent(self):
        api = FakeIpHelper()
        with patch.object(windows_network.os, "name", "nt"):
            monitor = windows_network.WindowsNetworkChangeMonitor(iphlpapi=api)
        monitor.close()
        monitor.close()
        self.assertEqual(len(api.CancelMibChangeNotify2.calls), 3)
        self.assertEqual(monitor._handles, [])

    def test_partial_registration_failure_rolls_back_prior_handles(self):
        api = FakeIpHelper(unicast_status=5)
        with patch.object(windows_network.os, "name", "nt"):
            with self.assertRaisesRegex(OSError, "NotifyUnicastIpAddressChange"):
                windows_network.WindowsNetworkChangeMonitor(iphlpapi=api)
        self.assertEqual(len(api.CancelMibChangeNotify2.calls), 1)

    def test_ui_resynchronization_is_debounced_and_never_replays_external_actions(self):
        root = Path(__file__).resolve().parents[1]
        main = (root / "vice" / "supplied_ui" / "main.py").read_text(encoding="utf-8")
        window = (root / "vice" / "supplied_ui" / "main_window.py").read_text(encoding="utf-8")
        self.assertIn("install_windows_network_monitor(app)", main)
        self.assertIn("network_monitor.network_changed.connect(window._on_network_topology_changed)", main)
        self.assertIn("timer.setSingleShot(True)", window)
        self.assertIn("self._refresh_models()", window)
        self.assertIn('self._submit_browser("status")', window)
        normalized_window = " ".join(window.split())
        self.assertIn("it will not replay interrupted uploads,", normalized_window)
        self.assertIn("form submissions or browser actions.", normalized_window)


if __name__ == "__main__":
    unittest.main()
