"""Disposable, real-Windows SQLCipher/DPAPI acceptance harness.

This script never opens VICE's real database or key. It redirects VICE's
configuration, database, DPAPI key and backup root into a fresh temporary
sandbox, then exercises migration, rotation, missing-key recovery, invalid-key recovery and ACLs.
Run on Windows with the normal VICE Python environment and SQLCipher extra.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))


def run_acceptance() -> dict:
    if os.name != "nt":
        raise RuntimeError("This acceptance harness must run on Windows; no non-Windows key fallback is allowed.")

    from vice import config, database, encrypted_backup, security_settings
    from vice.database_protection import (
        database_protection_status,
        enable_database_encryption,
        recover_database_master_key,
        rotate_database_encryption_key,
    )
    from vice.key_store import default_key_path, load_existing_master_key
    from vice.windows_acl import secure_current_user_acl

    checks = {}
    with tempfile.TemporaryDirectory(prefix="VICE-SQLCipher-Acceptance-") as temporary:
        sandbox = Path(temporary).resolve()
        local_app_data = sandbox / "LocalAppData"
        app_root = local_app_data / "ViceAI"
        app_root.mkdir(parents=True)
        config_path = sandbox / "config.json"
        config_path.write_text(
            json.dumps({"database_encryption_enabled": False}, indent=2) + "\n",
            encoding="utf-8",
        )
        database_file = app_root / "vice.db"
        external_recovery = sandbox / "ExternalRecovery"
        external_recovery.mkdir()
        migration_recovery = external_recovery / "migration.vicekey"
        rotation_recovery = external_recovery / "rotation.vicekey"

        old_local_app_data = os.environ.get("LOCALAPPDATA")
        os.environ["LOCALAPPDATA"] = str(local_app_data)
        try:
            with (
                patch.object(config, "CONFIG_PATH", config_path),
                patch.object(security_settings, "CONFIG_PATH", config_path),
                patch.object(encrypted_backup, "CONFIG_PATH", config_path),
                patch.object(encrypted_backup, "ROOT", sandbox),
                patch.object(encrypted_backup, "database_path", lambda: database_file),
                patch.object(database, "database_path", lambda: database_file),
            ):
                # Create a disposable VICE-schema database and seed a marker row.
                database.initialize()
                with database._db() as connection:
                    cursor = connection.execute(
                        "INSERT INTO conversations(title, created_at, updated_at) VALUES (?, ?, ?)",
                        ("VICE disposable security acceptance", "2026-12-22T00:00:00Z", "2026-12-22T00:00:00Z"),
                    )
                    conversation_id = cursor.lastrowid
                    connection.execute(
                        "INSERT INTO messages(role, content, created_at, conversation_id) VALUES (?, ?, ?, ?)",
                        ("user", "Disposable SQLCipher acceptance marker", "2026-12-22T00:00:00Z", conversation_id),
                    )
                checks["fresh_disposable_database_created"] = database_file.is_file()
                checks["initial_state_unencrypted"] = database_protection_status()["state"] == "unencrypted"

                migration = enable_database_encryption(
                    "migration-backup-passphrase-2026",
                    migration_recovery,
                    "migration-recovery-passphrase-2026",
                )
                checks["migration_completed"] = migration.get("encryption_enabled") is True
                checks["migration_backup_exists"] = Path(migration["backup"]).is_file()
                checks["migration_recovery_outside_app_data"] = (
                    migration_recovery.is_file()
                    and app_root not in migration_recovery.resolve().parents
                )
                checks["migration_state_verified"] = database_protection_status()["state"] == "encrypted"
                old_key = load_existing_master_key()
                checks["dpapi_key_round_trip"] = len(old_key) == 32

                rotation = rotate_database_encryption_key(
                    "rotation-backup-passphrase-2026",
                    rotation_recovery,
                    "rotation-recovery-passphrase-2026",
                )
                checks["rotation_completed"] = rotation.get("rotation") == "completed"
                checks["rotation_backup_exists"] = Path(rotation["backup"]).is_file()
                checks["rotation_recovery_exists"] = rotation_recovery.is_file()
                checks["post_rotation_state_verified"] = database_protection_status()["state"] == "encrypted"
                new_key = load_existing_master_key()
                checks["rotation_changed_master_key"] = new_key != old_key

                key_path = default_key_path()
                missing_key_hold = key_path.with_name(key_path.name + ".acceptance-hold")
                if missing_key_hold.exists():
                    raise FileExistsError("Unexpected acceptance hold file exists; refusing to overwrite it.")
                key_path.replace(missing_key_hold)
                try:
                    checks["missing_key_detected"] = database_protection_status()["state"] == "key_missing"
                    recovered = recover_database_master_key(
                        rotation_recovery,
                        "rotation-recovery-passphrase-2026",
                    )
                    checks["recovery_installed_dpapi_key"] = recovered.get("status") == "recovered"
                    checks["recovery_state_verified"] = database_protection_status()["state"] == "encrypted"
                    checks["recovered_key_matches_rotation"] = load_existing_master_key() == new_key
                finally:
                    # Restore the generated disposable key only if recovery did
                    # not install a replacement. Never overwrite a key file.
                    if missing_key_hold.exists():
                        if key_path.exists():
                            missing_key_hold.unlink()
                        else:
                            missing_key_hold.replace(key_path)

                # Replace the disposable active key with known-corrupt bytes.
                # Recovery must first prove the external envelope against the
                # encrypted DB, preserve the corrupt bytes, then install DPAPI.
                invalid_key_hold = key_path.with_name(key_path.name + ".invalid-acceptance-hold")
                if invalid_key_hold.exists():
                    raise FileExistsError("Unexpected invalid-key acceptance hold exists; refusing to overwrite it.")
                key_path.replace(invalid_key_hold)
                corrupt_key_bytes = b"VICE disposable invalid DPAPI key acceptance marker"
                key_path.write_bytes(corrupt_key_bytes)
                try:
                    checks["invalid_key_detected"] = (
                        database_protection_status()["state"] == "key_invalid_or_database_corrupt"
                    )
                    invalid_recovery = recover_database_master_key(
                        rotation_recovery,
                        "rotation-recovery-passphrase-2026",
                        replace_invalid_key=True,
                    )
                    quarantine_path = Path(invalid_recovery.get("quarantined_invalid_key_file", ""))
                    checks["invalid_key_recovery_completed"] = (
                        invalid_recovery.get("status") == "recovered"
                    )
                    checks["invalid_key_original_preserved"] = (
                        quarantine_path.is_file()
                        and quarantine_path.read_bytes() == corrupt_key_bytes
                    )
                    checks["invalid_key_recovery_state_verified"] = (
                        database_protection_status()["state"] == "encrypted"
                    )
                    checks["invalid_key_recovery_matches_rotation"] = (
                        load_existing_master_key() == new_key
                    )
                finally:
                    # If the recovery operation did not install a replacement,
                    # restore the pre-test disposable key from its hold file.
                    if invalid_key_hold.exists():
                        if key_path.exists():
                            invalid_key_hold.unlink()
                        else:
                            invalid_key_hold.replace(key_path)

                checks["key_acl_applied"] = secure_current_user_acl(key_path, is_directory=False) is True
                acl = __import__("subprocess").run(
                    [str(Path(os.environ.get("SystemRoot", r"C:\\Windows")) / "System32" / "icacls.exe"), str(key_path)],
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
                checks["key_acl_query_succeeded"] = acl.returncode == 0
                checks["key_acl_excludes_everyone"] = (
                    acl.returncode == 0 and "Everyone" not in (acl.stdout + acl.stderr)
                )

                with database._db() as connection:
                    row = connection.execute(
                        "SELECT content FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT 1",
                        (conversation_id,),
                    ).fetchone()
                checks["data_survived_migration_rotation_and_recovery"] = (
                    bool(row) and row[0] == "Disposable SQLCipher acceptance marker"
                )
                checks["config_flag_enabled_only_after_migration"] = (
                    json.loads(config_path.read_text(encoding="utf-8")).get("database_encryption_enabled") is True
                )
                checks["no_live_vice_paths_used"] = (
                    database_file.parent == app_root
                    and str(database_file).startswith(str(sandbox))
                    and str(key_path).startswith(str(sandbox))
                )
                return {
                    "status": "passed" if all(checks.values()) else "failed",
                    "checks": checks,
                    "check_count": len(checks),
                    "sandbox_removed_after_exit": True,
                    "live_database_touched": False,
                    "live_key_touched": False,
                }
        finally:
            if old_local_app_data is None:
                os.environ.pop("LOCALAPPDATA", None)
            else:
                os.environ["LOCALAPPDATA"] = old_local_app_data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, help="Optional JSON report destination outside VICE data.")
    args = parser.parse_args()
    try:
        report = run_acceptance()
    except Exception as exc:
        report = {
            "status": "error",
            "error_type": type(exc).__name__,
            "error": str(exc)[:500],
            "live_database_touched": False,
            "live_key_touched": False,
        }
    rendered = json.dumps(report, indent=2, sort_keys=True)
    print(rendered)
    if args.report:
        target = args.report.expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() or target.is_symlink():
            print("Report destination already exists; refusing to overwrite it.", file=sys.stderr)
            return 2
        target.write_text(rendered + "\n", encoding="utf-8")
    return 0 if report.get("status") == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
