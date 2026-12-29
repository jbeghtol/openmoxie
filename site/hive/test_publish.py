import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch


class PublishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from django.conf import settings
        import django
        if not settings.configured:
            settings.configure(INSTALLED_APPS=['hive'], SECRET_KEY='synthetic',
                               TEMPLATES=[{'BACKEND':'django.template.backends.django.DjangoTemplates'}])
        django.setup()
        from hive.mqtt import moxie_server
        cls.module = moxie_server

    def setUp(self):
        self.s = s = self.module.MoxieServer.__new__(self.module.MoxieServer)
        s._session_lock = threading.Lock()
        s._db_session_lock = threading.Lock()
        s._device_sessions = {}
        s._robot_data = Mock()
        s._robot_data.get_config.return_value = {}
        s._client = Mock()
        s._client.publish.return_value.rc = 0
        timer = patch.object(self.module.time, 'sleep')
        timer.start()
        self.addCleanup(timer.stop)

    def run_codes(self, codes):
        self.s._client.publish.side_effect = [SimpleNamespace(rc=n) for n in codes]
        self.s.provision_device_session('fake')
        self.assertEqual(self.s._client.publish.call_count, 6)

    def test_all_failed_retryable(self):
        self.run_codes([4]*6)
        self.assertNotIn('fake', self.s._device_sessions)
        self.s._client.publish.side_effect = None
        self.s.provision_device_session('fake')
        self.assertTrue(self.s._device_sessions['fake']['provisioned'])

    def test_no_complete_pair(self):
        self.run_codes([0,4,4,0,0,4])
        self.assertNotIn('fake', self.s._device_sessions)

    def test_one_complete_pair(self):
        self.run_codes([4,4,0,0,4,4])
        self.assertTrue(self.s._device_sessions['fake']['provisioned'])
