import datetime
import uuid
import json
import os
import shutil
import subprocess
import threading
from math import ceil
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QByteArray, QFileInfo, QEvent, QEventLoop, QPoint, QPointF, QRect, QRectF, QSize, Qt, QThread, QTimer, Signal, Slot, QDateTime, QUrl, QPropertyAnimation, QEasingCurve
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QRadialGradient, QDesktopServices
from vice.action_feedback import safe_user_error
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFileIconProvider,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QListView,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QDateTimeEdit,
    QGraphicsDropShadowEffect,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStyle,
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
    get_workflow_definitions, get_workflow_runs,
    get_activity_history, create_workflow, schedule_workflow,
    enable_workflow, remove_workflow,
)
from .voice_engine import MicrophoneAnalyzer, SpeechCaptureWorker, TTSSpeaker, WakeWordWorker
from vice.voice_manager import VOICE_SAMPLE_TEXTS, VoiceManager
from .browser_ui_service import BrowserTaskWorker
from .document_ui_service import DocumentTaskWorker
from .background_workers import FunctionWorker, SystemVitalsWorker
from vice.diagnostics import run_diagnostics, format_diagnostics
from vice import database
from vice.notifications import notify
from vice.windows_notifications import show_windows_toast
from vice.backup import create_backup, list_backups, restore_backup
from vice.encrypted_backup import create_encrypted_backup, list_encrypted_backups, restore_encrypted_backup
from vice.cancellation import EmergencyStopCoordinator
from vice.capabilities import build_runtime_capability_context
from vice.runtime_context import build_runtime_capability_facts
from vice.config import database_encryption_enabled, load_config, save_config_updates
from vice.database_protection import (
    enable_database_encryption,
    database_protection_status,
    rotate_database_encryption_key,
    recover_database_master_key,
)
from vice.privacy_storage import storage_inventory, delete_storage_category
from vice.credential_vault import CredentialVault, SUPPORTED_PROVIDER_IDS
from vice.automation import due_reminders, due_recurring_reminders
from vice.model_router import response_mode_for_think_toggle
from vice.mode_workflows import ModeWorkflowCoordinator
from vice.live_session import BalancedLiveSession
from vice.power_profiles import (
    activate_power_saver, get_active_power_scheme, restore_power_scheme,
    PowerProfileUnavailable,
)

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
    padding: 7px 10px;
    color: {text_secondary};
    font-size: 12px;
    font-weight: 500;
}}
QPushButton#NavBtn::menu-indicator {{ image: none; }}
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
QFrame#RecentChatsPanel {{
    background-color: {surface};
    border: 1px solid {border_strong};
    border-radius: 13px;
}}
QLineEdit#RecentChatsSearch {{
    background-color: {input_bg};
    border: 1px solid {border};
    border-radius: 8px;
    padding: 4px 8px;
    font-size: 11px;
}}
QListWidget#RecentChatsList::item {{
    background-color: {elevated};
    border: 1px solid {border};
    border-radius: 8px;
    padding: 5px 9px;
    margin: 1px 0;
    min-height: 30px;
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



MODE_ICON_SVGS = {
    "standard": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="M12 1.7 14.35 8.1 20.8 5.7 17.9 12l4.4 4.5-6.6.2L12 22.3l-2.4-6.1-6.6-.2L7.4 12 4.5 5.7l6.45 2.4Z" fill="__PRIMARY__" opacity=".27"/>
      <path d="M12 2.7 14.1 8.6 20 6.4l-2.7 5.6 4 4.1-6 .2-3.3 5.4-2.2-5.7-6-.2 4-4.1-2.7-5.6 5.9 2.2Z" fill="none" stroke="__PRIMARY__" stroke-width="1.15" stroke-linejoin="round"/>
      <path d="m12 7.1 1.15 3.75L17 12l-3.85 1.15L12 17l-1.15-3.85L7 12l3.85-1.15Z" fill="__PRIMARY__"/>
      <circle cx="12" cy="12" r="1.35" fill="#FFFFFF" opacity=".88"/>
    </svg>""",
    "gaming": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="M7.1 7.2h9.8c2.2 0 3.6 1.4 4.1 3.6l1.1 5.1c.4 2-1.8 3.5-3.4 2.4l-3.1-2.2H8.4l-3.1 2.2c-1.6 1.1-3.8-.4-3.4-2.4L3 10.8c.5-2.2 1.9-3.6 4.1-3.6Z" fill="__PRIMARY__" opacity=".28"/>
      <path d="M7.2 6.7h9.6c2.4 0 3.9 1.5 4.5 3.9l1 4.8c.4 2.1-1.9 3.6-3.6 2.4l-3-2.1H8.3l-3 2.1c-1.7 1.2-4-.3-3.6-2.4l1-4.8c.6-2.4 2.1-3.9 4.5-3.9Z" fill="none" stroke="__PRIMARY__" stroke-width="1.25" stroke-linejoin="round"/>
      <path d="M7.2 9.4v5.2M4.6 12h5.2" stroke="__PRIMARY__" stroke-width="1.7" stroke-linecap="round"/>
      <circle cx="16.5" cy="10.8" r="1.05" fill="__PRIMARY__"/><circle cx="18.6" cy="13" r="1.05" fill="__PRIMARY__"/>
      <path d="M15.8 15.1h3.3" stroke="__PRIMARY__" stroke-width=".7" opacity=".65" stroke-linecap="round"/>
    </svg>""",
    "work": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="M4.1 7.4h15.8c1 0 1.8.8 1.8 1.8v9.2c0 1-.8 1.8-1.8 1.8H4.1c-1 0-1.8-.8-1.8-1.8V9.2c0-1 .8-1.8 1.8-1.8Z" fill="__PRIMARY__" opacity=".25"/>
      <path d="M8 7V5.4c0-.9.7-1.6 1.6-1.6h4.8c.9 0 1.6.7 1.6 1.6V7" fill="none" stroke="__PRIMARY__" stroke-width="1.35"/>
      <path d="M3.1 8.2h17.8c.7 0 1.2.5 1.2 1.2v8.8c0 .9-.7 1.6-1.6 1.6H3.5c-.9 0-1.6-.7-1.6-1.6V9.4c0-.7.5-1.2 1.2-1.2Z" fill="none" stroke="__PRIMARY__" stroke-width="1.25"/>
      <path d="M2.5 11.2 12 14l9.5-2.8v3.1L12 17.1l-9.5-2.8Z" fill="__PRIMARY__" opacity=".4"/>
      <path d="M9.4 8.3h5.2v2.2H9.4z" rx="1" fill="__PRIMARY__"/>
      <path d="M10.2 9.1h3.6" stroke="#FFFFFF" stroke-width=".7" opacity=".85" stroke-linecap="round"/>
    </svg>""",
    "study": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="M2.1 5.6c3.7-.9 6.8-.2 9.9 2.1 3.1-2.3 6.2-3 9.9-2.1v13.1c-3.7-.9-6.8-.2-9.9 2.1-3.1-2.3-6.2-3-9.9-2.1Z" fill="__PRIMARY__" opacity=".25"/>
      <path d="M2.3 5.3c3.5-.8 6.6-.1 9.7 2.2 3.1-2.3 6.2-3 9.7-2.2v13.4c-3.5-.8-6.6-.1-9.7 2.2-3.1-2.3-6.2-3-9.7-2.2Z" fill="none" stroke="__PRIMARY__" stroke-width="1.25" stroke-linejoin="round"/>
      <path d="M12 7.5v13.1" stroke="__PRIMARY__" stroke-width="1.2"/>
      <path d="M4.5 8.2c2.2-.3 4.1.2 5.8 1.2M4.5 11.1c2.2-.3 4.1.2 5.8 1.2M19.5 8.2c-2.2-.3-4.1.2-5.8 1.2M19.5 11.1c-2.2-.3-4.1.2-5.8 1.2" fill="none" stroke="__PRIMARY__" stroke-width=".8" opacity=".8" stroke-linecap="round"/>
      <path d="M10.1 6.7h3.8v5.2l-1.9-1.1-1.9 1.1Z" fill="__PRIMARY__"/>
    </svg>""",
    "coding": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <rect x="2" y="3.1" width="20" height="17.8" rx="3" fill="__PRIMARY__" opacity=".24"/>
      <rect x="2.2" y="3.2" width="19.6" height="17.6" rx="2.7" fill="none" stroke="__PRIMARY__" stroke-width="1.25"/>
      <path d="M2.7 7.4h18.6" stroke="__PRIMARY__" stroke-width="1.1" opacity=".85"/>
      <circle cx="5.1" cy="5.3" r=".7" fill="__PRIMARY__"/><circle cx="7.5" cy="5.3" r=".7" fill="__PRIMARY__" opacity=".65"/><circle cx="9.9" cy="5.3" r=".7" fill="__PRIMARY__" opacity=".4"/>
      <path d="m8.8 10.1-3 2.8 3 2.8M13 16l2.1-6.2" fill="none" stroke="__PRIMARY__" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M17.1 17h2.3" stroke="__PRIMARY__" stroke-width="1.2" stroke-linecap="round" opacity=".8"/>
    </svg>""",
    "relax": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <rect x="1.6" y="3.1" width="20.8" height="15.2" rx="3.2" fill="__PRIMARY__" opacity=".26"/>
      <rect x="1.8" y="2.8" width="20.4" height="15.4" rx="3" fill="none" stroke="__PRIMARY__" stroke-width="1.25"/>
      <path d="M8.1 21h7.8M12 18.3V21" stroke="__PRIMARY__" stroke-width="1.3" stroke-linecap="round"/>
      <path d="m9.5 7.1 6.1 3.4-6.1 3.5Z" fill="__PRIMARY__"/>
      <path d="m10.2 8.5 4 2.1-4 2.2Z" fill="#FFFFFF" opacity=".38"/>
      <path d="M4.1 5.2h15.8" stroke="__PRIMARY__" stroke-width=".7" opacity=".5" stroke-linecap="round"/>
    </svg>""",
}



SIDEBAR_ICON_SVGS = {
    "voice": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="M9 4.7a3 3 0 0 1 6 0v6.1a3 3 0 0 1-6 0Z" fill="__PRIMARY__" opacity=".28"/>
      <rect x="9" y="2.8" width="6" height="11.2" rx="3" fill="none" stroke="__PRIMARY__" stroke-width="1.35"/>
      <path d="M6.2 10.2v.9a5.8 5.8 0 0 0 11.6 0v-.9M12 17v3.2M8.8 20.2h6.4" fill="none" stroke="__PRIMARY__" stroke-width="1.45" stroke-linecap="round"/>
      <path d="M3.3 8.2v4.2M20.7 8.2v4.2" stroke="__PRIMARY__" stroke-width="1.2" opacity=".55" stroke-linecap="round"/>
      <path d="M10.4 5.1v5.4" stroke="#FFFFFF" stroke-width=".75" opacity=".55" stroke-linecap="round"/>
    </svg>""",
    "chats": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="M3 6.8a4 4 0 0 1 4-4h8a4 4 0 0 1 4 4v4a4 4 0 0 1-4 4H9l-4.6 3v-3.5A4 4 0 0 1 3 10.8Z" fill="__PRIMARY__" opacity=".26"/>
      <path d="M3 7a4 4 0 0 1 4-4h7.5a4 4 0 0 1 4 4v3.5a4 4 0 0 1-4 4H9l-4.5 2.8v-3.3A4 4 0 0 1 3 10.5Z" fill="none" stroke="__PRIMARY__" stroke-width="1.25" stroke-linejoin="round"/>
      <path d="M8 8h5.5M8 10.7h3.8" stroke="__PRIMARY__" stroke-width="1.15" stroke-linecap="round"/>
      <path d="M16.4 15.2h1.2a3.2 3.2 0 0 0 3.2-3.2v-.4" fill="none" stroke="__PRIMARY__" stroke-width="1.2" opacity=".75" stroke-linecap="round"/>
      <path d="m17.4 17.3 2.4 1.5v-2" fill="__PRIMARY__" opacity=".5"/>
    </svg>""",
    "applications": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <rect x="3" y="3" width="7.5" height="7.5" rx="2" fill="__PRIMARY__" opacity=".28"/>
      <rect x="13.5" y="3" width="7.5" height="7.5" rx="2" fill="__PRIMARY__" opacity=".20"/>
      <rect x="3" y="13.5" width="7.5" height="7.5" rx="2" fill="__PRIMARY__" opacity=".20"/>
      <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2" fill="__PRIMARY__" opacity=".28"/>
      <rect x="3" y="3" width="7.5" height="7.5" rx="2" fill="none" stroke="__PRIMARY__" stroke-width="1.3"/>
      <rect x="13.5" y="3" width="7.5" height="7.5" rx="2" fill="none" stroke="__PRIMARY__" stroke-width="1.3"/>
      <rect x="3" y="13.5" width="7.5" height="7.5" rx="2" fill="none" stroke="__PRIMARY__" stroke-width="1.3"/>
      <rect x="13.5" y="13.5" width="7.5" height="7.5" rx="2" fill="none" stroke="__PRIMARY__" stroke-width="1.3"/>
    </svg>""",
    "connectors": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="m7 7 10 10M17 7 7 17" stroke="__PRIMARY__" stroke-width="3.2" opacity=".22" stroke-linecap="round"/>
      <path d="m7 7 10 10M17 7 7 17" stroke="__PRIMARY__" stroke-width="1.35" stroke-linecap="round"/>
      <circle cx="6.2" cy="6.2" r="3.2" fill="__PRIMARY__" opacity=".28"/>
      <circle cx="17.8" cy="6.2" r="3.2" fill="__PRIMARY__" opacity=".28"/>
      <circle cx="6.2" cy="17.8" r="3.2" fill="__PRIMARY__" opacity=".28"/>
      <circle cx="17.8" cy="17.8" r="3.2" fill="__PRIMARY__" opacity=".28"/>
      <circle cx="6.2" cy="6.2" r="2.25" fill="none" stroke="__PRIMARY__" stroke-width="1.25"/>
      <circle cx="17.8" cy="6.2" r="2.25" fill="none" stroke="__PRIMARY__" stroke-width="1.25"/>
      <circle cx="6.2" cy="17.8" r="2.25" fill="none" stroke="__PRIMARY__" stroke-width="1.25"/>
      <circle cx="17.8" cy="17.8" r="2.25" fill="none" stroke="__PRIMARY__" stroke-width="1.25"/>
      <circle cx="12" cy="12" r="2.2" fill="__PRIMARY__"/>
    </svg>""",
    "skills": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="m9 2 1.5 5.5L16 9l-5.5 1.5L9 16l-1.5-5.5L2 9l5.5-1.5Z" fill="__PRIMARY__" opacity=".3"/>
      <path d="m9 2.8 1.3 4.9L15.2 9l-4.9 1.3L9 15.2l-1.3-4.9L2.8 9l4.9-1.3Z" fill="none" stroke="__PRIMARY__" stroke-width="1.1" stroke-linejoin="round"/>
      <path d="m18 12 1 3.1 3 1-3 1-1 3-1-3-3-1 3-1Z" fill="__PRIMARY__" opacity=".65"/>
      <path d="m18 12.8.8 2.5 2.4.8-2.4.8-.8 2.4-.8-2.4-2.4-.8 2.4-.8Z" fill="none" stroke="__PRIMARY__" stroke-width=".85"/>
      <circle cx="17.8" cy="4.2" r="1.1" fill="__PRIMARY__"/>
    </svg>""",
    "reminders": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="M6 16.8V11a6 6 0 0 1 12 0v5.8l1.7 2H4.3Z" fill="__PRIMARY__" opacity=".28"/>
      <path d="M6.2 16.6V11a5.8 5.8 0 0 1 11.6 0v5.6l1.5 2H4.7Z" fill="none" stroke="__PRIMARY__" stroke-width="1.3" stroke-linejoin="round"/>
      <path d="M9.5 20a2.7 2.7 0 0 0 4.9 0" fill="none" stroke="__PRIMARY__" stroke-width="1.3" stroke-linecap="round"/>
      <path d="M12 2.5v1.4" stroke="__PRIMARY__" stroke-width="1.5" stroke-linecap="round"/>
      <path d="M8.4 11.2c0-2 1.2-3.4 3.1-3.8" stroke="#FFFFFF" stroke-width=".8" opacity=".55" fill="none" stroke-linecap="round"/>
      <circle cx="19.2" cy="5.1" r="2.2" fill="__PRIMARY__"/>
      <path d="M19.2 3.9v1.4l.9.5" stroke="#FFFFFF" stroke-width=".7" fill="none" stroke-linecap="round"/>
    </svg>""",
    "tools": """<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">
      <path d="m14.2 5.1 4.7 4.7-9.8 9.8a2.1 2.1 0 0 1-3-3Z" fill="__PRIMARY__" opacity=".28"/>
      <path d="M14.4 4.2a5 5 0 0 0 5.4 6.7L10 20.7a2.1 2.1 0 0 1-3-3l9.8-9.8a5 5 0 0 0-2.4-3.7Z" fill="none" stroke="__PRIMARY__" stroke-width="1.3" stroke-linejoin="round"/>
      <path d="m4.2 3.5 5.8 5.8-2.7 2.7-5.8-5.8 2.7-2.7Z" fill="__PRIMARY__" opacity=".55"/>
      <path d="m3.4 3.2 6.1 6.1M2.5 5.9l3.1-3.1" stroke="__PRIMARY__" stroke-width="1.3" stroke-linecap="round"/>
      <circle cx="7.5" cy="18.5" r="1" fill="#FFFFFF" opacity=".75"/>
    </svg>""",
}


def render_mode_svg_icon(svg: str, primary_hex: str) -> QIcon:
    """Render an inline SVG to a transparent, high-DPI icon pixmap."""
    dpr = 1.0
    try:
        screen = QApplication.primaryScreen()
        if screen is not None:
            dpr = max(1.0, float(screen.devicePixelRatio()))
    except (RuntimeError, TypeError, ValueError):
        dpr = 1.0
    logical_size = 18
    physical_size = max(18, int(ceil(logical_size * dpr)))
    source = svg.replace("__PRIMARY__", str(primary_hex))
    renderer = QSvgRenderer(QByteArray(source.encode("utf-8")))
    pixmap = QPixmap(physical_size, physical_size)
    pixmap.setDevicePixelRatio(dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    if renderer.isValid():
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        if str(primary_hex).upper() == "#00E5FF":
            glow = QColor(primary_hex)
            glow.setAlpha(58)
            fade = QColor(primary_hex)
            fade.setAlpha(0)
            gradient = QRadialGradient(QPointF(9.0, 9.0), 10.0)
            gradient.setColorAt(0.0, glow)
            gradient.setColorAt(1.0, fade)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(gradient)
            painter.drawEllipse(QRectF(0.0, 0.0, logical_size, logical_size))
        renderer.render(painter, QRectF(0.0, 0.0, logical_size, logical_size))
        painter.end()
    return QIcon(pixmap)


MODE_ICON_ACTIVE = "#00E5FF"
MODE_ICON_INACTIVE = "#9AA9B8"


def mode_icon_for_state(mode_id: str, active: bool) -> QIcon:
    svg = MODE_ICON_SVGS.get(str(mode_id))
    if not svg:
        return QIcon()
    return render_mode_svg_icon(
        svg,
        MODE_ICON_ACTIVE if active else MODE_ICON_INACTIVE,
    )

class InferenceWorker(QThread):
    completed = Signal(str, str)
    failed = Signal(str)
    mode_changed = Signal(str)
    streamed = Signal(int, str)
    dispatch_completed = Signal(object, str, str)
    dispatch_failed = Signal(object, str)

    def __init__(self, fn, parent=None, generation=None, cancel_event=None, preserve_request_outcome=False):
        super().__init__(parent)
        self.fn = fn
        self.generation = generation
        self.cancel_event = cancel_event or threading.Event()
        self.preserve_request_outcome = bool(preserve_request_outcome)
        self.request_outcome = None
        self._ui_completed_callback = None
        self._ui_failed_callback = None

    def stop(self):
        self.cancel_event.set()

    def run(self):
        try:
            if self.cancel_event.is_set():
                raise InterruptedError("Inference cancelled before it started.")
            if self.generation is None:
                result = self.fn()
            else:
                result = self.fn(
                    lambda chunk: self.streamed.emit(self.generation, str(chunk))
                )
            if self.preserve_request_outcome:
                from vice.request_outcome import RequestOutcome
                self.request_outcome = result if isinstance(result, RequestOutcome) else None
            reply, action_note = result
            self.completed.emit(reply, action_note or "")
            self.dispatch_completed.emit(self, str(reply or ""), str(action_note or ""))
        except Exception as exc:
            message = str(exc)
            if self.preserve_request_outcome:
                from vice.request_outcome import RequestOutcome
                self.request_outcome = RequestOutcome.from_exception(exc)
            self.failed.emit(message)
            self.dispatch_failed.emit(self, message)



class NotificationToast(QFrame):
    """Compact in-app toast with a five-second lifetime and independent close control."""

    dismissed = Signal(str)

    def __init__(self, notification: Dict, parent=None):
        super().__init__(parent)
        self.notification_id = str(notification.get("id", ""))
        self._dismissed = False
        severity = str(notification.get("severity", "info")).lower()
        accents = {
            "success": "#10B981",
            "warning": "#F59E0B",
            "error": "#F43F5E",
            "info": "#00E5FF",
        }
        symbols = {"success": "✓", "warning": "!", "error": "×", "info": "i"}
        accent = accents.get(severity, accents["info"])
        self.setObjectName("ViceNotificationToast")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(
            "QFrame#ViceNotificationToast { background-color: rgba(17,22,34,0.97);"
            f" border: 1px solid rgba(148,163,184,0.28); border-left: 4px solid {accent};"
            " border-radius: 12px; }"
            "QLabel { background: transparent; color: #EDF2FA; }"
            "QPushButton#ToastDismiss { background: transparent; border: none;"
            " color: #94A3B8; font-size: 20px; padding: 0 5px; }"
            "QPushButton#ToastDismiss:hover { color: #FFFFFF; }"
        )
        outer = QVBoxLayout(self)
        outer.setContentsMargins(13, 10, 10, 11)
        outer.setSpacing(5)
        header = QHBoxLayout()
        header.setSpacing(8)
        marker = QLabel(symbols.get(severity, "i"))
        marker.setFixedWidth(20)
        marker.setAlignment(Qt.AlignmentFlag.AlignCenter)
        marker.setStyleSheet(f"color: {accent}; font-weight: 800; font-size: 15px;")
        title = QLabel(str(notification.get("title") or "VICE notification")[:120])
        title.setTextFormat(Qt.TextFormat.PlainText)
        title.setStyleSheet("font-weight: 700; font-size: 12px;")
        title.setWordWrap(True)
        close_btn = QPushButton("×")
        close_btn.setObjectName("ToastDismiss")
        close_btn.setFixedSize(26, 26)
        close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        close_btn.setToolTip("Dismiss this toast (notification remains in history)")
        close_btn.clicked.connect(self._dismiss)
        header.addWidget(marker)
        header.addWidget(title, 1)
        header.addWidget(close_btn)
        outer.addLayout(header)
        message = QLabel(str(notification.get("message") or "")[:2000])
        message.setTextFormat(Qt.TextFormat.PlainText)
        message.setWordWrap(True)
        message.setMaximumHeight(58)
        message.setStyleSheet("color: #CBD5E1; font-size: 11px;")
        outer.addWidget(message)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._dismiss)
        self._remaining_timeout_ms = 5000
        self._timer.start(self._remaining_timeout_ms)

    def pause_timeout(self):
        """Pause the visible lifetime while the parent VICE window is minimized."""
        if self._timer.isActive():
            remaining = self._timer.remainingTime()
            if remaining >= 0:
                self._remaining_timeout_ms = remaining
            self._timer.stop()

    def resume_timeout(self):
        """Resume the remaining visible lifetime after VICE is restored."""
        if not self._dismissed and not self._timer.isActive():
            self._timer.start(max(1, int(self._remaining_timeout_ms)))

    def _dismiss(self):
        if self._dismissed:
            return
        self._dismissed = True
        self._timer.stop()
        self.dismissed.emit(self.notification_id)
        self.hide()



class FloatingViceOrb(QWidget):
    """Single lightweight, draggable always-on-top entry point back into VICE."""

    def __init__(self, size: int, on_restore, on_position_changed, parent=None):
        super().__init__(parent)
        self._on_restore = on_restore
        self._on_position_changed = on_position_changed
        self._drag_offset = None
        self._drag_moved = False
        self.setObjectName("FloatingViceOrb")
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(int(size), int(size))
        self._button = QPushButton("V", self)
        self._button.setObjectName("FloatingViceOrbButton")
        self._button.setGeometry(0, 0, int(size), int(size))
        self._button.setCursor(Qt.CursorShape.OpenHandCursor)
        self._button.setStyleSheet(
            "QPushButton#FloatingViceOrbButton {"
            " color: #E8FBFF; font-size: 22px; font-weight: 700;"
            " border: 2px solid #00E5FF; border-radius: 999px;"
            " background: qradialgradient(cx:0.35, cy:0.28, radius:0.9,"
            " stop:0 #344B68, stop:0.55 #111827, stop:1 #080C14);"
            " } QPushButton#FloatingViceOrbButton:hover {"
            " border-color: #7C4DFF; }"
        )
        self._button.clicked.connect(self._restore)
        self._button.installEventFilter(self)
        self._animation = QPropertyAnimation(self, b"geometry", self)
        self._animation.setDuration(480)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def eventFilter(self, watched, event):
        if watched is self._button:
            if event.type() == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
                self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                self._drag_moved = False
                self._button.setCursor(Qt.CursorShape.ClosedHandCursor)
                return True
            if event.type() == QEvent.Type.MouseMove and self._drag_offset is not None:
                point = event.globalPosition().toPoint() - self._drag_offset
                if (point - self.frameGeometry().topLeft()).manhattanLength() > 3:
                    self._drag_moved = True
                    self.move(point)
                return True
            if event.type() == QEvent.Type.MouseButtonRelease and self._drag_offset is not None:
                self._drag_offset = None
                self._button.setCursor(Qt.CursorShape.OpenHandCursor)
                if self._drag_moved:
                    self._on_position_changed(self.pos())
                else:
                    QTimer.singleShot(0, self, self._restore)
                return True
        return super().eventFilter(watched, event)

    def _restore(self):
        if callable(self._on_restore):
            self._on_restore()

    def set_orb_size(self, size: int):
        value = max(44, min(104, int(size)))
        self.setFixedSize(value, value)
        self._button.setGeometry(0, 0, value, value)

    def animate_to(self, target: QRect):
        self._animation.stop()
        self._animation.setStartValue(self.geometry())
        self._animation.setEndValue(target)
        self._animation.start()

    def screen_position_changed(self):
        self._on_position_changed(self.pos())


class WindowsHelloVerificationWorker(QThread):
    """Run native Windows Hello verification off the Qt GUI thread."""

    completed = Signal()

    def __init__(self, hwnd: int, message: str, cancel_event, parent=None):
        super().__init__(parent)
        self.hwnd = int(hwnd)
        self.message = str(message)
        self.cancel_event = cancel_event
        self.result = None

    def run(self):
        from vice.windows_hello import verify_windows_user_consent
        self.result = verify_windows_user_consent(
            self.hwnd, self.message, timeout_seconds=120.0,
            cancel_event=self.cancel_event,
        )
        self.completed.emit()


class ViceMainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VICE AI")
        self.resize(1420, 880)

        saved_settings = LocalStore.load(SETTINGS_FILE, {})
        default_preset = DESKTOP_THEME_PRESETS["Liquid Obsidian"]
        self.floating_orb_enabled = bool(saved_settings.get("floating_orb_enabled", True))
        self.floating_orb_size = max(44, min(104, int(saved_settings.get("floating_orb_size", 64) or 64)))
        saved_orb_position = saved_settings.get("floating_orb_position", {})
        self.floating_orb_position = (
            QPoint(int(saved_orb_position.get("x", -1)), int(saved_orb_position.get("y", -1)))
            if isinstance(saved_orb_position, dict) else QPoint(-1, -1)
        )
        self._floating_orb = None
        self._orb_transition_pending = False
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
        config_preferences = load_config().get("vice_ui_personalization", {}) or {}
        self.personalization_cfg: Dict = dict(
            config_preferences if isinstance(config_preferences, dict) else {}
        )
        # One-time migration from the former UI-only LocalStore preference key.
        legacy_preferences = saved_settings.get("personalization", {}) or {}
        if isinstance(legacy_preferences, dict):
            migrated = False
            for key, value in legacy_preferences.items():
                if key not in self.personalization_cfg:
                    self.personalization_cfg[key] = value
                    migrated = True
            if migrated:
                save_config_updates({"vice_ui_personalization": self.personalization_cfg})
        self.personalization_cfg.setdefault("style", "balanced")
        self.personalization_cfg.setdefault("rate", 1.0)
        self.personalization_cfg.setdefault("auto_speak", True)
        self.personalization_cfg.setdefault("instructions", "")
        self.setStyleSheet(build_qss_theme(self.theme_cfg))

        # Core Services
        self.ollama = OllamaManager()
        self._emergency_stop_coordinator = EmergencyStopCoordinator()
        self.broker = WindowsActionBroker(coordinator=self._emergency_stop_coordinator)
        self.mode_workflows = ModeWorkflowCoordinator("standard")
        self._mode_power_checkpoint = None
        self.vitals_monitor = SystemVitalsMonitor()
        self.tts = TTSSpeaker(self)
        self.tts.speaking_started.connect(self._on_tts_started)
        self.tts.speaking_finished.connect(self._on_tts_finished)
        self.tts.speech_error.connect(self._on_tts_error)
        self.mic_analyzer = MicrophoneAnalyzer(parent=self)

        # State
        self.sidebar_collapsed = False
        self.chats_expanded = False
        self.think_mode = False
        # The Think toggle is off at startup, so use deterministic Quick mode.
        # Auto remains available as a separate, explicit response-mode choice.
        self.response_mode = "quick"
        self.chats: List[Dict] = load_chats()
        # A populated recent conversation must not silently become the Standard
        # Mode voice context after application restart. Reuse an empty draft if
        # one exists; otherwise create a fresh conversation while preserving all
        # previously saved chats for intentional selection from Recent Chats.
        from vice.conversation_session import find_empty_startup_conversation
        startup_chat = find_empty_startup_conversation(self.chats)
        if startup_chat is None:
            new_id = create_chat()
            startup_chat = {"id": str(new_id), "title": "New chat", "messages": []}
            self.chats.insert(0, startup_chat)
        self.active_chat_id: str = str(startup_chat["id"])

        self.reminders: List[Dict] = get_reminders()
        self.recurring_reminders: List[Dict] = get_recurring_reminders()
        self._tools_selected_workflow = None
        self.speech_worker: Optional[SpeechCaptureWorker] = None
        self.chat_speech_worker: Optional[SpeechCaptureWorker] = None
        self.wake_worker: Optional[WakeWordWorker] = None
        # Wake listening is temporarily paused while its exclusive microphone
        # is handed to speech capture; resume only after VICE has finished speaking.
        self._wake_word_resume_requested = False
        live_config = load_config()
        self._live_mode_enabled = bool(live_config.get("live_mode_enabled", False))
        self._live_session_idle_seconds = int(live_config.get("live_session_idle_seconds", 25))
        self._live_session = BalancedLiveSession(
            idle_timeout_seconds=self._live_session_idle_seconds
        ) if self._live_mode_enabled else None
        self._live_mode_active = False
        self._live_generation = None
        self._live_restore_wake = False
        self._live_capture_pending = False
        self._live_idle_timer = QTimer(self)
        self._live_idle_timer.setInterval(500)
        self._live_idle_timer.timeout.connect(self._check_live_idle_timeout)
        self._microphone_handoff_generation = 0
        self._pending_microphone_target = None
        self.active_inference: Optional[InferenceWorker] = None
        self._inference_workers = set()
        self._request_generation = 0
        self._active_stream_label = None
        self._active_generation_cancel = None
        self._active_task_cancel_event = None
        self._background_workers = {}
        self._apps_inventory = []
        self._gaming_transition_pending = False
        self._gaming_shutdown_requested = False
        self._gaming_transition_checkpoint = None
        self._model_switch_pending = False
        self._model_discovery_pending = False
        self._model_discovery_result_handled = False
        self._work_layout_generation = 0
        self._work_layout_snapshot = None

        self._notification_toasts = {}
        self._notification_toast_queue = []
        self._notification_queued_ids = set()
        self._notification_dialog = None
        self._notification_history_list = None
        self._notification_unread_label = None
        self._notification_empty_label = None
        self._notification_storage_error_reported = False
        self._notification_unread_count = 0
        self._reminder_poll_error_reported = False
        self._build_ui()
        self._sync_mode_ui("standard")
        self.broker.activate_mode("standard")
        self._browser_request_counter = 0
        self._browser_requests = {}
        self._browser_proposal = None
        self._browser_workflow_requests = {}
        self._browser_pending_workflow_context = None
        self.browser_worker = BrowserTaskWorker(
            self,
            coordinator=self._emergency_stop_coordinator,
            planner_client=self.ollama,
        )
        self.browser_worker.completed.connect(self._on_browser_completed)
        self.browser_worker.failed.connect(self._on_browser_failed)
        self.browser_worker.start()
        self._browser_poll_enabled = True
        self.browser_status_timer = QTimer(self)
        self.browser_status_timer.setInterval(4000)
        self.browser_status_timer.timeout.connect(self._refresh_browser_status_if_idle)
        self.browser_status_timer.start()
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
        self._render_recent_chats()
        self._load_active_chat()
        self._render_reminders()
        app = QApplication.instance()
        if app is not None:
            for screen in app.screens():
                screen.availableGeometryChanged.connect(self._on_screen_topology_changed)
            app.screenAdded.connect(lambda screen: screen.availableGeometryChanged.connect(self._on_screen_topology_changed))
            app.screenRemoved.connect(self._on_screen_topology_changed)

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
        self.notification_timer = QTimer(self)
        self.notification_timer.timeout.connect(self._poll_notifications)
        self.notification_timer.start(1000)
        self._poll_notifications()
        self._poll_due_reminders()

    def _save_settings(self):
        payload = {
            **self.theme_cfg,
            "profile": self.profile_cfg,
            "floating_orb_enabled": bool(self.floating_orb_enabled),
            "floating_orb_size": int(self.floating_orb_size),
            "floating_orb_position": {"x": int(self.floating_orb_position.x()), "y": int(self.floating_orb_position.y())},
        }
        LocalStore.save(SETTINGS_FILE, payload)
        try:
            save_config_updates({"vice_ui_personalization": dict(self.personalization_cfg)})
        except Exception as exc:
            self.statusBar().showMessage(
                f"Response preferences could not be saved: {safe_user_error(exc)}",
                8000,
            )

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
        self.left_sidebar.setMaximumWidth(236)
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
        self.nav_icon_cache: Dict[tuple, QIcon] = {}
        nav_specs = [
            ("voice", "Voice"),
            ("chats", "Chats"),
            ("applications", "Applications"),
            ("connectors", "Connectors"),
            ("skills", "Skills"),
            ("reminders", "Reminders"),
            ("tools", "Tools"),
        ]
        for key, label in nav_specs:
            if key == "chats":
                row = QHBoxLayout()
                row.setSpacing(2)
                btn = QPushButton(label)
                btn.setObjectName("NavBtn")
                btn.setIconSize(QSize(19, 19))
                btn.setIcon(self._sidebar_icon(key, False))
                btn.setProperty("full_label", label)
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
                sub_lay.setSpacing(8)

                # Match the primary navigation row geometry; do not make New Chat
                # Keep the New Chat row visually consistent with other navigation items.
                self.new_chat_btn = QPushButton("+ New Chat")
                self.new_chat_btn.setObjectName("NavBtn")
                self.new_chat_btn.setFixedHeight(42)
                self.new_chat_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
                self.new_chat_btn.clicked.connect(self._create_new_chat)
                sub_lay.addWidget(self.new_chat_btn)

                # Recent history is a visually distinct panel. Only its list
                # scrolls; the main navigation and profile controls stay fixed.
                self.recent_panel = QFrame()
                self.recent_panel.setObjectName("RecentChatsPanel")
                recent_panel_lay = QVBoxLayout(self.recent_panel)
                recent_panel_lay.setContentsMargins(9, 8, 9, 8)
                recent_panel_lay.setSpacing(7)

                recent_header = QHBoxLayout()
                recent_header.setContentsMargins(0, 0, 0, 0)
                recent_header.setSpacing(6)
                sub_hdr = QLabel("Recent")
                sub_hdr.setObjectName("RecentChatsHeading")
                sub_hdr.setStyleSheet("color: #94A3B8; font-size: 11px; font-weight: 600;")
                recent_header.addWidget(sub_hdr)
                recent_header.addStretch(1)
                self.recent_search = QLineEdit()
                self.recent_search.setObjectName("RecentChatsSearch")
                self.recent_search.setPlaceholderText("Search chats")
                self.recent_search.setClearButtonEnabled(True)
                self.recent_search.setFixedHeight(30)
                self.recent_search.setMaximumWidth(142)
                self.recent_search.setToolTip("Filter recent chats by title")
                self.recent_search.textChanged.connect(self._filter_recent_chats)
                recent_header.addWidget(self.recent_search)
                recent_panel_lay.addLayout(recent_header)

                self.recent_list = QListWidget()
                self.recent_list.setObjectName("RecentChatsList")
                self.recent_list.setSpacing(4)
                self.recent_list.setMaximumHeight(220)
                self.recent_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
                self.recent_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
                self.recent_list.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
                self.recent_list.setUniformItemSizes(True)
                self.recent_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                self.recent_list.customContextMenuRequested.connect(self._show_chat_context_menu)
                self.recent_list.itemClicked.connect(self._on_recent_clicked)
                recent_panel_lay.addWidget(self.recent_list)

                self.recent_empty_lbl = QLabel("No recent chats")
                self.recent_empty_lbl.setObjectName("RecentChatsEmpty")
                self.recent_empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.recent_empty_lbl.setStyleSheet("color: #64748B; font-size: 11px; padding: 8px;")
                self.recent_empty_lbl.hide()
                recent_panel_lay.addWidget(self.recent_empty_lbl)
                sub_lay.addWidget(self.recent_panel)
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

        self.notifications_btn = QPushButton("Notifications")
        self.notifications_btn.setObjectName("NotificationsBtn")
        self.notifications_btn.clicked.connect(self._open_notifications_panel)
        right_lay.addWidget(self.notifications_btn)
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


    def _notify_event(self, title, message, severity="info", source="system"):
        """Best-effort UI adapter; notification storage failures never break the task callback."""
        try:
            notify(title, message, severity=severity, source=source)
        except Exception as exc:
            self.statusBar().showMessage(
                f"Notification could not be saved: {safe_user_error(exc)}", 8000
            )

    def _update_notifications_button(self, unread=None):
        # Never query SQLite from the GUI thread. Timer-driven polling supplies
        # this cached count from FunctionWorker.
        if unread is not None:
            try:
                self._notification_unread_count = max(0, int(unread))
            except (TypeError, ValueError):
                pass
        unread = self._notification_unread_count
        self.notifications_btn.setText(
            f"Notifications · {unread}" if unread else "Notifications"
        )
        self.notifications_btn.setToolTip(
            f"{unread} unread notification(s)" if unread else "Open notification history"
        )

    def _read_notification_poll_state(self):
        return {
            "pending": database.list_pending_notification_toasts(limit=100),
            "unread": database.unread_notification_count(),
        }

    def _apply_notification_poll_state(self, result):
        state = result if isinstance(result, dict) else {}
        pending = list(state.get("pending") or [])
        added = False
        for item in pending:
            notification_id = str(item.get("id", ""))
            if notification_id and notification_id not in self._notification_queued_ids:
                self._notification_toast_queue.append(item)
                self._notification_queued_ids.add(notification_id)
                added = True
        self._update_notifications_button(state.get("unread", 0))
        self._show_next_notification_toasts()
        if added and self._notification_dialog is not None and self._notification_dialog.isVisible():
            self._refresh_notification_history_dialog()
        self._notification_storage_error_reported = False

    def _poll_notifications(self):
        # SQLite can be busy during backups, restores or other worker operations.
        # Keep that wait outside Qt's event loop so mic/orb controls stay responsive.
        self._start_background_job("notification_poll", self._read_notification_poll_state)

    def _read_due_reminder_notifications(self):
        delivered = []
        for item in due_reminders():
            content = str(item.get("content") or item.get("title") or "Reminder")
            notify("Reminder", content, severity="info", source="reminder", windows_toast=False)
            delivered.append({
                "title": "Reminder", "message": content,
                "status": f"Reminder due: {content}",
            })
        for item in due_recurring_reminders():
            content = str(item.get("content") or item.get("title") or "Recurring reminder")
            next_due = str(item.get("next_due_at") or "")
            notify("Recurring reminder", content, severity="info", source="reminder", windows_toast=False)
            delivered.append({
                "title": "Recurring reminder", "message": content,
                "status": f"Recurring reminder due: {content}" +
                          (f" · next: {next_due}" if next_due else ""),
            })
        return delivered

    def _load_reminder_lists(self):
        return {"reminders": get_reminders(), "recurring": get_recurring_reminders()}

    def _apply_due_reminder_notifications(self, result):
        self._reminder_poll_error_reported = False
        delivered = list(result or [])
        try:
            windows_toast_enabled = load_config().get("windows_notifications_enabled", False) is True
        except Exception:
            windows_toast_enabled = False
        for item in delivered:
            self.statusBar().showMessage(str(item.get("status") or "Reminder due."), 15000)
            QApplication.beep()
            if windows_toast_enabled:
                try:
                    show_windows_toast(item.get("title", "Reminder"), item.get("message", ""))
                except Exception:
                    pass
        if delivered:
            self._start_background_job("reminder_refresh", self._load_reminder_lists)

    def _apply_reminder_lists(self, result):
        state = result if isinstance(result, dict) else {}
        self.reminders = list(state.get("reminders") or [])
        self.recurring_reminders = list(state.get("recurring") or [])
        self._render_reminders()

    def _show_next_notification_toasts(self):
        # Do not let a five-second toast expire invisibly while VICE is minimized
        # or before the main window has been shown for the first time.
        if self.isMinimized() or not self.isVisible() or self._orb_transition_pending:
            return
        while self._notification_toast_queue and len(self._notification_toasts) < 3:
            item = self._notification_toast_queue.pop(0)
            notification_id = str(item.get("id", ""))
            if not notification_id or notification_id in self._notification_toasts:
                continue
            toast = NotificationToast(item, self)
            toast.dismissed.connect(self._on_notification_toast_dismissed)
            toast.setFixedWidth(350)
            toast.adjustSize()
            self._notification_toasts[notification_id] = toast
            toast.show()
            toast.raise_()
        self._relayout_notification_toasts()

    def _relayout_notification_toasts(self):
        if not hasattr(self, "_notification_toasts"):
            return
        workspace_right = self.stack.geometry().right() if hasattr(self, "stack") else 0
        x = max(12, workspace_right - 362) if workspace_right > 400 else max(12, self.width() - 370)
        y = 68
        for toast in self._notification_toasts.values():
            toast.adjustSize()
            height = max(76, toast.sizeHint().height())
            toast.setGeometry(x, y, 350, height)
            toast.raise_()
            y += height + 9

    def _on_notification_toast_dismissed(self, notification_id):
        self._start_background_job(
            f"notification_toast_dismiss:{notification_id}",
            lambda: database.mark_notification_toast_dismissed(notification_id),
        )
        toast = self._notification_toasts.pop(str(notification_id), None)
        self._notification_queued_ids.discard(str(notification_id))
        if toast is not None:
            toast.deleteLater()
        self._show_next_notification_toasts()
        self._update_notifications_button()

    def _mark_all_notifications_read_and_load_history(self):
        database.mark_all_notifications_read()
        return self._load_notification_history()

    def _open_notifications_panel(self):
        self._update_notifications_button(0)
        if self._notification_dialog is not None and self._notification_dialog.isVisible():
            self._start_background_job(
                "notification_mark_read", self._mark_all_notifications_read_and_load_history
            )
            self._notification_dialog.raise_()
            self._notification_dialog.activateWindow()
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("VICE Notifications")
        dialog.resize(560, 620)
        dialog.setModal(False)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        dialog.setStyleSheet(
            "QDialog { background: #0C1018; color: #EDF2FA; }"
            "QLabel { background: transparent; color: #EDF2FA; }"
            "QListWidget { background: #111622; border: 1px solid rgba(255,255,255,0.10);"
            " border-radius: 12px; padding: 7px; }"
            "QPushButton { background: #171E2E; border: 1px solid rgba(255,255,255,0.12);"
            " border-radius: 8px; padding: 7px 11px; color: #EDF2FA; }"
            "QPushButton:hover { border-color: #00E5FF; }"
        )
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(10)
        header = QHBoxLayout()
        heading = QLabel("Notification history")
        heading.setStyleSheet("font-size: 17px; font-weight: 700;")
        self._notification_unread_label = QLabel("0 unread")
        self._notification_unread_label.setStyleSheet("color: #00E5FF; font-size: 11px;")
        clear_btn = QPushButton("Clear all")
        clear_btn.clicked.connect(self._clear_notification_history)
        header.addWidget(heading)
        header.addStretch()
        header.addWidget(self._notification_unread_label)
        header.addWidget(clear_btn)
        layout.addLayout(header)
        self._notification_history_list = QListWidget()
        self._notification_history_list.setSpacing(7)
        layout.addWidget(self._notification_history_list, 1)
        self._notification_empty_label = QLabel("No notifications yet.")
        self._notification_empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._notification_empty_label.setStyleSheet("color: #94A3B8; padding: 18px;")
        layout.addWidget(self._notification_empty_label)
        self._notification_dialog = dialog
        dialog.finished.connect(self._on_notification_dialog_closed)
        self._start_background_job(
            "notification_mark_read", self._mark_all_notifications_read_and_load_history
        )
        dialog.show()
        dialog.raise_()

    def _on_notification_dialog_closed(self, *_args):
        self._notification_dialog = None
        self._notification_history_list = None
        self._notification_unread_label = None
        self._notification_empty_label = None

    def _load_notification_history(self):
        return {
            "records": database.list_notifications(limit=200),
            "unread": database.unread_notification_count(),
        }

    def _refresh_notification_history_dialog(self):
        if self._notification_history_list is None:
            return
        self._start_background_job("notification_history", self._load_notification_history)

    def _apply_notification_history(self, result):
        if self._notification_history_list is None:
            return
        result = result if isinstance(result, dict) else {}
        records = list(result.get("records") or [])
        self._notification_history_list.clear()
        self._notification_empty_label.setVisible(not records)
        for record in records:
            row = QFrame()
            row.setObjectName("NotificationHistoryRow")
            row.setStyleSheet(
                "QFrame#NotificationHistoryRow { background: rgba(23,30,46,0.92);"
                " border: 1px solid rgba(148,163,184,0.16); border-radius: 10px; }"
                "QLabel { background: transparent; color: #E2E8F0; }"
            )
            row_layout = QVBoxLayout(row)
            row_layout.setContentsMargins(11, 9, 10, 9)
            row_layout.setSpacing(5)
            top = QHBoxLayout()
            severity = str(record.get("severity", "info")).lower()
            severity_colors = {
                "success": "#10B981", "warning": "#F59E0B",
                "error": "#F43F5E", "info": "#00E5FF",
            }
            badge_text = f"NEW · {severity.upper()}" if not record.get("read_at") else severity.upper()
            badge = QLabel(badge_text)
            badge.setStyleSheet(
                f"color: {severity_colors.get(severity, '#00E5FF')};"
                " font-size: 9px; font-weight: 800;"
            )
            title = QLabel(str(record.get("title") or "VICE notification"))
            title.setTextFormat(Qt.TextFormat.PlainText)
            title.setWordWrap(True)
            title.setStyleSheet("font-weight: 700; font-size: 12px;")
            raw_timestamp = str(record.get("created_at") or "")
            try:
                parsed_timestamp = datetime.datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00"))
                if parsed_timestamp.tzinfo is None:
                    parsed_timestamp = parsed_timestamp.replace(tzinfo=datetime.timezone.utc)
                timestamp = parsed_timestamp.astimezone().strftime("%d %b %Y, %I:%M:%S %p")
            except (TypeError, ValueError):
                timestamp = raw_timestamp.replace("T", " ")[:19]
            time_label = QLabel(timestamp)
            time_label.setStyleSheet("color: #64748B; font-size: 9px;")
            dismiss_btn = QPushButton("Dismiss")
            dismiss_btn.setFixedHeight(26)
            notification_id = str(record.get("id", ""))
            dismiss_btn.clicked.connect(
                lambda _=False, nid=notification_id: self._dismiss_notification_from_history(nid)
            )
            top.addWidget(badge)
            top.addWidget(title, 1)
            top.addWidget(time_label)
            top.addWidget(dismiss_btn)
            row_layout.addLayout(top)
            message = QLabel(str(record.get("message") or ""))
            message.setTextFormat(Qt.TextFormat.PlainText)
            message.setWordWrap(True)
            message.setStyleSheet("font-size: 11px;")
            row_layout.addWidget(message)
            source = QLabel(f"Source · {record.get('source', 'system')}")
            source.setTextFormat(Qt.TextFormat.PlainText)
            source.setStyleSheet("color: #64748B; font-size: 9px;")
            row_layout.addWidget(source)
            item = QListWidgetItem()
            item.setSizeHint(row.sizeHint())
            self._notification_history_list.addItem(item)
            self._notification_history_list.setItemWidget(item, row)
        unread = result.get("unread", 0)
        self._update_notifications_button(unread)
        if self._notification_unread_label is not None:
            self._notification_unread_label.setText(f"{self._notification_unread_count} unread")

    def _dismiss_notification_from_history(self, notification_id):
        database.dismiss_notification(notification_id)
        self._notification_toast_queue = [
            item for item in self._notification_toast_queue
            if str(item.get("id", "")) != str(notification_id)
        ]
        self._notification_queued_ids.discard(str(notification_id))
        toast = self._notification_toasts.pop(str(notification_id), None)
        if toast is not None:
            toast.close()
            toast.deleteLater()
        self._refresh_notification_history_dialog()
        self._update_notifications_button()
        self._show_next_notification_toasts()

    def _clear_notification_history(self):
        answer = QMessageBox.question(
            self,
            "Clear notification history",
            "Permanently clear all saved VICE notifications?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        database.clear_notifications()
        self._notification_toast_queue.clear()
        self._notification_queued_ids.clear()
        for toast in tuple(self._notification_toasts.values()):
            toast.close()
            toast.deleteLater()
        self._notification_toasts.clear()
        self._refresh_notification_history_dialog()
        self._update_notifications_button()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._relayout_notification_toasts()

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
            m_btn = QPushButton(f"  {m_label}")
            m_btn.setObjectName("ModeTabBtn")
            m_btn.setFixedHeight(36)
            m_btn.setMinimumWidth(0)
            m_btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            m_btn.setIconSize(QSize(18, 18))
            m_btn.setIcon(mode_icon_for_state(m_id, m_id == "standard"))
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
        self._game_icon_provider = QFileIconProvider()
        self._game_icon_cache = {}
        self.games_search = QLineEdit()
        self.games_search.setPlaceholderText("Search your installed and added games…")
        self.games_search.textChanged.connect(self._filter_games)
        self.games_list = QListWidget()
        self.games_list.setViewMode(QListView.ViewMode.IconMode)
        self.games_list.setResizeMode(QListView.ResizeMode.Adjust)
        self.games_list.setMovement(QListView.Movement.Static)
        self.games_list.setWrapping(True)
        self.games_list.setWordWrap(True)
        self.games_list.setIconSize(QSize(52, 52))
        self.games_list.setGridSize(QSize(136, 112))
        self.games_list.setSpacing(8)
        self.games_list.setUniformItemSizes(True)
        self.games_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.games_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.games_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.games_list.setMinimumHeight(190)
        self.games_list.itemClicked.connect(
            lambda item: self._launch_game_by_id(item.data(Qt.ItemDataRole.UserRole))
        )
        self.games_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.games_list.customContextMenuRequested.connect(self._show_game_context_menu)
        self.games_list.itemSelectionChanged.connect(self._update_game_action_buttons)
        self.games_empty_lbl = QLabel("No installed games found yet. Add a game to build your library.")
        self.games_empty_lbl.setWordWrap(True)
        self.games_empty_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
        gp_btns = QHBoxLayout()
        self.add_game_btn = QPushButton("+ Add Game")
        self.add_game_btn.clicked.connect(self._add_custom_game_dialog)
        self.remove_game_btn = QPushButton("Remove Added Game")
        self.remove_game_btn.setEnabled(False)
        self.remove_game_btn.clicked.connect(self._remove_selected_game)
        self.open_game_btn = QPushButton("Launch Selected Game")
        self.open_game_btn.setObjectName("PrimaryBtn")
        self.open_game_btn.clicked.connect(self._launch_selected_game)
        gp_btns.addWidget(self.add_game_btn)
        gp_btns.addWidget(self.remove_game_btn)
        gp_btns.addStretch()
        gp_btns.addWidget(self.open_game_btn)
        gp_lay.addWidget(self.games_search)
        gp_lay.addWidget(self.games_list, 1)
        gp_lay.addWidget(self.games_empty_lbl)
        gp_lay.addLayout(gp_btns)
        md_lay.addWidget(self.gaming_panel)

        # Work Split sub-panel
        self.work_panel = QWidget()
        wp_lay = QHBoxLayout(self.work_panel)
        wp_lay.setContentsMargins(0, 0, 0, 0)
        wp_lay.setSpacing(8)
        wp_lbl = QLabel("Open ChatGPT and VS Code. VICE arranges them side by side when both windows are visible; prior positions are restored when you leave Work Mode.")
        wp_lbl.setWordWrap(True)
        wp_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
        self.work_chatgpt_btn = QPushButton("Open ChatGPT")
        self.work_chatgpt_btn.clicked.connect(self._open_work_chatgpt)
        self.work_vscode_btn = QPushButton("Open VS Code")
        self.work_vscode_btn.clicked.connect(self._open_work_vscode)
        wp_lay.addWidget(wp_lbl, 1)
        wp_lay.addWidget(self.work_chatgpt_btn)
        wp_lay.addWidget(self.work_vscode_btn)
        md_lay.addWidget(self.work_panel)

        # Study Focus Timer sub-panel. State is persisted and never reset merely
        # because the user switches modes or reopens the Study panel.
        self.study_panel = QWidget()
        sp_lay = QHBoxLayout(self.study_panel)
        sp_lay.setContentsMargins(0, 0, 0, 0)
        sp_lay.setSpacing(10)
        self.study_seconds = 25 * 60
        self.study_running = False
        self.study_deadline = None
        self.study_timer_lbl = QLabel("25:00")
        self.study_timer_lbl.setStyleSheet("font-family: Consolas; font-size: 18px; font-weight: 700;")
        self.study_toggle_btn = QPushButton("Start Timer")
        self.study_toggle_btn.clicked.connect(self._toggle_study_timer)
        self.study_reset_btn = QPushButton("Reset")
        self.study_reset_btn.clicked.connect(self._reset_study_timer)
        sp_lay.addWidget(self.study_timer_lbl)
        sp_lay.addStretch()
        sp_lay.addWidget(self.study_toggle_btn)
        sp_lay.addWidget(self.study_reset_btn)
        md_lay.addWidget(self.study_panel)

        self.study_qtimer = QTimer(self)
        self.study_qtimer.timeout.connect(self._tick_study_timer)
        self._restore_study_timer_state()

        # Coding Mode prepares the installed editor without installing tools.
        self.coding_panel = QWidget()
        cp_lay = QHBoxLayout(self.coding_panel)
        cp_lay.setContentsMargins(0, 0, 0, 0)
        cp_lay.setSpacing(8)
        self.coding_status_lbl = QLabel("Reasoning mode is available. Choose a project folder to open it in VS Code.")
        self.coding_status_lbl.setWordWrap(True)
        self.coding_status_lbl.setStyleSheet("color: #94A3B8; font-size: 12px;")
        self.coding_vscode_btn = QPushButton("Open VS Code")
        self.coding_vscode_btn.clicked.connect(self._open_work_vscode)
        self.coding_project_btn = QPushButton("Open Project Folder…")
        self.coding_project_btn.clicked.connect(self._open_coding_project)
        cp_lay.addWidget(self.coding_status_lbl, 1)
        cp_lay.addWidget(self.coding_vscode_btn)
        cp_lay.addWidget(self.coding_project_btn)
        md_lay.addWidget(self.coding_panel)

        # Relax mode uses reversible power settings and existing Windows media keys.
        self.relax_panel = QWidget()
        rp_lay = QHBoxLayout(self.relax_panel)
        rp_lay.setContentsMargins(0, 0, 0, 0)
        rp_lay.setSpacing(8)
        media_note = QLabel("Power saver is applied only when Windows confirms it; media playback state is not independently verified.")
        media_note.setWordWrap(True)
        media_note.setStyleSheet("color: #8892a8; font-size: 11px;")
        self.relax_videos_btn = QPushButton("Open Videos Folder")
        self.relax_videos_btn.clicked.connect(self._open_videos_folder)
        rp_lay.addWidget(media_note, 1)
        rp_lay.addWidget(self.relax_videos_btn)
        for act_id, lbl in [("play_pause", "Play / Pause"), ("volume_down", "Vol -"), ("volume_up", "Vol +"), ("mute", "Mute")]:
            b = QPushButton(lbl)
            b.setToolTip("Sends an allowlisted Windows media key; playback state may not be observable.")
            b.clicked.connect(lambda _=False, a=act_id: self._run_media_control(a))
            rp_lay.addWidget(b)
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
        self.chat_provider_box = QComboBox()
        self.chat_provider_box.addItem("Local AI", "local")
        self.chat_provider_box.addItem("Automatic Cloud", "freellmapi")
        self.chat_provider_box.addItem("Direct API", "openai")
        self.chat_provider_box.setFixedWidth(142)
        self.chat_provider_box.setToolTip(
            "Local AI uses Ollama. Automatic Cloud uses the FreeLLMAPI vice-free chain. "
            "Direct API uses your OpenAI key. Private Mode blocks both cloud choices."
        )
        ai_settings = load_config()
        initial_ai_mode = "local" if ai_settings.get("private_mode_enabled") is True else ai_settings.get("ai_mode", "local")
        initial_ai_index = self.chat_provider_box.findData(initial_ai_mode)
        if initial_ai_index >= 0:
            self.chat_provider_box.setCurrentIndex(initial_ai_index)
        self.chat_provider_box.currentIndexChanged.connect(self._on_ai_mode_changed)
        self._sync_ai_mode_controls()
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
        c_lay.addWidget(self.chat_provider_box)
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
    # APPLICATIONS, CONNECTORS, SKILLS, REMINDERS
    # =========================================================================
    def _build_applications_page(self):
        # Normal applications use this tile catalog; installed games stay in Gaming Mode.
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(14)

        top = QHBoxLayout()
        heading = QLabel("Applications")
        heading.setStyleSheet("font-size: 22px; font-weight: 600;")
        self.apps_rescan_btn = QPushButton("Rescan Host")
        self.apps_rescan_btn.clicked.connect(self._refresh_apps)
        top.addWidget(heading)
        top.addStretch()
        top.addWidget(self.apps_rescan_btn)
        lay.addLayout(top)

        self.apps_status_lbl = QLabel("Application inventory has not been scanned yet.")
        self.apps_status_lbl.setWordWrap(True)
        lay.addWidget(self.apps_status_lbl)

        search_row = QHBoxLayout()
        self.apps_search = QLineEdit()
        self.apps_search.setPlaceholderText("Search installed applications…")
        self.apps_search.setClearButtonEnabled(True)
        self.apps_search.setAccessibleName("Search installed applications")
        self.apps_search.textChanged.connect(self._filter_apps)
        self.apps_show_support_chk = QCheckBox("Show system/support tools")
        self.apps_show_support_chk.setToolTip(
            "Include help, installer, maintenance and administrative shortcuts without removing them from the inventory."
        )
        self.apps_show_support_chk.toggled.connect(
            lambda _checked: self._filter_apps(self.apps_search.text())
        )
        search_row.addWidget(self.apps_search, 1)
        search_row.addWidget(self.apps_show_support_chk)
        lay.addLayout(search_row)

        self.apps_list = QListWidget()
        self.apps_list.setVisible(False)
        self.apps_list.setViewMode(QListView.ViewMode.IconMode)
        self.apps_list.setFlow(QListView.Flow.LeftToRight)
        self.apps_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.apps_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.apps_list.setResizeMode(QListView.ResizeMode.Adjust)
        self.apps_list.setMovement(QListView.Movement.Static)
        self.apps_list.setWrapping(True)
        self.apps_list.setWordWrap(True)
        self.apps_list.setIconSize(QSize(56, 56))
        self.apps_list.setGridSize(QSize(136, 124))
        self.apps_list.setSpacing(10)
        self.apps_list.setUniformItemSizes(True)
        self.apps_list.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.apps_list.setAccessibleName("Installed application tiles")
        self.apps_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.apps_list.customContextMenuRequested.connect(self._show_app_context_menu)
        self.apps_list.itemClicked.connect(self._launch_selected_app)

        self.apps_empty_lbl = QLabel("No applications have been discovered yet.")
        self.apps_empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.apps_empty_lbl.setWordWrap(True)
        self.apps_empty_lbl.setMinimumHeight(72)
        self.apps_empty_lbl.setVisible(True)

        card = QFrame()
        card.setObjectName("Card")
        c_lay = QVBoxLayout(card)
        c_lay.setContentsMargins(12, 12, 12, 12)
        c_lay.addWidget(self.apps_empty_lbl)
        c_lay.addWidget(self.apps_list, 1)
        lay.addWidget(card, 1)

        launch_btn = QPushButton("Launch Selected Application")
        launch_btn.setObjectName("PrimaryBtn")
        launch_btn.setToolTip("Launch the selected application tile.")
        launch_btn.clicked.connect(lambda: self._launch_selected_app())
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
        subtitle = QLabel("Real VICE capabilities, connected to your explicitly enabled Chrome or Edge profile, policy broker, document reader and local model.")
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
        status_lay.addWidget(QLabel("VICE real browser · your Chrome / Edge tabs"))
        agent_help = QLabel(
            "Use Chat or Voice for multi-step browser tasks: open and switch tabs, search websites, "
            "inspect pages, interact with safe controls, and close tabs. This workspace also lists "
            "your open tabs and provides manual controls for common page actions and approvals."
        )
        agent_help.setWordWrap(True)
        agent_help.setStyleSheet("color: #94A3B8; font-size: 11px;")
        status_lay.addWidget(agent_help)
        self.browser_status_lbl = QLabel("Waiting for your connected Chrome or Edge browser")
        self.browser_status_lbl.setWordWrap(True)
        status_lay.addWidget(self.browser_status_lbl)
        self.browser_bridge_setup_lbl = QLabel("Install the VICE Real Browser Control extension from browser-extension, then paste the setup token shown here into its options.")
        self.browser_bridge_setup_lbl.setWordWrap(True)
        self.browser_bridge_setup_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        status_lay.addWidget(self.browser_bridge_setup_lbl)
        url_row = QHBoxLayout()
        self.browser_url_input = QLineEdit("https://www.google.com/")
        self.browser_url_input.setPlaceholderText("https://example.com")
        self.browser_open_btn = QPushButton("Open / Navigate")
        self.browser_open_btn.setObjectName("PrimaryBtn")
        self.browser_open_btn.clicked.connect(self._propose_browser_navigate)
        self.browser_new_tab_btn = QPushButton("Open New Tab")
        self.browser_new_tab_btn.clicked.connect(self._propose_browser_new_tab)
        url_row.addWidget(self.browser_url_input, 1)
        url_row.addWidget(self.browser_open_btn)
        url_row.addWidget(self.browser_new_tab_btn)
        status_lay.addLayout(url_row)
        controls = QHBoxLayout()
        self.browser_inspect_btn = QPushButton("Inspect Page")
        self.browser_inspect_btn.clicked.connect(lambda: self._submit_browser("inspect"))
        self.browser_allow_btn = QPushButton("Approve Domain")
        self.browser_allow_btn.clicked.connect(self._propose_browser_allow_domain)
        self.browser_stop_btn = QPushButton("Stop Operation")
        self.browser_stop_btn.clicked.connect(self._cancel_browser_operation)
        self.browser_close_btn = QPushButton("Disconnect VICE")
        self.browser_close_btn.clicked.connect(self._propose_browser_close)
        self.browser_reconnect_btn = QPushButton("Reconnect Extension")
        self.browser_reconnect_btn.setEnabled(False)
        self.browser_reconnect_btn.clicked.connect(self._reconnect_browser_extension)
        for button in (
            self.browser_inspect_btn, self.browser_allow_btn, self.browser_stop_btn,
            self.browser_close_btn, self.browser_reconnect_btn,
        ):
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
            "VICE uses your existing Chrome / Edge sign-in session"
        )
        self.browser_persistence_chk.setToolTip(
            "VICE does not copy, export, or delete your browser cookies or saved passwords."
        )
        self.browser_persistence_chk.setEnabled(False)
        self.browser_persistence_chk.hide()
        self.browser_clear_profile_btn = QPushButton("Clear Stored Session Data")
        self.browser_clear_profile_btn.setEnabled(False)
        self.browser_clear_profile_btn.hide()
        self.browser_clear_profile_btn.setToolTip(
            "Requires the browser closed and session persistence disabled. This permanently deletes the stored VICE browser profile, including its cookies and site data."
        )
        self.browser_clear_profile_btn.setEnabled(False)
        persistence_row.addWidget(self.browser_persistence_chk, 1)
        persistence_row.addWidget(self.browser_clear_profile_btn)
        status_lay.addLayout(persistence_row)
        self.browser_persistence_note = QLabel(
            "Your existing browser tabs and sign-in sessions stay in Chrome / Edge. VICE only controls tabs through the extension you enable."
        )
        self.browser_persistence_note.setWordWrap(True)
        self.browser_persistence_note.hide()
        status_lay.addWidget(self.browser_persistence_note)
        lay.addWidget(status_card)

        inventory_card = QFrame()
        inventory_card.setObjectName("Card")
        inventory_lay = QVBoxLayout(inventory_card)
        inventory_lay.addWidget(QLabel("Open tabs in your connected browser"))
        self.browser_tabs_list = QListWidget()
        self.browser_tabs_list.setMaximumHeight(105)
        self.browser_tabs_list.currentItemChanged.connect(self._on_browser_tab_selected)
        inventory_lay.addWidget(self.browser_tabs_list)
        browser_tab_actions = QHBoxLayout()
        self.browser_switch_tab_btn = QPushButton("Switch to Selected Tab")
        self.browser_switch_tab_btn.setEnabled(False)
        self.browser_switch_tab_btn.clicked.connect(self._switch_browser_tab)
        self.browser_close_tab_btn = QPushButton("Close Selected Tab")
        self.browser_close_tab_btn.setEnabled(False)
        self.browser_close_tab_btn.clicked.connect(self._close_browser_tab)
        browser_tab_actions.addWidget(self.browser_switch_tab_btn)
        browser_tab_actions.addWidget(self.browser_close_tab_btn)
        inventory_lay.addLayout(browser_tab_actions)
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
        self.browser_sensitive_type_btn = QPushButton("Type Contact (Approval)")
        self.browser_select_btn = QPushButton("Select Option")
        self.browser_toggle_btn = QPushButton("Toggle Control")
        self.browser_submit_btn = QPushButton("Submit Form (Approval)")
        self.browser_sensitive_type_btn.clicked.connect(self._propose_browser_sensitive_type)
        self.browser_select_btn.clicked.connect(self._propose_browser_select)
        self.browser_toggle_btn.clicked.connect(self._propose_browser_toggle)
        self.browser_submit_btn.clicked.connect(self._propose_browser_submit)
        control_row = QHBoxLayout()
        for button in (
            self.browser_sensitive_type_btn, self.browser_select_btn,
            self.browser_toggle_btn, self.browser_submit_btn,
        ):
            button.setEnabled(False)
            control_row.addWidget(button)
        for button in (self.browser_click_btn, self.browser_type_btn, self.browser_search_btn):
            button.setEnabled(False)
            action_row.addWidget(button)
        inventory_lay.addLayout(action_row)
        inventory_lay.addLayout(control_row)
        page_action_row = QHBoxLayout()
        self.browser_scroll_up_btn = QPushButton("Scroll Up")
        self.browser_scroll_down_btn = QPushButton("Scroll Down")
        self.browser_wait_btn = QPushButton("Wait 1 Second")
        self.browser_tab_key_btn = QPushButton("Press Tab")
        self.browser_scroll_up_btn.clicked.connect(lambda: self._propose_browser_scroll("up"))
        self.browser_scroll_down_btn.clicked.connect(lambda: self._propose_browser_scroll("down"))
        self.browser_wait_btn.clicked.connect(self._propose_browser_wait)
        self.browser_tab_key_btn.clicked.connect(lambda: self._submit_browser("propose_keypress", key="Tab"))
        for button in (
            self.browser_scroll_up_btn, self.browser_scroll_down_btn,
            self.browser_wait_btn, self.browser_tab_key_btn,
        ):
            button.setEnabled(False)
            page_action_row.addWidget(button)
        inventory_lay.addLayout(page_action_row)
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
        self.document_extract_btn = QPushButton("Read Selected Document")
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
        self.document_approve_btn.setVisible(False)
        self.document_reject_btn = QPushButton("Reject")
        self.document_reject_btn.setEnabled(False)
        self.document_reject_btn.clicked.connect(self._reject_document_read)
        self.document_reject_btn.setVisible(False)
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
        self.document_clear_btn = QPushButton("Clear Workspace")
        self.document_clear_btn.clicked.connect(self._clear_document_workspace)
        export_row.addWidget(self.document_clear_btn)
        export_row.addStretch()
        analysis_lay.addLayout(export_row)
        lay.addWidget(analysis_card, 1)
        return page

    def _start_browser_workflow(self, text, surface, chat_obj):
        """Route explicit web commands from Chat and Voice through one browser worker."""
        from vice.browser_planner import is_browser_workflow_request

        browser_open = bool(
            isinstance(getattr(self, "_browser_status", None), dict)
            and self._browser_status.get("open")
        )
        if not is_browser_workflow_request(text, browser_open=browser_open):
            return False
        self._browser_request_counter += 1
        request_id = f"browser-{self._browser_request_counter}"
        self._browser_requests[request_id] = "run_workflow"
        self._browser_workflow_requests[request_id] = {
            "surface": str(surface),
            "chat_obj": chat_obj,
        }
        context_messages = list((chat_obj or {}).get("messages") or [])[-8:]
        try:
            self.browser_worker.submit(
                request_id, "run_workflow",
                request=str(text),
                context_messages=context_messages,
            )
            self.statusBar().showMessage(
                "VICE is working through the browser request and will verify each safe step.",
                7000,
            )
            if surface == "voice":
                self.voice_status_lbl.setText("Working in your Chrome / Edge browser…")
            return True
        except Exception as exc:
            self._browser_requests.pop(request_id, None)
            self._browser_workflow_requests.pop(request_id, None)
            self._record_request_action_result(
                chat_obj,
                str(surface),
                f"VICE could not start the browser workflow: {safe_user_error(exc)}",
            )
            if surface == "voice":
                self.orb.set_orb_state("idle")
            return True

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
            self.browser_status_lbl.setText(f"Browser request failed: {safe_user_error(exc)}")

    def _refresh_browser_status_if_idle(self):
        # Refresh focused-tab identity and extension heartbeat without queueing
        # status behind an active navigation, approval, or browser workflow.
        if not self._browser_poll_enabled:
            return
        if self._browser_requests or self._browser_workflow_requests:
            return
        self._submit_browser("status")

    def _reconnect_browser_extension(self):
        self._browser_poll_enabled = True
        self._submit_browser("reconnect")

    def _propose_browser_navigate(self):
        url = self.browser_url_input.text().strip()
        if not url:
            self.browser_status_lbl.setText("Enter a valid HTTP or HTTPS URL.")
            return
        self._submit_browser("propose_navigate", url=url)

    def _propose_browser_new_tab(self):
        url = self.browser_url_input.text().strip()
        if not url:
            self.browser_status_lbl.setText("Enter a valid HTTP or HTTPS URL for the new tab.")
            return
        self._submit_browser("propose_new_tab", url=url)

    def _on_browser_tab_selected(self, current, _previous):
        data = current.data(Qt.ItemDataRole.UserRole) if current else None
        enabled = bool(data and self._browser_status.get("bridge_connected"))
        self.browser_switch_tab_btn.setEnabled(enabled)
        self.browser_close_tab_btn.setEnabled(enabled)

    def _switch_browser_tab(self):
        item = self.browser_tabs_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if data:
            self._submit_browser("propose_switch_tab", tab_id=data.get("id"))

    def _close_browser_tab(self):
        item = self.browser_tabs_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if data:
            self._submit_browser("propose_close_tab", tab_id=data.get("id"))

    def _render_browser_tabs(self, tabs):
        self.browser_tabs_list.blockSignals(True)
        self.browser_tabs_list.clear()
        focused_row = -1
        for tab in tabs or []:
            if not isinstance(tab, dict):
                continue
            tab_data = dict(tab)
            tab_id = tab_data.get("id", "")
            title = str(tab_data.get("title") or "Untitled tab")
            url = str(tab_data.get("url") or "Restricted or blank page")
            focused = bool(tab_data.get("focused"))
            active_elsewhere = bool(tab_data.get("active")) and not focused
            marker = "● ACTIVE WINDOW" if focused else ("◉ Active in another window" if active_elsewhere else "○")
            item = QListWidgetItem(f"{marker}  {tab_id} · {title} · {url}")
            item.setData(Qt.ItemDataRole.UserRole, tab_data)
            self.browser_tabs_list.addItem(item)
            if focused:
                focused_row = self.browser_tabs_list.count() - 1
        # Default to the actual active tab in the focused window, never the
        # first tab returned from another browser window.
        self.browser_tabs_list.setCurrentRow(focused_row)
        self.browser_tabs_list.blockSignals(False)
        self._on_browser_tab_selected(self.browser_tabs_list.currentItem(), None)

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
        previous = dict(self._browser_status or {})
        previous_active = next(
            (tab for tab in previous.get("tabs", []) if tab.get("focused")), {}
        )
        current_active = next(
            (tab for tab in status.get("tabs", []) if tab.get("focused")), {}
        )
        opened = bool(status.get("bridge_connected"))
        active_page_changed = bool(
            previous.get("bridge_connected") and (
                not opened
                or previous_active.get("id") != current_active.get("id")
                or previous.get("url", "") != status.get("url", "")
            )
        )
        if active_page_changed:
            self.browser_elements_list.clear()
            self.browser_page_preview.setPlainText(
                "The active browser tab changed or disconnected. Inspect the page again before interacting."
            )
        self._browser_status = status
        self._browser_persistent = bool(status.get("persistent"))
        self.browser_persistence_chk.blockSignals(True)
        self.browser_persistence_chk.setChecked(self._browser_persistent)
        self.browser_persistence_chk.blockSignals(False)
        setup_token = str(status.get("setup_token") or "")
        if setup_token:
            self.browser_bridge_setup_lbl.setText("Extension setup token (copy this into the extension options):\n" + setup_token)
        browser_name = str(status.get("connected_browser") or "browser")
        connection_text = f"Connected to your {browser_name}" if opened else "Extension not connected · install it and enable the connection"
        for button in (
            self.browser_open_btn, self.browser_new_tab_btn, self.browser_inspect_btn,
            self.browser_allow_btn, self.browser_close_btn,
        ):
            button.setEnabled(opened)
        self.browser_reconnect_btn.setEnabled(not opened)
        for button in (self.browser_back_btn, self.browser_forward_btn, self.browser_reload_btn):
            button.setEnabled(opened)
        self.browser_clear_profile_btn.setEnabled(not opened and not self._browser_persistent)
        allowed = status.get("allowed_domains") or []
        location = status.get("url") or ("session open" if opened else "session closed")
        domains = ", ".join(str(domain) for domain in allowed[:8])
        suffix = f" · Allowed domains: {domains}" if domains else ""
        self.browser_status_lbl.setText(f"{connection_text} · {location}{suffix}")
        self._render_browser_tabs(status.get("tabs") or [])
        self._on_browser_element_selected(self.browser_elements_list.currentItem(), None)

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

    def _propose_browser_sensitive_type(self):
        item = self.browser_elements_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not data:
            return
        value, accepted = QInputDialog.getText(
            self, "Enter contact detail (approval required)",
            f"Contact detail for {data.get('label', data.get('id'))}:",
        )
        if accepted and value:
            self._submit_browser(
                "propose_sensitive_type", element_id=data.get("id", ""), text=value
            )

    def _propose_browser_select(self):
        item = self.browser_elements_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not data:
            return
        options = [
            str(option.get("label") or option.get("value") or "")
            for option in data.get("options", [])
            if not option.get("disabled")
        ]
        if not options:
            return
        value, accepted = QInputDialog.getItem(
            self, "Select browser option", str(data.get("label") or "Choose an option"),
            options, 0, False,
        )
        if accepted and value:
            self._submit_browser(
                "propose_select", element_id=data.get("id", ""), value=value
            )

    def _propose_browser_toggle(self):
        item = self.browser_elements_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not data:
            return
        is_radio = str(data.get("type") or "").lower() == "radio" or str(data.get("role") or "").lower() == "radio"
        desired = True if is_radio else not bool(data.get("checked"))
        self._submit_browser(
            "propose_toggle", element_id=data.get("id", ""), checked=desired
        )

    def _propose_browser_submit(self):
        item = self.browser_elements_list.currentItem()
        data = item.data(Qt.ItemDataRole.UserRole) if item else None
        if data:
            self._submit_browser("propose_submit", element_id=data.get("id", ""))

    def _propose_browser_scroll(self, direction):
        self._submit_browser("propose_scroll", direction=direction, amount=600)

    def _propose_browser_wait(self):
        self._submit_browser("propose_wait", milliseconds=1000)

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
            self.browser_status_lbl.setText(f"Could not cancel browser operation: {safe_user_error(exc)}")

    def _on_browser_element_selected(self, current, _previous):
        data = current.data(Qt.ItemDataRole.UserRole) if current else None
        connected = bool(self._browser_status.get("bridge_connected"))
        self.browser_click_btn.setEnabled(bool(connected and data and data.get("click_allowed")))
        self.browser_type_btn.setEnabled(bool(connected and data and data.get("type_allowed")))
        self.browser_search_btn.setEnabled(bool(connected and data and data.get("search_allowed")))
        self.browser_sensitive_type_btn.setEnabled(bool(connected and data and data.get("sensitive_type_allowed")))
        self.browser_select_btn.setEnabled(bool(connected and data and data.get("select_allowed")))
        self.browser_toggle_btn.setEnabled(bool(connected and data and data.get("toggle_allowed")))
        self.browser_submit_btn.setEnabled(bool(connected and data and data.get("submit_allowed")))
        for button in (
            self.browser_scroll_up_btn, self.browser_scroll_down_btn,
            self.browser_wait_btn, self.browser_tab_key_btn,
        ):
            button.setEnabled(connected)

    def _on_browser_completed(self, request_id, result):
        operation = self._browser_requests.pop(request_id, "")
        if operation.startswith("propose_") and isinstance(result, dict) and result.get("auto_executed"):
            operation = "approve"
        if operation == "status":
            self._sync_browser_controls(result or {})
            return
        if operation == "reconnect":
            self._sync_browser_controls(result or {})
            self.browser_status_lbl.setText(
                "VICE restarted the browser bridge. Waiting for the extension to reconnect..."
            )
            return
        if operation == "run_workflow":
            context = self._browser_workflow_requests.pop(request_id, None)
            self._submit_browser("status")
            state = str((result or {}).get("state") or "stopped")
            if state != "approval_required":
                self._submit_browser("inspect")
            message = str((result or {}).get("message") or "VICE stopped the browser workflow without confirming completion.")
            proposal = (result or {}).get("proposal")
            if state == "approval_required" and isinstance(proposal, dict):
                self._browser_proposal = proposal
                details = " · ".join(str(x) for x in proposal.get("parameters", []))
                self.browser_proposal_lbl.setText(
                    f"Pending: {proposal.get('operation')}\nTarget: {proposal.get('target')}\n"
                    f"Details: {details}\nThis approval is one-use and expires automatically."
                )
                self.browser_approve_btn.setEnabled(True)
                self.browser_reject_btn.setEnabled(True)
                self._browser_pending_workflow_context = context
                message += " Open the Browser Automation workspace to review the pending approval. VICE will continue the workflow automatically after approval."
            if context:
                self._record_request_action_result(
                    context["chat_obj"], context["surface"], message
                )
                if context["surface"] == "voice":
                    self.orb.set_orb_state("idle")
                    self.voice_status_lbl.setText(
                        "Browser workflow finished." if state == "verified"
                        else "Browser workflow needs review."
                    )
            return
        if operation.startswith("propose_"):
            self._browser_proposal = result
            details = " · ".join(str(x) for x in result.get("parameters", []))
            operation_name = str(result.get("operation") or "")
            explanation = ""
            if operation_name == "browser_session_persistence":
                explanation = "\nChanging this setting closes the current browser session and controls local cookie/site-data retention."
            elif operation_name == "browser_session_clear":
                explanation = "\nThis permanently deletes stored VICE browser-session data."
            self.browser_proposal_lbl.setText(
                f"Pending: {operation_name}\nTarget: {result.get('target')}\nDetails: {details}"
                f"{explanation}\nThis approval is one-use and expires automatically."
            )
            self.browser_approve_btn.setEnabled(True)
            self.browser_reject_btn.setEnabled(True)
            return
        if operation == "reject":
            context = self._browser_pending_workflow_context
            self._browser_pending_workflow_context = None
            self._browser_proposal = None
            self.browser_approve_btn.setEnabled(False)
            self.browser_reject_btn.setEnabled(False)
            self.browser_proposal_lbl.setText("No pending browser action.")
            if context:
                self._record_request_action_result(
                    context["chat_obj"], context["surface"],
                    "You rejected the pending browser action. VICE stopped the workflow without continuing.",
                )
                if context["surface"] == "voice":
                    self.orb.set_orb_state("idle")
                    self.voice_status_lbl.setText("Browser workflow rejected.")
            self.browser_status_lbl.setText("Browser action rejected; workflow stopped.")
            return
        if operation == "inspect":
            self._render_browser_tabs(result.get("tabs") or [])
            self.browser_elements_list.clear()
            for element in result.get("elements", []):
                permissions = []
                if element.get("click_allowed"):
                    permissions.append("click")
                if element.get("type_allowed"):
                    permissions.append("type")
                if element.get("sensitive_type_allowed"):
                    permissions.append("sensitive type (approval)")
                if element.get("search_allowed"):
                    permissions.append("search")
                if element.get("select_allowed"):
                    permissions.append("select")
                if element.get("submit_allowed"):
                    permissions.append("submit (approval)")
                if element.get("toggle_allowed"):
                    permissions.append("toggle")
                if element.get("requires_approval"):
                    permissions.append("approval required")
                label = element.get("label") or "(unlabelled element)"
                destination = f" · {element.get('href')}" if element.get("href") else ""
                item = QListWidgetItem(
                    f"{element.get('id')} · {label} · {', '.join(permissions) or 'read only'}{destination}"
                )
                item.setData(Qt.ItemDataRole.UserRole, element)
                self.browser_elements_list.addItem(item)
            preview_parts = [
                str(result.get("title") or ""),
                str(result.get("url") or ""),
            ]
            headings = result.get("headings") or []
            if headings:
                preview_parts.extend(["", "PAGE HEADINGS"])
                preview_parts.extend(
                    f"{'#' * max(1, min(6, int(item.get('level') or 1)))} {item.get('text', '')}"
                    for item in headings if isinstance(item, dict) and item.get("text")
                )
            tables = result.get("tables") or []
            if tables:
                preview_parts.extend(["", "VISIBLE TABLES"])
                for index, table in enumerate(tables, 1):
                    if not isinstance(table, dict):
                        continue
                    preview_parts.append(
                        f"Table {index}: {table.get('caption') or 'Uncaptioned table'}"
                    )
                    for row in table.get("rows") or []:
                        if isinstance(row, (list, tuple)):
                            preview_parts.append(" | ".join(str(cell) for cell in row))
            forms = result.get("forms") or []
            if forms:
                preview_parts.extend(["", "VISIBLE FORMS (field values are not shown)"])
                for index, form in enumerate(forms, 1):
                    if not isinstance(form, dict):
                        continue
                    preview_parts.append(
                        f"Form {index}: {form.get('label') or 'Unlabelled form'} · "
                        f"{str(form.get('method') or 'get').upper()}"
                    )
                    for field in form.get("fields") or []:
                        if isinstance(field, dict):
                            privacy = " · sensitive" if field.get("sensitive") else ""
                            preview_parts.append(
                                f"  {field.get('label') or field.get('name') or 'Field'} "
                                f"({field.get('type') or 'field'}){privacy}"
                            )
            preview_parts.extend(["", "VISIBLE PAGE TEXT", str(result.get("text") or "")])
            self.browser_page_preview.setPlainText("\n".join(preview_parts)[:20000])
            self.browser_status_lbl.setText(f"Inspected {result.get('url', '')} · {len(result.get('elements', []))} safe element(s)")
            self._on_browser_element_selected(self.browser_elements_list.currentItem(), None)
            return
        if operation == "approve":
            if result.get("operation") == "browser_close":
                self._browser_poll_enabled = False
            self._browser_proposal = None
            self.browser_proposal_lbl.setText("No pending browser action.")
            workflow = result.get("workflow") if isinstance(result, dict) else None
            if isinstance(workflow, dict):
                state = str(workflow.get("state") or "stopped")
                proposal = workflow.get("proposal")
                if state == "approval_required" and isinstance(proposal, dict):
                    self._browser_proposal = proposal
                    details = " · ".join(str(x) for x in proposal.get("parameters", []))
                    self.browser_proposal_lbl.setText(
                        f"Pending: {proposal.get('operation')}\nTarget: {proposal.get('target')}\n"
                        f"Details: {details}\nThis approval is one-use and expires automatically."
                    )
                    self.browser_approve_btn.setEnabled(True)
                    self.browser_reject_btn.setEnabled(True)
                else:
                    self.browser_approve_btn.setEnabled(False)
                    self.browser_reject_btn.setEnabled(False)
                    context = self._browser_pending_workflow_context
                    self._browser_pending_workflow_context = None
                    if context:
                        self._record_request_action_result(
                            context["chat_obj"], context["surface"],
                            str(workflow.get("message") or (
                                "VICE completed and verified the browser workflow."
                                if state == "verified" else
                                "VICE stopped the browser workflow safely; the goal was not verified."
                            )),
                        )
                        if context["surface"] == "voice":
                            self.orb.set_orb_state("idle")
                            self.voice_status_lbl.setText(
                                "Browser workflow finished." if state == "verified"
                                else "Browser workflow stopped safely."
                            )
            if not (
                isinstance(workflow, dict)
                and str(workflow.get("state") or "") == "approval_required"
                and isinstance(workflow.get("proposal"), dict)
            ):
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
                self.browser_tabs_list.clear()
                self.browser_page_preview.clear()
            elif not (
                isinstance(workflow, dict)
                and str(workflow.get("state") or "") == "approval_required"
            ):
                self._submit_browser("inspect")
            return
        self.browser_status_lbl.setText(str(result.get("message") or result))

    def _on_browser_failed(self, request_id, message):
        operation = self._browser_requests.pop(request_id, "")
        context = self._browser_workflow_requests.pop(request_id, None)
        self._notify_event("Browser operation failed", str(message), "error", "browser")
        if context:
            self._record_request_action_result(
                context["chat_obj"],
                context["surface"],
                f"VICE stopped the browser workflow safely: {message}",
            )
            if context["surface"] == "voice":
                self.orb.set_orb_state("idle")
                self.voice_status_lbl.setText("Browser workflow stopped safely.")
            return
        self.browser_status_lbl.setText(f"{operation or 'Browser'} failed safely: {message}")
        if operation == "approve":
            self._browser_pending_workflow_context = None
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
        from vice.windows_hello import requires_windows_hello
        if requires_windows_hello(str(proposal.get("operation") or "")):
            preview = str(proposal.get("preview") or proposal.get("target") or proposal.get("operation") or "Sensitive browser action")
            hello_result = self._verify_windows_hello_step(preview)
            if hello_result is None or not hello_result.verified or self.broker.stopped:
                self._submit_browser("reject", action_id=proposal["action_id"])
                self._browser_proposal = None
                detail = hello_result.message if hello_result is not None else "Windows Hello returned no verification result."
                self.browser_proposal_lbl.setText("Sensitive browser action blocked: " + detail)
                self.browser_approve_btn.setEnabled(False)
                self.browser_reject_btn.setEnabled(False)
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
            self.document_status_lbl.setText(f"Document request failed: {safe_user_error(exc)}")

    def _propose_document_read(self):
        path = self.document_path_input.text().strip()
        if path:
            self.document_extract_btn.setEnabled(False)
            self.document_status_lbl.setText("Reading the selected document locally...")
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

    def _clear_document_workspace(self):
        if getattr(self.document_worker, "busy", False):
            QMessageBox.information(self, "Document workspace busy", "Wait for the current document operation to finish.")
            return
        has_content = bool(
            self.document_source_preview.toPlainText().strip()
            or self.document_output.toPlainText().strip()
            or self.document_path_input.text().strip()
        )
        if has_content:
            answer = QMessageBox.question(
                self, "Clear Document Workspace",
                "Clear the selected document and in-memory analysis? Export anything you need first. No source files or exports will be deleted.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        self.document_path_input.clear()
        self.document_source_preview.clear()
        self.document_output.clear()
        self.document_status_lbl.setText("No document selected.")
        self.document_extract_btn.setEnabled(False)
        self.document_analyze_btn.setEnabled(False)
        self.document_export_pdf_btn.setEnabled(False)
        self.document_export_md_btn.setEnabled(False)
        self.document_open_export_btn.setEnabled(False)
        self.document_open_folder_btn.setEnabled(False)
        self._last_document_export_path = ""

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
        if operation == "propose_read" and isinstance(result, dict) and result.get("auto_executed"):
            operation = "approve_read"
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
            self._notify_event(
                "Document export completed",
                f"Created {self._last_document_export_path}",
                "success",
                "document",
            )
            self.document_open_export_btn.setEnabled(bool(self._last_document_export_path))
            self.document_open_folder_btn.setEnabled(bool(self._last_document_export_path))
            self.document_status_lbl.setText(f"Export created: {result.get('path')}")
        else:
            self.document_status_lbl.setText(str(result))

    def _on_document_failed(self, request_id, message):
        operation = self._document_requests.pop(request_id, "")
        self._notify_event("Document operation failed", str(message), "error", "document")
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
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(16)
        h = QLabel("Personalization")
        h.setStyleSheet("font-size: 22px; font-weight: 600;")
        lay.addWidget(h)

        card = QFrame()
        card.setObjectName("Card")
        card.setMaximumWidth(760)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(20, 20, 20, 20)
        cl.setSpacing(12)

        cl.addWidget(QLabel("Response Style"))
        self.style_combo = QComboBox()
        self.style_combo.addItems(["concise", "balanced", "detailed"])
        self.style_combo.setCurrentText(self.personalization_cfg.get("style", "balanced"))
        self.style_combo.currentTextChanged.connect(
            lambda v: (self.personalization_cfg.update({"style": v}), self._save_settings())
        )
        cl.addWidget(self.style_combo)

        self.auto_speak_chk = QCheckBox("Speak VICE responses aloud in Voice / Commands")
        self.auto_speak_chk.setChecked(bool(self.personalization_cfg.get("auto_speak", True)))
        self.auto_speak_chk.toggled.connect(
            lambda c: (self.personalization_cfg.update({"auto_speak": c}), self._save_settings())
        )
        cl.addWidget(self.auto_speak_chk)

        cl.addWidget(QLabel("Custom Instructions"))
        self.instr_edit = QTextEdit(self.personalization_cfg.get("instructions", ""))
        self.instr_edit.setMaximumHeight(100)
        self.instr_edit.textChanged.connect(
            lambda: (
                self.personalization_cfg.update({"instructions": self.instr_edit.toPlainText()}),
                self._save_settings(),
            )
        )
        cl.addWidget(self.instr_edit)

        voice_card = QFrame()
        voice_card.setObjectName("Card")
        vl = QVBoxLayout(voice_card)
        vl.setContentsMargins(20, 20, 20, 20)
        vl.setSpacing(10)
        voice_title = QLabel("Voice & Speech")
        voice_title.setStyleSheet("font-size: 16px; font-weight: 600;")
        vl.addWidget(voice_title)
        voice_help = QLabel(
            "Choose the language VICE replies in, the local speaking voice, its delivery style, speed and volume. "
            "Only installed voices can be previewed; optional Piper voices are installed only when you request it."
        )
        voice_help.setWordWrap(True)
        vl.addWidget(voice_help)

        self.live_mode_chk = QCheckBox("Continue conversation after one wake word")
        self.live_mode_chk.setChecked(bool(self._live_mode_enabled))
        self.live_mode_chk.toggled.connect(self._on_live_mode_toggled)
        vl.addWidget(self.live_mode_chk)
        self.live_mode_status_lbl = QLabel()
        self.live_mode_status_lbl.setWordWrap(True)
        self.live_mode_status_lbl.setStyleSheet("color: #94A3B8; font-size: 11px;")
        vl.addWidget(self.live_mode_status_lbl)
        self._update_live_mode_setting_status()

        vl.addWidget(QLabel("Response & spoken language"))
        self.voice_language_combo = QComboBox()
        self.voice_language_combo.addItem("Auto (follow conversation)", "auto")
        for language in ("English", "Hindi", "Malayalam", "Marathi", "Telugu"):
            self.voice_language_combo.addItem(language, language.lower())
        self.voice_language_combo.setCurrentIndex(max(
            0, self.voice_language_combo.findData(
                str(self.personalization_cfg.get("response_language", "auto")).lower()
            )
        ))
        self.voice_language_combo.currentIndexChanged.connect(self._on_voice_language_changed)
        vl.addWidget(self.voice_language_combo)

        filter_row = QHBoxLayout()
        accent_col = QVBoxLayout()
        accent_col.addWidget(QLabel("Accent"))
        self.voice_accent_combo = QComboBox()
        self.voice_accent_combo.addItem("Any accent", "any")
        for accent in ("American", "British", "Indian", "System voice"):
            self.voice_accent_combo.addItem(accent, accent.lower())
        self.voice_accent_combo.currentIndexChanged.connect(self._on_voice_profile_filter_changed)
        accent_col.addWidget(self.voice_accent_combo)
        filter_row.addLayout(accent_col)
        gender_col = QVBoxLayout()
        gender_col.addWidget(QLabel("Voice type"))
        self.voice_gender_combo = QComboBox()
        self.voice_gender_combo.addItem("Any voice type", "any")
        for gender in ("Female", "Male", "Unspecified"):
            self.voice_gender_combo.addItem(gender, gender.lower())
        self.voice_gender_combo.currentIndexChanged.connect(self._on_voice_profile_filter_changed)
        gender_col.addWidget(self.voice_gender_combo)
        filter_row.addLayout(gender_col)
        vl.addLayout(filter_row)

        vl.addWidget(QLabel("Voice"))
        self.voice_profile_combo = QComboBox()
        self.voice_manager = VoiceManager(load_config().get("piper_models_dir"))
        self._voice_profiles = self.voice_manager.catalogue()
        self.voice_profile_combo.currentIndexChanged.connect(self._on_voice_profile_changed)
        vl.addWidget(self.voice_profile_combo)

        voice_actions = QHBoxLayout()
        self.voice_preview_btn = QPushButton("Preview voice")
        self.voice_preview_btn.clicked.connect(self._preview_selected_voice)
        self.voice_install_btn = QPushButton("Install selected Piper voice")
        self.voice_install_btn.clicked.connect(self._install_selected_voice)
        voice_actions.addWidget(self.voice_preview_btn)
        voice_actions.addWidget(self.voice_install_btn)
        voice_actions.addStretch()
        vl.addLayout(voice_actions)

        vl.addWidget(QLabel("Delivery style"))
        self.voice_style_combo = QComboBox()
        self.voice_style_combo.addItems(["natural", "friendly", "professional", "calm"])
        self.voice_style_combo.setCurrentText(str(load_config().get("voice_style", "natural")).lower())
        self.voice_style_combo.currentTextChanged.connect(self._on_voice_style_changed)
        vl.addWidget(self.voice_style_combo)

        rate_row = QHBoxLayout()
        rate_row.addWidget(QLabel("Speaking speed"))
        self.voice_rate_value = QLabel("")
        rate_row.addStretch()
        rate_row.addWidget(self.voice_rate_value)
        vl.addLayout(rate_row)
        self.rate_slider = QSlider(Qt.Orientation.Horizontal)
        self.rate_slider.setRange(70, 150)
        self.rate_slider.setValue(int(float(self.personalization_cfg.get("rate", 1.0)) * 100))
        self.rate_slider.valueChanged.connect(self._update_voice_rate_label)
        self.rate_slider.sliderReleased.connect(self._save_voice_rate)
        vl.addWidget(self.rate_slider)
        self._update_voice_rate_label(self.rate_slider.value())

        volume_row = QHBoxLayout()
        volume_row.addWidget(QLabel("Voice volume"))
        self.voice_volume_value = QLabel("")
        volume_row.addStretch()
        volume_row.addWidget(self.voice_volume_value)
        vl.addLayout(volume_row)
        self.voice_volume_slider = QSlider(Qt.Orientation.Horizontal)
        self.voice_volume_slider.setRange(0, 100)
        self.voice_volume_slider.setValue(int(float(load_config().get("voice_volume", 1.0)) * 100))
        self.voice_volume_slider.valueChanged.connect(self._update_voice_volume_label)
        self.voice_volume_slider.sliderReleased.connect(self._save_voice_volume)
        vl.addWidget(self.voice_volume_slider)
        self._update_voice_volume_label(self.voice_volume_slider.value())

        self.voice_profile_status = QLabel("")
        self.voice_profile_status.setWordWrap(True)
        vl.addWidget(self.voice_profile_status)
        self._refresh_voice_profile_choices()
        lay.addWidget(card)
        lay.addWidget(voice_card)
        lay.addStretch()
        scroll.setWidget(page)
        self._register_page("personalization", scroll)

    def _refresh_voice_profile_choices(self, preferred_id=None):
        if not hasattr(self, "voice_profile_combo"):
            return
        language = str(self.voice_language_combo.currentData() or "auto").lower()
        accent = str(self.voice_accent_combo.currentData() or "any").lower()
        gender = str(self.voice_gender_combo.currentData() or "any").lower()
        current_config = load_config()
        selected_id = preferred_id or (
            f"piper:{current_config.get('piper_voice_id')}"
            if current_config.get("piper_voice_id") else
            f"windows:{current_config.get('voice_id')}" if current_config.get("voice_id") else ""
        )
        self.voice_profile_combo.blockSignals(True)
        self.voice_profile_combo.clear()
        for profile in self._voice_profiles:
            if language != "auto" and str(profile.get("language", "")).lower() != language:
                continue
            if accent != "any" and str(profile.get("accent", "")).lower() != accent:
                continue
            if gender != "any" and str(profile.get("gender", "")).lower() != gender:
                continue
            availability = "Installed" if profile.get("installed") else "Download"
            if profile.get("engine") == "windows":
                availability = "Installed · Windows"
            label = f"{profile.get('display_name', profile.get('name', 'Voice'))} · {availability}"
            self.voice_profile_combo.addItem(label, profile["id"])
        index = self.voice_profile_combo.findData(selected_id)
        if index < 0 and self.voice_profile_combo.count():
            index = next(
                (i for i in range(self.voice_profile_combo.count())
                 if next((item for item in self._voice_profiles
                          if item.get("id") == self.voice_profile_combo.itemData(i)), {}).get("installed")),
                0,
            )
        if index >= 0:
            self.voice_profile_combo.setCurrentIndex(index)
        self.voice_profile_combo.blockSignals(False)
        self._update_voice_profile_actions()

    def _selected_voice_profile(self):
        profile_id = self.voice_profile_combo.currentData()
        return next((item for item in self._voice_profiles if item.get("id") == profile_id), None)

    def _update_voice_profile_actions(self):
        profile = self._selected_voice_profile()
        installed = bool(profile and profile.get("installed"))
        self.voice_preview_btn.setEnabled(installed)
        self.voice_install_btn.setVisible(bool(profile and profile.get("engine") == "piper"))
        self.voice_install_btn.setEnabled(bool(profile and profile.get("engine") == "piper" and not installed))
        if profile:
            self.voice_profile_status.setText(
                f"{profile.get('language', 'Unknown language')} · {profile.get('accent', 'System voice')} · "
                f"{profile.get('gender', 'Unspecified')} · "
                + ("Installed and ready." if installed else "Optional model; install it to use this voice.")
            )
        else:
            self.voice_profile_status.setText("No voice is available for this language on this PC.")

    def _on_voice_profile_filter_changed(self, _index):
        self._refresh_voice_profile_choices()
        self._on_voice_profile_changed(self.voice_profile_combo.currentIndex())

    def _on_voice_language_changed(self, _index):
        language = str(self.voice_language_combo.currentData() or "auto").lower()
        self.personalization_cfg["response_language"] = language
        self._save_settings()
        self._refresh_voice_profile_choices()
        self._on_voice_profile_changed(self.voice_profile_combo.currentIndex())

    def _on_live_mode_toggled(self, enabled):
        enabled = bool(enabled)
        previous = bool(getattr(self, "_live_mode_enabled", False))
        if enabled == previous:
            self._update_live_mode_setting_status()
            return
        try:
            config = load_config()
            idle_seconds = int(config.get("live_session_idle_seconds", 25))
            session = BalancedLiveSession(idle_timeout_seconds=idle_seconds) if enabled else None
            save_config_updates({"live_mode_enabled": enabled})
        except Exception as exc:
            checkbox = getattr(self, "live_mode_chk", None)
            if checkbox is not None:
                checkbox.blockSignals(True)
                checkbox.setChecked(previous)
                checkbox.blockSignals(False)
            self.statusBar().showMessage(
                f"Live conversation setting could not be saved: {safe_user_error(exc)}",
                8000,
            )
            self._update_live_mode_setting_status()
            return

        if not enabled and bool(getattr(self, "_live_mode_active", False)):
            self._end_live_session("Live conversation disabled in settings.", restore_wake=True)
        self._live_mode_enabled = enabled
        self._live_session_idle_seconds = idle_seconds
        self._live_session = session
        self._update_live_mode_setting_status()

    def _update_live_mode_setting_status(self):
        enabled = bool(getattr(self, "_live_mode_enabled", False))
        active = bool(getattr(self, "_live_mode_active", False))
        timeout = int(getattr(self, "_live_session_idle_seconds", 25))
        status = getattr(self, "live_mode_status_lbl", None)
        if status is not None:
            if active:
                message = (
                    f"Live conversation is active. VICE listens for follow-up turns and "
                    f"ends after {timeout} seconds without speech or when you say “stop listening”. "
                    "Voice barge-in is not available yet; use Stop Speech to interrupt playback."
                )
            elif enabled:
                message = (
                    f"Enabled. After “Hey VICE”, VICE continues listening between replies "
                    f"until {timeout} seconds of inactivity or “stop listening”. "
                    "Use Stop Speech to interrupt playback; speaking over VICE is not supported yet."
                )
            else:
                message = (
                    "Disabled. Each wake phrase handles one request. Enable this for a "
                    "continuous, local conversation after one wake word."
                )
            status.setText(message)
        wake_button = getattr(self, "wake_btn", None)
        if wake_button is not None:
            if enabled:
                wake_button.setToolTip(
                    "Wake word starts a bounded Live Conversation. Say “stop listening” "
                    "or wait for the inactivity timeout to end it."
                )
            else:
                wake_button.setToolTip(
                    "Wake word handles one request at a time. Enable Live Conversation "
                    "in Voice Settings to continue after one wake phrase."
                )

    def _on_voice_profile_changed(self, _index):
        self._update_voice_profile_actions()
        profile = self._selected_voice_profile()
        if not profile or not profile.get("installed"):
            return
        try:
            selected = self.voice_manager.resolve_selection(profile["id"])
            save_config_updates(selected)
            self.tts.reload_from_config()
            self.voice_profile_status.setText(
                f"Selected {profile.get('display_name', profile.get('name', 'voice'))}."
            )
        except Exception as exc:
            self.statusBar().showMessage(
                safe_user_error(exc, fallback="Couldn't apply the selected voice."), 8000
            )

    def _on_voice_style_changed(self, style):
        save_config_updates({"voice_style": str(style).lower()})
        self.tts.reload_from_config()

    def _save_voice_rate(self):
        rate = max(0.7, min(1.5, self.rate_slider.value() / 100.0))
        self.personalization_cfg["rate"] = rate
        self._save_settings()

    def _save_voice_volume(self):
        volume = max(0.0, min(1.0, self.voice_volume_slider.value() / 100.0))
        save_config_updates({"voice_volume": volume})
        self.tts.reload_from_config()

    def _update_voice_rate_label(self, value):
        self.voice_rate_value.setText(f"{int(value) / 100.0:.2f}×")

    def _update_voice_volume_label(self, value):
        self.voice_volume_value.setText(f"{int(value)}%")

    def _preview_selected_voice(self):
        profile = self._selected_voice_profile()
        if not profile or not profile.get("installed"):
            return
        language = str(profile.get("language", "English"))
        sample = VOICE_SAMPLE_TEXTS.get(language, VOICE_SAMPLE_TEXTS["English"])
        self.tts.speak(sample, float(self.personalization_cfg.get("rate", 1.0)))

    def _install_selected_voice(self):
        profile = self._selected_voice_profile()
        if not profile or profile.get("engine") != "piper":
            return
        existing = self._background_workers.get("voice_install")
        if existing is not None and existing.isRunning():
            return
        self._voice_install_profile_id = str(profile["id"])
        self.voice_install_btn.setEnabled(False)
        self.voice_profile_status.setText("Installing the selected voice locally…")
        self._start_background_job(
            "voice_install", lambda: self.voice_manager.install_voice(str(profile["model_id"]))
        )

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

        floating_card = QFrame()
        floating_card.setObjectName("Card")
        floating_layout = QVBoxLayout(floating_card)
        floating_layout.setContentsMargins(20, 18, 20, 18)
        floating_layout.setSpacing(10)
        floating_title = QLabel("Floating VICE Orb")
        floating_title.setStyleSheet("font-size: 16px; font-weight: 600;")
        floating_layout.addWidget(floating_title)
        floating_help = QLabel(
            "Keep a small movable VICE orb above other applications after a verified app launch. "
            "Click it to restore VICE; drag it to choose its position."
        )
        floating_help.setWordWrap(True)
        floating_layout.addWidget(floating_help)
        self.floating_orb_toggle = QCheckBox("Show persistent floating orb after launching applications")
        self.floating_orb_toggle.setChecked(self.floating_orb_enabled)
        self.floating_orb_toggle.toggled.connect(self._on_floating_orb_enabled_changed)
        floating_layout.addWidget(self.floating_orb_toggle)
        size_row = QHBoxLayout()
        size_row.addWidget(QLabel("Orb size"))
        self.floating_orb_size_value = QLabel(f"{self.floating_orb_size} px")
        size_row.addStretch()
        size_row.addWidget(self.floating_orb_size_value)
        floating_layout.addLayout(size_row)
        self.floating_orb_size_slider = QSlider(Qt.Orientation.Horizontal)
        self.floating_orb_size_slider.setRange(44, 104)
        self.floating_orb_size_slider.setValue(self.floating_orb_size)
        self.floating_orb_size_slider.setEnabled(self.floating_orb_enabled)
        self.floating_orb_size_slider.valueChanged.connect(self._on_floating_orb_size_changed)
        floating_layout.addWidget(self.floating_orb_size_slider)
        lay.addWidget(floating_card)

        private_card = QFrame()
        private_card.setObjectName("Card")
        private_layout = QVBoxLayout(private_card)
        private_layout.setContentsMargins(20, 18, 20, 18)
        private_layout.setSpacing(8)
        private_title = QLabel("Privacy Mode")
        private_title.setStyleSheet("font-size: 16px; font-weight: 600;")
        private_layout.addWidget(private_title)
        private_help = QLabel(
            "Private Mode is a safety lock: VICE uses Ollama only and blocks every cloud AI request, "
            "including FreeLLMAPI and Direct API. Turn it off explicitly before using cloud AI again."
        )
        private_help.setWordWrap(True)
        private_layout.addWidget(private_help)
        self.private_mode_check = QCheckBox("Private Mode — block all cloud AI requests")
        self.private_mode_check.setChecked(load_config().get("private_mode_enabled", False) is True)
        self.private_mode_check.toggled.connect(self._set_private_mode)
        private_layout.addWidget(self.private_mode_check)
        lay.addWidget(private_card)

        gateway_card = QFrame()
        gateway_card.setObjectName("Card")
        gateway_layout = QVBoxLayout(gateway_card)
        gateway_layout.setContentsMargins(20, 18, 20, 18)
        gateway_layout.setSpacing(10)
        gateway_title = QLabel("Automatic Cloud AI — FreeLLMAPI")
        gateway_title.setStyleSheet("font-size: 16px; font-weight: 600;")
        gateway_layout.addWidget(gateway_title)
        gateway_help = QLabel(
            "FreeLLMAPI is a separate local app that manages multiple model providers and automatic failover. "
            "VICE connects to it with one unified key and uses the dedicated auto:vice-free chain. "
            "Create a 'vice-free' fallback chain in FreeLLMAPI containing only recurring no-cost models from "
            "providers that do not require a payment method or paid credits. Exclude trials, paid routes and "
            "privacy-unreviewed providers. VICE cannot independently verify upstream billing terms."
        )
        gateway_help.setWordWrap(True)
        gateway_layout.addWidget(gateway_help)
        gateway_port_row = QHBoxLayout()
        self.freellmapi_port_label = QLabel(
            f"Local gateway: http://127.0.0.1:{load_config().get('freellmapi_port', 31415)}/v1"
        )
        gateway_port_row.addWidget(self.freellmapi_port_label, 1)
        self.freellmapi_port_btn = QPushButton("Change port")
        self.freellmapi_port_btn.clicked.connect(self._change_freellmapi_port)
        gateway_port_row.addWidget(self.freellmapi_port_btn)
        gateway_layout.addLayout(gateway_port_row)
        gateway_actions = QHBoxLayout()
        self.freellmapi_store_btn = QPushButton("Add / Replace Unified Key")
        self.freellmapi_store_btn.clicked.connect(self._store_freellmapi_key)
        self.freellmapi_delete_btn = QPushButton("Delete Key")
        self.freellmapi_delete_btn.clicked.connect(self._delete_freellmapi_key)
        self.freellmapi_test_btn = QPushButton("Test Connection")
        self.freellmapi_test_btn.clicked.connect(self._test_freellmapi_connection)
        gateway_actions.addWidget(self.freellmapi_store_btn)
        gateway_actions.addWidget(self.freellmapi_delete_btn)
        gateway_actions.addWidget(self.freellmapi_test_btn)
        gateway_actions.addStretch()
        gateway_layout.addLayout(gateway_actions)
        self.freellmapi_enable_check = QCheckBox("Enable Automatic Cloud AI (default off)")
        self.freellmapi_enable_check.setChecked(load_config().get("freellmapi_enabled", False) is True)
        self.freellmapi_enable_check.toggled.connect(self._set_freellmapi_enabled)
        gateway_layout.addWidget(self.freellmapi_enable_check)
        self.freellmapi_status = QLabel("FreeLLMAPI has not been checked in this session.")
        self.freellmapi_status.setWordWrap(True)
        gateway_layout.addWidget(self.freellmapi_status)
        lay.addWidget(gateway_card)
        self._freellmapi_profile_verified = False
        self._refresh_freellmapi_status()

        byok_card = QFrame()
        byok_card.setObjectName("Card")
        byok_layout = QVBoxLayout(byok_card)
        byok_layout.setContentsMargins(20, 18, 20, 18)
        byok_layout.setSpacing(10)
        byok_title = QLabel("Direct API — OpenAI")
        byok_title.setStyleSheet("font-size: 16px; font-weight: 600;")
        byok_layout.addWidget(byok_title)
        byok_help = QLabel(
            "Store your OpenAI API key in Windows Credential Manager. The key is never "
            "written to config, SQLite, prompts, logs or backups. Cloud requests are disabled by "
            "default. Enable them explicitly below. Each message "
            "requires its own exact-payload approval; only text is supported. Local Ollama remains "
            "the default and is never used as a silent fallback."
        )
        byok_help.setWordWrap(True)
        byok_layout.addWidget(byok_help)
        provider_row = QHBoxLayout()
        provider_row.addWidget(QLabel("Provider"))
        self.byok_provider_box = QComboBox()
        for provider_id in ("openai",):
            self.byok_provider_box.addItem(provider_id.title(), provider_id)
        self.byok_provider_box.currentIndexChanged.connect(self._refresh_byok_credential_status)
        provider_row.addWidget(self.byok_provider_box, 1)
        byok_layout.addLayout(provider_row)
        byok_actions = QHBoxLayout()
        self.byok_store_btn = QPushButton("Add / Replace Key")
        self.byok_store_btn.clicked.connect(self._store_byok_credential)
        self.byok_delete_btn = QPushButton("Delete Stored Key")
        self.byok_delete_btn.clicked.connect(self._delete_byok_credential)
        byok_actions.addWidget(self.byok_store_btn)
        byok_actions.addWidget(self.byok_delete_btn)
        self.byok_limits_btn = QPushButton("Adjust hard limits")
        self.byok_limits_btn.clicked.connect(self._adjust_byok_limits)
        byok_actions.addWidget(self.byok_limits_btn)
        byok_actions.addStretch()
        byok_layout.addLayout(byok_actions)
        self.byok_enable_check = QCheckBox("Enable Direct OpenAI API requests (default off)")
        self.byok_enable_check.setChecked(load_config().get("byok_enabled", False) is True)
        self.byok_enable_check.toggled.connect(self._set_byok_enabled)
        byok_layout.addWidget(self.byok_enable_check)
        self.byok_budget_status = QLabel(
            "Hard limits: $0.10 per request · $1.00 per UTC day · $5.00 per UTC month. "
            "Estimates are conservative; OpenAI billing is authoritative."
        )
        self.byok_budget_status.setWordWrap(True)
        byok_layout.addWidget(self.byok_budget_status)
        self._refresh_byok_budget_status()
        self.byok_status = QLabel("Checking Windows Credential Manager…")
        self.byok_status.setWordWrap(True)
        byok_layout.addWidget(self.byok_status)
        lay.addWidget(byok_card)
        self._refresh_byok_credential_status()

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

    def _on_ai_mode_changed(self, _index):
        if not hasattr(self, "chat_provider_box"):
            return
        config = load_config()
        selected = str(self.chat_provider_box.currentData() or "local")
        if config.get("private_mode_enabled") is True and selected != "local":
            self._sync_ai_mode_controls()
            self.statusBar().showMessage("Private Mode is on. Cloud AI is blocked.", 7000)
            return
        try:
            save_config_updates({"ai_mode": selected})
        except Exception as exc:
            QMessageBox.warning(self, "AI mode not saved", safe_user_error(exc))
            self._sync_ai_mode_controls()

    def _sync_ai_mode_controls(self):
        if not hasattr(self, "chat_provider_box"):
            return
        config = load_config()
        private = config.get("private_mode_enabled") is True
        try:
            vault = CredentialVault()
            freellmapi_ready = config.get("freellmapi_enabled") is True and vault.contains("freellmapi")
            openai_ready = config.get("byok_enabled") is True and vault.contains("openai")
        except Exception:
            freellmapi_ready = openai_ready = False
        model = self.chat_provider_box.model()
        for mode, ready in (("freellmapi", freellmapi_ready), ("openai", openai_ready)):
            index = self.chat_provider_box.findData(mode)
            if index >= 0:
                item = model.item(index) if hasattr(model, "item") else None
                if item is not None:
                    item.setEnabled(not private and ready)
        selected = str(self.chat_provider_box.currentData() or "local")
        selected_unavailable = (
            selected == "freellmapi" and not freellmapi_ready
        ) or (
            selected == "openai" and not openai_ready
        )
        if (private or selected_unavailable) and selected != "local":
            self.chat_provider_box.blockSignals(True)
            local_index = self.chat_provider_box.findData("local")
            if local_index >= 0:
                self.chat_provider_box.setCurrentIndex(local_index)
            self.chat_provider_box.blockSignals(False)
            try:
                save_config_updates({"ai_mode": "local"})
            except Exception:
                pass
        if hasattr(self, "private_mode_check"):
            self.private_mode_check.blockSignals(True)
            self.private_mode_check.setChecked(private)
            self.private_mode_check.blockSignals(False)
        if hasattr(self, "freellmapi_enable_check"):
            try:
                self.freellmapi_enable_check.setEnabled(not private and CredentialVault().contains("freellmapi"))
            except Exception:
                self.freellmapi_enable_check.setEnabled(False)
        if hasattr(self, "byok_enable_check"):
            try:
                self.byok_enable_check.setEnabled(not private and CredentialVault().contains("openai"))
            except Exception:
                self.byok_enable_check.setEnabled(False)

    def _set_private_mode(self, enabled):
        try:
            save_config_updates({
                "private_mode_enabled": bool(enabled),
                **({"ai_mode": "local"} if enabled else {}),
            })
            if enabled:
                # Cancel an in-flight cloud request as soon as the persistent
                # lock is committed. The provider may already have received it.
                active_worker = getattr(self, "active_inference", None)
                if getattr(self, "_active_cloud_mode", None) in {"freellmapi", "openai"} and active_worker is not None and active_worker.isRunning():
                    if self._active_generation_cancel is not None:
                        self._active_generation_cancel.set()
                    active_worker.stop()
                # The lock takes effect before any future cloud dispatch.
                if hasattr(self, "chat_provider_box"):
                    self.chat_provider_box.blockSignals(True)
                    index = self.chat_provider_box.findData("local")
                    if index >= 0:
                        self.chat_provider_box.setCurrentIndex(index)
                    self.chat_provider_box.blockSignals(False)
                self.statusBar().showMessage(
                    "Private Mode enabled. New cloud requests are blocked; any in-flight cloud request is asked to cancel, but the provider may already have received it. VICE uses local Ollama.",
                    9000,
                )
            else:
                self.statusBar().showMessage(
                    "Private Mode disabled. Cloud modes are available only when separately enabled.",
                    9000,
                )
            self._sync_ai_mode_controls()
            self._refresh_freellmapi_status()
            self._refresh_byok_credential_status()
        except Exception as exc:
            if hasattr(self, "private_mode_check"):
                self.private_mode_check.blockSignals(True)
                self.private_mode_check.setChecked(not enabled)
                self.private_mode_check.blockSignals(False)
            QMessageBox.warning(self, "Private Mode setting not saved", safe_user_error(exc))

    def _refresh_freellmapi_status(self):
        if not hasattr(self, "freellmapi_status"):
            return
        config = load_config()
        try:
            configured = CredentialVault().contains("freellmapi")
            enabled = config.get("freellmapi_enabled") is True
            private = config.get("private_mode_enabled") is True
            if not configured:
                message = "No FreeLLMAPI unified key is stored. Add it after installing FreeLLMAPI."
            elif private:
                message = "Unified key stored. Private Mode is on, so gateway requests are blocked."
            elif enabled:
                message = "Unified key stored. Automatic Cloud AI is enabled; each request still needs approval."
            else:
                message = "Unified key stored. Gateway requests remain disabled until explicitly enabled."
            self.freellmapi_status.setText(message)
            self.freellmapi_store_btn.setEnabled(True)
            self.freellmapi_delete_btn.setEnabled(configured)
            self.freellmapi_test_btn.setEnabled(configured and not private)
            self.freellmapi_enable_check.blockSignals(True)
            self.freellmapi_enable_check.setChecked(enabled)
            self.freellmapi_enable_check.setEnabled(configured and not private)
            self.freellmapi_enable_check.blockSignals(False)
            self.freellmapi_port_label.setText(
                f"Local gateway: http://127.0.0.1:{config.get('freellmapi_port', 31415)}/v1"
            )
        except Exception:
            self.freellmapi_status.setText("Windows Credential Manager is unavailable. No gateway key was read.")
            self.freellmapi_store_btn.setEnabled(False)
            self.freellmapi_delete_btn.setEnabled(False)
            self.freellmapi_test_btn.setEnabled(False)
            self.freellmapi_enable_check.setEnabled(False)

    def _store_freellmapi_key(self):
        try:
            vault = CredentialVault()
            exists = vault.contains("freellmapi")
        except Exception:
            QMessageBox.warning(self, "FreeLLMAPI unavailable", "VICE could not access Windows Credential Manager. No key was changed.")
            return
        if exists:
            answer = QMessageBox.question(
                self, "Replace FreeLLMAPI unified key",
                "Replace the stored local gateway key? The previous key will not be retained by VICE.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        secret, accepted = QInputDialog.getText(
            self, "Store FreeLLMAPI unified key",
            "Paste the unified key copied from the FreeLLMAPI desktop app. It will be stored only in Windows Credential Manager:",
            QLineEdit.EchoMode.Password,
        )
        if not accepted:
            return
        try:
            vault.store("freellmapi", secret)
            secret = ""
            updates = {"freellmapi_enabled": False}
            if load_config().get("ai_mode") == "freellmapi":
                updates["ai_mode"] = "local"
            save_config_updates(updates)
            if hasattr(self, "chat_provider_box"):
                self.chat_provider_box.blockSignals(True)
                local_index = self.chat_provider_box.findData("local")
                if local_index >= 0:
                    self.chat_provider_box.setCurrentIndex(local_index)
                self.chat_provider_box.blockSignals(False)
            self._freellmapi_profile_verified = False
            self._refresh_freellmapi_status()
            self._sync_ai_mode_controls()
            QMessageBox.information(
                self, "FreeLLMAPI key stored",
                "The unified key is stored securely. Automatic Cloud AI remains disabled until you test the connection and enable it."
            )
        except Exception:
            secret = ""
            QMessageBox.warning(self, "Key not stored", "VICE could not store the key. No plaintext copy was saved.")

    def _delete_freellmapi_key(self):
        answer = QMessageBox.question(
            self, "Delete FreeLLMAPI unified key",
            "Delete the local FreeLLMAPI key from this Windows user profile? This does not delete provider keys inside FreeLLMAPI.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            CredentialVault().delete("freellmapi")
            config = load_config()
            updates = {"freellmapi_enabled": False}
            if config.get("ai_mode") == "freellmapi":
                updates["ai_mode"] = "local"
            save_config_updates(updates)
            self._freellmapi_profile_verified = False
            self._sync_ai_mode_controls()
            self._refresh_freellmapi_status()
        except Exception:
            QMessageBox.warning(self, "Key not deleted", "VICE could not delete the local unified key.")

    def _change_freellmapi_port(self):
        current = int(load_config().get("freellmapi_port", 31415))
        port, accepted = QInputDialog.getInt(
            self, "FreeLLMAPI local port", "Port (desktop default: 31415; standalone default: 3001):",
            current, 1024, 65535, 1,
        )
        if not accepted:
            return
        try:
            updates = {"freellmapi_port": int(port), "freellmapi_enabled": False}
            if load_config().get("ai_mode") == "freellmapi":
                updates["ai_mode"] = "local"
            save_config_updates(updates)
            if hasattr(self, "chat_provider_box"):
                self.chat_provider_box.blockSignals(True)
                local_index = self.chat_provider_box.findData("local")
                if local_index >= 0:
                    self.chat_provider_box.setCurrentIndex(local_index)
                self.chat_provider_box.blockSignals(False)
            self._freellmapi_profile_verified = False
            self._refresh_freellmapi_status()
            self.statusBar().showMessage("FreeLLMAPI port updated. Test the connection before re-enabling Automatic Cloud AI.", 8000)
        except Exception as exc:
            QMessageBox.warning(self, "Port not saved", safe_user_error(exc))

    def _set_freellmapi_enabled(self, enabled):
        try:
            config = load_config()
            if enabled:
                if config.get("private_mode_enabled") is True:
                    raise PermissionError("Private Mode is enabled. Disable it before enabling cloud AI.")
                if not CredentialVault().contains("freellmapi"):
                    raise RuntimeError("Add the FreeLLMAPI unified key first.")
                if not self._freellmapi_profile_verified:
                    raise RuntimeError("Test the gateway connection and verify the 'vice-free' profile before enabling it.")
            updates = {"freellmapi_enabled": bool(enabled)}
            if not enabled and load_config().get("ai_mode") == "freellmapi":
                updates["ai_mode"] = "local"
                if hasattr(self, "chat_provider_box"):
                    self.chat_provider_box.blockSignals(True)
                    local_index = self.chat_provider_box.findData("local")
                    if local_index >= 0:
                        self.chat_provider_box.setCurrentIndex(local_index)
                    self.chat_provider_box.blockSignals(False)
            save_config_updates(updates)
            self._refresh_freellmapi_status()
            self._sync_ai_mode_controls()
            self.statusBar().showMessage(
                "Automatic Cloud AI enabled. Each message still needs approval and may be routed to multiple providers."
                if enabled else "Automatic Cloud AI disabled. Local Ollama remains available.",
                8000,
            )
        except Exception as exc:
            self.freellmapi_enable_check.blockSignals(True)
            self.freellmapi_enable_check.setChecked(False)
            self.freellmapi_enable_check.blockSignals(False)
            try:
                save_config_updates({"freellmapi_enabled": False})
            except Exception:
                pass
            QMessageBox.warning(self, "Automatic Cloud AI not enabled", safe_user_error(exc))
            self._refresh_freellmapi_status()

    def _test_freellmapi_connection(self):
        config = load_config()
        if config.get("private_mode_enabled") is True:
            QMessageBox.information(self, "Private Mode is on", "Disable Private Mode before testing the cloud gateway.")
            return
        if not CredentialVault().contains("freellmapi"):
            QMessageBox.warning(self, "Unified key required", "Add the FreeLLMAPI unified key first.")
            return
        self.freellmapi_test_btn.setEnabled(False)
        self.freellmapi_status.setText("Checking the local gateway and 'vice-free' route without sending a prompt…")
        from vice.freellmapi_gateway import FreeLLMAPIService
        if not self._start_background_job("freellmapi_test", lambda: FreeLLMAPIService().test_connection()):
            self.freellmapi_test_btn.setEnabled(True)
            self.freellmapi_status.setText("A FreeLLMAPI connection test is already running.")

    def _selected_byok_provider(self):
        if not hasattr(self, "byok_provider_box"):
            return "openai"
        return str(self.byok_provider_box.currentData() or "openai")

    def _refresh_byok_credential_status(self, *_args):
        if not hasattr(self, "byok_status"):
            return
        try:
            configured = CredentialVault().contains(self._selected_byok_provider())
            config = load_config()
            private = config.get("private_mode_enabled") is True
            self.byok_status.setText(
                "OpenAI key stored. Private Mode is active, so all cloud requests are blocked."
                if configured and private else
                ("Key stored in this Windows user profile. Direct API is " + ("enabled by explicit setting." if config.get("byok_enabled") is True else "disabled."))
                if configured else
                "No key stored for OpenAI. Direct API requests cannot be sent."
            )
            self.byok_store_btn.setEnabled(True)
            self.byok_delete_btn.setEnabled(configured)
            self.byok_enable_check.setEnabled(configured and load_config().get("private_mode_enabled") is not True)
        except Exception:
            self.byok_status.setText(
                "Windows Credential Manager is unavailable. No key was read or stored."
            )
            self.byok_store_btn.setEnabled(False)
            self.byok_delete_btn.setEnabled(False)
            self.byok_enable_check.setEnabled(False)

    def _refresh_byok_budget_status(self):
        if not hasattr(self, "byok_budget_status"):
            return
        try:
            from vice.byok_budget import UsageLedger
            config = load_config()
            ledger = UsageLedger(
                daily_limit_microusd=config.get("byok_daily_limit_microusd", 1000000),
                monthly_limit_microusd=config.get("byok_monthly_limit_microusd", 5000000),
                per_request_limit_microusd=config.get("byok_per_request_limit_microusd", 100000),
            )
            snapshot = ledger.snapshot()
            money = lambda amount: "$%.4f" % (int(amount) / 1000000)
            self.byok_budget_status.setText(
                "Local estimated usage (UTC): today "
                + money(snapshot["daily_used_microusd"]) + " / " + money(snapshot["daily_limit_microusd"])
                + "; month " + money(snapshot["monthly_used_microusd"]) + " / " + money(snapshot["monthly_limit_microusd"])
                + ". Per-request hard ceiling: " + money(ledger.per_request_limit)
                + ". Ambiguous timeouts retain their full reservation. Provider invoices remain authoritative."
            )
        except Exception:
            self.byok_budget_status.setText(
                "The local spend ledger could not be verified. Cloud requests remain blocked until it is available."
            )

    def _adjust_byok_limits(self):
        try:
            config = load_config()
            monthly, ok = QInputDialog.getDouble(
                self, "Monthly BYOK spending limit", "Maximum monthly spend (USD):",
                config.get("byok_monthly_limit_microusd", 5000000) / 1000000, 0.01, 1000.00, 2,
            )
            if not ok: return
            daily, ok = QInputDialog.getDouble(
                self, "Daily BYOK spending limit", "Maximum daily spend (USD):",
                min(config.get("byok_daily_limit_microusd", 1000000) / 1000000, monthly), 0.01, monthly, 2,
            )
            if not ok: return
            per_request, ok = QInputDialog.getDouble(
                self, "Per-request BYOK spending limit", "Maximum cost reservation for one request (USD):",
                min(config.get("byok_per_request_limit_microusd", 100000) / 1000000, daily), 0.01, daily, 2,
            )
            if not ok: return
            save_config_updates({
                "byok_monthly_limit_microusd": int(round(monthly * 1000000)),
                "byok_daily_limit_microusd": int(round(daily * 1000000)),
                "byok_per_request_limit_microusd": int(round(per_request * 1000000)),
            })
            self._refresh_byok_budget_status()
        except Exception as exc:
            QMessageBox.warning(self, "BYOK spending limits not saved", safe_user_error(exc))
    def _set_byok_enabled(self, enabled):
        try:
            if enabled and load_config().get("private_mode_enabled") is True:
                raise PermissionError("Private Mode is enabled. Cloud AI requests are blocked.")
            if enabled and not CredentialVault().contains("openai"):
                raise RuntimeError("Add an OpenAI API key before enabling cloud requests.")
            updates = {
                "byok_enabled": bool(enabled),
                "byok_provider_id": "openai",
                "byok_model_id": "gpt-6-luna",
            }
            if not enabled and load_config().get("ai_mode") == "openai":
                updates["ai_mode"] = "local"
                if hasattr(self, "chat_provider_box"):
                    self.chat_provider_box.blockSignals(True)
                    local_index = self.chat_provider_box.findData("local")
                    if local_index >= 0:
                        self.chat_provider_box.setCurrentIndex(local_index)
                    self.chat_provider_box.blockSignals(False)
            save_config_updates(updates)
            self._refresh_byok_credential_status()
            self._refresh_byok_budget_status()
            self._sync_ai_mode_controls()
            self.statusBar().showMessage(
                "OpenAI cloud requests enabled; each message still requires confirmation."
                if enabled else "OpenAI cloud requests disabled. Local Ollama remains the default.",
                6000,
            )
        except Exception as exc:
            self.byok_enable_check.blockSignals(True)
            self.byok_enable_check.setChecked(False)
            self.byok_enable_check.blockSignals(False)
            try:
                save_config_updates({"byok_enabled": False})
            except Exception:
                pass
            QMessageBox.warning(self, "BYOK setting not enabled", safe_user_error(exc))
            self._refresh_byok_credential_status()
            self._sync_ai_mode_controls()

    def _store_byok_credential(self):
        provider = self._selected_byok_provider()
        try:
            vault = CredentialVault()
            exists = vault.contains(provider)
        except Exception:
            QMessageBox.warning(
                self, "BYOK unavailable",
                "VICE could not access Windows Credential Manager. No key was changed."
            )
            self._refresh_byok_credential_status()
            return
        if exists:
            answer = QMessageBox.question(
                self, "Replace provider key",
                "Replace the stored key for this provider? The previous key will not be retained by VICE.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        secret, accepted = QInputDialog.getText(
            self, "Store provider key",
            f"Paste your {provider.title()} API key. It will be stored only in Windows Credential Manager:",
            QLineEdit.EchoMode.Password,
        )
        if not accepted:
            return
        try:
            vault.store(provider, secret)
            secret = ""
            self._refresh_byok_credential_status()
            QMessageBox.information(
                self, "Provider key stored",
                "The key is stored in this Windows user profile. Cloud requests remain disabled until "
                "you explicitly enable them in Settings. Deleting this key later will not revoke it "
                "at the provider—you must revoke it in the provider's account."
            )
        except Exception:
            secret = ""
            QMessageBox.warning(
                self, "Key not stored",
                "VICE could not store that key. No plaintext copy was saved by VICE."
            )
            self._refresh_byok_credential_status()

    def _delete_byok_credential(self):
        provider = self._selected_byok_provider()
        answer = QMessageBox.question(
            self, "Delete stored provider key",
            f"Delete the stored {provider.title()} key from this Windows user profile? "
            "This does not revoke the key at the provider.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            CredentialVault().delete(provider)
            updates = {"byok_enabled": False}
            if load_config().get("ai_mode") == "openai":
                updates["ai_mode"] = "local"
            save_config_updates(updates)
            self.byok_enable_check.blockSignals(True)
            self.byok_enable_check.setChecked(False)
            self.byok_enable_check.blockSignals(False)
            self._refresh_byok_credential_status()
            self._sync_ai_mode_controls()
            QMessageBox.information(
                self, "Stored key deleted",
                "The local credential was deleted. If you no longer want the key to work, "
                "revoke it separately in the provider's account."
            )
        except Exception:
            QMessageBox.warning(
                self, "Key not deleted",
                "VICE could not delete the stored credential. No provider-side revocation was attempted."
            )
            self._refresh_byok_credential_status()

    def _build_tools_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 24, 32, 24)
        lay.setSpacing(12)
        heading = QLabel("Tools")
        heading.setStyleSheet("font-size: 22px; font-weight: 600;")
        lay.addWidget(heading)
        tabs = QTabWidget()
        self.tools_tabs = tabs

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

        backup_page = QWidget()
        bl = QVBoxLayout(backup_page)
        bl.addWidget(QLabel(
            "Encrypted .vicebackup files are the recommended default. They protect chat, memory, "
            "reminder and task history with a passphrase. Legacy ZIP exports are plaintext and "
            "require a separate opt-in."
        ))
        self.backup_list = QListWidget()
        self.backup_list.currentItemChanged.connect(lambda *_: self._update_backup_controls())
        bl.addWidget(self.backup_list, 1)
        backup_actions = QHBoxLayout()
        self.backup_create_encrypted_btn = QPushButton("Create encrypted backup")
        self.backup_restore_btn = QPushButton("Restore selected backup")
        self.backup_refresh_btn = QPushButton("Refresh backups")
        backup_actions.addWidget(self.backup_create_encrypted_btn)
        backup_actions.addWidget(self.backup_restore_btn)
        backup_actions.addWidget(self.backup_refresh_btn)
        bl.addLayout(backup_actions)
        self.backup_legacy_opt_in = QCheckBox(
            "I understand legacy ZIP backups are unencrypted and may expose personal data."
        )
        self.backup_create_legacy_btn = QPushButton("Create plaintext legacy ZIP")
        self.backup_create_legacy_btn.setEnabled(False)
        self.backup_restore_btn.setEnabled(False)
        bl.addWidget(self.backup_legacy_opt_in)
        bl.addWidget(self.backup_create_legacy_btn)
        self.backup_status_lbl = QLabel(
            "No backup operation has been started. Restores replace local VICE database history."
        )
        self.backup_status_lbl.setWordWrap(True)
        bl.addWidget(self.backup_status_lbl)
        self.database_encryption_status_lbl = QLabel()
        self.database_encryption_status_lbl.setWordWrap(True)
        bl.addWidget(self.database_encryption_status_lbl)
        encryption_actions = QHBoxLayout()
        self.database_encryption_btn = QPushButton("Enable SQLCipher encryption")
        self.database_rotate_key_btn = QPushButton("Rotate encryption key")
        self.database_recover_key_btn = QPushButton("Recover missing key")
        self.database_encryption_btn.clicked.connect(self._enable_database_encryption_from_ui)
        self.database_rotate_key_btn.clicked.connect(self._rotate_database_key_from_ui)
        self.database_recover_key_btn.clicked.connect(self._recover_database_key_from_ui)
        encryption_actions.addWidget(self.database_encryption_btn)
        encryption_actions.addWidget(self.database_rotate_key_btn)
        encryption_actions.addWidget(self.database_recover_key_btn)
        bl.addLayout(encryption_actions)

        storage_title = QLabel("VICE-managed local storage")
        storage_title.setStyleSheet("font-size: 14px; font-weight: 600;")
        bl.addWidget(storage_title)
        storage_help = QLabel(
            "Read-only inventory of VICE-managed files and folders. It does not open file contents "
            "or delete anything. Shared Hugging Face/Ollama model caches, user-selected exports, "
            "and phone transfer/share folders are user-managed and are never removed by VICE cleanup."
        )
        storage_help.setWordWrap(True)
        bl.addWidget(storage_help)
        self.storage_inventory_refresh_btn = QPushButton("Refresh local storage inventory")
        self.storage_inventory_refresh_btn.clicked.connect(self._refresh_storage_inventory)
        bl.addWidget(self.storage_inventory_refresh_btn)
        self.storage_inventory_output = QTextEdit()
        self.storage_inventory_output.setReadOnly(True)
        self.storage_inventory_output.setMinimumHeight(130)
        self.storage_inventory_output.setMaximumHeight(230)
        self.storage_inventory_output.setPlainText("Storage has not been scanned in this session.")
        bl.addWidget(self.storage_inventory_output)

        storage_actions = QHBoxLayout()
        self.storage_delete_combo = QComboBox()
        for label, category in (
            ("VICE runtime logs", "logs"),
            ("VICE backup archives", "backups"),
            ("VICE recovery archives", "recovery"),
            ("VICE browser profile (cookies/site data)", "browser-profile"),
            ("VICE browser settings", "browser-settings"),
            ("Application watchlist", "app-watchlist"),
        ):
            self.storage_delete_combo.addItem(label, category)
        self.storage_delete_btn = QPushButton("Delete selected local files")
        self.storage_delete_btn.clicked.connect(self._delete_selected_managed_storage)
        storage_actions.addWidget(self.storage_delete_combo, 1)
        storage_actions.addWidget(self.storage_delete_btn)
        bl.addLayout(storage_actions)

        data_title = QLabel("Personal data stored in the local database")
        data_title.setStyleSheet("font-size: 14px; font-weight: 600;")
        bl.addWidget(data_title)
        data_help = QLabel(
            "VICE keeps chat, memories, tasks, reminders, notification history and BYOK usage metadata until you delete them. "
            "Battery samples are retained for 7 days (maximum 500); replay nonces expire after 180 seconds. "
            "Paired devices must be revoked through the authenticated companion unpair flow so live phone sessions are cleared. "
            "Deletion below is permanent for the "
            "selected local database category. Existing backups, recovery archives and user-selected exports "
            "may retain separate copies; manage those separately below or in their chosen export location."
        )
        data_help.setWordWrap(True)
        bl.addWidget(data_help)
        data_actions = QHBoxLayout()
        self.privacy_category_combo = QComboBox()
        for label, category in (
            ("Chat history and conversation context", "chat"),
            ("Saved memories", "memories"),
            ("Tasks and saved workflows", "tasks"),
            ("Reminders", "reminders"),
            ("Device/battery history", "device-history"),
            ("Notifications", "notifications"),
            ("Audit events", "audit"),
            ("BYOK usage and spending history", "byok-usage"),
        ):
            self.privacy_category_combo.addItem(label, category)
        self.privacy_inventory_btn = QPushButton("Refresh database inventory")
        self.privacy_delete_btn = QPushButton("Delete selected data")
        data_actions.addWidget(self.privacy_category_combo, 1)
        data_actions.addWidget(self.privacy_inventory_btn)
        data_actions.addWidget(self.privacy_delete_btn)
        bl.addLayout(data_actions)
        self.privacy_data_output = QTextEdit()
        self.privacy_data_output.setReadOnly(True)
        self.privacy_data_output.setMinimumHeight(100)
        self.privacy_data_output.setMaximumHeight(180)
        self.privacy_data_output.setPlainText("Database inventory has not been scanned in this session.")
        bl.addWidget(self.privacy_data_output)
        self.privacy_inventory_btn.clicked.connect(self._refresh_privacy_data_inventory)
        self.privacy_delete_btn.clicked.connect(self._delete_selected_privacy_data)

        self.backup_create_encrypted_btn.clicked.connect(self._create_encrypted_backup_from_ui)
        self.backup_restore_btn.clicked.connect(self._restore_selected_backup_from_ui)
        self.backup_refresh_btn.clicked.connect(self._refresh_backup_data)
        self.backup_create_legacy_btn.clicked.connect(self._create_legacy_backup_from_ui)
        self.backup_legacy_opt_in.toggled.connect(self._update_backup_controls)
        self._backup_busy = False
        self._refresh_database_protection_status()
        self._update_backup_controls()
        tabs.addTab(backup_page, "Data Protection")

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
            self.workflow_list.addItem(f"Could not load workflows: {safe_user_error(exc)}")
        self.activity_list.clear()
        try:
            for run in get_workflow_runs(100):
                self.activity_list.addItem(f"RUN #{run.get('id')} · {run.get('source')} · {run.get('status')} · {run.get('description')}")
            for event in get_activity_history(100):
                self.activity_list.addItem(f"AUDIT · {event.get('event')} · {event.get('details')}")
        except Exception as exc:
            self.activity_list.addItem(f"Could not load activity history: {safe_user_error(exc)}")
        self._refresh_backup_data()

    def _refresh_backup_data(self):
        if not hasattr(self, "backup_list"):
            return
        self.backup_list.clear()
        try:
            for path in list_encrypted_backups():
                item = QListWidgetItem(f"ENCRYPTED · {path.name}")
                item.setData(Qt.ItemDataRole.UserRole, {"path": str(path), "encrypted": True})
                self.backup_list.addItem(item)
            for path in list_backups():
                item = QListWidgetItem(f"PLAINTEXT LEGACY · {path.name}")
                item.setData(Qt.ItemDataRole.UserRole, {"path": str(path), "encrypted": False})
                self.backup_list.addItem(item)
            if self.backup_list.count() == 0:
                self.backup_list.addItem("No local backups found.")
            self.backup_list.setCurrentRow(-1)
            self.backup_status_lbl.setText(
                f"{len(list_encrypted_backups())} encrypted backup(s), "
                f"{len(list_backups())} legacy plaintext backup(s)."
            )
        except Exception as exc:
            self.backup_status_lbl.setText(f"Backup inventory could not be loaded: {safe_user_error(exc)}")
        self._refresh_database_protection_status()
        self._update_backup_controls()

    def _refresh_database_protection_status(self):
        if not hasattr(self, "database_encryption_status_lbl"):
            return
        try:
            status = database_protection_status()
        except Exception as exc:
            status = {
                "state": "status_unavailable",
                "encrypted": None,
                "sqlcipher_available": False,
                "key_state": "unknown",
                "message": f"Database protection status could not be verified: {safe_user_error(exc)}",
            }
        self._database_protection_state = status
        message = str(status.get("message") or "Database protection status is unavailable.")
        if status.get("state") == "unencrypted" and not status.get("sqlcipher_available"):
            message += " SQLCipher is not installed; encryption cannot be enabled until the security extra is installed."
        self.database_encryption_status_lbl.setText(message)

    def _refresh_storage_inventory(self):
        """Start a bounded read-only storage scan outside the GUI thread."""
        if not hasattr(self, "storage_inventory_output"):
            return
        if not self._start_background_job("storage_inventory", storage_inventory):
            self.storage_inventory_output.setPlainText(
                "A storage inventory scan is already running."
            )
            return
        self.storage_inventory_refresh_btn.setEnabled(False)
        self.storage_inventory_output.setPlainText("Scanning VICE-managed storage…")

    def _render_storage_inventory(self, inventory):
        """Render aggregate storage metadata; never display or open file contents."""
        if not hasattr(self, "storage_inventory_output") or not isinstance(inventory, dict):
            return
        lines = [
            "Read-only inventory — file contents were not opened.",
            "External/shared model caches and user-selected exports are not included.",
            "",
        ]
        for category, item in inventory.items():
            if not isinstance(item, dict) or not item.get("exists"):
                lines.append(f"{category}: not present")
                continue
            size = max(0, int(item.get("bytes", 0)))
            if size >= 1024 ** 3:
                size_text = f"{size / (1024 ** 3):.2f} GiB"
            elif size >= 1024 ** 2:
                size_text = f"{size / (1024 ** 2):.2f} MiB"
            elif size >= 1024:
                size_text = f"{size / 1024:.1f} KiB"
            else:
                size_text = f"{size} bytes"
            files = int(item.get("files", 0))
            folders = int(item.get("directories", 0))
            suffix = " — scan limit reached" if item.get("truncated") else ""
            lines.append(
                f"{category}: {files} file(s), {folders} folder(s), {size_text}{suffix}"
            )
            lines.append(f"  {item.get('path', '')}")
        self.storage_inventory_output.setPlainText("\n".join(lines))

    def _delete_selected_managed_storage(self):
        if not hasattr(self, "storage_delete_combo"):
            return
        category = str(self.storage_delete_combo.currentData() or "")
        label = self.storage_delete_combo.currentText()
        if not category:
            return
        warning = (
            "This permanently deletes matching VICE-owned files. Existing backups may be your only "
            "way to recover older data; recovery archives may be required to repair a database/key operation. "
            "Do not delete them unless you have verified another recovery path."
        )
        if category == "browser-profile":
            warning = (
                "This permanently deletes stored VICE browser-session data. "
                "It does not affect your personal browser profile."
            )
        answer = QMessageBox.warning(
            self, "Delete VICE-managed files?",
            f"{warning}\n\nSelected: {label}\n\nContinue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if not self._start_background_job(
            "storage_delete", lambda selected=category: delete_storage_category(selected)
        ):
            self.storage_inventory_output.setPlainText("Another storage operation is already running.")
            return
        self.storage_delete_btn.setEnabled(False)
        self.storage_inventory_refresh_btn.setEnabled(False)
        self.storage_inventory_output.setPlainText(f"Deleting selected {label}…")

    def _refresh_privacy_data_inventory(self):
        """Read aggregate database row counts without exposing stored content."""
        if not hasattr(self, "privacy_data_output"):
            return
        if not self._start_background_job("privacy_inventory", database.data_inventory):
            self.privacy_data_output.setPlainText("A database inventory operation is already running.")
            return
        self.privacy_inventory_btn.setEnabled(False)
        self.privacy_delete_btn.setEnabled(False)
        self.privacy_data_output.setPlainText("Counting local database records…")

    def _render_privacy_data_inventory(self, inventory):
        if not hasattr(self, "privacy_data_output") or not isinstance(inventory, dict):
            return
        tables = inventory.get("tables") if isinstance(inventory.get("tables"), dict) else {}
        lines = [
            "Aggregate counts only — no record contents were read or displayed.",
            f"Database size: {max(0, int(inventory.get('database_bytes', 0)))} bytes",
            "",
        ]
        lines.extend(f"{name}: {max(0, int(count))} record(s)" for name, count in sorted(tables.items()))
        self.privacy_data_output.setPlainText("\n".join(lines))

    def _delete_selected_privacy_data(self):
        if not hasattr(self, "privacy_category_combo"):
            return
        category = str(self.privacy_category_combo.currentData() or "")
        label = self.privacy_category_combo.currentText()
        if not category:
            return
        answer = QMessageBox.warning(
            self,
            "Permanently delete local data?",
            f"This permanently deletes all VICE database records in:\n\n{label}\n\n"
            "This cannot be undone. If you may need the records, create and verify an encrypted backup first. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if category == "chat" and self._inference_workers:
            self.privacy_data_output.setPlainText(
                "Stop the active response and wait for its worker to finish before deleting chat history."
            )
            return
        self._privacy_delete_category = category
        if not self._start_background_job(
            "privacy_delete", lambda selected=category: database.delete_data(selected)
        ):
            self.privacy_data_output.setPlainText("Another privacy database operation is already running.")
            return
        self.privacy_inventory_btn.setEnabled(False)
        self.privacy_delete_btn.setEnabled(False)
        self.privacy_data_output.setPlainText(f"Deleting {label}…")

    def _update_backup_controls(self, *_args):
        if not hasattr(self, "backup_create_encrypted_btn"):
            return
        try:
            legacy_allowed = not database_encryption_enabled()
        except Exception:
            legacy_allowed = False
        self.backup_legacy_opt_in.setEnabled(legacy_allowed and not self._backup_busy)
        self.backup_create_encrypted_btn.setEnabled(not self._backup_busy)
        self.backup_create_legacy_btn.setEnabled(
            not self._backup_busy and legacy_allowed and self.backup_legacy_opt_in.isChecked()
        )
        status = getattr(self, "_database_protection_state", {})
        state = status.get("state")
        sqlcipher_available = bool(status.get("sqlcipher_available"))
        if hasattr(self, "database_encryption_btn"):
            self.database_encryption_btn.setEnabled(
                not self._backup_busy and state == "unencrypted" and sqlcipher_available
            )
        if hasattr(self, "database_rotate_key_btn"):
            self.database_rotate_key_btn.setEnabled(
                not self._backup_busy and state == "encrypted"
            )
        if hasattr(self, "database_recover_key_btn"):
            self.database_recover_key_btn.setEnabled(
                not self._backup_busy
                and state in {"key_missing", "key_invalid_or_database_corrupt"}
            )
        selected = self.backup_list.currentItem()
        selected_data = selected.data(Qt.ItemDataRole.UserRole) if selected else None
        restore_allowed = (
            isinstance(selected_data, dict)
            and bool(selected_data.get("path"))
            and (bool(selected_data.get("encrypted")) or legacy_allowed)
        )
        self.backup_restore_btn.setEnabled(not self._backup_busy and restore_allowed)

    def _prompt_backup_passphrase(
        self, title: str, *, confirm: bool = False, label: str = "Backup passphrase"
    ):
        passphrase, accepted = QInputDialog.getText(
            self, title, f"{label} (minimum 12 characters):",
            QLineEdit.EchoMode.Password,
        )
        if not accepted:
            return None
        if len(passphrase) < 12:
            QMessageBox.warning(self, title, "Use a passphrase with at least 12 characters.")
            return None
        if confirm:
            repeated, repeated_ok = QInputDialog.getText(
                self, title, f"Confirm {label.lower()}:",
                QLineEdit.EchoMode.Password,
            )
            if not repeated_ok:
                return None
            if repeated != passphrase:
                QMessageBox.warning(self, title, "The passphrases did not match. No backup operation was started.")
                return None
        return passphrase

    def _start_backup_job(self, job_id: str, callback) -> bool:
        if self._backup_busy:
            return False
        self._backup_busy = True
        self._update_backup_controls()
        if not self._start_background_job(job_id, callback):
            self._backup_busy = False
            self._update_backup_controls()
            return False
        return True

    def _create_encrypted_backup_from_ui(self):
        passphrase = self._prompt_backup_passphrase("Create encrypted backup", confirm=True)
        if passphrase is None:
            return
        self.backup_status_lbl.setText("Creating encrypted backup…")
        if not self._start_backup_job(
            "backup_create_encrypted",
            lambda: create_encrypted_backup(None, passphrase),
        ):
            self.backup_status_lbl.setText("Another backup operation is already running.")

    def _enable_database_encryption_from_ui(self):
        if self._backup_busy:
            return
        try:
            if database_encryption_enabled():
                QMessageBox.information(
                    self, "Database encryption already enabled",
                    "VICE is already using SQLCipher for its live database.",
                )
                self._update_backup_controls()
                return
        except Exception as exc:
            QMessageBox.warning(
                self, "Database encryption status unavailable",
                f"VICE could not safely verify the current database mode: {safe_user_error(exc)}",
            )
            return

        active_inference = bool(
            self.active_inference is not None and self.active_inference.isRunning()
        )
        active_voice_capture = any(
            worker is not None and worker.isRunning()
            for worker in (self.speech_worker, self.chat_speech_worker)
        )
        active_browser = bool(getattr(self, "_browser_requests", {}))
        active_document = bool(getattr(self, "_document_requests", {}))
        if active_inference or active_voice_capture or active_browser or active_document:
            QMessageBox.warning(
                self, "Database protection unavailable while VICE is busy",
                "Finish active chat, voice, browser and document operations before changing "
                "the live database encryption mode. No data was changed.",
            )
            return

        backup_passphrase = self._prompt_backup_passphrase(
            "Create protected pre-migration backup", confirm=True
        )
        if backup_passphrase is None:
            return
        recovery_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save separate VICE master-key recovery file",
            "VICE-master-key.vicekey",
            "VICE master-key recovery (*.vicekey)",
        )
        if not recovery_path:
            return
        recovery_passphrase = self._prompt_backup_passphrase(
            "Protect master-key recovery file",
            confirm=True,
            label="Recovery passphrase",
        )
        if recovery_passphrase is None:
            return
        if backup_passphrase == recovery_passphrase:
            QMessageBox.warning(
                self, "Use separate passphrases",
                "The encrypted database backup and master-key recovery file must use different passphrases.",
            )
            return

        answer = QMessageBox.question(
            self,
            "Enable SQLCipher database encryption",
            "VICE will create an encrypted pre-migration recovery backup including paired-device "
            "state, create a separate passphrase-protected master-key recovery file, migrate the "
            "live database to SQLCipher, and verify the result. Save the recovery file outside "
            "VICE's local data directory, preferably on removable or separately protected storage. "
            "Close every other VICE instance before continuing. Keep both passphrases safe; VICE "
            "does not store them. Do not interrupt the migration. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.backup_status_lbl.setText(
            "Preparing encrypted recovery material and SQLCipher migration. Do not close VICE…"
        )
        if not self._start_backup_job(
            "database_encryption_migration",
            lambda: enable_database_encryption(
                backup_passphrase, recovery_path, recovery_passphrase
            ),
        ):
            self.backup_status_lbl.setText(
                "Another data-protection operation is already running. No migration was started."
            )

    def _rotate_database_key_from_ui(self):
        if self._backup_busy:
            return
        self._refresh_database_protection_status()
        if getattr(self, "_database_protection_state", {}).get("state") != "encrypted":
            QMessageBox.warning(
                self, "Key rotation unavailable",
                "VICE could not verify the encrypted database and protected key. No rotation was started.",
            )
            return
        active_inference = bool(
            self.active_inference is not None and self.active_inference.isRunning()
        )
        active_voice_capture = any(
            worker is not None and worker.isRunning()
            for worker in (self.speech_worker, self.chat_speech_worker)
        )
        if active_inference or active_voice_capture or getattr(self, "_browser_requests", {}) or getattr(self, "_document_requests", {}):
            QMessageBox.warning(
                self, "Key rotation unavailable while VICE is busy",
                "Finish active chat, voice, browser and document operations before rotating the database key.",
            )
            return
        backup_passphrase = self._prompt_backup_passphrase(
            "Create encrypted pre-rotation backup", confirm=True
        )
        if backup_passphrase is None:
            return
        recovery_path, _ = QFileDialog.getSaveFileName(
            self, "Save new master-key recovery file", "VICE-master-key-rotated.vicekey",
            "VICE master-key recovery (*.vicekey)",
        )
        if not recovery_path:
            return
        recovery_passphrase = self._prompt_backup_passphrase(
            "Protect new master-key recovery file", confirm=True, label="Recovery passphrase"
        )
        if recovery_passphrase is None:
            return
        if backup_passphrase == recovery_passphrase:
            QMessageBox.warning(
                self, "Use separate passphrases",
                "The encrypted backup and new-key recovery file must use different passphrases.",
            )
            return
        answer = QMessageBox.question(
            self, "Rotate SQLCipher master key",
            "VICE will create a full encrypted backup, generate a new SQLCipher key, "
            "export a separate passphrase-protected recovery file, and atomically replace "
            "the encrypted database through a validated staging copy. Close every other VICE "
            "instance and keep both passphrases safe. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.backup_status_lbl.setText("Preparing protected backup and rotating the SQLCipher key…")
        if not self._start_backup_job(
            "database_key_rotation",
            lambda: rotate_database_encryption_key(
                backup_passphrase, recovery_path, recovery_passphrase
            ),
        ):
            self.backup_status_lbl.setText("Another data-protection operation is already running.")

    def _recover_database_key_from_ui(self):
        if self._backup_busy:
            return
        self._refresh_database_protection_status()
        state = getattr(self, "_database_protection_state", {}).get("state")
        if state not in {"key_missing", "key_invalid_or_database_corrupt"}:
            QMessageBox.warning(
                self, "Key recovery unavailable",
                "Recovery is available only when VICE detects a missing or invalid protected key "
                "for an encrypted database. The selected recovery key must independently pass "
                "SQLCipher integrity validation before any existing key file can be moved.",
            )
            return
        replace_invalid_key = state == "key_invalid_or_database_corrupt"
        recovery_path, _ = QFileDialog.getOpenFileName(
            self, "Select VICE master-key recovery file", "",
            "VICE master-key recovery (*.vicekey)",
        )
        if not recovery_path:
            return
        recovery_passphrase = self._prompt_backup_passphrase(
            "Unlock master-key recovery file", label="Recovery passphrase"
        )
        if recovery_passphrase is None:
            return
        title = "Recover invalid SQLCipher key" if replace_invalid_key else "Recover missing SQLCipher key"
        explanation = (
            "VICE will first verify the selected recovery key against the encrypted database. "
            "If it passes integrity validation, the invalid existing protected key will be moved "
            "intact to a uniquely named quarantine file before the recovered key is installed. "
            "A key that still opens the database will never be replaced. Continue?"
            if replace_invalid_key else
            "VICE will decrypt the selected recovery envelope, verify that its key opens the "
            "encrypted database and passes integrity validation, then install it using Windows DPAPI. "
            "An existing protected key file will never be overwritten. Continue?"
        )
        answer = QMessageBox.question(
            self, title, explanation,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.backup_status_lbl.setText("Verifying the recovery key against the encrypted database…")
        if not self._start_backup_job(
            "database_key_recovery",
            lambda: recover_database_master_key(
                recovery_path, recovery_passphrase, replace_invalid_key=replace_invalid_key
            ),
        ):
            self.backup_status_lbl.setText("Another data-protection operation is already running.")

    def _create_legacy_backup_from_ui(self):
        if not self.backup_legacy_opt_in.isChecked():
            QMessageBox.warning(
                self, "Plaintext backup disabled",
                "Check the explicit legacy plaintext opt-in before creating an unencrypted ZIP backup.",
            )
            return
        if database_encryption_enabled():
            QMessageBox.warning(
                self, "Plaintext backup unavailable",
                "Plaintext ZIP backups are not permitted while database encryption is enabled.",
            )
            self._update_backup_controls()
            return
        answer = QMessageBox.question(
            self, "Confirm plaintext legacy export",
            "This ZIP backup is NOT encrypted and may expose chats, memories, reminders, "
            "device history and task history. Continue only if you have a protected destination.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.backup_status_lbl.setText("Creating explicitly requested plaintext legacy backup…")
        if not self._start_backup_job(
            "backup_create_legacy",
            lambda: create_backup(None, allow_plaintext=True),
        ):
            self.backup_status_lbl.setText("Another backup operation is already running.")

    def _restore_selected_backup_from_ui(self):
        active_inference = any(
            worker is not None and worker.isRunning()
            for worker in tuple(self._inference_workers)
        )
        active_background = any(
            worker is not None and worker.isRunning()
            for worker in tuple(self._background_workers.values())
        )
        active_voice_capture = any(
            worker is not None and worker.isRunning()
            for worker in (self.speech_worker, self.chat_speech_worker)
        )
        active_browser = bool(getattr(self, "_browser_requests", {}))
        active_document = bool(getattr(self, "_document_requests", {}))
        if active_inference or active_background or active_voice_capture or active_browser or active_document:
            QMessageBox.warning(
                self, "Restore unavailable while VICE is busy",
                "Stop active chat/voice generation or dictation and finish other background, browser or document tasks "
                "before restoring a backup. No data was changed.",
            )
            return
        selected = self.backup_list.currentItem()
        details = selected.data(Qt.ItemDataRole.UserRole) if selected else None
        if not isinstance(details, dict) or not details.get("path"):
            QMessageBox.information(self, "Restore backup", "Select a backup from the list first.")
            return
        encrypted = bool(details.get("encrypted"))
        title = "Restore encrypted backup" if encrypted else "Restore legacy plaintext backup"
        passphrase = self._prompt_backup_passphrase(
            title, confirm=not encrypted
        )
        if passphrase is None:
            return
        if encrypted:
            callback = lambda: restore_encrypted_backup(details["path"], passphrase)
        else:
            callback = lambda: restore_backup(
                details["path"], pre_restore_passphrase=passphrase
            )
        answer = QMessageBox.question(
            self, "Confirm VICE restore",
            "This replaces local VICE database history. A current encrypted pre-restore backup "
            "will be created with the passphrase you entered. Configuration and paired-device "
            "credentials are not restored. Restart VICE after a successful restore. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.backup_status_lbl.setText("Validating backup and preparing encrypted pre-restore protection…")
        if not self._start_backup_job("backup_restore", callback):
            self.backup_status_lbl.setText("Another backup operation is already running.")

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
            self._notify_event("Workflow created", f"Workflow #{workflow_id} was saved. It will require approval when due.", "success", "workflow")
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
    def _sidebar_icon(self, key: str, active: bool = False) -> QIcon:
        """Return a cached, high-DPI inline SVG icon for a navigation destination."""
        color = MODE_ICON_ACTIVE if active else MODE_ICON_INACTIVE
        cache_key = (str(key), bool(active), color)
        cached = self.nav_icon_cache.get(cache_key)
        if cached is not None:
            return cached
        svg = SIDEBAR_ICON_SVGS.get(str(key))
        icon = render_mode_svg_icon(svg, color) if svg else QIcon()
        self.nav_icon_cache[cache_key] = icon
        return icon

    def _toggle_sidebar(self):
        self.sidebar_collapsed = not self.sidebar_collapsed
        self.left_sidebar.setFixedWidth(68 if self.sidebar_collapsed else 232)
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
        for key, btn in self.nav_buttons.items():
            full = btn.property("full_label") or btn.text()
            is_active = bool(btn.property("active"))
            btn.setIcon(self._sidebar_icon(key, is_active))
            btn.setText("" if self.sidebar_collapsed else full)
            btn.setToolTip(full if self.sidebar_collapsed else "")
            btn.setIconSize(QSize(21, 21) if self.sidebar_collapsed else QSize(19, 19))
            btn.setFixedHeight(42)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.setStyleSheet(
                "text-align: center; padding: 7px 0;" if self.sidebar_collapsed
                else "text-align: left; padding: 7px 10px;"
            )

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
        if key == "tools":
            self._refresh_tools_data()
        elif key == "applications" and not self._apps_inventory:
            self._refresh_apps()
        for k, btn in self.nav_buttons.items():
            if not btn.property("full_label"):
                btn.setProperty("full_label", btn.text())
            btn.setProperty("active", k == key)
            btn.setIcon(self._sidebar_icon(k, k == key))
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
            outcome = getattr(worker, "request_outcome", None)
            if outcome is not None:
                callback(reply, action_note, outcome)
            else:
                callback(reply, action_note)
        except Exception as exc:
            self._notify_event("UI result update failed", safe_user_error(exc), "error", "system")
            self.statusBar().showMessage(
                f"Could not update the completed inference result: {safe_user_error(exc)}",
                10000,
            )

    @Slot(object, str)
    def _dispatch_inference_failed(self, worker, error):
        callback = getattr(worker, "_ui_failed_callback", None)
        worker._ui_failed_callback = None
        if callback is None:
            return
        try:
            outcome = getattr(worker, "request_outcome", None)
            if outcome is not None:
                callback(error, outcome)
            else:
                callback(error)
        except Exception as exc:
            self._notify_event("UI error handling failed", safe_user_error(exc), "error", "system")
            self.statusBar().showMessage(
                f"Could not update the inference error state: {safe_user_error(exc)}",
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
                    self.response_mode = "quick"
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
        elif job_id == "freellmapi_test":
            self.freellmapi_test_btn.setEnabled(load_config().get("private_mode_enabled") is not True)
        elif job_id in {"storage_inventory", "storage_delete"}:
            self.storage_inventory_refresh_btn.setEnabled(True)
            self.storage_delete_btn.setEnabled(True)
        elif job_id == "privacy_inventory":
            self.privacy_inventory_btn.setEnabled(True)
            self.privacy_delete_btn.setEnabled(True)
        elif job_id == "privacy_delete":
            inventory_worker = self._background_workers.get("privacy_inventory")
            inventory_running = bool(inventory_worker and inventory_worker.isRunning())
            self.privacy_inventory_btn.setEnabled(not inventory_running)
            self.privacy_delete_btn.setEnabled(not inventory_running)
        elif job_id == "voice_install":
            self._voice_profiles = self.voice_manager.catalogue()
            profile_id = getattr(self, "_voice_install_profile_id", None)
            self._refresh_voice_profile_choices(preferred_id=profile_id)
            self._on_voice_profile_changed(self.voice_profile_combo.currentIndex())
            self.statusBar().showMessage("Voice model installed locally.", 6000)
        elif job_id in {
            "backup_create_encrypted", "backup_create_legacy", "backup_restore",
            "database_encryption_migration", "database_key_rotation", "database_key_recovery",
        }:
            self._backup_busy = False
            self._update_backup_controls()
        worker.deleteLater()

    def _on_background_completed(self, job_id: str, result):
        worker = self.sender()
        if worker is not None and self._background_workers.get(job_id) is not worker:
            return
        if job_id == "notification_poll":
            self._apply_notification_poll_state(result)
        elif job_id in {"notification_history", "notification_mark_read"}:
            self._apply_notification_history(result)
        elif job_id == "reminder_poll":
            self._apply_due_reminder_notifications(result)
        elif job_id == "reminder_refresh":
            self._apply_reminder_lists(result)
        elif job_id == "storage_inventory":
            self._render_storage_inventory(result)
        elif job_id == "storage_delete":
            deleted = result if isinstance(result, dict) else {}
            self.storage_inventory_output.setPlainText(
                f"Storage cleanup completed: {max(0, int(deleted.get('deleted', 0)))} item(s), "
                f"{max(0, int(deleted.get('bytes', 0)))} bytes removed.\n"
                "Refresh the inventory to verify the remaining VICE-managed files."
            )
        elif job_id == "privacy_inventory":
            self._render_privacy_data_inventory(result)
        elif job_id == "privacy_delete":
            deleted = result if isinstance(result, dict) else {}
            total = sum(max(0, int(value)) for value in deleted.values())
            details = ", ".join(f"{name}: {count}" for name, count in sorted(deleted.items()))
            category = str(getattr(self, "_privacy_delete_category", "") or "")
            self.privacy_data_output.setPlainText(
                f"Deletion completed. {total} record(s) removed.\n{details or 'No matching records were present.'}"
            )
            if category == "chat":
                # The visible chat list and model summary cache are in-memory
                # copies of the same private records; clear them with SQLite.
                cache = getattr(self.ollama, "_summary_cache", None)
                if isinstance(cache, dict):
                    cache.clear()
                self.chats = load_chats()
                if not self.chats:
                    new_id = create_chat()
                    self.chats = [{"id": str(new_id), "title": "New chat", "messages": []}]
                self.active_chat_id = self.chats[0]["id"]
                self._render_recent_chats()
                self._load_active_chat()
            elif category in {"tasks", "audit"}:
                self._refresh_tools_data()
            elif category == "notifications":
                for toast in tuple(getattr(self, "_notification_toasts", {}).values()):
                    toast.close()
                self._notification_toasts.clear()
                self._notification_toast_queue.clear()
                self._notification_queued_ids.clear()
                self._update_notifications_button(0)
                if self._notification_dialog is not None and self._notification_dialog.isVisible():
                    self._refresh_notification_history_dialog()
                self._poll_notifications()
            elif category == "reminders":
                self.reminders = get_reminders()
                self.recurring_reminders = get_recurring_reminders()
                self._render_reminders()
            self._refresh_privacy_data_inventory()
        elif job_id == "freellmapi_test":
            self._freellmapi_profile_verified = bool(isinstance(result, dict) and result.get("connected"))
            self.freellmapi_status.setText(
                "Connected. The 'vice-free' route exists. Confirm that its chain contains only recurring no-cost, no-payment-method models."
                if self._freellmapi_profile_verified else "The gateway did not verify the 'vice-free' route."
            )
            self._refresh_freellmapi_status()
            if self._freellmapi_profile_verified:
                QMessageBox.information(
                    self, "FreeLLMAPI connected",
                    "VICE reached the local gateway and found the 'vice-free' route. "
                    "Before enabling it, make sure that chain contains only recurring free models with no payment-card or credit overage."
                )
        elif job_id == "models":
            if isinstance(result, dict):
                state = result
                connected = bool(state.get("reachable"))
                models = list(state.get("installed_models") or [])
                configured_model = str(state.get("configured_model") or "").strip()
                loaded_models = state.get("loaded_models")
                inference_state = str(state.get("inference_readiness") or "unknown")
            else:
                # Compatibility with a legacy worker result.
                connected, models = result
                configured_model = str(getattr(self.ollama, "active_model", "") or "").strip()
                loaded_models = None
                inference_state = "unknown"
            self.model_combo.blockSignals(True)
            self.model_combo.clear()
            self.model_combo.addItems(models)
            index = self.model_combo.findText(configured_model)
            if index >= 0:
                self.model_combo.setCurrentIndex(index)
            self.model_combo.blockSignals(False)
            configured_missing = bool(
                configured_model and configured_model.casefold() not in {name.casefold() for name in models}
            )
            if not connected:
                status = "Ollama unreachable · installed/loaded inventory unavailable"
                if configured_model:
                    status += f" · configured: {configured_model} (not verified)"
            else:
                status = f"Local Ollama connected · {len(models)} installed model(s)"
                if not models:
                    status += " · no models installed"
                if configured_missing:
                    status += f" · configured model {configured_model} is not installed"
                if loaded_models is None:
                    status += " · loaded-model status unavailable"
                else:
                    status += f" · {len(loaded_models)} currently loaded"
                if inference_state == "not_probed":
                    status += " · inference readiness not yet verified"
                elif inference_state == "not_installed":
                    status += " · inference unavailable: configured model missing"
            self.model_status_lbl.setText(status)
            self._model_discovery_result_handled = True
        elif job_id == "gaming_launch":
            if isinstance(result, dict) and result.get("ok"):
                self.voice_status_lbl.setText("Game launch accepted · releasing VICE resources before exit.")
                QTimer.singleShot(250, self, self._close_after_gaming_launch)
            else:
                self._rollback_gaming_transition_checkpoint()
                self._gaming_transition_pending = False
                self._set_gaming_controls_enabled(True)
                message = str((result or {}).get("message") or "Game launch could not be completed.")
                recovery = str((result or {}).get("recovery") or "")
                self.voice_status_lbl.setText(message)
                self._notify_event("Gaming Mode could not start", message + (f" {recovery}" if recovery else ""), "warning", "application")
        elif job_id == "gaming_recovery":
            self.statusBar().showMessage(
                "VICE model restored after Gaming Mode could not close."
                if result else "Gaming Mode rollback completed, but the model could not be reloaded automatically.",
                12000,
            )
        elif job_id == "apps":
            self.apps_rescan_btn.setEnabled(True)
            from .application_library import merge_application_entries
            self._apps_inventory = merge_application_entries(result or [])
            self._filter_apps(self.apps_search.text())
            self.apps_status_lbl.setText(
                f"Host scan completed · {len(self._apps_inventory)} unique launch entries found."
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
        elif job_id == "database_encryption_migration":
            self._refresh_backup_data()
            backup_name = Path(result.get("backup", "")).name
            recovery_name = Path(result.get("recovery_file", "")).name
            self.backup_status_lbl.setText(
                "SQLCipher database encryption is enabled and the final integrity check passed. "
                "Restart VICE before continuing."
            )
            self._notify_event(
                "Database encryption enabled",
                "The live database is protected with SQLCipher. Restart VICE to reload all database users.",
                "success",
                "system",
            )
            QMessageBox.information(
                self, "Database encryption enabled",
                "SQLCipher migration and integrity verification completed.\n\n"
                f"Encrypted recovery backup: {backup_name}\n"
                f"Separate master-key recovery file: {recovery_name}\n\n"
                "Keep both passphrases safe and store the recovery file separately. "
                "Restart VICE before continuing.",
            )
        elif job_id == "database_key_rotation":
            self._refresh_backup_data()
            self.backup_status_lbl.setText(
                "SQLCipher key rotation completed and the new key passed integrity validation. Restart VICE."
            )
            QMessageBox.information(
                self, "SQLCipher key rotated",
                "The database key was rotated successfully.\n\n"
                f"Encrypted pre-rotation backup: {Path(result.get('backup', '')).name}\n"
                f"New master-key recovery file: {Path(result.get('recovery_file', '')).name}\n\n"
                "Keep both passphrases safe and store the recovery file separately. Restart VICE.",
            )
        elif job_id == "database_key_recovery":
            self._refresh_database_protection_status()
            self.backup_status_lbl.setText(
                "The recovered DPAPI key was verified against the encrypted database. Restart VICE."
            )
            quarantine = result.get("quarantined_invalid_key_file")
            details = (
                f" The invalid previous key was preserved as {Path(quarantine).name}."
                if quarantine else ""
            )
            QMessageBox.information(
                self, "Database key recovered",
                "The recovery key passed SQLCipher integrity validation and was installed using Windows DPAPI."
                + details + " Restart VICE before continuing.",
            )
        elif job_id == "backup_create_encrypted":
            self._refresh_backup_data()
            self.backup_status_lbl.setText(f"Encrypted backup created: {Path(result).name}")
            self._notify_event("Encrypted backup created", f"Saved {Path(result).name}.", "success", "system")
        elif job_id == "backup_create_legacy":
            self.backup_legacy_opt_in.setChecked(False)
            self._refresh_backup_data()
            self.backup_status_lbl.setText(f"Legacy plaintext backup created: {Path(result).name}")
            self._notify_event(
                "Legacy plaintext backup created",
                "This archive is unencrypted. Store it only in a protected location.",
                "warning",
                "system",
            )
        elif job_id == "backup_restore":
            self._refresh_backup_data()
            self.backup_status_lbl.setText(
                "Restore completed. Restart VICE before continuing so visible history is reloaded."
            )
            self._notify_event(
                "VICE restore completed",
                "Restart VICE before continuing to reload restored history.",
                "success",
                "system",
            )
            QMessageBox.information(
                self, "Restore completed",
                "The backup was restored and the current database was preserved in an encrypted "
                "pre-restore backup. Restart VICE before continuing.",
            )


    def _on_background_failed(self, job_id: str, error: str):
        worker = self.sender()
        if worker is not None and self._background_workers.get(job_id) is not worker:
            return
        if job_id in {"storage_inventory", "storage_delete"}:
            self.storage_inventory_output.setPlainText(
                f"VICE storage operation failed: {safe_user_error(error)}"
            )
            return
        if job_id in {"privacy_inventory", "privacy_delete"}:
            self.privacy_data_output.setPlainText(
                f"Privacy database operation failed: {safe_user_error(error)}"
            )
            return
        if job_id in {"database_key_rotation", "database_key_recovery"}:
            self._refresh_database_protection_status()
            self.backup_status_lbl.setText(
                "Database key maintenance did not complete. Preserve the encrypted backup, key-rotation journal "
                "and all recovery files; inspect the error before retrying."
            )
            QMessageBox.critical(
                self, "Database key maintenance failed",
                "VICE could not complete the requested key operation.\n\n"
                f"{safe_user_error(error, fallback='The operation failed safely.')}\n\n"
                "Do not delete the database, protected key, rotation journal, encrypted backups or recovery files.",
            )
            return
        if job_id == "database_encryption_migration":
            self._refresh_backup_data()
            self.backup_status_lbl.setText(
                "Database encryption migration did not complete. Do not delete any generated "
                "backup or recovery file; inspect the error before retrying."
            )
            QMessageBox.critical(
                self, "Database encryption migration failed",
                "VICE could not complete the database-protection workflow.\n\n"
                f"{safe_user_error(error, fallback='The migration failed safely.')}\n\n"
                "Keep any generated encrypted backup and master-key recovery file. "
                "If the message says the migration completed but the setting was not committed, "
                "do not restart VICE until the database/configuration state has been repaired.",
            )
            return
        if job_id == "voice_install":
            self.voice_profile_status.setText(
                "Voice installation failed. Check the local runtime and try again."
            )
            self.statusBar().showMessage(
                safe_user_error(error, fallback="Could not install that voice model."), 10000
            )
            self._update_voice_profile_actions()
            return
        if job_id == "notification_poll":
            if not self._notification_storage_error_reported:
                self.statusBar().showMessage(
                    f"Notification history is temporarily unavailable: {safe_user_error(error)}",
                    10000,
                )
                self._notification_storage_error_reported = True
            return
        if job_id in {"notification_history", "notification_mark_read"}:
            self.statusBar().showMessage(
                f"Notification history could not be refreshed: {safe_user_error(error)}", 10000
            )
            if job_id == "notification_mark_read":
                self._poll_notifications()
            return
        if job_id == "reminder_refresh":
            self.statusBar().showMessage(
                f"Reminder list refresh failed: {safe_user_error(error)}", 8000
            )
            return
        if job_id == "reminder_poll":
            if not self._reminder_poll_error_reported:
                self.statusBar().showMessage(
                    f"Reminder delivery is temporarily unavailable: {safe_user_error(error)}", 10000
                )
                self._reminder_poll_error_reported = True
            return
        if job_id.startswith("notification_toast_dismiss:"):
            return
        self._notify_event(f"{job_id.title()} task failed", safe_user_error(error), "error", "system")
        if job_id == "freellmapi_test":
            self._freellmapi_profile_verified = False
            self.freellmapi_status.setText("Connection test failed: " + safe_user_error(error))
            self.freellmapi_test_btn.setEnabled(load_config().get("private_mode_enabled") is not True)
            return
        if job_id == "models":
            self.model_status_lbl.setText(f"Local Ollama discovery failed: {error}")
            self._model_discovery_result_handled = True
        elif job_id == "gaming_launch":
            self._rollback_gaming_transition_checkpoint()
            self._gaming_transition_pending = False
            self._set_gaming_controls_enabled(True)
            self.voice_status_lbl.setText(f"Gaming Mode preparation failed safely: {error}")
            self._notify_event("Gaming Mode preparation failed", safe_user_error(error), "error", "application")
            if self._start_background_job("gaming_recovery", self.ollama.warmup_active_model):
                self.statusBar().showMessage("Attempting to restore the configured VICE model…", 10000)
        elif job_id == "gaming_recovery":
            self.statusBar().showMessage(f"VICE model recovery failed: {error}", 15000)
        elif job_id == "apps":
            self.apps_rescan_btn.setEnabled(True)
            self.apps_status_lbl.setText(f"Application scan failed safely: {error}")
        elif job_id == "diagnostics":
            self.diagnostics_status.setText("Diagnostics could not complete. Check local VICE setup and try again.")
            self.diagnostics_copy_btn.setEnabled(False)
        elif job_id in {"backup_create_encrypted", "backup_create_legacy", "backup_restore"}:
            if job_id == "backup_create_legacy":
                self.backup_legacy_opt_in.setChecked(False)
            self.backup_status_lbl.setText(f"Backup operation failed safely: {safe_user_error(error)}")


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

    def _on_network_topology_changed(self):
        """Debounce native Windows interface/address/route notifications."""
        timer = getattr(self, "_network_recovery_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(self._refresh_after_network_topology_change)
            self._network_recovery_timer = timer
        timer.start(1500)

    def _refresh_after_network_topology_change(self):
        """Refresh local service state without replaying interrupted web actions."""
        if self.broker.stopped:
            return
        self._refresh_models()
        browser_worker = getattr(self, "browser_worker", None)
        if browser_worker is not None and browser_worker.isRunning():
            try:
                self._submit_browser("status")
            except Exception:
                pass
        self.statusBar().showMessage(
            "Windows network interfaces, addresses or routes changed. VICE refreshed local "
            "model and browser-session status; it will not replay interrupted uploads, "
            "form submissions or browser actions.",
            10000,
        )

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
        if not self._start_background_job("models", lambda: OllamaManager().discover_model_state()):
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
        self._notify_event("System vitals unavailable", safe_user_error(error), "warning", "system")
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
        if self._live_mode_active and self._live_session is not None:
            self._live_session.speaking(self._live_generation)
            self._live_session.touch(self._live_generation)
        self.orb.set_orb_state("speaking")
        self.mute_btn.setVisible(True)
        self.voice_status_lbl.setText("Speaking response…")

    def _on_tts_finished(self):
        self.orb.set_orb_state("idle")
        self.mute_btn.setVisible(False)
        if not self.broker.stopped:
            self.voice_status_lbl.setText("Ready · Click orb or speak a command")
        if self._live_mode_active:
            self._continue_live_session_after_response()
        elif self._wake_word_resume_requested:
            QTimer.singleShot(100, self, self._resume_wake_word_if_idle)

    def _on_tts_error(self, message: str):
        """Tell the user when local speech failed instead of silently staying quiet."""
        safe_message = str(message or "").strip()[:300] or "Voice output is unavailable."
        self.statusBar().showMessage(safe_message, 10000)
        self._notify_event(
            "Voice output unavailable",
            safe_message,
            "warning",
            "voice",
        )

    def _resume_wake_word_if_idle(self):
        """Restore an opted-in wake listener after speech capture and TTS release."""
        if not self._wake_word_resume_requested or self.broker.stopped:
            return False
        if self.wake_worker is not None and self.wake_worker.isRunning():
            return False
        if self.speech_worker is not None and self.speech_worker.isRunning():
            return False
        if self.chat_speech_worker is not None and self.chat_speech_worker.isRunning():
            return False
        inference = getattr(self, "active_inference", None)
        if inference is not None and inference.isRunning():
            return False
        if bool(getattr(self.tts, "is_speaking", False)):
            return False
        if self._pending_microphone_target is not None:
            return False
        self.voice_status_lbl.setText("Restoring wake-word listener…")
        self._request_microphone_handoff("wake")
        return True

    def _toggle_think(self):
        self.think_mode = self.think_btn.isChecked()
        self.response_mode = response_mode_for_think_toggle(self.think_mode)
        config = load_config()
        model_key = "reasoning_model" if self.think_mode else "fast_model"
        target = str(config.get(model_key, self.ollama.active_model)).strip()
        idx = self.model_combo.findText(target)
        if idx >= 0:
            self.model_combo.setCurrentIndex(idx)

    def _cancel_microphone_handoff(self):
        self._microphone_handoff_generation += 1
        self._pending_microphone_target = None

    def _request_microphone_handoff(self, target):
        """Serialize microphone ownership and interrupt VICE speech for user input."""
        # User input takes priority over generated speech. Stop TTS before
        # waiting for microphone ownership so playback cannot talk over capture.
        if target in {"voice", "chat", "wake"} and self.tts.is_speaking:
            self.tts.stop()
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
                if target == "voice" and self.wake_btn.objectName() in {
                    "WakeOn", "WakeStarting", "WakeReconnecting"
                }:
                    self._wake_word_resume_requested = True
                    self._set_wake_button_state(False, state="paused")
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
            self.voice_status_lbl.setText("Stopping microphone capture…")
            self.mic_analyzer.stop()
            self.orb.set_orb_state("idle")
            icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
            self.voice_mic_btn.setIcon(make_mic_icon(icon_col, False))
            return
        self._request_microphone_handoff("voice")

    def _start_voice_capture_now(self):
        # Thread creation and stream-open are not proof of live audio. Keep the
        # orb and microphone indicator idle until listen_once accepts its first frame.
        self.orb.set_orb_state("idle")
        self.voice_status_lbl.setText("Starting microphone capture…")
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.voice_mic_btn.setIcon(make_mic_icon(icon_col, False))
        self.mic_analyzer.start()
        if getattr(self, "_live_mode_active", False) and getattr(self, "_live_session", None) is not None:
            live_config = load_config()
            self.speech_worker = SpeechCaptureWorker(
                max_capture_seconds=live_config.get("live_turn_max_seconds", 30),
                start_timeout_seconds=live_config.get("live_turn_start_timeout_seconds", 8),
            )
        else:
            self.speech_worker = SpeechCaptureWorker()
        if getattr(self, "_live_mode_active", False) and getattr(self, "_live_session", None) is not None:
            self.speech_worker.transcribed.connect(self._on_live_transcript)
        else:
            self.speech_worker.transcribed.connect(self._execute_voice_command)
        self.speech_worker.stream_opened.connect(self._on_speech_capture_stream_opened)
        self.speech_worker.listening_started.connect(self._on_speech_capture_started)
        self.speech_worker.reconnecting.connect(self._on_speech_capture_reconnecting)
        self.speech_worker.error.connect(self._on_speech_capture_error)
        self.speech_worker.finished_listening.connect(self._on_speech_capture_done)
        self.speech_worker.start()

    def _on_speech_capture_stream_opened(self, worker):
        if worker is not self.speech_worker or getattr(worker, "cancelled", False):
            return
        # The stream is open, but do not show Listening until the first
        # valid microphone frame has reached the capture pipeline.
        self.orb.set_orb_state("idle")
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.voice_mic_btn.setIcon(make_mic_icon(icon_col, False))
        self.voice_status_lbl.setText("Microphone stream open · waiting for audio frames…")

    def _on_speech_capture_started(self, worker):
        if worker is not self.speech_worker or getattr(worker, "cancelled", False):
            return
        if getattr(self, "_live_mode_active", False) and getattr(self, "_live_session", None) is not None:
            self._live_session.listening(self._live_generation)
            self._live_session.touch(self._live_generation)
        self.orb.set_orb_state("listening")
        self.voice_status_lbl.setText("Listening · Live Mode" if getattr(self, "_live_mode_active", False) else "Listening to microphone input…")
        self.voice_mic_btn.setIcon(make_mic_icon(self.theme_cfg["accent"], True))

    def _on_speech_capture_reconnecting(self, worker, message):
        if worker is not self.speech_worker or getattr(worker, "cancelled", False):
            return
        self.orb.set_orb_state("idle")
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.voice_mic_btn.setIcon(make_mic_icon(icon_col, False))
        self.voice_status_lbl.setText(f"Microphone reconnecting · {message}")

    @Slot(str)
    def _on_speech_capture_error(self, message):
        self.orb.set_orb_state("idle")
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.voice_mic_btn.setIcon(make_mic_icon(icon_col, False))
        self._notify_event("Voice capture failed", str(message), "error", "voice")
        self.voice_status_lbl.setText(str(message))
        if getattr(self, "_live_mode_active", False):
            # A failed device/stream must not create an automatic retry loop.
            self._end_live_session(f"Live Mode paused after a microphone error: {message}", restore_wake=True)

    def _on_speech_capture_done(self):
        self.mic_analyzer.stop()
        self.orb.set_orb_state("idle")
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.voice_mic_btn.setIcon(make_mic_icon(icon_col, False))
        current_status = self.voice_status_lbl.text()
        if current_status.startswith((
            "Starting microphone capture",
            "Microphone stream open",
            "Listening to microphone input",
            "Microphone reconnecting",
            "Stopping microphone capture",
        )):
            self.voice_status_lbl.setText("Ready · Click orb or speak a command")
        if getattr(self, "_live_mode_active", False) and getattr(self, "_live_session", None) is not None:
            if self._live_session.state == "LISTENING":
                QTimer.singleShot(120, self, self._start_next_live_capture)
        elif self._wake_word_resume_requested:
            QTimer.singleShot(100, self, self._resume_wake_word_if_idle)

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

    def _runtime_capability_facts(self, output_surface="chat"):
        """Snapshot non-secret readiness facts on the UI thread before inference."""
        try:
            reminder_status = "available (local SQLite)"
            get_reminders()
            get_recurring_reminders()
        except Exception:
            reminder_status = "unavailable"

        wake_button = getattr(self, "wake_btn", None)
        wake_enabled = wake_button.objectName() == "WakeOn" if wake_button is not None else None
        wake_worker = getattr(self, "wake_worker", None)
        wake_status = getattr(wake_worker, "listener_status", {}) if wake_worker is not None else {}
        if not isinstance(wake_status, dict):
            wake_status = {}
        wake_word_stopping = bool(wake_enabled and wake_button is not None and not wake_button.isEnabled())
        push_to_talk_starting = any(
            self._runtime_worker_status(attribute) == "running"
            for attribute in ("speech_worker", "chat_speech_worker")
        )
        actions_paused = bool(self.broker.stopped)
        runtime_facts = build_runtime_capability_facts(
            model=str(getattr(self.ollama, "active_model", "unknown")),
            actions_paused=actions_paused,
            browser_status=self._runtime_worker_status("browser_worker"),
            document_status=self._runtime_worker_status("document_worker"),
            reminders_status=reminder_status,
            notifications_enabled=bool(getattr(self, "reminder_notifications_enabled", False)),
        )
        capability_facts = build_runtime_capability_context(
            load_config(),
            wake_enabled=wake_enabled,
            wake_listener_alive=bool(wake_status.get("worker_alive")),
            wake_listener_listening=bool(wake_status.get("listening")),
            wake_word_stopping=wake_word_stopping,
            push_to_talk_starting=push_to_talk_starting,
            emergency_stopped=actions_paused,
            desktop_ui=True,
            supplied_ui=True,
        )
        live_setting = "enabled" if bool(getattr(self, "_live_mode_enabled", False)) else "disabled"
        live_state = "active" if bool(getattr(self, "_live_mode_active", False)) else "inactive"
        runtime_facts += f"\nLive conversation setting: {live_setting}; current session: {live_state}."
        surface = str(output_surface or "chat").strip().casefold()
        if surface not in {"chat", "voice"}:
            surface = "chat"
        return runtime_facts + "\n" + capability_facts + f"\nVICE_OUTPUT_SURFACE: {surface.upper()}"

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
        if not chat_obj["messages"] and str(chat_obj.get("title") or "New chat") == "New chat":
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
        if self._start_browser_workflow(text, "voice", chat_obj):
            return
        self._active_stream_label = self._add_bubble(self.voice_stream_lay, "assistant", "", "VICE")
        self._active_generation_cancel = threading.Event()
        cancel_event = self._active_generation_cancel
        self._set_generation_controls(True)
        self.voice_status_lbl.setText("Deep reasoning active…" if self.think_mode else "Responding…")
        runtime_facts = self._runtime_capability_facts("voice")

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
            _work, self, generation=request_generation, cancel_event=cancel_event,
            preserve_request_outcome=True,
        )
        worker.streamed.connect(self._on_stream_chunk)
        worker.mode_changed.connect(self._sync_mode_ui)
        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=lambda reply, note, outcome=None: (
                self._finish_voice_request(text, reply, note, chat_obj, outcome=outcome)
                if request_generation == self._request_generation
                else self._record_request_action_result(
                    chat_obj, "voice", "This request was cancelled by Emergency Stop. No action was taken."
                )
            ),
            on_failed=lambda error, outcome=None: self._handle_request_worker_failure(
                chat_obj, "voice", request_generation, error, outcome=outcome
            ),
        )
        worker.start()

    def _activate_desktop_mode(self, mode_id: str):
        if self.broker.stopped:
            return
        snapshot = {
            "response_mode": str(self.response_mode),
            "think_mode": bool(self.think_mode),
            "study_seconds": int(self.study_seconds),
            "study_running": bool(self.study_running),
        }
        try:
            transition = self.mode_workflows.begin_transition(mode_id, snapshot)
        except ValueError:
            self.voice_status_lbl.setText("Unknown VICE mode.")
            return
        if not transition.changed:
            return

        previous_mode = transition.previous_mode
        if previous_mode == "study":
            self._pause_study_timer()
        if previous_mode == "relax":
            self._restore_relax_power_profile()
        if previous_mode == "work":
            restored_layout = self._restore_work_mode_layout()
            if restored_layout:
                self.statusBar().showMessage(restored_layout, 7000)

        if mode_id == "standard":
            restored = transition.restore_snapshot or {}
            self._restore_mode_preferences(restored)
            self.broker.activate_mode("standard")
            self._sync_mode_ui("standard")
            self.voice_status_lbl.setText("Standard mode · shared VICE assistant ready.")
            return

        resolved_mode, summary = self.broker.activate_mode(mode_id)
        if resolved_mode != mode_id:
            self.mode_workflows.rollback(transition)
            self.voice_status_lbl.setText(summary)
            return
        self._sync_mode_ui(resolved_mode)

        if mode_id == "study":
            if self.study_seconds <= 0:
                self.study_seconds = 25 * 60
            self._start_study_timer()
            summary = "Study Mode ready · focus timer started or resumed; notification settings unchanged."
        elif mode_id == "coding":
            self._set_coding_reasoning(True)
            ok, message = self.broker.launch_app("Visual Studio Code", approved=True)
            summary = (
                "Coding Mode · VS Code launch verified. Choose a project folder when ready."
                if ok else f"Coding Mode · {message}"
            )
        elif mode_id == "work":
            try:
                from vice.window_layouts import capture_work_mode_layout
                self._work_layout_snapshot = capture_work_mode_layout()
            except Exception:
                self._work_layout_snapshot = None
            chat_opened = self._open_work_chatgpt(schedule_layout=False)
            vscode_ok, vscode_message = self.broker.launch_app("Visual Studio Code", approved=True)
            if chat_opened and vscode_ok:
                self._schedule_work_mode_layout()
                summary = "Work Mode · ChatGPT and VS Code launch handoffs accepted. VICE is arranging both windows side by side; it will report if the layout cannot be verified."
            elif not vscode_ok:
                summary = f"Work Mode partially prepared · {vscode_message}"
            else:
                summary = "Work Mode partially prepared · the default browser did not accept the ChatGPT URL."
        elif mode_id == "relax":
            power_message = self._apply_relax_power_profile()
            videos_ok, videos_message = self.broker.launch_app("Videos", approved=True)
            summary = (
                f"Relax Mode · {power_message} Videos folder opened."
                if videos_ok else f"Relax Mode · {power_message} Videos folder unavailable: {videos_message}"
            )
        else:
            summary = "Gaming Mode · select a game to begin the verified launch workflow."
        self.voice_status_lbl.setText(summary)

    def _sync_mode_ui(self, mode_id: str):
        """Render the active mode; side effects belong to the workflow entry points."""
        for mid, btn in self.mode_buttons.items():
            is_active = mid == mode_id
            btn.setProperty("active", is_active)
            btn.setIcon(mode_icon_for_state(mid, is_active))
            btn.style().unpolish(btn)
            btn.style().polish(btn)

        is_standard = mode_id == "standard"
        self.mode_deck.setVisible(not is_standard)
        self.gaming_panel.setVisible(mode_id == "gaming")
        self.work_panel.setVisible(mode_id == "work")
        self.study_panel.setVisible(mode_id == "study")
        self.coding_panel.setVisible(mode_id == "coding")
        self.relax_panel.setVisible(mode_id == "relax")

        if not is_standard:
            self.orb.set_compact(True)
            self.voice_top_spacer.setVisible(False)
            self.voice_bottom_spacer.setVisible(False)
        elif not self.voice_scroll.isVisible():
            self.orb.set_compact(False)
            self.voice_top_spacer.setVisible(True)
            self.voice_bottom_spacer.setVisible(True)

        descriptions = {
            "gaming": ("Gaming Mode", "Choose a verified installed game; VICE closes only after its window is verified."),
            "work": ("Work Mode", "Open ChatGPT and VS Code; VICE arranges them side by side when both windows are visible and restores prior positions on exit."),
            "study": ("Study Mode", "Focus timer active. Windows notifications are not muted by this mode."),
            "coding": ("Coding Mode", "Local reasoning enabled; choose a project folder to open in VS Code. No tools are installed."),
            "relax": ("Relax Mode", "Reversible Power saver profile and Videos folder; media playback state may be unverified."),
        }
        if mode_id in descriptions:
            self.mode_deck_title.setText(descriptions[mode_id][0])
            self.mode_deck_sub.setText(descriptions[mode_id][1])
        if mode_id == "gaming":
            self._populate_games_list()
        self._refresh_study_timer_display()

    def _game_icon(self, game):
        from .game_library import game_icon_source
        source = game_icon_source(game)
        cache_key = source or "vice-game-fallback"
        if cache_key in self._game_icon_cache:
            return self._game_icon_cache[cache_key]
        icon = QIcon()
        if source:
            if source.casefold().endswith((".exe", ".lnk")):
                icon = self._game_icon_provider.icon(QFileInfo(source))
            else:
                icon = QIcon(source)
        if icon.isNull():
            icon = self.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        self._game_icon_cache[cache_key] = icon
        return icon

    def _populate_games_list(self):
        query = self.games_search.text() if hasattr(self, "games_search") else ""
        self.games_list.clear()
        games = self.broker.discover_games()
        self._games_inventory = list(games)
        for game in games:
            name = str(game.get("name") or game.get("id") or "Game")
            source = str(game.get("source") or "Installed")
            item = QListWidgetItem(self._game_icon(game), name)
            item.setData(Qt.ItemDataRole.UserRole, game.get("id"))
            item.setData(Qt.ItemDataRole.UserRole + 1, source)
            item.setToolTip(f"{name}\nSource: {source}\nClick to prepare Gaming Mode and launch.")
            item.setSizeHint(QSize(124, 104))
            self.games_list.addItem(item)
        self.games_search.setText(query)
        self._filter_games(query)
        self._update_game_action_buttons()

    def _filter_games(self, query):
        needle = str(query or "").strip()
        from vice.app_catalog import resolve_application
        inventory = getattr(self, "_games_inventory", [])
        if not needle:
            ranked = list(inventory)
        else:
            resolution = resolve_application(needle, inventory)
            ranked = (
                [resolution.application]
                if resolution.status == "matched" and resolution.application
                else list(resolution.matches) if resolution.status == "ambiguous"
                else []
            )
        matched_ids = {
            str(game.get("id") or game.get("name") or "").casefold()
            for game in ranked
        }
        visible = 0
        for index in range(self.games_list.count()):
            item = self.games_list.item(index)
            item_id = str(item.data(Qt.ItemDataRole.UserRole) or "").casefold()
            matched = not needle or item_id in matched_ids
            item.setHidden(not matched)
            visible += int(matched)
        if visible:
            self.games_empty_lbl.hide()
        else:
            self.games_empty_lbl.setText(
                "No games match your search." if self.games_list.count()
                else "No installed games found yet. Add a game to build your library."
            )
            self.games_empty_lbl.show()

    def _update_game_action_buttons(self):
        item = self.games_list.currentItem()
        source = str(item.data(Qt.ItemDataRole.UserRole + 1) or "") if item else ""
        enabled = not self._gaming_transition_pending
        self.remove_game_btn.setEnabled(enabled and bool(item) and source.casefold() == "custom")
        self.open_game_btn.setEnabled(enabled and bool(item))
        self.add_game_btn.setEnabled(enabled)
        self.games_search.setEnabled(enabled)
        self.games_list.setEnabled(enabled)

    def _set_gaming_controls_enabled(self, enabled):
        self.games_list.setEnabled(bool(enabled))
        self.games_search.setEnabled(bool(enabled))
        self.add_game_btn.setEnabled(bool(enabled))
        self.open_game_btn.setEnabled(bool(enabled and self.games_list.currentItem()))
        self.remove_game_btn.setEnabled(
            bool(enabled and self.games_list.currentItem())
            and str(self.games_list.currentItem().data(Qt.ItemDataRole.UserRole + 1) or "").casefold() == "custom"
        )

    def _add_custom_game_dialog(self):
        name, ok1 = QInputDialog.getText(self, "Add Game", "Game title:")
        if not ok1 or not name.strip():
            return
        cmd, ok2 = QInputDialog.getText(
            self, "Add Game", "Executable path or launch URI (e.g. C:\\Games\\game.exe or steam://rungameid/...):"
        )
        if not ok2 or not cmd.strip():
            return
        if not self.broker.add_custom_game(name.strip(), cmd.strip()):
            QMessageBox.information(
                self, "Game not added",
                "That game is already in the library, or its name/launch target is invalid.",
            )
            return
        self._populate_games_list()

    def _show_game_context_menu(self, position):
        item = self.games_list.itemAt(position)
        if item is None:
            return
        self.games_list.setCurrentItem(item)
        menu = QMenu(self)
        game_id = item.data(Qt.ItemDataRole.UserRole)
        launch_action = menu.addAction("Launch Game")
        launch_action.triggered.connect(
            lambda _checked=False: self._launch_game_by_id(game_id)
        )
        add_action = menu.addAction("Add spoken alias…")
        add_action.triggered.connect(lambda _checked=False: self._add_spoken_alias(game_id, game=True))
        aliases = self.broker.get_application_aliases(game_id, game=True)
        if aliases:
            remove_menu = menu.addMenu("Remove spoken alias")
            for alias in aliases:
                action = remove_menu.addAction(str(alias))
                action.triggered.connect(
                    lambda _checked=False, value=str(alias): self._remove_spoken_alias(game_id, value, game=True)
                )
        if str(item.data(Qt.ItemDataRole.UserRole + 1) or "").casefold() == "custom":
            remove_action = menu.addAction("Remove from VICE Library")
            remove_action.triggered.connect(self._remove_selected_game)
        menu.exec(self.games_list.mapToGlobal(position))

    def _remove_selected_game(self):
        item = self.games_list.currentItem()
        if item is None:
            return
        game_id = str(item.data(Qt.ItemDataRole.UserRole) or "")
        name = item.text()
        if str(item.data(Qt.ItemDataRole.UserRole + 1) or "").casefold() != "custom":
            return
        answer = QMessageBox.question(
            self, "Remove added game",
            f"Remove '{name}' from VICE's library? The game files will not be deleted.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        if self.broker.remove_custom_game(game_id):
            self._populate_games_list()
            self.statusBar().showMessage(f"{name} removed from VICE's library. No files were deleted.", 6000)

    def _gaming_mode_blocker(self):
        if self.broker.stopped:
            return "VICE Emergency Stop is active. Resume VICE actions before entering Gaming Mode."
        if any(worker.isRunning() for worker in tuple(self._inference_workers)):
            return "A chat, voice or desktop action is still running. Finish it before starting Gaming Mode."
        running_jobs = [
            name for name, worker in self._background_workers.items()
            if worker is not None and worker.isRunning()
        ]
        if running_jobs:
            return "VICE is still completing background work: " + ", ".join(running_jobs) + ". Wait and retry."
        if getattr(self.browser_worker, "busy", False):
            return "A browser operation is active. Let it finish or cancel it before starting Gaming Mode."
        if getattr(self.document_worker, "busy", False):
            return "A document operation is active. Let it finish before starting Gaming Mode."
        if getattr(self.broker, "_task_step_kinds", {}):
            return "A task plan still has pending steps. Finish or reject it before starting Gaming Mode."
        try:
            if self.broker._policy.pending_actions():
                return "VICE has pending approvals. Resolve them before starting Gaming Mode."
        except Exception:
            return "VICE could not verify pending approvals. Gaming Mode was not started."
        for attr, label in (("chat_input", "chat"), ("voice_input", "voice")):
            widget = getattr(self, attr, None)
            if widget is not None and widget.text().strip():
                return f"You have an unsent {label} draft. Send or clear it before starting Gaming Mode."
        for attr in ("document_source_preview", "document_output"):
            widget = getattr(self, attr, None)
            if widget is not None and widget.toPlainText().strip():
                return "Export your document preview/results, then clear the Document Generator workspace before starting Gaming Mode."
        return ""

    def _rollback_gaming_transition_checkpoint(self):
        checkpoint = self._gaming_transition_checkpoint
        if not isinstance(checkpoint, dict):
            checkpoint = load_config().get("vice_gaming_transition")
        if not isinstance(checkpoint, dict):
            return False
        updates = {"vice_gaming_transition": None}
        if load_config().get("workflow_scheduler_paused") is True:
            updates["workflow_scheduler_paused"] = bool(
                checkpoint.get("previous_workflow_scheduler_paused", False)
            )
        save_config_updates(updates)
        self._gaming_transition_checkpoint = None
        return True

    def _prepare_and_launch_game(self, game_id, game_name):
        unloaded = []
        try:
            unloaded = self.ollama.unload_all_models()
            if self.broker.stopped:
                raise InterruptedError("VICE Emergency Stop was activated during Gaming Mode preparation.")
            ok, message = self.broker.launch_game(game_id, approved=True)
            if not ok:
                raise RuntimeError(str(message))
            return {
                "ok": True,
                "message": str(message),
                "game_name": str(game_name or game_id),
                "unloaded_models": list(unloaded or []),
            }
        except Exception as exc:
            try:
                restored = self.ollama.warmup_active_model()
                recovery = "Configured VICE model was reloaded." if restored else "VICE could not confirm that its configured model reloaded."
            except Exception as recovery_exc:
                recovery = f"Model recovery failed: {type(recovery_exc).__name__}: {recovery_exc}"
            return {
                "ok": False,
                "message": safe_user_error(exc),
                "recovery": recovery,
                "unloaded_models": list(unloaded or []),
            }

    def _launch_selected_game(self):
        """Launch the currently selected game through the shared Gaming Mode flow."""
        item = self.games_list.currentItem()
        if item is None:
            QMessageBox.information(
                self, "Select a game", "Choose a game tile before launching."
            )
            return
        game_id = str(item.data(Qt.ItemDataRole.UserRole) or "").strip()
        if not game_id:
            QMessageBox.information(
                self, "Game unavailable",
                "The selected game has no verified library identity. Refresh the game library and try again.",
            )
            return
        self._launch_game_by_id(game_id)

    def _launch_game_by_id(self, game_id: str):
        if self._gaming_transition_pending:
            return
        game = next(
            (item for item in self.broker.discover_games() if str(item.get("id")) == str(game_id)),
            None,
        )
        if not game:
            QMessageBox.information(self, "Gaming Mode", "Saved game was not found.")
            return
        blocker = self._gaming_mode_blocker()
        if blocker:
            QMessageBox.information(self, "Gaming Mode is not ready", blocker)
            return
        answer = QMessageBox.question(
            self,
            "Start Gaming Mode",
            f"Launch {game.get('name', 'this game')}? VICE will unload all resident Ollama models, pause background workflow scheduling, and close after the game starts. Your chat history and saved data will remain intact.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        config = load_config()
        checkpoint = {
            "previous_workflow_scheduler_paused": bool(config.get("workflow_scheduler_paused", False)),
            "model": str(self.ollama.active_model),
            "game_id": str(game_id),
            "started_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        try:
            save_config_updates({
                "workflow_scheduler_paused": True,
                "vice_gaming_transition": checkpoint,
            })
        except Exception as exc:
            QMessageBox.warning(
                self, "Gaming Mode could not prepare",
                f"VICE could not checkpoint and pause background workflow scheduling: {safe_user_error(exc)}",
            )
            return
        self._gaming_transition_checkpoint = checkpoint
        self._gaming_transition_pending = True
        self._set_gaming_controls_enabled(False)
        self.voice_status_lbl.setText("Gaming Mode · unloading all resident Ollama models…")
        if not self._start_background_job(
            "gaming_launch", lambda selected_id=str(game_id), selected_name=str(game.get("name") or game_id): self._prepare_and_launch_game(selected_id, selected_name)
        ):
            self._rollback_gaming_transition_checkpoint()
            self._gaming_transition_pending = False
            self._set_gaming_controls_enabled(True)
            self.voice_status_lbl.setText("Gaming Mode could not start because another background job is active.")

    def _close_after_gaming_launch(self):
        if not self._gaming_transition_pending:
            return
        self._gaming_shutdown_requested = True
        if self.close():
            return
        self._gaming_shutdown_requested = False
        self._rollback_gaming_transition_checkpoint()
        self._gaming_transition_pending = False
        self._set_gaming_controls_enabled(True)
        self.statusBar().showMessage(
            "The game was launched, but VICE could not safely close. The scheduler preference was restored; model recovery is starting.",
            15000,
        )
        self._start_background_job("gaming_recovery", self.ollama.warmup_active_model)

    def _restore_mode_preferences(self, snapshot):
        if not isinstance(snapshot, dict):
            return
        mode = str(snapshot.get("response_mode") or "quick").casefold()
        if mode not in {"quick", "auto", "think"}:
            mode = "quick"
        self.response_mode = mode
        self.think_mode = mode == "think"
        self.think_btn.setChecked(self.think_mode)
        try:
            self._pause_study_timer()
        except Exception:
            pass

    def _set_coding_reasoning(self, enabled):
        desired = bool(enabled)
        if self.think_btn.isChecked() != desired:
            self.think_btn.setChecked(desired)
            self._toggle_think()

    def _open_work_chatgpt(self, *, schedule_layout=True):
        opened = bool(QDesktopServices.openUrl(QUrl("https://chatgpt.com")))
        if opened and schedule_layout and self.mode_workflows.active_mode == "work":
            self._schedule_work_mode_layout()
        return opened

    def _open_work_vscode(self):
        ok, message = self.broker.launch_app("Visual Studio Code", approved=True)
        self.voice_status_lbl.setText(message)
        if ok and self.mode_workflows.active_mode == "work":
            self._schedule_work_mode_layout()
        return bool(ok)

    def _schedule_work_mode_layout(self):
        self._work_layout_generation += 1
        generation = self._work_layout_generation
        QTimer.singleShot(500, self, lambda: self._attempt_work_mode_layout(generation, 0))

    def _attempt_work_mode_layout(self, generation, attempt):
        if generation != self._work_layout_generation or self.mode_workflows.active_mode != "work":
            return
        try:
            from vice.window_layouts import arrange_work_mode_windows
            message = arrange_work_mode_windows()
        except Exception as exc:
            if attempt < 8:
                QTimer.singleShot(500, self, lambda: self._attempt_work_mode_layout(generation, attempt + 1))
                return
            self.voice_status_lbl.setText(
                "Work Mode · VICE could not verify that both ChatGPT and VS Code windows are visible and arranged. "
                "Arrange the windows manually. " + safe_user_error(exc)
            )
            return
        self.voice_status_lbl.setText(message)

    def _restore_work_mode_layout(self):
        self._work_layout_generation += 1
        snapshot = self._work_layout_snapshot
        self._work_layout_snapshot = None
        if not isinstance(snapshot, dict):
            return ""
        try:
            from vice.window_layouts import restore_work_mode_layout
            return restore_work_mode_layout(snapshot)
        except Exception as exc:
            return "Work Mode could not restore the previous window positions: " + safe_user_error(exc)

    def _open_coding_project(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Select a project folder", str(Path.home())
        )
        if not folder:
            return
        executable = shutil.which("Code.exe") or shutil.which("code.exe")
        if not executable or executable.casefold().endswith((".cmd", ".bat")):
            self.coding_status_lbl.setText(
                "Project selected, but the VS Code command-line executable is not available on PATH. Open this folder with File > Open Folder in VS Code."
            )
            return
        try:
            subprocess.Popen([executable, folder], cwd=folder, shell=False)
            self.coding_status_lbl.setText(f"VS Code project launch requested for: {Path(folder).name}.")
        except OSError as exc:
            self.coding_status_lbl.setText(
                f"Could not open the selected project in VS Code: {safe_user_error(exc)}"
            )

    def _open_videos_folder(self):
        ok, message = self.broker.launch_app("Videos", approved=True)
        self.voice_status_lbl.setText(message)
        return bool(ok)

    def _apply_relax_power_profile(self):
        try:
            previous = get_active_power_scheme()
            save_config_updates({
                "vice_mode_power_checkpoint": {"previous_scheme": previous}
            })
            self._mode_power_checkpoint = previous
            activate_power_saver()
            return "Windows Power saver profile verified."
        except Exception as exc:
            return f"Power saver unavailable ({safe_user_error(exc)}); existing plan retained."

    def _restore_relax_power_profile(self):
        checkpoint = load_config().get("vice_mode_power_checkpoint")
        if not isinstance(checkpoint, dict):
            return False
        previous = str(checkpoint.get("previous_scheme") or "")
        try:
            restored = restore_power_scheme(previous)
            if restored:
                save_config_updates({"vice_mode_power_checkpoint": None})
                self._mode_power_checkpoint = None
                return True
        except Exception as exc:
            self.statusBar().showMessage(
                f"VICE could not restore the previous Windows power plan: {safe_user_error(exc)}",
                12000,
            )
        return False

    def _restore_mode_environment_on_exit(self):
        if getattr(self, "_gaming_shutdown_requested", False):
            return
        if self.mode_workflows.active_mode == "work":
            self._restore_work_mode_layout()
        if self.mode_workflows.active_mode == "study":
            self._pause_study_timer()
        if self.mode_workflows.active_mode == "relax":
            self._restore_relax_power_profile()
        snapshot = self.mode_workflows.reset_to_standard()
        self._restore_mode_preferences(snapshot or {})
        try:
            self.broker.activate_mode("standard")
        except Exception:
            pass

    def _run_media_control(self, action):
        ok, message = self.broker.media_or_volume(action)
        self.voice_status_lbl.setText(message)
        if not ok:
            self.statusBar().showMessage(message, 7000)

    def _restore_study_timer_state(self):
        state = load_config().get("vice_study_timer", {})
        if not isinstance(state, dict):
            state = {}
        try:
            remaining = max(0, min(24 * 60 * 60, int(state.get("remaining_seconds", 25 * 60))))
        except (TypeError, ValueError):
            remaining = 25 * 60
        deadline = state.get("deadline_utc")
        if state.get("running") and deadline:
            try:
                parsed = datetime.datetime.fromisoformat(str(deadline))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=datetime.timezone.utc)
                remaining = max(0, min(24 * 60 * 60, int((parsed - datetime.datetime.now(datetime.timezone.utc)).total_seconds())))
            except (TypeError, ValueError):
                pass
        self.study_seconds = remaining
        # A restarted application never silently resumes a focus timer. The
        # remaining time is recovered and left paused for the user.
        self.study_running = False
        self.study_deadline = None
        self._persist_study_timer_state()

    def _persist_study_timer_state(self):
        deadline = self.study_deadline.isoformat() if self.study_running and self.study_deadline else None
        try:
            save_config_updates({
                "vice_study_timer": {
                    "remaining_seconds": int(max(0, self.study_seconds)),
                    "running": bool(self.study_running),
                    "deadline_utc": deadline,
                }
            })
            return True
        except Exception as exc:
            # A config write failure must not prevent the timer or VICE shutdown.
            try:
                self.statusBar().showMessage(
                    f"Study timer is active for this session but could not be persisted: {safe_user_error(exc)}",
                    8000,
                )
            except Exception:
                pass
            return False

    def _refresh_study_timer_display(self):
        if self.study_running and self.study_deadline:
            self.study_seconds = max(
                0, min(24 * 60 * 60, int(
                    (self.study_deadline - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
                ))
            )
        minutes, seconds = divmod(max(0, int(self.study_seconds)), 60)
        self.study_timer_lbl.setText(f"{minutes:02d}:{seconds:02d}")
        self.study_toggle_btn.setText("Pause Timer" if self.study_running else "Resume Timer" if self.study_seconds else "Start Timer")

    def _start_study_timer(self):
        if self.study_seconds <= 0:
            self.study_seconds = 25 * 60
        self.study_deadline = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=self.study_seconds)
        self.study_running = True
        self.study_qtimer.start(1000)
        self._persist_study_timer_state()
        self._refresh_study_timer_display()

    def _pause_study_timer(self):
        if self.study_running and self.study_deadline:
            self.study_seconds = max(
                0, min(24 * 60 * 60, int(
                    (self.study_deadline - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
                ))
            )
        self.study_running = False
        self.study_deadline = None
        self.study_qtimer.stop()
        self._persist_study_timer_state()
        self._refresh_study_timer_display()

    def _toggle_study_timer(self):
        if self.study_running:
            self._pause_study_timer()
        else:
            self._start_study_timer()

    def _reset_study_timer(self):
        self.study_qtimer.stop()
        self.study_seconds = 25 * 60
        self.study_running = False
        self.study_deadline = None
        self._persist_study_timer_state()
        self._refresh_study_timer_display()

    def _tick_study_timer(self):
        self._refresh_study_timer_display()
        if self.study_seconds <= 0 and self.study_running:
            self.study_running = False
            self.study_deadline = None
            self.study_qtimer.stop()
            self._persist_study_timer_state()
            self._refresh_study_timer_display()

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
                # Keep voice mode routing aligned with the configured local model
                # aliases. Never display hard-coded model names that may not be installed.
                config = load_config()
                if mode == "think":
                    target = str(config.get("reasoning_model", config.get("model", self.ollama.active_model)))
                elif mode == "quick":
                    target = str(config.get("fast_model", config.get("model", self.ollama.active_model)))
                else:
                    target = str(config.get("model", self.ollama.active_model))
                index = self.model_combo.findText(target)
                if index >= 0:
                    self.model_combo.setCurrentIndex(index)
        elif note == "VOICE_SETTINGS_CHANGED":
            try:
                self.tts.reload_from_config()
            except Exception as exc:
                from vice.action_feedback import safe_user_error
                self.statusBar().showMessage(
                    safe_user_error(exc, fallback="Voice preference saved, but the speech engine couldn't reload."),
                    8000,
                )

    def _on_voice_done(self, prompt: str, reply: str, action_note: str, chat_obj=None, *, suppress_tts=False):
        from vice.action_feedback import build_action_progress
        spoken_reply = reply
        reply = build_action_progress(action_note, user_request=prompt) or reply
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
                from vice.action_feedback import safe_user_error
                self.statusBar().showMessage(
                    safe_user_error(exc, fallback="Couldn't save the voice response to its original chat."),
                    10000,
                )
        elif chat_obj is not None:
            self.statusBar().showMessage(
                "The original chat no longer exists; the voice response was not saved.",
                8000,
            )
        if action_note == "Reminder saved":
            self._refresh_reminder_lists()
        # Action-routing notes are internal control metadata, not chat/voice copy.
        QTimer.singleShot(40, self, lambda: self.voice_scroll.verticalScrollBar().setValue(self.voice_scroll.verticalScrollBar().maximum()))
        self.voice_status_lbl.setText("Ready · Click orb or speak a command")
        live_requires_pause = str(action_note).startswith(("APP_LAUNCH:", "TASK_PLAN:"))
        if self._live_mode_active and live_requires_pause:
            # Approval dialogs must never compete with an automatically reopened microphone.
            self._end_live_session("Live Mode paused for an approval step.", restore_wake=True)
        if not suppress_tts and self.personalization_cfg.get("auto_speak", True):
            self.tts.speak_response(
                spoken_reply,
                float(self.personalization_cfg.get("rate", 1.0)),
                action_note=action_note,
                user_request=prompt,
            )
        if chat_available and str(action_note).startswith("APP_LAUNCH:"):
            from vice.action_feedback import _app_launch_details
            app_name, candidate_identity = _app_launch_details(action_note)
            self._confirm_app_launch(
                app_name, chat_obj, "voice",
                candidate_identity=candidate_identity,
            )
        elif chat_available and str(action_note).startswith("TASK_PLAN:"):
            self._show_task_plan_approvals(str(action_note).split(":", 1)[1], chat_obj, "voice")
        if self._live_mode_active and not live_requires_pause:
            if not self.tts.is_speaking:
                QTimer.singleShot(180, self, self._continue_live_session_after_response)
        elif self._wake_word_resume_requested:
            QTimer.singleShot(100, self, self._resume_wake_word_if_idle)

    def _on_voice_error(self, err: str):
        from vice.action_feedback import safe_user_error
        user_error = safe_user_error(err)
        self._notify_event("Voice request failed", user_error, "error", "voice")
        self._set_generation_controls(False)
        self._active_generation_cancel = None
        if self._active_stream_label is not None:
            self._active_stream_label.setText(user_error)
            self._active_stream_label = None
        else:
            self._add_bubble(self.voice_stream_lay, "assistant", user_error, "System")
        self.orb.set_orb_state("idle")
        self.voice_status_lbl.setText("Ready")
        if self._live_mode_active:
            QTimer.singleShot(180, self, self._continue_live_session_after_response)
        elif self._wake_word_resume_requested:
            QTimer.singleShot(100, self, self._resume_wake_word_if_idle)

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
        """Rebuild recent history while preserving the active chat and search query."""
        active_id = self.active_chat_id
        query = self.recent_search.text() if hasattr(self, "recent_search") else ""
        self.recent_list.clear()
        for c in self.chats:
            item = QListWidgetItem(str(c.get("title") or "Untitled chat"))
            item.setData(Qt.ItemDataRole.UserRole, c["id"])
            item.setSizeHint(QSize(0, 42))
            self.recent_list.addItem(item)
        if hasattr(self, "recent_search"):
            self.recent_search.setText(query)
            self._filter_recent_chats(query)
        else:
            self._update_recent_chats_empty_state()

    def _filter_recent_chats(self, query: str):
        """Filter by displayed conversation title without changing stored data."""
        needle = str(query or "").strip().casefold()
        active_item = None
        visible_count = 0
        for index in range(self.recent_list.count()):
            item = self.recent_list.item(index)
            title = item.text().casefold()
            matches = not needle or needle in title
            item.setHidden(not matches)
            if matches:
                visible_count += 1
                if item.data(Qt.ItemDataRole.UserRole) == self.active_chat_id:
                    active_item = item
        # Keep the active conversation ID even when its row is filtered out.
        if active_item is not None:
            self.recent_list.setCurrentItem(active_item)
        elif not needle:
            self.recent_list.clearSelection()
        self._update_recent_chats_empty_state(visible_count)

    def _update_recent_chats_empty_state(self, visible_count=None):
        if not hasattr(self, "recent_empty_lbl"):
            return
        if visible_count is None:
            visible_count = sum(
                1 for index in range(self.recent_list.count())
                if not self.recent_list.item(index).isHidden()
            )
        if self.recent_list.count() == 0:
            self.recent_empty_lbl.setText("No recent chats")
            self.recent_empty_lbl.show()
            self.recent_list.hide()
        elif visible_count == 0:
            self.recent_empty_lbl.setText("No chats match your search")
            self.recent_empty_lbl.show()
            self.recent_list.hide()
        else:
            self.recent_empty_lbl.hide()
            self.recent_list.show()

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
        if hasattr(self, "recent_search"):
            self.recent_search.clear()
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
        worker = SpeechCaptureWorker(parent=self, romanize_hindi=False)
        self.chat_speech_worker = worker
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.chat_mic_btn.setIcon(make_mic_icon(icon_col, False))
        self.chat_mic_btn.setToolTip("Starting dictation… click to stop")
        worker.transcribed.connect(self._on_chat_dictation)
        worker.listening_started.connect(self._on_chat_dictation_started)
        worker.reconnecting.connect(self._on_chat_dictation_reconnecting)
        worker.error.connect(self._on_chat_dictation_error)
        worker.finished_listening.connect(self._on_chat_dictation_done)
        worker.start()

    def _on_chat_dictation_started(self, worker):
        if worker is not self.chat_speech_worker or getattr(worker, "cancelled", False):
            return
        self.chat_mic_btn.setIcon(make_mic_icon(self.theme_cfg["accent"], True))
        self.chat_mic_btn.setToolTip("Listening… click to stop")
        self.chat_mic_btn.setEnabled(True)

    def _on_chat_dictation_reconnecting(self, worker, message):
        if worker is not self.chat_speech_worker or getattr(worker, "cancelled", False):
            return
        icon_col = "#0F172A" if _is_light_hex(self.theme_cfg["bg"]) else "#94A3B8"
        self.chat_mic_btn.setIcon(make_mic_icon(icon_col, False))
        self.chat_mic_btn.setToolTip("Reconnecting microphone… click to stop")
        self.statusBar().showMessage(f"Chat dictation: {message}", 8000)

    def _on_chat_dictation(self, text):
        value = str(text or "").strip()
        if value:
            current = self.chat_input.text().strip()
            self.chat_input.setText((current + " " + value).strip())
            self.chat_input.setFocus()

    @Slot(str)
    def _on_chat_dictation_error(self, message):
        self._notify_event("Chat dictation failed", str(message), "error", "voice")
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
                    f"Could not clear pending approvals: {safe_user_error(exc)}", 8000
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

    def _send_freellmapi_chat_message(self, text, chat):
        """Preview one message, disclose multi-provider routing and require per-turn consent."""
        from vice.freellmapi_gateway import FreeLLMAPIService
        try:
            service = FreeLLMAPIService()
            preview = service.preview([{"role": "user", "content": text}], max_output_tokens=512)
        except Exception as exc:
            QMessageBox.warning(self, "Automatic Cloud AI unavailable", safe_user_error(exc))
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Review Automatic Cloud AI request")
        dialog.setMinimumSize(600, 470)
        layout = QVBoxLayout(dialog)
        warning = QLabel(
            "This message leaves this PC and goes to your local FreeLLMAPI gateway. "
            "The gateway may send the same message to multiple upstream providers in its 'vice-free' "
            "fallback chain if a model is unavailable or rate-limited. Only the current message is included; "
            "chat history, memories, files, screenshots, audio, browser data and local tools are excluded. "
            "Only configure this chain with recurring no-cost models that do not require payment details or credits. "
            "VICE cannot independently guarantee upstream billing terms."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)
        detail = QLabel(
            f"Gateway: 127.0.0.1:{preview['port']}  |  Route: {preview['model_id']}\n"
            f"Input: {preview['input_characters']} characters  |  Maximum output: "
            f"{preview['max_output_tokens']} tokens\n"
            "FreeLLMAPI handles upstream model selection, quota tracking and failover."
        )
        detail.setWordWrap(True)
        layout.addWidget(detail)
        payload_view = QTextEdit()
        payload_view.setReadOnly(True)
        payload_view.setPlainText(preview["messages"][0]["content"])
        layout.addWidget(payload_view, 1)
        consent = QCheckBox(
            "I authorize FreeLLMAPI to route this exact message to eligible providers in the vice-free chain for this response."
        )
        layout.addWidget(consent)
        actions = QHBoxLayout()
        actions.addStretch()
        cancel_button = QPushButton("Cancel")
        send_button = QPushButton("Send to Automatic Cloud AI")
        send_button.setEnabled(False)
        consent.toggled.connect(send_button.setEnabled)
        cancel_button.clicked.connect(dialog.reject)
        send_button.clicked.connect(dialog.accept)
        actions.addWidget(cancel_button)
        actions.addWidget(send_button)
        layout.addLayout(actions)
        if dialog.exec() != QDialog.DialogCode.Accepted or not consent.isChecked():
            return

        self.chat_input.clear()
        if not chat["messages"] and str(chat.get("title") or "New chat") == "New chat":
            chat["title"] = text[:34]
            rename_chat(chat["id"], chat["title"])
            self._render_recent_chats()
        append_chat_message(chat["id"], "user", text)
        chat["messages"].append({"role": "user", "content": text})
        request_generation = self._request_generation
        self._load_active_chat()
        self._active_stream_label = self._add_bubble(
            self.chat_stream_lay, "assistant", "", "VICE · Automatic Cloud AI"
        )
        self._active_cloud_mode = "freellmapi"
        self._active_generation_cancel = threading.Event()
        cancel_event = self._active_generation_cancel
        self._set_generation_controls(True)

        def _work(_on_chunk):
            result = service.send(preview, explicit_consent=True, cancel_event=cancel_event)
            self._freellmapi_last_route = result["routed_via"]
            self._freellmapi_last_fallback_trail = result.get("fallback_trail", "")
            return result["text"], ""

        def _completed(reply, note, outcome=None):
            if request_generation == self._request_generation:
                self._finish_chat_request(chat, reply, note, outcome=outcome)
                route = str(getattr(self, "_freellmapi_last_route", "") or "")
                trail = str(getattr(self, "_freellmapi_last_fallback_trail", "") or "")
                status = f"Automatic Cloud AI · served by {route}" if route else "Automatic Cloud AI response received."
                if trail:
                    status += f" · failover: {trail[:300]}"
                self.statusBar().showMessage(status, 12000)
            else:
                self._record_request_action_result(
                    chat, "chat", "This cloud request was cancelled. No local action was taken."
                )

        worker = InferenceWorker(
            _work, self, generation=request_generation, cancel_event=cancel_event,
            preserve_request_outcome=True,
        )
        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=_completed,
            on_failed=lambda error, outcome=None: self._handle_request_worker_failure(
                chat, "chat", request_generation, error, outcome=outcome
            ),
        )
        worker.start()

    def _send_byok_chat_message(self, text, chat):
        """Show the exact minimal cloud payload and require per-turn approval."""
        from vice.byok_service import BYOKService
        try:
            service = BYOKService()
            if not CredentialVault().contains("openai"):
                QMessageBox.warning(
                    self, "OpenAI key not configured",
                    "Add an OpenAI API key in Settings before selecting OpenAI. No message was sent."
                )
                return
            preview = service.preview([{"role": "user", "content": text}], include_recent=False)
        except Exception as exc:
            QMessageBox.warning(self, "Cloud request unavailable", safe_user_error(exc))
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Review OpenAI cloud request")
        dialog.setMinimumSize(560, 420)
        layout = QVBoxLayout(dialog)
        warning = QLabel(
            "This request leaves this PC and is sent to OpenAI using your API key. "
            "Only the current message below is included. Chat history, saved memories, "
            "documents, screenshots, audio, browser data and local tools are excluded. "
            "OpenAI's API billing and data-handling terms apply."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)
        detail = QLabel(
            f"Provider: OpenAI  |  Model: {preview['model_id']}\n"
            f"Input: {preview['input_characters']} characters  |  Maximum output: "
            f"{preview['max_output_tokens']} tokens\n"
            f"Reserved cost ceiling: ${preview['estimated_max_cost_microusd'] / 1_000_000:.6f} USD"
        )
        detail.setWordWrap(True)
        layout.addWidget(detail)
        payload_view = QTextEdit()
        payload_view.setReadOnly(True)
        payload_view.setPlainText(preview["messages"][0]["content"])
        layout.addWidget(payload_view, 1)
        consent = QCheckBox(
            "I authorize sending this exact message to OpenAI for this response."
        )
        layout.addWidget(consent)
        actions = QHBoxLayout()
        actions.addStretch()
        cancel_button = QPushButton("Cancel")
        send_button = QPushButton("Send to OpenAI")
        send_button.setEnabled(False)
        consent.toggled.connect(send_button.setEnabled)
        cancel_button.clicked.connect(dialog.reject)
        send_button.clicked.connect(dialog.accept)
        actions.addWidget(cancel_button)
        actions.addWidget(send_button)
        layout.addLayout(actions)
        if dialog.exec() != QDialog.DialogCode.Accepted or not consent.isChecked():
            return

        self.chat_input.clear()
        if not chat["messages"] and str(chat.get("title") or "New chat") == "New chat":
            chat["title"] = text[:34]
            rename_chat(chat["id"], chat["title"])
            self._render_recent_chats()
        append_chat_message(chat["id"], "user", text)
        chat["messages"].append({"role": "user", "content": text})
        request_generation = self._request_generation
        self._load_active_chat()
        self._active_stream_label = self._add_bubble(self.chat_stream_lay, "assistant", "", "VICE · OpenAI")
        self._active_cloud_mode = "openai"
        self._active_generation_cancel = threading.Event()
        cancel_event = self._active_generation_cancel
        self._set_generation_controls(True)

        def _work(_on_chunk):
            result = service.send(preview, explicit_consent=True, cancel_event=cancel_event)
            return result["text"], ""

        worker = InferenceWorker(
            _work, self, generation=request_generation, cancel_event=cancel_event,
            preserve_request_outcome=True,
        )
        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=lambda reply, note, outcome=None: (
                self._finish_chat_request(chat, reply, note, outcome=outcome)
                if request_generation == self._request_generation
                else self._record_request_action_result(
                    chat, "chat", "This cloud request was cancelled. No local action was taken."
                )
            ),
            on_failed=lambda error, outcome=None: self._handle_request_worker_failure(
                chat, "chat", request_generation, error, outcome=outcome
            ),
        )
        worker.start()

    def _send_chat_message(self):
        text = self.chat_input.text().strip()
        if not text:
            return
        if self._handle_task_control_request(text, "chat"):
            self.chat_input.clear()
            return
        if self.broker.stopped:
            self.statusBar().showMessage(
                "Emergency Stop is on. Press Resume to continue. Your message has been kept.",
                8000,
            )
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
        # Browser actions remain local even when the selected chat response provider
        # is cloud-based; do not send website commands to an external model.
        from vice.browser_planner import (
            is_browser_workflow_request,
            is_explicit_browser_app_request,
        )
        browser_open = bool(
            isinstance(getattr(self, "_browser_status", None), dict)
            and self._browser_status.get("open")
        )
        if is_browser_workflow_request(text, browser_open=browser_open):
            self.chat_input.clear()
            if not c["messages"] and str(c.get("title") or "New chat") == "New chat":
                c["title"] = text[:34]
                rename_chat(c["id"], c["title"])
                self._render_recent_chats()
            append_chat_message(c["id"], "user", text)
            c["messages"].append({"role": "user", "content": text})
            self._load_active_chat()
            self._start_browser_workflow(text, "chat", c)
            return
        force_local_browser_app = is_explicit_browser_app_request(text)
        ai_config = load_config()
        selected_ai_mode = str(
            self.chat_provider_box.currentData() if getattr(self, "chat_provider_box", None) is not None else "local"
        )
        if ai_config.get("private_mode_enabled") is True:
            selected_ai_mode = "local"
            if getattr(self, "chat_provider_box", None) is not None:
                self.chat_provider_box.blockSignals(True)
                local_index = self.chat_provider_box.findData("local")
                if local_index >= 0:
                    self.chat_provider_box.setCurrentIndex(local_index)
                self.chat_provider_box.blockSignals(False)
        if selected_ai_mode == "freellmapi" and not force_local_browser_app:
            self._send_freellmapi_chat_message(text, c)
            return
        if selected_ai_mode == "openai" and not force_local_browser_app:
            self._send_byok_chat_message(text, c)
            return
        self.chat_input.clear()
        if not c["messages"] and str(c.get("title") or "New chat") == "New chat":
            c["title"] = text[:34]
            rename_chat(c["id"], c["title"])
            self._render_recent_chats()
        append_chat_message(c["id"], "user", text)
        c["messages"].append({"role": "user", "content": text})
        request_generation = self._request_generation
        self._load_active_chat()
        if self._start_browser_workflow(text, "chat", c):
            return
        self._active_stream_label = self._add_bubble(self.chat_stream_lay, "assistant", "", "VICE")
        self._active_generation_cancel = threading.Event()
        cancel_event = self._active_generation_cancel
        self._set_generation_controls(True)
        runtime_facts = self._runtime_capability_facts("chat")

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
            _work, self, generation=request_generation, cancel_event=cancel_event,
            preserve_request_outcome=True,
        )
        worker.streamed.connect(self._on_stream_chunk)
        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=lambda reply, note, outcome=None: (
                self._finish_chat_request(c, reply, note, outcome=outcome)
                if request_generation == self._request_generation
                else self._record_request_action_result(
                    c, "chat", "This request was cancelled by Emergency Stop. No action was taken."
                )
            ),
            on_failed=lambda error, outcome=None: self._handle_request_worker_failure(
                c, "chat", request_generation, error, outcome=outcome
            ),
        )
        worker.start()

    def _apply_request_outcome_status(self, outcome=None):
        if outcome is None:
            return
        self.last_request_outcome = outcome
        messages = {
            "clarification": "VICE needs one more detail before it can prepare an action.",
            "unsupported_capability": "VICE cannot perform that capability in this interface.",
            "policy_blocked": "VICE blocked the action under its safety policy.",
            "unavailable_service": "A required local service is currently unavailable.",
            "cancelled": "The request was cancelled; no further steps were run.",
            "error": "VICE could not complete the request.",
            "self_interface": "Updating VICE's interface…",
        }
        message = messages.get(str(getattr(outcome, "kind", "") or ""))
        action_status = getattr(outcome, "action_status", None)
        lifecycle_messages = {
            "COMPLETED_VERIFIED": "Action completed and its result was verified.",
            "ACCEPTED_UNVERIFIED": "The action may have run, but its result is not verified.",
            "FAILED": "The action did not complete successfully.",
            "CANCELLED": "The action was cancelled; no further steps were run.",
            "PENDING_APPROVAL": "Action prepared; awaiting approval.",
            "AMBIGUOUS": "VICE found multiple possible targets; choose the exact one.",
            "UNSUPPORTED": "This operation is not supported by VICE.",
        }
        if action_status is not None:
            message = lifecycle_messages.get(str(getattr(action_status, "value", action_status)), message)
        if message:
            self.statusBar().showMessage(message, 5000)

    def _decode_self_interface_action_note(self, action_note):
        note = str(action_note or "")
        if not note.startswith("SELF_UI:"):
            return None
        try:
            from vice.self_interface import validate_self_interface_command
            payload = json.loads(note.split(":", 1)[1])
            return validate_self_interface_command(payload)
        except Exception:
            return {"action_id": "_invalid", "parameters": {}}

    def _finish_chat_request(self, chat_obj: Dict, reply: str, action_note: str = "", *, outcome=None):
        self._set_generation_controls(False)
        self._active_generation_cancel = None
        self._active_cloud_mode = None
        self._active_stream_label = None
        self._apply_request_outcome_status(outcome)
        command = self._decode_self_interface_action_note(action_note)
        if command is None:
            self._on_chat_reply(chat_obj, reply, action_note)
            return
        if command["action_id"] == "_invalid":
            self._on_chat_reply(
                chat_obj,
                "VICE rejected an invalid internal interface command. No interface action was taken.",
                "Self-interface command rejected",
            )
            return
        deferred = {
            "new_chat", "select_previous_chat", "rename_current_chat",
            "delete_current_chat", "show_chat_search_results",
        }
        if command["action_id"] in deferred:
            self._on_chat_reply(chat_obj, reply, "Self-interface action")
            result = self._execute_self_interface_command(command)
            if result:
                self.statusBar().showMessage(result, 9000)
            return
        result = self._execute_self_interface_command(command)
        self._on_chat_reply(chat_obj, result, "Self-interface action")

    def _finish_voice_request(self, prompt: str, reply: str, action_note: str, chat_obj=None, *, outcome=None):
        self._set_generation_controls(False)
        self._active_generation_cancel = None
        self._apply_request_outcome_status(outcome)
        command = self._decode_self_interface_action_note(action_note)
        if command is None:
            self._on_voice_done(prompt, reply, action_note, chat_obj)
            return
        if command["action_id"] == "_invalid":
            self._on_voice_done(
                prompt,
                "VICE rejected an invalid internal interface command. No interface action was taken.",
                "Self-interface command rejected",
                chat_obj,
                suppress_tts=True,
            )
            return
        deferred = {
            "new_chat", "select_previous_chat", "rename_current_chat",
            "delete_current_chat", "show_chat_search_results",
        }
        if command["action_id"] in deferred:
            self._on_voice_done(prompt, reply, "Self-interface action", chat_obj)
            result = self._execute_self_interface_command(command)
            if result:
                self.statusBar().showMessage(result, 9000)
            return
        result = self._execute_self_interface_command(command)
        suppress_tts = command["action_id"] in {
            "stop_speaking", "stop_voice_capture", "start_voice_capture",
            "set_wake_word", "set_capture_mode", "stop_generation",
        }
        self._on_voice_done(
            prompt, result, "Self-interface action", chat_obj,
            suppress_tts=suppress_tts,
        )

    def _active_workspace_key(self):
        current = self.stack.currentIndex()
        return next(
            (key for key, index in self.page_indices.items() if index == current),
            "unknown",
        )

    def _self_interface_voice_state(self):
        wake_state = self.wake_btn.objectName() if hasattr(self, "wake_btn") else "WakeOff"
        wake_worker = getattr(self, "wake_worker", None)
        if wake_state == "WakeOn":
            return "Wake-word listening is active."
        if wake_worker is not None and wake_worker.isRunning():
            return "Wake-word listener is starting, stopping or recovering."
        speech_worker = getattr(self, "speech_worker", None)
        if speech_worker is not None and speech_worker.isRunning():
            return "Push-to-talk microphone capture is active or starting."
        chat_worker = getattr(self, "chat_speech_worker", None)
        if chat_worker is not None and chat_worker.isRunning():
            return "Chat dictation capture is active."
        return "Microphone capture is idle and wake-word listening is off."

    def _ensure_floating_orb_visible(self):
        if not self.floating_orb_enabled:
            self.floating_orb_toggle.setChecked(True)
        if self._floating_orb is None:
            self._floating_orb = FloatingViceOrb(
                self.floating_orb_size,
                self._restore_from_floating_orb,
                self._on_floating_orb_moved,
            )
        self._place_floating_orb(self._floating_orb)
        self._floating_orb.show()
        self._floating_orb.raise_()
        return self._floating_orb

    def _schedule_self_interface_chat_delete(self, conversation_id):
        target_id = str(conversation_id or "")
        def confirm_and_delete():
            if self._inference_workers:
                QTimer.singleShot(80, self, confirm_and_delete)
                return
            if not target_id or str(self.active_chat_id) != target_id:
                self.statusBar().showMessage(
                    "The active conversation changed; nothing was deleted. Please repeat the request in the intended chat.",
                    9000,
                )
                return
            chat = next((item for item in self.chats if str(item.get("id")) == target_id), None)
            title = str((chat or {}).get("title") or "this conversation")
            answer = QMessageBox.question(
                self,
                "Delete conversation",
                f"Delete “{title}”? This also removes its saved messages and conversation context.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer == QMessageBox.StandardButton.Yes:
                self._delete_active_chat()
                self.statusBar().showMessage("Conversation deleted. VICE is ready in the remaining or a new chat.", 9000)
            else:
                self.statusBar().showMessage("Deletion cancelled. The conversation was kept.", 7000)
        QTimer.singleShot(0, self, confirm_and_delete)

    def _execute_self_interface_command(self, payload):
        from vice.self_interface import validate_self_interface_command
        try:
            command = validate_self_interface_command(payload)
        except Exception:
            return "VICE rejected an invalid internal interface command. No interface action was taken."
        if QThread.currentThread() != self.thread():
            return "The VICE interface command was blocked because it did not reach the Qt GUI thread."
        action_id = command["action_id"]
        parameters = command["parameters"]

        if action_id == "navigate_workspace":
            workspace = parameters["workspace"]
            self._navigate(workspace)
            return (
                f"Opened the {workspace.replace('_', ' ').title()} workspace."
                if self._active_workspace_key() == workspace
                else f"I couldn't verify that the {workspace} workspace opened."
            )
        if action_id == "open_notifications":
            self._open_notifications_panel()
            dialog = getattr(self, "_notification_dialog", None)
            return "Opened VICE notification history." if dialog is not None and dialog.isVisible() else "VICE couldn't open the notification history panel."
        if action_id == "set_think_mode":
            enabled = parameters["enabled"]
            if self.think_btn.isChecked() != enabled:
                self.think_btn.setChecked(enabled)
            if bool(self.think_mode) != enabled:
                return "VICE couldn't verify the Think mode change."
            return f"Think mode is now {'on' if enabled else 'off'}; response routing is {self.response_mode}."
        if action_id == "set_wake_word":
            enabled = parameters["enabled"]
            if enabled and self.broker.stopped:
                return "Wake-word listening cannot start while Emergency Stop is active."
            worker = getattr(self, "wake_worker", None)
            state = self.wake_btn.objectName()
            active = state in {"WakeOn", "WakeStarting", "WakeReconnecting", "WakeStopping"} or (
                worker is not None and worker.isRunning()
            )
            if enabled:
                if state == "WakeOn":
                    return "Wake-word listening is already active."
                if active:
                    return "Wake-word listener is already starting or recovering."
                self._toggle_wake_word()
                return "Wake-word start requested. VICE will show it as active only after live capture is confirmed."
            if not active:
                return "Wake-word listening is already off."
            self._request_wake_word_stop()
            return "Wake-word stop requested; VICE will show OFF after the microphone is released."
        if action_id == "set_capture_mode":
            mode = parameters["mode"]
            if mode == "wake_word":
                return self._execute_self_interface_command({
                    "action_id": "set_wake_word", "parameters": {"enabled": True}
                })
            worker = getattr(self, "wake_worker", None)
            wake_state = self.wake_btn.objectName()
            if (worker is not None and worker.isRunning()) or wake_state in {"WakeOn", "WakeStarting", "WakeReconnecting", "WakeStopping"}:
                self._request_wake_word_stop()
            self._navigate("voice")
            return "Push-to-talk is selected. Use the microphone button when you want to start capture."
        if action_id == "start_voice_capture":
            if self.broker.stopped:
                return "Microphone capture cannot start while Emergency Stop is active."
            self._request_microphone_handoff("voice")
            return "Push-to-talk capture requested. VICE will show Listening only after the first valid audio frame."
        if action_id == "stop_voice_capture":
            self._cancel_microphone_handoff()
            stopped = False
            wake_worker = getattr(self, "wake_worker", None)
            if wake_worker is not None and wake_worker.isRunning():
                self._request_wake_word_stop()
                stopped = True
            speech_worker = getattr(self, "speech_worker", None)
            if speech_worker is not None and speech_worker.isRunning():
                speech_worker.stop()
                self.mic_analyzer.stop()
                self.orb.set_orb_state("idle")
                self.voice_status_lbl.setText("Stopping microphone capture…")
                stopped = True
            chat_worker = getattr(self, "chat_speech_worker", None)
            if chat_worker is not None and chat_worker.isRunning():
                self._toggle_chat_mic()
                stopped = True
            return "Stopping active microphone capture and wake-word listening." if stopped else "Microphone capture and wake-word listening are already idle."
        if action_id == "stop_speaking":
            self.tts.stop()
            return "VICE speech output stop requested."
        if action_id == "stop_generation":
            self._stop_generation()
            return "Current response generation stop requested."
        if action_id == "set_mode":
            mode = parameters["mode"]
            if self.broker.stopped:
                return "Mode changes are paused while Emergency Stop is active."
            self._activate_desktop_mode(mode)
            if str(self.broker.active_mode).casefold() != mode:
                return f"VICE couldn't verify the {mode.title()} Mode transition."
            self._navigate("voice")
            return str(self.voice_status_lbl.text() or f"{mode.title()} Mode is active.")
        if action_id == "set_response_style":
            style = parameters["style"]
            self.style_combo.setCurrentText(style)
            return f"Response style set to {self.personalization_cfg.get('style', style)}."
        if action_id == "adjust_speech_rate":
            value = max(70, min(150, self.rate_slider.value() + int(parameters["delta"]) * 10))
            self.rate_slider.setValue(value)
            self._save_voice_rate()
            return f"Speech rate set to {self.personalization_cfg.get('rate', value / 100.0):.2f}×."
        if action_id == "set_speech_rate":
            self.rate_slider.setValue(int(round(float(parameters["rate"]) * 100)))
            self._save_voice_rate()
            return f"Speech rate set to {self.personalization_cfg.get('rate', parameters['rate']):.2f}×."
        if action_id == "set_auto_speak":
            enabled = parameters["enabled"]
            self.auto_speak_chk.setChecked(enabled)
            return f"Automatic voice responses are now {'on' if self.personalization_cfg.get('auto_speak') else 'off'}."
        if action_id == "new_chat":
            self._create_new_chat()
            return "New chat created."
        if action_id == "select_previous_chat":
            self.chats = load_chats()
            target = next((item for item in self.chats if str(item.get("id")) != str(self.active_chat_id)), None)
            if target is None:
                return "There isn't another saved conversation to open."
            self.active_chat_id = str(target["id"])
            self._load_active_chat()
            self._navigate("chats")
            return f"Opened previous conversation: {target.get('title') or 'Untitled chat'}."
        if action_id == "rename_current_chat":
            conversation_id = str(parameters.get("conversation_id") or "")
            if not conversation_id or conversation_id != str(self.active_chat_id):
                return "The active chat changed or is unavailable; no conversation was renamed."
            chat = next((item for item in self.chats if str(item.get("id")) == conversation_id), None)
            if chat is None:
                return "The active conversation could not be found; no rename was made."
            title = parameters["title"]
            if not rename_chat(chat["id"], title):
                return "VICE couldn't save the new conversation title."
            chat["title"] = title
            self._render_recent_chats()
            self._load_active_chat()
            return f"Conversation renamed to “{title}”."
        if action_id == "delete_current_chat":
            conversation_id = str(parameters.get("conversation_id") or "")
            if not conversation_id or conversation_id != str(self.active_chat_id):
                return "The active chat changed or is unavailable; no conversation was deleted."
            self._schedule_self_interface_chat_delete(conversation_id)
            return "A confirmation dialog will appear before the current conversation is deleted."
        if action_id == "show_chat_search_results":
            matches = parameters["matches"]
            labels = [
                f"{item['title']} · #{item['id']} — {item.get('snippet', '')[:90]}"
                for item in matches
            ]
            if len(matches) == 1:
                selected = matches[0]
            else:
                choice, accepted = QInputDialog.getItem(
                    self, "Find conversation", f"Select a conversation mentioning “{parameters['query']}”:",
                    labels, 0, False,
                )
                if not accepted:
                    return "Chat search completed; no conversation was opened."
                selected = matches[labels.index(choice)]
            self.chats = load_chats()
            target = next((item for item in self.chats if str(item.get("id")) == str(selected["id"])), None)
            if target is None:
                return "The matching conversation no longer exists."
            self.active_chat_id = str(target["id"])
            self._load_active_chat()
            self._navigate("chats")
            return f"Opened matching conversation: {target.get('title') or selected['title']}."
        if action_id == "minimize_window":
            self.showMinimized()
            return "VICE window minimized."
        if action_id == "restore_window":
            self.showNormal()
            self.raise_()
            self.activateWindow()
            return "VICE window restored."
        if action_id == "hide_window_keep_orb":
            self._ensure_floating_orb_visible()
            self.hide()
            return "Main VICE window hidden; Floating Orb remains visible."
        if action_id == "show_window":
            self.showNormal()
            self.raise_()
            self.activateWindow()
            return "Main VICE window shown."
        if action_id == "set_orb_enabled":
            enabled = parameters["enabled"]
            self.floating_orb_toggle.setChecked(enabled)
            if enabled:
                self._ensure_floating_orb_visible()
                return "Floating Orb is visible."
            return "Floating Orb is hidden."
        if action_id == "set_orb_size":
            self.floating_orb_size_slider.setValue(parameters["size"])
            return f"Floating Orb size saved as {self.floating_orb_size} pixels."
        if action_id == "adjust_orb_size":
            value = max(44, min(104, self.floating_orb_size_slider.value() + parameters["delta"]))
            self.floating_orb_size_slider.setValue(value)
            return f"Floating Orb size set to {self.floating_orb_size} pixels."
        if action_id == "move_orb_bottom_right":
            self.floating_orb_toggle.setChecked(True)
            self.floating_orb_position = self._default_orb_position()
            self._ensure_floating_orb_visible()
            self._save_settings()
            return "Floating Orb moved to the bottom-right corner."
        if action_id == "query_state":
            target = parameters["target"]
            mode = str(self.broker.active_mode or "unknown").title()
            workspace = self._active_workspace_key()
            think = f"Think mode is {'on' if self.think_mode else 'off'} (response mode: {self.response_mode})."
            voice = self._self_interface_voice_state()
            orb = (
                f"Floating Orb is {'visible' if self._floating_orb is not None and self._floating_orb.isVisible() else 'hidden'} "
                f"and {'enabled' if self.floating_orb_enabled else 'disabled'}."
            )
            states = {
                "mode": f"Current VICE mode: {mode}.",
                "voice": voice,
                "think": think,
                "workspace": f"Current VICE workspace: {workspace}.",
                "orb": orb,
                "all": f"Mode: {mode}. Workspace: {workspace}. {think} {voice} {orb}",
            }
            return states[target]
        return "VICE does not expose that self-interface operation. No action was taken."



    def _chat_still_exists(self, chat_obj):
        chat_id = str((chat_obj or {}).get("id", ""))
        return bool(chat_id) and any(str(item.get("id", "")) == chat_id for item in self.chats)

    def _on_chat_reply(self, chat_obj: Dict, reply: str, action_note: str = ""):
        from vice.action_feedback import build_action_progress
        latest_user_request = next(
            (
                str(message.get("content") or "")
                for message in reversed(chat_obj.get("messages") or [])
                if isinstance(message, dict) and message.get("role") == "user"
            ),
            "",
        )
        reply = build_action_progress(action_note, user_request=latest_user_request) or reply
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
            from vice.action_feedback import safe_user_error
            self.statusBar().showMessage(
                safe_user_error(exc, fallback="Couldn't save the response to its original chat."),
                10000,
            )
            return
        if action_note == "Reminder saved":
            self.reminders = get_reminders()
            self._render_reminders()
        if self.active_chat_id == chat_obj["id"]:
            self._load_active_chat()
        if str(action_note).startswith("APP_LAUNCH:"):
            from vice.action_feedback import _app_launch_details
            app_name, candidate_identity = _app_launch_details(action_note)
            self._confirm_app_launch(
                app_name, chat_obj, "chat",
                candidate_identity=candidate_identity,
            )
        elif str(action_note).startswith("TASK_PLAN:"):
            self._show_task_plan_approvals(str(action_note).split(":", 1)[1], chat_obj, "chat")

    def _handle_request_worker_failure(self, chat_obj: Dict, surface: str, generation: int, error: str, *, outcome=None):
        if generation == self._request_generation:
            self._set_generation_controls(False)
            self._active_generation_cancel = None
            self._active_cloud_mode = None
            self._active_stream_label = None
        if generation != self._request_generation:
            self._record_request_action_result(
                chat_obj, surface, "This request was cancelled by Emergency Stop. No action was taken."
            )
            return
        self._apply_request_outcome_status(outcome)
        from vice.action_feedback import safe_user_error
        user_error = safe_user_error(error)
        if surface == "voice":
            self._on_voice_error(user_error)
        elif self._active_stream_label is not None:
            self._active_stream_label.setText(user_error)
            self._active_stream_label = None
        else:
            self._add_bubble(self.chat_stream_lay, "assistant", user_error, "System")
            self._notify_event("Chat request failed", user_error, "error", "chat")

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

    def _ask_for_action_approval(self, title: str, message: str):
        """Use one fail-closed confirmation dialog for direct and planned actions."""
        return QMessageBox.question(
            self,
            str(title),
            str(message),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

    def _verify_windows_hello_step(self, preview: str):
        """Require a fresh Windows Hello result without blocking the Qt event loop."""
        if os.name != "nt":
            from vice.windows_hello import WindowsHelloResult
            return WindowsHelloResult(
                False, "unsupported_platform",
                "Windows Hello is unavailable on this platform. The sensitive action was blocked.",
            )
        cancel_event = self._emergency_stop_coordinator.snapshot().event
        worker = WindowsHelloVerificationWorker(
            int(self.winId()),
            "Verify your identity to authorize this sensitive VICE action: "
            + str(preview).strip()[:180],
            cancel_event,
            self,
        )
        loop = QEventLoop(self)
        worker.completed.connect(loop.quit)
        self._windows_hello_worker = worker
        worker.start()
        loop.exec()
        worker.wait(1500)
        self._windows_hello_worker = None
        return worker.result

    def _confirm_task_plan(self, plan: List[Dict], chat_obj: Dict, surface: str):
        from vice.action_feedback import safe_user_error
        action_ids = [str(item.get("action_id", "")) for item in plan]
        latest_user_request = ""
        for message in reversed(chat_obj.get("messages") or []):
            if isinstance(message, dict) and message.get("role") == "user":
                latest_user_request = str(message.get("content") or "")
                break
        if any(not item for item in action_ids):
            self.broker.reject_task_plan(action_ids)
            self._record_request_action_result(
                chat_obj, surface, "The task plan was missing an approval token. No action was taken."
            )
            return
        from vice.permission_policy import requires_confirmation_for_request
        # Evaluate every step independently. Routine, explicitly requested
        # operations proceed without a dialog; only sensitive or ungrounded
        # steps interrupt the user for approval.
        for index, item in enumerate(plan):
            if self.broker.stopped:
                self.broker.reject_task_plan(action_ids)
                self._record_request_action_result(
                    chat_obj, surface, "Emergency Stop is active. The task plan was cancelled."
                )
                return
            operation = str(item.get("operation") or "")
            target = str(item.get("target") or "")
            action = str(
                item.get("action") or item.get("destination")
                or item.get("input_text") or item.get("shortcut") or ""
            )
            authorization_request = str(item.get("authorization_request") or latest_user_request)
            if not requires_confirmation_for_request(
                authorization_request, operation, target, action=action
            ):
                continue
            preview = str(item.get("preview") or target or operation or "Requested action")
            remaining = item.get("expires_in_seconds")
            expiry = f"\n\nThis proposal expires in about {int(remaining)} seconds." if remaining else ""
            answer = self._ask_for_action_approval(
                f"Approve sensitive task step {index + 1} of {len(plan)}",
                f"{preview}\n\nApprove this exact one-use action as part of the plan? "
                "This step may affect sensitive data, external services, or important system state. "
                "Nothing will execute until every sensitive step has been approved."
                + expiry
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.broker.reject_task_plan(action_ids)
                self._record_request_action_result(
                    chat_obj, surface,
                    f"Task plan cancelled at step {index + 1}. No plan steps were executed.",
                )
                return

            from vice.windows_hello import requires_windows_hello
            if requires_windows_hello(operation):
                self.statusBar().showMessage(
                    "Windows Hello verification is required for this sensitive action.",
                    10000,
                )
                hello_result = self._verify_windows_hello_step(preview)
                if (
                    hello_result is None
                    or not hello_result.verified
                    or self.broker.stopped
                ):
                    self.broker.reject_task_plan(action_ids)
                    detail = (
                        hello_result.message if hello_result is not None
                        else "Windows Hello did not return a verification result."
                    )
                    self._record_request_action_result(
                        chat_obj, surface,
                        f"Sensitive action blocked: {detail} No plan steps were executed.",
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
                action_ids, ollama=self.ollama, cancel_event=task_cancel_event,
                conversation_id=chat_obj.get("id"), user_request=latest_user_request,
            ), "Task plan execution finished"

        emergency_cancel_event = self._emergency_stop_coordinator.snapshot().event
        worker = InferenceWorker(_work, self, cancel_event=emergency_cancel_event)

        def _task_completed(result, note):
            self._active_task_cancel_event = None
            from vice.action_feedback import build_task_plan_outcome
            user_result = build_task_plan_outcome(plan, result, user_request=latest_user_request) or result
            self._record_request_action_result(chat_obj, surface, user_result)

        def _task_failed(error):
            self._active_task_cancel_event = None
            self._record_request_action_result(
                chat_obj, surface,
                "Task plan cancelled by VICE Emergency Stop."
                if self.broker.stopped else safe_user_error(error)
            )

        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=_task_completed,
            on_failed=_task_failed,
        )
        worker.start()


    def _on_floating_orb_enabled_changed(self, enabled: bool):
        self.floating_orb_enabled = bool(enabled)
        self.floating_orb_size_slider.setEnabled(self.floating_orb_enabled)
        if not self.floating_orb_enabled:
            self._close_floating_orb()
        self._save_settings()

    def _on_floating_orb_size_changed(self, value: int):
        self.floating_orb_size = max(44, min(104, int(value)))
        self.floating_orb_size_value.setText(f"{self.floating_orb_size} px")
        if self._floating_orb is not None:
            self._floating_orb.set_orb_size(self.floating_orb_size)
            self._place_floating_orb(self._floating_orb)
        self._save_settings()

    def _available_orb_geometry(self, point: Optional[QPoint] = None):
        app = QApplication.instance()
        screens = app.screens() if app is not None else []
        if not screens:
            return QRect(0, 0, 1920, 1080)
        if point is not None:
            for screen in screens:
                if screen.availableGeometry().contains(point):
                    return screen.availableGeometry()
        screen = app.screenAt(self.frameGeometry().center()) if point is not None else app.screenAt(self.frameGeometry().center())
        if screen is None:
            screen = self.screen() or screens[0]
        return screen.availableGeometry()

    def _clamp_orb_position(self, point: QPoint) -> QPoint:
        size = self.floating_orb_size
        geometry = self._available_orb_geometry(point)
        x = max(geometry.left(), min(point.x(), geometry.right() - size + 1))
        y = max(geometry.top(), min(point.y(), geometry.bottom() - size + 1))
        return QPoint(x, y)

    def _default_orb_position(self) -> QPoint:
        geometry = self._available_orb_geometry(self.frameGeometry().center())
        margin = 24
        return QPoint(geometry.right() - self.floating_orb_size - margin + 1,
                      geometry.bottom() - self.floating_orb_size - margin + 1)

    def _place_floating_orb(self, orb):
        saved = self.floating_orb_position
        point = saved if saved.x() >= 0 and saved.y() >= 0 else self._default_orb_position()
        point = self._clamp_orb_position(point)
        orb.move(point)
        self.floating_orb_position = point

    def _on_floating_orb_moved(self, point: QPoint):
        self.floating_orb_position = self._clamp_orb_position(point)
        if self._floating_orb is not None and self._floating_orb.pos() != self.floating_orb_position:
            self._floating_orb.move(self.floating_orb_position)
        self._save_settings()

    def _close_floating_orb(self):
        orb = self._floating_orb
        self._floating_orb = None
        if orb is not None:
            try:
                orb.close()
                orb.deleteLater()
            except RuntimeError:
                pass

    def _restore_from_floating_orb(self):
        self._close_floating_orb()
        self._orb_transition_pending = False
        self.showNormal()
        self.raise_()
        self.activateWindow()
        self._navigate("voice")

    def _begin_app_launch_transition(self):
        if self._orb_transition_pending or self.isMinimized():
            return
        self._orb_transition_pending = True
        if not self.floating_orb_enabled:
            # No persistent overlay: keep the ordinary taskbar restore path.
            self.showMinimized()
            self._orb_transition_pending = False
            return
        if self._floating_orb is None:
            self._floating_orb = FloatingViceOrb(
                self.floating_orb_size,
                self._restore_from_floating_orb,
                self._on_floating_orb_moved,
            )
        orb = self._floating_orb
        start = self.orb.mapToGlobal(self.orb.rect().center())
        start_rect = QRect(start.x() - self.floating_orb_size // 2,
                           start.y() - self.floating_orb_size // 2,
                           self.floating_orb_size, self.floating_orb_size)
        target = self.floating_orb_position
        if target.x() < 0 or target.y() < 0:
            target = self._default_orb_position()
        target = self._clamp_orb_position(target)
        orb.setGeometry(start_rect)
        orb.show()
        orb.raise_()
        orb.animate_to(QRect(target, QSize(self.floating_orb_size, self.floating_orb_size)))
        QTimer.singleShot(500, self, self._finish_app_launch_transition)

    def _finish_app_launch_transition(self):
        if not self._orb_transition_pending:
            return
        self._orb_transition_pending = False
        if self._floating_orb is not None and self.floating_orb_enabled:
            self.floating_orb_position = self._floating_orb.pos()
            self._save_settings()
            self.showMinimized()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            if self.isMinimized():
                for toast in tuple(getattr(self, "_notification_toasts", {}).values()):
                    toast.pause_timeout()
                if self._floating_orb is not None and self.floating_orb_enabled:
                    self._floating_orb.show()
                    self._floating_orb.raise_()
            else:
                for toast in tuple(getattr(self, "_notification_toasts", {}).values()):
                    toast.resume_timeout()
                self._relayout_notification_toasts()
                self._show_next_notification_toasts()

    def _on_screen_topology_changed(self, *args):
        if self._floating_orb is not None:
            self._on_floating_orb_moved(self._floating_orb.pos())

    def _confirm_app_launch(
        self, app_name: str, chat_obj: Dict, surface: str,
        explicit_user_selection: bool = False, candidate_identity: str = "",
    ):
        from vice.action_feedback import safe_user_error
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
        if not explicit_user_selection and requires_confirmation_for_request(latest_user_request, "open_app", target):
            answer = self._ask_for_action_approval(
                "Approve application launch",
                f"VICE matched '{target}' to an installed application.\n\n"
                "Allow this one-use launch request?"
            )
            if answer != QMessageBox.StandardButton.Yes:
                self._record_request_action_result(
                    chat_obj, surface, f"Launch of {target} was declined. No action was taken."
                )
                return

        def _work():
            ok, message = self.broker.launch_app(
                target, approved=True, conversation_id=chat_obj.get("id"),
                user_request=latest_user_request,
                candidate_identity=candidate_identity,
            )
            return str(message), ("Launch request accepted" if ok else "Launch blocked")

        cancel_event = self._emergency_stop_coordinator.snapshot().event
        worker = InferenceWorker(_work, self, cancel_event=cancel_event)
        self.active_inference = self._register_inference_worker(
            worker,
            on_completed=lambda result, note: (
                self._record_request_action_result(chat_obj, surface, result),
                self._notify_event(
                    "Application launch needs attention",
                    f"{target}: {result}",
                    "warning",
                    "application",
                ) if note != "Launch request accepted" else None,
                self._begin_app_launch_transition() if note == "Launch request accepted" else None,
            ),
            on_failed=lambda error: (
                self._record_request_action_result(
                    chat_obj, surface,
                    "Application launch cancelled by VICE Emergency Stop."
                    if self.broker.stopped else safe_user_error(error)
                ),
                self._notify_event(
                    "Application launch interrupted",
                    f"{target}: {safe_user_error(error)}",
                    "warning" if self.broker.stopped else "error",
                    "application",
                ),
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
            if self.personalization_cfg.get("auto_speak", True):
                self.tts.speak_response(
                    value, float(self.personalization_cfg.get("rate", 1.0))
                )
        elif self.active_chat_id == chat_obj.get("id"):
            self._load_active_chat()
        self.statusBar().showMessage(value, 10000)

    # =========================================================================
    # WAKE WORD, EMERGENCY STOP, APPS & REMINDERS
    # =========================================================================
    def _set_wake_button_state(self, enabled=False, *, state=None):
        selected = str(state or ("listening" if enabled else "off")).casefold()
        states = {
            "off": ("Enable Wake Word · VICE   OFF", "WakeOff"),
            "starting": ("Wake Word · VICE  STARTING", "WakeStarting"),
            "listening": ("Enable Wake Word · VICE   ON", "WakeOn"),
            "reconnecting": ("Wake Word · VICE  RECONNECTING", "WakeReconnecting"),
            "stopping": ("Wake Word · VICE  STOPPING", "WakeStopping"),
            "paused": ("Wake Word · VICE  PAUSED · will resume", "WakePaused"),
        }
        label, object_name = states.get(selected, states["off"])
        self.wake_btn.setText(label)
        self.wake_btn.setObjectName(object_name)
        self._update_live_mode_setting_status()
        self.wake_btn.style().unpolish(self.wake_btn)
        self.wake_btn.style().polish(self.wake_btn)

    def _toggle_wake_word(self):
        # While VICE is processing a wake-triggered request, one click cancels
        # automatic restoration instead of starting a competing microphone stream.
        if self.wake_btn.objectName() == "WakePaused":
            self._wake_word_resume_requested = False
            if self.wake_worker is not None and self.wake_worker.isRunning():
                self._request_wake_word_stop()
            else:
                self._set_wake_button_state(False)
                self.wake_btn.setEnabled(True)
                self.voice_status_lbl.setText("Wake-word auto-resume cancelled.")
            return
        # A listener can fail and exit while the button still says ON. Treat every
        # active lifecycle state as stoppable; only LISTENING is shown as ON.
        active_states = {"WakeOn", "WakeStarting", "WakeReconnecting", "WakeStopping"}
        if self.wake_btn.objectName() in active_states or (self.wake_worker and self.wake_worker.isRunning()):
            self._wake_word_resume_requested = False
            self._cancel_microphone_handoff()
            self._request_wake_word_stop()
            return
        if self.broker.stopped:
            return
        self._request_microphone_handoff("wake")

    def _start_wake_word_now(self):
        self._wake_word_resume_requested = False
        worker = WakeWordWorker(self)
        self.wake_worker = worker
        worker.wake_detected.connect(self._on_wakeword_detected)
        worker.status_error.connect(self._on_wakeword_status)
        worker.finished.connect(self._on_wakeword_worker_finished)
        self._set_wake_button_state(False, state="starting")
        worker.start()

    def _on_wakeword_status(self, message):
        value = str(message)
        normalized = value.casefold()
        worker_status = (
            self.wake_worker.listener_status
            if self.wake_worker is not None else {}
        )
        state = str(worker_status.get("state", "")).upper()
        if worker_status.get("listening") or state == "LISTENING":
            self._set_wake_button_state(True)
        elif "reconnect" in normalized or state in {"RECOVERING", "INTERRUPTED"}:
            self._set_wake_button_state(False, state="reconnecting")
            self._notify_event("Wake-word listener reconnecting", value, "warning", "voice")
        elif "starting" in normalized or "ready" in normalized or state == "STARTING":
            self._set_wake_button_state(False, state="starting")
        else:
            self._set_wake_button_state(False)
            self._notify_event("Wake-word listener error", value, "error", "voice")
        self.voice_status_lbl.setText(value)

    @Slot()
    def _on_wakeword_worker_finished(self, worker=None):
        worker = worker or self.sender()
        if self.wake_worker is worker:
            # The QThread finished signal may run before the stop-poll timer.
            # Clear the reference and re-enable the control here so the timer
            # cannot leave the button permanently disabled.
            self.wake_worker = None
            self.wake_btn.setEnabled(True)
            if self._wake_word_resume_requested:
                self._set_wake_button_state(False, state="paused")
            elif self.wake_btn.objectName() != "WakeOff":
                self._set_wake_button_state(False)

    def _request_wake_word_stop(self):
        worker = self.wake_worker
        if worker is None or not worker.isRunning():
            self.wake_worker = None
            if self._wake_word_resume_requested:
                self._set_wake_button_state(False, state="paused")
            else:
                self._set_wake_button_state(False)
            self.wake_btn.setEnabled(True)
            return
        worker.stop()
        self._set_wake_button_state(False, state="stopping")
        self.wake_btn.setEnabled(False)
        self.voice_status_lbl.setText("Stopping wake-word listener and releasing the Windows microphone…")
        def finalize():
            if worker.isRunning():
                QTimer.singleShot(80, self, finalize)
                return
            if self.wake_worker is worker:
                self.wake_worker = None
                self.wake_btn.setEnabled(True)
                if self._wake_word_resume_requested:
                    self._set_wake_button_state(False, state="paused")
                else:
                    self._set_wake_button_state(False)
        QTimer.singleShot(80, self, finalize)

    def _on_wakeword_detected(self, command):
        self._wake_word_resume_requested = True
        worker = self.wake_worker
        if worker is not None:
            worker.stop()
        self._set_wake_button_state(False, state="paused")
        self.wake_btn.setEnabled(True)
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
                if self._wake_word_resume_requested:
                    self._set_wake_button_state(False, state="paused")
                else:
                    self._set_wake_button_state(False)
            if self._live_mode_enabled:
                self._live_restore_wake = True
                self._wake_word_resume_requested = False
                self._begin_live_session(command or "")
            elif command:
                self._execute_voice_command(command)
            else:
                self._toggle_voice_mic()
        QTimer.singleShot(100, self, after_release)

    def _begin_live_session(self, wake_transcript=""):
        if not self._live_mode_enabled or self._live_session is None or self.broker.stopped:
            return False
        try:
            self._live_generation = self._live_session.activate()
        except RuntimeError:
            self._live_session.standby()
            self._live_generation = self._live_session.activate()
        self._live_mode_active = True
        self._live_capture_pending = False
        self._live_idle_timer.start()
        self.voice_status_lbl.setText("Live Mode active · Listening…")
        self._update_live_mode_setting_status()
        if wake_transcript:
            if self._live_session.listening(self._live_generation):
                self._on_live_transcript(wake_transcript)
        else:
            self._start_next_live_capture()
        return True

    def _on_live_transcript(self, transcript):
        if not self._live_mode_active or self._live_session is None:
            return
        generation = self._live_generation
        if not self._live_session.begin_transcription(generation):
            return
        intent = self._live_session.classify(generation, transcript)
        if intent.kind == "SLEEP":
            self._end_live_session("Live Mode ended by voice command.", restore_wake=True)
            return
        if intent.kind in {"BACKGROUND", "UNCERTAIN"}:
            self.voice_status_lbl.setText("Live Mode · Listening for a request…")
            return
        if not self._live_session.begin_response(generation, intent):
            self._end_live_session("Live Mode could not safely accept that request.", restore_wake=True)
            return
        self.voice_status_lbl.setText("Live Mode · Processing request…")
        self._execute_voice_command(intent.text)
        QTimer.singleShot(250, self, self._recover_live_after_unstarted_request)

    def _recover_live_after_unstarted_request(self):
        if not self._live_mode_active or self._live_session is None:
            return
        inference = getattr(self, "active_inference", None)
        if inference is not None and inference.isRunning():
            return
        if self._live_session.state == "THINKING":
            self._live_session.listening(self._live_generation)
            self._start_next_live_capture()

    def _start_next_live_capture(self):
        if not self._live_mode_active or self._live_session is None or self.broker.stopped:
            return
        if self._live_capture_pending:
            return
        if self._live_session.state != "LISTENING":
            return
        if self.speech_worker is not None and self.speech_worker.isRunning():
            QTimer.singleShot(100, self, self._start_next_live_capture)
            return
        if self.chat_speech_worker is not None and self.chat_speech_worker.isRunning():
            self._end_live_session("Live Mode paused because chat dictation is active.", restore_wake=True)
            return
        if self.wake_worker is not None and self.wake_worker.isRunning():
            self._request_wake_word_stop()
            QTimer.singleShot(100, self, self._start_next_live_capture)
            return
        if bool(getattr(self.tts, "is_speaking", False)):
            return
        self._live_capture_pending = True
        self._request_microphone_handoff("voice")
        QTimer.singleShot(250, self, self._clear_live_capture_pending_if_started)

    def _clear_live_capture_pending_if_started(self):
        if self.speech_worker is not None and self.speech_worker.isRunning():
            self._live_capture_pending = False
        elif self._live_mode_active:
            self._live_capture_pending = False

    def _continue_live_session_after_response(self):
        if not self._live_mode_active or self._live_session is None or self.broker.stopped:
            return
        if self.tts.is_speaking:
            return
        if self._live_session.state in {"THINKING", "SPEAKING"}:
            self._live_session.listening(self._live_generation)
        if self._live_session.state == "LISTENING":
            self._start_next_live_capture()

    def _check_live_idle_timeout(self):
        if not self._live_mode_active or self._live_session is None:
            self._live_idle_timer.stop()
            return
        if self._live_session.idle_expired(self._live_generation):
            self._end_live_session("Live Mode ended after inactivity.", restore_wake=True)

    def _end_live_session(self, message, *, restore_wake=False):
        if self._live_session is not None and self._live_mode_active:
            self._live_session.sleep(self._live_generation)
            self._live_session.standby()
        self._live_mode_active = False
        self._live_capture_pending = False
        self._live_generation = None
        self._live_idle_timer.stop()
        # Invalidate any queued "start voice capture" handoff so an expired
        # session cannot leave a one-shot microphone worker running afterward.
        self._cancel_microphone_handoff()
        if self.speech_worker is not None and self.speech_worker.isRunning():
            self.speech_worker.stop()
        self.mic_analyzer.stop()
        self.voice_status_lbl.setText(str(message))
        self._update_live_mode_setting_status()
        if restore_wake and self._live_restore_wake and not self.broker.stopped:
            self._live_restore_wake = False
            QTimer.singleShot(150, self, lambda: self._request_microphone_handoff("wake"))
        else:
            self._live_restore_wake = False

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
        if self._live_mode_active:
            self._end_live_session("Live Mode stopped by Emergency Stop.", restore_wake=False)
        self._live_restore_wake = False
        self._cancel_microphone_handoff()
        self._stop_generation()
        self._request_generation += 1
        self._set_generation_controls(False)
        if self._active_stream_label is not None:
            self._active_stream_label.setText("Generation cancelled by Emergency Stop.")
            self._active_stream_label = None
        stop_message = self.broker.emergency_stop()
        self._notify_event(
            "Emergency Stop activated",
            "VICE paused active actions and invalidated pending approvals.",
            "warning",
            "system",
        )
        for worker in tuple(self._inference_workers):
            try:
                worker.stop()
            except Exception:
                pass
        if stop_message:
            self.statusBar().showMessage(str(stop_message), 15000)
        if getattr(self, "browser_worker", None) is not None:
            self.browser_worker.emergency_stop()
        for worker_name in ("document_worker",):
            worker = getattr(self, worker_name, None)
            if worker is not None:
                try:
                    worker.emergency_stop()
                except Exception as exc:
                    self.statusBar().showMessage(
                        f"Could not pause {worker_name.replace('_', ' ')}: {safe_user_error(exc)}", 8000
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
        for worker_name in ("document_worker",):
            worker = getattr(self, worker_name, None)
            if worker is not None:
                try:
                    worker.resume_actions()
                except Exception as exc:
                    self.statusBar().showMessage(
                        f"Could not resume {worker_name.replace('_', ' ')}: {safe_user_error(exc)}", 8000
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
        if not self._start_background_job("apps", lambda: self.broker.discover_apps(refresh=True)):
            self.apps_rescan_btn.setEnabled(True)

    def _show_app_context_menu(self, position):
        item = self.apps_list.itemAt(position)
        if item is None:
            return
        self.apps_list.setCurrentItem(item)
        name = str(item.data(Qt.ItemDataRole.UserRole + 2) or item.text())
        candidate_identity = str(item.data(Qt.ItemDataRole.UserRole + 3) or "")
        menu = QMenu(self)
        add_action = menu.addAction("Add spoken alias…")
        add_action.triggered.connect(
            lambda _checked=False: self._add_spoken_alias(
                name, game=False, candidate_identity=candidate_identity
            )
        )
        aliases = self.broker.get_application_aliases(
            name, game=False, candidate_identity=candidate_identity
        )
        if aliases:
            remove_menu = menu.addMenu("Remove spoken alias")
            for alias in aliases:
                action = remove_menu.addAction(str(alias))
                action.triggered.connect(
                    lambda _checked=False, value=str(alias): self._remove_spoken_alias(
                        name, value, game=False, candidate_identity=candidate_identity
                    )
                )
        menu.exec(self.apps_list.mapToGlobal(position))

    def _add_spoken_alias(self, name, *, game=False, candidate_identity=""):
        alias, accepted = QInputDialog.getText(
            self, "Add spoken alias", f"Another name you may use for {name}:"
        )
        if not accepted:
            return
        success, message = self.broker.add_application_alias(
            name, alias, game=game, candidate_identity=candidate_identity
        )
        self.statusBar().showMessage(message, 8000)

    def _remove_spoken_alias(self, name, alias, *, game=False, candidate_identity=""):
        success, message = self.broker.remove_application_alias(
            name, alias, game=game, candidate_identity=candidate_identity
        )
        self.statusBar().showMessage(message, 8000)

    def _filter_apps(self, query=""):
        from .application_library import filter_application_entries
        needle = self.apps_search.text() if query is None else str(query)
        entries = sorted(
            filter_application_entries(
                self._apps_inventory,
                needle,
                include_support=self.apps_show_support_chk.isChecked(),
            ),
            key=lambda app: str(app.get("name") or app.get("id") or "").casefold(),
        )
        if not hasattr(self, "_app_icon_cache"):
            self._app_icon_cache = {}
        try:
            from PySide6.QtCore import QFileInfo
            from PySide6.QtWidgets import QFileIconProvider
            icon_provider = QFileIconProvider()
        except Exception:
            QFileInfo = None
            icon_provider = None
        fallback_icon = self._sidebar_icon("applications", False)
        self.apps_list.clear()
        for application in entries:
            name = str(application.get("name") or application.get("id") or "Application")
            category = str(application.get("category") or "Installed application")
            cmd = application.get("cmd") or ()
            manifest_icon = str(application.get("icon_path") or "").strip()
            icon_path = ""
            if isinstance(cmd, (list, tuple)) and cmd:
                first = str(cmd[0]).strip()
                if first and not first.lower().startswith(("explorer.exe", "shell:", "ms-settings:", "steam://")):
                    icon_path = first
            app_icon = fallback_icon
            if manifest_icon:
                cached = self._app_icon_cache.get(manifest_icon)
                if cached is None:
                    try:
                        loaded = QIcon(manifest_icon)
                        cached = loaded if not loaded.isNull() else fallback_icon
                    except Exception:
                        cached = fallback_icon
                    self._app_icon_cache[manifest_icon] = cached
                app_icon = cached
            elif icon_path and icon_provider is not None and QFileInfo is not None:
                cached = self._app_icon_cache.get(icon_path)
                if cached is None:
                    try:
                        loaded = icon_provider.icon(QFileInfo(icon_path))
                        cached = loaded if not loaded.isNull() else fallback_icon
                    except Exception:
                        cached = fallback_icon
                    self._app_icon_cache[icon_path] = cached
                app_icon = cached
            item = QListWidgetItem(app_icon, name)
            item.setData(Qt.ItemDataRole.UserRole, application.get("id"))
            item.setData(Qt.ItemDataRole.UserRole + 1, application.get("cmd"))
            item.setData(Qt.ItemDataRole.UserRole + 2, name)
            item.setData(Qt.ItemDataRole.UserRole + 3, str(application.get("id") or ""))
            item.setToolTip(f"{name}\\n{category}\\nClick to launch.")
            item.setSizeHint(QSize(128, 116))
            self.apps_list.addItem(item)

        has_results = bool(entries)
        self.apps_list.setVisible(has_results)
        self.apps_empty_lbl.setVisible(not has_results)
        if has_results:
            return
        if not self._apps_inventory:
            self.apps_empty_lbl.setText("No applications were discovered. Select Rescan Host to try again.")
        elif needle.strip():
            self.apps_empty_lbl.setText("No applications match this search. Clear the search or enable system/support tools.")
        else:
            self.apps_empty_lbl.setText("No normal applications are visible. Enable Show system/support tools to browse the full catalog.")

    def _launch_selected_app(self, item=None):
        if not isinstance(item, QListWidgetItem):
            item = self.apps_list.currentItem()
        if not item:
            return
        target = str(
            item.data(Qt.ItemDataRole.UserRole + 2)
            or item.data(Qt.ItemDataRole.UserRole)
            or ""
        ).strip()
        if not target:
            self.statusBar().showMessage("The selected application has no verified inventory identity.", 6000)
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
        # A tile/button selection is explicit user intent for this exact target.
        # The PolicyBroker proposal, one-use approval and verified executor remain.
        candidate_identity = str(item.data(Qt.ItemDataRole.UserRole + 3) or "")
        self._confirm_app_launch(
            target, chat_obj, "apps",
            explicit_user_selection=True,
            candidate_identity=candidate_identity,
        )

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
        # Reminder claiming and notification persistence can wait on the shared
        # SQLite lock. Keep both operations away from Qt's event loop.
        self._start_background_job("reminder_poll", self._read_due_reminder_notifications)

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
                f"Could not safely stop {label}: {safe_user_error(exc)}",
                15000,
            )
            return False

    def closeEvent(self, event):
        if self._gaming_transition_pending and not self._gaming_shutdown_requested:
            self.statusBar().showMessage(
                "Gaming Mode is preparing the selected game. VICE will close automatically when it is safe.",
                10000,
            )
            event.ignore()
            return
        self._restore_mode_environment_on_exit()
        self._close_floating_orb()
        self._cancel_microphone_handoff()
        if self._live_mode_active:
            self._end_live_session("Live Mode stopped because VICE is closing.", restore_wake=False)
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
        ):
            worker = getattr(self, attr, None)
            timeout = 5000
            if not self._stop_and_wait_for_worker(worker, label, timeout):
                event.ignore()
                return
            setattr(self, attr, None)

        self.tts.shutdown()
        reminder_timer = getattr(self, "reminder_timer", None)
        if reminder_timer is not None:
            reminder_timer.stop()
        notification_timer = getattr(self, "notification_timer", None)
        if notification_timer is not None:
            notification_timer.stop()
        super().closeEvent(event)
