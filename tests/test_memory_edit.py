import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database
from vice.memory import remember, list_memories, update_memory, forget


class MemoryEditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "memory.db"
        self.patch = patch("vice.database.database_path", return_value=self.path)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.addCleanup(self.temp.cleanup)
        database.initialize()

    def test_updates_memory_content_without_duplicate(self):
        memory_id = remember("Old project note", "project")
        self.assertTrue(update_memory(memory_id, "Corrected project note"))
        items = list_memories()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["content"], "Corrected project note")
        self.assertEqual(items[0]["category"], "project")

    def test_updates_memory_category_and_content(self):
        memory_id = remember("Old note", "note")
        self.assertTrue(update_memory(memory_id, "New preference", "preference"))
        item = list_memories()[0]
        self.assertEqual(item["category"], "preference")
        self.assertEqual(item["content"], "New preference")

    def test_invalid_content_or_category_does_not_change_memory(self):
        memory_id = remember("Keep this", "note")
        with self.assertRaises(ValueError):
            update_memory(memory_id, "")
        with self.assertRaises(ValueError):
            update_memory(memory_id, "Changed", "secret")
        self.assertEqual(list_memories()[0]["content"], "Keep this")

    def test_unknown_memory_id_returns_false(self):
        self.assertFalse(update_memory(999, "No record"))

    def test_delete_after_edit_still_works(self):
        memory_id = remember("Original", "note")
        self.assertTrue(update_memory(memory_id, "Edited"))
        self.assertTrue(forget(memory_id))
        self.assertEqual(list_memories(), [])


if __name__ == "__main__":
    unittest.main()
