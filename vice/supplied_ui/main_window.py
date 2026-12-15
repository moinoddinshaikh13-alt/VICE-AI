import datetime
import uuid
import json
import os
import threading
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QThread, QTimer, Signal, Slot, QDateTime, QUrl
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QDateTimeEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .neural_orb import NeuralOrbWidget
from .vice_backend import (
    CHATS_FILE, SETTINGS_FILE, GAMES_FILE, LocalStore,
    OllamaManager, SystemVitalsMonitor, WindowsActionBroker,
    load_chats, create_chat, rename_chat, delete_chat,
    append_chat_message, create_reminder, get_reminders,
    create_recurring_reminder, get_recurring_reminders,
    pause_recurring_reminder_by_id, resume_recurring_reminder_by_id,
    update_recurring_reminder_by_id, cancel_recurring_reminder_by_id,
    get_gfg_schedules, get_workflow_definitions, get_workflow_runs,
    get_activity_history, create_workflow, schedule_workflow,
    enable_workflow, remove_workflow,
)
from .voice_engine import MicrophoneAnalyzer, SpeechCaptureWorker, TTSSpeaker, WakeWordWorker
from .gfg_ui_service import GFGTaskWorker
from .browser_ui_service import BrowserTaskWorker
from .document_ui_service import DocumentTaskWorker
from .background_workers import FunctionWorker, SystemVitalsWorker
from vice.diagnostics import run_diagnostics, format_diagnostics
from vice.cancellation import EmergencyStopCoordinator
from vice.runtime_context import build_runtime_capability_facts
from vice.config import load_config
from vice.automation import due_reminders, due_recurring_reminders
from vice.windows_notifications import show_windows_toast

DESKTOP_THEME_PRESETS: Dict[str, Dict[str, str]] = {
    "Liquid Obsidian": {
        "mode": "dark",
        "bg": "#090C12",
        "sidebar": "#0C1018",
        "surface": "#111622",
        "elevated": "#171E2E",
        "accent": "#00E5FF",
        "secondary": "#7C4DFF",
        "desc": "Deep obsidian studio with electric cyan & violet",
    },
    "Midnight Sapphire": {
        "mode": "dark",
        "bg": "#070B14",
        "sidebar": "#0A101D",
        "surface": "#101829",
        "elevated": "#162138",
        "accent": "#38BDF8",
        "secondary": "#818CF8",
        "desc": "Abyssal indigo slate with luminous sky & periwinkle",
    },
    "Emerald Carbon": {
        "mode": "dark",
        "bg": "#080D0C",
        "sidebar": "#0B1211",
        "surface": "#101A18",
        "elevated": "#162421",
        "accent": "#10B981",
        "secondary": "#2DD4BF",
        "desc": "Precision carbon graphite with emerald & seafoam",
    },
    "Amber Noir": {
        "mode": "dark",
        "bg": "#0E0B09",
        "sidebar": "#130F0C",
        "surface": "#1A1410",
        "elevated": "#241C16",
        "accent": "#F59E0B",
        "secondary": "#FB7185",
        "desc": "Warm volcanic charcoal with amber gold & coral",
    },
    "Pearl Daylight": {
        "mode": "light",
        "bg": "#F2F5FA",
        "sidebar": "#E9EEF6",
        "surface": "#FFFFFF",
        "elevated": "#F8FAFD",
        "accent": "#0284C7",
        "secondary": "#6366F1",
        "desc": "Crisp studio porcelain with cerulean & cobalt frost",
    },
    "Warm Alabaster": {
        "mode": "light",
        "bg": "#F6F4EF",
        "sidebar": "#ECE8DF",
        "surface": "#FCFBF8",
        "elevated": "#F3EFE7",
        "accent": "#0D9488",
        "secondary": "#D97706",
        "desc": "Soft mineral ivory with deep teal & warm copper",
    },
}

ACCENT_SWATCHES = [
    ("Cyber Cyan", "#00E5FF", "#7C4DFF"),
    ("Sapphire Sky", "#38BDF8", "#818CF8"),
    ("Electric Violet", "#8B5CF6", "#EC4899"),
    ("Emerald Mint", "#10B981", "#06B6D4"),
    ("Solar Amber", "#F59E0B", "#FB7185"),
    ("Crimson Pulse", "#F43F5E", "#A855F7"),
]


def _hex_rgba(hex_color: str, alpha: float) -> str:
    c = QColor(hex_color)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alpha:.2f})"


def _is_light_hex(hex_color: str) -> bool:
    c = QColor(hex_color)
    lum = (0.299 * c.red() + 0.587 * c.green() + 0.114 * c.blue()) / 255.0
    return lum > 0.55


def _mix_hex(hex_a: str, hex_b: str, ratio_b: float) -> str:
    ca = QColor(hex_a)
    cb = QColor(hex_b)
    t = max(0.0, min(1.0, ratio_b))
    r = int(ca.red() + (cb.red() - ca.red()) * t)
    g = int(ca.green() + (cb.green() - ca.green()) * t)
    b = int(ca.blue() + (cb.blue() - ca.blue()) * t)
    return QColor(r, g, b).name().upper()


def make_mic_icon(color_hex: str, active: bool = False) -> QIcon:
    """Draws the custom Capsule-Stem-Base microphone vector icon cleanly via QPainter."""
    size = 40
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    col = QColor(color_hex)
    pen = QPen(col, 2.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)

    if active:
        p.setBrush(QColor(col.red(), col.green(), col.blue(), 46))
    else:
        p.setBrush(Qt.BrushStyle.NoBrush)

    # Capsule
    p.drawRoundedRect(QRectF(15.0, 6.0, 10.0, 16.5), 5.0, 5.0)
    # Cradle arc
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(10.5, 11.0, 19.0, 17.0), 180 * 16, 180 * 16)
    # Stem & Base
    p.drawLine(QPointF(20.0, 28.0), QPointF(20.0, 34.0))
    p.drawLine(QPointF(14.0, 34.0), QPointF(26.0, 34.0))
    p.end()
    return QIcon(pm)


def build_qss_theme(cfg: Dict) -> str:
    preset_name = cfg.get("preset", "Liquid Obsidian")
    preset = DESKTOP_THEME_PRESETS.get(preset_name, DESKTOP_THEME_PRESETS["Liquid Obsidian"])
    bg = cfg.get("bg") or preset["bg"]
    accent = cfg.get("accent") or preset["accent"]
    secondary = cfg.get("secondary") or preset["secondary"]
    is_light = _is_light_hex(bg)

    if cfg.get("bg") and cfg.get("bg") != preset["bg"]:
        c_bg = QColor(bg)
        sidebar = c_bg.darker(104).name() if is_light else c_bg.lighter(115).name()
        surface = "#FFFFFF" if is_light else c_bg.lighter(132).name()
        elevated = "#F5F7FA" if is_light else c_bg.lighter(155).name()
    else:
        sidebar = preset["sidebar"]
        surface = preset["surface"]
        elevated = preset["elevated"]

    text_primary = "#0F172A" if is_light else "#EDF2FA"
    text_secondary = "#475569" if is_light else "#94A3B8"
    text_muted = "#64748B"
    border = "rgba(15, 23, 42, 0.11)" if is_light else "rgba(255, 255, 255, 0.08)"
    border_strong = "rgba(15, 23, 42, 0.18)" if is_light else "rgba(255, 255, 255, 0.15)"
    track = "rgba(15, 23, 42, 0.09)" if is_light else "rgba(255, 255, 255, 0.07)"
    hover = "rgba(15, 23, 42, 0.05)" if is_light else "rgba(255, 255, 255, 0.06)"
    accent_contrast = "#070B12" if _is_light_hex(accent) else "#F8FAFC"
    input_bg = "#FFFFFF" if is_light else _mix_hex(bg, "#000000", 0.16)
    bubble_user = _mix_hex(surface if is_light else elevated, accent, 0.09)

    return f"""
QMainWindow, QWidget {{
    background-color: {bg};
    color: {text_primary};
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}}
QLabel {{
    background-color: transparent;
}}
QScrollArea {{
    background-color: transparent;
    border: none;
}}
QFrame#Sidebar {{
    background-color: {bg};
    border-right: 1px solid {border};
}}
QFrame#RightSidebar {{
    background-color: {sidebar};
    border-left: 1px solid {border};
}}
QFrame#HeaderBar {{
    background-color: {sidebar};
    border-bottom: 1px solid {border};
}}
QFrame#Card {{
    background-color: {surface};
    border: 1px solid {border};
    border-radius: 14px;
}}
QFrame#UserBubble {{
    background-color: {bubble_user};
    border: 1px solid {_hex_rgba(accent, 0.34)};
    border-radius: 16px;
}}
QFrame#AssistantBubble {{
    background-color: {surface};
    border: 1px solid {border};
    border-radius: 16px;
}}
QFrame#Composer {{
    background-color: {elevated};
    border: 1px solid {border_strong};
    border-radius: 18px;
}}
QLineEdit, QTextEdit, QComboBox {{
    background-color: {input_bg};
    border: 1px solid {border};
    border-radius: 10px;
    padding: 8px 12px;
    color: {text_primary};
}}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus {{
    border-color: {_hex_rgba(accent, 0.55)};
}}
QLineEdit#ComposerInput {{
    background-color: transparent;
    border: none;
    padding: 6px 4px;
    font-size: 14px;
}}
QPushButton {{
    background-color: {elevated};
    border: 1px solid {border};
    border-radius: 10px;
    padding: 7px 13px;
    color: {text_primary};
}}
QPushButton:hover {{
    border-color: {_hex_rgba(accent, 0.50)};
}}
QPushButton#IconGhostBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 6px;
    color: {text_secondary};
}}
QPushButton#IconGhostBtn:hover {{
    background-color: {hover};
    color: {text_primary};
}}
QPushButton#NavBtn {{
    text-align: left;
    background-color: {surface};
    border: 1px solid {border};
    border-radius: 11px;
    padding: 8px 12px;
    color: {text_secondary};
    font-weight: 500;
}}
QPushButton#NavBtn:hover {{
    background-color: {hover};
    border-color: {border_strong};
    color: {text_primary};
}}
QPushButton#NavBtn[active="true"] {{
    background-color: {_hex_rgba(accent, 0.14)};
    border-color: {_hex_rgba(accent, 0.36)};
    color: {accent};
    font-weight: 600;
}}
QPushButton#ThinkBtn {{
    background-color: {hover};
    border: 1px solid {border};
    border-radius: 11px;
    padding: 6px 12px;
    color: {text_secondary};
    font-weight: 500;
}}
QPushButton#ThinkBtn:checked {{
    background-color: {_hex_rgba(secondary, 0.22)};
    border-color: {_hex_rgba(secondary, 0.50)};
    color: {secondary};
    font-weight: 600;
}}
QPushButton#PrimaryBtn {{
    background-color: {accent};
    color: {accent_contrast};
    font-weight: 600;
    border: none;
    border-radius: 11px;
}}
QPushButton#PrimaryBtn:hover {{
    background-color: {_mix_hex(accent, "#FFFFFF" if not is_light else "#000000", 0.14)};
}}
QPushButton#SoftAccentBtn {{
    background-color: {_hex_rgba(accent, 0.13)};
    border: 1px solid {_hex_rgba(accent, 0.35)};
    color: {accent};
    font-weight: 600;
    border-radius: 10px;
}}
QPushButton#ModeTabBtn {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 5px 11px;
    color: {text_secondary};
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#ModeTabBtn:hover {{
    background-color: {hover};
    color: {text_primary};
}}
QPushButton#ModeTabBtn[active="true"] {{
    background-color: {_hex_rgba(accent, 0.16)};
    border-color: {_hex_rgba(accent, 0.40)};
    color: {accent};
    font-weight: 600;
}}
QPushButton#WakeOff {{
    background-color: rgba(244, 63, 94, 0.14);
    border: 1px solid rgba(244, 63, 94, 0.42);
    color: #F43F5E;
    font-weight: 600;
    border-radius: 11px;
    padding: 9px 12px;
}}
QPushButton#WakeOn {{
    background-color: rgba(16, 185, 129, 0.15);
    border: 1px solid rgba(16, 185, 129, 0.48);
    color: #10B981;
    font-weight: 600;
    border-radius: 11px;
    padding: 9px 12px;
}}
QPushButton#StopBtn {{
    background-color: rgba(244, 63, 94, 0.14);
    border: 1px solid rgba(244, 63, 94, 0.45);
    color: #F43F5E;
    font-weight: 600;
    border-radius: 11px;
    padding: 9px 12px;
}}
QPushButton#ResumeBtn {{
    background-color: {hover};
    border: 1px solid {border};
    color: {text_muted};
    font-weight: 600;
    border-radius: 11px;
    padding: 9px 12px;
}}
QPushButton#ResumeBtn[ready="true"] {{
    background-color: {_hex_rgba(accent, 0.15)};
    border-color: {_hex_rgba(accent, 0.42)};
    color: {accent};
}}
QProgressBar {{
    background-color: {track};
    border-radius: 3px;
    height: 6px;
    text-align: center;
}}
QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {accent}, stop:1 {secondary});
    border-radius: 3px;
}}
QListWidget {{
    background-color: transparent;
    border: none;
    outline: none;
}}
QListWidget::item {{
    padding: 6px 8px;
    border-radius: 8px;
    color: {text_secondary};
}}
QListWidget::item:selected {{
    background-color: {_hex_rgba(accent, 0.14)};
    color: {text_primary};
}}
QListWidget#RecentChatsList::item {{
    background-color: {surface};
    border: 1px solid {border};
    border-radius: 10px;
    padding: 9px 12px;
    margin: 2px 0;
    color: {text_primary};
}}
QListWidget#RecentChatsList::item:hover {{
    background-color: {hover};
    border-color: {border_strong};
}}
QListWidget#RecentChatsList::item:selected {{
    background-color: {_hex_rgba(accent, 0.14)};
    border: 1px solid {_hex_rgba(accent, 0.42)};
    color: {accent};
}}
QMenu {{
    background-color: {surface};
    border: 1px solid {border_strong};
    border-radius: 12px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 16px;
    border-radius: 8px;
    color: {text_primary};
}}
QMenu::item:selected {{
    background-color: {hover};
}}
"""


def _format_rate(bps: int) -> str:
    if bps < 1024:
        return f"{bps} B/s"
    if bps < 1024 * 1024:
        return f"{bps / 1024:.1f} KB/s"
    return f"{bps / (1024 * 1024):.2f} MB/s"


class InferenceWorker(QThread):
    completed = Signal(str, str)
    failed = Signal(str)
    mode_changed = Signal(str)
    streamed = Signal(int, str)
    dispatch_completed = Signal(object, str, str)
    dispatch_failed = Signal(object, str)

    def __init__(self, fn, parent=None, generation=None, cancel_event=None):
        super().__init__(parent)
        self.fn = fn
        self.generation = generation
        self.cancel_event = cancel_event or threading.Event()
        self._ui_completed_callback = None
        self._ui_failed_callback = None

    def stop(self):
        self.cancel_event.set()

    def run(self):
        try:
            if self.cancel_event.is_set():
                raise InterruptedError("Inference cancelled before it started.")
            if self.generation is None:
                reply, action_note = self.fn()
            else:
                reply, action_note = self.fn(
                    lambda chunk: self.streamed.emit(self.generation, str(chunk))
                )
            self.completed.emit(reply, action_note or "")
            self.dispatch_completed.emit(self, str(reply or ""), str(action_note or ""))
        except Exception as exc:
            message = str(exc)
            self.failed.emit(message)
            self.dispatch_failed.emit(self, message)


class ViceMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VICE AI")
        self.resize(1420, 880)

        saved_settings = LocalStore.load(SETTINGS_FILE, {})
        default_preset = DESKTOP_THEME_PRESETS["Liquid Obsidian"]
        self.theme_cfg: Dict = {
            "preset": saved_settings.get("preset", "Liquid Obsidian"),
            "bg": saved_settings.get("bg", default_preset["bg"]),
            "accent": saved_settings.get("accent", default_preset["accent"]),
            "secondary": saved_settings.get("secondary", default_preset["secondary"]),
            "sync_orb": saved_settings.get("sync_orb", True),
        }
        self.profile_cfg: Dict = {
            "name": "", "email": "", "role": "", "workspace": "Local"
        }
        self.profile_cfg.update(saved_settings.get("profile", {}) or {})
        self.personalization_cfg: Dict = saved_settings.get(
            "personalization",
            {
                "style": "balanced",
                "rate": 1.0,
                "auto_speak": True,
                "instructions": "",
            },
        )
        self.setStyleSheet(build_qss_theme(self.theme_cfg))

        # Core Services
        self.ollama = OllamaManager()
        self._emergency_stop_coordinator = EmergencyStopCoordinator()
        self.broker = WindowsActionBroker(coordinator=self._emergency_stop_coordinator)
        self.vitals_monitor = SystemVitalsMonitor()
        self.tts = TTSSpeaker(self)
        self.tts.speaking_started.connect(self._on_tts_started)
        self.tts.speaking_finished.connect(self._on_tts_finished)
        self.mic_analyzer = MicrophoneAnalyzer(parent=self)

        # State
        self.sidebar_collapsed = False
        self.chats_expanded = False
        self.think_mode = False
        self.response_mode = "auto"
        self.chats: List[Dict] = load_chats()
        if not self.chats:
            new_id = create_chat()
            self.chats = [{"id": str(new_id), "title": "New chat", "messages": []}]
        self.active_chat_id: str = self.chats[0]["id"]

        self.reminders: List[Dict] = get_reminders()
        self.recurring_reminders: List[Dict] = get_recurring_reminders()
        self.gfg_notes_by_schedule: Dict = dict(saved_settings.get("gfg_notes", {}) or {})
        self.gfg_wake_enabled = bool(saved_settings.get("gfg_wake_to_run_enabled", False))
        self.gfg_auto_join_enabled = bool(saved_settings.get("gfg_auto_join_enabled", False))
        self.gfg_audio_enabled = bool(saved_settings.get("gfg_class_audio_permitted", False) and saved_settings.get("gfg_class_audio_opted_in", False))
        self.gfg_asr_engine_default = str(saved_settings.get("gfg_asr_engine", "auto"))
        self.gfg_asr_language_default = str(saved_settings.get("gfg_asr_language", "auto"))
        self.gfg_loopback_speaker_id = saved_settings.get("gfg_loopback_speaker_id")
        self._gfg_request_counter = 0
        self._gfg_pending = {}
        self._tools_selected_workflow = None
        self.speech_worker: Optional[SpeechCaptureWorker] = None
        self.chat_speech_worker: Optional[SpeechCaptureWorker] = None
        self.wake_worker: Optional[WakeWordWorker] = None
        self._microphone_handoff_generation = 0
        self._pending_microphone_target = None
        self.active_inference: Optional[InferenceWorker] = None
        self._inference_workers = set()
        self._request_generation = 0
        self._active_stream_label = None
        self._active_generation_cancel = None
        self._active_task_cancel_event = None
        self._background_workers = {}
        self._model_switch_pending = False
        self._model_discovery_pending = False
        self._model_discovery_result_handled = False

        self._build_ui()
        self.gfg_worker = GFGTaskWorker(self, coordinator=self._emergency_stop_coordinator)
        self.gfg_worker.completed.connect(self._on_gfg_worker_completed)
        self.gfg_worker.failed.connect(self._on_gfg_worker_failed)
        self.gfg_worker.start()
        self._browser_request_counter = 0
        self._browser_requests = {}
        self._browser_proposal = None
        self.browser_worker = BrowserTaskWorker(self, coordinator=self._emergency_stop_coordinator)
        self.browser_worker.completed.connect(self._on_browser_completed)
        self.browser_worker.failed.connect(self._on_browser_failed)
        self.browser_worker.start()
        self._submit_browser("status")
        self._document_request_counter = 0
        self._document_requests = {}
        self._document_proposal = None
        self.document_worker = DocumentTaskWorker(self, coordinator=self._emergency_stop_coordinator)
        self.document_worker.completed.connect(self._on_document_completed)
        self.document_worker.failed.connect(self._on_document_failed)
        self.document_worker.start()
        self._apply_theme_to_window()
        self.mic_analyzer.levelsChanged.connect(self.orb.set_audio_levels)
        self.tts.amplitudeChanged.connect(self.orb.set_tts_amplitude)
        self._refresh_models()
        self._refresh_apps()
        self._render_recent_chats()
        self._load_active_chat()
        self._render_reminders()

        # Hardware polling runs in its own worker; only immutable snapshots cross to Qt UI slots.
        self.vitals_worker = SystemVitalsWorker(self.vitals_monitor, interval_seconds=2.0, parent=self)
        self.vitals_worker.sampled.connect(self._update_vitals)
        self.vitals_worker.failed.connect(self._on_vitals_failed)
        self.vitals_worker.start()

        # Reminders are delivered by the foreground VICE process, not merely
        # saved in the Reminders workspace.
        self.reminder_notifications_enabled = bool(
            load_config().get("windows_notifications_enabled", False)
        )
        self.reminder_timer = QTimer(self)
        self.reminder_timer.timeout.connect(self._poll_due_reminders)
        self.reminder_timer.start(10000)
        self._poll_due_reminders()

    def _save_settings(self):
        payload = {
            **self.theme_cfg,
            "profile": self.profile_cfg,
            "personalization": self.personalization_cfg,
            "gfg_notes": self.gfg_notes_by_schedule,
        }
        LocalStore.save(SETTINGS_FILE, payload)

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # =====================================================================
        # 1. LEFT COLLAPSABLE SIDEBAR
        # =====================================================================
        self.left_sidebar = QFrame()
        self.left_sidebar.setObjectName("Sidebar")
        self.left_sidebar.setMinimumWidth(70)
        self.left_sidebar.setMaximumWidth(258)
        self.left_sidebar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        left_lay = QVBoxLayout(self.left_sidebar)
        left_lay.setContentsMargins(8, 8, 8, 8)
        left_lay.setSpacing(3)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(2, 0, 2, 8)
        self.hamburger_btn = QPushButton("☰")
        self.hamburger_btn.setObjectName("IconGhostBtn")
        self.hamburger_btn.setFixedSize(36, 36)
        self.hamburger_btn.clicked.connect(self._toggle_sidebar)
        self.brand_lbl = QLabel("VICE")
        self.brand_lbl.setStyleSheet("font-size: 18px; font-weight: 700; letter-spacing: 3px;")
        top_row.addWidget(self.hamburger_btn)
        top_row.addWidget(self.brand_lbl)
        top_row.addStretch()
        left_lay.addLayout(top_row)

        # Keep every navigation destination reachable at smaller window heights.
        nav_scroll = QScrollArea()
        nav_scroll.setObjectName("NavigationScroll")
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.Shape.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        nav_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        nav_container = QWidget()
        nav_lay = QVBoxLayout(nav_container)
        nav_lay.setContentsMargins(0, 0, 0, 0)
        nav_lay.setSpacing(7)
        nav_lay.setAlignment(Qt.AlignmentFlag.AlignTop)
        nav_scroll.setWidget(nav_container)
        left_lay.addWidget(nav_scroll, 1)

        self.nav_buttons: Dict[str, QPushButton] = {}
        nav_specs = [
            ("voice", "Voice"),
            ("chats", "Chats"),
            ("applications", "Applications"),
            ("connectors", "Connectors"),
            ("skills", "Skills"),
            ("gfg", "GFG Classes"),
            ("reminders", "Reminders"),
            ("tools", "Tools"),
        ]
        for key, label in nav_specs:
            if key == "chats":
                row = QHBoxLayout()
                row.setSpacing(2)
                btn = QPushButton(label)
                btn.setObjectName("NavBtn")
                btn.setFixedHeight(42)
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                btn.clicked.connect(lambda _=False, k=key: self._navigate(k))
                self.nav_buttons[key] = btn
                self.chats_caret_btn = QPushButton("▾")
                self.chats_caret_btn.setObjectName("IconGhostBtn")
                self.chats_caret_btn.setFixedSize(30, 42)
                self.chats_caret_btn.clicked.connect(self._toggle_chats_submenu)
                row.addWidget(btn, 1)
                row.addWidget(self.chats_caret_btn)
                nav_lay.addLayout(row)

                self.chats_submenu = QWidget()
                sub_lay = QVBoxLayout(self.chats_submenu)
                sub_lay.setContentsMargins(10, 3, 4, 6)
                sub_lay.setSpacing(10)

                # New Chat sits immediately below the Chats navigation item.
                self.new_chat_btn = QPushButton("+ New Chat")
                self.new_chat_btn.setObjectName("SoftAccentBtn")
                self.new_chat_btn.setFixedHeight(48)
                self.new_chat_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                self.new_chat_btn.clicked.connect(self._create_new_chat)
                sub_lay.addWidget(self.new_chat_btn)

                sub_hdr = QLabel("Recent")
                sub_hdr.setStyleSheet("color: #64748B; font-size: 11px; padding-top: 2px;")
                sub_lay.addWidget(sub_hdr)

                self.recent_list = QListWidget()
                self.recent_list.setObjectName("RecentChatsList")
                self.recent_list.setSpacing(10)
                self.recent_list.setMaximumHeight(260)
                self.recent_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                self.recent_list.customContextMenuRequested.connect(self._show_chat_context_menu)
                self.recent_list.itemClicked.connect(self._on_recent_clicked)
                sub_lay.addWidget(self.recent_list)
                nav_lay.addWidget(self.chats_submenu)
            else:
                btn = QPushButton(label)
                btn.setObjectName("NavBtn")
                btn.setFixedHeight(42)
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                btn.clicked.connect(lambda _=False, k=key: self._navigate(k))
                self.nav_buttons[key] = btn
                nav_lay.addWidget(btn)

        left_lay.addStretch()

        profile_name = self.profile_cfg.get("name") or "VICE Profile"
        profile_role = self.profile_cfg.get("role") or "Local user"
        self.profile_btn = QPushButton(f"{profile_name} · {profile_role} ▾")
        self.profile_btn.clicked.connect(self._open_profile_menu)
        left_lay.addWidget(self.profile_btn)

        # =====================================================================
        # 2. CENTRAL WORKSPACE
        # =====================================================================
        self.stack = QStackedWidget()
        self.page_indices: Dict[str, int] = {}
        self.stack.setMinimumWidth(0)
        self.stack.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding)
        self._build_voice_page()
        self._build_chats_page()
        self._build_applications_page()
        self._build_connectors_page()
        self._build_skills_page()
        self._build_gfg_page()
        self._build_reminders_page()
        self._build_profile_page()
        self._build_personalization_page()
        self._build_settings_page()
        self._build_tools_page()

        # =====================================================================
        # 3. RIGHT PERMANENT SIDEBAR
        # =====================================================================
        self.right_sidebar = QFrame()
        self.right_sidebar.setObjectName("RightSidebar")
        self.right_sidebar.setMinimumWidth(230)
        self.right_sidebar.setMaximumWidth(340)
        self.right_sidebar.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        right_lay = QVBoxLayout(self.right_sidebar)
        right_lay.setContentsMargins(12, 12, 12, 12)
        right_lay.setSpacing(8)

        # 5.1 Model Selector
        ms_hdr = QHBoxLayout()
        ms_title = QLabel("Model Selector")
        ms_title.setStyleSheet("color: #94A3B8; font-weight: 600; font-size: 12.5px;")
        self.model_refresh_btn = QPushButton("↻")
        self.model_refresh_btn.setObjectName("IconGhostBtn")
        self.model_refresh_btn.setFixedSize(28, 28)
        self.model_refresh_btn.clicked.connect(self._refresh_models)
        ms_hdr.addWidget(ms_title)
        ms_hdr.addStretch()
        ms_hdr.addWidget(self.model_refresh_btn)
        right_lay.addLayout(ms_hdr)

        model_card = QFrame()
        model_card.setObjectName("Card")
        mc_lay = QVBoxLayout(model_card)
        mc_lay.setContentsMargins(12, 12, 12, 12)
        mc_lay.setSpacing(8)
        self.model_combo = QComboBox()
        self.model_combo.currentTextChanged.connect(self._on_model_changed)
        self.model_status_lbl = QLabel("Probing local Ollama…")
        self.model_status_lbl.setStyleSheet("color: #94A3B8; font-size: 11.5px;")
        mc_lay.addWidget(self.model_combo)
        mc_lay.addWidget(self.model_status_lbl)
        right_lay.addWidget(model_card)

        # 5.2 System Vitals (2x2 Grid + Network below)
        sv_hdr = QHBoxLayout()
        sv_title = QLabel("System Vitals")
        sv_title.setStyleSheet("color: #94A3B8; font-weight: 600; font-size: 12.5px;")
        self.cores_lbl = QLabel("-- cores")
        self.cores_lbl.setStyleSheet("color: #64748B; font-size: 11px;")
        sv_hdr.addWidget(sv_title)
        sv_hdr.addStretch()
        sv_hdr.addWidget(self.cores_lbl)
        right_lay.addLayout(sv_hdr)

        vitals_grid = QGridLayout()
        vitals_grid.setSpacing(8)
        self.ram_val, self.ram_sub, self.ram_bar, ram_card = self._make_vital_card("RAM")
        self.cpu_val, self.cpu_sub, self.cpu_bar, cpu_card = self._make_vital_card("CPU")
        self.gpu_val, self.gpu_sub, self.gpu_bar, gpu_card = self._make_vital_card("GPU")
        self.vram_val, self.vram_sub, self.vram_bar, vram_card = self._make_vital_card("VRAM")
        vitals_grid.addWidget(ram_card, 0, 0)
        vitals_grid.addWidget(cpu_card, 0, 1)
        vitals_grid.addWidget(gpu_card, 1, 0)
        vitals_grid.addWidget(vram_card, 1, 1)
        right_lay.addLayout(vitals_grid)

        net_card = QFrame()
        net_card.setObjectName("Card")
        net_lay = QVBoxLayout(net_card)
        net_lay.setContentsMargins(12, 10, 12, 10)
        net_lay.setSpacing(6)
        net_top = QHBoxLayout()
        net_title = QLabel("Network")
        net_title.setStyleSheet("color: #94A3B8; font-size: 12px; font-weight: 500;")
        net_io = QLabel("Live I/O")
        net_io.setStyleSheet("color: #64748B; font-size: 11px;")
        net_top.addWidget(net_title)
        net_top.addStretch()
        net_top.addWidget(net_io)
        net_lay.addLayout(net_top)

        net_cols = QHBoxLayout()
        self.net_dl_lbl = QLabel("↓ 0 B/s")
        self.net_dl_lbl.setStyleSheet("font-family: Consolas; font-size: 12px; font-weight: 600;")
        self.net_ul_lbl = QLabel("↑ 0 B/s")
        self.net_ul_lbl.setStyleSheet("font-family: Consolas; font-size: 12px; font-weight: 600;")
        net_cols.addWidget(self.net_dl_lbl, 1)
        net_cols.addWidget(self.net_ul_lbl, 1)
        net_lay.addLayout(net_cols)
        right_lay.addWidget(net_card)

        # 5.3 Wake Word Control
        self.wake_btn = QPushButton("Enable Wake Word · VICE   OFF")
        self.wake_btn.setObjectName("WakeOff")
        self.wake_btn.clicked.connect(self._toggle_wake_word)
        right_lay.addWidget(self.wake_btn)

        # 5.4 Emergency Stop
        self.stop_btn = QPushButton("Emergency Stop")
        self.stop_btn.setObjectName("StopBtn")
        self.stop_btn.clicked.connect(self._emergency_stop)
        right_lay.addWidget(self.stop_btn)

        # 5.5 Resume Actions
        self.resume_btn = QPushButton("Resume Actions")
        self.resume_btn.setObjectName("ResumeBtn")
        self.resume_btn.setProperty("ready", False)
        self.resume_btn.clicked.connect(self._resume_actions)
        self.resume_btn.setEnabled(False)
        right_lay.addWidget(self.resume_btn)
        right_lay.addStretch()

        right_scroll = QScrollArea()
        right_scroll.setObjectName("RightSidebarScroll")
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        right_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        right_scroll.setMinimumWidth(230)
        right_scroll.setMaximumWidth(340)
        right_scroll.setWidget(self.right_sidebar)

        main_layout.addWidget(self.left_sidebar)
        main_layout.addWidget(self.stack, 1)
        main_layout.addWidget(right_scroll)
        self.setMinimumSize(760, 560)
        self._navigate("voice")
        self.chats_submenu.setVisible(False)
        self.chats_caret_btn.setText("▸")

    def _make_vital_card(self, title: str):
        card = QFrame()
        card.setObjectName("Card")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(11, 10, 11, 10)
        lay.setSpacing(6)
        top = QHBoxLayout()
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("color: #94A3B8; font-size: 12px; font-weight: 500;")
        v_lbl = QLabel("--")
        v_lbl.setStyleSheet("font-family: Consolas; font-weight: 600; font-size: 13px;")
        top.addWidget(t_lbl)
        top.addStretch()
        top.addWidget(v_lbl)
        bar = QProgressBar()
        bar.setTextVisible(False)
        sub_lbl = QLabel("Reading…")
        sub_lbl.setStyleSheet("color: #64748B; font-family: Consolas; font-size: 10.5px;")
        lay.addLayout(top)
        lay.addWidget(bar)
        lay.addWidget(sub_lbl)
        return v_lbl, sub_lbl, bar, card

    def _add_bubble(self, layout: QVBoxLayout, role: str, text: str, meta: str = ""):
        row = QHBoxLayout()
        bubble = QFrame()
        bubble.setObjectName("UserBubble" if role == "user" else "AssistantBubble")
        b_lay = QVBoxLayout(bubble)
        b_lay.setContentsMargins(14, 11, 14, 10)
        b_lay.setSpacing(6)

        msg_lbl = QLabel(text)
        msg_lbl.setTextFormat(Qt.TextFormat.PlainText)
        msg_lbl.setWordWrap(True)
        msg_lbl.setMaximumWidth(580)
        msg_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        msg_lbl.setStyleSheet("background: transparent; font-size: 14px;")
        b_lay.addWidget(msg_lbl)

        if meta and role == "user":
            m_lbl = QLabel(meta)
            m_lbl.setWordWrap(True)
            m_lbl.setStyleSheet("background: transparent; color: #64748B; font-size: 11px;")
            b_lay.addWidget(m_lbl)

        bubble.setMaximumWidth(620)
        if role == "user":
            row.addStretch()
            row.addWidget(bubble)
        else:
            row.addWidget(bubble)
            row.addStretch()

        insert_idx = max(0, layout.count() - 1)
        layout.insertLayout(insert_idx, row)
        return msg_lbl

    def _on_stream_chunk(self, generation: int, chunk: str):
        if generation != self._request_generation:
            return
        if self._active_stream_label is None:
            return
        self._active_stream_label.setText(self._active_stream_label.text() + str(chunk))
        if hasattr(self, "chat_scroll") and self.chat_scroll.isVisible():
            QTimer.singleShot(0, self, lambda: self.chat_scroll.verticalScrollBar().setValue(
                self.chat_scroll.verticalScrollBar().maximum()
            ))
        if hasattr(self, "voice_scroll") and self.voice_scroll.isVisible():
            QTimer.singleShot(0, self, lambda: self.voice_scroll.verticalScrollBar().setValue(
                self.voice_scroll.verticalScrollBar().maximum()
            ))

    def _stop_generation(self):
        event = self._active_generation_cancel
        if event is None or event.is_set():
            return
        event.set()
        try:
            self.ollama.cancel_generation()
        except Exception:
            pass
        self.chat_stop_btn.setEnabled(False)
        self.voice_stop_btn.setEnabled(False)
        self.statusBar().showMessage("Stopping response…", 3000)

    def _set_generation_controls(self, active: bool):
        self.chat_stop_btn.setVisible(bool(active))
        self.voice_stop_btn.setVisible(bool(active))
        self.chat_stop_btn.setEnabled(bool(active))
        self.voice_stop_btn.setEnabled(bool(active))
        controls_enabled = not bool(active) and not self._model_switch_pending and not self._model_discovery_pending
        self.model_combo.setEnabled(controls_enabled)
        self.model_refresh_btn.setEnabled(controls_enabled)
        self.think_btn.setEnabled(controls_enabled)

    def _clear_layout(self, layout: QVBoxLayout):
        while layout.count() > 1:
            item = layout.takeAt(0)
            if item.layout():
                sub = item.layout()
                while sub.count():
                    child = sub.takeAt(0)
                    if child.widget():
                        child.widget().deleteLater()
            elif item.widget():
                item.widget().deleteLater()

    # =========================================================================
    # VOICE / COMMANDS WORKSPACE
    # =========================================================================
    def _build_voice_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(28, 14, 28, 22)
        lay.setSpacing(10)

        # Top Segmented Mode Bar (Standard, Gaming, Work, Study, Coding, Relax)
        mode_bar_wrap = QHBoxLayout()
        mode_bar_wrap.addStretch()
        mode_bar = QFrame()
        mode_bar.setObjectName("Card")
        mode_bar.setFixedHeight(46)
        mode_bar.setMinimumWidth(0)
        mode_bar.setMaximumWidth(540)
        mode_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        mb_lay = QHBoxLayout(mode_bar)
        mb_lay.setContentsMargins(4, 4, 4, 4)
        mb_lay.setSpacing(4)
        self.mode_buttons: Dict[str, QPushButton] = {}
        for m_id, m_label in [
            ("standard", "Standard"),
            ("gaming", "Gaming"),
            ("work", "Work"),
            ("study", "Study"),
            ("coding", "Coding"),
            ("relax", "Relax"),
        ]:
            m_btn = QPushButton(m_label)
            m_btn.setObjectName("ModeTabBtn")
            m_btn.setFixedHeight(36)
            m_btn.setMinimumWidth(0)
            m_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            m_btn.setProperty("active", m_id == "standard")
            m_btn.clicked.connect(lambda _=False, mid=m_id: self._activate_desktop_mode(mid))
            self.mode_buttons[m_id] = m_btn
            mb_lay.addWidget(m_btn, 1)
        mode_bar_wrap.addWidget(mode_bar)
        mode_bar_wrap.addStretch()
        lay.addLayout(mode_bar_wrap)

        self.voice_top_spacer = QWidget()
        lay.addWidget(self.voice_top_spacer, 1)

        self.orb = NeuralOrbWidget()
        self.orb.set_compact(False)
        self.orb.clicked.connect(self._toggle_voice_mic)
        lay.addWidget(self.orb, 0, Qt.AlignmentFlag.AlignCenter)

        ctrl_row = QHBoxLayout()
        ctrl_row.setSpacing(10)
        ctrl_row.addStretch()
        self.voice_status_lbl = QLabel("Ready · Click orb or speak a command")
        self.voice_status_lbl.setStyleSheet("color: #94A3B8; font-size: 13px;")
        self.voice_status_lbl.setWordWrap(True)
        self.voice_status_lbl.setMinimumWidth(0)
        self.voice_status_lbl.setMaximumWidth(420)
        self.voice_status_lbl.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        ctrl_row.addWidget(self.voice_status_lbl, 0)

        self.mute_btn = QPushButton("Mute")
        self.mute_btn.setVisible(False)
        self.mute_btn.clicked.connect(self.tts.stop)
        ctrl_row.addWidget(self.mute_btn)

        self.voice_stop_btn = QPushButton("Stop generating")
        self.voice_stop_btn.setVisible(False)
        self.voice_stop_btn.clicked.connect(self._stop_generation)
        ctrl_row.addWidget(self.voice_stop_btn)

        self.return_idle_btn = QPushButton("Return to Idle")
        self.return_idle_btn.setVisible(False)
        self.return_idle_btn.clicked.connect(self._reset_voice_to_idle)
        ctrl_row.addWidget(self.return_idle_btn)
        ctrl_row.addStretch()
        lay.addLayout(ctrl_row)

        # Active Mode Deck Card (Gaming library / Work 50-50 split / Study Focus / Coding / Relax)
        self.mode_deck = QFrame()
        self.mode_deck.setObjectName("Card")
        self.mode_deck.setMaximumWidth(780)
        self.mode_deck.setVisible(False)
        md_lay = QVBoxLayout(self.mode_deck)
        md_lay.setContentsMargins(16, 12, 16, 12)
        md_lay.setSpacing(8)

        md_top = QHBoxLayout()
        self.mode_deck_title = QLabel("Mode Active")
        self.mode_deck_title.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.mode_deck_sub = QLabel("")
        self.mode_deck_sub.setStyleSheet("color: #94A3B8; font-size: 12px;")
        exit_mode_btn = QPushButton("Exit Mode")
        exit_mode_btn.clicked.connect(lambda: self._activate_desktop_mode("standard"))
        md_top.addWidget(self.mode_deck_title)
        md_top.addWidget(self.mode_deck_sub, 1)
        md_top.addWidget(exit_mode_btn)
        md_lay.addLayout(md_top)

        # Gaming sub-panel
        self.gaming_panel = QWidget()
        gp_lay = QVBoxLayout(self.gaming_panel)
        gp_lay.setContentsMargins(0, 0, 0, 0)
        gp_lay.setSpacing(6)
        self.games_list = QListWidget()
        self.games_list.setMaximumHeight(130)
        self.games_list.itemDoubleClicked.connect(
            lambda item: self._launch_game_by_id(item.data(Qt.ItemDataRole.UserRole))
        )
        gp_btns = QHBoxLayout()
        add_game_btn = QPushButton("+ Add Game")
        add_game_btn.clicked.connect(self._add_custom_game_dialog)
        open_game_btn = QPushButton("Open Selected Game")
        open_game_btn.setObjectName("PrimaryBtn")
        open_game_btn.clicked.connect(self._launch_selected_game)
        gp_btns.addWidget(add_game_btn)
        gp_btns.addStretch()
        gp_btns.addWidget(open_game_btn)
        gp_lay.addWidget(self.games_list)
        gp_lay.addLayout(gp_btns)
        md_lay.addWidget(self.gaming_panel)

        # Work Split sub-panel
        self.work_panel = QWidget()
        wp_lay = QHBoxLayout(self.work_panel)
        wp_lay.setContentsMargins(0, 0, 0, 0)
        wp_lay.setSpacing(8)
        wp_lbl = QLabel("Left 50%: ChatGPT   ·   Right 50%: VS Code")
        wp_lbl.setStyleSheet("color: #94A3B8; font-size: 12.5px;")
        retile_btn = QPushButton("Re-tile 50/50 Split Screen")
        retile_btn.setObjectName("SoftAccentBtn")
        retile_btn.clicked.connect(self.broker.activate_work_split_screen)
        wp_lay.addWidget(wp_lbl, 1)
        wp_lay.addWidget(retile_btn)
        md_lay.addWidget(self.work_panel)

        # Study Focus Timer sub-panel
        self.study_panel = QWidget()
        sp_lay = QHBoxLayout(self.study_panel)
        sp_lay.setContentsMargins(0, 0, 0, 0)
        sp_lay.setSpacing(10)
        self.study_seconds = 25 * 60
        self.study_running = False
        self.study_timer_lbl = QLabel("25:00")
        self.study_timer_lbl.setStyleSheet("font-family: Consolas; font-size: 18px; font-weight: 700;")
        self.study_toggle_btn = QPushButton("Pause Timer")
        self.study_toggle_btn.clicked.connect(self._toggle_study_timer)
        study_gfg_btn = QPushButton("Open GFG Classes")
        study_gfg_btn.clicked.connect(lambda: self._navigate("gfg"))
        sp_lay.addWidget(self.study_timer_lbl)
        sp_lay.addStretch()
        sp_lay.addWidget(self.study_toggle_btn)
        sp_lay.addWidget(study_gfg_btn)
        md_lay.addWidget(self.study_panel)

        self.study_qtimer = QTimer(self)
        self.study_qtimer.timeout.connect(self._tick_study_timer)

        # Relax media sub-panel
        self.relax_panel = QWidget()
        rp_lay = QHBoxLayout(self.relax_panel)
        rp_lay.setContentsMargins(0, 0, 0, 0)
        rp_lay.setSpacing(8)
        for act_id, lbl in [("play_pause", "Play / Pause"), ("volume_down", "Vol -"), ("volume_up", "Vol +"), ("mute", "Mute")]:
            b = QPushButton(lbl)
            b.clicked.connect(lambda _=False, a=act_id: self._run_media_control(a))
            rp_lay.addWidget(b)
        rp_lay.addStretch()
        md_lay.addWidget(self.relax_panel)

        deck_wrap = QHBoxLayout()
        deck_wrap.addStretch()
        deck_wrap.addWidget(self.mode_deck, 1)
        deck_wrap.addStretch()
        lay.addLayout(deck_wrap)

        self.voice_scroll = QScrollArea()
        self.voice_scroll.setWidgetResizable(True)
        self.voice_scroll.setVisible(False)
        self.voice_stream_host = QWidget()
        self.voice_stream_lay = QVBoxLayout(self.voice_stream_host)
        self.voice_stream_lay.setContentsMargins(24, 8, 24, 8)
        self.voice_stream_lay.setSpacing(12)
        self.voice_stream_lay.addStretch()
        self.voice_scroll.setWidget(self.voice_stream_host)
        lay.addWidget(self.voice_scroll, 1)

        self.voice_bottom_spacer = QWidget()
        lay.addWidget(self.voice_bottom_spacer, 1)

        # Floating Rounded Composer (Think + Input + Mic + Send, NO plus button)
        comp = QFrame()
        comp.setObjectName("Composer")
        comp.setMaximumWidth(780)
        comp.setFixedHeight(60)
        comp.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        c_lay = QHBoxLayout(comp)
        c_lay.setContentsMargins(12, 6, 12, 6)
        c_lay.setSpacing(8)

        self.think_btn = QPushButton("Think")
        self.think_btn.setObjectName("ThinkBtn")
        self.think_btn.setCheckable(True)
        self.think_btn.clicked.connect(self._toggle_think)

        self.voice_input = QLineEdit()
        self.voice_input.setObjectName("ComposerInput")
        self.voice_input.setPlaceholderText("Ask VICE anything…")
        self.voice_input.returnPressed.connect(self._send_voice_command)

        self.voice_mic_btn = QPushButton()
        self.voice_mic_btn.setObjectName("IconGhostBtn")
        self.voice_mic_btn.setFixedSize(36, 36)
        self.voice_mic_btn.setToolTip("Speak command")
        self.voice_mic_btn.clicked.connect(self._toggle_voice_mic)

        self.voice_send_btn = QPushButton("↑")
        self.voice_send_btn.setObjectName("PrimaryBtn")
        self.voice_send_btn.setFixedSize(36, 36)
        self.voice_send_btn.clicked.connect(self._send_voice_command)

        c_lay.addWidget(self.think_btn)
        c_lay.addWidget(self.voice_input, 1)
        c_lay.addWidget(self.voice_mic_btn)
        c_lay.addWidget(self.voice_send_btn)

        comp_wrap = QHBoxLayout()
        comp_wrap.addStretch()
        comp_wrap.addWidget(comp, 1)
        comp_wrap.addStretch()
        lay.addLayout(comp_wrap)
        self._register_page("voice", page)

    # =========================================================================
    # DEDICATED CHATS WORKSPACE (NO Orb, NO Plus, NO Think)
    # =========================================================================
    def _build_chats_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 22)
        lay.setSpacing(0)

        hdr = QFrame()
        hdr.setObjectName("HeaderBar")
        hdr.setFixedHeight(58)
        h_lay = QHBoxLayout(hdr)
        h_lay.setContentsMargins(24, 0, 24, 0)
        self.chat_title_lbl = QLabel("Conversation")
        self.chat_title_lbl.setStyleSheet("font-size: 16px; font-weight: 600;")
        self.chat_meta_lbl = QLabel("")
        self.chat_meta_lbl.setStyleSheet("color: #94A3B8; font-family: Consolas; font-size: 12px;")
        h_lay.addWidget(self.chat_title_lbl)
        h_lay.addStretch()
        h_lay.addWidget(self.chat_meta_lbl)
        lay.addWidget(hdr)

        self.chat_scroll = QScrollArea()
        self.chat_scroll.setWidgetResizable(True)
        self.chat_stream_host = QWidget()
        self.chat_stream_lay = QVBoxLayout(self.chat_stream_host)
        self.chat_stream_lay.setContentsMargins(36, 20, 36, 20)
        self.chat_stream_lay.setSpacing(14)
        self.chat_stream_lay.addStretch()
        self.chat_scroll.setWidget(self.chat_stream_host)
        lay.addWidget(self.chat_scroll, 1)

        comp = QFrame()
        comp.setObjectName("Composer")
        comp.setMaximumWidth(780)
        comp.setFixedHeight(60)
        comp.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        c_lay = QHBoxLayout(comp)
        c_lay.setContentsMargins(16, 6, 12, 6)
        c_lay.setSpacing(8)
        self.chat_input = QLineEdit()
        self.chat_input.setObjectName("ComposerInput")
        self.chat_input.setPlaceholderText("Message VICE…")
        self.chat_input.returnPressed.connect(self._send_chat_message)
        self.chat_mic_btn = QPushButton()
        self.chat_mic_btn.setObjectName("IconGhostBtn")
        self.chat_mic_btn.setFixedSize(36, 36)
        self.chat_mic_btn.setToolTip("Dictate a message")
        self.chat_mic_btn.clicked.connect(self._toggle_chat_mic)
        self.chat_stop_btn = QPushButton("Stop")
        self.chat_stop_btn.setVisible(False)
        self.chat_stop_btn.clicked.connect(self._stop_generation)
        self.chat_send_btn = QPushButton("↑")
        self.chat_send_btn.setObjectName("PrimaryBtn")
        self.chat_send_btn.setFixedSize(36, 36)
        self.chat_send_btn.clicked.connect(self._send_chat_message)
        c_lay.addWidget(self.chat_input, 1)
        c_lay.addWidget(self.chat_mic_btn)
        c_lay.addWidget(self.chat_stop_btn)
        c_lay.addWidget(self.chat_send_btn)

        comp_wrap = QHBoxLayout()
        comp_wrap.setContentsMargins(24, 8, 24, 0)
        comp_wrap.addStretch()
        comp_wrap.addWidget(comp, 1)
        comp_wrap.addStretch()
        lay.addLayout(comp_wrap)
        self._register_page("chats", page)

    # =========================================================================
    # APPLICATIONS, CONNECTORS, SKILLS, GFG CLASSES, REMINDERS
    # =========================================================================
    def _build_applications_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(14)
        top = QHBoxLayout()
        h = QLabel("Applications")
        h.setStyleSheet("font-size: 22px; font-weight: 600;")
        self.apps_rescan_btn = QPushButton("Rescan Host")
        self.apps_rescan_btn.clicked.connect(self._refresh_apps)
        top.addWidget(h)
        top.addStretch()
        top.addWidget(self.apps_rescan_btn)
        lay.addLayout(top)
        self.apps_status_lbl = QLabel("Application inventory has not been scanned yet.")
        self.apps_status_lbl.setWordWrap(True)
        lay.addWidget(self.apps_status_lbl)

        self.apps_list = QListWidget()
        self.apps_list.itemDoubleClicked.connect(lambda _item: self._launch_selected_app())
        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(12, 12, 12, 12)
        c_lay.addWidget(self.apps_list)
        lay.addWidget(card, 1)

        launch_btn = QPushButton("Launch Selected Application")
        launch_btn.setObjectName("PrimaryBtn")
        launch_btn.clicked.connect(self._launch_selected_app)
        lay.addWidget(launch_btn, 0, Qt.AlignmentFlag.AlignRight)
        self._register_page("applications", page)

    def _build_connectors_page(self):
        self._build_future_grid_page(
            "connectors",
            "Connectors",
            "External service integrations reserved for future expansion.",
            [
                ("Google Workspace", "Calendar, Gmail & Drive bridge · For future use"),
                ("GitHub", "Repository issues & PR notifications · For future use"),
                ("Windows Shell Bridge", "Local desktop COM automation · For future use"),
                ("Notion", "Personal notes & knowledge sync · For future use"),
            ],
        )

    def _build_skills_page(self):
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(14)

        heading = QLabel("Skills")
        heading.setStyleSheet("font-size: 22px; font-weight: 600;")
        subtitle = QLabel("Real VICE capabilities, connected to the existing isolated browser, policy broker, document reader and local model.")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #94A3B8;")
        lay.addWidget(heading)
        lay.addWidget(subtitle)

        tabs = QTabWidget()
        tabs.addTab(self._build_browser_workspace(), "Browser Automation")
        tabs.addTab(self._build_document_workspace(), "Document Generator")
        lay.addWidget(tabs, 1)

        note = QLabel("Codebase Diagnostics and Clipboard Intelligence are not yet connected to backend services; they are intentionally not presented as working skills.")
        note.setWordWrap(True)
        note.setStyleSheet("color: #94A3B8; font-size: 11px;")
        lay.addWidget(note)
        page.setWidget(content)
        self._register_page("skills", page)

    def _build_browser_workspace(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(10)

        status_card = QFrame()
        status_card.setObjectName("Card")
        status_lay = QVBoxLayout(status_card)
        status_lay.addWidget(QLabel("VICE isolated browser"))
        self.browser_status_lbl = QLabel("Closed · No VICE-managed browser session")
        self.browser_status_lbl.setWordWrap(True)
        status_lay.addWidget(self.browser_status_lbl)
        url_row = QHBoxLayout()
        self.browser_url_input = QLineEdit("https://www.google.com/")
        self.browser_url_input.setPlaceholderText("https://example.com")
        self.browser_open_btn = QPushButton("Open / Navigate")
        self.browser_open_btn.setObjectName("PrimaryBtn")
        self.browser_open_btn.clicked.connect(self._propose_browser_navigate)
        url_row.addWidget(self.browser_url_input, 1)
        url_row.addWidget(self.browser_open_btn)
        status_lay.addLayout(url_row)
        controls = QHBoxLayout()
        self.browser_inspect_btn = QPushButton("Inspect Page")
        self.browser_inspect_btn.clicked.connect(lambda: self._submit_browser("inspect"))
        self.browser_allow_btn = QPushButton("Approve Domain")
        self.browser_allow_btn.clicked.connect(self._propose_browser_allow_domain)
        self.browser_stop_btn = QPushButton("Stop Operation")
        self.browser_stop_btn.clicked.connect(self._cancel_browser_operation)
        self.browser_close_btn = QPushButton("Close Session")
        self.browser_close_btn.clicked.connect(self._propose_browser_close)
        for button in (self.browser_inspect_btn, self.browser_allow_btn, self.browser_stop_btn, self.browser_close_btn):
            controls.addWidget(button)
        status_lay.addLayout(controls)

        history_row = QHBoxLayout()
        self.browser_back_btn = QPushButton("Back")
        self.browser_forward_btn = QPushButton("Forward")
        self.browser_reload_btn = QPushButton("Reload")
        for button, operation in (
            (self.browser_back_btn, "back"),
            (self.browser_forward_btn, "forward"),
            (self.browser_reload_btn, "reload"),
        ):
            button.setEnabled(False)
            button.clicked.connect(lambda _checked=False, action=operation: self._propose_browser_history(action))
            history_row.addWidget(button)
        status_lay.addLayout(history_row)

        persistence_row = QHBoxLayout()
        self._browser_persistent = False
        self._browser_status = {}
        self.browser_persistence_chk = QCheckBox(
            "Remember website sign-ins in VICE's isolated browser profile (opt-in)"
        )
        self.browser_persistence_chk.setToolTip(
            "Off by default. When enabled, cookies and site data are stored locally in VICE's isolated profile. "
            "Changing this setting closes the current VICE browser session."
        )
        self.browser_persistence_chk.toggled.connect(self._propose_browser_persistence)
        self.browser_clear_profile_btn = QPushButton("Clear Stored Session Data")
        self.browser_clear_profile_btn.setEnabled(False)
        self.browser_clear_profile_btn.setToolTip(
            "Requires the browser closed and session persistence disabled. This permanently deletes stored cookies and site data."
        )
        self.browser_clear_profile_btn.clicked.connect(self._propose_browser_clear_profile)
        persistence_row.addWidget(self.browser_persistence_chk, 1)
        persistence_row.addWidget(self.browser_clear_profile_btn)
        status_lay.addLayout(persistence_row)
        self.browser_persistence_note = QLabel(
            "Stored session data is separate from your personal browser. Clear it explicitly when no longer needed."
        )
        self.browser_persistence_note.setWordWrap(True)
        status_lay.addWidget(self.browser_persistence_note)
        lay.addWidget(status_card)

        inventory_card = QFrame()
        inventory_card.setObjectName("Card")
        inventory_lay = QVBoxLayout(inventory_card)
        inventory_lay.addWidget(QLabel("Safe page element inventory"))
        self.browser_elements_list = QListWidget()
        self.browser_elements_list.setMinimumHeight(150)
        self.browser_elements_list.currentItemChanged.connect(self._on_browser_element_selected)
        inventory_lay.addWidget(self.browser_elements_list)
        action_row = QHBoxLayout()
        self.browser_click_btn = QPushButton("Propose Click")
        self.browser_click_btn.clicked.connect(self._propose_browser_click)
        self.browser_type_btn = QPushButton("Propose Type")
        self.browser_type_btn.clicked.connect(self._propose_browser_type)
        self.browser_search_btn = QPushButton("Propose Search")
        self.browser_search_btn.clicked.connect(self._propose_browser_search)
        for button in (self.browser_click_btn, self.browser_type_btn, self.browser_search_btn):
            button.setEnabled(False)
            action_row.addWidget(button)
        inventory_lay.addLayout(action_row)
        self.browser_page_preview = QTextEdit()
        self.browser_page_preview.setReadOnly(True)
        self.browser_page_preview.setMinimumHeight(130)
        self.browser_page_preview.setPlaceholderText("Page text and inspection results appear here. Page content is treated as untrusted data.")
        inventory_lay.addWidget(self.browser_page_preview)
        lay.addWidget(inventory_card, 1)

        approval_card = QFrame()
        approval_card.setObjectName("Card")
        approval_lay = QVBoxLayout(approval_card)
        approval_lay.addWidget(QLabel("Action approval"))
        self.browser_proposal_lbl = QLabel("No pending browser action.")
        self.browser_proposal_lbl.setWordWrap(True)
        approval_lay.addWidget(self.browser_proposal_lbl)
        approval_buttons = QHBoxLayout()
        self.browser_approve_btn = QPushButton("Approve Action")
        self.browser_approve_btn.setObjectName("PrimaryBtn")
        self.browser_approve_btn.setEnabled(False)
        self.browser_approve_btn.clicked.connect(self._approve_browser_action)
        self.browser_reject_btn = QPushButton("Reject Action")
        self.browser_reject_btn.setEnabled(False)
        self.browser_reject_btn.clicked.connect(self._reject_browser_action)
        approval_buttons.addWidget(self.browser_approve_btn)
        approval_buttons.addWidget(self.browser_reject_btn)
        approval_lay.addLayout(approval_buttons)
        lay.addWidget(approval_card)
        return page

    def _build_document_workspace(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(10)

        source_card = QFrame()
        source_card.setObjectName("Card")
        source_lay = QVBoxLayout(source_card)
        source_lay.addWidget(QLabel("User-selected source document"))
        path_row = QHBoxLayout()
        self.document_path_input = QLineEdit()
        self.document_path_input.setReadOnly(True)
        self.document_path_input.setPlaceholderText("Select a PDF, DOCX, XLSX, TXT, Markdown or other supported file")
        self.document_select_btn = QPushButton("Choose File")
        self.document_select_btn.clicked.connect(self._choose_document_file)
        path_row.addWidget(self.document_path_input, 1)
        path_row.addWidget(self.document_select_btn)
        source_lay.addLayout(path_row)
        self.document_extract_btn = QPushButton("Request Document Read")
        self.document_extract_btn.setObjectName("PrimaryBtn")
        self.document_extract_btn.setEnabled(False)
        self.document_extract_btn.clicked.connect(self._propose_document_read)
        source_lay.addWidget(self.document_extract_btn, 0, Qt.AlignmentFlag.AlignRight)
        self.document_status_lbl = QLabel("No document selected.")
        self.document_status_lbl.setWordWrap(True)
        source_lay.addWidget(self.document_status_lbl)
        proposal_row = QHBoxLayout()
        self.document_approve_btn = QPushButton("Approve Read")
        self.document_approve_btn.setObjectName("PrimaryBtn")
        self.document_approve_btn.setEnabled(False)
        self.document_approve_btn.clicked.connect(self._approve_document_read)
        self.document_reject_btn = QPushButton("Reject")
        self.document_reject_btn.setEnabled(False)
        self.document_reject_btn.clicked.connect(self._reject_document_read)
        proposal_row.addWidget(self.document_approve_btn)
        proposal_row.addWidget(self.document_reject_btn)
        source_lay.addLayout(proposal_row)
        lay.addWidget(source_card)

        extract_card = QFrame()
        extract_card.setObjectName("Card")
        extract_lay = QVBoxLayout(extract_card)
        extract_lay.addWidget(QLabel("Extracted source preview · citation anchors retained"))
        self.document_source_preview = QTextEdit()
        self.document_source_preview.setReadOnly(True)
        self.document_source_preview.setMinimumHeight(100)
        self.document_source_preview.setPlaceholderText("The selected document's extracted text will appear here after approval.")
        extract_lay.addWidget(self.document_source_preview)
        lay.addWidget(extract_card)

        analysis_card = QFrame()
        analysis_card.setObjectName("Card")
        analysis_lay = QVBoxLayout(analysis_card)
        analysis_lay.addWidget(QLabel("Ask VICE to summarize or analyze"))
        self.document_prompt_input = QLineEdit("Summarize this document, identify key points and explain important details.")
        self.document_prompt_input.setPlaceholderText("Ask a question about the selected document")
        analysis_lay.addWidget(self.document_prompt_input)
        self.document_analyze_btn = QPushButton("Analyze with Current VICE Model")
        self.document_analyze_btn.setObjectName("PrimaryBtn")
        self.document_analyze_btn.setEnabled(False)
        self.document_analyze_btn.clicked.connect(self._analyze_document)
        analysis_lay.addWidget(self.document_analyze_btn, 0, Qt.AlignmentFlag.AlignRight)
        self.document_output = QTextEdit()
        self.document_output.setReadOnly(True)
        self.document_output.setMinimumHeight(180)
        self.document_output.setPlaceholderText("Analysis results with source-grounded citations appear here.")
        analysis_lay.addWidget(self.document_output)
        export_row = QHBoxLayout()
        self.document_export_pdf_btn = QPushButton("Export PDF")
        self.document_export_pdf_btn.setEnabled(False)
        self.document_export_pdf_btn.clicked.connect(self._export_document_pdf)
        self.document_export_md_btn = QPushButton("Export Markdown")
        self.document_export_md_btn.setEnabled(False)
        self.document_export_md_btn.clicked.connect(self._export_document_markdown)
        self.document_open_export_btn = QPushButton("Open Export")
        self.document_open_export_btn.setEnabled(False)
        self.document_open_export_btn.clicked.connect(self._open_document_export)
        self.document_open_folder_btn = QPushButton("Open Export Folder")
        self.document_open_folder_btn.setEnabled(False)
        self.document_open_folder_btn.clicked.connect(self._open_document_export_folder)
        export_row.addWidget(self.document_export_pdf_btn)
        export_row.addWidget(self.document_export_md_btn)
        export_row.addWidget(self.document_open_export_btn)
        export_row.addWidget(self.document_open_folder_btn)
        export_row.addStretch()
        analysis_lay.addLayout(export_row)
        lay.addWidget(analysis_card, 1)
        return page

    def _submit_browser(self, operation, **kwargs):
        if operation.startswith("propose_") and self._browser_proposal:
            previous = self._browser_proposal
            self._browser_proposal = None
            self.browser_approve_btn.setEnabled(False)
            self.browser_reject_btn.setEnabled(False)
            self._submit_browser("reject", action_id=previous["action_id"])
        self._browser_request_counter += 1
        request_id = f"browser-{self._browser_request_counter}"
        self._browser_requests[request_id] = operation
        try:
            self.browser_worker.submit(request_id, operation, **kwargs)
        except Exception as exc:
            self._browser_requests.pop(request_id, None)
            self.browser_status_lbl.setText(f"Browser request failed: {exc}")

    def _propose_browser_navigate(self):
        url = self.browser_url_input.text().strip()
        if not url:
            self.browser_status_lbl.setText("Enter a valid HTTP or HTTPS URL.")
            return
        self._submit_browser("propose_navigate", url=url)

    def _propose_browser_history(self, operation):
        self._submit_browser("propose_history", operation=operation)

    def _propose_browser_persistence(self, enabled):
        requested = bool(enabled)
        current = bool(getattr(self, "_browser_persistent", False))
        self.browser_persistence_chk.blockSignals(True)
        self.browser_persistence_chk.setChecked(current)
        self.browser_persistence_chk.blockSignals(False)
        if requested != current:
            self._submit_browser("propose_persistence", enabled=requested)

    def _propose_browser_clear_profile(self):
        self._submit_browser("propose_clear_profile")

    def _sync_browser_controls(self, status):
        status = dict(status or {})
        self._browser_status = status
        self._browser_persistent = bool(status.get("persistent"))
        self.browser_persistence_chk.blockSignals(True)
        self.browser_persistence_chk.setChecked(self._browser_persistent)
        self.browser_persistence_chk.blockSignals(False)
        opened = bool(status.get("open"))
        for button in (self.browser_back_btn, self.browser_forward_btn, self.browser_reload_btn):
            button.setEnabled(opened)
        self.browser_clear_profile_btn.setEnabled(not opened and not self._browser_persistent)
        allowed = status.get("allowed_domains") or []
        location = status.get("url") or ("session open" if opened else "session closed")
        persistence = "persistent profile ON" if self._browser_persistent else "temporary session"
        domains = ", ".join(str(domain) for domain in allowed[:8])
        suffix = f" · Allowed domains: {domains}" if domains else ""
        self.browser_status_lbl.setText(f"Browser {location} · {persistence}{suffix}")

    def _propose_browser_allow_domain(self):
        domain, accepted = QInputDialog.getText(self, "Approve browser domain", "Hostname only (example.com):")
        if accepted and domain.strip():
            self._submit_browser("propose_allow_domain", domain=domain.strip())

    def _propose_browser_click(self):
        item = self.browser_elements_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if data:
            self._submit_browser("propose_click", element_id=data.get("id", ""))

    def _propose_browser_type(self):
        item = self.browser_elements_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not data:
            return
        value, accepted = QInputDialog.getText(self, "Type into safe field", f"Text for {data.get('label', data.get('id'))}:")
        if accepted and value:
            self._submit_browser("propose_type", element_id=data.get("id", ""), text=value)

    def _propose_browser_search(self):
        item = self.browser_elements_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not data:
            return
        value, accepted = QInputDialog.getText(self, "Submit safe search", "Search query:")
        if accepted and value:
            self._submit_browser("propose_search", element_id=data.get("id", ""), text=value)

    def _propose_browser_close(self):
        self._submit_browser("propose_close")

    def _cancel_browser_operation(self):
        try:
            cancelled = self.browser_worker.cancel_current()
            self.browser_status_lbl.setText(
                "Cancellation requested. The active browser operation will stop safely."
                if cancelled else "No browser operation is currently running."
            )
        except Exception as exc:
            self.browser_status_lbl.setText(f"Could not cancel browser operation: {exc}")

    def _on_browser_element_selected(self, current, _previous):
        data = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.browser_click_btn.setEnabled(bool(data and data.get("click_allowed")))
        self.browser_type_btn.setEnabled(bool(data and data.get("type_allowed")))
        self.browser_search_btn.setEnabled(bool(data and data.get("search_allowed")))

    def _on_browser_completed(self, request_id, result):
        operation = self._browser_requests.pop(request_id, "")
        if operation == "status":
            self._sync_browser_controls(result or {})
            return
        if operation.startswith("propose_"):
            self._browser_proposal = result
            details = " · ".join(str(x) for x in result.get("parameters", []))
            operation_name = str(result.get("operation") or "")
            explanation = ""
            if operation_name == "browser_session_persistence":
                explanation = "\nChanging this setting closes the current browser session and controls local cookie/site-data retention."
            elif operation_name == "browser_session_clear":
                explanation = "\nThis permanently deletes the stored VICE browser profile, including saved cookies and site data."
            self.browser_proposal_lbl.setText(
                f"Pending: {operation_name}\nTarget: {result.get('target')}\nDetails: {details}"
                f"{explanation}\nThis approval is one-use and expires automatically."
            )
            self.browser_approve_btn.setEnabled(True)
            self.browser_reject_btn.setEnabled(True)
            return
        if operation == "inspect":
            self.browser_elements_list.clear()
            for element in result.get("elements", []):
                permissions = []
                if element.get("click_allowed"):
                    permissions.append("click")
                if element.get("type_allowed"):
                    permissions.append("type")
                if element.get("search_allowed"):
                    permissions.append("search")
                label = element.get("label") or "(unlabelled element)"
                item = QListWidgetItem(f"{element.get('id')} · {label} · {', '.join(permissions) or 'read only'}")
                item.setData(Qt.ItemDataRole.UserRole, element)
                self.browser_elements_list.addItem(item)
            self.browser_page_preview.setPlainText(
                f"{result.get('title', '')}\n{result.get('url', '')}\n\n{result.get('text', '')}"
            )
            self.browser_status_lbl.setText(f"Inspected {result.get('url', '')} · {len(result.get('elements', []))} safe element(s)")
            return
        if operation == "approve":
            self._browser_proposal = None
            self.browser_proposal_lbl.setText("No pending browser action.")
            self.browser_approve_btn.setEnabled(False)
            self.browser_reject_btn.setEnabled(False)
            status = result.get("status", {})
            self._sync_browser_controls(status)
            action_result = result.get("result", {})
            summary = (
                action_result.get("message")
                or action_result.get("allowed_domain")
                or action_result.get("url")
                or str(action_result)
            )
            location = status.get("url") or ("session open" if status.get("open") else "session closed")
            self.browser_status_lbl.setText(
                f"Completed {result.get('operation')}: {summary} · Browser {location}"
            )
            if result.get("operation") == "browser_close":
                self.browser_elements_list.clear()
                self.browser_page_preview.clear()
            return
        self.browser_status_lbl.setText(str(result.get("message") or result))

    def _on_browser_failed(self, request_id, message):
        operation = self._browser_requests.pop(request_id, "")
        self.browser_status_lbl.setText(f"{operation or 'Browser'} failed safely: {message}")
        if operation.startswith("propose_") or operation in {"approve", "reject"}:
            self._sync_browser_controls(self._browser_status)
            self.browser_status_lbl.setText(f"{operation or 'Browser'} failed safely: {message}")
            self._browser_proposal = None
            self.browser_proposal_lbl.setText("No pending browser action. Propose the action again if needed.")
            self.browser_approve_btn.setEnabled(False)
            self.browser_reject_btn.setEnabled(False)

    def _approve_browser_action(self):
        proposal = self._browser_proposal
        if not proposal:
            return
        self._submit_browser(
            "approve", action_id=proposal["action_id"],
            fingerprint=proposal["fingerprint"],
        )

    def _reject_browser_action(self):
        proposal = self._browser_proposal
        if not proposal:
            return
        self._submit_browser("reject", action_id=proposal["action_id"])
        self._browser_proposal = None
        self.browser_proposal_lbl.setText("Action rejected.")
        self.browser_approve_btn.setEnabled(False)
        self.browser_reject_btn.setEnabled(False)

    def _choose_document_file(self):
        path, _selected_filter = QFileDialog.getOpenFileName(
            self, "Select a document", "",
            "Supported documents (*.pdf *.docx *.xlsx *.txt *.md *.csv *.json *.log *.py *.html *.htm *.xml *.yaml *.yml);;All files (*.*)",
        )
        if path:
            if self._document_proposal:
                self._submit_document("reject_read", action_id=self._document_proposal["action_id"])
                self._document_proposal = None
            self.document_approve_btn.setEnabled(False)
            self.document_reject_btn.setEnabled(False)
            self.document_path_input.setText(path)
            self.document_extract_btn.setEnabled(True)
            self.document_status_lbl.setText("Selected. VICE will request a policy-checked read before extracting content.")
            self.document_source_preview.clear()
            self.document_output.clear()
            self.document_analyze_btn.setEnabled(False)
            self.document_export_pdf_btn.setEnabled(False)
            self.document_export_md_btn.setEnabled(False)

    def _submit_document(self, operation, **kwargs):
        self._document_request_counter += 1
        request_id = f"document-{self._document_request_counter}"
        self._document_requests[request_id] = operation
        try:
            self.document_worker.submit(request_id, operation, **kwargs)
        except Exception as exc:
            self._document_requests.pop(request_id, None)
            self.document_status_lbl.setText(f"Document request failed: {exc}")

    def _propose_document_read(self):
        path = self.document_path_input.text().strip()
        if path:
            self.document_extract_btn.setEnabled(False)
            self.document_status_lbl.setText("Preparing a one-use document-read approval...")
            self._submit_document("propose_read", path=path)

    def _approve_document_read(self):
        proposal = self._document_proposal
        if proposal:
            self._submit_document("approve_read", action_id=proposal["action_id"], fingerprint=proposal["fingerprint"])

    def _reject_document_read(self):
        proposal = self._document_proposal
        if not proposal:
            return
        self._submit_document("reject_read", action_id=proposal["action_id"])
        self._document_proposal = None
        self.document_approve_btn.setEnabled(False)
        self.document_reject_btn.setEnabled(False)
        self.document_status_lbl.setText("Rejecting document read approval...")

    def _analyze_document(self):
        prompt = self.document_prompt_input.text().strip()
        self.document_analyze_btn.setEnabled(False)
        self.document_status_lbl.setText("VICE is analyzing the approved document with the current local model...")
        self._submit_document("analyze", prompt=prompt, think=bool(self.think_mode))

    def _export_document_pdf(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self, "Export analysis as PDF", "VICE-document-analysis.pdf", "PDF files (*.pdf)"
        )
        if path:
            if not path.lower().endswith(".pdf"):
                path += ".pdf"
            self._submit_document("export_pdf", path=path)

    def _export_document_markdown(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self, "Export analysis as Markdown", "VICE-document-analysis.md", "Markdown files (*.md)"
        )
        if path:
            if not path.lower().endswith(".md"):
                path += ".md"
            self._submit_document("export_markdown", path=path)

    def _open_document_export(self):
        path = getattr(self, "_last_document_export_path", "")
        if path and Path(path).is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        else:
            self.document_status_lbl.setText("The last exported file is no longer available.")

    def _open_document_export_folder(self):
        path = getattr(self, "_last_document_export_path", "")
        folder = Path(path).parent if path else None
        if folder and folder.is_dir():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        else:
            self.document_status_lbl.setText("The export folder is no longer available.")

    def _on_document_completed(self, request_id, result):
        operation = self._document_requests.pop(request_id, "")
        if operation == "propose_read":
            self._document_proposal = result
            self.document_status_lbl.setText(
                f"Read approval required for: {result.get('target')}\nThe approval is one-use and expires automatically."
            )
            self.document_approve_btn.setEnabled(True)
            self.document_reject_btn.setEnabled(True)
        elif operation == "approve_read":
            self._document_proposal = None
            self.document_extract_btn.setEnabled(True)
            self.document_approve_btn.setEnabled(False)
            self.document_reject_btn.setEnabled(False)
            self.document_source_preview.setPlainText(result.get("preview", ""))
            preview_note = (
                " The preview shows only the first 6,000 characters."
                if result.get("preview_truncated") else ""
            )
            coverage_warning = (
                " WARNING: source extraction reached a safety limit; analysis and exports cover "
                "only the extracted portion."
                if result.get("source_truncated") else ""
            )
            self.document_status_lbl.setText(
                f"Extracted {result.get('characters')} characters from {result.get('name')}. "
                "Source anchors are retained; ask VICE to analyze the document."
                f"{preview_note}{coverage_warning}"
            )
            self.document_analyze_btn.setEnabled(True)
        elif operation == "reject_read":
            self.document_extract_btn.setEnabled(True)
            self.document_status_lbl.setText(result.get("message", "Document read rejected."))
        elif operation == "analyze":
            self.document_output.setPlainText(result.get("answer", ""))
            removed = int(result.get("unsupported_citations_removed", 0))
            suffix = f" Removed {removed} unsupported citation label(s)." if removed else ""
            segments = int(result.get("analysis_segments", 1) or 1)
            characters = int(result.get("source_characters", 0) or 0)
            coverage = (
                f" Analyzed {characters:,} source characters across {segments} segments."
                if characters else ""
            )
            coverage_warning = (
                " WARNING: source extraction was truncated; results and exports cover only the extracted portion."
                if result.get("source_truncated") else ""
            )
            self.document_status_lbl.setText(
                f"Analysis completed for {result.get('source_name')}.{coverage}{suffix}{coverage_warning}"
            )
            self.document_analyze_btn.setEnabled(True)
            self.document_export_pdf_btn.setEnabled(bool(result.get("answer")))
            self.document_export_md_btn.setEnabled(bool(result.get("answer")))
        elif operation in {"export_pdf", "export_markdown"}:
            self._last_document_export_path = str(result.get("path") or "")
            self.document_open_export_btn.setEnabled(bool(self._last_document_export_path))
            self.document_open_folder_btn.setEnabled(bool(self._last_document_export_path))
            self.document_status_lbl.setText(f"Export created: {result.get('path')}")
        else:
            self.document_status_lbl.setText(str(result))

    def _on_document_failed(self, request_id, message):
        operation = self._document_requests.pop(request_id, "")
        self.document_status_lbl.setText(f"{operation or 'Document operation'} failed: {message}")
        if operation in {"propose_read", "approve_read", "reject_read"}:
            self.document_extract_btn.setEnabled(True)
            self._document_proposal = None
            self.document_approve_btn.setEnabled(False)
            self.document_reject_btn.setEnabled(False)
        if operation == "analyze":
            self.document_analyze_btn.setEnabled(True)


    def _build_future_grid_page(self, page_key: str, title: str, subtitle: str, items: List[tuple]):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(16)
        h = QLabel(title)
        h.setStyleSheet("font-size: 22px; font-weight: 600;")
        s = QLabel(subtitle)
        s.setStyleSheet("color: #94A3B8;")
        lay.addWidget(h)
        lay.addWidget(s)
        grid = QGridLayout()
        grid.setSpacing(12)
        for idx, (name, desc) in enumerate(items):
            card = QFrame()
            card.setObjectName("Card")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(16, 16, 16, 16)
            cl.setSpacing(6)
            t = QLabel(name)
            t.setStyleSheet("font-size: 14.5px; font-weight: 600;")
            d = QLabel(desc)
            d.setWordWrap(True)
            d.setStyleSheet("color: #94A3B8; font-size: 12.5px;")
            cl.addWidget(t)
            cl.addWidget(d)
            grid.addWidget(card, idx // 2, idx % 2)
        lay.addLayout(grid)
        lay.addStretch()
        self._register_page(page_key, page)

    def _build_gfg_page(self):
        page = QScrollArea()
        page.setWidgetResizable(True)
        page.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(12)
        heading = QLabel("GFG Classes")
        heading.setStyleSheet("font-size: 22px; font-weight: 600;")
        lay.addWidget(heading)
        note = QLabel(
            "Schedule exact GeeksforGeeks classes and prepare the VICE-only sign-in profile. "
            "At the scheduled time the existing VICE GFG runner verifies the exact class, checks privacy, "
            "and only joins when Automatic attendance is separately enabled. Camera and microphone stay off. "
            "Lecture notes use output loopback only after separate provider-permission and user opt-in. "
            "VICE never answers polls or quizzes."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #94A3B8;")
        lay.addWidget(note)

        self.gfg_wake_chk = QCheckBox("Windows WakeToRun")
        self.gfg_auto_join_chk = QCheckBox("Automatic attendance")
        self.gfg_audio_chk = QCheckBox("Lecture audio notes (separate opt-in)")
        self.gfg_wake_chk.setChecked(bool(self.gfg_wake_enabled))
        self.gfg_auto_join_chk.setChecked(bool(self.gfg_auto_join_enabled))
        self.gfg_audio_chk.setChecked(bool(self.gfg_audio_enabled))
        self.gfg_auto_join_chk.setEnabled(self.gfg_wake_enabled)
        self.gfg_audio_chk.setEnabled(self.gfg_auto_join_enabled)
        consent = QHBoxLayout()
        consent.addWidget(self.gfg_wake_chk)
        consent.addWidget(self.gfg_auto_join_chk)
        consent.addWidget(self.gfg_audio_chk)
        consent.addStretch()
        lay.addLayout(consent)

        audio_row = QHBoxLayout()
        self.gfg_speaker_combo = QComboBox()
        self.gfg_speaker_combo.addItem("Windows default output", "")
        if self.gfg_loopback_speaker_id:
            self.gfg_speaker_combo.addItem("Previously selected output (refresh to verify)", self.gfg_loopback_speaker_id)
            self.gfg_speaker_combo.setCurrentIndex(1)
        self.gfg_asr_engine = QComboBox()
        self.gfg_asr_engine.addItems(["auto", "qwen3-asr", "faster-whisper", "parakeet"])
        self.gfg_asr_engine.setCurrentText(self.gfg_asr_engine_default)
        self.gfg_asr_language = QComboBox()
        self.gfg_asr_language.addItems(["auto", "en", "hi", "mr", "ta", "te", "ml"])
        self.gfg_asr_language.setCurrentText(self.gfg_asr_language_default)
        self.gfg_speaker_refresh = QPushButton("Find outputs")
        audio_row.addWidget(QLabel("Loopback output"))
        audio_row.addWidget(self.gfg_speaker_combo, 2)
        audio_row.addWidget(self.gfg_speaker_refresh)
        audio_row.addWidget(QLabel("ASR"))
        audio_row.addWidget(self.gfg_asr_engine)
        audio_row.addWidget(QLabel("Language"))
        audio_row.addWidget(self.gfg_asr_language)
        lay.addLayout(audio_row)

        session_row = QHBoxLayout()
        self.gfg_prepare_signin = QPushButton("Prepare GFG sign-in")
        self.gfg_verify_signin = QPushButton("Verify sign-in")
        self.gfg_prepare_class = QPushButton("Prepare selected class")
        self.gfg_close_browser = QPushButton("Close browser / release profile")
        for button in (self.gfg_prepare_signin, self.gfg_verify_signin, self.gfg_prepare_class, self.gfg_close_browser):
            session_row.addWidget(button)
        lay.addLayout(session_row)

        form = QHBoxLayout()
        self.gfg_course_input = QLineEdit()
        self.gfg_course_input.setPlaceholderText("Exact course name")
        self.gfg_title_input = QLineEdit()
        self.gfg_title_input.setPlaceholderText("Exact class title")
        self.gfg_start_input = QDateTimeEdit(QDateTime.currentDateTime().addSecs(3600))
        self.gfg_start_input.setCalendarPopup(True)
        self.gfg_start_input.setDisplayFormat("dd MMM yyyy  hh:mm AP")
        self.gfg_start_input.setToolTip("Choose the scheduled class date and time")
        self.gfg_start_input.setMinimumWidth(190)
        form.addWidget(self.gfg_course_input, 2)
        form.addWidget(self.gfg_title_input, 2)
        form.addWidget(self.gfg_start_input, 2)
        lay.addLayout(form)
        actions = QHBoxLayout()
        self.gfg_schedule_btn = QPushButton("Schedule class")
        self.gfg_schedule_btn.setObjectName("PrimaryBtn")
        self.gfg_refresh_btn = QPushButton("Refresh schedules")
        self.gfg_cancel_btn = QPushButton("Cancel selected")
        self.gfg_delete_btn = QPushButton("Delete selected")
        actions.addWidget(self.gfg_schedule_btn)
        actions.addWidget(self.gfg_refresh_btn)
        actions.addWidget(self.gfg_cancel_btn)
        actions.addWidget(self.gfg_delete_btn)
        actions.addStretch()
        lay.addLayout(actions)

        self.gfg_schedule_list = QListWidget()
        lay.addWidget(self.gfg_schedule_list, 1)
        self.gfg_status_lbl = QLabel("GFG schedules are stored in VICE's SQLite database.")
        self.gfg_status_lbl.setWordWrap(True)
        self.gfg_status_lbl.setStyleSheet("color: #94A3B8;")
        lay.addWidget(self.gfg_status_lbl)

        self.gfg_notes = QTextEdit()
        self.gfg_notes.setPlaceholderText("Manual class notes for the selected GFG schedule…")
        self.gfg_notes.setMaximumHeight(120)
        self.gfg_notes.textChanged.connect(self._save_gfg_notes)
        lay.addWidget(self.gfg_notes)

        # Automated lecture notes/PDFs are written by vice.gfg_runner to the
        # same per-user folder whether VICE is open or running from WakeToRun.
        export_header = QHBoxLayout()
        export_header.addWidget(QLabel("Generated Lecture Notes"))
        export_header.addStretch()
        self.gfg_exports_refresh = QPushButton("Refresh")
        self.gfg_exports_open_folder = QPushButton("Open notes folder")
        self.gfg_exports_open_pdf = QPushButton("Open selected notes")
        export_header.addWidget(self.gfg_exports_refresh)
        export_header.addWidget(self.gfg_exports_open_folder)
        export_header.addWidget(self.gfg_exports_open_pdf)
        lay.addLayout(export_header)
        self.gfg_exports_list = QListWidget()
        self.gfg_exports_list.setMaximumHeight(170)
        self.gfg_exports_list.itemDoubleClicked.connect(lambda _item: self._open_selected_gfg_export())
        lay.addWidget(self.gfg_exports_list)

        self.gfg_exports_refresh.clicked.connect(self._refresh_gfg_exports)
        self.gfg_exports_open_folder.clicked.connect(self._open_gfg_exports_folder)
        self.gfg_exports_open_pdf.clicked.connect(self._open_selected_gfg_export)
        self.gfg_schedule_btn.clicked.connect(self._schedule_gfg_from_ui)
        self.gfg_refresh_btn.clicked.connect(self._refresh_gfg_schedules)
        self.gfg_cancel_btn.clicked.connect(self._cancel_gfg_from_ui)
        self.gfg_delete_btn.clicked.connect(self._delete_gfg_from_ui)
        self.gfg_prepare_signin.clicked.connect(self._prepare_gfg_signin)
        self.gfg_verify_signin.clicked.connect(lambda: self._submit_gfg("verify_signin"))
        self.gfg_prepare_class.clicked.connect(self._prepare_selected_gfg_class)
        self.gfg_close_browser.clicked.connect(lambda: self._submit_gfg("close_browser"))
        self.gfg_wake_chk.toggled.connect(self._set_gfg_wake_enabled)
        self.gfg_auto_join_chk.toggled.connect(self._set_gfg_auto_join_enabled)
        self.gfg_audio_chk.toggled.connect(self._set_gfg_audio_enabled)
        self.gfg_speaker_refresh.clicked.connect(lambda: self._submit_gfg("speakers"))
        self.gfg_schedule_list.currentItemChanged.connect(self._load_selected_gfg_notes)
        page.setWidget(content)
        self._register_page("gfg", page)
        return page

    @staticmethod
    def _gfg_exports_directory():
        local = os.environ.get("LOCALAPPDATA")
        root = Path(local) / "ViceAI" if local else Path.home() / ".viceai"
        return root / "GFG Notes"

    def _refresh_gfg_exports(self):
        if not hasattr(self, "gfg_exports_list"):
            return
        self.gfg_exports_list.clear()
        folder = self._gfg_exports_directory()
        try:
            files = sorted(folder.glob("*.md"), key=lambda item: item.stat().st_mtime, reverse=True)
        except OSError as exc:
            self.gfg_status_lbl.setText(f"Could not inspect generated GFG notes: {exc}")
            return
        for markdown in files[:100]:
            pdf = markdown.with_suffix(".pdf")
            label = f"{markdown.stem} · {'PDF + Markdown' if pdf.is_file() else 'Markdown only'}"
            row = QListWidgetItem(label)
            row.setData(Qt.ItemDataRole.UserRole, {
                "markdown": str(markdown), "pdf": str(pdf) if pdf.is_file() else "",
            })
            self.gfg_exports_list.addItem(row)
        if not files:
            self.gfg_exports_list.addItem("No generated lecture notes yet. Completed scheduled classes will appear here.")
        self.gfg_exports_open_pdf.setEnabled(bool(files))

    def _open_gfg_exports_folder(self):
        folder = self._gfg_exports_directory()
        if not folder.is_dir():
            QMessageBox.information(
                self, "GFG notes folder not created",
                "No automated lecture notes have been generated yet. The folder is created after a class completes.",
            )
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder))):
            QMessageBox.warning(self, "Could not open folder", str(folder))

    def _open_selected_gfg_export(self):
        row = self.gfg_exports_list.currentItem() if hasattr(self, "gfg_exports_list") else None
        if row is None:
            QMessageBox.information(self, "Select lecture notes", "Choose a generated lecture note first.")
            return
        item = row.data(Qt.ItemDataRole.UserRole)
        if not isinstance(item, dict):
            return
        target = Path(item.get("pdf") or item.get("markdown") or "")
        if not target.is_file():
            QMessageBox.warning(self, "Lecture notes unavailable", "The selected exported file no longer exists.")
            self._refresh_gfg_exports()
            return
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(target))):
            QMessageBox.warning(self, "Could not open lecture notes", str(target))

    def _save_gfg_notes(self):
        row = self.gfg_schedule_list.currentItem() if hasattr(self, "gfg_schedule_list") else None
        if row is None:
            return
        item = row.data(Qt.ItemDataRole.UserRole) or {}
        schedule_id = str(item.get("id", ""))
        if schedule_id:
            self.gfg_notes_by_schedule[schedule_id] = self.gfg_notes.toPlainText()
            self._save_settings()

    def _load_selected_gfg_notes(self, current, _previous=None):
        if current is None:
            self.gfg_notes.blockSignals(True)
            self.gfg_notes.clear()
            self.gfg_notes.blockSignals(False)
            return
        item = current.data(Qt.ItemDataRole.UserRole) or {}
        value = self.gfg_notes_by_schedule.get(str(item.get("id", "")), "")
        self.gfg_notes.blockSignals(True)
        self.gfg_notes.setPlainText(value)
        self.gfg_notes.blockSignals(False)

    def _refresh_gfg_schedules(self):
        if not hasattr(self, "gfg_schedule_list"):
            return
        try:
            from .vice_backend import get_gfg_schedules, get_gfg_task_status
            schedules = get_gfg_schedules(1000)
            self.gfg_schedule_list.clear()
            for item in schedules:
                if str(item.get("status", "")).lower() == "cancelled":
                    continue
                try:
                    task = get_gfg_task_status(item["id"])
                    task_label = "WAKE TASK REGISTERED" if task.get("registered") else "NO WAKE TASK"
                except Exception:
                    task_label = "WAKE TASK STATUS UNKNOWN"
                row = QListWidgetItem(
                    f"#{item['id']} · {item['course_name']} — {item['class_title']}\n"
                    f"{item['scheduled_start_utc']} · {item['status'].upper()} · {task_label}"
                )
                row.setData(Qt.ItemDataRole.UserRole, item)
                self.gfg_schedule_list.addItem(row)
            self.gfg_status_lbl.setText(f"{len(schedules)} saved GFG schedule(s). Automatic attendance runs through VICE's Windows WakeToRun helper.")
        except Exception as exc:
            self.gfg_status_lbl.setText(f"Could not load GFG schedules: {exc}")

    def _submit_gfg(self, operation, **kwargs):
        if not hasattr(self, "gfg_worker"):
            self.gfg_status_lbl.setText("GFG worker is not ready.")
            return
        self._gfg_request_counter += 1
        request_id = str(self._gfg_request_counter)
        self._gfg_pending[request_id] = operation
        self.gfg_status_lbl.setText(f"GFG: {operation.replace('_', ' ').title()}…")
        for button in (self.gfg_prepare_signin, self.gfg_verify_signin, self.gfg_prepare_class, self.gfg_close_browser, self.gfg_schedule_btn):
            button.setEnabled(False)
        try:
            self.gfg_worker.submit(request_id, operation, **kwargs)
        except Exception as exc:
            self._gfg_pending.pop(request_id, None)
            for button in (self.gfg_prepare_signin, self.gfg_verify_signin, self.gfg_prepare_class, self.gfg_close_browser, self.gfg_schedule_btn):
                button.setEnabled(True)
            self.gfg_status_lbl.setText(f"GFG request blocked: {exc}")

    def _on_gfg_worker_completed(self, request_id, result):
        operation = self._gfg_pending.pop(str(request_id), "")
        for button in (self.gfg_prepare_signin, self.gfg_verify_signin, self.gfg_prepare_class, self.gfg_close_browser, self.gfg_schedule_btn):
            button.setEnabled(True)
        if operation == "speakers":
            self.gfg_speaker_combo.clear()
            self.gfg_speaker_combo.addItem("Windows default output", "")
            for speaker in result or []:
                self.gfg_speaker_combo.addItem(str(speaker.get("name", "Output device")), speaker.get("id"))
            saved_index = self.gfg_speaker_combo.findData(self.gfg_loopback_speaker_id)
            if saved_index >= 0:
                self.gfg_speaker_combo.setCurrentIndex(saved_index)
            self.gfg_status_lbl.setText(f"Found {len(result or [])} Windows output device(s).")
            return
        if operation == "schedule":
            self.gfg_course_input.clear(); self.gfg_title_input.clear(); self.gfg_start_input.setDateTime(QDateTime.currentDateTime().addSecs(3600))
            self._refresh_gfg_schedules()
        if operation in {"cancel", "set_wake_enabled"}:
            self._refresh_gfg_schedules()
        if operation == "set_wake_enabled":
            self.gfg_wake_enabled = self.gfg_wake_chk.isChecked()
            self.gfg_auto_join_chk.setEnabled(self.gfg_wake_enabled)
            if not self.gfg_wake_enabled:
                self.gfg_auto_join_chk.blockSignals(True)
                self.gfg_auto_join_chk.setChecked(False)
                self.gfg_auto_join_chk.blockSignals(False)
                self.gfg_auto_join_enabled = False
                self.gfg_audio_chk.blockSignals(True)
                self.gfg_audio_chk.setChecked(False)
                self.gfg_audio_chk.blockSignals(False)
                self.gfg_audio_chk.setEnabled(False)
                self.gfg_audio_enabled = False
        elif operation == "set_auto_join_enabled":
            self.gfg_auto_join_enabled = self.gfg_auto_join_chk.isChecked()
            self.gfg_audio_chk.setEnabled(self.gfg_auto_join_enabled)
            if not self.gfg_auto_join_enabled:
                self.gfg_audio_chk.blockSignals(True)
                self.gfg_audio_chk.setChecked(False)
                self.gfg_audio_chk.blockSignals(False)
                self.gfg_audio_enabled = False
        elif operation == "set_audio_enabled":
            self.gfg_audio_enabled = self.gfg_audio_chk.isChecked()
            self.gfg_asr_engine_default = self.gfg_asr_engine.currentText()
            self.gfg_asr_language_default = self.gfg_asr_language.currentText()
            self.gfg_loopback_speaker_id = self.gfg_speaker_combo.currentData()
        message = result.get("message", "") if isinstance(result, dict) else str(result)
        state = result.get("state", "") if isinstance(result, dict) else ""
        self.gfg_status_lbl.setText((f"{state}: " if state else "") + message)

    def _on_gfg_worker_failed(self, request_id, message):
        operation = self._gfg_pending.pop(str(request_id), "")
        for button in (self.gfg_prepare_signin, self.gfg_verify_signin, self.gfg_prepare_class, self.gfg_close_browser, self.gfg_schedule_btn):
            button.setEnabled(True)
        self.gfg_status_lbl.setText(f"GFG {operation.replace('_', ' ')} failed: {message}")
        if operation == "set_wake_enabled":
            self.gfg_wake_chk.blockSignals(True); self.gfg_wake_chk.setChecked(not self.gfg_wake_chk.isChecked()); self.gfg_wake_chk.blockSignals(False)
            self.gfg_auto_join_chk.setEnabled(self.gfg_wake_chk.isChecked())
        elif operation == "set_auto_join_enabled":
            self.gfg_auto_join_chk.blockSignals(True); self.gfg_auto_join_chk.setChecked(False); self.gfg_auto_join_chk.blockSignals(False)
        elif operation == "set_audio_enabled":
            self.gfg_audio_chk.blockSignals(True); self.gfg_audio_chk.setChecked(False); self.gfg_audio_chk.blockSignals(False)

    def _schedule_gfg_from_ui(self):
        course = self.gfg_course_input.text().strip()
        title = self.gfg_title_input.text().strip()
        if not course or not title:
            QMessageBox.information(self, "GFG schedule details", "Enter the exact course and class title, then choose its date and time.")
            return
        start = self.gfg_start_input.dateTime().toPython().astimezone().isoformat(timespec="seconds")
        self._submit_gfg("schedule", course=course, title=title, start_at=start)

    def _selected_gfg_schedule_id(self):
        row = self.gfg_schedule_list.currentItem()
        if row is None:
            return None
        item = row.data(Qt.ItemDataRole.UserRole) or {}
        return int(item.get("id", 0)) or None

    def _cancel_gfg_from_ui(self):
        schedule_id = self._selected_gfg_schedule_id()
        if not schedule_id:
            QMessageBox.information(self, "Select a class", "Choose a saved GFG class first.")
            return
        answer = QMessageBox.question(self, "Cancel GFG class", f"Cancel schedule #{schedule_id}?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self._submit_gfg("cancel", schedule_id=schedule_id)

    def _delete_gfg_from_ui(self):
        schedule_id = self._selected_gfg_schedule_id()
        if not schedule_id:
            QMessageBox.information(self, "Select a class", "Choose a saved GFG class first.")
            return
        answer = QMessageBox.question(
            self, "Delete GFG class",
            f"Remove schedule #{schedule_id} from active GFG schedules? VICE will cancel it and retain the audit record.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._submit_gfg("cancel", schedule_id=schedule_id)

    def _prepare_gfg_signin(self):
        answer = QMessageBox.question(
            self, "Prepare VICE-only GFG sign-in",
            "Allow VICE to create its own persistent browser profile for GeeksforGeeks? You will sign in manually. VICE will not read or store your password.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._submit_gfg("prepare_signin")

    def _prepare_selected_gfg_class(self):
        schedule_id = self._selected_gfg_schedule_id()
        if not schedule_id:
            QMessageBox.information(self, "Select a class", "Choose a saved GFG class first.")
            return
        self._submit_gfg("prepare_class", schedule_id=schedule_id)

    def _set_gfg_wake_enabled(self, enabled):
        if enabled:
            answer = QMessageBox.question(self, "Enable Windows WakeToRun", "Register least-privilege per-user Windows wake tasks for saved future GFG classes? The laptop must support waking from sleep; it cannot power on from shutdown.", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                self.gfg_wake_chk.blockSignals(True); self.gfg_wake_chk.setChecked(False); self.gfg_wake_chk.blockSignals(False)
                return
        self._submit_gfg("set_wake_enabled", enabled=bool(enabled))

    def _set_gfg_auto_join_enabled(self, enabled):
        if enabled:
            answer = QMessageBox.question(
                self, "Enable automatic GFG attendance",
                "Confirm your course/platform permits automated attendance. VICE will open the exact saved class and use one scoped Join attempt only after verifying the class and privacy safeguards. Camera, microphone and screen capture remain blocked; VICE never answers polls or quizzes. Lecture audio remains separately disabled.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.gfg_auto_join_chk.blockSignals(True); self.gfg_auto_join_chk.setChecked(False); self.gfg_auto_join_chk.blockSignals(False)
                return
        self._submit_gfg("set_auto_join_enabled", enabled=bool(enabled))

    def _set_gfg_audio_enabled(self, enabled):
        if enabled:
            answer = QMessageBox.question(
                self, "Enable GFG lecture audio notes",
                "Confirm your course/provider permits capturing and processing lecture audio. VICE captures all audio from the selected Windows output device (not only the GFG tab), never uses the microphone, keeps bounded chunks in memory and does not retain a complete recording.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.gfg_audio_chk.blockSignals(True); self.gfg_audio_chk.setChecked(False); self.gfg_audio_chk.blockSignals(False)
                return
        self._submit_gfg(
            "set_audio_enabled", enabled=bool(enabled),
            engine=self.gfg_asr_engine.currentText(),
            language=self.gfg_asr_language.currentText(),
            speaker_id=self.gfg_speaker_combo.currentData(),
        )

    def _build_reminders_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(14)
        h = QLabel("Reminders")
        h.setStyleSheet("font-size: 22px; font-weight: 600;")
        lay.addWidget(h)

        form_card = QFrame()
        form_card.setObjectName("Card")
        fl = QHBoxLayout(form_card)
        fl.setContentsMargins(14, 14, 14, 14)
        self.rem_input = QLineEdit()
        self.rem_input.setPlaceholderText("Reminder title…")
        self.rem_due_input = QDateTimeEdit(QDateTime.currentDateTime())
        self.rem_due_input.setCalendarPopup(True)
        self.rem_due_input.setDisplayFormat("dd MMM yyyy  hh:mm AP")
        self.rem_due_input.setToolTip("Choose reminder date and time")
        self.rem_due_input.setMinimumWidth(190)
        add_btn = QPushButton("+ Create Reminder")
        add_btn.setObjectName("PrimaryBtn")
        add_btn.clicked.connect(self._add_reminder_from_input)
        repeat_btn = QPushButton("Create Recurring")
        repeat_btn.clicked.connect(self._add_recurring_reminder_from_input)
        delete_btn = QPushButton("Delete Selected")
        delete_btn.clicked.connect(self._delete_selected_reminder)
        fl.addWidget(self.rem_input, 2)
        fl.addWidget(self.rem_due_input, 3)
        fl.addWidget(add_btn)
        fl.addWidget(repeat_btn)
        fl.addWidget(delete_btn)
        lay.addWidget(form_card)

        one_time_card = QFrame()
        one_time_card.setObjectName("Card")
        one_time_layout = QVBoxLayout(one_time_card)
        one_time_layout.setContentsMargins(12, 12, 12, 12)
        one_time_layout.addWidget(QLabel("One-time reminders"))
        self.rem_list = QListWidget()
        one_time_layout.addWidget(self.rem_list)
        lay.addWidget(one_time_card, 1)

        recurring_card = QFrame()
        recurring_card.setObjectName("Card")
        recurring_layout = QVBoxLayout(recurring_card)
        recurring_layout.setContentsMargins(12, 12, 12, 12)
        recurring_layout.addWidget(QLabel("Recurring reminders"))
        self.recurring_rem_list = QListWidget()
        recurring_layout.addWidget(self.recurring_rem_list)
        recurring_actions = QHBoxLayout()
        pause_btn = QPushButton("Pause / Resume")
        pause_btn.clicked.connect(self._toggle_selected_recurring_reminder)
        edit_btn = QPushButton("Edit")
        edit_btn.clicked.connect(self._edit_selected_recurring_reminder)
        cancel_btn = QPushButton("Cancel recurring")
        cancel_btn.clicked.connect(self._cancel_selected_recurring_reminder)
        recurring_actions.addWidget(pause_btn)
        recurring_actions.addWidget(edit_btn)
        recurring_actions.addWidget(cancel_btn)
        recurring_layout.addLayout(recurring_actions)
        lay.addWidget(recurring_card, 1)
        self._register_page("reminders", page)

    # =========================================================================
    # PROFILE, PERSONALIZATION & SETTINGS (THEMES & COLORS STUDIO)
    # =========================================================================
    def _build_profile_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(16)
        h = QLabel("Profile")
        h.setStyleSheet("font-size: 22px; font-weight: 600;")
        lay.addWidget(h)

        card = QFrame()
        card.setObjectName("Card")
        card.setMaximumWidth(640)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 20, 20, 20)
        cl.setSpacing(12)

        self.prof_name_in = QLineEdit(self.profile_cfg["name"])
        self.prof_email_in = QLineEdit(self.profile_cfg["email"])
        self.prof_role_in = QLineEdit(self.profile_cfg["role"])
        self.prof_ws_in = QLineEdit(self.profile_cfg["workspace"])

        for label, widget in [
            ("Display Name", self.prof_name_in),
            ("Account Email", self.prof_email_in),
            ("Role", self.prof_role_in),
            ("Workspace Name", self.prof_ws_in),
        ]:
            cl.addWidget(QLabel(label))
            cl.addWidget(widget)

        save_btn = QPushButton("Save Profile")
        save_btn.setObjectName("PrimaryBtn")
        save_btn.clicked.connect(self._save_profile_form)
        cl.addWidget(save_btn, 0, Qt.AlignmentFlag.AlignRight)
        lay.addWidget(card)
        lay.addStretch()
        self._register_page("profile", page)

    def _save_profile_form(self):
        self.profile_cfg = {
            "name": self.prof_name_in.text().strip(),
            "email": self.prof_email_in.text().strip(),
            "role": self.prof_role_in.text().strip(),
            "workspace": self.prof_ws_in.text().strip() or "Local",
        }
        self.profile_btn.setText(
            f"{self.profile_cfg.get('name') or 'VICE Profile'} · {self.profile_cfg.get('role') or 'Local user'} ▾"
        )
        self._save_settings()

    def _build_personalization_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(16)
        h = QLabel("Personalization")
        h.setStyleSheet("font-size: 22px; font-weight: 600;")
        lay.addWidget(h)

        card = QFrame()
        card.setObjectName("Card")
        card.setMaximumWidth(640)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 20, 20, 20)
        cl.setSpacing(14)

        cl.addWidget(QLabel("Response Style"))
        self.style_combo = QComboBox()
        self.style_combo.addItems(["concise", "balanced", "detailed"])
        self.style_combo.setCurrentText(self.personalization_cfg.get("style", "balanced"))
        self.style_combo.currentTextChanged.connect(
            lambda v: (self.personalization_cfg.update({"style": v}), self._save_settings())
        )
        cl.addWidget(self.style_combo)

        cl.addWidget(QLabel("Speech Rate"))
        self.rate_slider = QSlider(Qt.Orientation.Horizontal)
        self.rate_slider.setRange(7, 15)
        self.rate_slider.setValue(int(float(self.personalization_cfg.get("rate", 1.0)) * 10))
        self.rate_slider.valueChanged.connect(
            lambda v: (self.personalization_cfg.update({"rate": v / 10.0}), self._save_settings())
        )
        cl.addWidget(self.rate_slider)

        self.auto_speak_chk = QCheckBox("Speak VICE responses aloud in Voice / Commands")
        self.auto_speak_chk.setChecked(bool(self.personalization_cfg.get("auto_speak", True)))
        self.auto_speak_chk.toggled.connect(
            lambda c: (self.personalization_cfg.update({"auto_speak": c}), self._save_settings())
        )
        cl.addWidget(self.auto_speak_chk)

        cl.addWidget(QLabel("Custom Instructions"))
        self.instr_edit = QTextEdit(self.personalization_cfg.get("instructions", ""))
        self.instr_edit.setMaximumHeight(110)
        self.instr_edit.textChanged.connect(
            lambda: (
                self.personalization_cfg.update({"instructions": self.instr_edit.toPlainText()}),
                self._save_settings(),
            )
        )
        cl.addWidget(self.instr_edit)

        lay.addWidget(card)
        lay.addStretch()
        self._register_page("personalization", page)

    def _build_settings_page(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(18)

        hdr = QHBoxLayout()
        title = QLabel("Settings")
        title.setStyleSheet("font-size: 22px; font-weight: 600;")
        reset_btn = QPushButton("Reset Theme")
        reset_btn.clicked.connect(self._reset_theme)
        hdr.addWidget(title)
        hdr.addStretch()
        hdr.addWidget(reset_btn)
        lay.addLayout(hdr)

        # Themes & UI Colors Studio Card
        theme_card = QFrame()
        theme_card.setObjectName("Card")
        tc_lay = QVBoxLayout(theme_card)
        tc_lay.setContentsMargins(20, 20, 20, 20)
        tc_lay.setSpacing(16)

        sub_t = QLabel("Themes & UI Colors")
        sub_t.setStyleSheet("font-size: 16px; font-weight: 600;")
        tc_lay.addWidget(sub_t)

        # Preset Theme Cards Grid
        preset_grid = QGridLayout()
        preset_grid.setSpacing(10)
        self.preset_buttons: Dict[str, QPushButton] = {}
        for idx, (name, pdata) in enumerate(DESKTOP_THEME_PRESETS.items()):
            btn = QPushButton(f"{name}\n{pdata['mode'].title()} · {pdata['accent']}")
            btn.setMinimumHeight(64)
            btn.clicked.connect(lambda _=False, n=name: self._on_theme_preset_selected(n))
            self.preset_buttons[name] = btn
            preset_grid.addWidget(btn, idx // 3, idx % 3)
        tc_lay.addLayout(preset_grid)

        # Quick Accent Swatches
        sw_lbl = QLabel("Accent Color Swatches")
        sw_lbl.setStyleSheet("color: #94A3B8; font-weight: 500;")
        tc_lay.addWidget(sw_lbl)
        sw_row = QHBoxLayout()
        sw_row.setSpacing(8)
        for s_name, s_prim, s_sec in ACCENT_SWATCHES:
            s_btn = QPushButton(s_name)
            s_btn.clicked.connect(
                lambda _=False, p=s_prim, s=s_sec: self._apply_accent_swatch(p, s)
            )
            sw_row.addWidget(s_btn)
        tc_lay.addLayout(sw_row)

        # Custom Color Pickers
        pk_lbl = QLabel("Custom Color Pickers")
        pk_lbl.setStyleSheet("color: #94A3B8; font-weight: 500;")
        tc_lay.addWidget(pk_lbl)
        color_row = QHBoxLayout()
        color_row.setSpacing(10)
        self.accent_btn = QPushButton(f"Primary Accent ({self.theme_cfg['accent']})")
        self.accent_btn.clicked.connect(lambda: self._pick_theme_color("accent"))
        self.secondary_btn = QPushButton(f"Secondary Glow ({self.theme_cfg['secondary']})")
        self.secondary_btn.clicked.connect(lambda: self._pick_theme_color("secondary"))
        self.bg_btn = QPushButton(f"Canvas Color ({self.theme_cfg['bg']})")
        self.bg_btn.clicked.connect(lambda: self._pick_theme_color("bg"))
        color_row.addWidget(self.accent_btn)
        color_row.addWidget(self.secondary_btn)
        color_row.addWidget(self.bg_btn)
        tc_lay.addLayout(color_row)

        self.sync_orb_chk = QCheckBox("Harmonize Liquid Pearl Neural Orb with UI Theme")
        self.sync_orb_chk.setChecked(bool(self.theme_cfg.get("sync_orb", True)))
        self.sync_orb_chk.toggled.connect(self._on_sync_orb_toggled)
        tc_lay.addWidget(self.sync_orb_chk)

        lay.addWidget(theme_card)

        diagnostics_card = QFrame()
        diagnostics_card.setObjectName("Card")
        diagnostics_layout = QVBoxLayout(diagnostics_card)
        diagnostics_layout.setContentsMargins(20, 18, 20, 18)
        diagnostics_layout.setSpacing(10)
        diagnostics_title = QLabel("Diagnostics & Runtime Health")
        diagnostics_title.setStyleSheet("font-size: 16px; font-weight: 600;")
        diagnostics_layout.addWidget(diagnostics_title)
        diagnostics_help = QLabel(
            "Check local configuration, database, Ollama, dependencies and voice readiness. "
            "The report stays on this device."
        )
        diagnostics_help.setWordWrap(True)
        diagnostics_layout.addWidget(diagnostics_help)
        diagnostics_actions = QHBoxLayout()
        self.diagnostics_run_btn = QPushButton("Run Diagnostics")
        self.diagnostics_run_btn.clicked.connect(self._run_local_diagnostics)
        self.diagnostics_copy_btn = QPushButton("Copy Report")
        self.diagnostics_copy_btn.setEnabled(False)
        self.diagnostics_copy_btn.clicked.connect(self._copy_diagnostics_report)
        diagnostics_actions.addWidget(self.diagnostics_run_btn)
        diagnostics_actions.addWidget(self.diagnostics_copy_btn)
        diagnostics_actions.addStretch()
        diagnostics_layout.addLayout(diagnostics_actions)
        self.diagnostics_status = QLabel("Diagnostics have not been run in this session.")
        self.diagnostics_status.setWordWrap(True)
        diagnostics_layout.addWidget(self.diagnostics_status)
        self.diagnostics_output = QTextEdit()
        self.diagnostics_output.setReadOnly(True)
        self.diagnostics_output.setMinimumHeight(190)
        self.diagnostics_output.setPlaceholderText("Your local diagnostics report will appear here.")
        diagnostics_layout.addWidget(self.diagnostics_output)
        lay.addWidget(diagnostics_card)

        lay.addStretch()
        scroll.setWidget(page)
        self._register_page("settings", scroll)

    def _build_tools_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(12)
        heading = QLabel("Tools")
        heading.setStyleSheet("font-size: 22px; font-weight: 600;")
        lay.addWidget(heading)
        tabs = QTabWidget()

        workflow_page = QWidget()
        wl = QVBoxLayout(workflow_page)
        self.workflow_list = QListWidget()
        self.workflow_name_input = QLineEdit(); self.workflow_name_input.setPlaceholderText("Workflow name")
        self.workflow_desc_input = QLineEdit(); self.workflow_desc_input.setPlaceholderText("What should this workflow do?")
        self.workflow_steps_input = QTextEdit()
        self.workflow_steps_input.setMaximumHeight(110)
        self.workflow_steps_input.setPlainText('[{"operation":"open_app","target":"Notepad"}]')
        self.workflow_schedule_type = QComboBox(); self.workflow_schedule_type.addItems(["manual", "once", "interval"])
        self.workflow_schedule_input = QLineEdit(); self.workflow_schedule_input.setPlaceholderText("ISO timestamp for once / interval minutes in schedule field")
        buttons = QHBoxLayout()
        self.workflow_create_btn = QPushButton("Create workflow")
        self.workflow_enable_btn = QPushButton("Enable")
        self.workflow_disable_btn = QPushButton("Disable")
        self.workflow_delete_btn = QPushButton("Delete")
        self.workflow_refresh_btn = QPushButton("Refresh")
        self.workflow_schedule_btn = QPushButton("Set schedule")
        for b in (self.workflow_create_btn, self.workflow_enable_btn, self.workflow_disable_btn, self.workflow_delete_btn, self.workflow_refresh_btn, self.workflow_schedule_btn): buttons.addWidget(b)
        wl.addWidget(QLabel("Saved workflows are stored in VICE SQLite. Scheduled workflows remain approval-gated."))
        wl.addWidget(self.workflow_list, 1)
        wl.addWidget(self.workflow_name_input); wl.addWidget(self.workflow_desc_input); wl.addWidget(self.workflow_steps_input)
        sched = QHBoxLayout(); sched.addWidget(self.workflow_schedule_type); sched.addWidget(self.workflow_schedule_input, 1); wl.addLayout(sched)
        wl.addLayout(buttons)
        self.workflow_create_btn.clicked.connect(self._create_workflow_from_ui)
        self.workflow_enable_btn.clicked.connect(lambda: self._set_selected_workflow_enabled(True))
        self.workflow_disable_btn.clicked.connect(lambda: self._set_selected_workflow_enabled(False))
        self.workflow_delete_btn.clicked.connect(self._delete_selected_workflow)
        self.workflow_refresh_btn.clicked.connect(self._refresh_tools_data)
        self.workflow_schedule_btn.clicked.connect(self._schedule_selected_workflow)
        self.workflow_list.currentItemChanged.connect(self._select_tool_workflow)
        tabs.addTab(workflow_page, "Workflow Manager")

        activity_page = QWidget()
        al = QVBoxLayout(activity_page)
        self.activity_list = QListWidget()
        self.activity_refresh_btn = QPushButton("Refresh Activity History")
        self.activity_refresh_btn.clicked.connect(self._refresh_tools_data)
        al.addWidget(QLabel("Task runs and audit events from VICE's existing local history."))
        al.addWidget(self.activity_list, 1)
        al.addWidget(self.activity_refresh_btn)
        tabs.addTab(activity_page, "Activity History")
        lay.addWidget(tabs, 1)
        self._register_page("tools", page)

    def _refresh_tools_data(self):
        if not hasattr(self, "workflow_list"):
            return
        self.workflow_list.clear()
        try:
            for item in get_workflow_definitions(100):
                row = QListWidgetItem(f"#{item['id']} · {item['name']} · {'ENABLED' if item.get('enabled') else 'DISABLED'} · {item.get('schedule_type') or 'manual'}")
                row.setData(Qt.ItemDataRole.UserRole, item)
                self.workflow_list.addItem(row)
        except Exception as exc:
            self.workflow_list.addItem(f"Could not load workflows: {exc}")
        self.activity_list.clear()
        try:
            for run in get_workflow_runs(100):
                self.activity_list.addItem(f"RUN #{run.get('id')} · {run.get('source')} · {run.get('status')} · {run.get('description')}")
            for event in get_activity_history(100):
                self.activity_list.addItem(f"AUDIT · {event.get('event')} · {event.get('details')}")
        except Exception as exc:
            self.activity_list.addItem(f"Could not load activity history: {exc}")

    def _select_tool_workflow(self, current, _previous=None):
        if current is None:
            self._tools_selected_workflow = None
            return
        item = current.data(Qt.ItemDataRole.UserRole)
        if isinstance(item, dict):
            self._tools_selected_workflow = item
            self.workflow_name_input.setText(str(item.get("name", "")))
            self.workflow_desc_input.setText(str(item.get("description", "")))
            self.workflow_steps_input.setPlainText(json.dumps(item.get("steps", []), indent=2))

    def _create_workflow_from_ui(self):
        try:
            steps = json.loads(self.workflow_steps_input.toPlainText())
            workflow_id = create_workflow(self.workflow_name_input.text(), self.workflow_desc_input.text(), steps)
            self._refresh_tools_data()
            self.statusBar().showMessage(f"Workflow #{workflow_id} created. It will require approval when due.", 7000)
        except Exception as exc:
            QMessageBox.warning(self, "Workflow not created", str(exc))

    def _set_selected_workflow_enabled(self, enabled):
        item = self._tools_selected_workflow
        if not item:
            QMessageBox.information(self, "Select a workflow", "Choose a saved workflow first.")
            return
        try:
            enable_workflow(item["id"], bool(enabled))
            self._refresh_tools_data()
        except Exception as exc:
            QMessageBox.warning(self, "Workflow setting failed", str(exc))

    def _schedule_selected_workflow(self):
        item = self._tools_selected_workflow
        if not item:
            QMessageBox.information(self, "Select a workflow", "Choose a saved workflow first.")
            return
        kind = self.workflow_schedule_type.currentText()
        value = self.workflow_schedule_input.text().strip()
        try:
            if kind == "once":
                if not value:
                    raise ValueError("Enter a timezone-aware ISO date/time for a one-time schedule.")
                schedule_workflow(item["id"], "once", next_run_at=value)
            elif kind == "interval":
                minutes = int(value)
                if not 1 <= minutes <= 525600:
                    raise ValueError("Interval must be between 1 minute and 365 days.")
                first_run = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=minutes)
                schedule_workflow(
                    item["id"], "interval", next_run_at=first_run.isoformat(),
                    interval_minutes=minutes,
                )
            else:
                schedule_workflow(item["id"], "manual")
            self._refresh_tools_data()
        except Exception as exc:
            QMessageBox.warning(self, "Workflow schedule not saved", str(exc))

    def _delete_selected_workflow(self):
        item = self._tools_selected_workflow
        if not item:
            QMessageBox.information(self, "Select a workflow", "Choose a saved workflow first.")
            return
        answer = QMessageBox.question(self, "Delete workflow", f"Delete workflow '{item['name']}'?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            try:
                remove_workflow(item["id"])
                self._refresh_tools_data()
            except Exception as exc:
                QMessageBox.warning(self, "Workflow not deleted", str(exc))

    def _apply_theme_to_window(self):
        self.setStyleSheet(build_qss_theme(self.theme_cfg))
        bg_c = QColor(self.theme_cfg["bg"])
        p_c = QColor(self.theme_cfg["accent"])
        s_c = QColor(self.theme_cfg["secondary"])
        self.orb.set_theme_colors(
            (bg_c.redF(), bg_c.greenF(), bg_c.blueF()),
            (p_c.redF(), p_c.greenF(), p_c.blueF()),
            (s_c.redF(), s_c.greenF(), s_c.blueF()),
            bool(self.theme_cfg.get("sync_orb", True)),
        )
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        is_listening = self.speech_worker is not None and self.speech_worker.isRunning()
        self.voice_mic_btn.setIcon(
            make_mic_icon(self.theme_cfg["accent"] if is_listening else icon_col, is_listening)
        )
        if hasattr(self, "chat_mic_btn"):
            chat_listening = self.chat_speech_worker is not None and self.chat_speech_worker.isRunning()
            self.chat_mic_btn.setIcon(
                make_mic_icon(self.theme_cfg["accent"] if chat_listening else icon_col, chat_listening)
            )
        self.accent_btn.setText(f"Primary Accent ({self.theme_cfg['accent']})")
        self.secondary_btn.setText(f"Secondary Glow ({self.theme_cfg['secondary']})")
        self.bg_btn.setText(f"Canvas Color ({self.theme_cfg['bg']})")
        self._save_settings()

    def _on_theme_preset_selected(self, name: str):
        preset = DESKTOP_THEME_PRESETS.get(name)
        if not preset:
            return
        self.theme_cfg["preset"] = name
        self.theme_cfg["bg"] = preset["bg"]
        self.theme_cfg["accent"] = preset["accent"]
        self.theme_cfg["secondary"] = preset["secondary"]
        self._apply_theme_to_window()

    def _apply_accent_swatch(self, primary: str, secondary: str):
        self.theme_cfg["accent"] = primary
        self.theme_cfg["secondary"] = secondary
        self._apply_theme_to_window()

    def _pick_theme_color(self, key: str):
        chosen = QColorDialog.getColor(QColor(self.theme_cfg[key]), self, f"Choose {key} color")
        if chosen.isValid():
            self.theme_cfg[key] = chosen.name().upper()
            self._apply_theme_to_window()

    def _on_sync_orb_toggled(self, checked: bool):
        self.theme_cfg["sync_orb"] = checked
        self._apply_theme_to_window()

    def _reset_theme(self):
        self.sync_orb_chk.setChecked(True)
        self.theme_cfg["sync_orb"] = True
        self._on_theme_preset_selected("Liquid Obsidian")

    # =========================================================================
    # NAVIGATION & SIDEBAR
    # =========================================================================
    def _toggle_sidebar(self):
        self.sidebar_collapsed = not self.sidebar_collapsed
        self.left_sidebar.setFixedWidth(70 if self.sidebar_collapsed else 258)
        self.brand_lbl.setVisible(not self.sidebar_collapsed)
        self.chats_caret_btn.setVisible(not self.sidebar_collapsed)
        self.chats_submenu.setVisible(not self.sidebar_collapsed and self.chats_expanded)
        profile_name = self.profile_cfg.get("name") or "VICE Profile"
        profile_role = self.profile_cfg.get("role") or "Local user"
        self.profile_btn.setText(
            "◉" if self.sidebar_collapsed
            else f"{profile_name} · {profile_role} ▾"
        )
        self.profile_btn.setToolTip(f"{profile_name} · {profile_role}" if self.sidebar_collapsed else "")
        nav_icons = {
            "voice": "◉", "chats": "▤", "applications": "▦",
            "connectors": "⌘", "skills": "✧", "gfg": "▣",
            "reminders": "◷", "tools": "⚙",
        }
        for key, btn in self.nav_buttons.items():
            full = btn.property("full_label") or btn.text()
            btn.setText(nav_icons.get(key, "•") if self.sidebar_collapsed else full)
            btn.setToolTip(full if self.sidebar_collapsed else "")
            if self.sidebar_collapsed:
                btn.setFixedHeight(42)
                btn.setStyleSheet("text-align: center; padding: 8px 0;")
            else:
                btn.setFixedHeight(42)
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                btn.setStyleSheet("")

    def _toggle_chats_submenu(self):
        self.chats_expanded = not self.chats_expanded
        self.chats_submenu.setVisible(self.chats_expanded and not self.sidebar_collapsed)
        self.chats_caret_btn.setText("▾" if self.chats_expanded else "▸")

    def _register_page(self, key: str, page: QWidget) -> int:
        """Register a workspace and retain its actual stack index by stable key."""
        if key in self.page_indices:
            raise RuntimeError(f"Duplicate VICE workspace registration: {key}")
        index = self.stack.addWidget(page)
        self.page_indices[key] = index
        return index

    def _navigate(self, key: str):
        index = self.page_indices.get(key)
        if index is None:
            # Fail visibly instead of silently opening an unrelated workspace.
            QMessageBox.warning(self, "Workspace unavailable", f"The {key} workspace has not been registered.")
            return
        self.stack.setCurrentIndex(index)
        if key == "gfg":
            self._refresh_gfg_schedules()
            self._refresh_gfg_exports()
        elif key == "tools":
            self._refresh_tools_data()
        for k, btn in self.nav_buttons.items():
            if not btn.property("full_label"):
                btn.setProperty("full_label", btn.text())
            btn.setProperty("active", k == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _open_profile_menu(self):
        menu = QMenu(self)
        menu.addAction("Profile", lambda: self._navigate("profile"))
        menu.addAction("Personalization", lambda: self._navigate("personalization"))
        menu.addAction("Settings", lambda: self._navigate("settings"))
        menu.addSeparator()
        menu.addAction("Log out", self.close)
        menu.exec(self.profile_btn.mapToGlobal(self.profile_btn.rect().topLeft()))

    # =========================================================================
    # MODELS & SYSTEM VITALS
    # =========================================================================
    def _register_inference_worker(self, worker, *, on_completed=None, on_failed=None):
        """Route worker results through QObject slots so widget work runs on the GUI thread."""
        worker._ui_completed_callback = on_completed
        worker._ui_failed_callback = on_failed
        worker.dispatch_completed.connect(self._dispatch_inference_completed)
        worker.dispatch_failed.connect(self._dispatch_inference_failed)
        worker.finished.connect(self._on_inference_worker_finished)
        self._inference_workers.add(worker)
        return worker

    @Slot(object, str, str)
    def _dispatch_inference_completed(self, worker, reply, action_note):
        callback = getattr(worker, "_ui_completed_callback", None)
        worker._ui_completed_callback = None
        if callback is None:
            return
        try:
            callback(reply, action_note)
        except Exception as exc:
            self.statusBar().showMessage(
                f"Could not update the completed inference result: {type(exc).__name__}: {exc}",
                10000,
            )

    @Slot(object, str)
    def _dispatch_inference_failed(self, worker, error):
        callback = getattr(worker, "_ui_failed_callback", None)
        worker._ui_failed_callback = None
        if callback is None:
            return
        try:
            callback(error)
        except Exception as exc:
            self.statusBar().showMessage(
                f"Could not update the inference error state: {type(exc).__name__}: {exc}",
                10000,
            )

    @Slot()
    def _on_inference_worker_finished(self):
        worker = self.sender()
        if worker is None:
            return
        self._inference_workers.discard(worker)
        if self.active_inference is worker:
            self.active_inference = None
        try:
            worker.deleteLater()
        except RuntimeError:
            pass

    def _start_background_job(self, job_id: str, callback) -> bool:
        key = str(job_id)
        existing = self._background_workers.get(key)
        if existing is not None:
            if existing.isRunning():
                return False
            existing.deleteLater()
        worker = FunctionWorker(key, callback, self)
        worker.completed.connect(self._on_background_completed)
        worker.failed.connect(self._on_background_failed)
        worker.finished.connect(self._on_background_thread_finished)
        self._background_workers[key] = worker
        worker.start()
        return True

    def _on_background_thread_finished(self):
        worker = self.sender()
        if worker is None:
            return
        job_id = getattr(worker, "job_id", "")
        if self._background_workers.get(job_id) is not worker:
            if worker is not None:
                worker.deleteLater()
            return
        self._background_workers.pop(job_id, None)
        if job_id == "models":
            if not self._model_discovery_result_handled:
                self.model_status_lbl.setText("Model discovery stopped before completion.")
            self._model_discovery_pending = False
            self._model_discovery_result_handled = False
            controls_enabled = not self._model_switch_pending and not (self.active_inference and self.active_inference.isRunning())
            self.model_combo.setEnabled(controls_enabled)
            self.model_refresh_btn.setEnabled(controls_enabled)
            self.think_btn.setEnabled(controls_enabled)
        elif job_id == "switch_model":
            if self._model_switch_pending:
                worker_result = getattr(worker, "result", None)
                worker_error = getattr(worker, "error", None)
                if worker_error:
                    ok, message = False, f"Model selection failed safely: {worker_error}"
                elif isinstance(worker_result, tuple) and len(worker_result) == 2:
                    ok, message = worker_result
                else:
                    ok, message = False, "Model switch stopped before completion."
                if not ok:
                    self.think_mode = False
                    self.response_mode = "auto"
                    self.think_btn.setChecked(False)
                    self.model_combo.blockSignals(True)
                    index = self.model_combo.findText(self.ollama.active_model)
                    if index >= 0:
                        self.model_combo.setCurrentIndex(index)
                    self.model_combo.blockSignals(False)
                self.model_status_lbl.setText(str(message))
                self._model_switch_pending = False
                controls_enabled = not self._model_discovery_pending and not (self.active_inference and self.active_inference.isRunning())
                self.model_combo.setEnabled(controls_enabled)
                self.model_refresh_btn.setEnabled(controls_enabled)
                self.think_btn.setEnabled(controls_enabled)
        elif job_id == "apps":
            self.apps_rescan_btn.setEnabled(True)
        elif job_id == "diagnostics":
            self.diagnostics_run_btn.setEnabled(True)
        worker.deleteLater()

    def _on_background_completed(self, job_id: str, result):
        worker = self.sender()
        if worker is not None and self._background_workers.get(job_id) is not worker:
            return
        if job_id == "models":
            connected, models = result
            self.model_combo.blockSignals(True)
            self.model_combo.clear()
            self.model_combo.addItems(list(models or []))
            index = self.model_combo.findText(self.ollama.active_model)
            if index >= 0:
                self.model_combo.setCurrentIndex(index)
            self.model_combo.blockSignals(False)
            self.model_status_lbl.setText(
                "Local Ollama connected" if connected else "Ollama offline · existing model selection retained"
            )
            self._model_discovery_result_handled = True
        elif job_id == "apps":
            self.apps_list.clear()
            for app in result or []:
                status = "Installed" if app.get("installed") else "Not on host"
                item = QListWidgetItem(
                    f"{app.get('name', app.get('id', 'Application'))} "
                    f"({app.get('category', 'Application')}) · {status}"
                )
                item.setData(Qt.ItemDataRole.UserRole, app.get("id"))
                self.apps_list.addItem(item)
            self.apps_status_lbl.setText(
                f"Host scan completed · {len(result or [])} application entries found."
            )
        elif job_id == "diagnostics":
            results = list(result or [])
            report = format_diagnostics(results)
            self.diagnostics_output.setPlainText(report)
            required_failures = sum(item.get("status") == "NEEDS ATTENTION" for item in results)
            optional_missing = sum(item.get("status") == "OPTIONAL" for item in results)
            self.diagnostics_status.setText(
                f"Completed: {required_failures} required issue(s), "
                f"{optional_missing} optional capability/capabilities not ready. "
                "No report was uploaded."
            )
            self.diagnostics_copy_btn.setEnabled(bool(report))


    def _on_background_failed(self, job_id: str, error: str):
        worker = self.sender()
        if worker is not None and self._background_workers.get(job_id) is not worker:
            return
        if job_id == "models":
            self.model_status_lbl.setText(f"Local Ollama discovery failed: {error}")
            self._model_discovery_result_handled = True
        elif job_id == "apps":
            self.apps_status_lbl.setText(f"Application scan failed safely: {error}")
        elif job_id == "diagnostics":
            self.diagnostics_status.setText(f"Diagnostics failed safely: {error}")
            self.diagnostics_copy_btn.setEnabled(False)


    def _run_local_diagnostics(self):
        if self._start_background_job("diagnostics", run_diagnostics):
            self.diagnostics_run_btn.setEnabled(False)
            self.diagnostics_status.setText("Checking local VICE services in the background...")
            self.diagnostics_copy_btn.setEnabled(False)

    def _copy_diagnostics_report(self):
        report = self.diagnostics_output.toPlainText()
        if report:
            QApplication.clipboard().setText(report)
            self.diagnostics_status.setText("Local diagnostics report copied to clipboard.")

    def _refresh_models(self):
        if self._model_switch_pending or self._model_discovery_pending:
            return
        existing = self._background_workers.get("models")
        if existing is not None and existing.isRunning():
            return
        self._model_discovery_pending = True
        self._model_discovery_result_handled = False
        self.model_combo.setEnabled(False)
        self.think_btn.setEnabled(False)
        self.model_refresh_btn.setEnabled(False)
        self.model_status_lbl.setText("Checking local Ollama in the background…")
        if not self._start_background_job("models", lambda: OllamaManager().discover_models()):
            self._model_discovery_pending = False
            self._model_discovery_result_handled = False
            self.model_combo.setEnabled(True)
            self.think_btn.setEnabled(True)
            self.model_refresh_btn.setEnabled(True)

    def _on_model_changed(self, model_name: str):
        if not model_name or self._model_switch_pending or self._model_discovery_pending:
            return
        if self.active_inference and self.active_inference.isRunning():
            self.model_combo.blockSignals(True)
            index = self.model_combo.findText(self.ollama.active_model)
            if index >= 0:
                self.model_combo.setCurrentIndex(index)
            self.model_combo.blockSignals(False)
            self.model_status_lbl.setText("Finish the current response before switching models.")
            return
        self._model_switch_pending = True
        self.model_combo.setEnabled(False)
        self.model_refresh_btn.setEnabled(False)
        self.think_btn.setEnabled(False)
        self.model_status_lbl.setText("Verifying and switching the local model…")
        if not self._start_background_job(
            "switch_model", lambda: self.ollama.switch_model(model_name)
        ):
            self._model_switch_pending = False
            self.model_combo.setEnabled(True)
            self.model_refresh_btn.setEnabled(True)
            self.think_btn.setEnabled(True)

    def _on_vitals_failed(self, error: str):
        self.statusBar().showMessage(f"System vitals unavailable: {error}", 5000)

    def _update_vitals(self, v):
        self.cores_lbl.setText(f"{v['cpu_cores']} cores")
        self.ram_val.setText(f"{v['ram_percent']}%")
        self.ram_sub.setText(f"{v['ram_used_gb']} / {v['ram_total_gb']} GB")
        self.ram_bar.setValue(int(v["ram_percent"]))

        self.cpu_val.setText(f"{v['cpu_percent']}%")
        self.cpu_sub.setText(f"{v['cpu_cores']} logical cores")
        self.cpu_bar.setValue(int(v["cpu_percent"]))

        if v["gpu"]["available"]:
            self.gpu_val.setText(f"{v['gpu']['percent']}%")
            self.gpu_sub.setText(v["gpu"].get("name", "NVIDIA GPU"))
            self.gpu_bar.setValue(int(v["gpu"]["percent"]))
            self.vram_val.setText(f"{v['vram']['percent']}%")
            self.vram_sub.setText(f"{v['vram']['used_gb']} / {v['vram']['total_gb']} GB")
            self.vram_bar.setValue(int(v["vram"]["percent"]))
        else:
            self.gpu_val.setText("N/A")
            self.gpu_sub.setText("Unavailable")
            self.vram_val.setText("N/A")
            self.vram_sub.setText("Unavailable")

        self.net_dl_lbl.setText(f"↓ {_format_rate(v['download_bps'])}")
        self.net_ul_lbl.setText(f"↑ {_format_rate(v['upload_bps'])}")

    # =========================================================================
    # VOICE COMMANDS, MIC & TTS
    # =========================================================================
    def _on_tts_started(self):
        self.orb.set_orb_state("speaking")
        self.mute_btn.setVisible(True)
        self.voice_status_lbl.setText("Speaking response…")

    def _on_tts_finished(self):
        self.orb.set_orb_state("idle")
        self.mute_btn.setVisible(False)
        if not self.broker.stopped:
            self.voice_status_lbl.setText("Ready · Click orb or speak a command")

    def _toggle_think(self):
        self.think_mode = self.think_btn.isChecked()
        self.response_mode = "think" if self.think_mode else "auto"
        target = "qwen3:4b" if self.think_mode else "qwen3:4b-instruct-2507-q4_K_M"
        idx = self.model_combo.findText(target)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)

    def _cancel_microphone_handoff(self):
        self._microphone_handoff_generation += 1
        self._pending_microphone_target = None

    def _request_microphone_handoff(self, target):
        """Serialize wake-word, Voice and Chat dictation capture ownership."""
        self._microphone_handoff_generation += 1
        generation = self._microphone_handoff_generation
        self._pending_microphone_target = str(target)

        def continue_handoff():
            if generation != self._microphone_handoff_generation:
                return
            if self.broker.stopped:
                self._pending_microphone_target = None
                return
            if target != "wake" and self.wake_worker is not None and self.wake_worker.isRunning():
                self._request_wake_word_stop()
                QTimer.singleShot(80, self, continue_handoff)
                return
            if target != "voice" and self.speech_worker is not None and self.speech_worker.isRunning():
                self.speech_worker.stop()
                QTimer.singleShot(80, self, continue_handoff)
                return
            if target != "chat" and self.chat_speech_worker is not None and self.chat_speech_worker.isRunning():
                self.chat_speech_worker.stop()
                QTimer.singleShot(80, self, continue_handoff)
                return
            self._pending_microphone_target = None
            if target == "voice":
                self._start_voice_capture_now()
            elif target == "chat":
                self._start_chat_dictation_now()
            elif target == "wake":
                self._start_wake_word_now()

        QTimer.singleShot(0, self, continue_handoff)

    def _toggle_voice_mic(self):
        if self.broker.stopped:
            return
        if self.speech_worker and self.speech_worker.isRunning():
            self._cancel_microphone_handoff()
            self.speech_worker.stop()
            self.mic_analyzer.stop()
            icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
            self.voice_mic_btn.setIcon(make_mic_icon(icon_col, False))
            return
        self._request_microphone_handoff("voice")

    def _start_voice_capture_now(self):
        self.orb.set_orb_state("listening")
        self.voice_status_lbl.setText("Listening to microphone input…")
        self.voice_mic_btn.setIcon(make_mic_icon(self.theme_cfg["accent"], True))
        self.mic_analyzer.start()
        self.speech_worker = SpeechCaptureWorker()
        self.speech_worker.transcribed.connect(self._execute_voice_command)
        self.speech_worker.error.connect(self._on_speech_capture_error)
        self.speech_worker.finished_listening.connect(self._on_speech_capture_done)
        self.speech_worker.start()

    @Slot(str)
    def _on_speech_capture_error(self, message):
        self.voice_status_lbl.setText(str(message))

    def _on_speech_capture_done(self):
        self.mic_analyzer.stop()
        self.orb.set_orb_state("idle")
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.voice_mic_btn.setIcon(make_mic_icon(icon_col, False))

    def _send_voice_command(self):
        text = self.voice_input.text().strip()
        if not text:
            return
        if self.broker.stopped:
            self.statusBar().showMessage("Actions are paused. Resume VICE before sending a request.", 6000)
            return
        if self._model_switch_pending:
            self.statusBar().showMessage("VICE is finishing a local model switch. Your voice request has been kept.", 6000)
            return
        if self.active_inference and self.active_inference.isRunning():
            self.statusBar().showMessage("VICE is still working. Your voice request has been kept.", 6000)
            return
        self.voice_input.clear()
        self._execute_voice_command(text)

    def _preserve_voice_request(self, text: str):
        """Keep a recognized utterance visible when VICE cannot accept it yet."""
        pending = self.voice_input.text().strip()
        recognized = str(text or "").strip()
        if recognized:
            self.voice_input.setText(
                f"{pending} ; {recognized}" if pending and pending != recognized else recognized
            )
            self.voice_input.setFocus()

    def _runtime_worker_status(self, attribute):
        worker = getattr(self, attribute, None)
        if worker is None:
            return "not initialized"
        try:
            return "running" if worker.isRunning() else "stopped"
        except RuntimeError:
            return "unavailable"

    def _runtime_capability_facts(self):
        """Snapshot non-secret readiness facts on the UI thread before inference."""
        try:
            reminder_status = "available (local SQLite)"
            get_reminders()
            get_recurring_reminders()
        except Exception:
            reminder_status = "unavailable"
        return build_runtime_capability_facts(
            model=str(getattr(self.ollama, "active_model", "unknown")),
            actions_paused=bool(self.broker.stopped),
            browser_status=self._runtime_worker_status("browser_worker"),
            document_status=self._runtime_worker_status("document_worker"),
            gfg_status=self._runtime_worker_status("gfg_worker"),
            reminders_status=reminder_status,
            notifications_enabled=bool(getattr(self, "reminder_notifications_enabled", False)),
            gfg_auto_join_enabled=bool(getattr(self, "gfg_auto_join_enabled", False)),
            gfg_audio_enabled=bool(getattr(self, "gfg_audio_enabled", False)),
        )

    def _execute_voice_command(self, text: str):
        if self._handle_task_control_request(text, "voice"):
            return
        if self.broker.stopped:
            self._preserve_voice_request(text)
            self.statusBar().showMessage(
                "Actions are paused. Your recognized voice request has been preserved in the Voice input field; resume VICE and send it when ready.",
                8000,
            )
            return
        if self._model_switch_pending:
            self._preserve_voice_request(text)
            self.statusBar().showMessage(
                "VICE is switching its local model. Your recognized voice request has been preserved in the Voice input field.",
                8000,
            )
            return
        if self.active_inference and self.active_inference.isRunning():
            self._preserve_voice_request(text)
            self.statusBar().showMessage(
                "VICE is still working. Your recognized voice request has been preserved in the Voice input field; review and send it when ready.",
                8000,
            )
            return
        chat_obj = next((item for item in self.chats if item["id"] == self.active_chat_id), None)
        if chat_obj is None:
            self.statusBar().showMessage("No active conversation is available.", 6000)
            return
        if not chat_obj["messages"]:
            chat_obj["title"] = str(text)[:34]
            rename_chat(chat_obj["id"], chat_obj["title"])
            self._render_recent_chats()
        append_chat_message(chat_obj["id"], "user", text)
        chat_obj["messages"].append({"role": "user", "content": text})
        request_generation = self._request_generation
        self.orb.set_compact(True)
        self.orb.set_orb_state("thinking")
        self.voice_top_spacer.setVisible(False)
        self.voice_bottom_spacer.setVisible(False)
        self.voice_scroll.setVisible(True)
        self.return_idle_btn.setVisible(True)
        self._add_bubble(self.voice_stream_lay, "user", text, "You")
        self._active_stream_label = self._add_bubble(self.voice_stream_lay, "assistant", "", "VICE")
        self._active_generation_cancel = threading.Event()
        cancel_event = self._active_generation_cancel
        self._set_generation_controls(True)
        self.voice_status_lbl.setText("Deep reasoning active…" if self.think_mode else "Responding…")
        runtime_facts = self._runtime_capability_facts()

        def _work(on_chunk):
            return self.broker.process_request(
                text,
                self.ollama,
                chat_obj["messages"],
                conversation_id=chat_obj["id"],
                mode=self.response_mode,
                on_chunk=on_chunk,
                cancel_event=cancel_event,
                runtime_facts=runtime_facts,
            )

        worker = InferenceWorker(
            _work, self, generation=request_generation, cancel_event=cancel_event
        )
        worker.streamed.connect(self._on_stream_chunk)
        worker.mode_changed.connect(self._sync_mode_ui)
        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=lambda reply, note: (
                self._finish_voice_request(text, reply, note, chat_obj)
                if request_generation == self._request_generation
                else self._record_request_action_result(
                    chat_obj, "voice", "This request was cancelled by Emergency Stop. No action was taken."
                )
            ),
            on_failed=lambda error: self._handle_request_worker_failure(
                chat_obj, "voice", request_generation, error
            ),
        )
        worker.start()

    def _activate_desktop_mode(self, mode_id: str):
        if self.broker.stopped:
            return
        resolved_mode, summary = self.broker.activate_mode(mode_id)
        self._sync_mode_ui(resolved_mode)
        self.voice_status_lbl.setText(summary)

    def _sync_mode_ui(self, mode_id: str):
        for mid, btn in self.mode_buttons.items():
            btn.setProperty("active", mid == mode_id)
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        is_standard = mode_id == "standard"
        self.mode_deck.setVisible(not is_standard)
        self.gaming_panel.setVisible(mode_id == "gaming")
        self.work_panel.setVisible(mode_id == "work")
        self.study_panel.setVisible(mode_id == "study")
        self.relax_panel.setVisible(mode_id == "relax")

        if not is_standard:
            self.orb.set_compact(True)
            self.voice_top_spacer.setVisible(False)
            self.voice_bottom_spacer.setVisible(False)
        elif not self.voice_scroll.isVisible():
            self.orb.set_compact(False)
            self.voice_top_spacer.setVisible(True)
            self.voice_bottom_spacer.setVisible(True)

        if mode_id == "gaming":
            self.mode_deck_title.setText("Gaming Mode")
            self.mode_deck_sub.setText(f"Power: {self.broker.power_profile} · Say 'open <game>'")
            self._populate_games_list()
        elif mode_id == "work":
            self.mode_deck_title.setText("Work Mode · 50 / 50 Split Screen")
            self.mode_deck_sub.setText("ChatGPT + VS Code")
        elif mode_id == "study":
            self.mode_deck_title.setText("Study Mode · Focus Mode ON")
            self.mode_deck_sub.setText("Notifications muted")
            self.study_seconds = 25 * 60
            self.study_running = True
            self.study_toggle_btn.setText("Pause Timer")
            self.study_timer_lbl.setText("25:00")
            self.study_qtimer.start(1000)
        elif mode_id == "coding":
            self.mode_deck_title.setText("Coding Mode")
            self.mode_deck_sub.setText("Think reasoning & Focus Mode active")
            if not self.think_btn.isChecked():
                self.think_btn.setChecked(True)
                self._toggle_think()
        elif mode_id == "relax":
            self.mode_deck_title.setText("Relax & Media Mode")
            self.mode_deck_sub.setText(f"Power: {self.broker.power_profile}")
        else:
            self.study_qtimer.stop()
            self.study_running = False

    def _populate_games_list(self):
        self.games_list.clear()
        games = self.broker.discover_games()
        if not games:
            self.games_list.addItem("No Steam/Epic games detected yet · Click '+ Add Game' to add any .exe")
            return
        for g in games:
            item = QListWidgetItem(f"{g['name']} ({g.get('source', 'PC')})")
            item.setData(Qt.ItemDataRole.UserRole, g["id"])
            self.games_list.addItem(item)

    def _add_custom_game_dialog(self):
        name, ok1 = QInputDialog.getText(self, "Add Game", "Game title:")
        if not ok1 or not name.strip():
            return
        cmd, ok2 = QInputDialog.getText(
            self, "Add Game", "Executable path or launch URI (e.g. C:\\Games\\game.exe or steam://rungameid/...):"
        )
        if ok2 and cmd.strip():
            self.broker.add_custom_game(name.strip(), cmd.strip())
            self._populate_games_list()

    def _launch_selected_game(self):
        item = self.games_list.currentItem()
        if item and item.data(Qt.ItemDataRole.UserRole):
            self._launch_game_by_id(item.data(Qt.ItemDataRole.UserRole))

    def _launch_game_by_id(self, game_id: str):
        game = next((g for g in self.broker.discover_games() if str(g.get("id")) == str(game_id)), None)
        if not game:
            QMessageBox.information(self, "Gaming Mode", "Saved game was not found.")
            return
        answer = QMessageBox.question(self, "Approve game launch", f"Allow VICE to launch {game.get('name', 'this game')}?", QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self.broker.launch_game(game_id, approved=True)
        self.voice_status_lbl.setText(msg)
        if not ok:
            QMessageBox.information(self, "Gaming Mode", msg)

    def _run_media_control(self, action):
        ok, message = self.broker.media_or_volume(action)
        self.voice_status_lbl.setText(message)
        if not ok:
            self.statusBar().showMessage(message, 7000)

    def _toggle_study_timer(self):
        self.study_running = not self.study_running
        if self.study_running:
            self.study_qtimer.start(1000)
            self.study_toggle_btn.setText("Pause Timer")
        else:
            self.study_qtimer.stop()
            self.study_toggle_btn.setText("Resume Timer")

    def _tick_study_timer(self):
        if self.study_seconds > 0:
            self.study_seconds -= 1
        m, s = divmod(self.study_seconds, 60)
        self.study_timer_lbl.setText(f"{m:02d}:{s:02d}")

    def _apply_voice_command_note(self, action_note: str):
        note = str(action_note or "")
        if note == "OPEN_SETTINGS":
            self._navigate("settings")
        elif note.startswith("VOICE_MODE:"):
            mode = note.split(":", 1)[1].strip().lower()
            if mode in {"quick", "auto", "think"}:
                self.response_mode = mode
                self.think_mode = mode == "think"
                self.think_btn.setChecked(self.think_mode)
                if mode == "think":
                    target = "qwen3:4b"
                elif mode == "quick":
                    target = str(load_config().get("fast_model", self.ollama.active_model))
                else:
                    target = "qwen3:4b-instruct-2507-q4_K_M"
                index = self.model_combo.findText(target)
                if index >= 0:
                    self.model_combo.setCurrentIndex(index)
        elif note == "VOICE_SETTINGS_CHANGED":
            try:
                self.tts.reload_from_config()
            except Exception as exc:
                self.statusBar().showMessage(
                    f"Voice preference saved, but the speech engine could not reload: {type(exc).__name__}: {exc}",
                    8000,
                )

    def _on_voice_done(self, prompt: str, reply: str, action_note: str, chat_obj=None):
        self._apply_voice_command_note(action_note)
        if self._active_stream_label is not None:
            self._active_stream_label.setText(reply)
            self._active_stream_label = None
        else:
            self._add_bubble(self.voice_stream_lay, "assistant", reply, "VICE")
        chat_available = chat_obj is None or self._chat_still_exists(chat_obj)
        if chat_obj is not None and chat_available:
            try:
                append_chat_message(chat_obj["id"], "assistant", reply)
                chat_obj["messages"].append({"role": "assistant", "content": reply})
            except Exception as exc:
                chat_available = False
                self.statusBar().showMessage(
                    f"Could not save the voice response to its original chat: {type(exc).__name__}: {exc}",
                    10000,
                )
        elif chat_obj is not None:
            self.statusBar().showMessage(
                "The original chat no longer exists; the voice response was not saved.",
                8000,
            )
        if action_note == "Reminder saved":
            self._refresh_reminder_lists()
        meta = f"VICE · {getattr(self.ollama, 'last_response_model', self.ollama.active_model)}"
        if action_note:
            meta += f" · {action_note}"
        QTimer.singleShot(40, self, lambda: self.voice_scroll.verticalScrollBar().setValue(self.voice_scroll.verticalScrollBar().maximum()))
        self.voice_status_lbl.setText("Ready · Click orb or speak a command")
        if self.personalization_cfg.get("auto_speak", True):
            self.tts.speak(reply, float(self.personalization_cfg.get("rate", 1.0)))
        if chat_available and str(action_note).startswith("APP_LAUNCH:"):
            self._confirm_app_launch(str(action_note).split(":", 1)[1], chat_obj, "voice")
        elif chat_available and str(action_note).startswith("TASK_PLAN:"):
            self._show_task_plan_approvals(str(action_note).split(":", 1)[1], chat_obj, "voice")

    def _on_voice_error(self, err: str):
        self._set_generation_controls(False)
        self._active_generation_cancel = None
        if self._active_stream_label is not None:
            self._active_stream_label.setText(f"Error: {err}")
            self._active_stream_label = None
        else:
            self._add_bubble(self.voice_stream_lay, "assistant", f"Error: {err}", "System")
        self.orb.set_orb_state("idle")
        self.voice_status_lbl.setText("Ready")

    def _reset_voice_to_idle(self):
        self.tts.stop()
        self._active_stream_label = None
        self._clear_layout(self.voice_stream_lay)
        self.voice_scroll.setVisible(False)
        self.return_idle_btn.setVisible(False)
        is_std = self.broker.active_mode == "standard"
        self.voice_top_spacer.setVisible(is_std)
        self.voice_bottom_spacer.setVisible(is_std)
        self.orb.set_compact(not is_std)
        self.orb.set_orb_state("idle")

    # =========================================================================
    # SHARED CONVERSATION HISTORY (CHAT + VOICE)
    # =========================================================================
    def _render_recent_chats(self):
        self.recent_list.clear()
        for c in self.chats:
            item = QListWidgetItem(c["title"])
            item.setData(Qt.ItemDataRole.UserRole, c["id"])
            item.setSizeHint(QSize(0, 62))
            self.recent_list.addItem(item)

    def _show_chat_context_menu(self, pos):
        item = self.recent_list.itemAt(pos)
        if item is None:
            return
        self.recent_list.setCurrentItem(item)
        self.active_chat_id = item.data(Qt.ItemDataRole.UserRole)
        menu = QMenu(self)
        rename_action = menu.addAction("Rename Chat")
        delete_action = menu.addAction("Delete Chat")
        chosen = menu.exec(self.recent_list.viewport().mapToGlobal(pos))
        if chosen == rename_action:
            self._rename_active_chat()
        elif chosen == delete_action:
            self._delete_active_chat()

    def _on_recent_clicked(self, item: QListWidgetItem):
        self.active_chat_id = item.data(Qt.ItemDataRole.UserRole)
        self._load_active_chat()
        self._navigate("chats")

    def _create_new_chat(self):
        new_id = create_chat()
        new_c = {"id": str(new_id), "title": "New chat", "messages": []}
        self.chats.insert(0, new_c)
        self.active_chat_id = new_c["id"]
        self._render_recent_chats()
        self._load_active_chat()
        self._navigate("chats")

    def _rename_active_chat(self):
        c = next((x for x in self.chats if x["id"] == self.active_chat_id), None)
        if not c:
            return
        name, ok = QInputDialog.getText(self, "Rename Chat", "Conversation title:", text=c["title"])
        if ok and name.strip():
            if rename_chat(c["id"], name.strip()):
                c["title"] = name.strip()
            self._render_recent_chats()
            self._load_active_chat()

    def _delete_active_chat(self):
        if self._inference_workers:
            self.statusBar().showMessage(
                "Wait for the active VICE response or stop it before deleting a chat.",
                8000,
            )
            return
        delete_chat(self.active_chat_id)
        self.chats = load_chats()
        if not self.chats:
            new_id = create_chat()
            self.chats = [{"id": str(new_id), "title": "New chat", "messages": []}]
        self.active_chat_id = self.chats[0]["id"]
        self._render_recent_chats()
        self._load_active_chat()

    def _load_active_chat(self):
        c = next((x for x in self.chats if x["id"] == self.active_chat_id), None)
        self._active_stream_label = None
        self._clear_layout(self.chat_stream_lay)
        if not c:
            return
        self.chat_title_lbl.setText(c["title"])
        self.chat_meta_lbl.setText(f"{self.ollama.active_model} · {len(c['messages'])} messages")
        for m in c["messages"]:
            who = "You" if m["role"] == "user" else "VICE"
            self._add_bubble(self.chat_stream_lay, m["role"], m["content"], who)
        QTimer.singleShot(40, self, lambda: self.chat_scroll.verticalScrollBar().setValue(self.chat_scroll.verticalScrollBar().maximum()))

    def _toggle_chat_mic(self):
        """Dictate into the chat composer without sending before user review."""
        worker = self.chat_speech_worker
        if worker is not None and worker.isRunning():
            self._cancel_microphone_handoff()
            worker.stop()
            self.chat_mic_btn.setToolTip("Stopping dictation…")
            self.chat_mic_btn.setEnabled(False)
            return
        if self.broker.stopped:
            return
        self._request_microphone_handoff("chat")

    def _start_chat_dictation_now(self):
        worker = SpeechCaptureWorker(parent=self)
        self.chat_speech_worker = worker
        self.chat_mic_btn.setIcon(make_mic_icon(self.theme_cfg["accent"], True))
        self.chat_mic_btn.setToolTip("Listening… click to stop")
        worker.transcribed.connect(self._on_chat_dictation)
        worker.error.connect(self._on_chat_dictation_error)
        worker.finished_listening.connect(self._on_chat_dictation_done)
        worker.start()

    def _on_chat_dictation(self, text):
        value = str(text or "").strip()
        if value:
            current = self.chat_input.text().strip()
            self.chat_input.setText((current + " " + value).strip())
            self.chat_input.setFocus()

    @Slot(str)
    def _on_chat_dictation_error(self, message):
        self.statusBar().showMessage(f"Dictation: {message}", 8000)

    def _on_chat_dictation_done(self):
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.chat_mic_btn.setIcon(make_mic_icon(icon_col, False))
        self.chat_mic_btn.setToolTip("Dictate a message")
        self.chat_mic_btn.setEnabled(True)

    def _handle_task_control_request(self, text: str, surface: str) -> bool:
        """Handle narrow task follow-ups before busy-input guards."""
        from vice.internal_commands import parse_task_control
        command = parse_task_control(text)
        if command is None:
            return False
        if command.action == "stop_current":
            active = bool(self.active_inference and self.active_inference.isRunning())
            if active:
                self._stop_generation()
                task_cancel = getattr(self, "_active_task_cancel_event", None)
                if task_cancel is not None:
                    task_cancel.set()
                message = (
                    "Cancellation requested. The active response/task will stop at its next safe checkpoint; "
                    "completed side effects are not automatically undone."
                )
            else:
                message = "No active response is currently running."
            self.statusBar().showMessage(message, 7000)
            self.voice_status_lbl.setText(message)
            return True
        if command.action == "dismiss_pending":
            active = bool(self.active_inference and self.active_inference.isRunning())
            if active:
                self._stop_generation()
                task_cancel = getattr(self, "_active_task_cancel_event", None)
                if task_cancel is not None:
                    task_cancel.set()
            try:
                rejected = self.broker.cancel_pending_actions()
            except Exception as exc:
                rejected = 0
                self.statusBar().showMessage(
                    f"Could not clear pending approvals: {type(exc).__name__}: {exc}", 8000
                )
                return True
            message = (
                f"Cancelled the active response and rejected {rejected} pending action approval(s). "
                "No pending action was executed."
                if active or rejected else "Nothing was running or awaiting approval."
            )
            self.statusBar().showMessage(message, 8000)
            self.voice_status_lbl.setText(message)
            return True
        if command.action == "repeat_last":
            if self.active_inference and self.active_inference.isRunning():
                self.statusBar().showMessage(
                    "VICE is still working. Stop or wait for the current request before repeating it.",
                    7000,
                )
                return True
            chat_obj = next((item for item in self.chats if item["id"] == self.active_chat_id), None)
            previous = next(
                (str(item.get("content", "")).strip()
                 for item in reversed((chat_obj or {}).get("messages", []))
                 if item.get("role") == "user" and str(item.get("content", "")).strip()
                 and parse_task_control(str(item.get("content", ""))) is None),
                "",
            )
            if not previous:
                self.statusBar().showMessage("There is no previous request to repeat.", 6000)
                return True
            self.statusBar().showMessage(
                "Repeating the previous request. Any computer action will require fresh approval.", 7000
            )
            if surface == "voice":
                self._execute_voice_command(previous)
            else:
                self.chat_input.setText(previous)
                self._send_chat_message()
            return True
        if command.action == "undo":
            message = (
                "I won't guess what should be undone. Specify the exact app or file; "
                "any supported undo shortcut will be shown for approval first."
            )
            self.statusBar().showMessage(message, 9000)
            self.voice_status_lbl.setText(message)
            return True
        return False

    def _send_chat_message(self):
        text = self.chat_input.text().strip()
        if not text:
            return
        if self._handle_task_control_request(text, "chat"):
            self.chat_input.clear()
            return
        if self.broker.stopped:
            self.statusBar().showMessage("Actions are paused. Resume VICE before sending a request.", 6000)
            return
        if self._model_switch_pending:
            self.statusBar().showMessage("VICE is finishing a local model switch. Your chat message has been kept.", 6000)
            return
        if self.active_inference and self.active_inference.isRunning():
            self.statusBar().showMessage("VICE is still working. Your chat message has been kept.", 6000)
            return
        c = next((x for x in self.chats if x["id"] == self.active_chat_id), None)
        if not c:
            return
        self.chat_input.clear()
        if not c["messages"]:
            c["title"] = text[:34]
            rename_chat(c["id"], c["title"])
            self._render_recent_chats()
        append_chat_message(c["id"], "user", text)
        c["messages"].append({"role": "user", "content": text})
        request_generation = self._request_generation
        self._load_active_chat()
        self._active_stream_label = self._add_bubble(self.chat_stream_lay, "assistant", "", "VICE")
        self._active_generation_cancel = threading.Event()
        cancel_event = self._active_generation_cancel
        self._set_generation_controls(True)
        runtime_facts = self._runtime_capability_facts()

        def _work(on_chunk):
            return self.broker.process_request(
                text,
                self.ollama,
                c["messages"],
                conversation_id=c["id"],
                mode=self.response_mode,
                on_chunk=on_chunk,
                cancel_event=cancel_event,
                runtime_facts=runtime_facts,
            )

        worker = InferenceWorker(
            _work, self, generation=request_generation, cancel_event=cancel_event
        )
        worker.streamed.connect(self._on_stream_chunk)
        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=lambda reply, note: (
                self._finish_chat_request(c, reply, note)
                if request_generation == self._request_generation
                else self._record_request_action_result(
                    c, "chat", "This request was cancelled by Emergency Stop. No action was taken."
                )
            ),
            on_failed=lambda error: self._handle_request_worker_failure(
                c, "chat", request_generation, error
            ),
        )
        worker.start()

    def _finish_chat_request(self, chat_obj: Dict, reply: str, action_note: str = ""):
        self._set_generation_controls(False)
        self._active_generation_cancel = None
        self._active_stream_label = None
        self._on_chat_reply(chat_obj, reply, action_note)

    def _finish_voice_request(self, prompt: str, reply: str, action_note: str, chat_obj=None):
        self._set_generation_controls(False)
        self._active_generation_cancel = None
        self._on_voice_done(prompt, reply, action_note, chat_obj)

    def _chat_still_exists(self, chat_obj):
        chat_id = str((chat_obj or {}).get("id", ""))
        return bool(chat_id) and any(str(item.get("id", "")) == chat_id for item in self.chats)

    def _on_chat_reply(self, chat_obj: Dict, reply: str, action_note: str = ""):
        self._apply_voice_command_note(action_note)
        self._active_stream_label = None
        if not self._chat_still_exists(chat_obj):
            self.statusBar().showMessage(
                "The original chat no longer exists; the response and its proposed actions were discarded.",
                8000,
            )
            return
        try:
            append_chat_message(chat_obj["id"], "assistant", reply)
            chat_obj["messages"].append({"role": "assistant", "content": reply})
        except Exception as exc:
            self.statusBar().showMessage(
                f"Could not save the response to its original chat: {type(exc).__name__}: {exc}",
                10000,
            )
            return
        if action_note == "Reminder saved":
            self.reminders = get_reminders()
            self._render_reminders()
        if self.active_chat_id == chat_obj["id"]:
            self._load_active_chat()
        if str(action_note).startswith("APP_LAUNCH:"):
            self._confirm_app_launch(str(action_note).split(":", 1)[1], chat_obj, "chat")
        elif str(action_note).startswith("TASK_PLAN:"):
            self._show_task_plan_approvals(str(action_note).split(":", 1)[1], chat_obj, "chat")

    def _handle_request_worker_failure(self, chat_obj: Dict, surface: str, generation: int, error: str):
        if generation == self._request_generation:
            self._set_generation_controls(False)
            self._active_generation_cancel = None
            self._active_stream_label = None
        if generation != self._request_generation:
            self._record_request_action_result(
                chat_obj, surface, "This request was cancelled by Emergency Stop. No action was taken."
            )
            return
        if surface == "voice":
            self._on_voice_error(error)
        elif self._active_stream_label is not None:
            self._active_stream_label.setText(f"Error: {error}")
            self._active_stream_label = None
        else:
            self._add_bubble(self.chat_stream_lay, "assistant", f"Error: {error}", "System")

    def _show_task_plan_approvals(self, payload: str, chat_obj: Dict, surface: str):
        try:
            plan = json.loads(payload)
        except Exception:
            self._record_request_action_result(
                chat_obj, surface, "VICE could not read the proposed task plan. No action was taken."
            )
            return
        if not isinstance(plan, list) or not plan or any(not isinstance(item, dict) for item in plan):
            self._record_request_action_result(
                chat_obj, surface, "VICE received an invalid task plan. No action was taken."
            )
            return
        self._confirm_task_plan(plan, chat_obj, surface)

    def _confirm_task_plan(self, plan: List[Dict], chat_obj: Dict, surface: str):
        action_ids = [str(item.get("action_id", "")) for item in plan]
        if any(not item for item in action_ids):
            self.broker.reject_task_plan(action_ids)
            self._record_request_action_result(
                chat_obj, surface, "The task plan was missing an approval token. No action was taken."
            )
            return
        from vice.permission_policy import task_plan_requires_per_step_approval
        operations = [str(item.get("operation") or "") for item in plan]
        if not task_plan_requires_per_step_approval(operations):
            if self.broker.stopped:
                self.broker.reject_task_plan(action_ids)
                self._record_request_action_result(
                    chat_obj, surface, "Emergency Stop is active. The task plan was cancelled."
                )
                return
            previews = []
            for index, item in enumerate(plan, start=1):
                preview = str(item.get("preview") or item.get("target") or item.get("operation") or "Requested action")
                remaining = item.get("expires_in_seconds")
                expiry = f" (expires in about {int(remaining)}s)" if remaining else ""
                previews.append(f"{index}. {preview}{expiry}")
            answer = QMessageBox.question(
                self,
                "Approve task plan",
                "Review the complete low-impact task plan below. Nothing will execute "
                "unless you approve the entire plan:\n\n" + "\n".join(previews),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.broker.reject_task_plan(action_ids)
                self._record_request_action_result(
                    chat_obj, surface, "Task plan declined. No plan steps were executed."
                )
                return
        else:
            for index, item in enumerate(plan):
                if self.broker.stopped:
                    self.broker.reject_task_plan(action_ids)
                    self._record_request_action_result(
                        chat_obj, surface, "Emergency Stop is active. The task plan was cancelled."
                    )
                    return
                preview = str(item.get("preview") or item.get("target") or item.get("operation") or "Requested action")
                remaining = item.get("expires_in_seconds")
                expiry = f"\n\nThis proposal expires in about {int(remaining)} seconds." if remaining else ""
                answer = QMessageBox.question(
                    self,
                    f"Approve task step {index + 1} of {len(plan)}",
                    f"{preview}\n\nApprove this exact one-use action as part of the plan? "
                    "Nothing will execute until every step has been approved."
                    + expiry,
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    self.broker.reject_task_plan(action_ids)
                    self._record_request_action_result(
                        chat_obj, surface,
                        f"Task plan cancelled at step {index + 1}. No plan steps were executed.",
                    )
                    return

        if self.broker.stopped:
            self.broker.reject_task_plan(action_ids)
            self._record_request_action_result(
                chat_obj, surface, "Emergency Stop is active. The task plan was cancelled."
            )
            return

        task_cancel_event = threading.Event()
        self._active_task_cancel_event = task_cancel_event

        def _work():
            return self.broker.execute_task_plan(
                action_ids, ollama=self.ollama, cancel_event=task_cancel_event
            ), "Task plan execution finished"

        emergency_cancel_event = self._emergency_stop_coordinator.snapshot().event
        worker = InferenceWorker(_work, self, cancel_event=emergency_cancel_event)

        def _task_completed(result, note):
            self._active_task_cancel_event = None
            self._record_request_action_result(chat_obj, surface, result)

        def _task_failed(error):
            self._active_task_cancel_event = None
            self._record_request_action_result(
                chat_obj, surface,
                "Task plan cancelled by VICE Emergency Stop."
                if self.broker.stopped else f"Task plan stopped with an error: {error}"
            )

        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=_task_completed,
            on_failed=_task_failed,
        )
        worker.start()

    def _confirm_app_launch(self, app_name: str, chat_obj: Dict, surface: str):
        target = str(app_name or "").strip()
        if not target or self.broker.stopped:
            self.statusBar().showMessage("Application launch was not started; VICE is paused.", 6000)
            return
        latest_user_request = ""
        if isinstance(chat_obj, dict):
            for message in reversed(chat_obj.get("messages") or []):
                if isinstance(message, dict) and message.get("role") == "user":
                    latest_user_request = str(message.get("content") or "")
                    break
        from vice.permission_policy import requires_confirmation_for_request
        if requires_confirmation_for_request(latest_user_request, "open_app", target):
            answer = QMessageBox.question(
                self,
                "Approve application launch",
                f"VICE matched '{target}' to an installed application.\n\n"
                "Allow this one-use launch request?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                self._record_request_action_result(
                    chat_obj, surface, f"Launch of {target} was declined. No action was taken."
                )
                return

        def _work():
            ok, message = self.broker.launch_app(target, approved=True)
            return str(message), ("Launch request accepted" if ok else "Launch blocked")

        cancel_event = self._emergency_stop_coordinator.snapshot().event
        worker = InferenceWorker(_work, self, cancel_event=cancel_event)
        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=lambda result, note: self._record_request_action_result(
                chat_obj, surface, result
            ),
            on_failed=lambda error: self._record_request_action_result(
                chat_obj, surface,
                "Application launch cancelled by VICE Emergency Stop."
                if self.broker.stopped else f"VICE could not complete the launch request: {error}"
            ),
        )
        worker.start()

    def _record_request_action_result(self, chat_obj: Dict, surface: str, result: str):
        value = str(result or "No result was returned.")
        try:
            append_chat_message(chat_obj["id"], "assistant", value)
            chat_obj["messages"].append({"role": "assistant", "content": value})
        except Exception:
            pass
        if surface == "voice":
            self._add_bubble(self.voice_stream_lay, "assistant", value, "VICE · Action result")
        elif self.active_chat_id == chat_obj.get("id"):
            self._load_active_chat()
        self.statusBar().showMessage(value, 10000)

    # =========================================================================
    # WAKE WORD, EMERGENCY STOP, APPS & REMINDERS
    # =========================================================================
    def _set_wake_button_state(self, enabled):
        enabled = bool(enabled)
        self.wake_btn.setText("Enable Wake Word · VICE   ON" if enabled else "Enable Wake Word · VICE   OFF")
        self.wake_btn.setObjectName("WakeOn" if enabled else "WakeOff")
        self.wake_btn.style().unpolish(self.wake_btn)
        self.wake_btn.style().polish(self.wake_btn)

    def _toggle_wake_word(self):
        # A listener can fail and exit while the button still says ON. Treat the
        # displayed state as authoritative so the user can always switch it OFF.
        if self.wake_btn.objectName() == "WakeOn" or (self.wake_worker and self.wake_worker.isRunning()):
            self._cancel_microphone_handoff()
            self._request_wake_word_stop()
            return
        if self.broker.stopped:
            return
        self._request_microphone_handoff("wake")

    def _start_wake_word_now(self):
        worker = WakeWordWorker(self)
        self.wake_worker = worker
        worker.wake_detected.connect(self._on_wakeword_detected)
        worker.status_error.connect(self._on_wakeword_status)
        worker.finished.connect(self._on_wakeword_worker_finished)
        self._set_wake_button_state(True)
        worker.start()

    def _on_wakeword_status(self, message):
        self.voice_status_lbl.setText(str(message))

    @Slot()
    def _on_wakeword_worker_finished(self, worker=None):
        worker = worker or self.sender()
        if self.wake_worker is worker and self.wake_btn.objectName() == "WakeOn":
            self.wake_worker = None
            self._set_wake_button_state(False)

    def _request_wake_word_stop(self):
        worker = self.wake_worker
        if worker is None or not worker.isRunning():
            self.wake_worker = None
            self._set_wake_button_state(False)
            self.wake_btn.setEnabled(True)
            return
        worker.stop()
        self.wake_btn.setEnabled(False)
        self.voice_status_lbl.setText("Stopping wake-word listener and releasing the Windows microphone…")
        def finalize():
            if worker.isRunning():
                QTimer.singleShot(80, self, finalize)
                return
            if self.wake_worker is worker:
                self.wake_worker = None
                self.wake_btn.setEnabled(True)
                self._set_wake_button_state(False)
        QTimer.singleShot(80, self, finalize)

    def _on_wakeword_detected(self, command):
        worker = self.wake_worker
        if worker is not None:
            worker.stop()
        self._navigate("voice")
        handoff_generation = self._microphone_handoff_generation

        def after_release():
            if handoff_generation != self._microphone_handoff_generation:
                return
            if worker is not None and worker.isRunning():
                QTimer.singleShot(80, self, after_release)
                return
            if self.wake_worker is worker:
                self.wake_worker = None
                self.wake_btn.setEnabled(True)
                self._set_wake_button_state(False)
            if command:
                self._execute_voice_command(command)
            else:
                self._toggle_voice_mic()
        QTimer.singleShot(100, self, after_release)

    @staticmethod
    def _stop_capture_worker(worker, timeout_ms=4000):
        """Cancel a capture worker and wait for its Core Audio stream to close."""
        if worker is None:
            return True
        try:
            if worker.isRunning():
                worker.stop()
                return bool(worker.wait(timeout_ms))
            return True
        except RuntimeError:
            # Qt may already have deleted a worker after its finished signal.
            return True

    def _emergency_stop(self):
        self._cancel_microphone_handoff()
        self._stop_generation()
        self._request_generation += 1
        self._set_generation_controls(False)
        if self._active_stream_label is not None:
            self._active_stream_label.setText("Generation cancelled by Emergency Stop.")
            self._active_stream_label = None
        stop_message = self.broker.emergency_stop()
        for worker in tuple(self._inference_workers):
            try:
                worker.stop()
            except Exception:
                pass
        self.gfg_auto_join_enabled = False
        self.gfg_audio_enabled = False
        if hasattr(self, "gfg_auto_join_chk"):
            self.gfg_auto_join_chk.setChecked(False)
            self.gfg_auto_join_chk.setEnabled(bool(self.gfg_wake_enabled))
        if hasattr(self, "gfg_audio_chk"):
            self.gfg_audio_chk.setChecked(False)
            self.gfg_audio_chk.setEnabled(False)
        if stop_message:
            self.statusBar().showMessage(str(stop_message), 15000)
        if getattr(self, "browser_worker", None) is not None:
            self.browser_worker.emergency_stop()
        for worker_name in ("document_worker", "gfg_worker"):
            worker = getattr(self, worker_name, None)
            if worker is not None:
                try:
                    worker.emergency_stop()
                except Exception as exc:
                    self.statusBar().showMessage(
                        f"Could not pause {worker_name.replace('_', ' ')}: {exc}", 8000
                    )
        # The worker services invalidate these approvals too; clear the visible
        # controls immediately so the UI cannot offer a stale approval button.
        self._browser_proposal = None
        self.browser_proposal_lbl.setText("Emergency Stop cleared pending browser approvals.")
        self.browser_approve_btn.setEnabled(False)
        self.browser_reject_btn.setEnabled(False)
        self._document_proposal = None
        self.document_approve_btn.setEnabled(False)
        self.document_reject_btn.setEnabled(False)
        self.document_extract_btn.setEnabled(False)
        self.document_analyze_btn.setEnabled(False)
        self.document_export_pdf_btn.setEnabled(False)
        self.document_export_md_btn.setEnabled(False)
        self.document_source_preview.clear()
        self.document_output.clear()
        self.document_status_lbl.setText("Emergency Stop cleared pending approvals and loaded document data.")
        self.tts.stop()
        self.mic_analyzer.stop()
        self._stop_capture_worker(self.speech_worker)
        self._stop_capture_worker(self.chat_speech_worker)
        if self.wake_worker is not None:
            self.wake_worker.stop()
            if self.wake_worker.wait(4000):
                self.wake_worker = None
            self._set_wake_button_state(False)
            self.wake_btn.setEnabled(self.wake_worker is None)
        self.orb.set_orb_state("idle")
        self.voice_status_lbl.setText("Execution paused · Click Resume Actions")
        self.stop_btn.setText("Emergency Stop Active")
        self.stop_btn.setEnabled(False)
        self.resume_btn.setEnabled(True)
        self.resume_btn.setProperty("ready", True)
        self.resume_btn.style().unpolish(self.resume_btn)
        self.resume_btn.style().polish(self.resume_btn)

    def _resume_actions(self):
        resume_message = self.broker.resume()
        if resume_message:
            self.statusBar().showMessage(str(resume_message), 12000)
        if getattr(self, "browser_worker", None) is not None:
            self.browser_worker.resume_actions()
        for worker_name in ("document_worker", "gfg_worker"):
            worker = getattr(self, worker_name, None)
            if worker is not None:
                try:
                    worker.resume_actions()
                except Exception as exc:
                    self.statusBar().showMessage(
                        f"Could not resume {worker_name.replace('_', ' ')}: {exc}", 8000
                    )
        self.document_extract_btn.setEnabled(bool(self.document_path_input.text().strip()))
        self.document_analyze_btn.setEnabled(False)
        self.document_export_pdf_btn.setEnabled(False)
        self.document_export_md_btn.setEnabled(False)
        self.stop_btn.setText("Emergency Stop")
        self.stop_btn.setEnabled(True)
        self.resume_btn.setEnabled(False)
        self.resume_btn.setProperty("ready", False)
        self.resume_btn.style().unpolish(self.resume_btn)
        self.resume_btn.style().polish(self.resume_btn)
        self.voice_status_lbl.setText("Ready · Click orb or speak a command")

    def _refresh_apps(self):
        existing = self._background_workers.get("apps")
        if existing is not None and existing.isRunning():
            return
        self.apps_rescan_btn.setEnabled(False)
        self.apps_status_lbl.setText("Scanning installed applications in the background…")
        if not self._start_background_job("apps", self.broker.discover_apps):
            self.apps_rescan_btn.setEnabled(True)

    def _launch_selected_app(self):
        item = self.apps_list.currentItem()
        if not item:
            return
        chat_obj = next(
            (entry for entry in self.chats if entry.get("id") == self.active_chat_id),
            None,
        )
        if chat_obj is None:
            QMessageBox.information(
                self, "Application launch unavailable",
                "Open or create a conversation before launching an application.",
            )
            return
        # Chat, Voice and the Applications page deliberately share this exact
        # confirmation/result path and the same WindowsActionBroker instance.
        self._confirm_app_launch(item.text(), chat_obj, "apps")

    def _add_reminder_text(self, title: str, due_at: str = ""):
        if not due_at:
            raise ValueError("A reminder needs an explicit time. Use 'remind me in 20 minutes to …' or enter a date/time on the Reminders page.")
        create_reminder(title, due_at)
        self.reminders = get_reminders()
        self._render_reminders()

    def _add_reminder_from_input(self):
        t = self.rem_input.text().strip()
        if not t:
            QMessageBox.information(self, "Reminder details required", "Enter a reminder title and choose its date and time.")
            return
        try:
            local_due = self.rem_due_input.dateTime().toPython().astimezone()
            due_at = local_due.isoformat(timespec="seconds")
            self._add_reminder_text(t, due_at)
            self.rem_input.clear()
            self.rem_due_input.setDateTime(QDateTime.currentDateTime().addSecs(3600))
        except Exception as exc:
            QMessageBox.warning(self, "Reminder not saved", str(exc))

    @staticmethod
    def _format_reminder_due(value: str) -> str:
        raw = str(value or "").strip()
        if not raw:
            return "time unavailable"
        try:
            due = datetime.datetime.fromisoformat(raw.replace("Z", "+00:00"))
            if due.tzinfo is None:
                # The SQLite reminder service stores UTC timestamps.
                due = due.replace(tzinfo=datetime.timezone.utc)
            return due.astimezone().strftime("%d %b %Y, %I:%M %p %Z")
        except (TypeError, ValueError):
            return raw

    def _render_reminders(self):
        self.rem_list.clear()
        for r in self.reminders:
            content = str(r.get("content") or r.get("title") or "Reminder")
            due_label = self._format_reminder_due(r.get("due_at", ""))
            item = QListWidgetItem(
                f"○  {content} · due {due_label} · {r.get('status', 'pending')}"
            )
            item.setData(Qt.ItemDataRole.UserRole, r.get("id"))
            self.rem_list.addItem(item)
        self._render_recurring_reminders()

    def _refresh_reminder_lists(self):
        self.reminders = get_reminders()
        self.recurring_reminders = get_recurring_reminders()
        self._render_reminders()

    def _render_recurring_reminders(self):
        self.recurring_rem_list.clear()
        for reminder in self.recurring_reminders:
            paused = bool(reminder.get("paused"))
            status = "paused" if paused else str(reminder.get("status", "active"))
            interval = int(reminder.get("interval_minutes", 0) or 0)
            item = QListWidgetItem(
                f"{'Ⅱ' if paused else '↻'}  {reminder.get('content', 'Recurring reminder')} · "
                f"every {interval} min · next {self._format_reminder_due(reminder.get('next_due_at', ''))} · {status}"
            )
            item.setData(Qt.ItemDataRole.UserRole, reminder.get("id"))
            item.setData(Qt.ItemDataRole.UserRole + 1, paused)
            self.recurring_rem_list.addItem(item)

    def _selected_recurring_reminder(self):
        item = self.recurring_rem_list.currentItem()
        if item is None:
            QMessageBox.information(self, "Select a recurring reminder", "Choose a recurring reminder first.")
            return None
        reminder_id = item.data(Qt.ItemDataRole.UserRole)
        return next((r for r in self.recurring_reminders if r.get("id") == reminder_id), None)

    def _add_recurring_reminder_from_input(self):
        title = self.rem_input.text().strip()
        if not title:
            QMessageBox.information(self, "Reminder details required", "Enter a reminder title first.")
            return
        interval, accepted = QInputDialog.getInt(
            self, "Repeat interval", "Repeat every (minutes):", 60, 1, 525600, 1
        )
        if not accepted:
            return
        due_at = self.rem_due_input.dateTime().toPython().astimezone().isoformat()
        try:
            create_recurring_reminder(title, due_at, interval)
            self.rem_input.clear()
            self._refresh_reminder_lists()
            self.statusBar().showMessage("Recurring reminder created.", 5000)
        except Exception as exc:
            QMessageBox.warning(self, "Recurring reminder not saved", str(exc))

    def _toggle_selected_recurring_reminder(self):
        reminder = self._selected_recurring_reminder()
        if reminder is None:
            return
        reminder_id = reminder.get("id")
        try:
            if reminder.get("paused"):
                changed = resume_recurring_reminder_by_id(reminder_id)
                message = "Recurring reminder resumed." if changed else "Recurring reminder could not be resumed."
            else:
                changed = pause_recurring_reminder_by_id(reminder_id)
                message = "Recurring reminder paused." if changed else "Recurring reminder could not be paused."
            self._refresh_reminder_lists()
            self.statusBar().showMessage(message, 6000)
        except Exception as exc:
            QMessageBox.warning(self, "Recurring reminder unchanged", str(exc))

    def _edit_selected_recurring_reminder(self):
        reminder = self._selected_recurring_reminder()
        if reminder is None:
            return
        content, accepted = QInputDialog.getText(
            self, "Edit recurring reminder", "Reminder title:",
            text=str(reminder.get("content", "")),
        )
        if not accepted:
            return
        interval, accepted = QInputDialog.getInt(
            self, "Edit repeat interval", "Repeat every (minutes):",
            int(reminder.get("interval_minutes", 60)), 1, 525600, 1,
        )
        if not accepted:
            return
        try:
            due_text = str(reminder.get("next_due_at", ""))
            due = datetime.datetime.fromisoformat(due_text.replace("Z", "+00:00"))
            if due.tzinfo is None:
                due = due.replace(tzinfo=datetime.timezone.utc)
            if due <= datetime.datetime.now(datetime.timezone.utc):
                due = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=interval)
            changed = update_recurring_reminder_by_id(
                reminder.get("id"), content, due.astimezone().isoformat(), interval
            )
            self._refresh_reminder_lists()
            self.statusBar().showMessage(
                "Recurring reminder updated." if changed else "Recurring reminder was not changed.",
                6000,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Recurring reminder not updated", str(exc))

    def _cancel_selected_recurring_reminder(self):
        reminder = self._selected_recurring_reminder()
        if reminder is None:
            return
        answer = QMessageBox.question(
            self, "Cancel recurring reminder",
            f"Cancel '{reminder.get('content', 'this reminder')}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            changed = cancel_recurring_reminder_by_id(reminder.get("id"))
            self._refresh_reminder_lists()
            self.statusBar().showMessage(
                "Recurring reminder cancelled." if changed else "Recurring reminder was already inactive.",
                6000,
            )
        except Exception as exc:
            QMessageBox.warning(self, "Recurring reminder not cancelled", str(exc))

    def _poll_due_reminders(self):
        """Claim and deliver due one-time and recurring reminders on the UI thread."""
        delivered = False
        try:
            for item in due_reminders():
                content = str(item.get("content") or item.get("title") or "Reminder")
                self.statusBar().showMessage(f"Reminder due: {content}", 15000)
                if self.reminder_notifications_enabled:
                    show_windows_toast("VICE reminder", content)
                QApplication.beep()
                delivered = True
            for item in due_recurring_reminders():
                content = str(item.get("content") or item.get("title") or "Recurring reminder")
                next_due = str(item.get("next_due_at") or "")
                self.statusBar().showMessage(
                    f"Recurring reminder due: {content}" +
                    (f" · next: {next_due}" if next_due else ""),
                    15000,
                )
                if self.reminder_notifications_enabled:
                    show_windows_toast("VICE recurring reminder", content)
                QApplication.beep()
                delivered = True
            if delivered:
                self._refresh_reminder_lists()
        except Exception as exc:
            self.statusBar().showMessage(
                f"Reminder delivery error: {type(exc).__name__}: {exc}", 10000
            )

    def _delete_selected_reminder(self):
        item = self.rem_list.currentItem()
        if item is None:
            QMessageBox.information(self, "Select a reminder", "Choose a reminder first.")
            return
        reminder_id = item.data(Qt.ItemDataRole.UserRole)
        from .vice_backend import delete_reminder_by_id
        if delete_reminder_by_id(reminder_id):
            self.reminders = get_reminders()
            self._render_reminders()
        else:
            QMessageBox.information(self, "Reminder unchanged", "Only a pending reminder can be cancelled.")


    def _stop_and_wait_for_worker(self, worker, label: str, timeout_ms: int = 5000) -> bool:
        """Stop a QThread and refuse window destruction until it has actually exited."""
        if worker is None:
            return True
        try:
            if not worker.isRunning():
                return True
            self.statusBar().showMessage(f"Stopping {label}...", 10000)
            stop = getattr(worker, "stop", None)
            if callable(stop):
                stop()
            if not worker.wait(int(timeout_ms)):
                self.statusBar().showMessage(
                    f"{label} is still running. VICE remains open; wait for it to stop, then close again.",
                    15000,
                )
                return False
            return True
        except RuntimeError:
            # Qt wrapper already deleted: there is no live thread left to join.
            return True
        except Exception as exc:
            self.statusBar().showMessage(
                f"Could not safely stop {label}: {type(exc).__name__}: {exc}",
                15000,
            )
            return False

    def closeEvent(self, event):
        self._cancel_microphone_handoff()
        # Cancel model streaming first, then invalidate pending action proposals.
        # Never destroy this window while a QThread still references its signals.
        self._stop_generation()
        self._request_generation += 1
        for worker in tuple(self._inference_workers):
            if not self._stop_and_wait_for_worker(worker, "model inference", 10000):
                event.ignore()
                return
            self._inference_workers.discard(worker)
        self.active_inference = None
        self._active_generation_cancel = None
        self._active_stream_label = None

        if not self._stop_and_wait_for_worker(
            getattr(self, "vitals_worker", None), "system vitals", 5000
        ):
            event.ignore()
            return
        self.vitals_worker = None
        for job_id, worker in tuple(self._background_workers.items()):
            if not self._stop_and_wait_for_worker(worker, f"{job_id} background task", 10000):
                event.ignore()
                return
        self._background_workers.clear()
        self.broker.shutdown()

        self.mic_analyzer.stop()
        for attr, label in (
            ("speech_worker", "voice capture"),
            ("chat_speech_worker", "chat speech capture"),
            ("wake_worker", "wake-word listener"),
            ("browser_worker", "browser automation"),
            ("document_worker", "document processing"),
            ("gfg_worker", "GeeksforGeeks class worker"),
        ):
            worker = getattr(self, attr, None)
            timeout = 10000 if attr == "gfg_worker" else 5000
            if not self._stop_and_wait_for_worker(worker, label, timeout):
                event.ignore()
                return
            setattr(self, attr, None)

        self.tts.shutdown()
        reminder_timer = getattr(self, "reminder_timer", None)
        if reminder_timer is not None:
            reminder_timer.stop()
        super().closeEvent(event)
