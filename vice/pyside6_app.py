"""PySide6 desktop workspace for VICE.

This is the new presentation layer. It reuses VICE's existing config, Ollama
client and SQLite conversation store; background model calls never block Qt.
Computer-control and voice controls are intentionally wired in later migration
slices rather than faked in the UI.
"""
from __future__ import annotations

import logging
import math
import html
import threading

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot, Qt, QTimer, QUrl
from PySide6.QtGui import QTextCursor, QPainter, QColor, QPen, QRadialGradient, QAction
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPushButton,
    QSizePolicy, QTableWidget, QTableWidgetItem, QHeaderView, QTextBrowser,
    QMenu, QInputDialog,
    QVBoxLayout, QWidget,
)

from . import database
from .ai import OllamaClient
from .config import load_config
from .model_router import select_model_for_request, should_use_think
from .automation import add_reminder, list_reminders, cancel_reminder
from .apps import discover_applications
from .policy import PolicyBroker
from .agent import execute_approved

logger = logging.getLogger(__name__)

DARK_THEME = """
QMainWindow, QWidget#Root { background: #090D14; color: #E8EEF7; }
QWidget { color: #E8EEF7; font-family: "Segoe UI"; font-size: 10pt; }
QFrame#Sidebar { background: #0D1420; border-right: 1px solid #202B3A; }
QFrame#Topbar, QFrame#Composer { background: #101A28; border: 1px solid #243247; border-radius: 14px; }
QFrame#Hero { background: qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #101C31,stop:0.55 #11172B,stop:1 #17142D); border: 1px solid #2B3B5A; border-radius: 20px; }
QFrame#Card { background: #101A28; border: 1px solid #243247; border-radius: 16px; }
QLabel#Brand { color: #72E4D1; font-size: 17pt; font-weight: 800; letter-spacing: 2px; }
QLabel#Eyebrow { color: #7F93AA; font-size: 8pt; font-weight: 700; letter-spacing: 1px; }
QLabel#Title { color: #F3F6FC; font-size: 21pt; font-weight: 700; }
QLabel#Muted { color: #91A2B8; }
QPushButton { background: #182538; color: #DCE7F5; border: 1px solid #2B3C53;
 border-radius: 9px; padding: 9px 13px; font-weight: 600; }
QPushButton:hover { background: #22344B; border-color: #4D718E; }
QPushButton:pressed { background: #142033; }
QPushButton#Primary { background: #5CE0C5; color: #071713; border: 0; font-weight: 800; }
QPushButton#Primary:hover { background: #83F0DA; }
QPushButton#Nav { text-align: left; padding: 11px 13px; background: transparent; border: 0; color: #A8B7C9; }
QPushButton#Nav:checked { background: #17283A; color: #72E4D1; border-left: 3px solid #72E4D1; }
QLineEdit { background: #0B1420; color: #EDF4FB; border: 1px solid #2B3C53; border-radius: 10px; padding: 12px; selection-background-color: #347D78; }
QListWidget { background: transparent; border: 0; outline: 0; }
QListWidget::item { padding: 10px; margin: 2px 0; border-radius: 8px; color: #AFC0D2; }
QListWidget::item:selected { background: #1B3042; color: #72E4D1; }
QTextBrowser { background: transparent; border: 0; padding: 8px; }
QComboBox { background: #0B1420; border: 1px solid #2B3C53; border-radius: 8px; padding: 8px 10px; }
QSplitter::handle { background: #1A2738; width: 1px; }
"""

class SafeMarkdownBrowser(QTextBrowser):
    """Render local Markdown without loading remote or arbitrary file resources."""

    def loadResource(self, resource_type, name):
        url = QUrl(name)
        if url.scheme().casefold() != "qrc":
            return None
        return super().loadResource(resource_type, name)


class NeuralOrbWidget(QWidget):
    """Lightweight animated VICE orb; animation is visual-only and low-cost."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(174)
        self.setMaximumHeight(196)
        self._phase = 0.0
        self._active = False
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    def set_active(self, active: bool):
        self._active = bool(active)
        self.update()

    def _tick(self):
        self._phase = (self._phase + (0.045 if self._active else 0.018)) % (2 * math.pi)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        radius = min(66, h * 0.36)
        pulse = 1.0 + (0.045 if self._active else 0.018) * math.sin(self._phase * 2.0)
        r = radius * pulse
        halo = QRadialGradient(cx, cy, radius * 2.35)
        halo.setColorAt(0.0, QColor(57, 120, 190, 54))
        halo.setColorAt(0.48, QColor(87, 65, 190, 22))
        halo.setColorAt(1.0, QColor(8, 13, 22, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        painter.drawEllipse(int(cx - radius * 2.35), int(cy - radius * 1.35),
                            int(radius * 4.7), int(radius * 2.7))
        for index, (scale, alpha) in enumerate(((1.48, 70), (1.22, 105), (1.04, 150))):
            pen = QPen(QColor(87 + index * 28, 112 + index * 18, 255, alpha))
            pen.setWidthF(1.0 if index < 2 else 1.5)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(int(cx - r * scale), int(cy - r * scale),
                                int(r * 2 * scale), int(r * 2 * scale))
        core = QRadialGradient(cx - r * 0.28, cy - r * 0.32, r * 1.65)
        core.setColorAt(0.0, QColor(190, 235, 255, 245))
        core.setColorAt(0.22, QColor(93, 190, 255, 235))
        core.setColorAt(0.58, QColor(90, 91, 224, 225))
        core.setColorAt(1.0, QColor(22, 31, 79, 245))
        painter.setPen(QPen(QColor(129, 190, 255, 185), 1.2))
        painter.setBrush(core)
        painter.drawEllipse(int(cx - r), int(cy - r), int(r * 2), int(r * 2))
        painter.setPen(QPen(QColor(188, 231, 255, 175), 1.1))
        orbit = r * 1.62
        angle = self._phase
        px = cx + math.cos(angle) * orbit
        py = cy + math.sin(angle * 1.35) * orbit * 0.42
        painter.setBrush(QColor(117, 224, 255, 220))
        painter.drawEllipse(int(px - 3), int(py - 3), 6, 6)
        painter.end()


class _Signals(QObject):
    chunk = Signal(str)
    finished = Signal(str)
    failed = Signal(str)
    models = Signal(object)
    apps = Signal(object)
    result = Signal(object)

class _ChatTask(QRunnable):
    def __init__(self, client: OllamaClient, messages: list[dict[str, str]],
                 system_prompt: str, think: bool):
        super().__init__()
        self.client, self.messages = client, messages
        self.system_prompt, self.think = system_prompt, think
        self.signals = _Signals()
        self.cancel_event = threading.Event()
        self._response_lock = threading.Lock()
        self._response = None

    def _set_response(self, response):
        with self._response_lock:
            self._response = response

    def cancel(self):
        self.cancel_event.set()
        with self._response_lock:
            response = self._response
        if response is not None:
            try:
                response.close()
            except Exception:
                pass

    @Slot()
    def run(self):
        parts: list[str] = []
        try:
            answer = self.client.chat_stream(
                self.messages, self.system_prompt,
                lambda chunk: (parts.append(chunk), self.signals.chunk.emit(chunk)),
                think=self.think,
                cancel_event=self.cancel_event,
                on_response=self._set_response,
            )
            self.signals.finished.emit(answer)
        except Exception as exc:
            self.signals.failed.emit(str(exc))

class _ModelListTask(QRunnable):
    """Resolve installed Ollama models away from the Qt event thread."""
    def __init__(self, client):
        super().__init__()
        self.client = client
        self.signals = _Signals()

    @Slot()
    def run(self):
        try:
            self.signals.models.emit(self.client.available_models() or [])
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class _AppDiscoveryTask(QRunnable):
    def __init__(self):
        super().__init__()
        self.signals = _Signals()

    @Slot()
    def run(self):
        try:
            self.signals.apps.emit(discover_applications(refresh=True))
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class _ApprovedActionTask(QRunnable):
    def __init__(self, proposal):
        super().__init__()
        self.proposal = proposal
        self.signals = _Signals()

    @Slot()
    def run(self):
        try:
            self.signals.result.emit(execute_approved(self.proposal))
        except Exception as exc:
            self.signals.failed.emit(str(exc))


class ViceWindow(QMainWindow):
    """Polished PySide6 workspace backed by VICE's existing local services."""

    def __init__(self, *, config: dict | None = None, client=None):
        super().__init__()
        self.config = config or load_config()
        database.initialize()
        self.client = client or OllamaClient(
            self.config["ollama_base_url"], self.config["model"],
            self.config.get("request_timeout_seconds", 180),
        )
        self.pool = QThreadPool.globalInstance()
        self.policy = PolicyBroker()
        self.conversation_id = database.get_or_create_conversation()
        self.busy = False
        self._active_chat_task = None
        self._answer_parts: list[str] = []
        self._visible_messages: list[dict[str, str]] = []
        self._build()
        self._refresh_models()
        self._refresh_conversations()
        self._load_conversation(self.conversation_id)
        self.setWindowTitle("VICE — Personal AI Workspace")
        self.resize(1440, 900)
        self.setMinimumSize(1040, 680)
        self.setStyleSheet(DARK_THEME)

    def _build(self):
        root = QWidget()
        root.setObjectName("Root")
        self.setCentralWidget(root)
        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(238)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 24, 18, 20)
        side.setSpacing(12)
        brand = QLabel("VICE")
        brand.setObjectName("Brand")
        side.addWidget(brand)
        eyebrow = QLabel("PERSONAL INTELLIGENCE")
        eyebrow.setObjectName("Eyebrow")
        side.addWidget(eyebrow)
        side.addSpacing(22)
        self.new_chat_btn = QPushButton("+   New conversation")
        self.new_chat_btn.setObjectName("Primary")
        self.new_chat_btn.clicked.connect(self._new_conversation)
        side.addWidget(self.new_chat_btn)
        self.nav_buttons = {}
        for label in ("◈   Workspace", "⌘   Applications", "◷   Reminders",
                      "◇   Workflows", "⌁   Voice & devices", "▤   Activity"):
            button = QPushButton(label)
            button.setObjectName("Nav")
            button.setCheckable(True)
            button.setEnabled(label in {"◈   Workspace", "⌘   Applications", "◷   Reminders", "▤   Activity"})
            self.nav_buttons[label] = button
            if label == "⌘   Applications":
                button.clicked.connect(self._open_applications)
            elif label == "◷   Reminders":
                button.clicked.connect(self._open_reminders)
            elif label == "▤   Activity":
                button.clicked.connect(self._open_activity)
            side.addWidget(button)
        side.addSpacing(14)
        history_label = QLabel("RECENT CONVERSATIONS")
        history_label.setObjectName("Eyebrow")
        side.addWidget(history_label)
        self.conversation_search = QLineEdit()
        self.conversation_search.setPlaceholderText("Search conversations…")
        self.conversation_search.textChanged.connect(self._filter_conversations)
        side.addWidget(self.conversation_search)
        self.conversation_list = QListWidget()
        self.conversation_list.currentItemChanged.connect(self._conversation_selected)
        self.conversation_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.conversation_list.customContextMenuRequested.connect(self._conversation_context_menu)
        side.addWidget(self.conversation_list, 1)
        side.addWidget(QLabel("LOCAL • PRIVATE • OLLAMA"))
        outer.addWidget(sidebar)

        center = QWidget()
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(26, 20, 26, 22)
        center_layout.setSpacing(16)
        topbar = QFrame()
        topbar.setObjectName("Topbar")
        top = QHBoxLayout(topbar)
        self.status_label = QLabel("●  LOCAL CORE")
        self.status_label.setObjectName("Muted")
        top.addWidget(self.status_label)
        top.addStretch(1)
        self.model_box = QComboBox()
        self.model_box.setMinimumWidth(220)
        self.model_box.currentTextChanged.connect(self._model_selected)
        top.addWidget(QLabel("MODEL"))
        top.addWidget(self.model_box)
        self.mode_box = QComboBox()
        self.mode_box.addItems(["Auto", "Quick", "Think"])
        self.mode_box.setCurrentText(str(self.config.get("response_mode", "auto")).title())
        top.addWidget(self.mode_box)
        center_layout.addWidget(topbar)

        heading = QVBoxLayout()
        heading.setSpacing(5)
        title = QLabel("Good to see you.")
        title.setObjectName("Title")
        heading.addWidget(title)
        subtitle = QLabel("Your local intelligence workspace is ready.")
        subtitle.setObjectName("Muted")
        heading.addWidget(subtitle)
        center_layout.addLayout(heading)

        hero = QFrame()
        hero.setObjectName("Hero")
        hero_layout = QVBoxLayout(hero)
        hero_layout.setContentsMargins(18, 7, 18, 12)
        hero_layout.setSpacing(2)
        self.orb = NeuralOrbWidget()
        hero_layout.addWidget(self.orb, alignment=Qt.AlignmentFlag.AlignHCenter)
        orb_caption = QLabel("VICE  •  PERSONAL AI")
        orb_caption.setObjectName("Eyebrow")
        orb_caption.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        hero_layout.addWidget(orb_caption)
        self.orb_status = QLabel("Standing by • Type a message")
        self.orb_status.setObjectName("Muted")
        self.orb_status.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        hero_layout.addWidget(self.orb_status)
        center_layout.addWidget(hero)

        self.transcript = SafeMarkdownBrowser()
        self.transcript.setOpenExternalLinks(False)
        self.transcript.setOpenLinks(False)
        self.transcript.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.transcript.customContextMenuRequested.connect(self._transcript_context_menu)
        self.transcript.setPlaceholderText("Your conversation will appear here.")
        self.transcript.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        center_layout.addWidget(self.transcript, 1)

        composer = QFrame()
        composer.setObjectName("Composer")
        compose = QHBoxLayout(composer)
        self.prompt = QLineEdit()
        self.prompt.setPlaceholderText("Ask VICE anything…")
        self.prompt.returnPressed.connect(self._send)
        compose.addWidget(self.prompt, 1)
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.setVisible(False)
        self.stop_btn.clicked.connect(self._stop_generation)
        compose.addWidget(self.stop_btn)
        self.send_btn = QPushButton("Send  ↗")
        self.send_btn.setObjectName("Primary")
        self.send_btn.clicked.connect(self._send)
        compose.addWidget(self.send_btn)
        center_layout.addWidget(composer)
        outer.addWidget(center, 1)

        inspector = QFrame()
        inspector.setObjectName("Sidebar")
        inspector.setFixedWidth(250)
        inspect = QVBoxLayout(inspector)
        inspect.setContentsMargins(18, 26, 18, 20)
        inspect.setSpacing(14)
        info_title = QLabel("SYSTEM PULSE")
        info_title.setObjectName("Eyebrow")
        inspect.addWidget(info_title)
        self.core_card = self._info_card("LOCAL MODEL", self.client.model)
        inspect.addWidget(self.core_card)
        self.db_card = self._info_card("CONVERSATION STORE", "SQLite • ready")
        inspect.addWidget(self.db_card)
        self.voice_card = self._info_card("VOICE ENGINE", "Not connected in this UI slice")
        inspect.addWidget(self.voice_card)
        self.action_card = self._info_card("ACTION BROKER", "Approval gate available")
        inspect.addWidget(self.action_card)
        quick_title = QLabel("QUICK ACCESS")
        quick_title.setObjectName("Eyebrow")
        inspect.addWidget(quick_title)
        for label, handler in (("Open applications", self._open_applications),
                               ("Manage reminders", self._open_reminders),
                               ("View activity", self._open_activity)):
            shortcut = QPushButton(label)
            shortcut.clicked.connect(handler)
            inspect.addWidget(shortcut)
        inspect.addStretch(1)
        hint = QLabel("Capabilities are shown only when the matching service is connected.")
        hint.setWordWrap(True)
        hint.setObjectName("Muted")
        inspect.addWidget(hint)
        outer.addWidget(inspector)

    @staticmethod
    def _info_card(label: str, value: str) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        layout = QVBoxLayout(card)
        key = QLabel(label)
        key.setObjectName("Eyebrow")
        val = QLabel(value)
        val.setWordWrap(True)
        val.setObjectName("Muted")
        layout.addWidget(key)
        layout.addWidget(val)
        card.value_label = val
        return card

    def _refresh_models(self):
        current = self.client.model
        # Keep the configured model visible immediately; installed-model
        # discovery is asynchronous and may take several seconds or fail when
        # Ollama is starting. The selector must never appear blank meanwhile.
        self.model_box.blockSignals(True)
        self.model_box.clear()
        if current:
            self.model_box.addItem(current)
            self.model_box.setCurrentText(current)
        self.model_box.blockSignals(False)
        self.model_box.setEnabled(bool(current))
        self.status_label.setText("●  CHECKING LOCAL MODELS")
        task = _ModelListTask(self.client)
        task.signals.models.connect(self._on_models_loaded)
        task.signals.failed.connect(self._on_models_failed)
        self.pool.start(task)

    @Slot(object)
    def _on_models_loaded(self, installed):
        current = self.client.model
        values = sorted(str(item) for item in installed)
        if current not in values:
            values.insert(0, current)
        self.model_box.blockSignals(True)
        self.model_box.clear()
        self.model_box.addItems(values or [current])
        self.model_box.setCurrentText(current)
        self.model_box.blockSignals(False)
        self.model_box.setEnabled(bool(self.model_box.count()) and not self.busy)
        if not self.busy:
            self.status_label.setText("●  LOCAL CORE • READY")

    @Slot(str)
    def _on_models_failed(self, message):
        # Keep the configured model selectable when Ollama is offline.
        self.model_box.blockSignals(True)
        self.model_box.clear()
        self.model_box.addItem(self.client.model)
        self.model_box.blockSignals(False)
        self.model_box.setEnabled(not self.busy)
        if not self.busy:
            self.status_label.setText("●  OLLAMA UNAVAILABLE")
        logger.warning("Could not query local Ollama models: %s", message)

    def _model_selected(self, model: str):
        if model:
            self.client.model = model
            self.core_card.value_label.setText(model)

    def _refresh_conversations(self):
        selected = self.conversation_id
        self.conversation_list.blockSignals(True)
        self.conversation_list.clear()
        for item in database.list_conversations():
            row = QListWidgetItem(item["display_title"])
            row.setData(Qt.UserRole, item["id"])
            self.conversation_list.addItem(row)
            if item["id"] == selected:
                self.conversation_list.setCurrentItem(row)
        self.conversation_list.blockSignals(False)

    def _load_conversation(self, conversation_id: int):
        self.conversation_id = int(conversation_id)
        self._visible_messages = list(database.recent_messages(100, self.conversation_id))
        self._render_transcript()
        self._refresh_conversations()

    @staticmethod
    def _markdown_escape_user_text(value: str) -> str:
        # Escape HTML first, then Markdown punctuation, so user input remains literal.
        escaped = html.escape(str(value), quote=False)
        special = "\\\\`*_{}[]()#+-.!|"
        return "".join("\\\\" + char if char in special else char for char in escaped)

    def _render_transcript(self):
        scrollbar = self.transcript.verticalScrollBar()
        was_at_bottom = scrollbar.value() >= scrollbar.maximum() - 4
        previous_scroll = scrollbar.value()
        blocks = []
        for message in self._visible_messages:
            role = message.get("role", "assistant")
            content = str(message.get("content", ""))
            if role == "user":
                rendered = self._markdown_escape_user_text(content)
                blocks.append(f"#### YOU\\n\\n{rendered}")
            else:
                # Preserve Markdown formatting but escape raw HTML from model output.
                safe_content = html.escape(content, quote=False)
                blocks.append(f"#### VICE\\n\\n{safe_content}")
        self.transcript.document().setDefaultStyleSheet(
            "body { color: #E8EEF7; } "
            "h4 { color: #9DB4CC; font-size: 9pt; margin-top: 10px; margin-bottom: 4px; } "
            "pre { background: #0B1420; border: 1px solid #2B3C53; padding: 10px; } "
            "code { font-family: Consolas, monospace; color: #9FE8DA; } "
            "a { color: #72E4D1; }"
        )
        self.transcript.setMarkdown("\\n\\n---\\n\\n".join(blocks))
        if was_at_bottom:
            self.transcript.moveCursor(QTextCursor.MoveOperation.End)
            self.transcript.ensureCursorVisible()
        else:
            scrollbar.setValue(min(previous_scroll, scrollbar.maximum()))

    def _transcript_context_menu(self, position):
        menu = self.transcript.createStandardContextMenu()
        menu.addSeparator()
        copy_response = QAction("Copy latest VICE response", menu)
        copy_response.setEnabled(any(
            item.get("role") == "assistant" and item.get("content")
            for item in self._visible_messages
        ))
        copy_response.triggered.connect(self._copy_latest_response)
        menu.addAction(copy_response)
        menu.exec(self.transcript.mapToGlobal(position))

    def _copy_latest_response(self):
        for item in reversed(self._visible_messages):
            if item.get("role") == "assistant" and item.get("content"):
                QApplication.clipboard().setText(str(item["content"]))
                self.status_label.setText("●  RESPONSE COPIED")
                return

    def _conversation_selected(self, current, _previous):
        if current is not None and not self.busy:
            self._load_conversation(current.data(Qt.UserRole))

    def _filter_conversations(self, query: str):
        term = str(query or "").strip().casefold()
        for index in range(self.conversation_list.count()):
            item = self.conversation_list.item(index)
            item.setHidden(term not in item.text().casefold())

    def _conversation_context_menu(self, position):
        item = self.conversation_list.itemAt(position)
        if item is None or self.busy:
            return
        menu = QMenu(self)
        rename_action = menu.addAction("Rename conversation")
        delete_action = menu.addAction("Delete conversation")
        selected = menu.exec(self.conversation_list.mapToGlobal(position))
        conversation_id = int(item.data(Qt.UserRole))
        if selected == rename_action:
            self._rename_conversation(conversation_id, item.text())
        elif selected == delete_action:
            self._delete_conversation(conversation_id)

    def _rename_conversation(self, conversation_id: int, current_title: str):
        title, accepted = QInputDialog.getText(
            self, "Rename conversation", "Conversation title:",
            QLineEdit.EchoMode.Normal, current_title,
        )
        if not accepted:
            return
        try:
            if not database.rename_conversation(conversation_id, title):
                QMessageBox.information(self, "Not renamed", "That conversation no longer exists.")
                return
            self._refresh_conversations()
            self._filter_conversations(self.conversation_search.text())
        except Exception as exc:
            QMessageBox.warning(self, "Could not rename conversation", str(exc))

    def _delete_conversation(self, conversation_id: int):
        answer = QMessageBox.question(
            self, "Delete conversation",
            "Delete this conversation and its messages permanently?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if not database.delete_conversation(conversation_id):
                QMessageBox.information(self, "Not deleted", "That conversation no longer exists.")
                return
            if int(conversation_id) == self.conversation_id:
                self.conversation_id = database.create_conversation()
                self._load_conversation(self.conversation_id)
            else:
                self._refresh_conversations()
                self._filter_conversations(self.conversation_search.text())
        except Exception as exc:
            QMessageBox.warning(self, "Could not delete conversation", str(exc))

    def _new_conversation(self):
        if self.busy:
            return
        self.conversation_id = database.create_conversation()
        self._load_conversation(self.conversation_id)
        self.prompt.setFocus()

    def _append_message(self, role: str, content: str):
        self._visible_messages.append({"role": role, "content": str(content)})
        self._render_transcript()

    def _send(self):
        if self.busy:
            return
        text = self.prompt.text().strip()
        if not text:
            return
        self.prompt.clear()
        self.busy = True
        self.send_btn.setEnabled(False)
        self.status_label.setText("●  GENERATING LOCALLY")
        self.orb.set_active(True)
        self.orb_status.setText("Thinking • local model active")
        try:
            database.add_message("user", text, self.conversation_id)
        except Exception as exc:
            logger.exception("Could not save the user's message")
            self._append_message("user", text)
            self._append_message("assistant", f"Unable to save this message locally: {exc}")
            self._finish_request(error=True)
            return
        self._append_message("user", text)
        self._append_message("assistant", "")
        try:
            history = database.recent_messages(30, self.conversation_id)
            mode = self.mode_box.currentText().lower()
            think = should_use_think(text, mode)
            selected = select_model_for_request(text, self.config, self.client, mode=mode)
        except Exception as exc:
            logger.exception("Could not prepare the local chat request")
            self._visible_messages[-1]["content"] = f"Unable to prepare the request: {exc}"
            self._render_transcript()
            self._finish_request(error=True)
            return
        self.client.model = selected
        if self.model_box.findText(selected) < 0:
            self.model_box.addItem(selected)
        self.model_box.blockSignals(True)
        self.model_box.setCurrentText(selected)
        self.model_box.blockSignals(False)
        self.core_card.value_label.setText(selected)
        task = _ChatTask(self.client, history, self.config.get("system_prompt", ""), think)
        task.signals.chunk.connect(self._on_chunk)
        task.signals.finished.connect(self._on_finished)
        task.signals.failed.connect(self._on_failed)
        self._answer_parts = []
        self._active_chat_task = task
        self.new_chat_btn.setEnabled(False)
        self.conversation_list.setEnabled(False)
        self.model_box.setEnabled(False)
        self.mode_box.setEnabled(False)
        self.stop_btn.setVisible(True)
        self.stop_btn.setEnabled(True)
        try:
            self.pool.start(task)
        except Exception as exc:
            logger.exception("Could not start the local chat worker")
            self._on_failed(f"Could not start the local chat worker: {exc}")

    def _stop_generation(self):
        task = self._active_chat_task
        if task is None:
            return
        self.stop_btn.setEnabled(False)
        self.status_label.setText("●  STOPPING GENERATION")
        try:
            task.cancel()
        except Exception:
            # The cancellation event is already set; the worker will stop at
            # its next stream boundary even if closing the socket failed.
            logger.exception("Could not close the active response while stopping generation")

    @Slot(str)
    def _on_chunk(self, chunk: str):
        self._answer_parts.append(chunk)
        if self._visible_messages and self._visible_messages[-1].get("role") == "assistant":
            self._visible_messages[-1]["content"] = "".join(self._answer_parts)
            self._render_transcript()

    @Slot(str)
    def _on_finished(self, answer: str):
        answer = str(answer or "")
        if not answer.strip():
            answer = "The local model returned an empty response. Please try again."
        if self._visible_messages and self._visible_messages[-1].get("role") == "assistant":
            self._visible_messages[-1]["content"] = answer
        try:
            database.add_message("assistant", answer, self.conversation_id)
        except Exception as exc:
            logger.exception("Could not persist the assistant response")
            if self._visible_messages and self._visible_messages[-1].get("role") == "assistant":
                self._visible_messages[-1]["content"] += (
                    f"\n\n*This response could not be saved to conversation history: {exc}*"
                )
            self._render_transcript()
            self._finish_request(error=True)
            return
        self._render_transcript()
        self._finish_request()

    @Slot(str)
    def _on_failed(self, message: str):
        failure = f"Unable to complete the request: {message}"
        if self._visible_messages and self._visible_messages[-1].get("role") == "assistant":
            self._visible_messages[-1]["content"] = failure
        else:
            self._visible_messages.append({"role": "assistant", "content": failure})
        self._render_transcript()
        self._finish_request(error=True)

    def _open_applications(self):
        """Discover and launch local applications through VICE's approval broker."""
        dialog = QDialog(self)
        dialog.setWindowTitle("VICE — Applications")
        dialog.resize(620, 620)
        layout = QVBoxLayout(dialog)
        heading = QLabel("APPLICATION LIBRARY")
        heading.setObjectName("Title")
        layout.addWidget(heading)
        description = QLabel("Discovered local apps and games. Launches require explicit approval and use VICE's policy broker.")
        description.setObjectName("Muted")
        description.setWordWrap(True)
        layout.addWidget(description)
        search = QLineEdit()
        search.setPlaceholderText("Filter applications…")
        layout.addWidget(search)
        items = QListWidget()
        layout.addWidget(items, 1)
        controls = QHBoxLayout()
        refresh = QPushButton("Refresh library")
        launch = QPushButton("Launch selected")
        launch.setObjectName("Primary")
        controls.addWidget(refresh)
        controls.addStretch(1)
        controls.addWidget(launch)
        layout.addLayout(controls)
        status = QLabel("Discovering installed applications…")
        status.setObjectName("Muted")
        layout.addWidget(status)

        inventory = {}

        def populate(found):
            inventory.clear()
            inventory.update(found)
            items.clear()
            for name, command in sorted(found.items()):
                row = QListWidgetItem(name.title())
                row.setData(Qt.UserRole, (name, command))
                items.addItem(row)
            status.setText(f"{len(found)} launch entries discovered locally.")

        def filter_items(value):
            term = value.strip().casefold()
            for index in range(items.count()):
                row = items.item(index)
                row.setHidden(term not in row.text().casefold())

        def discover():
            status.setText("Scanning Start Menu, registered apps and supported game libraries…")
            refresh.setEnabled(False)
            task = _AppDiscoveryTask()
            task.signals.apps.connect(lambda found: (populate(found), refresh.setEnabled(True)))
            task.signals.failed.connect(lambda message: (status.setText(f"Discovery failed: {message}"), refresh.setEnabled(True)))
            self.pool.start(task)

        def launch_selected():
            row = items.currentItem()
            if row is None:
                QMessageBox.information(dialog, "Select an application", "Choose an application first.")
                return
            name, command = row.data(Qt.UserRole)
            try:
                proposal = self.policy.propose_open(name, command)
                answer = QMessageBox.question(
                    dialog, "Approve application launch",
                    f"Allow VICE to launch {name.title()}?\n\n"
                    f"Command: {' '.join(command)}\n\n"
                    "This approval is one-use and expires automatically.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    self.policy.reject(proposal.action_id)
                    status.setText("Launch cancelled; no application was started.")
                    return
                approved = self.policy.approve(proposal.action_id, proposal.fingerprint)
                launch.setEnabled(False)
                status.setText(f"Launching {name.title()}…")
                task = _ApprovedActionTask(approved)
                task.signals.result.connect(
                    lambda result: (status.setText(str(result)), launch.setEnabled(True))
                )
                task.signals.failed.connect(
                    lambda message: (status.setText(f"Launch failed: {message}"), launch.setEnabled(True))
                )
                self.pool.start(task)
            except Exception as exc:
                QMessageBox.warning(dialog, "Launch not approved", str(exc))

        search.textChanged.connect(filter_items)
        refresh.clicked.connect(discover)
        launch.clicked.connect(launch_selected)
        discover()
        dialog.exec()

    def _open_reminders(self):
        """Open the real local reminder manager backed by VICE's reminder service."""
        dialog = QDialog(self)
        dialog.setWindowTitle("VICE — Reminders")
        dialog.resize(760, 520)
        layout = QVBoxLayout(dialog)
        heading = QLabel("REMINDERS")
        heading.setObjectName("Title")
        layout.addWidget(heading)
        note = QLabel("Times must include a timezone offset, for example 2026-12-14T09:00:00+05:30.")
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QHBoxLayout()
        content = QLineEdit()
        content.setPlaceholderText("What should VICE remind you about?")
        due = QLineEdit()
        due.setPlaceholderText("YYYY-MM-DDTHH:MM:SS+05:30")
        form.addWidget(content, 2)
        form.addWidget(due, 2)
        add = QPushButton("Add reminder")
        add.setObjectName("Primary")
        form.addWidget(add)
        layout.addLayout(form)
        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["ID", "Reminder", "Due (UTC)", "Status"])
        table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(table, 1)
        actions = QHBoxLayout()
        cancel = QPushButton("Cancel selected")
        close = QPushButton("Close")
        actions.addWidget(cancel)
        actions.addStretch(1)
        actions.addWidget(close)
        layout.addLayout(actions)

        def refresh():
            rows = list_reminders()
            table.setRowCount(len(rows))
            for row_index, item in enumerate(rows):
                values = (item["id"], item["content"], item["due_at"], item["status"])
                for col, value in enumerate(values):
                    table.setItem(row_index, col, QTableWidgetItem(str(value)))
            table.resizeColumnsToContents()

        def create():
            try:
                reminder_id = add_reminder(content.text(), due.text())
                refresh()
                content.clear()
                due.clear()
                QMessageBox.information(dialog, "Reminder saved", f"Reminder #{reminder_id} was saved locally.")
            except Exception as exc:
                QMessageBox.warning(dialog, "Could not add reminder", str(exc))

        def cancel_selected():
            row = table.currentRow()
            if row < 0 or table.item(row, 0) is None:
                QMessageBox.information(dialog, "Select a reminder", "Choose a pending reminder first.")
                return
            reminder_id = int(table.item(row, 0).text())
            if cancel_reminder(reminder_id):
                refresh()
            else:
                QMessageBox.information(dialog, "Not cancelled", "This reminder is no longer pending.")

        add.clicked.connect(create)
        cancel.clicked.connect(cancel_selected)
        close.clicked.connect(dialog.accept)
        refresh()
        dialog.exec()

    def _open_activity(self):
        """Show the existing local audit log without inventing activity."""
        from .database import list_audit_events
        dialog = QDialog(self)
        dialog.setWindowTitle("VICE — Activity")
        dialog.resize(820, 540)
        layout = QVBoxLayout(dialog)
        heading = QLabel("LOCAL ACTIVITY")
        heading.setObjectName("Title")
        layout.addWidget(heading)
        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(["Time (UTC)", "Event", "Details", "Action ID"])
        table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        layout.addWidget(table, 1)
        buttons = QHBoxLayout()
        refresh_button = QPushButton("Refresh")
        close = QPushButton("Close")
        buttons.addWidget(refresh_button)
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout.addLayout(buttons)

        def refresh():
            rows = list_audit_events(100)
            table.setRowCount(len(rows))
            for row_index, item in enumerate(rows):
                values = (item["created_at"], item["event"], item["details"], item["action_id"])
                for col, value in enumerate(values):
                    table.setItem(row_index, col, QTableWidgetItem(str(value or "")))
            table.resizeColumnsToContents()

        refresh_button.clicked.connect(refresh)
        close.clicked.connect(dialog.accept)
        refresh()
        dialog.exec()

    def closeEvent(self, event):
        task = self._active_chat_task
        if task is not None:
            try:
                task.cancel()
            except Exception:
                logger.exception("Could not cancel the active local generation during shutdown")
            finally:
                self._active_chat_task = None
        super().closeEvent(event)

    def _finish_request(self, error=False):
        self.busy = False
        self._active_chat_task = None
        self.send_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.stop_btn.setVisible(False)
        self.new_chat_btn.setEnabled(True)
        self.conversation_list.setEnabled(True)
        self.model_box.setEnabled(bool(self.model_box.count()))
        self.mode_box.setEnabled(True)
        self.status_label.setText("●  LOCAL CORE • READY" if not error else "●  REQUEST FAILED")
        self.orb.set_active(False)
        self.orb_status.setText("Standing by • Type a message" if not error else "Request failed • Check local model status")
        try:
            self._refresh_conversations()
        except Exception:
            logger.exception("Could not refresh the conversation list after generation")
        self.prompt.setFocus()

def run_pyside6():
    """Start the PySide6 UI without changing the legacy Tkinter entry point yet."""
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("VICE")
    window = ViceWindow()
    window.show()
    return app.exec()
