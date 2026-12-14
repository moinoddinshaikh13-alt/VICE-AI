"""Launch the supplied VICE replacement desktop interface."""
import sys
from PySide6.QtWidgets import QApplication
from .main_window import ViceMainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("VICE AI")
    window = ViceMainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
