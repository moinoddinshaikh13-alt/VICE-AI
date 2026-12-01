import unittest

from vice.ai import conversation_system_prompt


class ConversationalBehaviorTests(unittest.TestCase):
    def test_adds_natural_conversation_guidance(self):
        prompt = conversation_system_prompt("Existing safety policy")
        self.assertTrue(prompt.startswith("Existing safety policy\n\n"))
        self.assertIn("thoughtful, capable human conversational partner", prompt)
        self.assertIn("questions about yourself", prompt)
        self.assertIn("Answer the actual question first", prompt)
        self.assertIn("Do not turn ordinary conversation into a list of operations", prompt)

    def test_empty_configured_prompt_still_has_guidance(self):
        prompt = conversation_system_prompt("")
        self.assertIn("You are VICE", prompt)
        self.assertFalse(prompt.startswith("\n"))

    def test_does_not_modify_existing_policy_text(self):
        policy = "Keep local actions approval-gated."
        prompt = conversation_system_prompt(policy)
        self.assertIn(policy, prompt)
        self.assertIn("Never respond with a generic catalogue", prompt)


if __name__ == "__main__":
    unittest.main()
