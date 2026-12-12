import unittest
from unittest.mock import patch

from vice.apps import (
    _command_executable, _is_safe_app_label, _is_safe_registered_app, _parse_app_path_entry,
    _parse_display_icon, _parse_steam_library_paths, _parse_steam_app_manifest,
    _resolve_ea_game_executable, _discover_ea_games,
)


class RegistryApplicationDiscoveryTests(unittest.TestCase):
    def test_extracts_existing_executable_from_display_icon(self):
        with patch("vice.apps.Path.is_file", return_value=True), patch(
            "vice.apps.Path.resolve", return_value="C:/Games/FC26.exe"
        ):
            self.assertEqual(
                _parse_display_icon('"C:\\Games\\FC26.exe",0'),
                "C:/Games/FC26.exe",
            )

    def test_rejects_non_executable_and_missing_icons(self):
        with patch("vice.apps.Path.is_file", return_value=False):
            self.assertIsNone(_parse_display_icon('"C:\\Games\\FC26.exe",0'))
        self.assertIsNone(_parse_display_icon("uninstall.exe /remove"))

    def test_rejects_non_executable_display_icon_files(self):
        self.assertIsNone(_parse_display_icon('"C:\\Games\\icon.ico"'))
        self.assertIsNone(_parse_display_icon('"C:\\Games\\helper.dll"'))
        self.assertIsNone(_parse_display_icon('"C:\\Games\\helper.bat"'))

    def test_rejects_installers_updaters_and_system_command_hosts(self):
        unsafe_names = (
            "setup.exe", "install.exe", "installer.exe", "repair.exe",
            "update.exe", "updater.exe", "maintenance.exe", "cmd.exe",
            "powershell.exe", "pwsh.exe", "wscript.exe", "cscript.exe",
            "mshta.exe", "rundll32.exe", "regsvr32.exe", "msiexec.exe",
        )
        for name in unsafe_names:
            with self.subTest(name=name):
                self.assertFalse(
                    _is_safe_registered_app("Example App", rf"C:\\Windows\\{name}")
                )

    def test_rejects_maintenance_and_uninstaller_labels(self):
        unsafe_labels = (
            "EA SPORTS FC 26 Uninstall", "Example App Repair",
            "Example App Setup", "Example App Updater",
        )
        for label in unsafe_labels:
            with self.subTest(label=label):
                self.assertFalse(_is_safe_app_label(label))

    def test_rejects_non_executable_registered_app_targets(self):
        self.assertFalse(_is_safe_registered_app("Example App", r"C:\\Apps\\helper.dll"))
        self.assertFalse(_is_safe_registered_app("Example App", r"C:\\Apps\\helper.bat"))


    def test_rejects_registered_uninstaller_as_an_application(self):
        self.assertFalse(
            _is_safe_registered_app("Example App", r"C:\Apps\unins000.exe")
        )
        self.assertFalse(
            _is_safe_registered_app("Example App", r"C:\Apps\uninstaller.exe")
        )

    def test_rejects_display_icon_that_is_same_executable_as_uninstall_command(self):
        self.assertFalse(
            _is_safe_registered_app(
                "Example App",
                r"C:\Apps\helper.exe",
                [r'"C:\Apps\helper.exe" /uninstall'],
            )
        )

    def test_allows_real_app_when_uninstall_uses_windows_installer(self):
        self.assertTrue(
            _is_safe_registered_app(
                "Example App",
                r"C:\Apps\Example.exe",
                [r'MsiExec.exe /X{01234567-89AB-CDEF-0123-456789ABCDEF}'],
            )
        )

    def test_extracts_only_quoted_or_unquoted_executable_token(self):
        self.assertEqual(
            _command_executable(r'"C:\Program Files\Example\uninstall.exe" /quiet'),
            r"C:\Program Files\Example\uninstall.exe",
        )
        self.assertEqual(
            _command_executable(r'C:\Tools\uninstall.exe /S'),
            r"C:\Tools\uninstall.exe",
        )
        self.assertIsNone(_command_executable('"unterminated.exe /quiet'))


    def test_parses_existing_windows_app_paths_registration(self):
        with patch("vice.apps.Path.is_file", return_value=True), patch(
            "vice.apps.Path.resolve", return_value="C:/Program Files/Example/example.exe"
        ):
            self.assertEqual(
                _parse_app_path_entry(
                    "Example.exe",
                    r'"C:\Program Files\Example\example.exe" --registered-flag',
                ),
                ("example", "C:/Program Files/Example/example.exe"),
            )

    def test_rejects_invalid_or_uninstaller_app_paths_entries(self):
        self.assertIsNone(_parse_app_path_entry("../bad.exe", r"C:\Apps\bad.exe"))
        with patch("vice.apps.Path.is_file", return_value=True), patch(
            "vice.apps.Path.resolve", return_value=r"C:\Apps\unins000.exe"
        ):
            self.assertIsNone(
                _parse_app_path_entry("Example.exe", r"C:\Apps\unins000.exe")
            )

    def test_rejects_missing_app_paths_executable(self):
        with patch("vice.apps.Path.is_file", return_value=False):
            self.assertIsNone(
                _parse_app_path_entry("Example.exe", r"C:\Apps\example.exe")
            )


    def test_parses_steam_library_paths_and_deduplicates(self):
        vdf = r'"libraryfolders" { "0" { "path" "C:\\Steam" } "1" { "path" "D:\\SteamLibrary" } }'
        self.assertEqual(
            _parse_steam_library_paths(vdf),
            [r"C:\Steam", r"D:\SteamLibrary"],
        )

    def test_parses_only_valid_steam_app_manifests(self):
        parsed = _parse_steam_app_manifest(
            "appmanifest_12345.acf",
            '"AppState" { "name" "EA SPORTS FC 26" "installdir" "EA SPORTS FC 26" }',
        )
        self.assertEqual(parsed, ("12345", "EA SPORTS FC 26", "EA SPORTS FC 26"))
        self.assertIsNone(
            _parse_steam_app_manifest(
                "appmanifest_abc.acf",
                '"name" "Unknown" "installdir" "Unknown"',
            )
        )
        self.assertIsNone(
            _parse_steam_app_manifest(
                "appmanifest_12345.acf",
                '"name" "Unsafe" "installdir" "..\\\\outside"',
            )
        )


    def test_discovers_installed_steam_game_only_when_manifest_and_folder_exist(self):
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from vice.apps import _discover_steam_apps

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "steam.exe").write_text("", encoding="utf-8")
            common = root / "steamapps" / "common" / "EA SPORTS FC 26"
            common.mkdir(parents=True)
            manifest = root / "steamapps" / "appmanifest_12345.acf"
            manifest.write_text(
                '"AppState" { "name" "EA SPORTS FC 26" "installdir" "EA SPORTS FC 26" }',
                encoding="utf-8",
            )
            with patch("vice.apps.sys.platform", "win32"), patch(
                "vice.apps._steam_install_roots", return_value=[str(root)]
            ):
                found = _discover_steam_apps()
        self.assertEqual(found, {"ea sports fc 26": ["steam://rungameid/12345"]})

    def test_steam_launch_uses_only_numeric_rungameid_protocol(self):
        from unittest.mock import patch
        from vice.apps import launch_application

        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.os.startfile", create=True
        ) as startfile:
            self.assertIsNone(launch_application(["steam://rungameid/12345"]))
        startfile.assert_called_once_with("steam://rungameid/12345")

    def test_steam_launch_rejects_non_game_protocol_by_not_using_shell_startfile(self):
        from unittest.mock import patch
        from vice.apps import launch_application

        with patch("vice.apps.sys.platform", "win32"), patch(
            "vice.apps.os.startfile", create=True
        ) as startfile, patch("vice.apps.subprocess.Popen", return_value="process") as popen:
            result = launch_application(["steam://openurl/https://example.com"])
        startfile.assert_not_called()
        popen.assert_called_once()
        self.assertEqual(result, "process")


    def test_resolves_fc26_only_from_registered_install_directory(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            install = Path(directory) / "EA SPORTS FC 26"
            install.mkdir()
            executable = install / "FC26.exe"
            executable.write_bytes(b"test executable")
            self.assertEqual(
                _resolve_ea_game_executable("EA SPORTS FC 26", str(install)),
                str(executable.resolve()),
            )

    def test_ea_game_discovery_rejects_unknown_names_and_missing_executable(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            install = Path(directory)
            (install / "setup.exe").write_bytes(b"not the game")
            self.assertIsNone(_resolve_ea_game_executable("EA SPORTS FC 26", str(install)))
            self.assertIsNone(_resolve_ea_game_executable("Unknown EA Game", str(install)))
            self.assertIsNone(_resolve_ea_game_executable("EA SPORTS FC 26", ""))

    def test_ea_registry_discovery_reads_install_dir_and_returns_verified_game_exe(self):
        import tempfile
        from pathlib import Path
        import sys
        import types
        from unittest.mock import patch

        class Key:
            def __init__(self, kind):
                self.kind = kind
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        class FakeWinreg(types.SimpleNamespace):
            HKEY_LOCAL_MACHINE = object()
            KEY_READ = 1
            KEY_WOW64_64KEY = 2
            KEY_WOW64_32KEY = 4
            def OpenKey(self, hive, path, *args):
                if path == r"SOFTWARE\\EA Sports":
                    return Key("root")
                if path == "EA SPORTS FC 26":
                    return Key("game")
                raise OSError("registry key not found")
            def QueryInfoKey(self, key):
                return (1, 0, 0)
            def EnumKey(self, key, index):
                return "EA SPORTS FC 26"
            def QueryValueEx(self, key, name):
                if key.kind == "game" and name == "Install Dir":
                    return (self.install_dir, 1)
                raise OSError("value not found")
            def CloseKey(self, key):
                return None

        with tempfile.TemporaryDirectory() as directory:
            install = Path(directory) / "EA SPORTS FC 26"
            install.mkdir()
            (install / "FC26.exe").write_bytes(b"test executable")
            registry = FakeWinreg()
            registry.install_dir = str(install)
            with patch.dict(sys.modules, {"winreg": registry}), patch(
                "vice.apps.sys.platform", "win32"
            ):
                found = _discover_ea_games()
        self.assertEqual(found, {"ea sports fc 26": [str((install / "FC26.exe").resolve())]})


if __name__ == "__main__":
    unittest.main()
