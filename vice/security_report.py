"""Read-only local security posture summary. Never displays secrets or tokens."""
from . import database
from .backup import list_backups
from .config import ROOT, database_encryption_enabled
from .startup import startup_status


def build_security_report(emergency_stopped=False, wake_enabled=None):
    devices = database.list_paired_devices()
    active = [item for item in devices if not item.get("revoked_at")]
    revoked = [item for item in devices if item.get("revoked_at")]
    backups = list_backups()
    log_dir = ROOT / "logs"
    log_files = sorted(log_dir.glob("vice-runtime.log*")) if log_dir.exists() else []
    log_bytes = 0
    for item in log_files:
        try:
            if item.is_file() and not item.is_symlink():
                log_bytes += item.stat().st_size
        except OSError:
            continue

    lines = ["VICE LOCAL SECURITY STATUS", "=" * 27]
    lines.append(f"Desktop emergency stop: {'ACTIVE' if emergency_stopped else 'not active'}")
    wake_text = "ON (user enabled)" if wake_enabled is True else "OFF" if wake_enabled is False else "status not supplied by this interface"
    lines.append(f"Wake-word microphone: {wake_text}")
    try:
        startup = startup_status()
        startup_text = "enabled" if startup["enabled"] else "disabled"
    except RuntimeError:
        startup_text = "not available on this operating system"
    except Exception:
        startup_text = "status unavailable"
    lines.append(f"Windows sign-in startup: {startup_text}")
    lines.append(f"Paired phones: {len(active)} active; {len(revoked)} revoked")
    for device in active[:20]:
        name = str(device.get("device_name") or "Unnamed device").replace("\n", " ")[:80]
        seen = device.get("last_seen_at") or "not yet seen"
        lines.append(f"  - {name}; last seen: {seen}")
    if len(active) > 20:
        lines.append(f"  - {len(active) - 20} additional active device(s) omitted")
    lines.append(f"Local backups: {len(backups)} archive(s)")
    lines.append(f"Local runtime logs: {len(log_files)} file(s), {log_bytes} bytes")
    try:
        encrypted = database_encryption_enabled()
    except Exception:
        encrypted = None
    if encrypted is True:
        lines.append("Database encryption: enabled (SQLCipher).")
    elif encrypted is False:
        lines.append(
            "Database encryption: DISABLED; Windows current-user ACLs are not equivalent to encryption."
        )
    else:
        lines.append("Database encryption: status unavailable; verify the local configuration.")
    lines.append("Secrets: device tokens and credentials are never displayed by this report.")
    lines.append("Network: PC companion requests require pairing, TLS pinning on Android, HMAC authentication and replay checks.")
    lines.append("Approval: remote app launches and desktop mutations still require explicit approval.")
    lines.append("Privacy: this report is generated locally; it is not uploaded or sent to paired devices.")
    lines.append("Note: this is a status summary, not an independent security audit or proof that the PC is uncompromised.")
    return "\n".join(lines)
