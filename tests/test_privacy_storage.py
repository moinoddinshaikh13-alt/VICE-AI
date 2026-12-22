import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from vice.privacy_storage import managed_storage_paths, storage_inventory, delete_storage_category


class PrivacyStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.paths = {}
        for name in ("configuration", "database", "master-key", "pairing-tls", "app-watchlist",
                     "browser-profile", "browser-settings", "backups", "logs"):
            self.paths[name] = self.root / name
        self.addCleanup(self.temp.cleanup)

    def test_inventory_counts_files_and_bytes_without_reading_content(self):
        self.paths["backups"].mkdir()
        (self.paths["backups"] / "vice-encrypted-a.vicebackup").write_bytes(b"secret-bytes")
        (self.paths["backups"] / "other.bin").write_bytes(b"other")
        report = storage_inventory(self.paths)
        self.assertTrue(report["backups"]["exists"])
        self.assertEqual(report["backups"]["files"], 2)
        self.assertEqual(report["backups"]["bytes"], 17)
        self.assertNotIn("secret-bytes", str(report))

    def test_backup_deletion_only_removes_vice_named_archives(self):
        folder = self.paths["backups"]
        folder.mkdir()
        (folder / "vice-backup-1.zip").write_bytes(b"plain")
        (folder / "vice-encrypted-1.vicebackup").write_bytes(b"encrypted")
        (folder / "other.zip").write_bytes(b"keep")
        result = delete_storage_category("backups", self.paths)
        self.assertEqual(result["deleted"], 2)
        self.assertTrue((folder / "other.zip").exists())

    def test_recovery_inventory_and_deletion_cover_only_vice_recovery_archives(self):
        folder = self.root / "recovery"
        folder.mkdir()
        (folder / "vice-restore-recovery-one.vicebackup").write_bytes(b"encrypted one")
        (folder / "vice-legacy-restore-recovery-two.vicebackup").write_bytes(b"encrypted two")
        (folder / "user-key-recovery.vicebackup").write_bytes(b"keep")
        paths = dict(self.paths)
        paths["recovery"] = folder
        inventory = storage_inventory(paths)
        self.assertEqual(inventory["recovery"]["files"], 3)
        result = delete_storage_category("recovery", paths)
        self.assertEqual(result["deleted"], 2)
        self.assertTrue((folder / "user-key-recovery.vicebackup").exists())

    def test_phone_transfer_folders_are_included_in_inventory(self):
        transfers = self.root / "ViceTransfers"
        shares = self.root / "ViceShare"
        transfers.mkdir()
        shares.mkdir()
        (transfers / "received.txt").write_bytes(b"received")
        (shares / "manual-share.txt").write_bytes(b"share")
        paths = dict(self.paths)
        paths["phone-transfers"] = transfers
        paths["phone-share"] = shares
        report = storage_inventory(paths)
        self.assertEqual(report["phone-transfers"]["files"], 1)
        self.assertEqual(report["phone-share"]["files"], 1)
        self.assertNotIn("received", str(report))

    def test_managed_paths_include_asr_models_voice_models_and_local_environments(self):
        with tempfile.TemporaryDirectory() as local_app_data, tempfile.TemporaryDirectory() as user_profile:
            with patch.dict(os.environ, {
                "LOCALAPPDATA": local_app_data,
                "USERPROFILE": user_profile,
            }):
                paths = managed_storage_paths()
            root = Path(local_app_data) / "ViceAI"
            self.assertEqual(paths["local-models"], root / "models")
            self.assertEqual(paths["voice-models"], root / "voices")
            self.assertEqual(paths["asr-environments"], root / "asr-environments")
            self.assertEqual(paths["python-environments"], root / "python-environments")

    def test_model_and_environment_storage_is_inventory_only_not_deletable(self):
        categories = ("local-models", "voice-models", "asr-environments", "python-environments")
        paths = dict(self.paths)
        for category in categories:
            folder = self.root / category
            folder.mkdir()
            (folder / "model-or-environment.bin").write_bytes(b"local-only")
            paths[category] = folder
        report = storage_inventory(paths)
        for category in categories:
            with self.subTest(category=category):
                self.assertEqual(report[category]["files"], 1)
                self.assertEqual(report[category]["bytes"], len(b"local-only"))
                with self.assertRaises(ValueError):
                    delete_storage_category(category, paths)

    def test_log_deletion_only_removes_vice_runtime_logs(self):
        folder = self.paths["logs"]
        folder.mkdir()
        (folder / "vice-runtime.log").write_bytes(b"log")
        (folder / "vice-runtime.log.1").write_bytes(b"old")
        (folder / "unrelated.log").write_bytes(b"keep")
        result = delete_storage_category("logs", self.paths)
        self.assertEqual(result["deleted"], 2)
        self.assertTrue((folder / "unrelated.log").exists())

    def test_browser_profile_is_recursively_deleted(self):
        folder = self.paths["browser-profile"]
        (folder / "Default").mkdir(parents=True)
        (folder / "Default" / "Cookies").write_bytes(b"cookies")
        result = delete_storage_category("browser-profile", self.paths)
        self.assertGreaterEqual(result["deleted"], 2)
        self.assertFalse(folder.exists())

    def test_browser_settings_file_deleted(self):
        file = self.paths["browser-settings"]
        file.write_text('{"persistent_profile": true}')
        result = delete_storage_category("browser-settings", self.paths)
        self.assertEqual(result["deleted"], 1)
        self.assertFalse(file.exists())

    def test_app_watchlist_file_deleted(self):
        file = self.paths["app-watchlist"]
        file.write_text('{"processes": ["chrome.exe"]}')
        result = delete_storage_category("app-watchlist", self.paths)
        self.assertEqual(result["deleted"], 1)
        self.assertFalse(file.exists())

    def test_master_key_and_database_are_not_deletable_categories(self):
        for category in ("database", "master-key", "pairing-tls"):
            with self.subTest(category=category), self.assertRaises(ValueError):
                delete_storage_category(category, self.paths)

    def test_database_inventory_counts_only_vice_database_sidecars(self):
        folder = self.root / "database"
        folder.mkdir()
        (folder / "vice.db").write_bytes(b"db")
        (folder / "vice.db-wal").write_bytes(b"wal")
        (folder / "vice.db-shm").write_bytes(b"shm")
        (folder / "unrelated.db").write_bytes(b"other")
        report = storage_inventory({"database-artifacts": folder})
        self.assertEqual(report["database-artifacts"]["files"], 3)
        self.assertEqual(report["database-artifacts"]["bytes"], 8)

    def test_asr_temp_inventory_uses_the_actual_vice_owned_asr_directory(self):
        with tempfile.TemporaryDirectory() as local_app_data:
            with patch.dict(os.environ, {"LOCALAPPDATA": local_app_data}):
                paths = managed_storage_paths()
            folder = paths["asr-temporary-audio"]
            folder.mkdir(parents=True)
            (folder / "vice-asr-capture.wav").write_bytes(b"asr-private")
            (folder / "other-recording.wav").write_bytes(b"unrelated")
            report = storage_inventory(paths)
            self.assertEqual(report["asr-temporary-audio"]["files"], 1)
            self.assertEqual(report["asr-temporary-audio"]["bytes"], len(b"asr-private"))
            self.assertNotIn("asr-private", repr(report))

    def test_user_managed_phone_transfer_and_share_folders_are_never_deletable(self):
        transfers = self.root / "ViceTransfers"
        shares = self.root / "ViceShare"
        transfers.mkdir()
        shares.mkdir()
        paths = dict(self.paths)
        paths["phone-transfers"] = transfers
        paths["phone-share"] = shares
        for category in ("phone-transfers", "phone-share"):
            with self.subTest(category=category), self.assertRaises(ValueError):
                delete_storage_category(category, paths)

    def test_temp_inventory_counts_only_known_vice_audio_prefixes(self):
        folder = self.root / "temp"
        folder.mkdir()
        (folder / "vice-tts-one.wav").write_bytes(b"tts")
        (folder / "vice-asr-one.wav").write_bytes(b"asr")
        (folder / "recording.wav").write_bytes(b"private")
        (folder / "vice-tts-other.tmp").write_bytes(b"tmp")
        (folder / "vice-tts-folder.wav").mkdir()
        report = storage_inventory({"temporary-audio": folder})
        self.assertEqual(report["temporary-audio"]["files"], 2)
        self.assertEqual(report["temporary-audio"]["bytes"], 6)
        self.assertNotIn("private", str(report))

    def test_symlink_storage_is_refused(self):
        target = self.paths["logs"]
        target.mkdir()
        link = self.root / "logs-link"
        try:
            link.symlink_to(target, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlinks unavailable")
        paths = dict(self.paths)
        paths["logs"] = link
        with self.assertRaises(ValueError):
            delete_storage_category("logs", paths)
        self.assertTrue(target.exists())


if __name__ == "__main__":
    unittest.main()
