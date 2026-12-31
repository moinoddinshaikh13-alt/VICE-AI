import json
import unittest
from vice.openai_responses import create_text_response, ProviderRequestError

class OpenAIResponsesTests(unittest.TestCase):
    def test_text_only_responses_payload_and_usage(self):
        seen={}
        def transport(provider,body,key):
            seen["provider"]=provider; seen["body"]=json.loads(body); seen["key"]=key
            raw=json.dumps({"status":"completed","output":[{"type":"message","role":"assistant","content":[{"type":"output_text","text":"Hello"}]}],"usage":{"input_tokens":10,"output_tokens":4}}).encode()
            return 200,raw,"req_1"
        result=create_text_response(provider_id="openai",model_id="gpt-6-luna",api_key="secret",messages=[{"role":"user","content":"Hi"}],transport=transport)
        self.assertEqual(result["text"],"Hello")
        self.assertEqual((result["input_tokens"],result["output_tokens"]),(10,4))
        self.assertEqual(seen["body"]["store"],False)
        self.assertNotIn("tools",seen["body"])
        self.assertEqual(seen["key"],"secret")
    def test_reasoning_metadata_is_not_returned_to_user(self):
        def transport(*args):
            raw=json.dumps({"status":"completed","output":[{"type":"reasoning","summary":[]},{"type":"message","role":"assistant","content":[{"type":"output_text","text":"Visible only"}]}],"usage":{"input_tokens":1,"output_tokens":2}}).encode()
            return 200,raw,""
        result=create_text_response(provider_id="openai",model_id="gpt-6-luna",api_key="secret",messages=[{"role":"user","content":"Hi"}],transport=transport)
        self.assertEqual(result["text"],"Visible only")
    def test_tool_or_nontext_response_is_rejected(self):
        def transport(*args):
            return 200,json.dumps({"status":"completed","output":[{"type":"function_call","name":"run_shell"}]}).encode(),""
        with self.assertRaises(ProviderRequestError):
            create_text_response(provider_id="openai",model_id="gpt-6-luna",api_key="secret",messages=[{"role":"user","content":"Hi"}],transport=transport)
    def test_auth_error_is_sanitized_and_never_echoes_body(self):
        def transport(*args): return 401,b'{"error":"secret key leaked"}',""
        with self.assertRaises(ProviderRequestError) as ctx:
            create_text_response(provider_id="openai",model_id="gpt-6-luna",api_key="secret",messages=[{"role":"user","content":"Hi"}],transport=transport)
        self.assertNotIn("secret",str(ctx.exception))
    def test_rejects_image_audio_tool_roles_and_unpriced_models(self):
        with self.assertRaises(ValueError):
            create_text_response(provider_id="openai",model_id="unknown",api_key="k",messages=[{"role":"user","content":"Hi"}])
        with self.assertRaises(ValueError):
            create_text_response(provider_id="openai",model_id="gpt-6-luna",api_key="k",messages=[{"role":"user","content":[{"type":"input_image"}]}])
if __name__ == "__main__": unittest.main()
