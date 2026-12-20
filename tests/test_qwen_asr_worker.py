import io
import json
import tempfile
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch

from vice import qwen_asr_worker


class QwenWorkerFallbackTests(unittest.TestCase):
    def test_low_free_vram_keeps_qwen_on_cpu_to_protect_ollama(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root)
            (model_dir / "config.json").write_text("{}", encoding="utf-8")
            model = SimpleNamespace(device="cpu", dtype="float32", eval=Mock())
            loader = Mock(return_value=model)
            torch = ModuleType("torch")
            torch.float32 = "float32"
            torch.float16 = "float16"
            torch.bfloat16 = "bfloat16"
            torch.cuda = SimpleNamespace(
                is_available=lambda: True,
                mem_get_info=lambda _device: (3 * 1024**3, 6 * 1024**3),
                is_bf16_supported=lambda: True,
                empty_cache=Mock(),
            )
            transformers = ModuleType("transformers")
            transformers.AutoProcessor = SimpleNamespace(from_pretrained=Mock(return_value=SimpleNamespace()))
            transformers.AutoModelForMultimodalLM = SimpleNamespace(from_pretrained=loader)
            stdout, stderr = io.StringIO(), io.StringIO()
            with patch("sys.argv", ["qwen_asr_worker.py", "--model-dir", root]), patch(
                "sys.stdin", io.StringIO("")
            ), patch("sys.stdout", stdout), patch("sys.stderr", stderr), patch.dict(
                "sys.modules", {"torch": torch, "transformers": transformers}
            ):
                result = qwen_asr_worker.main()
            self.assertEqual(result, 0)
            loader.assert_called_once()
            self.assertEqual(loader.call_args.kwargs["device_map"], "cpu")
            ready = json.loads(stdout.getvalue().splitlines()[0])
            self.assertEqual(ready["device"], "cpu")
            self.assertEqual(ready["cuda_free_gib"], 3.0)
            self.assertIn("protect Ollama", ready["cpu_reason"])
            self.assertIn("using CPU", stderr.getvalue())

    def test_cuda_model_load_failure_retries_with_cpu(self):
        with tempfile.TemporaryDirectory() as root:
            model_dir = Path(root)
            (model_dir / "config.json").write_text("{}", encoding="utf-8")

            model = SimpleNamespace(
                device="cpu",
                dtype="float32",
                eval=Mock(),
            )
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

            processor = SimpleNamespace()
            transformers = ModuleType("transformers")
            transformers.AutoProcessor = SimpleNamespace(
                from_pretrained=Mock(return_value=processor)
            )
            transformers.AutoModelForMultimodalLM = SimpleNamespace(
                from_pretrained=loader
            )

            stdout = io.StringIO()
            stderr = io.StringIO()
            with patch("sys.argv", ["qwen_asr_worker.py", "--model-dir", root]), patch(
                "sys.stdin", io.StringIO("")
            ), patch("sys.stdout", stdout), patch("sys.stderr", stderr), patch.dict(
                "sys.modules",
                {"torch": torch, "transformers": transformers},
            ):
                result = qwen_asr_worker.main()

            self.assertEqual(result, 0)
            self.assertEqual(loader.call_count, 2)
            self.assertEqual(loader.call_args_list[0].kwargs["device_map"], "cuda:0")
            self.assertEqual(loader.call_args_list[1].kwargs["device_map"], "cpu")
            self.assertTrue(model.eval.called)
            ready = json.loads(stdout.getvalue().splitlines()[0])
            self.assertTrue(ready["ready"])
            self.assertEqual(ready["device"], "cpu")
            self.assertIn("retrying on CPU", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
