from pathlib import Path
import unittest


class MouseWheelRoutingContractTests(unittest.TestCase):
    def test_applications_and_device_drawer_route_wheel_events(self):
        source = (Path(__file__).resolve().parents[1] / "main.py").read_text(encoding="utf-8")
        self.assertIn('bind_all("<MouseWheel>", self._route_mousewheel', source)
        self.assertIn('bind_all("<Button-4>", self._route_mousewheel', source)
        self.assertIn('bind_all("<Button-5>", self._route_mousewheel', source)
        self.assertIn('("apps_canvas", "drawer_canvas")', source)

    def test_transcripts_route_wheel_events_over_nested_children(self):
        source = (Path(__file__).resolve().parents[1] / "vice" / "jarvis_ui.py").read_text(encoding="utf-8")
        self.assertIn('self.bind_all("<MouseWheel>", self._mousewheel', source)
        self.assertIn('self.bind_all("<Button-4>", self._mousewheel', source)


if __name__ == "__main__":
    unittest.main()
