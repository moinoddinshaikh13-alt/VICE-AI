import unittest
from unittest.mock import patch

from vice.browser_bridge_adapter import BrowserBridgeBrowser
from vice.browser_automation import BrowserAutomationError


class FakeBridge:
    def __init__(self):
        self.tabs = [{"id": 1, "title": "Existing", "url": "https://example.com/",
                      "active": True, "focused": True, "windowId": 1}]
        self.last_command = None
        self.calls = []
        self.closed = False
        self.connected = True
        self.port = 47831
        self.submit_url = "https://example.com/thanks"
        self.click_url = "https://example.com/docs"

    def start(self):
        return self

    def status(self):
        return {"connected": self.connected, "port": 47831}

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
                   "active": True, "focused": True, "windowId": 1}
            for item in self.tabs:
                item["active"] = False
            self.tabs.append(tab)
            return {"tabId": 2, "url": tab["url"], "title": tab["title"]}
        if operation == "tabs.activate":
            tab = next(item for item in self.tabs if item["id"] == p["tabId"])
            target_window = tab["windowId"]
            for item in self.tabs:
                if item["windowId"] == target_window:
                    item["active"] = item["id"] == p["tabId"]
                item["focused"] = item["windowId"] == target_window
            return {"tabId": tab["id"], "url": tab["url"], "activated": True}
        if operation == "tabs.close":
            self.tabs = [item for item in self.tabs if item["id"] != p["tabId"]]
            return {"tabId": p["tabId"], "closed": True}
        if operation == "page.inspect":
            return {
                "url": "https://example.com/", "title": "Example",
                "text": "Visible text",
                "headings": [{"level": 1, "text": "Example heading"}],
                "tables": [{"caption": "Data", "rows": [["A", "B"]]}],
                "forms": [{"label": "Search", "method": "get", "fields": []}],
                "elements": [{
                    "id": "v1", "tag": "a", "label": "Docs",
                    "href": "https://example.com/docs", "click_allowed": True,
                    "type_allowed": False, "search_allowed": False,
                }, {
                    "id": "v2", "tag": "select", "label": "Country",
                    "href": "", "click_allowed": False, "type_allowed": False,
                    "search_allowed": False, "select_allowed": True,
                    "toggle_allowed": False, "options": [
                        {"label": "India", "value": "IN", "disabled": False, "selected": False},
                        {"label": "Other", "value": "OT", "disabled": True, "selected": False},
                    ],
                }, {
                    "id": "v4", "tag": "input", "type": "email", "label": "Email address",
                    "href": "", "click_allowed": False, "type_allowed": False,
                    "sensitive_type_allowed": True, "search_allowed": False,
                    "select_allowed": False, "toggle_allowed": False,
                }, {
                    "id": "v7", "tag": "input", "type": "text", "label": "Search term",
                    "href": "", "click_allowed": False, "type_allowed": True,
                    "search_allowed": False, "select_allowed": False,
                    "toggle_allowed": False,
                }, {
                    "id": "v6", "tag": "button", "type": "submit", "label": "Submit application",
                    "href": "", "click_allowed": True, "requires_approval": True,
                    "submit_allowed": True, "form_action": "https://example.com/form",
                    "form_method": "post",
                }, {
                    "id": "v3", "tag": "input", "type": "checkbox", "label": "Dark mode",
                    "href": "", "click_allowed": False, "type_allowed": False,
                    "search_allowed": False, "select_allowed": False,
                    "toggle_allowed": True, "checked": False,
                }],
            }
        if operation == "page.click":
            return {"tabId": p["tabId"], "url": self.click_url,
                    "title": "Docs", "href": "https://example.com/docs",
                    "navigation_observed": True, "clicked": True}
        if operation == "page.select":
            return {"selected": True, "selected_label": "India", "selected_value": "IN"}
        if operation == "page.toggle":
            return {"checked": p["checked"], "toggled": True}
        if operation == "page.type_sensitive":
            return {"entered": True, "sensitive_field": True}
        if operation == "page.submit":
            return {"submission_attempted": True, "navigation_observed": True,
                    "url": self.submit_url, "title": "Thanks",
                    "form_method": "post"}
        if operation == "page.scroll":
            return {"scroll_y": 900, "scroll_height": 2400}
        if operation == "page.keypress":
            return {"key_pressed": p["key"], "focus_changed": p["key"] == "Tab",
                    "interaction_verified": p["key"] == "Tab"}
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

    def test_disconnect_clears_stale_tab_and_element_inventory(self):
        self.browser.inspect()
        self.assertIsNotNone(self.browser.describe_element("v1"))
        self.fake.connected = False
        status = self.browser.status()
        self.assertFalse(status["bridge_connected"])
        self.assertEqual(status["tabs"], [])
        self.assertEqual(status["url"], "")
        self.assertIsNone(self.browser.describe_element("v1"))

    def test_status_includes_current_browser_tabs_for_workspace(self):
        status = self.browser.status()
        self.assertEqual(len(status["tabs"]), 1)
        self.assertEqual(status["tabs"][0]["id"], 1)
        self.assertTrue(status["tabs"][0]["focused"])
        self.assertEqual(status["url"], "https://example.com/")

    def test_navigation_rejects_personal_data_in_generic_query_values(self):
        for url in (
            "https://example.com/search?q=person@example.com",
            "https://example.com/lookup?ref=4111111111111111",
            "https://example.com/contact?phone=+14155550123",
        ):
            with self.subTest(url=url):
                with self.assertRaises(BrowserAutomationError):
                    self.browser._validate_navigation_url(url)
        self.assertEqual(
            self.browser._validate_navigation_url("https://example.com/search?q=Manchester+United"),
            "https://example.com/search?q=Manchester+United",
        )

    def test_new_tab_is_created_in_connected_browser_and_marked_as_vice_owned(self):
        result = self.browser.open_new_tab("https://www.youtube.com/")
        self.assertEqual(result["tab_id"], 2)
        self.assertTrue(self.browser.is_vice_created_tab(2))
        self.assertEqual(self.fake.last_command[0], "tabs.create")

    def test_active_tab_is_selected_from_the_last_focused_window(self):
        self.fake.tabs = [
            {"id": 1, "title": "Window One", "url": "https://one.example/",
             "active": True, "focused": False, "windowId": 1},
            {"id": 2, "title": "Focused Window", "url": "https://two.example/",
             "active": True, "focused": True, "windowId": 2},
        ]
        active = self.browser._active_tab()
        self.assertEqual(active["id"], 2)
        self.assertEqual(self.browser.current_url, "https://two.example/")

    def test_external_tab_switch_invalidates_old_page_element_ids(self):
        self.browser.inspect()
        self.assertIsNotNone(self.browser.describe_element("v1"))
        self.fake.tabs = [
            {"id": 2, "title": "Other page", "url": "https://other.example/",
             "active": True, "focused": True, "windowId": 2},
        ]
        self.browser._active_tab()
        self.assertIsNone(self.browser.describe_element("v1"))
        self.assertEqual(self.browser.current_url, "https://other.example/")

    def test_external_navigation_invalidates_old_page_element_ids(self):
        self.browser.inspect()
        self.assertIsNotNone(self.browser.describe_element("v1"))
        self.fake.tabs[0]["url"] = "https://changed.example/"
        self.browser._active_tab()
        self.assertIsNone(self.browser.describe_element("v1"))
        self.assertEqual(self.browser.current_url, "https://changed.example/")

    def test_no_focused_window_tab_fails_closed_without_falling_back(self):
        self.fake.tabs = [
            {"id": 1, "title": "Other Window", "url": "https://one.example/",
             "active": True, "focused": False, "windowId": 1},
        ]
        active = self.browser._active_tab()
        self.assertIsNone(active)
        self.assertIsNone(self.browser._active_tab_id)
        self.assertEqual(self.browser.current_url, "")

    def test_all_element_interactions_reject_inventory_after_user_switches_tabs(self):
        operations = [
            (self.browser.type_text, ("v7", "Search term", "hello")),
            (self.browser.type_sensitive_text, ("v4", "Email address", "person@example.com")),
            (self.browser.search, ("v7", "Search term", "hello")),
            (self.browser.submit_form, ("v6", "Submit application")),
            (self.browser.select_option, ("v2", "Country", "India")),
            (self.browser.toggle_control, ("v3", "Dark mode", True)),
        ]
        page_operations = {
            "page.type", "page.type_sensitive", "page.search", "page.submit",
            "page.select", "page.toggle",
        }
        for method, args in operations:
            with self.subTest(method=method.__name__):
                self.fake.tabs = [{
                    "id": 1, "title": "Original", "url": "https://example.com/",
                    "active": True, "focused": True, "windowId": 1,
                }]
                self.browser.inspect()
                self.fake.tabs = [
                    {"id": 1, "title": "Original", "url": "https://example.com/",
                     "active": False, "focused": False, "windowId": 1},
                    {"id": 3, "title": "User selected", "url": "https://other.example/",
                     "active": True, "focused": True, "windowId": 2},
                ]
                before = len(self.fake.calls)
                with self.assertRaises(Exception):
                    method(*args)
                new_calls = self.fake.calls[before:]
                self.assertFalse(any(operation in page_operations for operation, _ in new_calls))

    def test_switch_tab_uses_existing_browser_tab(self):
        result = self.browser.switch_tab(1)
        self.assertTrue(result["destination_verified"])
        self.assertTrue(any(operation == "tabs.activate" for operation, _ in self.fake.calls))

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
        self.assertEqual(snapshot["headings"][0]["text"], "Example heading")
        self.assertEqual(snapshot["tables"][0]["caption"], "Data")
        self.assertEqual(snapshot["forms"][0]["label"], "Search")
        self.assertEqual(snapshot["tabs"][0]["id"], 1)

    def test_external_link_redirect_is_reported_for_domain_approval(self):
        self.browser.inspect()
        self.browser.allow_domain("example.com")
        self.fake.click_url = "https://outside.example.net/docs"
        result = self.browser.click("v1", "Docs", "https://example.com/docs")
        self.assertFalse(result["destination_verified"])
        self.assertEqual(result["external_redirect_host"], "outside.example.net")

    def test_external_form_redirect_is_reported_for_domain_approval(self):
        self.browser.inspect()
        self.fake.submit_url = "https://payments.example.net/checkout"
        result = self.browser.submit_form("v6", "Submit application")
        self.assertTrue(result["submission_attempted"])
        self.assertEqual(result["external_redirect_host"], "payments.example.net")
        self.assertFalse(result["destination_verified"])

    def test_safe_text_entry_returns_non_submission_verification(self):
        self.browser.inspect()
        result = self.browser.type_text("v7", "Search term", "wallpaper")
        self.assertTrue(result["entered"])
        self.assertTrue(result["interaction_verified"])
        self.assertFalse(result["submitted"])
        self.assertEqual(self.fake.last_command[0], "page.type")

    def test_form_submission_requires_an_inspected_eligible_submit_control(self):
        self.browser.inspect()
        result = self.browser.submit_form("v6", "Submit application")
        self.assertTrue(result["submission_attempted"])
        self.assertEqual(result["form_method"], "post")
        self.assertEqual(self.fake.last_command[0], "page.submit")

    def test_sensitive_contact_field_requires_explicit_adapter_path(self):
        self.browser.inspect()
        result = self.browser.type_sensitive_text("v4", "Email address", "user@example.com")
        self.assertTrue(result["sensitive_field"])
        self.assertTrue(result["interaction_verified"])
        self.assertEqual(self.fake.last_command[0], "page.type_sensitive")

    def test_dropdown_selection_uses_inspected_option(self):
        self.browser.inspect()
        result = self.browser.select_option("v2", "Country", "India")
        self.assertTrue(result["selected"])
        self.assertEqual(result["selected_value"], "IN")
        self.assertEqual(self.fake.last_command[0], "page.select")

    def test_checkbox_toggle_uses_inspected_control(self):
        self.browser.inspect()
        result = self.browser.toggle_control("v3", "Dark mode", True)
        self.assertTrue(result["checked"])
        self.assertEqual(self.fake.last_command[0], "page.toggle")

    def test_scroll_is_bounded_and_returns_position(self):
        result = self.browser.scroll("down", 5000)
        self.assertEqual(result["scroll_y"], 900)
        self.assertEqual(self.fake.last_command[0], "page.scroll")
        self.assertEqual(self.fake.last_command[1]["amount"], 1200)

    def test_keyboard_navigation_rejects_submission_keys(self):
        result = self.browser.press_key("Tab")
        self.assertEqual(result["key_pressed"], "Tab")
        self.assertTrue(result["interaction_verified"])
        self.assertTrue(result["focus_changed"])
        with self.assertRaisesRegex(Exception, "not permitted"):
            self.browser.press_key("Enter")

    def test_switching_to_private_tab_never_returns_its_private_url(self):
        self.fake.tabs = [
            {"id": 1, "title": "Public", "url": "https://example.com/",
             "active": True, "windowId": 1},
            {"id": 2, "title": "Router", "url": "http://192.168.1.1/",
             "active": False, "windowId": 1},
        ]
        self.url_patch.stop()
        def public_only(value):
            if "192.168." in value:
                raise ValueError("private address")
            return value
        self.url_patch = patch(
            "vice.browser_bridge_adapter.validate_public_url",
            side_effect=public_only,
        )
        self.url_patch.start()
        self.addCleanup(self.url_patch.stop)
        result = self.browser.switch_tab(2)
        self.assertEqual(result["url"], "")
        self.assertTrue(result["restricted"])
        self.assertTrue(result["destination_verified"])

    def test_private_network_tabs_are_not_inspected_or_exposed_to_planner(self):
        self.fake.tabs = [{
            "id": 1, "title": "Router Admin", "url": "http://192.168.1.1/",
            "active": True, "focused": True, "windowId": 1,
        }]
        self.url_patch.stop()
        self.url_patch = patch(
            "vice.browser_bridge_adapter.validate_public_url",
            side_effect=ValueError("private address"),
        )
        self.url_patch.start()
        self.addCleanup(self.url_patch.stop)
        snapshot = self.browser.inspect()
        self.assertEqual(snapshot["url"], "")
        self.assertEqual(snapshot["elements"], [])
        self.assertIn("private or local-network", snapshot["text"])
        self.assertEqual(snapshot["tabs"][0]["url"], "")
        self.assertTrue(snapshot["tabs"][0]["restricted"])
        self.assertEqual(snapshot["tabs"][0]["title"], "Restricted tab")
        self.assertFalse(any(operation == "page.inspect" for operation, _ in self.fake.calls))

    def test_local_file_tab_path_and_title_are_hidden_from_planner(self):
        self.fake.tabs = [{
            "id": 3, "title": "tax-return.pdf",
            "url": "file:///C:/Users/Person/Documents/tax-return.pdf",
            "active": True, "focused": True, "windowId": 1,
        }]
        snapshot = self.browser.inspect()
        self.assertEqual(snapshot["url"], "")
        self.assertEqual(snapshot["title"], "Restricted tab")
        self.assertNotIn("tax-return", str(snapshot))
        self.assertFalse(any(operation == "page.inspect" for operation, _ in self.fake.calls))

    def test_active_blank_tab_is_not_replaced_by_an_unrelated_existing_tab(self):
        self.fake.tabs = [
            {"id": 1, "title": "New Tab", "url": "about:blank",
             "active": True, "focused": True, "windowId": 1},
            {"id": 2, "title": "Existing", "url": "https://example.com/",
             "active": False, "windowId": 1},
        ]
        snapshot = self.browser.inspect()
        self.assertEqual(snapshot["url"], "about:blank")
        self.assertEqual(snapshot["title"], "Blank tab")
        self.assertEqual(snapshot["elements"], [])
        self.assertFalse(any(operation == "page.inspect" for operation, _ in self.fake.calls))

    def test_geolocation_is_only_reported_when_browser_confirms_it(self):
        result = self.browser.geolocate()
        self.assertTrue(result["location_verified"])
        self.assertAlmostEqual(result["latitude"], 18.52)
        self.assertAlmostEqual(result["longitude"], 73.85)


if __name__ == "__main__":
    unittest.main()
