"""Theme studio extension for the VICE v10 settings workspace.

This module adds the supplied UI's appearance controls while keeping VICE's
existing configuration file and service layer authoritative.
"""
from __future__ import annotations

from copy import deepcopy

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton, QVBoxLayout,
)

from .config import save_config_updates


THEME_PRESETS = {
    "Liquid Obsidian": {
        "mode": "dark", "bg": "#090C12", "sidebar": "#0C1018",
        "surface": "#111622", "elevated": "#171E2E",
        "accent": "#00E5FF", "secondary": "#7C4DFF",
        "description": "Deep obsidian studio with electric cyan and violet.",
    },
    "Midnight Sapphire": {
        "mode": "dark", "bg": "#070B14", "sidebar": "#0A101D",
        "surface": "#101829", "elevated": "#162138",
        "accent": "#38BDF8", "secondary": "#818CF8",
        "description": "Abyssal indigo slate with luminous sky and periwinkle.",
    },
    "Emerald Carbon": {
        "mode": "dark", "bg": "#080D0C", "sidebar": "#0B1211",
        "surface": "#101A18", "elevated": "#162421",
        "accent": "#10B981", "secondary": "#2DD4BF",
        "description": "Precision carbon graphite with emerald and seafoam.",
    },
    "Amber Noir": {
        "mode": "dark", "bg": "#0E0B09", "sidebar": "#130F0C",
        "surface": "#1A1410", "elevated": "#241C16",
        "accent": "#F59E0B", "secondary": "#FB7185",
        "description": "Warm volcanic charcoal with amber gold and coral.",
    },
    "Pearl Daylight": {
        "mode": "light", "bg": "#F2F5FA", "sidebar": "#E9EEF6",
        "surface": "#FFFFFF", "elevated": "#F8FAFD",
        "accent": "#0284C7", "secondary": "#6366F1",
        "description": "Crisp studio porcelain with cerulean and cobalt frost.",
    },
    "Warm Alabaster": {
        "mode": "light", "bg": "#F6F4EF", "sidebar": "#ECE8DF",
        "surface": "#FCFBF8", "elevated": "#F3EFE7",
        "accent": "#0D9488", "secondary": "#D97706",
        "description": "Soft mineral ivory with deep teal and warm copper.",
    },
}

ACCENT_SWATCHES = (
    ("Cyber Cyan", "#00E5FF", "#7C4DFF"),
    ("Sapphire Sky", "#38BDF8", "#818CF8"),
    ("Electric Violet", "#8B5CF6", "#EC4899"),
    ("Emerald Mint", "#10B981", "#06B6D4"),
    ("Solar Amber", "#F59E0B", "#FB7185"),
    ("Crimson Pulse", "#F43F5E", "#A855F7"),
)


def _valid_color(value: str, fallback: str) -> str:
    color = QColor(str(value))
    return color.name().upper() if color.isValid() else fallback


def normalize_theme(value):
    saved = value if isinstance(value, dict) else {}
    name = saved.get("preset", "Liquid Obsidian")
    base = deepcopy(THEME_PRESETS.get(name, THEME_PRESETS["Liquid Obsidian"]))
    base["preset"] = name if name in THEME_PRESETS else "Liquid Obsidian"
    for key in ("bg", "sidebar", "surface", "elevated", "accent", "secondary"):
        base[key] = _valid_color(saved.get(key, base[key]), base[key])
    base["sync_orb"] = bool(saved.get("sync_orb", True))
    return base


def _theme_stylesheet(theme):
    bg, side = theme["bg"], theme["sidebar"]
    surface, elevated = theme["surface"], theme["elevated"]
    accent, secondary = theme["accent"], theme["secondary"]
    light = theme.get("mode") == "light"
    fg = "#172033" if light else "#E8EEF7"
    muted = "#64748B" if light else "#8C9BB0"
    border = "#CBD5E1" if light else "#29384D"
    return f"""
    QMainWindow, QWidget {{ background:{bg}; color:{fg}; }}
    QFrame#V10Left, QFrame#V10Right {{ background:{side}; border-color:{border}; }}
    QFrame#V10Card {{ background:{surface}; border:1px solid {border}; border-radius:13px; }}
    QFrame#V10Composer {{ background:{elevated}; border:1px solid {border}; border-radius:18px; }}
    QLabel#V10Title, QLabel#V10Brand {{ color:{fg}; }}
    QLabel#V10Muted, QLabel#V10Section {{ color:{muted}; }}
    QPushButton {{ background:{elevated}; color:{fg}; border:1px solid {border}; border-radius:10px; padding:9px 12px; }}
    QPushButton:hover {{ border-color:{accent}; }}
    QPushButton:checked {{ background:{surface}; border:1px solid {accent}; color:{accent}; }}
    QPushButton#V10Primary {{ background:{accent}; color:{'#08202A' if not light else '#FFFFFF'}; border:0; font-weight:800; }}
    QLineEdit, QTextBrowser, QComboBox {{ background:{surface}; color:{fg}; border:1px solid {border}; border-radius:10px; padding:9px; }}
    QCheckBox {{ color:{fg}; }}
    QProgressBar::chunk {{ background:qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {accent}, stop:1 {secondary}); }}
    QLabel#V10Accent {{ color:{secondary}; }}
    """


def _compose_stylesheet(base_stylesheet, theme):
    """Layer the selected palette over the existing v10 component styling."""
    base = str(base_stylesheet or "").strip()
    palette = _theme_stylesheet(theme)
    return f"{base}\n{palette}" if base else palette


def install_theme_studio(window):
    """Append the supplied theme studio to VICE's existing Settings page."""
    config = getattr(window, "config", {})
    theme = normalize_theme(config.get("ui_theme", {}))
    window._v10_theme_cfg = theme
    # Keep the approved v10 component styling; the theme layer only overrides palette tokens.
    window._v10_base_stylesheet = window.styleSheet()

    card = QFrame(window._settings_page)
    card.setObjectName("V10Card")
    outer = QVBoxLayout(card)
    outer.setContentsMargins(18, 18, 18, 18)
    outer.setSpacing(12)

    heading = QLabel("Themes & UI Colors")
    heading.setObjectName("V10Title")
    outer.addWidget(heading)
    description = QLabel(
        "Choose a complete VICE color system, then fine-tune its accents. "
        "Your selection is saved locally and remains available after restart."
    )
    description.setObjectName("V10Muted")
    description.setWordWrap(True)
    outer.addWidget(description)

    preset_grid = QGridLayout()
    preset_grid.setSpacing(8)
    for index, (name, data) in enumerate(THEME_PRESETS.items()):
        button = QPushButton(f"{name}\n{data['mode'].title()} · {data['accent']}")
        button.setMinimumHeight(58)
        button.setToolTip(data["description"])
        button.clicked.connect(lambda _checked=False, selected=name: _select_preset(window, selected))
        preset_grid.addWidget(button, index // 3, index % 3)
    outer.addLayout(preset_grid)

    swatch_label = QLabel("Accent color combinations")
    swatch_label.setObjectName("V10Section")
    outer.addWidget(swatch_label)
    swatches = QGridLayout()
    for index, (name, primary, secondary) in enumerate(ACCENT_SWATCHES):
        button = QPushButton(name)
        button.setToolTip(f"Primary {primary} · Secondary {secondary}")
        button.clicked.connect(
            lambda _checked=False, p=primary, s=secondary: _apply_swatch(window, p, s)
        )
        swatches.addWidget(button, index // 3, index % 3)
    outer.addLayout(swatches)

    custom_label = QLabel("Custom colors")
    custom_label.setObjectName("V10Section")
    outer.addWidget(custom_label)
    color_row = QHBoxLayout()
    window._theme_color_buttons = {}
    for key, label in (
        ("accent", "Primary accent"),
        ("secondary", "Secondary glow"),
        ("bg", "Canvas color"),
    ):
        button = QPushButton(f"{label} · {theme[key]}")
        button.clicked.connect(lambda _checked=False, field=key: _pick_color(window, field))
        window._theme_color_buttons[key] = button
        color_row.addWidget(button)
    outer.addLayout(color_row)

    window._theme_sync_orb = QCheckBox("Harmonize the neural orb with the UI theme")
    window._theme_sync_orb.setChecked(theme["sync_orb"])
    window._theme_sync_orb.toggled.connect(lambda checked: _set_sync(window, checked))
    outer.addWidget(window._theme_sync_orb)

    footer = QHBoxLayout()
    reset = QPushButton("Reset to Liquid Obsidian")
    reset.clicked.connect(lambda: _select_preset(window, "Liquid Obsidian"))
    footer.addWidget(reset)
    footer.addStretch(1)
    window._theme_status = QLabel("Theme settings are stored in VICE's local config.")
    window._theme_status.setObjectName("V10Muted")
    footer.addWidget(window._theme_status)
    outer.addLayout(footer)

    layout = window._settings_page.layout()
    insert_at = max(1, layout.count() - 1)
    layout.insertWidget(insert_at, card)
    _apply_theme(window, persist=False)


def _persist(window):
    theme = deepcopy(window._v10_theme_cfg)
    try:
        window.config.update(save_config_updates({"ui_theme": theme}))
        window._theme_status.setText("Theme saved to VICE's local configuration.")
    except Exception as exc:
        window._theme_status.setText(f"Theme could not be saved: {exc}")


def _apply_theme(window, persist=True):
    theme = window._v10_theme_cfg
    base_stylesheet = getattr(window, "_v10_base_stylesheet", "")
    window.setStyleSheet(_compose_stylesheet(base_stylesheet, theme))
    for key, button in window._theme_color_buttons.items():
        label = {"accent": "Primary accent", "secondary": "Secondary glow", "bg": "Canvas color"}[key]
        button.setText(f"{label} · {theme[key]}")
    orb = getattr(window, "orb", None)
    set_colors = getattr(orb, "set_theme_colors", None)
    if theme.get("sync_orb") and callable(set_colors):
        try:
            colors = [QColor(theme[key]) for key in ("bg", "accent", "secondary")]
            set_colors(
                (colors[0].redF(), colors[0].greenF(), colors[0].blueF()),
                (colors[1].redF(), colors[1].greenF(), colors[1].blueF()),
                (colors[2].redF(), colors[2].greenF(), colors[2].blueF()),
                True,
            )
        except Exception:
            # The VICE orb API remains authoritative; theme changes must not
            # interfere with rendering if an orb build lacks color overrides.
            pass
    if persist:
        _persist(window)


def _select_preset(window, name):
    preset = THEME_PRESETS.get(name)
    if not preset:
        return
    theme = normalize_theme(preset)
    theme["preset"] = name
    theme["sync_orb"] = window._v10_theme_cfg.get("sync_orb", True)
    window._v10_theme_cfg = theme
    window._theme_sync_orb.blockSignals(True)
    window._theme_sync_orb.setChecked(theme["sync_orb"])
    window._theme_sync_orb.blockSignals(False)
    _apply_theme(window)


def _apply_swatch(window, primary, secondary):
    window._v10_theme_cfg["accent"] = primary
    window._v10_theme_cfg["secondary"] = secondary
    _apply_theme(window)


def _pick_color(window, key):
    chosen = QColorDialog.getColor(QColor(window._v10_theme_cfg[key]), window, f"Choose {key} color")
    if chosen.isValid():
        window._v10_theme_cfg[key] = chosen.name().upper()
        _apply_theme(window)


def _set_sync(window, checked):
    window._v10_theme_cfg["sync_orb"] = bool(checked)
    _apply_theme(window)
