import unittest
from vice.byok_consent import issue_consent, validate_consent, minimize_messages

class ByokConsentTests(unittest.TestCase):
    def setUp(self):
        self.messages=[
            {"role":"system","content":"private system prompt"},
            {"role":"user","content":"old question"},
            {"role":"assistant","content":"old answer"},
            {"role":"user","content":"current question"},
        ]
    def test_default_payload_contains_only_current_user_message(self):
        selected, receipt=issue_consent("openai","gpt-6-luna",self.messages,256,now=100)
        self.assertEqual(selected,[{"role":"user","content":"current question"}])
        self.assertEqual(receipt.data_classes,("current message",))
        self.assertNotIn("private system prompt",str(selected))
    def test_prior_turns_are_only_included_when_explicitly_selected(self):
        selected, receipt=issue_consent("openai","gpt-6-luna",self.messages,256,include_recent=True,now=100)
        self.assertEqual([x["role"] for x in selected],["user","assistant","user"])
        self.assertIn("selected recent conversation turns",receipt.data_classes)
    def test_receipt_is_bound_to_provider_model_payload_and_expiry(self):
        selected, receipt=issue_consent("openai","gpt-6-luna",self.messages,256,now=100)
        self.assertTrue(validate_consent(receipt,"openai","gpt-6-luna",selected,256,now=110))
        with self.assertRaises(PermissionError):
            validate_consent(receipt,"openai","other-model",selected,256,now=110)
        with self.assertRaises(PermissionError):
            validate_consent(receipt,"openai","gpt-6-luna",[{"role":"user","content":"changed"}],256,now=110)
        with self.assertRaises(PermissionError):
            validate_consent(receipt,"openai","gpt-6-luna",selected,256,now=221)
    def test_consent_receipt_is_single_use(self):
        selected, receipt=issue_consent("openai","gpt-6-luna",self.messages,256,now=100)
        self.assertTrue(validate_consent(receipt,"openai","gpt-6-luna",selected,256,now=110))
        with self.assertRaises(PermissionError):
            validate_consent(receipt,"openai","gpt-6-luna",selected,256,now=111)
    def test_system_and_tool_messages_never_enter_payload(self):
        selected=minimize_messages([
            {"role":"system","content":"do not send"},
            {"role":"tool","content":"tool output"},
            {"role":"user","content":"hello"},
        ])
        self.assertEqual(selected,[{"role":"user","content":"hello"}])
    def test_payload_is_bounded_and_must_end_in_user_message(self):
        selected=minimize_messages([{"role":"user","content":"x"*30000}])
        self.assertLessEqual(len(selected[0]["content"]),16000)
        with self.assertRaises(ValueError):
            minimize_messages([{"role":"assistant","content":"assistant only"}])
if __name__ == "__main__": unittest.main()
