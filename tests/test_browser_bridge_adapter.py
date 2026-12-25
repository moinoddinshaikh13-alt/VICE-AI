import unittest
from unittest.mock import patch

from vice.browser_bridge_adapter import BrowserBridgeBrowser


class FakeBridge:
    def __init__(self):
        self.tabs = [{"id": 1, "title": "Existing", "url": "https://example.com/",
                      "active": True, "windowId": 1}]
        self.last_command = None
        self.calls = []
        self.closed = False
        self.port = 47831

    def start(self):
        return self

    def status(self):
        return {"connected": True, "port": 47831}

    @property
    def token(self):
        return "x" * 48

    def execute(self, operation, **params):
        self.last_command = (operation, params)
        self.calls.append((operation, params))
        p = params
        if operation == "tabs.list":
            return {"tabs": [dict(item) for item in self.tabs]}
        if operation == "tabs.create":
            tab = {"id": 2, "title": "Created", "url": p.get("url", "about:blank"),
                   "active": True, "windowId": 1}
            for item in self.tabs:
                item["active"] = False
            self.tabs.append(tab)
            return {"tabId": 2, "url": tab["url"], "title": tab["title"]}
        if operation == "tabs.activate":
            for item in self.tabs:
                item["active"] = item["id"] == p["tabId"]
            tab = next(item for item in self.tabs if item["id"] == p["tabId"])
            return {"tabId": tab["id"], "url": tab["url"], "activated": True}
        if operation == "tabs.close":
            self.tabs = [item for item in self.tabs if item["id"] != p["tabId"]]
            return {"tabId": p["tabId"], "closed": True}
        if operation == "page.inspect":
            return {
                "url": "https://example.com/", "title": "Example",
                "text": "Visible text",
                "elements": [{
                    "id": "v1", "tag": "a", "label": "Docs",
                    "href": "https://example.com/docs", "click_allowed": True,
                    "type_allowed": False, "search_allowed": False,
                }],
            }
        if operation == "page.click":
            return {"tabId": p["tabId"], "url": "https://example.com/docs",
                    "title": "Docs", "href": "https://example.com/docs"}
        if operation == "page.geolocate":
            return {"latitude": 18.52, "longitude": 73.85,
                    "accuracy_meters": 25, "location_verified": True}
        return {}

    def shutdown(self):
        self.closed = True


class BrowserBridgeAdapterTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeBridge()
        self.bridge_patch = patch("vice.browser_bridge_adapter.BrowserBridgeServer", return_value=self.fake)
        self.url_patch = patch("vice.browser_bridge_adapter.validate_public_url", side_effect=lambda value: value)
        self.bridge_patch.start()
        self.url_patch.start()
        self.addCleanup(self.url_patch.stop)
        self.addCleanup(self.bridge_patch.stop)
        self.browser = BrowserBridgeBrowser()

    def tearDown(self):
        self.browser.shutdown()

    def test_status_identifies_real_browser_and_never_claims_separate_profile(self):
        status = self.browser.status()
        self.assertEqual(status["browser_mode"], "real_browser")
        self.assertTrue(status["bridge_connected"])
        self.assertFalse(status["persistent"])

    def test_new_tab_is_created_in_connected_browser_and_marked_as_vice_owned(self):
        result = self.browser.open_new_tab("https://www.youtube.com/")
        self.assertEqual(result["tab_id"], 2)
        self.assertTrue(self.browser.is_vice_created_tab(2))
        self.assertEqual(self.fake.last_command[0], "tabs.create")

    def test_switch_tab_uses_existing_browser_tab(self):
        result = self.browser.switch_tab(1)
        self.assertTrue(result["destination_verified"])
        self.assertEqual(self.fake.last_command[0], "tabs.activate")

    def test_close_tab_targets_exact_tab_id(self):
        self.browser.open_new_tab("https://www.youtube.com/")
        result = self.browser.close_tab(2)
        self.assertTrue(result["closed"])
        self.assertFalse(self.browser.is_vice_created_tab(2))
        self.assertTrue(any(
            operation == "tabs.close" and params.get("tabId") == 2
            for operation, params in self.fake.calls
        ))

    def test_inspection_returns_live_page_content_and_tab_inventory(self):
        snapshot = self.browser.inspect()
        self.assertEqual(snapshot["text"], "Visible text")
        self.assertEqual(snapshot["elements"][0]["id"], "v1")
        self.assertEqual(snapshot["tabs"][0]["id"], 1)

    def test_geolocation_is_only_reported_when_browser_confirms_it(self):
        result = self.browser.geolocate()
        self.assertTrue(result["location_verified"])
        self.assertAlmostEqual(result["latitude"], 18.52)
        self.assertAlmostEqual(result["longitude"], 73.85)


if __name__ == "__main__":
    unittest.main()
