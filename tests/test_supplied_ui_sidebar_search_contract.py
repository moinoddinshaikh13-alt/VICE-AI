from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "vice" / "supplied_ui" / "main_window.py"


class SuppliedUISidebarSearchContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SOURCE.read_text(encoding="utf-8")

    def test_recent_chats_are_grouped_in_a_distinct_panel(self):
        self.assertIn('self.recent_panel = QFrame()', self.source)
        self.assertIn('self.recent_panel.setObjectName("RecentChatsPanel")', self.source)
        self.assertIn('QFrame#RecentChatsPanel', self.source)
        self.assertIn('recent_panel_lay.addLayout(recent_header)', self.source)

    def test_search_is_aligned_with_recent_heading_and_clears_natively(self):
        sidebar = self.source.split('self.recent_panel = QFrame()', 1)[1].split(
            'nav_lay.addWidget(self.chats_submenu)', 1
        )[0]
        self.assertLess(sidebar.index('recent_header.addWidget(sub_hdr)'), sidebar.index('recent_header.addWidget(self.recent_search)'))
        self.assertIn('self.recent_search.setClearButtonEnabled(True)', sidebar)
        self.assertIn('self.recent_search.textChanged.connect(self._filter_recent_chats)', sidebar)

    def test_filter_is_case_insensitive_and_only_hides_nonmatching_rows(self):
        method = self.source.split('    def _filter_recent_chats(self, query: str):', 1)[1].split(
            '    def _update_recent_chats_empty_state', 1
        )[0]
        self.assertIn('.strip().casefold()', method)
        self.assertIn('needle in title', method)
        self.assertIn('item.setHidden(not matches)', method)
        self.assertNotIn('rename_chat(', method)
        self.assertNotIn('delete_chat(', method)

    def test_filter_preserves_active_conversation_identity_and_restores_selection(self):
        method = self.source.split('    def _filter_recent_chats(self, query: str):', 1)[1].split(
            '    def _update_recent_chats_empty_state', 1
        )[0]
        self.assertIn('item.data(Qt.ItemDataRole.UserRole) == self.active_chat_id', method)
        self.assertIn('self.recent_list.setCurrentItem(active_item)', method)
        self.assertIn('Keep the active conversation ID even when its row is filtered out.', method)

    def test_empty_and_no_results_states_are_distinct(self):
        method = self.source.split('    def _update_recent_chats_empty_state', 1)[1].split(
            '    def _show_chat_context_menu', 1
        )[0]
        self.assertIn('No recent chats', method)
        self.assertIn('No chats match your search', method)
        self.assertIn('self.recent_list.hide()', method)
        self.assertIn('self.recent_list.show()', method)

    def test_recent_list_has_its_own_bounded_scroll_area(self):
        sidebar = self.source.split('self.recent_panel = QFrame()', 1)[1].split(
            'nav_lay.addWidget(self.chats_submenu)', 1
        )[0]
        self.assertIn('self.recent_list.setMaximumHeight(220)', sidebar)
        self.assertIn('QListWidget.ScrollMode.ScrollPerPixel', sidebar)
        self.assertIn('Qt.ScrollBarPolicy.ScrollBarAsNeeded', sidebar)
        self.assertIn('Qt.ScrollBarPolicy.ScrollBarAlwaysOff', sidebar)

    def test_sidebar_rows_use_consistent_navigation_height(self):
        sidebar = self.source.split('self.chats_submenu = QWidget()', 1)[1].split(
            'nav_lay.addWidget(self.chats_submenu)', 1
        )[0]
        self.assertIn('self.new_chat_btn.setObjectName("NavBtn")', sidebar)
        self.assertIn('self.new_chat_btn.setFixedHeight(42)', sidebar)
        self.assertIn('item.setSizeHint(QSize(0, 42))', self.source)

    def test_new_chat_clears_search_and_existing_lifecycle_methods_remain(self):
        create = self.source.split('    def _create_new_chat(self):', 1)[1].split(
            '    def _rename_active_chat', 1
        )[0]
        self.assertIn('self.recent_search.clear()', create)
        self.assertIn('new_id = create_chat()', create)
        self.assertIn('self._render_recent_chats()', create)
        self.assertIn('def _rename_active_chat(self):', self.source)
        self.assertIn('def _delete_active_chat(self):', self.source)
        self.assertIn('def _load_active_chat(self):', self.source)

    def test_render_reapplies_filter_after_chat_list_rebuild(self):
        method = self.source.split('    def _render_recent_chats(self):', 1)[1].split(
            '    def _filter_recent_chats', 1
        )[0]
        self.assertIn('self.recent_search.text()', method)
        self.assertIn('self._filter_recent_chats(query)', method)


if __name__ == "__main__":
    unittest.main()
