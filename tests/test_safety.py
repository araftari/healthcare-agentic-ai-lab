from base64 import b64encode
from hashlib import sha256
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from edlab.__main__ import synthetic
from edlab.core import run, template
from edlab.model import local_command, ModelFailure, strict_json


class SafetyTests(unittest.TestCase):
    def test_working_review_blocks_incorrect_numbers_in_single_mode(self):
        def reporter(role, evidence):
            claims = template(evidence)
            claims[0]["n"] += 1
            return claims

        working = run(synthetic(), None, "single", reporter)
        self.assertEqual(working["state"], "verification_failed")
        self.assertEqual(working["claims"], [])
        self.assertIn("incorrect_n", working["findings"])

    def test_rejects_ambiguous_and_nonstandard_json(self):
        for payload in (b'{"accept":true,"accept":false}', b'{"n":NaN}', b'\xff'):
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                strict_json(payload)

    def test_dashboard_inline_assets_match_content_policy(self):
        document = Path("dashboard/index.html").read_text(encoding="utf-8")
        for tag in ("style", "script"):
            asset = document.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
            digest = b64encode(sha256(asset.encode("utf-8")).digest()).decode("ascii")
            self.assertIn(f"{tag}-src 'sha256-{digest}'", document)
        self.assertIn("connect-src 'none'", document)


@unittest.skipUnless(os.name == "posix", "Executable test fixtures use POSIX shebangs")
class RunnerTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.runner = Path(directory.name) / "runner"

    def runner_with(self, body):
        self.runner.write_text(f"#!{sys.executable}\nimport sys\nsys.stdin.buffer.read()\n{body}\n")
        self.runner.chmod(0o700)
        return local_command(self.runner)

    def test_oversized_output_is_stopped(self):
        runner = self.runner_with("sys.stdout.buffer.write(b'x' * 90000)")
        with self.assertRaisesRegex(ModelFailure, "^model_output_too_large$"):
            runner("verify", {})

    def test_timeout_fails_closed(self):
        runner = self.runner_with("import time; time.sleep(5)")
        with patch("edlab.model.MODEL_TIMEOUT_SECONDS", 0.2):
            with self.assertRaisesRegex(ModelFailure, "^model_timeout$"):
                runner("verify", {})

    def test_runner_environment_and_working_directory_are_minimized(self):
        runner = self.runner_with(
            "import json, os; from pathlib import Path;"
            " print(json.dumps({'ambient_value': os.getenv('EDLAB_TEST_SECRET'),"
            " 'model_tag': os.getenv('EDLAB_OLLAMA_MODEL'), 'files': list(os.listdir(Path.cwd()))}))"
        )
        with patch.dict(os.environ, {"EDLAB_TEST_SECRET": "fixture", "EDLAB_OLLAMA_MODEL": "fixture-model"}):
            result = runner("verify", {})
        self.assertEqual(result, {"ambient_value": None, "model_tag": "fixture-model", "files": []})
