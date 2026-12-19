"""Launch the supplied VICE replacement desktop interface."""
import sys
from PySide6.QtWidgets import QApplication
from .main_window import ViceMainWindow
from .vice_backend import recover_gaming_mode_checkpoint, recover_mode_power_checkpoint


def main():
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
    window = ViceMainWindow()
    window.show()
    if recovery_notices:
        window.statusBar().showMessage(" · ".join(recovery_notices), 15000)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
