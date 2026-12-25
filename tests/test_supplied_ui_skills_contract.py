from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SuppliedUISkillsIntegrationContractTests(unittest.TestCase):
    def read(self, relative):
        return (ROOT / relative).read_text(encoding="utf-8")

    def test_skills_page_exposes_real_browser_and_document_workspaces(self):
        source = self.read("vice/supplied_ui/main_window.py")
        self.assertIn("self._build_browser_workspace()", source)
        self.assertIn("self._build_document_workspace()", source)
        self.assertIn("self.browser_worker = BrowserTaskWorker(", source)
        self.assertIn("planner_client=self.ollama", source)
        self.assertIn("self.document_worker = DocumentTaskWorker(self, coordinator=self._emergency_stop_coordinator)", source)
        self.assertNotIn("Structured report export pipeline · For future use", source)
        self.assertNotIn("Headless page inspection & task runner · For future use", source)

    def test_browser_workspace_controls_real_browser_and_policy_approval(self):
        source = self.read("vice/supplied_ui/browser_ui_service.py")
        self.assertIn("from vice.browser_bridge_adapter import BrowserBridgeBrowser", source)
        self.assertIn("self.browser = BrowserBridgeBrowser(", source)
        self.assertIn("from vice.policy import PolicyBroker", source)
        for operation in (
            "propose_browser_navigate", "propose_browser_click",
            "propose_browser_type", "propose_browser_search",
            "propose_browser_select", "propose_browser_toggle",
            "propose_browser_scroll", "propose_browser_keypress",
            "propose_browser_wait", "propose_browser_history", "propose_browser_allow_domain",
            "propose_browser_close",
        ):
            self.assertIn(operation, source)
        self.assertIn("self.policy.approve", source)
        self.assertIn("self.policy.reject", source)
        self.assertIn("self.browser.cancel()", source)
        self.assertIn("class BrowserTaskWorker(QThread)", source)
        self.assertIn("self._paused_workflow", source)
        self.assertIn("def wait_for_page", self.read("vice/browser_bridge_adapter.py"))
        self.assertIn("select_allowed", self.read("browser-extension/service_worker.js"))
        self.assertIn("toggle_allowed", self.read("browser-extension/service_worker.js"))
        self.assertIn("sensitive_type_allowed", self.read("browser-extension/service_worker.js"))
        self.assertIn("submit_allowed", self.read("browser-extension/service_worker.js"))
        self.assertIn("page.submit", self.read("browser-extension/service_worker.js"))
        self.assertIn("focus_changed", self.read("browser-extension/service_worker.js"))
        self.assertIn("Object.getOwnPropertyDescriptor", self.read("browser-extension/service_worker.js"))
        extension = self.read("browser-extension/service_worker.js")
        self.assertIn("if (submitControl) throw", extension)
        self.assertIn("focused: !!focusedTab", extension)
        self.assertIn("redactText(cell.innerText || cell.textContent || \"\")", extension)
        self.assertIn("redactText(form.getAttribute", extension)
        self.assertIn("redactText(String(option.value))", extension)
        self.assertIn("selected_value: redactText(String(option.value))", extension)
        self.assertIn("[...action.searchParams.values()].some(value", extension)
        self.assertIn("redactText(option.label", extension)
        self.assertIn("document.baseURI || location.href", extension)
        self.assertIn("containsSensitiveQueryValue(value)", extension)
        self.assertIn("contains_sensitive_input(value)", self.read("vice/browser_bridge_adapter.py"))
        self.assertIn('submitter.getAttribute("formtarget")', extension)
        self.assertIn("submitter.disabled", extension)
        self.assertIn("title: sanitizeTitle(document.title, location.href)", extension)
        self.assertNotIn('title: "Private mail tab"', extension)
        ui = self.read("vice/supplied_ui/main_window.py")
        self.assertIn("self._render_browser_tabs(status.get(\"tabs\") or [])", ui)
        self.assertIn("focused_row = -1", ui)
        self.assertIn("self.browser_tabs_list.setCurrentRow(focused_row)", ui)
        self.assertIn("self.browser_tabs_list = QListWidget()", ui)
        self.assertIn("self.browser_new_tab_btn", ui)
        self.assertIn('headings = result.get("headings") or []', ui)
        self.assertIn('tables = result.get("tables") or []', ui)
        self.assertIn('forms = result.get("forms") or []', ui)
        self.assertIn("VISIBLE TABLES", ui)
        self.assertIn("destination = f\" · {element.get('href')}\"", ui)
        self.assertIn("VISIBLE FORMS (field values are not shown)", ui)
        self.assertIn('QPushButton("Reconnect Extension")', ui)
        self.assertIn("self.browser_reconnect_btn.clicked.connect(self._reconnect_browser_extension)", ui)
        self.assertIn("def _reconnect_browser_extension(self):", ui)
        self.assertIn("self._browser_poll_enabled = True", ui)
        self.assertIn('self._submit_browser("reconnect")', ui)
        self.assertIn("self._browser_poll_enabled = False", ui)
        self.assertIn("self._browser_poll_enabled = True", ui)
        self.assertIn("self.browser_status_timer.setInterval(4000)", ui)
        self.assertIn("self.browser_status_timer.timeout.connect(self._refresh_browser_status_if_idle)", ui)
        self.assertIn("if self._browser_requests or self._browser_workflow_requests:", ui)
        self.assertIn("self.browser_reconnect_btn.setEnabled(not opened)", ui)
        for wiring in (
            "self.browser_new_tab_btn.clicked.connect(self._propose_browser_new_tab)",
            "self.browser_switch_tab_btn.clicked.connect(self._switch_browser_tab)",
            "self.browser_close_tab_btn.clicked.connect(self._close_browser_tab)",
            "self.browser_sensitive_type_btn.clicked.connect(self._propose_browser_sensitive_type)",
            "self.browser_select_btn.clicked.connect(self._propose_browser_select)",
            "self.browser_toggle_btn.clicked.connect(self._propose_browser_toggle)",
            "self.browser_submit_btn.clicked.connect(self._propose_browser_submit)",
            "self.browser_wait_btn.clicked.connect(self._propose_browser_wait)",
        ):
            self.assertIn(wiring, ui)
        self.assertIn('self.browser_scroll_up_btn.clicked.connect(lambda: self._propose_browser_scroll("up"))', ui)
        self.assertIn('self.browser_scroll_down_btn.clicked.connect(lambda: self._propose_browser_scroll("down"))', ui)
        for control in (
            "browser_switch_tab_btn", "browser_close_tab_btn",
            "browser_sensitive_type_btn", "browser_select_btn",
            "browser_toggle_btn", "browser_submit_btn",
            "browser_scroll_up_btn", "browser_scroll_down_btn",
            "browser_wait_btn", "browser_tab_key_btn",
        ):
            self.assertIn(control, ui)
        self.assertIn("optional_host_permissions", self.read("browser-extension/manifest.json"))
        extension = self.read("browser-extension/service_worker.js")
        self.assertIn("lastFocusedWindow: true", extension)
        self.assertIn("focused: !!focusedTab", extension)
        self.assertIn("sanitizeTitle", extension)
        self.assertIn("MAIL_HOSTS.has", extension)
        self.assertIn('if (u.protocol !== "http:" && u.protocol !== "https:") return "";', extension)
        self.assertIn('if (protocol !== "http:" && protocol !== "https:") return "Restricted browser page";', extension)
        self.assertIn('raw_url == "about:blank"', self.read("vice/browser_bridge_adapter.py"))
        self.assertIn('entry["title"] = "Restricted tab"', self.read("vice/browser_bridge_adapter.py"))
        self.assertIn('if (MAIL_HOSTS.has(u.hostname.toLowerCase())) return u.origin + "/"', extension)
        self.assertIn(r".replace(/\b[A-Z0-9._%+-]+@", extension)
        self.assertNotIn(r".replace(/\\b[A-Z0-9._%+-]+@", extension)
        self.assertIn("title: sanitizeTitle(t.title, t.url || \"\"),", extension)
        self.assertIn("Private email content is hidden by VICE's browser privacy guard.", extension)
        self.assertIn("redactText(table.caption?.innerText", extension)
        adapter = self.read("vice/browser_bridge_adapter.py")
        self.assertIn('item.get("active") and item.get("focused")', adapter)
        self.assertIn('"tabs": tabs', adapter)
        self.assertIn('self._render_browser_tabs(status.get("tabs") or [])', self.read("vice/supplied_ui/main_window.py"))
        self.assertIn('self._submit_browser("propose_new_tab", url=url)', self.read("vice/supplied_ui/main_window.py"))
        self.assertIn('self._submit_browser("propose_switch_tab"', self.read("vice/supplied_ui/main_window.py"))
        self.assertIn('self._submit_browser("propose_close_tab"', self.read("vice/supplied_ui/main_window.py"))
        self.assertNotIn('next((item for item in tabs if item.get("active")), None)', adapter)

    def test_browser_extension_privacy_and_optional_permission_contract(self):
        extension = self.read("browser-extension/service_worker.js")
        manifest = self.read("browser-extension/manifest.json")
        options = self.read("browser-extension/options.js")
        self.assertIn('"mail.google.com", "gmail.com"', extension)
        self.assertIn("[email redacted]", extension)
        self.assertIn("[sensitive value redacted]", extension)
        self.assertIn('"windows"', manifest)
        self.assertIn("optional_host_permissions", manifest)
        self.assertIn("chrome.permissions.request", options)
        self.assertIn("chrome.permissions.remove", options)
        self.assertIn("tests/browser_extension_options.test.cjs", self.read(".github/workflows/validation.yml"))
        self.assertIn('["password", "file"].includes(type)', extension)
        self.assertIn("form.elements", extension)
        self.assertIn('input:not([type=file]):not([type=password])', extension)

    def test_browser_commands_share_chat_voice_and_native_browser_control_paths(self):
        source = self.read("vice/supplied_ui/main_window.py")
        self.assertIn('self._start_browser_workflow(text, "chat", c)', source)
        self.assertIn('self._start_browser_workflow(text, "voice", chat_obj)', source)
        self.assertIn("is_explicit_browser_app_request(text)", source)
        self.assertIn("_browser_pending_workflow_context", source)
        self.assertIn("continue the workflow automatically after approval", source)
        self.assertIn("not force_local_browser_app", source)

    def test_document_workspace_uses_existing_policy_reader_and_citation_validator(self):
        source = self.read("vice/supplied_ui/document_ui_service.py")
        self.assertIn("self.policy.propose_read_file", source)
        self.assertIn("execute_approved(approved)", source)
        self.assertIn("validate_document_citations", source)
        self.assertIn("OllamaManager()", source)
        self.assertIn("class DocumentTaskWorker(QThread)", source)

    def test_pdf_export_is_a_real_optional_document_service(self):
        source = self.read("vice/documents.py")
        self.assertIn("def export_document_pdf(", source)
        self.assertIn("from fpdf import FPDF", source)
        self.assertIn("os.O_EXCL", source)
        self.assertNotIn("reportlab", source.lower())
        self.assertNotIn("Pillow", source)
        requirements = self.read("document-requirements.txt")
        self.assertIn("PySide6==6.10.3", requirements)
        self.assertIn("fonttools", requirements.lower())
        self.assertIn("uharfbuzz", requirements.lower())
        self.assertNotIn("reportlab", requirements.lower())
        self.assertNotIn("pillow", requirements.lower())
        pdf_requirements = self.read("pdf-requirements.txt")
        active_pdf_requirements = "\\n".join(
            line for line in pdf_requirements.splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        )
        self.assertIn("fpdf2==2.9.0", active_pdf_requirements)
        self.assertIn("--no-deps", pdf_requirements)
        self.assertNotIn("pillow", active_pdf_requirements.lower())
        installer = self.read("install_document_extras.bat")
        self.assertIn("searchable PDF export support", installer)


if __name__ == "__main__":
    unittest.main()
