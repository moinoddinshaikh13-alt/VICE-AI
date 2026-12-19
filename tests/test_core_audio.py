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

    def test_resolves_windows_default_capture_endpoint_via_console_role(self):
        calls = []
        class FakeEnumerator:
            def GetDefaultAudioEndpoint(self, flow, role):
                calls.append((flow, role))
                return object()

        endpoint_device = SimpleNamespace(
            FriendlyName="Vice Headset Microphone",
            id="windows-endpoint-id",
            properties={},
        )
        root = ModuleType("pycaw")
        root.__path__ = []
        constants = ModuleType("pycaw.constants")
        constants.EDataFlow = SimpleNamespace(eCapture=SimpleNamespace(value=1))
        constants.ERole = SimpleNamespace(
            eCommunications=SimpleNamespace(value=2),
            eConsole=SimpleNamespace(value=0),
        )
        api = ModuleType("pycaw.pycaw")
        enumerator = FakeEnumerator()
        api.AudioUtilities = SimpleNamespace(
            GetDeviceEnumerator=lambda: enumerator,
            CreateDevice=lambda _raw: endpoint_device,
        )
        comtypes = ModuleType("comtypes")
        comtypes.CoInitialize = lambda: None
        comtypes.CoUninitialize = lambda: None
        with patch.object(core_audio.os, "name", "nt"), patch.dict(
            sys.modules,
            {
                "comtypes": comtypes,
                "pycaw": root,
                "pycaw.constants": constants,
                "pycaw.pycaw": api,
            },
        ):
            result = core_audio.get_default_capture_endpoint()
        self.assertEqual(calls, [(1, 0)])
        self.assertEqual(result["endpoint_id"], "windows-endpoint-id")
        self.assertEqual(result["name"], "Vice Headset Microphone")
        self.assertEqual(result["default_role"], "eConsole")

    def test_default_capture_uses_communications_role_if_console_role_fails(self):
        calls = []
        class FakeEnumerator:
            def GetDefaultAudioEndpoint(self, flow, role):
                calls.append((flow, role))
                if role == 0:
                    raise OSError("console role unavailable")
                return object()

        endpoint_device = SimpleNamespace(
            FriendlyName="Laptop Microphone",
            id="laptop-endpoint-id",
            properties={},
        )
        root = ModuleType("pycaw")
        root.__path__ = []
        constants = ModuleType("pycaw.constants")
        constants.EDataFlow = SimpleNamespace(eCapture=SimpleNamespace(value=1))
        constants.ERole = SimpleNamespace(
            eCommunications=SimpleNamespace(value=2),
            eConsole=SimpleNamespace(value=0),
        )
        api = ModuleType("pycaw.pycaw")
        api.AudioUtilities = SimpleNamespace(
            GetDeviceEnumerator=lambda: FakeEnumerator(),
            CreateDevice=lambda _raw: endpoint_device,
        )
        comtypes = ModuleType("comtypes")
        comtypes.CoInitialize = lambda: None
        comtypes.CoUninitialize = lambda: None
        with patch.object(core_audio.os, "name", "nt"), patch.dict(
            sys.modules,
            {
                "comtypes": comtypes,
                "pycaw": root,
                "pycaw.constants": constants,
                "pycaw.pycaw": api,
            },
        ):
            result = core_audio.get_default_capture_endpoint()
        self.assertEqual(calls, [(1, 0), (1, 2)])
        self.assertEqual(result["default_role"], "eCommunications")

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

    def test_reads_portaudio_wasapi_endpoint_id_with_balanced_com_reference(self):
        class FakeFunction:
            argtypes = None
            restype = None
            def __call__(self, device_index, output):
                self.device_index = device_index
                output._obj.value = 0x1234
                return 0

        class FakeInterface:
            def __init__(self):
                self.added = 0
                self.released = 0
            def AddRef(self):
                self.added += 1
            def GetId(self):
                return "exact-wasapi-endpoint-id"
            def Release(self):
                self.released += 1

        import ctypes
        calls = []
        function = FakeFunction()
        interface = FakeInterface()
        comtypes = ModuleType("comtypes")
        comtypes.CoInitialize = lambda: calls.append("initialize")
        comtypes.CoUninitialize = lambda: calls.append("uninitialize")
        pycaw = ModuleType("pycaw")
        pycaw.__path__ = []
        api = ModuleType("pycaw.api")
        api.__path__ = []
        mmdevice = ModuleType("pycaw.api.mmdeviceapi")
        mmdevice.IMMDevice = ctypes.c_int

        with patch.object(core_audio.os, "name", "nt"), patch(
            "ctypes.cast", return_value=interface
        ), patch.dict(sys.modules, {
            "comtypes": comtypes,
            "pycaw": pycaw,
            "pycaw.api": api,
            "pycaw.api.mmdeviceapi": mmdevice,
        }):
            result = core_audio.get_wasapi_capture_endpoint_id(
                SimpleNamespace(_lib=SimpleNamespace(PaWasapi_GetIMMDevice=function)), 4
            )

        self.assertEqual(result, "exact-wasapi-endpoint-id")
        self.assertEqual(function.device_index, 4)
        self.assertEqual(interface.added, 1)
        self.assertEqual(interface.released, 1)
        self.assertEqual(calls, ["initialize", "uninitialize"])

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
        constants.ERole = SimpleNamespace(
            eConsole=SimpleNamespace(value=0),
            eMultimedia=SimpleNamespace(value=1),
            eCommunications=SimpleNamespace(value=2),
        )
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
                "eCapture", 1, "eMultimedia", 1, "media-input"
            )
            enumerator.client.on_default_device_changed(
                "eCapture", 1, "eConsole", 0, "new-default"
            )
            enumerator.client.on_default_device_changed(
                "eCapture", 1, "eCommunications", 2, "new-communications-default"
            )
            enumerator.client.on_default_device_changed(
                "eRender", 0, "eConsole", 0, "new-speakers"
            )
            self.assertEqual(core_audio.notify_capture_device_change(), 1)
            self.assertEqual(calls.count(("changed",)), 3)
            monitor.close()
            self.assertEqual(core_audio.notify_capture_device_change(), 0)
        self.assertEqual(calls[0], ("coinit",))
        self.assertEqual(calls.count(("changed",)), 3)
        self.assertTrue(any(item[0] == "unregister" for item in calls))
        self.assertEqual(calls[-1], ("couninit",))


if __name__ == "__main__":
    unittest.main()
