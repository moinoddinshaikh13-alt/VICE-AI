"""Launch the supplied VICE replacement desktop interface."""
import sys
from PySide6.QtWidgets import QApplication
from .main_window import ViceMainWindow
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
    # Keep the native filter alive for the full Qt event loop. On Windows resume,
    # it signals active Core Audio capture owners to reopen against current endpoints.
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
