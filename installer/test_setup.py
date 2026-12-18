"""Windows installer checks. No network, real downloads, or changes to the user profile."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import gui
import model_setup as setup


class SetupTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.cfg = self.home / "preferences.json"
        for item in (
            patch.object(gui, "CFG", self.cfg),
            patch.object(setup, "STATE", self.home),
            patch.object(setup, "CACHE", self.home),
            patch.dict(os.environ, {"OLLAMA_HOST": ""}),
            patch("time.sleep"),
            patch("builtins.input", side_effect=AssertionError("interactive prompt")),
        ):
            item.start()
            self.addCleanup(item.stop)

    @patch("model_setup.pull")
    @patch("model_setup.models")
    def test_existing(self, models, pull):
        models.return_value = {setup.MODEL}
        setup.install(auto=True)
        self.assertEqual(setup.load(self.cfg), dict(gui.DEFAULT, model=setup.MODEL, submit=False))
        self.cfg.write_text('{"target":"sample","model":"local","submit":true}', encoding="utf8")
        before = self.cfg.read_bytes()
        models.return_value = {"local"}
        setup.install(auto=True)
        self.assertEqual(before, self.cfg.read_bytes())
        pull.assert_not_called()

    @patch("model_setup.apply_proxy")
    @patch("model_setup.shutil.disk_usage", return_value=MagicMock(free=50 * 1024**3))
    @patch("model_setup.find_cli", return_value=None)
    @patch("model_setup.download")
    @patch("model_setup.subprocess.run")
    @patch("model_setup.models", side_effect=[None, set(), set(), {setup.MODEL}])
    @patch("model_setup.pull", side_effect=[OSError(), None])
    def test_fresh_and_retry(self, pull, models, run, download, *_):
        setup.install(auto=True)
        download.assert_called_once_with(
            setup.URL, self.home / f"OllamaSetup-{setup.VERSION}.exe", setup.SHA
        )
        self.assertIn("/VERYSILENT", run.call_args.args[0])
        self.assertIn("/NORESTART", run.call_args.args[0])
        self.assertEqual(pull.call_count, 2)
        self.assertEqual(setup.load(self.cfg)["model"], setup.MODEL)

    @patch("model_setup.models", return_value=set())
    @patch("model_setup.pull", side_effect=OSError())
    def test_failure(self, pull, models):
        with self.assertRaises(ValueError):
            setup.install(auto=True)
        self.assertEqual(pull.call_count, 3)
        self.assertFalse(self.cfg.exists())

    @patch("model_setup.models", return_value=set())
    @patch("model_setup.pull")
    def test_no_false_success(self, pull, models):
        with self.assertRaises(ValueError):
            setup.install(auto=True)
        self.assertFalse(self.cfg.exists())

    @patch("model_setup.http.client.HTTPConnection")
    def test_stream(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.__iter__.return_value = [
            b'{"total":3300000000,"completed":1230000000}',
            b'{"status":"success"}',
        ]
        setup.pull()
        method, route = connection.return_value.request.call_args.args
        self.assertEqual((method, route), ("POST", "/api/pull"))
        self.assertEqual(
            json.loads(connection.return_value.request.call_args.kwargs["body"])["model"],
            setup.MODEL,
        )
        response.__iter__.return_value = [b'{"error":"no space left on device"}']
        with self.assertRaises(ValueError):
            setup.pull()

    @patch("model_setup.models", return_value=None)
    @patch("model_setup.download")
    def test_probe_has_no_side_effect(self, download, models):
        with self.assertRaises(ValueError):
            setup.install(auto=True, check_local=True)
        download.assert_not_called()
        self.assertFalse(self.cfg.exists())


if __name__ == "__main__":
    unittest.main()
