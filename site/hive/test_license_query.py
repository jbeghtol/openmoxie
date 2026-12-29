"""Regression for issue #60: offline MQTT request/response routing.

Run in site/: python -m unittest hive.test_license_query -v.
No broker, API, firmware or real credentials are used.
"""
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch


class LicenseQueryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import django
        from django.conf import settings

        if not settings.configured:
            settings.configure(
                INSTALLED_APPS=["hive"],
                TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates"}],
                SECRET_KEY="offline-license-query-tests",
            )
        django.setup()
        from hive.mqtt import moxie_server
        cls.module = moxie_server

    def setUp(self):
        # Bypass production construction: no RobotCredentials, DB or broker.
        self.server = self.module.MoxieServer.__new__(self.module.MoxieServer)
        self.server.check_device_connect = Mock()
        self.server._client = Mock()

    def send_query(self, query="license", request_id="LicenseUpdate"):
        payload = json.dumps({"subtopic": "query", "query": query,
                              "request_id": request_id}).encode("utf-8")
        self.server.on_device_event(
            "offline-test-device", "client-service-activity-log",
            SimpleNamespace(payload=payload),
        )

    def assert_reply(self, values, request_id="LicenseUpdate"):
        self.server._client.publish.assert_called_once()
        args, kwargs = self.server._client.publish.call_args
        self.assertEqual(args, ("/devices/offline-test-device/commands/query_result",))
        self.assertEqual(json.loads(kwargs["payload"]), {
            "command": "query_result", "request_id": request_id,
            "query": "license", "license_values": values,
        })

    def test_none_config_gets_empty_reply(self):
        self.server._google_service_account = None
        with patch.object(self.module, "_SHARE_GOOGLE_KEY", True):
            self.send_query()
        self.assert_reply([])

    def test_blank_config_gets_empty_reply(self):
        self.server._google_service_account = ""
        with patch.object(self.module, "_SHARE_GOOGLE_KEY", True):
            self.send_query(request_id="another-request")
        self.assert_reply([], request_id="another-request")

    def test_disabled_sharing_gets_empty_reply_without_value(self):
        self.server._google_service_account = "synthetic-license-not-a-key"
        with patch.object(self.module, "_SHARE_GOOGLE_KEY", False):
            self.send_query()
        self.assert_reply([])

    def test_enabled_sharing_preserves_existing_reply(self):
        fixture = "synthetic-license-not-a-key"
        self.server._google_service_account = fixture
        with patch.object(self.module, "_SHARE_GOOGLE_KEY", True):
            self.send_query()
        self.assert_reply([{"id": "google_speech", "license": fixture}])

    def test_unknown_query_not_changed(self):
        self.server._google_service_account = None
        self.send_query(query="not-a-supported-query")
        self.server._client.publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
