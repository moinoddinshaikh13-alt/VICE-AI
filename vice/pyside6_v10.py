"""VICE v10 PySide6 presentation layer.

This module composes the approved three-column experience over the existing
VICEWindow service/controller implementation. Backend policy, persistence,
model routing, GFG automation and voice services remain authoritative.
"""
from __future__ import annotations

import os
import logging
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QMainWindow, QMenu, QMessageBox, QPushButton,
    QSizePolicy, QStackedWidget, QTextBrowser, QVBoxLayout, QWidget,
)

from .pyside6_app import ViceWindow, _Signals, _vice_icon
from .wakeword import WakeWordListener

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
"""

class ViceV10Window(ViceWindow):
    """Approved VICE v10 shell with existing VICE services and workflows."""

    def __init__(self, *, config=None, client=None):
        super().__init__(config=config, client=client)
        self.setWindowTitle("VICE — Personal AI")
        self.setMinimumSize(1180, 760)
        self.resize(1600, 980)
        self.setStyleSheet(V10_QSS)
        self.setWindowIcon(_vice_icon())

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
            for widget in (self.model_box, self.mode_box, self.unload_model_btn):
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
        self.recent_label = QLabel("RECENT")
        self.recent_label.setObjectName("V10Section")
        side.addWidget(self.recent_label)
        self.conversation_list.setMaximumHeight(230)
        side.addWidget(self.conversation_list)
        side.addWidget(self.new_chat_btn)
        self.conversation_list.setVisible(False)
        self.new_chat_btn.setVisible(False)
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
            ("Settings", self._open_voice_devices),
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
        self._voice_prompt = self.prompt
        self._voice_send = self.send_btn
        self._voice_mic = self.mic_btn
        self._voice_stop = self.stop_btn
        self.think_toggle = QCheckBox("Think")
        self.think_toggle.setToolTip("Use VICE's deeper reasoning mode")
        self.think_toggle.setChecked(str(self.config.get("response_mode", "auto")).lower() == "think")
        self.think_toggle.toggled.connect(
            lambda enabled: self.mode_box.setCurrentText("Think" if enabled else "Auto")
        )
        self.mode_box.setCurrentText("Think" if self.think_toggle.isChecked() else "Auto")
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
        self._chat_mic = QPushButton("🎙")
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
            box.addWidget(name)
            box.addWidget(value)
            grid.addWidget(card, index // 2, index % 2)
            self.metric_labels[key] = value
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

    def _activate_voice_aliases(self):
        self.transcript = self._voice_transcript
        self.prompt = self._voice_prompt
        self.send_btn = self._voice_send
        self.mic_btn = self._voice_mic
        self.stop_btn = self._voice_stop
        self._active_workspace = "voice"

    def _activate_chat_aliases(self):
        self.transcript = self._chat_transcript
        self.prompt = self._chat_prompt
        self.send_btn = self._chat_send
        self.mic_btn = self._chat_mic
        self.stop_btn = self._chat_stop
        self._active_workspace = "chats"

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

    def _open_chats_panel(self):
        if self.busy:
            self.status_label.setText("●  REQUEST IN PROGRESS")
            return
        self.workspace_stack.setCurrentWidget(self._chats_page)
        self._activate_chat_aliases()
        self._chats_expanded = True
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
        self.recent_label.setVisible(visible)
        self.conversation_list.setVisible(visible)
        self.new_chat_btn.setVisible(visible)

    def _conversation_selected(self, current, _previous):
        if current is not None and not self.busy:
            self._load_conversation(current.data(Qt.ItemDataRole.UserRole))
            # Recent conversations open inside the dedicated Chats workspace;
            # they never pop a separate dialog or switch to the Voice orb page.
            if self._active_workspace != "chats":
                self._open_chats_panel()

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
        self._activate_chat_aliases()
        self._new_conversation()
        self._open_chats_panel()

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

    def _on_system_metrics(self, snapshot):
        self._metrics_task_active = False
        if self._closing:
            return
        cpu, ram = snapshot.get("cpu_percent"), snapshot.get("ram_percent")
        gpu, vram = snapshot.get("gpu_percent"), snapshot.get("vram_percent")
        used, total = snapshot.get("ram_used_gb"), snapshot.get("ram_total_gb")
        self.metric_labels["cpu"].setText(f"{cpu:.0f}%" if cpu is not None else "Unavailable")
        self.metric_labels["ram"].setText(
            f"{used:.1f}/{total:.1f} GB" if used is not None and total is not None
            else (f"{ram:.0f}%" if ram is not None else "Unavailable")
        )
        self.metric_labels["gpu"].setText(f"{gpu:.0f}%" if gpu is not None else "Unavailable")
        self.metric_labels["vram"].setText(f"{vram:.0f}%" if vram is not None else "Unavailable")
        down, up = snapshot.get("download_mbps"), snapshot.get("upload_mbps")
        self.metric_labels["network"].setText(
            f"↓ {down:.2f} Mbps    ↑ {up:.2f} Mbps"
            if down is not None and up is not None else "Sampling…"
        )

    def _on_system_metrics_failed(self, message):
        self._metrics_task_active = False
        logger.warning("System metrics refresh failed: %s", message)
        for label in self.metric_labels.values():
            label.setText("Unavailable")

    def _emergency_stop(self):
        super()._emergency_stop()
        self.wake_toggle.blockSignals(True)
        self.wake_toggle.setChecked(False)
        self.wake_toggle.blockSignals(False)
        self.wake_status.setText("Stopped by Emergency Stop")
        self.wake_status.setStyleSheet("color:#FF9696;")

    def _open_voice_devices(self):
        super()._open_voice_devices()
        if hasattr(self, "wake_toggle"):
            self.wake_toggle.blockSignals(True)
            self.wake_toggle.setChecked(bool(self.wake_enabled))
            self.wake_toggle.blockSignals(False)
            self.wake_status.setText(
                "Listening for VICE / Hey VICE" if self.wake_enabled else "Wake word is off"
            )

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
            self.wake_status.setStyleSheet("color:#E0A0A0;")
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
        except Exception as exc:
            self.wake_enabled = False
            self.wake_listener = None
            self.wake_toggle.blockSignals(True)
            self.wake_toggle.setChecked(False)
            self.wake_toggle.blockSignals(False)
            self.wake_status.setText(f"Unavailable: {exc}")
            self.wake_status.setStyleSheet("color:#FF9696;")

    def _on_v10_wake_event(self, payload):
        event = payload.get("event")
        if event == "ready":
            self.wake_status.setText("Listening for VICE / Hey VICE")
            self.wake_status.setStyleSheet("color:#65D69A;")
        elif event == "reconnecting":
            self.wake_status.setText(f"Reconnecting microphone: {payload.get('message','')}")
            self.wake_status.setStyleSheet("color:#E7C77A;")
        elif event == "status":
            snap = payload.get("snapshot", {})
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
            QTimer.singleShot(250, self._composer_listen)
        self._set_orb_activity()

    def _on_v10_wake_failed(self, message):
        self.wake_enabled = False
        self.wake_listener = None
        self.wake_toggle.blockSignals(True)
        self.wake_toggle.setChecked(False)
        self.wake_toggle.blockSignals(False)
        self.wake_status.setText(f"Wake-word error: {message}")
        self.wake_status.setStyleSheet("color:#FF9696;")
        self._set_orb_activity()

    def _show_reserved_page(self, section):
        QMessageBox.information(
            self, section,
            f"{section} is reserved in the VICE v10 navigation. No provider or skill is connected yet.",
        )

    def _open_profile_page(self):
        QMessageBox.information(
            self, "Profile",
            "VICE is running in local mode. Profile and account identity are not configured.",
        )

    def _open_personalization_page(self):
        QMessageBox.information(
            self, "Personalization",
            "Personalization controls will be exposed here after their preferences are connected to the local configuration.",
        )

    def _local_logout_notice(self):
        QMessageBox.information(
            self, "Log out",
            "No remote account session is active. VICE continues to run as a local desktop application.",
        )

    def closeEvent(self, event):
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
