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


if __name__ == "__main__":
    unittest.main()
