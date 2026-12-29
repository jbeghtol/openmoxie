import threading
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch


class OrderTests(unittest.TestCase):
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
        s._device_sessions = {}
        s._db_session_lock = threading.Lock()
        s._robot_data = Mock()
        s._robot_data.get_config.return_value = {}
        s._client = Mock()
        s._client.publish.return_value.rc = 0
        timer = patch.object(self.module.time, 'sleep')
        timer.start()
        self.addCleanup(timer.stop)
        s._connect_pattern = r'connected from (.*) as (d_[a-f0-9-]+)'
        s._match_disconnect_device = lambda line: 'd_abc'
        self.jobs = []
        s._worker_queue = Mock()
        s._worker_queue.submit.side_effect = lambda fn,*args: self.jobs.append(lambda: fn(*args))

    def event(self, connected):
        line = b'connected from synthetic as d_abc' if connected else b'Client d_abc disconnected'
        self.s.on_sys_log_message('N', SimpleNamespace(payload=line))

    def test_late_release(self):
        self.event(True)
        self.jobs.pop()()
        self.event(False)
        self.event(True)
        self.jobs.pop()()
        current = self.s._device_sessions['d_abc']
        self.jobs.pop()()
        self.assertIs(self.s._device_sessions.get('d_abc'), current)
        self.s._robot_data.db_release.assert_not_called()

    def test_late_connect(self):
        self.event(True)
        self.event(False)
        self.jobs.pop()()
        self.jobs.pop()()
        self.assertNotIn('d_abc', self.s._device_sessions)
        self.s._client.publish.assert_not_called()

    def test_normal_disconnect(self):
        self.event(True)
        self.jobs.pop()()
        self.event(False)
        self.jobs.pop()()
        self.s._robot_data.db_release.assert_called_once_with('d_abc')
        self.assertNotIn('d_abc', self.s._device_sessions)

    def test_disconnect_during_config_stops_followup_subscription(self):
        def publish_and_disconnect(*args, **kwargs):
            self.event(False)
            return SimpleNamespace(rc=0)
        self.s._client.publish.side_effect = publish_and_disconnect
        self.event(True)
        self.jobs.pop()()
        self.assertEqual(self.s._client.publish.call_count, 1)
        self.jobs.pop()()
        self.assertFalse(self.s._device_sessions)
