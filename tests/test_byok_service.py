import sqlite3
import unittest
from contextlib import contextmanager
from vice.byok_service import BYOKService, BYOKDisabled
from vice.byok_budget import UsageLedger

class FakeVault:
    def __init__(self): self.reads=0
    def read(self,provider): self.reads+=1; return "fake-key"

class ByokServiceTests(unittest.TestCase):
    def setUp(self):
        self.conn=sqlite3.connect(":memory:")
        @contextmanager
        def context(): yield self.conn
        self.ledger=UsageLedger(db_context=context,daily_limit_microusd=1_000_000,monthly_limit_microusd=2_000_000,per_request_limit_microusd=100_000)
        self.vault=FakeVault()
        self.config={"byok_enabled":True,"byok_provider_id":"openai","byok_model_id":"gpt-6-luna"}
        self.calls=[]
        def adapter(**kwargs):
            self.calls.append(kwargs)
            return {"text":"Cloud answer","input_tokens":10,"output_tokens":5,"request_id":"req1"}
        self.service=BYOKService(config_loader=lambda:self.config,vault=self.vault,ledger=self.ledger,adapter=adapter)
    def tearDown(self): self.conn.close()
    def test_disabled_feature_never_reads_key_or_calls_adapter(self):
        self.config["byok_enabled"]=False
        with self.assertRaises(BYOKDisabled):
            self.service.preview([{"role":"user","content":"hello"}])
        self.assertEqual(self.vault.reads,0); self.assertEqual(self.calls,[])
    def test_individual_consent_required_and_success_settles_ledger(self):
        preview=self.service.preview([{"role":"user","content":"hello"}])
        with self.assertRaises(PermissionError):
            self.service.send(preview,explicit_consent=False)
        result=self.service.send(preview,explicit_consent=True)
        self.assertEqual(result["text"],"Cloud answer")
        self.assertEqual(len(self.calls),1)
        self.assertEqual(self.vault.reads,1)
        self.assertEqual(self.ledger.snapshot()["entries"][0]["status"],"settled")
        rows=self.conn.execute("SELECT * FROM vice_byok_usage").fetchall()
        self.assertNotIn("fake-key",repr(rows))
        self.assertNotIn("hello",repr(rows))
        self.assertNotIn("fake-key",repr(self.config))
    def test_changed_payload_cannot_reuse_preview_receipt(self):
        preview=self.service.preview([{"role":"user","content":"hello"}])
        preview["messages"][0]["content"]="changed"
        with self.assertRaises(PermissionError):
            self.service.send(preview,explicit_consent=True)
        self.assertEqual(self.vault.reads,0); self.assertEqual(self.calls,[])
    def test_failed_adapter_keeps_ambiguous_reservation_without_retry(self):
        calls=[]
        def fail(**kwargs):
            calls.append(kwargs); raise TimeoutError("opaque")
        self.service.adapter=fail
        preview=self.service.preview([{"role":"user","content":"hello"}])
        with self.assertRaises(TimeoutError):
            self.service.send(preview,explicit_consent=True)
        self.assertEqual(len(calls),1)
        self.assertEqual(self.ledger.snapshot()["entries"][0]["status"],"ambiguous")
    def test_private_mode_blocks_existing_direct_openai_route(self):
        self.config["private_mode_enabled"] = True
        with self.assertRaisesRegex(BYOKDisabled, "Private Mode"):
            self.service.preview([{"role": "user", "content": "private"}])
        self.assertEqual(self.vault.reads, 0)

    def test_private_mode_changed_after_preview_blocks_transmission(self):
        preview = self.service.preview([{"role": "user", "content": "private message"}])
        self.config["private_mode_enabled"] = True
        with self.assertRaisesRegex(BYOKDisabled, "Private Mode"):
            self.service.send(preview, explicit_consent=True)
        self.assertEqual(self.vault.reads, 0)

    def test_unknown_price_or_provider_is_blocked(self):
        self.config["byok_model_id"]="unpriced-model"
        with self.assertRaises(ValueError):
            self.service.preview([{"role":"user","content":"hello"}])
if __name__ == "__main__": unittest.main()
