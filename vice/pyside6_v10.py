"""VICE v10 PySide6 presentation layer.

This module composes the approved three-column experience over the existing
VICEWindow service/controller implementation. Backend policy, persistence,
model routing, GFG automation and voice services remain authoritative.
"""
from __future__ import annotations

import os
import math
import logging
import threading
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QSize, QRect, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QRadialGradient, QPixmap, QIcon, QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton,
    QProgressBar, QSlider, QStackedWidget, QSizePolicy, QListView, QTextBrowser, QTextEdit, QVBoxLayout, QWidget,
)

from .pyside6_app import (
    ViceWindow, _Signals, _AppDiscoveryTask,
    _ApprovedActionTask, _vice_icon,
)
from .neural_orb_widget import NeuralOrbWidget as SuppliedNeuralOrbWidget, OrbState
from .wakeword import WakeWordListener
from .automation import add_reminder, list_reminders, delete_reminder, update_reminder
from .gfg_scheduler import schedule_gfg_class, list_gfg_schedules, cancel_gfg_schedule
from .gfg_wake_tasks import remove_gfg_wake_task, register_gfg_wake_task
from .config import save_config_updates, database_encryption_enabled
from .notification_settings import set_notifications_enabled
from .startup import startup_status, enable_startup, disable_startup
from .v10_theme_studio import install_theme_studio
from .permission_policy import requires_confirmation
from .floating_orb import FloatingViceOrb
from .apps import launch_result_is_process_verified

logger = logging.getLogger(__name__)

V10_QSS = """
QMainWindow, QWidget#Root { background:#090C12; color:#E8EEF7; }
QWidget { color:#E8EEF7; font-family:"Segoe UI"; font-size:10pt; }
QFrame#V10Left, QFrame#V10Right { background:#0C111B; border:1px solid #1C293B; }
QFrame#V10Left { border-left:0; border-top:0; border-bottom:0; }
QFrame#V10Right { border-right:0; border-top:0; border-bottom:0; }
QFrame#V10Card { background:#111622; border:1px solid #202D40; border-radius:13px; }
QFrame#V10Composer { background:#111927; border:1px solid #2B3C54; border-radius:18px; }
QLabel#V10Brand { color:#F3F7FC; font-size:20pt; font-weight:800; letter-spacing:3px; }
QLabel#V10Title { color:#F3F7FC; font-size:19pt; font-weight:700; }
QLabel#V10Section { color:#8494AA; font-size:8pt; font-weight:800; letter-spacing:1.4px; }
QLabel#V10Muted { color:#8C9BB0; }
QLabel#V10Metric { color:#EAF4FF; font-size:13pt; font-weight:700; }
QPushButton { background:#151E2C; border:1px solid #29384D; border-radius:10px;
 padding:9px 12px; color:#DDE8F7; }
QPushButton:hover { border-color:#00BFD7; background:#192638; }
QPushButton:checked { background:#102A35; border:1px solid #00CFE8; color:#7CEEFF; }
QPushButton#V10Primary { background:#00CFE8; color:#06121A; border:0; font-weight:800; }
QPushButton#V10Danger { color:#FF9C9C; border:1px solid #743D4A; background:#24151D; }
QLineEdit { background:#0B121D; border:1px solid #29384D; border-radius:13px;
 padding:12px 14px; color:#F1F6FC; selection-background-color:#007E98; }
QTextBrowser { background:transparent; border:0; padding:8px; }
QComboBox { background:#111B2A; border:1px solid #2A3A51; border-radius:9px; padding:8px; }
QCheckBox { spacing:8px; color:#C8D6E8; }
QCheckBox::indicator { width:17px; height:17px; }
QListWidget { background:transparent; border:0; outline:0; }
QListWidget::item { padding:9px 10px; border-radius:8px; color:#AAB9CC; }
QListWidget::item:selected { background:#132B3A; color:#75E9F8; }
QPushButton#V10Nav { min-height:22px; max-height:22px; padding:8px 10px; text-align:left;
 background:transparent; border:1px solid transparent; border-radius:9px; color:#AAB9CC; }
QPushButton#V10Nav:hover { background:#141F2E; border-color:#26364B; color:#E5F0FC; }
QPushButton#V10Nav:checked { background:#132B3A; border-color:#24485A; color:#75E9F8; }
QFrame#V10RecentContainer { background:#0A111C; border:1px solid #26364B; border-radius:12px; }
QLineEdit#V10RecentSearch { min-height:20px; max-height:20px; padding:3px 7px;
 background:#0D1724; border:1px solid #26364B; border-radius:8px; font-size:8pt; }
QListWidget#V10RecentList::item { padding:5px 7px; min-height:28px; border-radius:7px; }
"""

def _microphone_icon(color="#B8C9DD"):
    """Draw a clean capsule, stem and base microphone glyph as a vector icon."""
    pixmap = QPixmap(28, 28)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color), 2.0, Qt.PenStyle.SolidLine,
               Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawRoundedRect(QRectF(10, 3, 8, 14), 4, 4)
    painter.drawArc(QRectF(6, 8, 16, 13), 180 * 16, 180 * 16)
    painter.drawLine(14, 21, 14, 24)
    painter.drawLine(9, 24, 19, 24)
    painter.end()
    return QIcon(pixmap)


class V10NeuralOrbWidget(SuppliedNeuralOrbWidget):
    """VICE adapter for the supplied OpenGL orb; audio remains owned by VICE."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(320, 160)
        self.setMaximumHeight(280)
        self._rendering_enabled = True
        self._active = False

    def set_mode(self, mode):
        try:
            resolved = OrbState(str(mode or "idle").lower())
        except ValueError:
            resolved = OrbState.IDLE
        self.set_state(resolved)
        self._active = resolved != OrbState.IDLE

    def set_audio_level(self, level):
        # VICE's existing capture callback supplies normalized RMS, not FFT bins.
        # Preserve that real envelope and derive restrained band weights for the shader.
        try:
            rms = max(0.0, min(1.0, float(level)))
        except (TypeError, ValueError):
            rms = 0.0
        self.set_audio_levels(rms, rms * 0.72, rms * 0.48, rms * 0.28)

    def set_active(self, active):
        self._active = bool(active)

    def set_rendering_enabled(self, enabled):
        self._rendering_enabled = bool(enabled)
        if self._rendering_enabled:
            if not self._timer.isActive():
                self._last_ns = self._clock.nsecsElapsed()
                self._timer.start(17)
            self.update()
        elif self._timer.isActive():
            self._timer.stop()

    def set_speaking_output_active(self, active):
        self._active = bool(active)
        if not active:
            self.set_tts_amplitude(0.0)

    def _tick(self):
        super()._tick()
        if self._target_state == OrbState.SPEAKING:
            # VICE's current speech service exposes a speaking state, not PCM amplitude.
            # Drive the orb's harmonic pulse envelope while that real state is active.
            envelope = 0.48 + 0.34 * (0.5 + 0.5 * math.sin(self._elapsed * 7.6))
            self.set_tts_amplitude(envelope)
        else:
            self.set_tts_amplitude(0.0)


class ViceV10Window(ViceWindow):
    """Approved VICE v10 shell with existing VICE services and workflows."""

    def __init__(self, *, config=None, client=None):
        super().__init__(config=config, client=client)
        self._floating_orb = None
        self._floating_orb_animation = None
        self._floating_orb_transitioning = False
        self._connected_screens = set()
        self.setWindowTitle("VICE — Personal AI")
        self.setMinimumSize(1180, 760)
        self.resize(1600, 980)
        self.setStyleSheet(V10_QSS)
        self.setWindowIcon(_vice_icon())
        self._bind_display_change_signals()

    def _bind_display_change_signals(self):
        app = QGuiApplication.instance()
        if app is None:
            return
        app.screenAdded.connect(self._on_display_topology_changed)
        app.screenRemoved.connect(self._on_display_topology_changed)
        for screen in app.screens():
            identity = id(screen)
            if identity in self._connected_screens:
                continue
            self._connected_screens.add(identity)
            screen.availableGeometryChanged.connect(self._on_display_geometry_changed)

    def _on_display_topology_changed(self, *_args):
        self._bind_display_change_signals()
        self._clamp_floating_orb_position()

    def _on_display_geometry_changed(self, *_args):
        self._clamp_floating_orb_position()

    def _build(self):
        super()._build()
        self._install_v10_shell()

    def _install_v10_shell(self):
        root = self.centralWidget()
        outer = root.layout()
        old_left = self.sidebar
        center = outer.itemAt(1).widget()
        center_layout = center.layout()

        # Detach the existing workspace widgets; retain their signal wiring.
        items = []
        while center_layout.count():
            item = center_layout.takeAt(0)
            if item.widget() is not None:
                items.append(item.widget())
            elif item.layout() is not None:
                items.append(item.layout())
        topbar = next((x for x in items if isinstance(x, QWidget) and x.objectName() == "Topbar"), None)
        hero = self.hero
        old_orb = self.orb
        new_orb = V10NeuralOrbWidget(hero)
        hero.layout().replaceWidget(old_orb, new_orb)
        old_orb.hide()
        old_orb.setParent(None)
        self.orb = new_orb
        voice_transcript = self.transcript
        voice_composer = self.prompt.parentWidget()
        pipeline = next((x for x in items if isinstance(x, QWidget) and x is not topbar and x is not hero and x is not voice_transcript and x is not voice_composer), None)
        heading = next((x for x in items if hasattr(x, "addWidget")), None)

        # Keep the existing status header, but move model controls into the right rail.
        if topbar is None:
            topbar = QWidget()
            top_layout = QHBoxLayout(topbar)
            top_layout.addWidget(self.status_label)
            top_layout.addStretch(1)
        top_layout = topbar.layout()
        if top_layout is not None:
            for index in reversed(range(top_layout.count())):
                item = top_layout.itemAt(index)
                widget = item.widget() if item is not None else None
                if widget is None:
                    continue
                if widget in (self.model_box, self.mode_box, self.unload_model_btn) or (
                    isinstance(widget, QLabel) and widget.text() == "MODEL"
                ):
                    top_layout.removeWidget(widget)
                    widget.setParent(None)
        self.mode_box.hide()

        # The old chat dialog is no longer a separate window. Its persistent
        # conversation list and New Chat action become the Chats submenu.
        self.chat_dialog.hide()
        self.conversation_search.hide()
        self.new_chat_btn.setText("New Chat")
        self.new_chat_btn.setObjectName("V10Primary")

        # Rebuild the left navigation rail without deleting any controller-owned widgets.
        left = QFrame()
        left.setObjectName("V10Left")
        left.setFixedWidth(250)
        side = QVBoxLayout(left)
        side.setContentsMargins(14, 18, 14, 18)
        side.setSpacing(9)
        brand_row = QHBoxLayout()
        self.sidebar_toggle = QPushButton("☰")
        self.sidebar_toggle.setFixedWidth(38)
        self.sidebar_toggle.setToolTip("Collapse sidebar")
        self.sidebar_toggle.clicked.connect(self._toggle_sidebar)
        brand = QLabel("VICE")
        brand.setObjectName("V10Brand")
        self.brand_label = brand
        brand_row.addWidget(self.sidebar_toggle)
        brand_row.addWidget(brand, 1)
        side.addLayout(brand_row)
        side.addSpacing(18)
        self.sidebar_eyebrow = QLabel("PERSONAL AI")
        self.sidebar_eyebrow.setObjectName("V10Section")
        side.addWidget(self.sidebar_eyebrow)

        self.nav_buttons = {}
        self.nav_group = QButtonGroup(left)
        self.nav_group.setExclusive(True)
        self._nav_rows = {}
        self._chats_expanded = False
        def nav_button(key, label, callback):
            button = QPushButton(label)
            button.setCheckable(True)
            self.nav_group.addButton(button)
            button.setObjectName("V10Nav")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(callback)
            self.nav_buttons[key] = button
            side.addWidget(button)
            return button

        self.voice_nav = nav_button("Voice", "◉   Voice", self._show_workspace)
        self.chats_nav = nav_button("Chats", "▤   Chats", self._open_chats_panel)

        # Recent conversations live in their own bounded panel. Only the list
        # scrolls; the primary navigation above and below it remains stationary.
        self.recent_container = QFrame(left)
        self.recent_container.setObjectName("V10RecentContainer")
        recent_layout = QVBoxLayout(self.recent_container)
        recent_layout.setContentsMargins(9, 9, 9, 9)
        recent_layout.setSpacing(7)
        recent_header = QHBoxLayout()
        recent_header.setContentsMargins(2, 0, 2, 0)
        self.recent_label = QLabel("RECENT")
        self.recent_label.setObjectName("V10Section")
        recent_header.addWidget(self.recent_label, 1)
        self.recent_search = QLineEdit()
        self.recent_search.setObjectName("V10RecentSearch")
        self.recent_search.setPlaceholderText("Search…")
        self.recent_search.setClearButtonEnabled(True)
        self.recent_search.setFixedWidth(112)
        self.recent_search.setToolTip("Search recent chat titles")
        self.recent_search.setAccessibleName("Search recent chats")
        self.recent_search.textChanged.connect(self._filter_v10_conversations)
        recent_header.addWidget(self.recent_search, 0, Qt.AlignmentFlag.AlignRight)
        recent_layout.addLayout(recent_header)
        self.conversation_list.setObjectName("V10RecentList")
        # The inherited list was designed for a tall dialog. Give it an
        # explicit bounded viewport after reparenting so its own scrollbar,
        # rather than the sidebar, handles long histories.
        self.conversation_list.setMinimumHeight(120)
        self.conversation_list.setFixedHeight(160)
        self.conversation_list.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        # The inherited chat dialog can configure its list for icon/grid mode.
        # Force a single-column list so item height contributes to vertical extent.
        self.conversation_list.setViewMode(QListView.ViewMode.ListMode)
        self.conversation_list.setFlow(QListWidget.Flow.TopToBottom)
        self.conversation_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        self.conversation_list.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn
        )
        self.conversation_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.conversation_list.setUniformItemSizes(True)
        self.conversation_list.setSpacing(3)
        self.conversation_list.setWrapping(False)
        self.conversation_list.setFlow(QListWidget.Flow.TopToBottom)
        self.conversation_list.setResizeMode(QListWidget.ResizeMode.Fixed)
        recent_layout.addWidget(self.conversation_list, 0)
        self.recent_empty_state = QLabel("No recent chats yet")
        self.recent_empty_state.setObjectName("V10Muted")
        self.recent_empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.recent_empty_state.setWordWrap(True)
        self.recent_empty_state.hide()
        recent_layout.addWidget(self.recent_empty_state)
        self.new_chat_btn.setText("＋   New Chat")
        self.new_chat_btn.setObjectName("V10Nav")
        self.new_chat_btn.setFixedHeight(40)
        recent_layout.addWidget(self.new_chat_btn)
        side.addWidget(self.recent_container)
        # Keep the inherited controller-facing name pointing at the visible
        # search field; persistence and stored titles remain unchanged.
        self.conversation_search = self.recent_search
        self.recent_container.setVisible(False)
        self.conversation_list.setVisible(True)
        self.new_chat_btn.setVisible(True)
        self.nav_buttons["Applications"] = nav_button("Applications", "▦   Applications", self._open_applications)
        self.nav_buttons["Connectors"] = nav_button("Connectors", "⌁   Connectors", lambda: self._show_reserved_page("Connectors"))
        self.nav_buttons["Skills"] = nav_button("Skills", "✧   Skills", lambda: self._show_reserved_page("Skills"))
        self.nav_buttons["GFG Classes"] = nav_button("GFG Classes", "▣   GFG Classes", self._open_gfg_classes)
        self.nav_buttons["Reminders"] = nav_button("Reminders", "◷   Reminders", self._open_reminders)
        side.addStretch(1)

        # Exact profile popup required by the v10 specification.
        self.profile_menu_button = QPushButton("◉   Profile  ▾")
        self.profile_menu_button.setObjectName("V10Nav")
        menu = QMenu(self.profile_menu_button)
        for label, callback in (
            ("Profile", self._open_profile_page),
            ("Personalization", self._open_personalization_page),
            ("Settings", self._open_settings_page),
            ("Log out", self._local_logout_notice),
        ):
            action = menu.addAction(label)
            action.triggered.connect(callback)
        self.profile_menu_button.setMenu(menu)
        side.addWidget(self.profile_menu_button)
        outer.replaceWidget(old_left, left)
        old_left.hide()
        old_left.setParent(None)
        self.sidebar = left
        self.sidebar_collapsed = False

        # Separate Voice and Chats pages. The controller aliases are switched
        # with the page so all existing persistence and generation handlers work.
        self._voice_transcript = voice_transcript
        self._orb_compact = False
        self.hero.setMaximumHeight(360)
        self.orb.setMaximumHeight(280)
        self._orb_size_animation = None
        self._hero_size_animation = None
        self._voice_prompt = self.prompt
        self._voice_prompt.setPlaceholderText("Ask VICE anything…")
        self._voice_send = self.send_btn
        self._voice_mic = self.mic_btn
        self._voice_mic.setText("")
        self._voice_mic.setIcon(_microphone_icon())
        self._voice_mic.setIconSize(QSize(22, 22))
        self._voice_stop = self.stop_btn
        self.think_toggle = QCheckBox("Think")
        self.think_toggle.setToolTip("Use VICE's deeper reasoning mode")
        self.think_toggle.setChecked(str(self.config.get("response_mode", "auto")).lower() == "think")
        self.think_toggle.toggled.connect(
            lambda enabled: self.mode_box.setCurrentText("Think" if enabled else "Auto")
        )
        self.mode_box.setCurrentText("Think" if self.think_toggle.isChecked() else "Auto")
        self._voice_composer = voice_composer
        voice_composer.setObjectName("V10Composer")
        pipeline.setObjectName("V10Card") if pipeline is not None else None
        for label in (heading.itemAt(0).widget(), heading.itemAt(1).widget()) if heading is not None and heading.count() >= 2 else ():
            if label is not None:
                label.setObjectName("V10Title" if label is heading.itemAt(0).widget() else "V10Muted")
        self.voice_composer_layout = voice_composer.layout()
        if self.voice_composer_layout is not None:
            self.voice_composer_layout.insertWidget(0, self.think_toggle)
        self._chat_transcript = QTextBrowser()
        self._chat_transcript.setOpenExternalLinks(False)
        self._chat_transcript.setOpenLinks(False)
        self._chat_transcript.setPlaceholderText("Your conversations with VICE will appear here.")
        self._chat_prompt = QLineEdit()
        self._chat_prompt.setPlaceholderText("Message VICE…")
        self._chat_prompt.returnPressed.connect(self._send)
        self._chat_send = QPushButton("Send  ↗")
        self._chat_send.setObjectName("V10Primary")
        self._chat_send.clicked.connect(self._send)
        self._chat_mic = QPushButton()
        self._chat_mic.setIcon(_microphone_icon())
        self._chat_mic.setIconSize(QSize(22, 22))
        self._chat_mic.setToolTip("Use the configured voice input")
        self._chat_mic.clicked.connect(self._composer_listen)
        self._chat_stop = QPushButton("Stop")
        self._chat_stop.setVisible(False)
        self._chat_stop.setEnabled(False)
        self._chat_stop.clicked.connect(self._stop_generation)

        voice_page = QWidget()
        voice_layout = QVBoxLayout(voice_page)
        voice_layout.setContentsMargins(28, 20, 28, 24)
        voice_layout.setSpacing(14)
        if heading is not None:
            while heading.count():
                part = heading.takeAt(0)
                widget = part.widget()
                if widget is not None:
                    voice_layout.addWidget(widget)
        if pipeline is not None:
            voice_layout.addWidget(pipeline)
        voice_layout.addWidget(hero, 3)
        voice_layout.addWidget(voice_transcript, 2)
        voice_layout.addWidget(voice_composer)
        chats_page = QWidget()
        chats_layout = QVBoxLayout(chats_page)
        chats_layout.setContentsMargins(28, 24, 28, 24)
        chats_layout.setSpacing(14)
        chat_heading = QLabel("Chats")
        chat_heading.setObjectName("V10Title")
        chats_layout.addWidget(chat_heading)
        chat_subtitle = QLabel("Your saved conversations, kept separate and private on this device.")
        chat_subtitle.setObjectName("V10Muted")
        chats_layout.addWidget(chat_subtitle)
        chats_layout.addWidget(self._chat_transcript, 1)
        chat_composer = QFrame()
        chat_composer.setObjectName("V10Composer")
        chat_row = QHBoxLayout(chat_composer)
        chat_row.addWidget(self._chat_prompt, 1)
        chat_row.addWidget(self._chat_mic)
        chat_row.addWidget(self._chat_stop)
        chat_row.addWidget(self._chat_send)
        chats_layout.addWidget(chat_composer)
        self.workspace_stack = QStackedWidget()
        self.workspace_stack.addWidget(voice_page)
        self.workspace_stack.addWidget(chats_page)
        self._applications_page = self._build_applications_page()
        self.workspace_stack.addWidget(self._applications_page)
        self._reminders_page = self._build_reminders_page()
        self.workspace_stack.addWidget(self._reminders_page)
        self._gfg_page = self._build_gfg_page()
        self.workspace_stack.addWidget(self._gfg_page)
        self._connectors_page = self._build_reserved_workspace(
            "Connectors", "No external connectors are connected to this VICE installation."
        )
        self.workspace_stack.addWidget(self._connectors_page)
        self._skills_page = self._build_reserved_workspace(
            "Skills", "No separately installed skills are configured. Built-in VICE capabilities remain available through the assistant."
        )
        self.workspace_stack.addWidget(self._skills_page)
        self._profile_page = self._build_profile_page()
        self.workspace_stack.addWidget(self._profile_page)
        self._personalization_page = self._build_personalization_page()
        self.workspace_stack.addWidget(self._personalization_page)
        self._settings_page = self._build_settings_page()
        install_theme_studio(self)
        self.workspace_stack.addWidget(self._settings_page)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(0)
        center_layout.addWidget(topbar)
        center_layout.addWidget(self.workspace_stack, 1)
        self._voice_page = voice_page
        self._chats_page = chats_page
        self._active_workspace = "voice"
        self._activate_voice_aliases()

        # Permanent right rail: model, four vitals, network, wake word and action stop.
        right = QFrame()
        right.setObjectName("V10Right")
        right.setFixedWidth(300)
        rail = QVBoxLayout(right)
        rail.setContentsMargins(15, 20, 15, 18)
        rail.setSpacing(12)
        model_title = QLabel("MODEL")
        model_title.setObjectName("V10Section")
        rail.addWidget(model_title)
        self.model_box.setMinimumWidth(0)
        rail.addWidget(self.model_box)
        rail.addWidget(self.unload_model_btn)
        vitals_title = QLabel("SYSTEM VITALS")
        vitals_title.setObjectName("V10Section")
        rail.addWidget(vitals_title)
        self.metric_labels = {}
        self.metric_bars = {}
        grid = QGridLayout()
        grid.setSpacing(8)
        for index, (key, label) in enumerate((
            ("ram", "RAM"), ("cpu", "CPU"), ("gpu", "GPU"), ("vram", "VRAM")
        )):
            card = QFrame()
            card.setObjectName("V10Card")
            box = QVBoxLayout(card)
            box.setContentsMargins(11, 10, 11, 10)
            box.setSpacing(5)
            name = QLabel(label)
            name.setObjectName("V10Section")
            value = QLabel("Sampling…")
            value.setObjectName("V10Metric")
            value.setWordWrap(True)
            bar = QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(0)
            bar.setTextVisible(False)
            bar.setFixedHeight(5)
            bar.setStyleSheet(
                "QProgressBar{background:#202B3B;border:0;border-radius:2px;}"
                "QProgressBar::chunk{background:#00CFE8;border-radius:2px;}"
            )
            box.addWidget(name)
            box.addWidget(value)
            box.addWidget(bar)
            grid.addWidget(card, index // 2, index % 2)
            self.metric_labels[key] = value
            self.metric_bars[key] = bar
        rail.addLayout(grid)
        network_card = QFrame()
        network_card.setObjectName("V10Card")
        network_box = QVBoxLayout(network_card)
        network_box.setContentsMargins(11, 10, 11, 10)
        network_name = QLabel("NETWORK")
        network_name.setObjectName("V10Section")
        self.metric_labels["network"] = QLabel("Sampling…")
        self.metric_labels["network"].setObjectName("V10Metric")
        network_box.addWidget(network_name)
        network_box.addWidget(self.metric_labels["network"])
        rail.addWidget(network_card)
        wake_title = QLabel("VOICE CORE")
        wake_title.setObjectName("V10Section")
        rail.addWidget(wake_title)
        self.wake_toggle = QCheckBox("Enable Wake Word · VICE")
        self.wake_toggle.setChecked(bool(self.wake_enabled))
        self.wake_toggle.setStyleSheet("color:#65D69A;" if self.wake_enabled else "color:#FF9696;")
        self.wake_toggle.toggled.connect(self._set_v10_wake_word)
        rail.addWidget(self.wake_toggle)
        self.wake_status = QLabel("Wake word is off")
        self.wake_status.setObjectName("V10Muted")
        self.wake_status.setWordWrap(True)
        rail.addWidget(self.wake_status)
        rail.addStretch(1)
        self.emergency_stop_btn.setObjectName("V10Danger")
        self.emergency_stop_btn.setText("Emergency Stop")
        self.resume_actions_btn.setText("Resume Actions")
        rail.addWidget(self.emergency_stop_btn)
        rail.addWidget(self.resume_actions_btn)
        outer.addWidget(right)
        self.right_sidebar = right

        self.voice_nav.setChecked(True)
        self.chats_nav.setChecked(False)
        try:
            self.new_chat_btn.clicked.disconnect()
        except (TypeError, RuntimeError):
            pass
        self.new_chat_btn.clicked.connect(self._new_chat_from_v10)
        self._refresh_conversations()

    def _build_applications_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        title = QLabel("Applications")
        title.setObjectName("V10Title")
        layout.addWidget(title)
        note = QLabel(
            "Installed Windows applications discovered locally. Launches use VICE's existing "
            "one-use PolicyBroker approval and verified execution path."
        )
        note.setObjectName("V10Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        self.apps_search = QLineEdit()
        self.apps_search.setPlaceholderText("Search installed applications…")
        layout.addWidget(self.apps_search)
        self.apps_list = QListWidget()
        self.apps_list.setMinimumHeight(300)
        layout.addWidget(self.apps_list, 1)
        actions = QHBoxLayout()
        self.apps_refresh = QPushButton("Refresh library")
        self.apps_launch = QPushButton("Launch selected")
        self.apps_launch.setObjectName("V10Primary")
        actions.addWidget(self.apps_refresh)
        actions.addStretch(1)
        actions.addWidget(self.apps_launch)
        layout.addLayout(actions)
        self.apps_status = QLabel("Application discovery has not started.")
        self.apps_status.setObjectName("V10Muted")
        self.apps_status.setWordWrap(True)
        layout.addWidget(self.apps_status)
        self._apps_inventory = {}
        self._apps_discovery_running = False
        self.apps_search.textChanged.connect(self._filter_v10_apps)
        self.apps_refresh.clicked.connect(self._discover_v10_apps)
        self.apps_launch.clicked.connect(self._launch_v10_app)
        return page

    def _build_reserved_workspace(self, title_text, description):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        title = QLabel(title_text)
        title.setObjectName("V10Title")
        layout.addWidget(title)
        note = QLabel(description)
        note.setObjectName("V10Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)
        return page

    def _build_profile_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        title = QLabel("Profile")
        title.setObjectName("V10Title")
        layout.addWidget(title)
        local = QLabel("VICE is running as a local desktop assistant.")
        local.setObjectName("V10Muted")
        layout.addWidget(local)
        self.profile_identity = QLabel(
            "Account: Local mode\n"
            f"Device: {os.environ.get('COMPUTERNAME') or os.environ.get('HOSTNAME') or 'This device'}\n"
            "Conversation storage: Local VICE database"
        )
        self.profile_identity.setWordWrap(True)
        layout.addWidget(self.profile_identity)

        profile_card = QFrame()
        profile_card.setObjectName("V10Card")
        profile_form = QVBoxLayout(profile_card)
        profile_form.setContentsMargins(18, 18, 18, 18)
        profile_form.setSpacing(8)
        profile_heading = QLabel("Local profile")
        profile_heading.setObjectName("V10Title")
        profile_form.addWidget(profile_heading)
        self.profile_name_edit = QLineEdit(str(self.config.get("profile_name", "")))
        self.profile_name_edit.setPlaceholderText("Display name")
        self.profile_email_edit = QLineEdit(str(self.config.get("profile_email", "")))
        self.profile_email_edit.setPlaceholderText("Email (optional)")
        self.profile_role_edit = QLineEdit(str(self.config.get("profile_role", "Desktop Operator")))
        self.profile_role_edit.setPlaceholderText("Role")
        self.profile_workspace_edit = QLineEdit(str(self.config.get("profile_workspace", "VICE Local Station")))
        self.profile_workspace_edit.setPlaceholderText("Workspace name")
        for label, field in (
            ("Display name", self.profile_name_edit),
            ("Email", self.profile_email_edit),
            ("Role", self.profile_role_edit),
            ("Workspace", self.profile_workspace_edit),
        ):
            profile_form.addWidget(QLabel(label))
            profile_form.addWidget(field)
        self.profile_save_status = QLabel("Profile details stay on this device.")
        self.profile_save_status.setObjectName("V10Muted")
        profile_form.addWidget(self.profile_save_status)
        profile_save = QPushButton("Save profile")
        profile_save.setObjectName("V10Primary")
        profile_save.clicked.connect(self._save_v10_profile)
        profile_form.addWidget(profile_save)
        layout.addWidget(profile_card)
        layout.addStretch(1)
        return page

    def _save_v10_profile(self):
        updates = {
            "profile_name": self.profile_name_edit.text().strip(),
            "profile_email": self.profile_email_edit.text().strip(),
            "profile_role": self.profile_role_edit.text().strip() or "Desktop Operator",
            "profile_workspace": self.profile_workspace_edit.text().strip() or "VICE Local Station",
        }
        try:
            self.config.update(save_config_updates(updates))
            self.profile_save_status.setText("Profile saved to VICE's local configuration.")
        except Exception as exc:
            self.profile_save_status.setText(f"Profile was not saved: {exc}")

    def _build_personalization_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        title = QLabel("Personalization")
        title.setObjectName("V10Title")
        layout.addWidget(title)
        note = QLabel("Choose how VICE writes responses and how its local voice delivers spoken replies.")
        note.setObjectName("V10Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        response_row = QHBoxLayout()
        response_row.addWidget(QLabel("RESPONSE STYLE"))
        self.response_style_box = QComboBox()
        self.response_style_box.addItems(["Natural", "Concise", "Detailed", "Friendly", "Professional"])
        self.response_style_box.setCurrentText(str(self.config.get("response_style", "natural")).title())
        response_row.addWidget(self.response_style_box, 1)
        layout.addLayout(response_row)
        voice_row = QHBoxLayout()
        voice_row.addWidget(QLabel("SPOKEN VOICE STYLE"))
        self.personal_voice_style = QComboBox()
        self.personal_voice_style.addItems(["natural", "friendly", "professional", "calm"])
        self.personal_voice_style.setCurrentText(str(self.config.get("voice_style", "natural")).lower())
        voice_row.addWidget(self.personal_voice_style, 1)
        layout.addLayout(voice_row)
        rate_row = QHBoxLayout()
        rate_row.addWidget(QLabel("SPEAKING SPEED"))
        self.personal_voice_rate = QSlider(Qt.Orientation.Horizontal)
        self.personal_voice_rate.setRange(100, 220)
        self.personal_voice_rate.setValue(int(self.config.get("voice_rate", 175)))
        self.personal_voice_rate_label = QLabel(str(self.personal_voice_rate.value()))
        rate_row.addWidget(self.personal_voice_rate, 1)
        rate_row.addWidget(self.personal_voice_rate_label)
        layout.addLayout(rate_row)
        self.personal_voice_rate.valueChanged.connect(
            lambda value: self.personal_voice_rate_label.setText(str(value))
        )
        volume_row = QHBoxLayout()
        volume_row.addWidget(QLabel("VOICE VOLUME"))
        self.personal_voice_volume = QSlider(Qt.Orientation.Horizontal)
        self.personal_voice_volume.setRange(0, 100)
        self.personal_voice_volume.setValue(round(float(self.config.get("voice_volume", 1.0)) * 100))
        self.personal_voice_volume_label = QLabel(str(self.personal_voice_volume.value()) + "%")
        volume_row.addWidget(self.personal_voice_volume, 1)
        volume_row.addWidget(self.personal_voice_volume_label)
        layout.addLayout(volume_row)
        self.personal_voice_volume.valueChanged.connect(
            lambda value: self.personal_voice_volume_label.setText(str(value) + "%")
        )
        self.auto_speak_responses = QCheckBox("Speak VICE responses aloud in the Voice workspace")
        self.auto_speak_responses.setChecked(bool(self.config.get("auto_speak_responses", True)))
        layout.addWidget(self.auto_speak_responses)
        layout.addWidget(QLabel("CUSTOM INSTRUCTIONS"))
        self.custom_instructions_edit = QTextEdit()
        self.custom_instructions_edit.setPlaceholderText(
            "Tell VICE how you want it to respond. These instructions are added to your local chat system prompt."
        )
        self.custom_instructions_edit.setMaximumHeight(130)
        self.custom_instructions_edit.setPlainText(str(self.config.get("custom_instructions", "")))
        layout.addWidget(self.custom_instructions_edit)
        self.personalization_status = QLabel("Changes are saved only when you press Save preferences.")
        self.personalization_status.setObjectName("V10Muted")
        layout.addWidget(self.personalization_status)
        save = QPushButton("Save preferences")
        save.setObjectName("V10Primary")
        save.clicked.connect(self._save_v10_personalization)
        layout.addWidget(save)
        layout.addStretch(1)
        return page

    def _save_v10_personalization(self):
        updates = {
            "response_style": self.response_style_box.currentText().lower(),
            "voice_style": self.personal_voice_style.currentText(),
            "voice_rate": self.personal_voice_rate.value(),
            "voice_volume": self.personal_voice_volume.value() / 100.0,
            "auto_speak_responses": self.auto_speak_responses.isChecked(),
            "custom_instructions": self.custom_instructions_edit.toPlainText().strip(),
        }
        try:
            self.config.update(save_config_updates(updates))
            self.speech.update_settings(
                rate=self.config.get("voice_rate", 175),
                volume=self.config.get("voice_volume", 1.0),
                voice_id=self.config.get("voice_id", ""),
                engine_mode=self.config.get("voice_engine", "auto"),
                piper_voice_id=self.config.get("piper_voice_id", "en_US-amy-medium"),
                piper_models_dir=self.voice_manager.voices_dir,
                style=self.config.get("voice_style", "natural"),
            )
            self.personalization_status.setText("Preferences saved to VICE's local configuration.")
        except Exception as exc:
            QMessageBox.warning(self, "Preferences not saved", str(exc))

    def _build_settings_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        title = QLabel("Settings")
        title.setObjectName("V10Title")
        layout.addWidget(title)
        appearance = QLabel("APPEARANCE")
        appearance.setObjectName("V10Section")
        layout.addWidget(appearance)
        layout.addWidget(QLabel("Obsidian dark theme · VICE v10 visual system"))
        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("MODEL CONFIGURATION"))
        model_row.addWidget(QLabel("Use the live model selector in the right sidebar."), 1)
        reload_models = QPushButton("Refresh models")
        reload_models.clicked.connect(self._refresh_models)
        model_row.addWidget(reload_models)
        layout.addLayout(model_row)
        voice_row = QHBoxLayout()
        voice_row.addWidget(QLabel("VOICE & AUDIO DEVICES"))
        voice_row.addStretch(1)
        voice_button = QPushButton("Open voice settings")
        voice_button.clicked.connect(self._open_voice_devices)
        voice_row.addWidget(voice_button)
        layout.addLayout(voice_row)
        privacy = QLabel("PRIVACY")
        privacy.setObjectName("V10Section")
        layout.addWidget(privacy)
        try:
            encryption = "enabled" if database_encryption_enabled() else "disabled"
        except Exception as exc:
            encryption = f"status unavailable ({type(exc).__name__})"
        self.privacy_status = QLabel(
            f"Conversations and settings are stored locally. Database encryption is currently {encryption}. "
            "Encryption changes require the dedicated safe migration workflow."
        )
        self.privacy_status.setObjectName("V10Muted")
        self.privacy_status.setWordWrap(True)
        layout.addWidget(self.privacy_status)
        notifications_row = QHBoxLayout()
        self.notifications_toggle = QCheckBox("Enable Windows notifications")
        self.notifications_toggle.setChecked(bool(self.config.get("windows_notifications_enabled", False)))
        self.notifications_toggle.toggled.connect(self._set_v10_notifications)
        notifications_row.addWidget(self.notifications_toggle)
        notifications_row.addStretch(1)
        layout.addLayout(notifications_row)
        startup_row = QHBoxLayout()
        self.startup_toggle = QCheckBox("Start VICE when I sign in to Windows")
        try:
            self.startup_toggle.setChecked(bool(startup_status().get("enabled", False)))
        except Exception:
            self.startup_toggle.setEnabled(False)
            self.startup_toggle.setToolTip("Windows startup registration is unavailable on this platform.")
        self.startup_toggle.toggled.connect(self._set_v10_startup)
        startup_row.addWidget(self.startup_toggle)
        startup_row.addStretch(1)
        layout.addLayout(startup_row)
        floating_title = QLabel("FLOATING VICE ORB")
        floating_title.setObjectName("V10Section")
        layout.addWidget(floating_title)
        self.floating_orb_toggle = QCheckBox("Keep a movable VICE orb above other applications")
        self.floating_orb_toggle.setChecked(bool(self.config.get("floating_orb_enabled", True)))
        self.floating_orb_toggle.toggled.connect(self._set_floating_orb_enabled)
        layout.addWidget(self.floating_orb_toggle)
        floating_size_row = QHBoxLayout()
        floating_size_row.addWidget(QLabel("ORB SIZE"))
        self.floating_orb_size = QSlider(Qt.Orientation.Horizontal)
        self.floating_orb_size.setRange(44, 104)
        self.floating_orb_size.setSingleStep(2)
        self.floating_orb_size.setValue(max(44, min(104, int(self.config.get("floating_orb_size", 64)))))
        self.floating_orb_size_label = QLabel(f"{self.floating_orb_size.value()} px")
        floating_size_row.addWidget(self.floating_orb_size, 1)
        floating_size_row.addWidget(self.floating_orb_size_label)
        layout.addLayout(floating_size_row)
        self.floating_orb_size.valueChanged.connect(self._preview_floating_orb_size)
        self._update_floating_orb_settings_enabled()
        self.settings_status = QLabel("Settings are applied only when their corresponding control is saved.")
        self.settings_status.setObjectName("V10Muted")
        layout.addWidget(self.settings_status)
        layout.addStretch(1)
        return page

    def _update_floating_orb_settings_enabled(self):
        enabled = self.floating_orb_toggle.isChecked()
        self.floating_orb_size.setEnabled(enabled)
        self.floating_orb_size_label.setEnabled(enabled)

    def _set_floating_orb_enabled(self, enabled):
        enabled = bool(enabled)
        try:
            self.config.update(save_config_updates({"floating_orb_enabled": enabled}))
            if not enabled and self._floating_orb is not None:
                self._floating_orb.close()
                self._floating_orb = None
            self._update_floating_orb_settings_enabled()
            self.settings_status.setText(
                "Floating orb enabled. It appears after a successful app launch." if enabled
                else "Floating orb disabled. Restore VICE from its taskbar icon after minimizing."
            )
        except Exception as exc:
            self.floating_orb_toggle.blockSignals(True)
            self.floating_orb_toggle.setChecked(not enabled)
            self.floating_orb_toggle.blockSignals(False)
            self._update_floating_orb_settings_enabled()
            self.settings_status.setText(f"Floating orb setting was not saved: {exc}")

    def _preview_floating_orb_size(self, value):
        value = max(44, min(104, int(value)))
        self.floating_orb_size_label.setText(f"{value} px")
        if self._floating_orb is not None:
            self._floating_orb.set_orb_size(value)
            self._clamp_floating_orb_position()
        try:
            self.config.update(save_config_updates({"floating_orb_size": value}))
        except Exception as exc:
            self.settings_status.setText(f"Orb size previewed but could not be saved: {exc}")

    def _floating_orb_target_rect(self):
        from PySide6.QtWidgets import QApplication
        size = max(44, min(104, int(self.config.get("floating_orb_size", 64))))
        saved = self.config.get("floating_orb_position")
        saved_xy = None
        if isinstance(saved, (list, tuple)) and len(saved) == 2:
            try:
                saved_xy = (int(saved[0]), int(saved[1]))
            except (TypeError, ValueError):
                saved_xy = None
        screen = None
        if saved_xy is not None:
            screen = next((candidate for candidate in QGuiApplication.screens()
                           if candidate.availableGeometry().contains(*saved_xy)), None)
        screen = screen or self.screen() or QApplication.primaryScreen()
        if screen is None:
            return QRect(24, 24, size, size)
        area = screen.availableGeometry()
        if saved_xy is None:
            x, y = area.right() - size - 24, area.bottom() - size - 24
        else:
            x, y = saved_xy
        x = max(area.left(), min(x, area.right() - size + 1))
        y = max(area.top(), min(y, area.bottom() - size + 1))
        return QRect(x, y, size, size)

    def _clamp_floating_orb_position(self):
        if self._floating_orb is None:
            return
        target = self._floating_orb_target_rect()
        self._floating_orb.setGeometry(target)
        self._save_floating_orb_position(target.x(), target.y())

    def _save_floating_orb_position(self, x, y):
        try:
            self.config.update(save_config_updates({"floating_orb_position": [int(x), int(y)]}))
        except Exception:
            logger.exception("Could not persist the floating VICE orb position")

    def _restore_from_floating_orb(self):
        if self._floating_orb is not None:
            self._floating_orb.hide()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _begin_app_launch_transition(self):
        if self._floating_orb_transitioning or self.isVisible() is False:
            return
        self._floating_orb_transitioning = True
        persistent_enabled = bool(self.config.get("floating_orb_enabled", True))
        size = max(44, min(104, int(self.config.get("floating_orb_size", 64))))
        if self._floating_orb is None:
            self._floating_orb = FloatingViceOrb(size)
            self._floating_orb.restoreRequested.connect(self._restore_from_floating_orb)
            self._floating_orb.positionChanged.connect(self._save_floating_orb_position)
        else:
            self._floating_orb.set_orb_size(size)
        source = self.orb.mapToGlobal(self.orb.rect().center())
        start = QRect(source.x() - size // 2, source.y() - size // 2, size, size)
        target = self._floating_orb_target_rect()
        self._floating_orb.setGeometry(start)
        self._floating_orb.show()
        self._floating_orb.raise_()
        animation = QPropertyAnimation(self._floating_orb, b"geometry", self)
        animation.setDuration(480)
        animation.setStartValue(start)
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._floating_orb_animation = animation
        def finish_transition():
            self._floating_orb_transitioning = False
            if self._floating_orb is not None and self._floating_orb.isVisible():
                if persistent_enabled:
                    self._save_floating_orb_position(self._floating_orb.x(), self._floating_orb.y())
                else:
                    self._floating_orb.close()
                    self._floating_orb = None
                self.showMinimized()
        animation.finished.connect(finish_transition)
        animation.start()

    def _set_v10_notifications(self, enabled):
        try:
            set_notifications_enabled(bool(enabled))
            self.config["windows_notifications_enabled"] = bool(enabled)
            self.settings_status.setText(
                "Windows notifications enabled." if enabled else "Windows notifications disabled."
            )
        except Exception as exc:
            self.notifications_toggle.blockSignals(True)
            self.notifications_toggle.setChecked(not enabled)
            self.notifications_toggle.blockSignals(False)
            self.settings_status.setText(f"Notification setting was not changed: {exc}")

    def _set_v10_startup(self, enabled):
        try:
            if enabled:
                enable_startup()
            else:
                disable_startup()
            self.settings_status.setText(
                "VICE will start when you sign in." if enabled else "VICE startup registration removed."
            )
        except Exception as exc:
            self.startup_toggle.blockSignals(True)
            self.startup_toggle.setChecked(not enabled)
            self.startup_toggle.blockSignals(False)
            self.settings_status.setText(f"Startup setting was not changed: {exc}")

    def _open_settings_page(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        self.workspace_stack.setCurrentWidget(self._settings_page)
        self._activate_nonchat_aliases("settings")
        self._chats_expanded = False
        self._update_chat_submenu_visibility()

    def _build_gfg_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        title = QLabel("GFG Classes")
        title.setObjectName("V10Title")
        layout.addWidget(title)
        privacy = QLabel(
            "Manage scheduled GeeksforGeeks classes and open the full automation controls. "
            "Camera and microphone stay off. Lecture notes use Windows loopback audio (not the microphone), "
            "require separate opt-in, and do not retain a full recording unless separately authorized. "
            "VICE never answers polls or quizzes."
        )
        privacy.setObjectName("V10Muted")
        privacy.setWordWrap(True)
        layout.addWidget(privacy)
        form = QHBoxLayout()
        self.gfg_course = QLineEdit()
        self.gfg_course.setPlaceholderText("Exact course name")
        self.gfg_class_title = QLineEdit()
        self.gfg_class_title.setPlaceholderText("Exact class title")
        self.gfg_start = QLineEdit()
        self.gfg_start.setPlaceholderText("2026-12-15T18:00:00+05:30")
        form.addWidget(self.gfg_course, 2)
        form.addWidget(self.gfg_class_title, 2)
        form.addWidget(self.gfg_start, 2)
        layout.addLayout(form)
        controls = QHBoxLayout()
        self.gfg_add = QPushButton("Schedule class")
        self.gfg_add.setObjectName("V10Primary")
        self.gfg_refresh = QPushButton("Refresh schedules")
        self.gfg_cancel = QPushButton("Cancel selected")
        self.gfg_full_controls = QPushButton("Open automation controls")
        controls.addWidget(self.gfg_add)
        controls.addWidget(self.gfg_refresh)
        controls.addWidget(self.gfg_cancel)
        controls.addStretch(1)
        controls.addWidget(self.gfg_full_controls)
        layout.addLayout(controls)
        self.gfg_schedule_list = QListWidget()
        layout.addWidget(self.gfg_schedule_list, 1)
        self.gfg_status = QLabel("GFG schedules are stored locally.")
        self.gfg_status.setObjectName("V10Muted")
        self.gfg_status.setWordWrap(True)
        layout.addWidget(self.gfg_status)
        self.gfg_add.clicked.connect(self._schedule_v10_gfg_class)
        self.gfg_refresh.clicked.connect(self._refresh_v10_gfg_schedules)
        self.gfg_cancel.clicked.connect(self._cancel_v10_gfg_class)
        self.gfg_full_controls.clicked.connect(self._open_gfg_automation_dialog)
        return page

    def _open_gfg_automation_dialog(self):
        if self.busy:
            self.gfg_status.setText("Finish or stop the active VICE request before opening GFG automation controls.")
            return
        # Reuse the existing complete GFG sign-in, preparation, consent,
        # loopback/ASR and scheduled workflow controls.
        super()._open_gfg_classes()
        self._refresh_v10_gfg_schedules()

    def _open_gfg_classes(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        self.workspace_stack.setCurrentWidget(self._gfg_page)
        self._activate_nonchat_aliases("gfg")
        self._chats_expanded = False
        self._update_chat_submenu_visibility()
        self._refresh_v10_gfg_schedules()

    def _refresh_v10_gfg_schedules(self):
        try:
            schedules = list_gfg_schedules(1000)
            self.gfg_schedule_list.clear()
            for item in schedules:
                label = (
                    f"#{item['id']}  ·  {item['course_name']} — {item['class_title']}\n"
                    f"{item['scheduled_start_utc']}  ·  {item['status'].upper()}"
                )
                row = QListWidgetItem(label)
                row.setData(Qt.ItemDataRole.UserRole, item)
                self.gfg_schedule_list.addItem(row)
            self.gfg_status.setText(
                f"{len(schedules)} saved class schedule(s). Use automation controls for sign-in, "
                "class verification, privacy checks, attendance and optional lecture notes."
            )
        except Exception as exc:
            self.gfg_status.setText(f"Could not load GFG schedules: {exc}")

    def _schedule_v10_gfg_class(self):
        try:
            schedule_id = schedule_gfg_class(
                self.gfg_course.text(), self.gfg_class_title.text(), self.gfg_start.text()
            )
            wake_message = ""
            if self.config.get("gfg_wake_to_run_enabled", False):
                try:
                    saved = next((item for item in list_gfg_schedules(1000) if item["id"] == schedule_id), None)
                    if saved is None:
                        raise RuntimeError("The saved class could not be reloaded for WakeToRun registration.")
                    register_gfg_wake_task(schedule_id, saved["scheduled_start_utc"])
                    wake_message = " WakeToRun was registered."
                except Exception as wake_exc:
                    logger.exception("GFG schedule saved but WakeToRun registration failed")
                    wake_message = f" The schedule is saved, but WakeToRun registration failed: {wake_exc}"
            self.gfg_course.clear()
            self.gfg_class_title.clear()
            self.gfg_start.clear()
            self._refresh_v10_gfg_schedules()
            self.gfg_status.setText(f"GFG class #{schedule_id} saved.{wake_message}")
        except Exception as exc:
            QMessageBox.warning(self, "GFG class not scheduled", str(exc))

    def _cancel_v10_gfg_class(self):
        row = self.gfg_schedule_list.currentItem()
        if row is None:
            QMessageBox.information(self, "Select a class", "Choose a scheduled class first.")
            return
        item = row.data(Qt.ItemDataRole.UserRole) or {}
        schedule_id = int(item.get("id", 0))
        answer = QMessageBox.question(
            self, "Cancel GFG class", "Cancel this saved class schedule?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if not cancel_gfg_schedule(schedule_id):
                raise ValueError("This class is no longer in a cancellable state.")
            try:
                remove_gfg_wake_task(schedule_id)
            except Exception:
                logger.exception("Could not remove the cancelled GFG WakeToRun task")
            self._refresh_v10_gfg_schedules()
            self.gfg_status.setText(f"GFG class #{schedule_id} cancelled.")
        except Exception as exc:
            QMessageBox.warning(self, "GFG class not cancelled", str(exc))

    def _build_reminders_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        title = QLabel("Reminders")
        title.setObjectName("V10Title")
        layout.addWidget(title)
        note = QLabel(
            "Create and edit local reminders. Enter a timezone-aware ISO date/time. "
            "Delivery follows VICE's global Windows notification preference."
        )
        note.setObjectName("V10Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        form = QHBoxLayout()
        self.reminder_text = QLineEdit()
        self.reminder_text.setPlaceholderText("What should VICE remind you about?")
        self.reminder_due = QLineEdit()
        self.reminder_due.setPlaceholderText("YYYY-MM-DDTHH:MM:SS+05:30")
        form.addWidget(self.reminder_text, 2)
        form.addWidget(self.reminder_due, 2)
        layout.addLayout(form)
        controls = QHBoxLayout()
        self.reminder_save = QPushButton("Add reminder")
        self.reminder_save.setObjectName("V10Primary")
        self.reminder_clear = QPushButton("Clear form")
        self.reminder_delete = QPushButton("Delete selected")
        self.reminder_workflows = QPushButton("Workflow manager")
        controls.addWidget(self.reminder_save)
        controls.addWidget(self.reminder_clear)
        controls.addWidget(self.reminder_delete)
        controls.addStretch(1)
        controls.addWidget(self.reminder_workflows)
        layout.addLayout(controls)
        self.reminder_list = QListWidget()
        layout.addWidget(self.reminder_list, 1)
        self.reminder_status = QLabel("Reminders are stored locally.")
        self.reminder_status.setObjectName("V10Muted")
        layout.addWidget(self.reminder_status)
        self._editing_reminder_id = None
        self.reminder_save.clicked.connect(self._save_v10_reminder)
        self.reminder_clear.clicked.connect(self._clear_v10_reminder_form)
        self.reminder_delete.clicked.connect(self._delete_v10_reminder)
        self.reminder_workflows.clicked.connect(self._open_workflows)
        self.reminder_list.currentItemChanged.connect(self._select_v10_reminder)
        return page

    def _open_reminders(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        self.workspace_stack.setCurrentWidget(self._reminders_page)
        self._activate_nonchat_aliases("reminders")
        self._chats_expanded = False
        self._update_chat_submenu_visibility()
        self._refresh_v10_reminders()

    def _refresh_v10_reminders(self):
        try:
            rows = list_reminders()
            self.reminder_list.clear()
            for item in rows:
                label = (
                    f"#{item['id']}  ·  {item['content']}\n"
                    f"{item['due_at']}  ·  {item['status'].upper()}"
                )
                row = QListWidgetItem(label)
                row.setData(Qt.ItemDataRole.UserRole, item)
                self.reminder_list.addItem(row)
            self.reminder_status.setText(
                f"{len(rows)} reminder record(s) · pending reminders can be edited or deleted."
            )
        except Exception as exc:
            self.reminder_status.setText(f"Could not load reminders: {exc}")

    def _select_v10_reminder(self, current, _previous):
        if current is None:
            return
        item = current.data(Qt.ItemDataRole.UserRole) or {}
        if item.get("status") != "pending":
            self._editing_reminder_id = None
            self.reminder_text.clear()
            self.reminder_due.clear()
            self.reminder_save.setText("Add reminder")
            self.reminder_status.setText("Only pending reminders can be edited; this record can still be deleted.")
            return
        self._editing_reminder_id = int(item["id"])
        self.reminder_text.setText(str(item.get("content", "")))
        self.reminder_due.setText(str(item.get("due_at", "")))
        self.reminder_save.setText("Save changes")

    def _clear_v10_reminder_form(self):
        self._editing_reminder_id = None
        self.reminder_text.clear()
        self.reminder_due.clear()
        self.reminder_save.setText("Add reminder")
        self.reminder_list.clearSelection()

    def _save_v10_reminder(self):
        content = self.reminder_text.text()
        due_at = self.reminder_due.text()
        try:
            if self._editing_reminder_id is None:
                reminder_id = add_reminder(content, due_at)
                self.reminder_status.setText(f"Reminder #{reminder_id} saved locally.")
            else:
                reminder_id = self._editing_reminder_id
                if not update_reminder(reminder_id, content, due_at):
                    raise ValueError("This reminder is no longer pending and cannot be edited.")
                self.reminder_status.setText(f"Reminder #{reminder_id} updated.")
            self._clear_v10_reminder_form()
            self._refresh_v10_reminders()
        except Exception as exc:
            QMessageBox.warning(self, "Reminder not saved", str(exc))

    def _delete_v10_reminder(self):
        current = self.reminder_list.currentItem()
        if current is None:
            QMessageBox.information(self, "Select a reminder", "Choose a reminder record first.")
            return
        item = current.data(Qt.ItemDataRole.UserRole) or {}
        reminder_id = int(item.get("id", 0))
        answer = QMessageBox.question(
            self, "Delete reminder", "Permanently delete this reminder record?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if delete_reminder(reminder_id):
            self._clear_v10_reminder_form()
            self._refresh_v10_reminders()
            self.reminder_status.setText(f"Reminder #{reminder_id} deleted.")
        else:
            self.reminder_status.setText("That reminder record no longer exists.")

    def _activate_nonchat_aliases(self, section):
        self.transcript = self._voice_transcript
        self.prompt = self._voice_prompt
        self.send_btn = self._voice_send
        self.mic_btn = self._voice_mic
        self.stop_btn = self._voice_stop
        self._active_workspace = str(section)
        self._set_orb_activity()

    def _open_applications(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        self.workspace_stack.setCurrentWidget(self._applications_page)
        self._activate_nonchat_aliases("applications")
        self._chats_expanded = False
        self._update_chat_submenu_visibility()
        self._discover_v10_apps()

    def _discover_v10_apps(self):
        if self._apps_discovery_running:
            return
        self._apps_discovery_running = True
        self.apps_refresh.setEnabled(False)
        self.apps_status.setText("Discovering installed applications…")
        task = _AppDiscoveryTask()

        def completed(found):
            self._apps_discovery_running = False
            self._apps_inventory = dict(found or {})
            self.apps_list.clear()
            for name, command in sorted(self._apps_inventory.items()):
                row = QListWidgetItem(str(name).title())
                row.setData(Qt.ItemDataRole.UserRole, (name, command))
                self.apps_list.addItem(row)
            self._filter_v10_apps(self.apps_search.text())
            self.apps_refresh.setEnabled(True)
            self.apps_status.setText(
                f"{len(self._apps_inventory)} application launch entries discovered."
            )

        def failed(message):
            self._apps_discovery_running = False
            self.apps_refresh.setEnabled(True)
            self.apps_status.setText(f"Application discovery failed: {message}")

        task.signals.status.connect(lambda message: self.apps_status.setText(str(message)))
        task.signals.apps.connect(completed)
        task.signals.failed.connect(failed)
        try:
            self.pool.start(task)
        except Exception as exc:
            failed(f"{type(exc).__name__}: {exc}")

    def _filter_v10_apps(self, value):
        term = str(value or "").strip().casefold()
        for index in range(self.apps_list.count()):
            item = self.apps_list.item(index)
            item.setHidden(term not in item.text().casefold())

    def _on_task_action_result(self, step, history_target, result):
        """Preserve the shared task pipeline and transition only after a verified final app launch."""
        should_transition = (
            getattr(step, "operation", "") == "open_app"
            and launch_result_is_process_verified(result)
            and getattr(self, "_task_index", -1) >= len(getattr(self, "_task_steps", [])) - 1
        )
        super()._on_task_action_result(step, history_target, result)
        if should_transition:
            QTimer.singleShot(250, self._begin_app_launch_transition)

    def _launch_v10_app(self):
        if self.busy:
            self.apps_status.setText("Finish or stop the current VICE request before launching another app.")
            return
        row = self.apps_list.currentItem()
        if row is None:
            QMessageBox.information(self, "Select an application", "Choose an application first.")
            return
        name, command = row.data(Qt.ItemDataRole.UserRole)
        try:
            proposal = self.policy.propose_open(name, command)
            # Selecting this exact app and clicking Launch is an explicit
            # target-bound request. Preserve PolicyBroker integrity/expiry checks
            # without adding a duplicate confirmation for a routine app launch.
            if requires_confirmation(proposal.operation, explicitly_requested=True):
                answer = QMessageBox.question(
                    self, "Approve application launch",
                    f"Allow VICE to launch {str(name).title()}?\n\n"
                    f"Command: {' '.join(command)}\n\nThis approval is one-use and expires automatically.",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    self.policy.reject(proposal.action_id)
                    self.apps_status.setText("Launch cancelled; no application was started.")
                    return
            approved = self.policy.approve(proposal.action_id, proposal.fingerprint)
            self.busy = True
            self.apps_launch.setEnabled(False)
            self.apps_status.setText(f"Launching {str(name).title()}…")
            self.status_label.setText("●  EXECUTING APPROVED ACTION")
            self.send_btn.setEnabled(False)
            self.new_chat_btn.setEnabled(False)
            self.model_box.setEnabled(False)
            self.stop_btn.setVisible(True)
            self.stop_btn.setEnabled(True)
            self._active_action_cancel = threading.Event()
            cancel_event = self._active_action_cancel
            task = _ApprovedActionTask(approved, cancel_event=cancel_event)
            self._active_action_task = task

            def completed(result):
                if self._active_action_cancel is cancel_event:
                    self._active_action_cancel = None
                self._active_action_task = None
                self.apps_status.setText(str(result))
                self.apps_launch.setEnabled(True)
                self._finish_request()
                result_text = str(result or "")
                if result_text.startswith(("Application launch verified at process level:",
                                           "Windows accepted the launch request for ")):
                    self._begin_app_launch_transition()

            def failed(message):
                if self._active_action_cancel is cancel_event:
                    self._active_action_cancel = None
                self._active_action_task = None
                self.apps_status.setText(f"Launch failed: {message}")
                self.apps_launch.setEnabled(True)
                self._finish_request(error=True)

            task.signals.result.connect(completed)
            task.signals.failed.connect(failed)
            try:
                self.pool.start(task)
            except Exception:
                self._active_action_cancel = None
                self._active_action_task = None
                self._finish_request(error=True)
                raise
        except Exception as exc:
            self.apps_launch.setEnabled(True)
            QMessageBox.warning(self, "Launch not approved", str(exc))

    def _activate_voice_aliases(self):
        self.transcript = self._voice_transcript
        self.prompt = self._voice_prompt
        self.send_btn = self._voice_send
        self.mic_btn = self._voice_mic
        self.stop_btn = self._voice_stop
        self._active_workspace = "voice"
        self._set_orb_activity()

    def _activate_chat_aliases(self):
        self.transcript = self._chat_transcript
        self.prompt = self._chat_prompt
        self.send_btn = self._chat_send
        self.mic_btn = self._chat_mic
        self.stop_btn = self._chat_stop
        self._active_workspace = "chats"
        self._set_orb_activity()

    def _show_workspace(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        self.workspace_stack.setCurrentWidget(self._voice_page)
        self._activate_voice_aliases()
        self._chats_expanded = False
        self._update_chat_submenu_visibility()
        self.voice_nav.setChecked(True)
        self.chats_nav.setChecked(False)
        self._load_conversation(self.conversation_id)
        self.orb_status.setText("Standing by • Ask VICE anything")
        self.prompt.setFocus()

    def _refresh_conversations(self):
        """Refresh inherited history, then restore the active V10 title filter."""
        super()._refresh_conversations()
        # QListWidget's inherited size hints can collapse to zero-height rows
        # while it is reparented from the legacy dialog into the compact sidebar.
        # Give each row a deterministic height so the bounded viewport computes
        # a real scroll range for long histories on Windows' native Qt styles.
        for index in range(self.conversation_list.count()):
            item = self.conversation_list.item(index)
            item.setSizeHint(QSize(0, 34))
        self.conversation_list.doItemsLayout()
        # Parent lifecycle calls this after loading, renaming and deleting chats.
        # Reapply the inline filter after every rebuild so hidden rows stay hidden.
        if hasattr(self, "recent_search") and hasattr(self, "recent_empty_state"):
            self._filter_v10_conversations(self.recent_search.text())
            self.conversation_list.doItemsLayout()

    def _open_chats_panel(self, *_signal_args, force_open=False):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        was_chats = self._active_workspace == "chats"
        self.workspace_stack.setCurrentWidget(self._chats_page)
        self._activate_chat_aliases()
        self._chats_expanded = True if force_open or not was_chats else not self._chats_expanded
        self._update_chat_submenu_visibility()
        self.chats_nav.setChecked(True)
        self.voice_nav.setChecked(False)
        self._refresh_conversations()
        self._render_transcript()
        self.prompt.setFocus()

    def _close_chats_panel(self):
        self._show_workspace()

    def _update_chat_submenu_visibility(self):
        visible = bool(self._chats_expanded and not self.sidebar_collapsed)
        self.recent_container.setVisible(visible)
        # The panel owns its own layout and the list is the only scrollable area.
        self.conversation_list.setVisible(True)
        self.new_chat_btn.setVisible(True)
        self.recent_label.setVisible(True)
        self.recent_search.setVisible(True)
        if visible:
            self._filter_v10_conversations(self.recent_search.text())

    def _filter_v10_conversations(self, query):
        """Filter titles in-place without changing stored conversations or active chat."""
        term = str(query or "").strip().casefold()
        active_id = self.conversation_id
        selected_item = None
        visible_count = 0
        self.conversation_list.blockSignals(True)
        for index in range(self.conversation_list.count()):
            item = self.conversation_list.item(index)
            matches = not term or term in item.text().casefold()
            item.setHidden(not matches)
            if matches:
                visible_count += 1
                if item.data(Qt.ItemDataRole.UserRole) == active_id:
                    selected_item = item
        self.conversation_list.setCurrentItem(selected_item)
        self.conversation_list.blockSignals(False)
        if visible_count:
            self.recent_empty_state.hide()
        elif term:
            self.recent_empty_state.setText("No chats match your search")
            self.recent_empty_state.show()
        else:
            self.recent_empty_state.setText("No recent chats yet")
            self.recent_empty_state.show()

    def _conversation_selected(self, current, _previous):
        if current is not None and not self.busy:
            self._load_conversation(current.data(Qt.ItemDataRole.UserRole))
            self._filter_v10_conversations(self.recent_search.text())
            # Recent conversations open inside the dedicated Chats workspace;
            # they never pop a separate dialog or switch to the Voice orb page.
            if self._active_workspace != "chats":
                self._open_chats_panel(force_open=True)

    def _new_conversation(self):
        if self.busy:
            return
        from . import database
        self.conversation_id = database.create_conversation()
        self._load_conversation(self.conversation_id)
        if self._active_workspace == "chats":
            self._chat_prompt.clear()
            self._chat_prompt.setFocus()
        else:
            self._voice_prompt.clear()
            self._voice_prompt.setFocus()

    def _new_chat_from_v10(self):
        if self.busy:
            return
        self._activate_chat_aliases()
        self.recent_search.clear()
        self._new_conversation()
        self._open_chats_panel(force_open=True)

    def _toggle_sidebar(self):
        self.sidebar_collapsed = not self.sidebar_collapsed
        collapsed = self.sidebar_collapsed
        self.sidebar.setFixedWidth(76 if collapsed else 250)
        self.brand_label.setText("V" if collapsed else "VICE")
        self.sidebar_eyebrow.setVisible(not collapsed)
        self.sidebar_toggle.setText("›" if collapsed else "☰")
        self.sidebar_toggle.setToolTip("Expand sidebar" if collapsed else "Collapse sidebar")
        for key, button in self.nav_buttons.items():
            button.setText({
                "Voice":"◉", "Chats":"▤", "Applications":"▦",
                "Connectors":"⌁", "Skills":"✧", "GFG Classes":"▣", "Reminders":"◷"
            }[key] if collapsed else {
                "Voice":"◉   Voice", "Chats":"▤   Chats", "Applications":"▦   Applications",
                "Connectors":"⌁   Connectors", "Skills":"✧   Skills",
                "GFG Classes":"▣   GFG Classes", "Reminders":"◷   Reminders"
            }[key])
            button.setToolTip(key)
        self._update_chat_submenu_visibility()
        self.profile_menu_button.setText("◉" if collapsed else "◉   Profile  ▾")

    def _set_orb_activity(self):
        if not hasattr(self, "orb") or self._closing:
            return
        speaking_event = getattr(self.speech, "_speaking", None)
        speaking = bool(speaking_event and getattr(speaking_event, "is_set", lambda: False)())
        if speaking:
            mode = "speaking"
        elif self._voice_capture_task is not None or self.wake_enabled:
            mode = "listening"
        elif self.busy:
            mode = "thinking"
        else:
            mode = "idle"
        self.orb.set_mode(mode)
        compact = mode in {"thinking", "speaking"}
        if compact != getattr(self, "_orb_compact", False):
            self._orb_compact = compact
            orb_target = 156 if compact else 280
            hero_target = 220 if compact else 360
            for previous in (self._orb_size_animation, self._hero_size_animation):
                if previous is not None:
                    previous.stop()
            self._orb_size_animation = QPropertyAnimation(self.orb, b"maximumHeight", self)
            self._orb_size_animation.setDuration(260)
            self._orb_size_animation.setStartValue(self.orb.maximumHeight())
            self._orb_size_animation.setEndValue(orb_target)
            self._orb_size_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._hero_size_animation = QPropertyAnimation(self.hero, b"maximumHeight", self)
            self._hero_size_animation.setDuration(260)
            self._hero_size_animation.setStartValue(self.hero.maximumHeight())
            self._hero_size_animation.setEndValue(hero_target)
            self._hero_size_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._orb_size_animation.start()
            self._hero_size_animation.start()
        self.orb.set_rendering_enabled(
            self._active_workspace == "voice" and not self.isMinimized()
        )

    def _send(self):
        if hasattr(self, "orb"):
            self.orb.set_mode("thinking")
        super()._send()
        self._set_orb_activity()

    def _composer_listen(self):
        if hasattr(self, "orb"):
            self.orb.set_mode("listening")
        super()._composer_listen()
        self._set_orb_activity()

    def _composer_listen_finished(self, result, error=""):
        super()._composer_listen_finished(result, error)
        self._set_orb_activity()

    def _refresh_pipeline_status(self):
        super()._refresh_pipeline_status()
        self._set_orb_activity()

    def _start_chat_generation(self, text=None):
        original_prompt = self.config.get("system_prompt", "")
        styles = {
            "natural": "Use a natural, balanced conversational style.",
            "concise": "Prefer concise answers. Lead with the answer and avoid unnecessary detail.",
            "detailed": "Explain thoroughly and structure complex answers into clear steps.",
            "friendly": "Use a warm, friendly and encouraging conversational tone.",
            "professional": "Use a clear, polished and professional tone.",
        }
        style = str(self.config.get("response_style", "natural")).lower()
        instruction = styles.get(style, styles["natural"])
        custom = str(self.config.get("custom_instructions", "")).strip()
        additions = f"User response-style preference: {instruction}"
        if custom:
            additions += f"\n\nUser custom instructions (follow when compatible with safety and system requirements):\n{custom}"
        self.config["system_prompt"] = f"{original_prompt}\n\n{additions}"
        try:
            super()._start_chat_generation(text)
        finally:
            # The worker captures its system prompt before returning; do not
            # mutate the persisted base system prompt in memory.
            self.config["system_prompt"] = original_prompt

    def _on_finished(self, answer):
        super()._on_finished(answer)
        if (
            self._active_workspace == "voice"
            and bool(self.config.get("auto_speak_responses", True))
        ):
            try:
                self.speech.speak(str(answer or "")[:4000])
            except Exception:
                logger.exception("Could not queue the configured spoken response")

    def _on_system_metrics(self, snapshot):
        self._metrics_task_active = False
        if self._closing:
            return
        cpu, ram = snapshot.get("cpu_percent"), snapshot.get("ram_percent")
        gpu, vram = snapshot.get("gpu_percent"), snapshot.get("vram_percent")
        used, total = snapshot.get("ram_used_gb"), snapshot.get("ram_total_gb")
        self.metric_labels["cpu"].setText(f"{cpu:.0f}%" if cpu is not None else "Unavailable")
        self.metric_labels["ram"].setText(
            f"{used:.1f}/{total:.1f} GB · {ram:.0f}%"
            if used is not None and total is not None and ram is not None
            else (f"{ram:.0f}%" if ram is not None else "Unavailable")
        )
        self.metric_labels["gpu"].setText(f"{gpu:.0f}%" if gpu is not None else "Unavailable")
        self.metric_labels["vram"].setText(f"{vram:.0f}%" if vram is not None else "Unavailable")
        for key, value in (("ram", ram), ("cpu", cpu), ("gpu", gpu), ("vram", vram)):
            self.metric_bars[key].setValue(max(0, min(100, round(value or 0))))
            self.metric_bars[key].setEnabled(value is not None)
        down, up = snapshot.get("download_mbps"), snapshot.get("upload_mbps")
        self.metric_labels["network"].setText(
            f"↓ {down:.2f} Mbps    ↑ {up:.2f} Mbps"
            if down is not None and up is not None else "Sampling…"
        )

    def _on_system_metrics_failed(self, message):
        self._metrics_task_active = False
        logger.warning("System metrics refresh failed: %s", message)
        for key, label in self.metric_labels.items():
            label.setText("Unavailable")
            if key in self.metric_bars:
                self.metric_bars[key].setValue(0)
                self.metric_bars[key].setEnabled(False)

    def _emergency_stop(self):
        super()._emergency_stop()
        self.wake_toggle.blockSignals(True)
        self.wake_toggle.setChecked(False)
        self.wake_toggle.blockSignals(False)
        self.wake_status.setText("Stopped by Emergency Stop")
        self.wake_status.setStyleSheet("color:#FF9696;")
        self.wake_toggle.setStyleSheet("color:#FF9696;")

    def _open_voice_devices(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        super()._open_voice_devices()
        if hasattr(self, "wake_toggle"):
            self.wake_toggle.blockSignals(True)
            self.wake_toggle.setChecked(bool(self.wake_enabled))
            self.wake_toggle.blockSignals(False)
            self.wake_status.setText(
                "Listening for VICE / Hey VICE" if self.wake_enabled else "Wake word is off"
            )
            self.wake_toggle.setStyleSheet("color:#65D69A;" if self.wake_enabled else "color:#FF9696;")

    def _set_v10_wake_word(self, enabled):
        if not enabled:
            listener = self.wake_listener
            self.wake_enabled = False
            if listener is not None:
                try:
                    listener.stop()
                except Exception:
                    logger.exception("Could not stop the VICE wake-word listener")
            self.wake_status.setText("Wake-word listener stopping or off")
            self.wake_status.setStyleSheet("color:#FF9696;")
            self.wake_toggle.setStyleSheet("color:#FF9696;")
            self._set_orb_activity()
            return
        try:
            model = Path(self.config.get("wake_word_model_path") or (
                Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "ViceAI" / "models" /
                "sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20"
            ))
            if not model.is_absolute():
                model = Path(__file__).resolve().parent.parent / model
            legacy = Path(self.config.get("vosk_model_path", "models/vosk-model-small-en-us-0.15"))
            if not legacy.is_absolute():
                legacy = Path(__file__).resolve().parent.parent / legacy
            listener = WakeWordListener(
                str(legacy), "vice", input_device=self._voice_device_selector,
                keyword_model_path=str(model),
            )
            self.wake_listener = listener
            self.wake_enabled = True
            self._v10_wake_events = _Signals(self)
            self._v10_wake_events.status.connect(self._on_v10_wake_event)
            self._v10_wake_events.failed.connect(self._on_v10_wake_failed)
            listener.start(
                lambda: self._v10_wake_events.status.emit({"event":"wake"}),
                on_ready=lambda: self._v10_wake_events.status.emit({"event":"ready"}),
                on_reconnecting=lambda message: self._v10_wake_events.status.emit({"event":"reconnecting","message":message}),
                on_status=lambda status: self._v10_wake_events.status.emit({"event":"status","snapshot":status}),
                on_error=lambda message: self._v10_wake_events.failed.emit(str(message)),
            )
            self.wake_status.setText("Starting local Sherpa-ONNX listener…")
            self.wake_status.setStyleSheet("color:#E7C77A;")
            self.wake_toggle.setStyleSheet("color:#E7C77A;")
        except Exception as exc:
            self.wake_enabled = False
            self.wake_listener = None
            self.wake_toggle.blockSignals(True)
            self.wake_toggle.setChecked(False)
            self.wake_toggle.blockSignals(False)
            self.wake_status.setText(f"Unavailable: {exc}")
            self.wake_status.setStyleSheet("color:#FF9696;")
            self.wake_toggle.setStyleSheet("color:#FF9696;")

    def _on_v10_wake_event(self, payload):
        event = payload.get("event")
        if event == "ready":
            self.wake_status.setText("Listening for VICE / Hey VICE")
            self.wake_status.setStyleSheet("color:#65D69A;")
            self.wake_toggle.setStyleSheet("color:#65D69A;")
        elif event == "reconnecting":
            self.wake_status.setText(f"Reconnecting microphone: {payload.get('message','')}")
            self.wake_status.setStyleSheet("color:#E7C77A;")
            self.wake_toggle.setStyleSheet("color:#E7C77A;")
        elif event == "status":
            snap = payload.get("snapshot", {})
            self.orb.set_audio_level(snap.get("audio_level", 0.0))
            if snap.get("state") == "LISTENING":
                self.wake_status.setText(f"Listening · {snap.get('input_device') or 'Windows input'}")
        elif event == "wake":
            if not self.wake_enabled:
                return
            self.wake_enabled = False
            if self.wake_listener is not None:
                self.wake_listener.stop()
            self.wake_toggle.blockSignals(True)
            self.wake_toggle.setChecked(False)
            self.wake_toggle.blockSignals(False)
            self.wake_status.setText("Wake phrase detected · opening voice capture")
            self.wake_status.setStyleSheet("color:#65D69A;")
            self.wake_toggle.setStyleSheet("color:#FF9696;")
            if self.busy:
                self.wake_status.setText("Wake phrase detected, but VICE is busy. Try again after the current request.")
                self._set_orb_activity()
                return
            self.workspace_stack.setCurrentWidget(self._voice_page)
            self._activate_voice_aliases()
            self.voice_nav.setChecked(True)
            self.chats_nav.setChecked(False)
            self._chats_expanded = False
            self._update_chat_submenu_visibility()
            self._wake_capture_wait_attempts = 0
            QTimer.singleShot(100, self._start_capture_after_wake)
        self._set_orb_activity()

    def _start_capture_after_wake(self):
        listener = self.wake_listener
        if listener is not None and listener.is_alive:
            self._wake_capture_wait_attempts += 1
            if self._wake_capture_wait_attempts >= 30:
                self.wake_status.setText("Microphone hand-off timed out. Check the selected Windows input device.")
                self.wake_status.setStyleSheet("color:#FF9696;")
                return
            QTimer.singleShot(100, self._start_capture_after_wake)
            return
        self._composer_listen()

    def _on_v10_wake_failed(self, message):
        self.wake_enabled = False
        self.wake_listener = None
        self.wake_toggle.blockSignals(True)
        self.wake_toggle.setChecked(False)
        self.wake_toggle.blockSignals(False)
        self.wake_status.setText(f"Wake-word error: {message}")
        self.wake_status.setStyleSheet("color:#FF9696;")
        self.wake_toggle.setStyleSheet("color:#FF9696;")
        self._set_orb_activity()

    def _show_reserved_page(self, section):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        page = self._connectors_page if section == "Connectors" else self._skills_page
        self.workspace_stack.setCurrentWidget(page)
        self._activate_nonchat_aliases(section.lower())
        self._chats_expanded = False
        self._update_chat_submenu_visibility()

    def _open_profile_page(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        self.workspace_stack.setCurrentWidget(self._profile_page)
        self._activate_nonchat_aliases("profile")
        self._chats_expanded = False
        self._update_chat_submenu_visibility()

    def _open_personalization_page(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        self.workspace_stack.setCurrentWidget(self._personalization_page)
        self._activate_nonchat_aliases("personalization")
        self._chats_expanded = False
        self._update_chat_submenu_visibility()

    def _local_logout_notice(self):
        QMessageBox.information(
            self, "Log out",
            "No remote account session is active. VICE continues to run as a local desktop application.",
        )

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == __import__("PySide6.QtCore", fromlist=["QEvent"]).QEvent.Type.WindowStateChange:
            if not self.isMinimized() and self._floating_orb is not None:
                self._floating_orb.hide()

    def closeEvent(self, event):
        if self._floating_orb is not None:
            self._floating_orb.close()
            self._floating_orb = None
        if self.wake_listener is not None and self.wake_listener.is_alive:
            try:
                self.wake_listener.stop()
            except Exception:
                logger.exception("Could not stop wake-word listener during v10 shutdown")
        super().closeEvent(event)


def run_pyside6_v10():
    """Launch the v10 desktop shell while retaining the legacy launcher."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    app.setApplicationName("VICE")
    window = ViceV10Window()
    window.show()
    return app.exec()
