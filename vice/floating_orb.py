"""Small, user-movable always-on-top VICE orb window for the v10 shell."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import QWidget


class FloatingViceOrb(QWidget):
    """A lightweight visual companion; it owns no assistant/audio services."""

    restoreRequested = Signal()
    positionChanged = Signal(int, int)

    def __init__(self, size=64, parent=None):
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                         Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFixedSize(int(size), int(size))
        self.setToolTip("VICE — click to restore")
        self._drag_offset = None
        self._dragged = False

    def set_orb_size(self, size):
        size = max(44, min(104, int(size)))
        self.setFixedSize(size, size)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = min(self.width(), self.height())
        rect = self.rect().adjusted(3, 3, -3, -3)
        gradient = QRadialGradient(rect.center(), side * 0.49)
        gradient.setColorAt(0.0, QColor(116, 239, 255, 245))
        gradient.setColorAt(0.42, QColor(0, 190, 225, 230))
        gradient.setColorAt(0.78, QColor(94, 83, 255, 210))
        gradient.setColorAt(1.0, QColor(30, 20, 75, 35))
        painter.setPen(QColor(122, 236, 255, 190))
        painter.setBrush(gradient)
        painter.drawEllipse(rect)
        painter.setPen(QColor(235, 250, 255, 220))
        painter.drawEllipse(rect.adjusted(side * 0.29, side * 0.29,
                                          -side * 0.29, -side * 0.29))
        painter.end()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self._dragged = False
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            target = event.globalPosition().toPoint() - self._drag_offset
            screen = self.screen()
            if screen is not None:
                area = screen.availableGeometry()
                target.setX(max(area.left(), min(target.x(), area.right() - self.width() + 1)))
                target.setY(max(area.top(), min(target.y(), area.bottom() - self.height() + 1)))
            self.move(target)
            self._dragged = True
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._drag_offset is not None:
            self._drag_offset = None
            if self._dragged:
                self.positionChanged.emit(self.x(), self.y())
            else:
                self.restoreRequested.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)
