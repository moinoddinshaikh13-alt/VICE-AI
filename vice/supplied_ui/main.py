"""Launch the supplied VICE replacement desktop interface."""
import sys
from PySide6.QtWidgets import QApplication
from .main_window import ViceMainWindow
from .vice_backend import recover_gaming_mode_checkpoint


def main():
    recovery_notice = ""
    try:
        if recover_gaming_mode_checkpoint():
            recovery_notice = "Gaming Mode recovery complete · workflow scheduler preference restored."
    except Exception as exc:
        recovery_notice = (
            "Gaming Mode recovery needs attention · "
            f"{type(exc).__name__}: {exc}"
        )
    app = QApplication(sys.argv)
    app.setApplicationName("VICE AI")
    window = ViceMainWindow()
    window.show()
    if recovery_notice:
        window.statusBar().showMessage(recovery_notice, 15000)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
