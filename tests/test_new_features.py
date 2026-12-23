import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from vice import database
from vice.memory import remember, list_memories, forget, clear_all
from vice.automation import add_reminder, due_reminders, list_reminders, cancel_reminder
from vice.plan_engine import ConstrainedPlanner
from vice.wakeword import WakeWordListener, WakeWordUnavailable

class NewFeatureTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.patch=patch("vice.database.database_path", return_value=Path(self.temp.name)/"db.sqlite")
        self.patch.start(); self.addCleanup(self.patch.stop); self.addCleanup(self.temp.cleanup)
        database.initialize()

    def test_memory_is_explicit_and_crud(self):
        mid=remember("User prefers concise explanations", "preference")
        self.assertEqual(list_memories()[0]["id"],mid)
        self.assertTrue(forget(mid)); self.assertEqual(list_memories(),[])

    def test_memory_validates_categories_and_size(self):
        with self.assertRaises(ValueError): remember("x", "secret")
        with self.assertRaises(ValueError): remember("x"*2001)

    def test_reminder_due_claim_is_one_time(self):
        due=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()
        rid=add_reminder("Test reminder",due)
        self.assertTrue(cancel_reminder(rid))
        self.assertEqual(due_reminders(datetime.now(timezone.utc)+timedelta(hours=1)),[])

    def test_reminder_due_delivery(self):
        due=(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()
        rid=add_reminder("Test reminder",due)
        claimed=due_reminders(datetime.now(timezone.utc)+timedelta(hours=1))
        self.assertEqual(claimed[0]["id"],rid)
        self.assertEqual(due_reminders(datetime.now(timezone.utc)+timedelta(hours=2)),[])
        self.assertEqual(list_reminders()[0]["status"],"delivered")

    def test_reminder_requires_timezone_and_future(self):
        with self.assertRaises(ValueError): add_reminder("x","2030-01-01T10:00:00")
        past=(datetime.now(timezone.utc)-timedelta(days=1)).isoformat()
        with self.assertRaises(ValueError): add_reminder("x",past)

    def test_wake_word_is_fixed_to_hey_vice_and_requires_model(self):
        with self.assertRaises(ValueError):
            WakeWordListener("missing-model", "computer")
        listener = WakeWordListener(Path(self.temp.name) / "missing-model", "hey vice")
        with self.assertRaises(WakeWordUnavailable):
            listener.start(lambda: None)

    def test_planner_returns_proposals_not_execution(self):
        planner=ConstrainedPlanner(); plan=planner.create("open notepad and then open calculator")
        self.assertEqual(len(plan.steps),2); self.assertTrue(plan.requires_approval)
        with self.assertRaises(ValueError): planner.create("delete all my files")
        with self.assertRaises(ValueError): planner.create("open notepad then open settings")

if __name__ == "__main__": unittest.main()
