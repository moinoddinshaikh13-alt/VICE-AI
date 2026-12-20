import unittest
from unittest.mock import patch

from vice.supplied_ui.vice_backend import OllamaManager


class CanonicalPersonalizationTests(unittest.TestCase):
    def test_shared_prompt_reads_style_and_instructions_from_canonical_key(self):
        manager = OllamaManager.__new__(OllamaManager)
        manager.config = {}
        config = {
            "system_prompt": "Base prompt",
            "vice_ui_personalization": {
                "style": "friendly",
                "instructions": "Explain using examples",
            },
        }
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=config):
            prompt = manager._system_prompt()
        self.assertIn("warm, approachable tone", prompt)
        self.assertIn("Explain using examples", prompt)
        self.assertNotIn('"response_style"', prompt)

    def test_pyside6_preference_screen_uses_canonical_preference_key(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "vice/pyside6_v10.py").read_text(encoding="utf-8")
        self.assertIn('self.config.get("vice_ui_personalization", {})', source)
        self.assertIn('"vice_ui_personalization": preferences', source)
        self.assertNotIn('"response_style": self.response_style_box.currentText()', source)
        self.assertNotIn('"custom_instructions": self.custom_instructions_edit', source)


    def test_selected_response_language_is_applied_to_local_prompt(self):
        manager = OllamaManager.__new__(OllamaManager)
        manager.config = {}
        config = {
            "system_prompt": "Base prompt",
            "vice_ui_personalization": {"response_language": "marathi"},
        }
        with patch("vice.supplied_ui.vice_backend.load_config", return_value=config):
            prompt = manager._system_prompt()
        self.assertIn("Respond in Marathi by default", prompt)
        self.assertIn("including spoken replies", prompt)

    def test_mode_bar_uses_inline_hidpi_duotone_svg_icons(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        self.assertIn("from PySide6.QtSvg import QSvgRenderer", source)
        self.assertIn("def render_mode_svg_icon(svg: str, primary_hex: str) -> QIcon:", source)
        self.assertIn("pixmap.setDevicePixelRatio(dpr)", source)
        self.assertIn("pixmap.fill(Qt.GlobalColor.transparent)", source)
        self.assertIn("MODE_ICON_ACTIVE = \"#00E5FF\"", source)
        self.assertIn("MODE_ICON_INACTIVE = \"#9AA9B8\"", source)
        for mode in ("standard", "gaming", "work", "study", "coding", "relax"):
            self.assertIn(f'    "{mode}": """<svg', source)
        self.assertIn("btn.setIcon(mode_icon_for_state(mid, is_active))", source)
    def test_current_personalization_ui_exposes_voice_controls(self):
        from pathlib import Path
        source = (Path(__file__).resolve().parents[1] / "vice/supplied_ui/main_window.py").read_text(encoding="utf-8")
        for control in (
            "Response & spoken language",
            "voice_language_combo",
            "voice_profile_combo",
            "voice_accent_combo",
            "voice_gender_combo",
            "voice_style_combo",
            "rate_slider",
            "voice_volume_slider",
            "_preview_selected_voice",
            "_install_selected_voice",
            "_start_background_job(",
        ):
            self.assertIn(control, source)


if __name__ == "__main__":
    unittest.main()
