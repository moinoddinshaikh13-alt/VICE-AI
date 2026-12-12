import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from vice import database


class GFGScheduleDatabaseTests(unittest.TestCase):
    def test_initialize_creates_additive_gfg_schedule_table(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "vice.db"
            with patch("vice.database.database_path", return_value=target), \
                 patch("vice.database.database_encryption_enabled", return_value=False):
                database.initialize()
            db = sqlite3.connect(target)
            try:
                columns = {
                    row[1] for row in db.execute("PRAGMA table_info(gfg_class_schedules)")
                }
                self.assertTrue({
                    "id", "instance_id", "course_name", "class_title",
                    "scheduled_start_utc", "display_offset", "status",
                    "enabled", "workflow_run_id", "created_at", "updated_at",
                }.issubset(columns))
                indexes = [
                    row[1] for row in db.execute("PRAGMA index_list(gfg_class_schedules)")
                ]
                indexed_columns = {
                    info[2]
                    for index_name in indexes
                    for info in db.execute(f"PRAGMA index_info('{index_name}')")
                }
                self.assertIn("instance_id", indexed_columns)
                self.assertEqual(
                    db.execute("PRAGMA integrity_check").fetchone()[0], "ok"
                )
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
