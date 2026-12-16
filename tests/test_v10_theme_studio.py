import unittest

from vice.v10_theme_studio import ACCENT_SWATCHES, THEME_PRESETS, _compose_stylesheet, _theme_stylesheet, normalize_theme


class V10ThemeStudioTests(unittest.TestCase):
    def test_all_supplied_theme_presets_are_present(self):
        self.assertEqual(
            list(THEME_PRESETS),
            [
                "Liquid Obsidian", "Midnight Sapphire", "Emerald Carbon",
                "Amber Noir", "Pearl Daylight", "Warm Alabaster",
            ],
        )

    def test_all_supplied_accent_swatches_are_present(self):
        self.assertEqual(len(ACCENT_SWATCHES), 6)
        self.assertEqual(ACCENT_SWATCHES[0], ("Cyber Cyan", "#00E5FF", "#7C4DFF"))

    def test_saved_custom_colors_and_orb_sync_are_preserved(self):
        theme = normalize_theme({
            "preset": "Midnight Sapphire",
            "bg": "#101010",
            "accent": "#ABCDEF",
            "secondary": "#123456",
            "sync_orb": False,
        })
        self.assertEqual(theme["preset"], "Midnight Sapphire")
        self.assertEqual(theme["bg"], "#101010")
        self.assertEqual(theme["accent"], "#ABCDEF")
        self.assertEqual(theme["secondary"], "#123456")
        self.assertFalse(theme["sync_orb"])

    def test_invalid_custom_color_falls_back_to_selected_preset(self):
        theme = normalize_theme({"preset": "Emerald Carbon", "accent": "not-a-color"})
        self.assertEqual(theme["accent"], THEME_PRESETS["Emerald Carbon"]["accent"])

    def test_theme_layer_preserves_the_existing_v10_component_styles(self):
        theme = normalize_theme({"preset": "Midnight Sapphire"})
        base = "QLabel#V10Title { font-size:19pt; font-weight:700; }"
        stylesheet = _compose_stylesheet(base, theme)
        self.assertIn(base, stylesheet)
        self.assertIn(theme["accent"], stylesheet)
        self.assertIn(theme["secondary"], stylesheet)

    def test_stylesheet_uses_the_selected_palette(self):
        theme = normalize_theme({"preset": "Amber Noir"})
        stylesheet = _theme_stylesheet(theme)
        self.assertIn(theme["bg"], stylesheet)
        self.assertIn(theme["accent"], stylesheet)
        self.assertIn(theme["secondary"], stylesheet)
        self.assertIn("QFrame#V10Card", stylesheet)


if __name__ == "__main__":
    unittest.main()
