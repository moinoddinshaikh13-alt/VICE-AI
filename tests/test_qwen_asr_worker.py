import io
import json
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

from vice import qwen_asr_worker


class QwenWorkerFallbackTests(unittest.TestCase):
    def _run_startup(self, root, *, free_gib, model_device, model_dtype):
        model = SimpleNamespace(
            device=model_device, dtype=model_dtype, eval=Mock()
        )
        loader = Mock(return_value=model)
        torch = ModuleType("torch")
        torch.float32 = "float32"
        torch.float16 = "float16"
        torch.bfloat16 = "bfloat16"
        torch.cuda = SimpleNamespace(
            is_available=lambda: True,
            mem_get_info=lambda _device: (int(free_gib * 1024**3), 6 * 1024**3),
            is_bf16_supported=lambda: True,
            empty_cache=Mock(),
        )
        transformers = ModuleType("transformers")
        transformers.AutoProcessor = SimpleNamespace(
            from_pretrained=Mock(return_value=SimpleNamespace())
        )
        transformers.AutoModelForMultimodalLM = SimpleNamespace(from_pretrained=loader)
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch("sys.argv", ["qwen_asr_worker.py", "--model-dir", root]), patch(
            "sys.stdin", io.StringIO("")
        ), patch("sys.stdout", stdout), patch("sys.stderr", stderr), patch.dict(
            "sys.modules", {"torch": torch, "transformers": transformers}
        ):
            result = qwen_asr_worker.main()
        self.assertEqual(result, 0)
        ready = json.loads(stdout.getvalue().splitlines()[0])
        return loader, ready, stderr.getvalue(), model

    def test_vram_below_2_5_gib_keeps_qwen_on_cpu_to_protect_ollama(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "config.json").write_text("{}", encoding="utf-8")
            loader, ready, stderr, model = self._run_startup(
                root, free_gib=2.0, model_device="cpu", model_dtype="float32"
            )
            loader.assert_called_once()
            self.assertIs(loader.call_args.kwargs["use_kernels"], False)
            self.assertEqual(loader.call_args.kwargs["device_map"], "cpu")
            self.assertEqual(ready["device"], "cpu")
            self.assertEqual(ready["cuda_free_gib"], 2.0)
            self.assertIn("protect Ollama", ready["cpu_reason"])
            self.assertIn("using CPU", stderr)
            self.assertTrue(model.eval.called)

    def test_3_gib_free_vram_uses_cuda_instead_of_unnecessary_cpu_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            (Path(root) / "config.json").write_text("{}", encoding="utf-8")
            loader, ready, stderr, _model = self._run_startup(
                root, free_gib=3.0, model_device="cuda:0", model_dtype="bfloat16"
            )
            loader.assert_called_once()
            self.assertIs(loader.call_args.kwargs["use_kernels"], False)
            self.assertEqual(loader.call_args.kwargs["device_map"], "cuda:0")
            self.assertEqual(ready["device"], "cuda:0")
            self.assertEqual(ready["cuda_free_gib"], 3.0)
            self.assertEqual(ready["cpu_reason"], "")
            self.assertNotIn("CPU mode", stderr)

    def test_cuda_model_load_failure_retries_with_cpu(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root)
            (model_dir / "config.json").write_text("{}", encoding="utf-8")
            model = SimpleNamespace(device="cpu", dtype="float32", eval=Mock())
            loader = Mock(side_effect=[RuntimeError("CUDA out of memory"), model])
            torch = ModuleType("torch")
            torch.float32 = "float32"
            torch.float16 = "float16"
            torch.bfloat16 = "bfloat16"
            torch.cuda = SimpleNamespace(
                is_available=lambda: True,
                mem_get_info=lambda _device: (5 * 1024**3, 6 * 1024**3),
                is_bf16_supported=lambda: True,
                empty_cache=Mock(),
            )
            transformers = ModuleType("transformers")
            transformers.AutoProcessor = SimpleNamespace(
                from_pretrained=Mock(return_value=SimpleNamespace())
            )
            transformers.AutoModelForMultimodalLM = SimpleNamespace(from_pretrained=loader)
            stdout, stderr = io.StringIO(), io.StringIO()
            with patch("sys.argv", ["qwen_asr_worker.py", "--model-dir", root]), patch(
                "sys.stdin", io.StringIO("")
            ), patch("sys.stdout", stdout), patch("sys.stderr", stderr), patch.dict(
                "sys.modules", {"torch": torch, "transformers": transformers}
            ):
                result = qwen_asr_worker.main()
            self.assertEqual(result, 0)
            self.assertEqual(loader.call_count, 2)
            self.assertIs(loader.call_args_list[0].kwargs["use_kernels"], False)
            self.assertIs(loader.call_args_list[1].kwargs["use_kernels"], False)
            self.assertEqual(loader.call_args_list[0].kwargs["device_map"], "cuda:0")
            self.assertEqual(loader.call_args_list[1].kwargs["device_map"], "cpu")
            self.assertTrue(model.eval.called)
            ready = json.loads(stdout.getvalue().splitlines()[0])
            self.assertTrue(ready["ready"])
            self.assertEqual(ready["device"], "cpu")
            self.assertIn("retrying on CPU", stderr.getvalue())

    def test_unicode_transcription_is_safe_over_ascii_json_lines_protocol(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root)
            (model_dir / "config.json").write_text("{}", encoding="utf-8")
            audio_path = model_dir / "utterance.wav"
            audio_path.write_bytes(b"test")
            class FakeTensor:
                shape = (1, 1)
                def __getitem__(self, _key):
                    return self
            class FakeInputs(dict):
                def to(self, *_args):
                    return self
            inputs = FakeInputs(input_ids=FakeTensor())
            processor = SimpleNamespace(
                apply_transcription_request=Mock(return_value=inputs),
                decode=Mock(return_value=[{
                    "transcription": "नमस्ते, दुनिया",
                    "language": "Hindi",
                }]),
            )
            model = SimpleNamespace(
                device="cpu", dtype="float32", eval=Mock(),
                generate=Mock(return_value=FakeTensor()),
            )
            torch = ModuleType("torch")
            torch.float32 = "float32"
            torch.float16 = "float16"
            torch.bfloat16 = "bfloat16"
            torch.cuda = SimpleNamespace(
                is_available=lambda: False, empty_cache=Mock()
            )
            torch.inference_mode = nullcontext
            transformers = ModuleType("transformers")
            transformers.AutoProcessor = SimpleNamespace(
                from_pretrained=Mock(return_value=processor)
            )
            loader = Mock(return_value=model)
            transformers.AutoModelForMultimodalLM = SimpleNamespace(
                from_pretrained=loader
            )
            requests = [
                {"audio_path": str(audio_path), "language": None, "prompt": ""},
                {"command": "shutdown"},
            ]
            stdin = io.StringIO("".join(json.dumps(item) + "\n" for item in requests))
            stdout, stderr = io.StringIO(), io.StringIO()
            with patch("sys.argv", ["qwen_asr_worker.py", "--model-dir", root]), patch(
                "sys.stdin", stdin
            ), patch("sys.stdout", stdout), patch("sys.stderr", stderr), patch.dict(
                "sys.modules", {"torch": torch, "transformers": transformers}
            ):
                result = qwen_asr_worker.main()
            self.assertEqual(result, 0)
            self.assertTrue(all(ord(char) < 128 for char in stdout.getvalue()))
            messages = [json.loads(line) for line in stdout.getvalue().splitlines()]
            self.assertTrue(messages[0]["ready"])
            self.assertEqual(messages[1]["text"], "नमस्ते, दुनिया")
            self.assertEqual(messages[1]["language"], "Hindi")
            loader.assert_called_once()
            self.assertIs(loader.call_args.kwargs["use_kernels"], False)


if __name__ == "__main__":
    unittest.main()
