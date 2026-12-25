"""Launch the supplied VICE replacement desktop interface."""
import sys
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
from .main_window import ViceMainWindow
from .database_recovery import DatabaseRecoveryDialog
from vice.database_protection import database_protection_status
from .vice_backend import recover_gaming_mode_checkpoint, recover_mode_power_checkpoint
from vice.runtime_logging import configure_logging, install_exception_hooks
from ..windows_power import install_windows_power_monitor
from ..windows_network import install_windows_network_monitor


def main():
    logger = configure_logging()
    install_exception_hooks(logger)
    recovery_notices = []
    try:
        if recover_gaming_mode_checkpoint():
            recovery_notices.append("Gaming Mode recovery complete · workflow scheduler preference restored.")
    except Exception as exc:
        recovery_notices.append(
            "Gaming Mode recovery needs attention · "
            f"{type(exc).__name__}: {exc}"
        )
    try:
        if recover_mode_power_checkpoint():
            recovery_notices.append("Relax Mode recovery complete · previous Windows power plan restored.")
    except Exception as exc:
        recovery_notices.append(
            "Relax Mode recovery needs attention · "
            f"{type(exc).__name__}: {exc}"
        )
    app = QApplication(sys.argv)
    app.setApplicationName("VICE AI")
    # A missing SQLCipher master key prevents the normal main window from
    # loading chats/reminders. Recover it in a standalone dialog first, before
    # constructing any database-dependent UI.
    try:
        protection = database_protection_status()
    except Exception as exc:
        QMessageBox.critical(
            None, "VICE database protection unavailable",
            f"VICE could not verify its local database state: {type(exc).__name__}: {exc}",
        )
        return 1

    recovery_state = protection.get("state")
    if recovery_state in {"key_missing", "key_invalid_or_database_corrupt"}:
        recovery_dialog = DatabaseRecoveryDialog(
            replace_invalid_key=(recovery_state == "key_invalid_or_database_corrupt")
        )
        if recovery_dialog.exec() != QDialog.DialogCode.Accepted:
            return 0
        protection = database_protection_status()

    if protection.get("state") == "rotation_recovery_pending":
        try:
            from vice.config import database_path
            from vice.key_store import default_key_path
            from vice.key_rotation import recover_pending_key_rotation

            recover_pending_key_rotation(database_path(), default_key_path())
            protection = database_protection_status()
        except Exception as exc:
            QMessageBox.critical(
                None, "VICE key-rotation recovery required",
                "VICE could not safely complete the pending SQLCipher key rotation. "
                "Preserve the database, protected key, journal, staging file and recovery files.\n\n"
                f"{type(exc).__name__}: {exc}",
            )
            return 1

    state = protection.get("state")
    usable = state in {"unencrypted", "encrypted"} or (
        state == "database_missing" and protection.get("encrypted") is False
    )
    if not usable:
        QMessageBox.critical(
            None, "VICE database recovery required",
            str(protection.get("message") or "The local database state is not safe for normal startup."),
        )
        return 1

    # Install native monitors only after the database is safe to open.
    # Keep the power filter alive for the full Qt event loop; on resume it
    # signals active Core Audio capture owners to reopen against current endpoints.
    power_monitor = install_windows_power_monitor(app)
    network_monitor = install_windows_network_monitor(app)
    window = ViceMainWindow()
    if network_monitor is not None:
        network_monitor.network_changed.connect(window._on_network_topology_changed)
    window.show()
    if recovery_notices:
        window.statusBar().showMessage(" · ".join(recovery_notices), 15000)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
