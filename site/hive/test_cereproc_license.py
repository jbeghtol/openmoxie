"""Offline protocol-reply tests for issue #64. No real license is used."""
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

class CereProcLicenseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import django
        from django.conf import settings
        if not settings.configured:
            settings.configure(INSTALLED_APPS=["hive"], TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates"}], SECRET_KEY="synthetic-only")
        django.setup()
        from hive.mqtt import moxie_server
        cls.module = moxie_server

    def setUp(self):
        self.server = self.module.MoxieServer.__new__(self.module.MoxieServer)
        self.server.check_device_connect = Mock()
        self.server._client = Mock()
        self.server._google_service_account = None
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.license_path = Path(self.tmp.name) / "synthetic.txt"
        self.fixture = "synthetic-fixture-not-a-real-license\n"
        self.license_path.write_text(self.fixture, encoding="utf-8")
        env = patch.dict(os.environ, {}, clear=True)
        env.start(); self.addCleanup(env.stop)

    def enable(self, target="synthetic-device"):
        os.environ["OPENMOXIE_CEREPROC_LICENSE_FILE"] = str(self.license_path)
        os.environ["OPENMOXIE_CEREPROC_DEVICE_IDS"] = target

    def reply(self, device="synthetic-device"):
        self.server._client.reset_mock()
        payload = json.dumps({"subtopic": "query", "query": "license", "request_id": "synthetic-request"}).encode()
        self.server.on_device_event(device, "client-service-activity-log", SimpleNamespace(payload=payload))
        self.server._client.publish.assert_called_once()
        args, kwargs = self.server._client.publish.call_args
        self.assertEqual(args, (f"/devices/{device}/commands/query_result",))
        data = json.loads(kwargs["payload"])
        self.assertEqual(data["request_id"], "synthetic-request")
        self.assertEqual(data["query"], "license")
        return data["license_values"]

    def test_default_remains_empty(self):
        self.assertEqual(self.reply(), [])

    def test_configured_operator_supplied_license_for_explicit_target(self):
        self.enable()
        self.assertEqual(self.reply(), [{"id":"cereproc","license":self.fixture}])

    def test_unchanged_google_entry_and_cereproc_both_returned(self):
        self.enable()
        self.server._google_service_account = "synthetic-google"
        with patch.object(self.module, "_SHARE_GOOGLE_KEY", True):
            self.assertEqual(self.reply(), [{"id":"google_speech","license":"synthetic-google"},{"id":"cereproc","license":self.fixture}])

    def test_non_target_cannot_receive_license(self):
        self.enable()
        self.assertEqual(self.reply("other-synthetic-device"), [])

    def test_missing_allowlist_does_not_read_or_share_license(self):
        os.environ["OPENMOXIE_CEREPROC_LICENSE_FILE"] = str(self.license_path)
        with patch.object(self.module.Path, "open", side_effect=AssertionError("must not open")):
            self.assertEqual(self.reply(), [])

    def test_wildcard_is_not_an_allowlist(self):
        self.enable("*")
        self.assertEqual(self.reply(), [])

    def test_unreadable_or_missing_file_preserves_reply(self):
        self.enable(); self.license_path.unlink()
        self.assertEqual(self.reply(), [])

    def test_large_or_invalid_file_is_not_shared(self):
        self.enable()
        self.license_path.write_bytes(b"x" * (64*1024+1))
        self.assertEqual(self.reply(), [])
        self.license_path.write_bytes(b"\xff\x00")
        self.assertEqual(self.reply(), [])
        self.license_path.write_text("  \n", encoding="utf-8")
        self.assertEqual(self.reply(), [])

if __name__ == "__main__":
    unittest.main()
