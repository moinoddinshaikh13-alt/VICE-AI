import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from vice import core_audio


class CoreAudioEndpointTests(unittest.TestCase):
    def _pycaw_modules(self, devices):
        root = ModuleType("pycaw")
        root.__path__ = []
        constants = ModuleType("pycaw.constants")
        constants.DEVICE_STATE = SimpleNamespace(ACTIVE=SimpleNamespace(value=1))
        constants.EDataFlow = SimpleNamespace(eCapture=SimpleNamespace(value=1))
        api = ModuleType("pycaw.pycaw")
        api.AudioUtilities = SimpleNamespace(
            GetAllDevices=lambda **kwargs: devices
        )
        comtypes = ModuleType("comtypes")
        comtypes.CoInitialize = lambda: None
        comtypes.CoUninitialize = lambda: None
        return {
            "comtypes": comtypes,
            "pycaw": root,
            "pycaw.constants": constants,
            "pycaw.pycaw": api,
        }

    def test_enumerates_stable_id_when_windows_exposes_it(self):
        device = SimpleNamespace(
            FriendlyName="Bluetooth Headset Microphone",
            id="endpoint-id-1",
            properties={
                "{1DA5D803-D492-4EDD-8C23-E0C0FFEE7F0E} 12": "stable-id-1"
            },
        )
        with patch.object(core_audio.os, "name", "nt"), patch.dict(
            sys.modules, self._pycaw_modules([device])
        ):
            endpoints = core_audio.enumerate_capture_endpoints()
        self.assertEqual(endpoints[0]["selector"], "coreaudio-stable:stable-id-1")
        self.assertEqual(endpoints[0]["stable_id"], "stable-id-1")

    def test_falls_back_to_endpoint_id_when_stable_id_is_missing(self):
        device = SimpleNamespace(
            FriendlyName="Laptop Microphone",
            id="endpoint-id-2",
            properties={},
        )
        with patch.object(core_audio.os, "name", "nt"), patch.dict(
            sys.modules, self._pycaw_modules([device])
        ):
            endpoints = core_audio.enumerate_capture_endpoints()
        self.assertEqual(endpoints[0]["selector"], "coreaudio-endpoint:endpoint-id-2")
        self.assertIsNone(endpoints[0]["stable_id"])

    def test_resolves_saved_stable_id_case_sensitively(self):
        endpoint = {
            "name": "Bluetooth Headset Microphone",
            "stable_id": "CaseSensitiveID",
            "endpoint_id": "endpoint-id",
        }
        with patch.object(core_audio, "enumerate_capture_endpoints", return_value=[endpoint]):
            self.assertEqual(
                core_audio.resolve_capture_endpoint("coreaudio-stable:CaseSensitiveID"),
                endpoint,
            )
            with self.assertRaises(core_audio.CoreAudioUnavailable):
                core_audio.resolve_capture_endpoint("coreaudio-stable:casesensitiveid")

    def test_missing_saved_endpoint_is_reported_without_name_guessing(self):
        with patch.object(core_audio, "enumerate_capture_endpoints", return_value=[]):
            with self.assertRaisesRegex(core_audio.CoreAudioUnavailable, "not currently available"):
                core_audio.resolve_capture_endpoint("coreaudio-stable:gone")


class CoreAudioNotificationTests(unittest.TestCase):
    def test_capture_device_notifications_signal_reopen(self):
        calls = []
        class FakeNotificationBase:
            pass

        class FakeEnumerator:
            def RegisterEndpointNotificationCallback(self, client):
                self.client = client
            def UnregisterEndpointNotificationCallback(self, client):
                calls.append(("unregister", client))

        enumerator = FakeEnumerator()
        callbacks = ModuleType("pycaw.callbacks")
        callbacks.MMNotificationClient = FakeNotificationBase
        api = ModuleType("pycaw.pycaw")
        api.AudioUtilities = SimpleNamespace(GetDeviceEnumerator=lambda: enumerator)
        constants = ModuleType("pycaw.constants")
        constants.EDataFlow = SimpleNamespace(eCapture=SimpleNamespace(value=1))
        with patch.object(core_audio.os, "name", "nt"), patch.dict(
            sys.modules,
            {
                "comtypes": ModuleType("comtypes"),
                "pycaw": ModuleType("pycaw"),
                "pycaw.callbacks": callbacks,
                "pycaw.pycaw": api,
                "pycaw.constants": constants,
            },
        ):
            sys.modules["pycaw"].__path__ = []
            sys.modules["comtypes"].CoInitialize = lambda: calls.append(("coinit",))
            sys.modules["comtypes"].CoUninitialize = lambda: calls.append(("couninit",))
            monitor = core_audio.register_capture_device_notifications(
                lambda: calls.append(("changed",))
            )
            enumerator.client.on_default_device_changed(
                "eCapture", 1, "eCommunications", 2, "new-default"
            )
            enumerator.client.on_default_device_changed(
                "eRender", 0, "eConsole", 0, "new-speakers"
            )
            monitor.close()
        self.assertEqual(calls[0], ("coinit",))
        self.assertIn(("changed",), calls)
        self.assertTrue(any(item[0] == "unregister" for item in calls))
        self.assertEqual(calls[-1], ("couninit",))


if __name__ == "__main__":
    unittest.main()
