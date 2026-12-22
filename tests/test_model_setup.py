import subprocess
import unittest
from unittest.mock import Mock

from setup_model import prepare_model, validate_model_name


class ModelSetupTests(unittest.TestCase):
    def test_validates_model_name(self):
        self.assertEqual(validate_model_name("test-model:1b"), "test-model:1b")
        for invalid in ("", "../model", "model name", "model&shutdown", None, 4):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    validate_model_name(invalid)

    def test_existing_model_is_not_downloaded(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0),
            subprocess.CompletedProcess([], 0),
        ])
        ask = Mock(side_effect=AssertionError("must not prompt for an installed model"))
        status = prepare_model("test-model:1b", ollama_executable="ollama", runner=runner, ask=ask)
        self.assertEqual(status, "already_installed")
        self.assertEqual(runner.call_args_list[0].args[0], ["ollama", "list"])
        self.assertEqual(runner.call_args_list[1].args[0], ["ollama", "show", "test-model:1b"])

    def test_missing_model_requires_explicit_yes_before_pull(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0),
            subprocess.CompletedProcess([], 1),
            subprocess.CompletedProcess([], 0),
        ])
        status = prepare_model("test-model:1b", ollama_executable="ollama", runner=runner, ask=lambda _p: "yes")
        self.assertEqual(status, "downloaded")
        self.assertEqual(runner.call_args_list[2].args[0], ["ollama", "pull", "test-model:1b"])

    def test_missing_model_can_be_skipped_without_download(self):
        runner = Mock(side_effect=[
            subprocess.CompletedProcess([], 0),
            subprocess.CompletedProcess([], 1),
        ])
        status = prepare_model("test-model:1b", ollama_executable="ollama", runner=runner, ask=lambda _p: "no")
        self.assertEqual(status, "download_skipped")
        self.assertEqual(runner.call_count, 2)

    def test_unavailable_ollama_is_reported_without_attempting_pull(self):
        runner = Mock(return_value=subprocess.CompletedProcess([], 1))
        status = prepare_model("test-model:1b", ollama_executable="ollama", runner=runner)
        self.assertEqual(status, "ollama_unavailable")
        runner.assert_called_once()

    def test_subprocess_timeout_is_bounded_and_reported(self):
        runner = Mock(side_effect=subprocess.TimeoutExpired("ollama", 20))
        status = prepare_model("test-model:1b", ollama_executable="ollama", runner=runner)
        self.assertEqual(status, "ollama_unavailable")


if __name__ == "__main__":
    unittest.main()
