import sqlite3
import unittest
from contextlib import contextmanager
from vice.byok_budget import UsageLedger, BudgetExceeded
from vice.provider_registry import get_model_price

class ByokBudgetTests(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(":memory:")
        @contextmanager
        def context():
            try:
                yield self.conn
                self.conn.commit()
            except Exception:
                self.conn.rollback()
                raise
        self.ledger=UsageLedger(db_context=context,daily_limit_microusd=1000,monthly_limit_microusd=2000,per_request_limit_microusd=900)
        self.price=get_model_price("openai","gpt-6-luna")
    def tearDown(self): self.conn.close()
    def test_reservation_is_persisted_before_send_and_settlement_reconciles(self):
        rid,reserved=self.ledger.reserve("openai","gpt-6-luna",100,100,self.price,now=1760000000)
        row=self.conn.execute("SELECT status,reserved_microusd FROM vice_byok_usage WHERE id=?",(rid,)).fetchone()
        self.assertEqual(row[0],"reserved"); self.assertEqual(row[1],reserved)
        actual=self.ledger.settle(rid,input_tokens=80,output_tokens=40,price=self.price,provider_request_id="req_1")
        self.assertGreaterEqual(actual,0)
        row=self.conn.execute("SELECT status,actual_microusd FROM vice_byok_usage WHERE id=?",(rid,)).fetchone()
        self.assertEqual(row[0],"settled"); self.assertEqual(row[1],actual)
    def test_ambiguous_outcome_keeps_reserved_spend(self):
        rid,reserved=self.ledger.reserve("openai","gpt-6-luna",100,100,self.price,now=1760000000)
        self.ledger.settle(rid,ambiguous=True)
        row=self.conn.execute("SELECT status,actual_microusd FROM vice_byok_usage WHERE id=?",(rid,)).fetchone()
        self.assertEqual(row,("ambiguous",None))
    def test_hard_daily_limit_blocks_before_second_reservation(self):
        self.ledger.daily_limit=100
        self.ledger.per_request_limit=200
        self.ledger.reserve("openai","gpt-6-luna",100,100,self.price,now=1760000000)
        with self.assertRaises(BudgetExceeded):
            self.ledger.reserve("openai","gpt-6-luna",100,100,self.price,now=1760000000)
    def test_hard_per_request_limit_blocks_before_network(self):
        self.ledger.per_request_limit=1
        with self.assertRaises(BudgetExceeded):
            self.ledger.reserve("openai","gpt-6-luna",100,100,self.price,now=1760000000)
    def test_snapshot_reports_usage_without_prompt_content(self):
        self.ledger.reserve("openai","gpt-6-luna",100,100,self.price,now=1760000000)
        snapshot=self.ledger.snapshot(now=1760000000)
        self.assertGreater(snapshot["daily_used_microusd"],0)
        self.assertNotIn("prompt",str(snapshot).casefold())
        self.assertNotIn("content",str(snapshot).casefold())
if __name__ == "__main__": unittest.main()
